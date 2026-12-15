# CSV formula injection: when exported report data is interpreted as formulas by spreadsheets

## 1. Why can CSV export also lead to injection?

CSV (*Comma-Separated Values*) is often treated as a simple data format: one line per record, fields separated by delimiters, and double quotes allowing commas or newlines inside a field. Applications use CSV to export orders, customers, financial reports, audit logs, support lists, and analytics data.

However, **CSV does not define cell data types the way typed spreadsheet formats do**. When a CSV file is opened in spreadsheet software, the program may **infer cell types automatically**, including interpreting strings starting with certain characters as **formulas**.

Example of data an application intends to write as **literal text**:

```text
=1+1
```

A spreadsheet program may treat this string as a **formula** and display the computed result instead of the literal text `=1+1`. This is a benign example for understanding the mechanism, not an attack payload.

If an external party can write data into `customer_name`, `ticket_subject`, `product_title`, or `log_message`, and the application exports that field to CSV for staff to open in Excel, LibreOffice Calc, or similar software, the data can **cross the boundary from text to spreadsheet formula**. Depending on the application, version, security settings, and user permissions, formulas can affect displayed content, external links, interactive behavior, or other capabilities.

**CSV formula injection** (also known as **formula injection** or **spreadsheet injection**) is a vulnerability where **untrusted data is interpreted by a spreadsheet interpreter as formula syntax**, even though the exporting application intended it as plain text.

**Most important takeaway: proper CSV quoting does not prevent formula injection.** A CSV field enclosed in double quotes can still be interpreted as a formula by spreadsheet software upon import.

This lesson belongs to the **Log and CSV injection** chapter of module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. The module explains vulnerabilities that occur when untrusted data is interpreted as commands, queries, or executable syntax in SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, along with parameterization, output encoding, testing, and context-aware defenses. This lesson focuses on **spreadsheet formula syntax during CSV export**, while explaining a common flow: data in logs/DB/CSV exports gets reused in a sink with different semantics.

### Learning Objectives

After this lesson, learners can:

1. Explain the difference between **CSV syntax**, **spreadsheet cell types**, **formula evaluation**, and **output encoding**.
2. Identify data sources leading to CSV formula injection and explain **second-order injection**.
3. Recognize leading character groups commonly checked such as `=`, `+`, `-`, `@`, along with whitespace and control characters; without treating them as an exhaustive list for every spreadsheet.
4. Distinguish CSV escaping, single-quote prefixes, field limits, exporting **XLSX text cells**, and the specific limitations of each measure.
5. Choose the right export strategy: CSV for data pipelines, CSV opened in spreadsheets, or explicitly typed XLSX.
6. Write CSV export code using standard writers, field schemas, text protection, and resource limits.
7. Test on the **target spreadsheet software**, including opening, importing, saving, and reopening; distinguish preserving data fidelity from preventing evaluation.
8. Combine access controls, logging, formula policies, secret hygiene, and monitoring without promising a universal escape trick.

## 2. What is CSV, and what does it not guarantee?

A CSV file may contain:

```csv
order_id,customer_name,amount
O-100,Lan,120000
O-101,Minh,150000
```

Under common CSV conventions, a field containing a comma or newline is enclosed in **double quotes**; double quotes inside the field are doubled:

```csv
order_id,customer_name,notes
O-100,"Nguyễn, Lan","Ghi chú ""giao sớm"""
```

A CSV writer such as Python's `csv.writer` or equivalent libraries handles quoting and delimiters for the chosen dialect. Yet CSV rules primarily define how to read **text fields**.

CSV **cannot by itself enforce**:
- That a field must carry the **plain text** type when opened in spreadsheet software.
- That a field starting with `=` must be displayed as a string rather than a formula.
- That a phone number field retains leading zeros.
- That a long number retains every digit accurately.
- That a timestamp preserves its timezone and format.
- How a cell containing URL-like, formula-like, or date-like content is interpreted on import.

Those are decisions made by the **spreadsheet importer and its settings**. Therefore, data parsed cleanly into columns during CSV parsing can still **change semantics at the cell-type inference step**.

### 2.1. Two independent parsing layers

```mermaid
flowchart TD
    A["Input from user, webhook, ticket, log, DB"] --> B["Backend selects fields and data"]
    B --> C["CSV writer: delimiter + quoting"]
    C --> D["CSV file on disk or HTTP download"]
    D --> E["Spreadsheet CSV importer"]
    E --> F["Type inference: text / number / date / formula"]
    F --> G["Formula engine or text cell"]
    G --> H["Viewer, workbook, linked data, or external system"]
```

A developer may implement step C correctly yet overlook step F. That is the **sensitive boundary of CSV formula injection**.

## 3. From data string to formula expression

Consider a hypothetical support system letting users set ticket titles:

```text
title = "=1+1"
```

The backend safely stores `title` in the database using a prepared statement. On export:

```csv
ticket_id,title
T-42,=1+1
```

Spreadsheet software may interpret the second cell on the data row as a formula. Fetching the data from a **trusted database at export time** does not erase its origin: **a low-trust principal determined the string's content**.

This is **stored/second-order injection**:

1. Data is created by a user at time A.
2. Data is stored in a DB/log/queue via a safe sink.
3. A report export job reads the data back at time B.
4. CSV is generated with proper delimiters and quoting.
5. Staff opens the file in a spreadsheet at time C.
6. The spreadsheet may evaluate the value as a formula.

**The sink determines the defense.** SQL parameterization at storage time prevents SQL injection, but does not govern how spreadsheets interpret cells when opened.

## 4. Leading cell characters that commonly require review

CSV formula-injection guidance typically highlights notable **leading character groups**:

- `=`: standard formula prefix.
- `+`: can cause spreadsheets to parse an expression or numeric sign.
- `-`: can be a negative sign or start of an expression depending on the importer.
- `@`: carries formula/implicit-intersection meaning in certain spreadsheet ecosystems.
- Tab, CR, and LF: can affect parsers or shift where data begins when CSV is improperly assembled.
- Whitespace and certain Unicode/control characters: can be trimmed/normalized or handled differently by importers, changing the effective first character seen.

**This is a checklist of characters to watch, not a regex guaranteeing safety across every Excel/Calc/Google Sheets version.** Each application handles text import, delimiters, locales, numbers, and formulas differently.

| Example string in field | Possible business meaning | What to test |
| --- | --- | --- |
| `=1+1` | Note containing formula as text | Does it become a formula? |
| `+1+1` | Internal code or expression text | Is it evaluated or reinterpreted? |
| `-10` | Valid negative number | Is the intended numeric type preserved? |
| `-1+2` | Text containing an expression | Does the parser treat it as a formula? |
| `@SUM(1,2)` | Text describing spreadsheet syntax | Does the target tool give it formula meaning? |
| `  =1+1` | Text starting with spaces | Does the importer trim before formula inference? |
| `\t=1+1` | Text with leading tab | Does the importer strip tabs or split fields? |
| `\r\n=1+1` | Text containing newline | Does the CSV parser keep it in-cell or create a new record/cell? |
| `+84123456789` | Phone number with `+` prefix | Is it turned into a number, stripped of characters, or treated as a formula? |
| `001234` | Code with leading zeros | Is it preserved verbatim as text? |

Some formula-like strings might **not** be evaluated as formulas in one specific program. That does not make them permanently safe when opened by a different importer. Conversely, not every value starting with `-` is dangerous: many are valid negative numbers that should be exported as **typed numbers**.

### 4.1. The first column is not the only risky location

Input can reside in **any column**: name, address, description, product info, phone number, or notes. If the CSV writer is flawed, commas/semicolons/newlines can **split one field into multiple cells**, placing a formula-prefixed string at the start of a new column.

Thus there are two independent questions:
1. Does CSV serialization preserve the exact **column count and field values**?
2. Does the spreadsheet interpret that field as **plain text** or a **formula**?

Both must be protected.

## 5. Distinguishing CSV delimiter injection from CSV formula injection

If the backend concatenates data directly:

```python
# AVOID: manual CSV assembly.
line = order_id + "," + customer_name + "," + notes + "\n"
```

then a `customer_name` containing a comma or newline can shift columns or rows. This breaks **CSV structure**, even without any formulas.

For example, a field:

```text
Nguyễn, Lan
```

must be enclosed in double quotes by the CSV writer when comma is the delimiter. Likewise, a field containing double quotes must be escaped per CSV syntax. **Do not "fix" structural issues by silently replacing commas with spaces** when business logic needs exact data preservation.

Use a CSV writer:

```python
import csv
import io

buf = io.StringIO(newline="")
writer = csv.writer(buf, dialect="excel")
writer.writerow(["order_id", "customer_name", "notes"])
writer.writerow(["O-100", "Nguyễn, Lan", 'Ghi chú "giao sớm"'])

content = buf.getvalue()
```

The output has valid CSV structure and parses back into the exact fields. **However**, if `notes` is `=1+1`, whether the CSV writer quotes the field or not **does not automatically assign the text type to the cell in a spreadsheet**.

### 5.1. "Wrapping every field in double quotes" is not enough

```csv
ticket_id,title
"T-42","=1+1"
```

The double quotes here help the CSV parser determine **field boundaries**. Once loaded into a spreadsheet, the cell contents become `=1+1` after CSV quoting is stripped, so the application can still interpret it as a formula.

Therefore:
- **CSV quoting** protects CSV structure.
- **Spreadsheet text handling** protects cell typing on import.
- **Authorization/data policy** protects permission to view and export data.

No single layer replaces the other two.

## 6. Potential consequences and real-world limits

Impact depends on the spreadsheet software, version, and settings such as Protected View, external link warnings, open mode, macro policies, or network access. You cannot assert solely from a field name or `=` character that OS code execution will occur.

Risk categories include:

### 6.1. Altering displayed data

A formula can cause a cell's content to be calculated or changed when the recipient expected a literal string. This corrupts displayed figures, causes report confusion, or distorts downstream processing.

### 6.2. External links and data references

Some spreadsheets support formulas involving hyperlinks, external data, or workbook references. How these features interact with networking, prompts, and permissions depends on version and configuration. The general risk is **a viewer opening a file containing externally authored content** without realizing it may be treated as a formula.

### 6.3. Automated import/export workflows

An organization may use automation to open CSVs, convert them into workbooks, or evaluate formulas. Consequences depend on how the automation handles workbooks, external links, and what network/filesystem privileges it holds.

### 6.4. Social engineering and business workflows

A cell interpreted as a hyperlink or dynamic content can mislead users into trusting or clicking an unintended target. Still, **hyperlink text does not automatically equal code execution**, and modern Excel versions include multiple warnings and restrictions.

### 6.5. Impact after re-export

Opening and saving a file can alter cell types, values, or field representation. If the recipient later re-exports CSV and feeds it to another tool, the data can be **reinterpreted**.

**Summary:** CSV formula injection is a form of **data context shifting into formula syntax**, and should not be described by default as RCE. Security reports should verify the target software and the specific mechanism leading to impact.

## 7. Trust boundaries from data source to spreadsheet

```mermaid
flowchart LR
    A["External input: ticket/CRM/product/log"] --> B["Input validation"]
    B --> C["Database/queue"]
    C --> D["Export service"]
    D --> E["CSV writer"]
    E --> F["Download/Email/Object storage"]
    F --> G["Spreadsheet importer"]
    G --> H{"Is cell text or formula?"}
    H -->|"Text"| I["Displayed verbatim"]
    H -->|"Formula"| J["Formula interpreter"]
    K["Field policy + cell type + test importer"] --> D
    L["Access control + file permissions"] --> F
```

**Critical security insight:** the author of a ticket or CRM record may be authorized to **write text into a field**, yet **is not authorized to author formulas that run inside the recipient's spreadsheet**. That is the difference between permission to write data and permission to author code/formulas.

### 7.1. Sources do not become trusted by sitting in a DB

Data pulled from a database or reporting system may have originated from requests, webhooks, imports, OCR, or partner systems. At export time, still consider the **origin and field** of the data rather than using "already in the DB" as a safety criterion.

### 7.2. The sink changes with how the file is used

The same CSV can be:
- Read by `csv.reader` as plain text.
- Imported into Excel with type inference.
- Imported into Calc via its import dialog configuration.
- Loaded into Google Sheets via UI or API.
- Converted to XLSX by automation.
- Reopened after editing and saving.

A policy suited for consumer A may not hold the same properties in consumer B. **Identify the actual users and consuming tools.**

## 8. Architectural defense: choose the right export format

When the goal is **humans opening spreadsheets to read**, an **XLSX format with explicit text cell types** is usually easier to control than plain CSV, because the exporting app can declare each cell as a number, text, date, or formula.

When the goal is **machine-to-machine data interchange**, CSV can make sense, provided there is an explicit **schema and import process**. If the file might still be opened manually in a spreadsheet, formula injection risk still needs evaluation.

| Purpose | Recommended format/control | Key considerations |
| --- | --- | --- |
| Reports opened in Excel | XLSX, untrusted fields written as **text cells** | Avoid APIs that auto-detect formulas; test library/version |
| Machine-to-machine data pipeline | CSV + typed schema + explicit importer config | Do not assume humans will never open the file in a spreadsheet |
| Long free-form text | XLSX text cell or properly encoded HTML/PDF report | Other formats carry their own sinks and risks |
| Mandatory CSV export for users | CSV writer + field policy + target-app compatibility strategy | No universal escape works cleanly across all apps |
| Codes/accounts with leading zeros | Text cell / text column import type | Auto type inference can corrupt values |
| Validated amounts/dates | Properly typed numeric/date cells | Do not indiscriminately turn numeric fields into prefixed text |

**Design rule:** a user-editable value must be rendered strictly as **text** unless the business logic intentionally grants formula-authoring capability. Never let a formula engine decide by default simply because the filename ends in `.csv`.

## 9. Strong defense for XLSX: write text cells without formula auto-detection

With Python and **XlsxWriter**, `worksheet.write_string` explicitly writes a string as a text cell.

```python
import xlsxwriter

def export_tickets_xlsx(path, tickets):
    workbook = xlsxwriter.Workbook(path, {
        "strings_to_formulas": False,
        "strings_to_urls": False,
    })

    try:
        worksheet = workbook.add_worksheet("Tickets")
        worksheet.write_string(0, 0, "Ticket ID")
        worksheet.write_string(0, 1, "Title")
        worksheet.write_string(0, 2, "Priority")

        for row_number, ticket in enumerate(tickets, start=1):
            # Data in these columns must be displayed as text.
            worksheet.write_string(row_number, 0, ticket["id"])
            worksheet.write_string(row_number, 1, ticket["title"])

            # If priority is a validated integer, use a numeric cell.
            priority = ticket["priority"]
            if type(priority) is not int or not 1 <= priority <= 5:
                raise ValueError("Invalid priority")
            worksheet.write_number(row_number, 2, priority)
    finally:
        workbook.close()
```

Key points:

- `write_string` is an API that **explicitly sets the text cell type** rather than auto-detecting formulas.
- `strings_to_formulas=False` reduces the chance of string-writing APIs inferring formulas; `write_string` remains the clearest choice at the call site.
- `strings_to_urls=False` prevents URL strings from automatically becoming hyperlinks in APIs that support URL detection.
- `write_number` is for **validated** numeric data; never coerce an arbitrary user string into a number.
- Sheet names and headers must also be constrained in type, length, characters, and format.
- Bound row/column counts, text length, file size, and export resources.
- Never broaden data export permissions simply because a workbook format looks safe: data still requires authorization.

**Important:** the XLSX format **does not automatically protect you** if code calls `write_formula`, writes formula cells, or accepts user-controlled formulas. Safety comes from **controlling cell types** and the pipeline, not the file extension alone.

### 9.1. Test cell type, not just displayed text

When exporting XLSX, verify:
1. Cells containing user-sourced data have type **string**, not formula.
2. The target tool displays literal `=1+1` when opening the file.
3. No helper or library auto-detection silently generates formulas.
4. Numeric/currency fields preserve contract types and precision.
5. After a user saves the file, text cells retain their intended content.

## 10. CSV for spreadsheets: why is there no "escape once, safe forever"?

CSV **carries no reliable cell-type metadata**. Different spreadsheet programs may:
- Infer formulas from leading characters.
- Trim or normalize whitespace/control characters.
- Use different locales for delimiters, decimal separators, or formulas.
- Handle apostrophes/text markers differently.
- Change representation after Save As CSV.
- Offer an import wizard allowing **Text** vs. **General**.
- Reinterpret data upon reopening.

Thus you must distinguish **verifiable guarantees** from **risk-reduction heuristics**.

### 10.1. Single-quote (`'`) prefix

A commonly discussed mitigation prepends an **apostrophe** before strings that could be treated as formulas:

```text
Original data:   =1+1
Exported value:  '=1+1
```

In some cases, spreadsheets treat the apostrophe as a **text marker** and display the formula as text. However:

- How the apostrophe is displayed or stored can vary across tools.
- CSV import has no dedicated cell type; the apostrophe may appear as a **literal data character** in another tool.
- The apostrophe may be altered or stripped across **save/reopen/re-export**.
- Users can lose data fidelity (an extra character was added to the content).
- Do not rely on prepending an apostrophe without testing target software and import/export paths.

**This is not a universal CSV security mechanism.** If you need a guarantee against formula evaluation independent of how users open the file, prefer **XLSX text cells** or an import workflow that forces Text column typing.

### 10.2. Tab, space, or other prefixes

Some guides or implementations prepend a tab or space to make spreadsheets interpret text. However, some importers **trim/normalize** those characters, and they alter the data. Tab is also a delimiter in TSV.

Never assume "prefix with tab" is safe for every CSV; test on the specific consumer and never substitute it for **type-aware export**.

### 10.3. Wrapping fields in double quotes

CSV quoting only preserves **CSV field boundaries**. It does not stop a parsed string beginning with `=` from being inferred as a formula by a spreadsheet.

### 10.4. BOM, encoding, and filenames

A UTF-8 BOM can help some apps recognize encoding, but it is **not a formula-injection mitigation**. Likewise, changing extensions, `Content-Type`, or using `Content-Disposition: attachment` does not guarantee users will not open the content in a spreadsheet.

## 11. Choosing policies by field type

An export schema should classify fields by **trust source, type, and purpose**:

### 11.1. Untrusted text: title, note, customer name

These fields can legitimately start with any character under business rules. When exporting CSV for spreadsheet users, pick one reviewed strategy:
- **Prefer XLSX text cells.**
- If CSV is mandatory, pick an escaping/text-marker mechanism verified for the target software and **document that data values may be altered**.
- For tightly constrained fields, reject values outside the valid domain.
- For free text requiring exact fidelity, provide **another text/data export format** or instruct users to import the column as Text.

### 11.2. Numbers and financial values

Do not blindly prepend apostrophes to valid negative numbers like `-100`, which turns numbers into text and breaks report calculations. Instead:
1. Parse numbers on the backend using proper numeric types.
2. Validate range, precision, currency, and locale.
3. Emit typed numeric cells in XLSX or canonical numeric serialization in CSV.
4. Never accept an arbitrary string like `=...` and let a spreadsheet "try parsing it as a number."

### 11.3. Identifiers and phone numbers

`+84901234567` is contact text, not a number to coerce (which could drop `+` or digits). `001234` is an identifier with leading zeros, also requiring **text semantics**.

For these fields, XLSX text cells or CSV import as Text are valuable **even without an attacker**. Data accuracy and formula safety both demand **type control**.

### 11.4. User-named columns

If a product lets users rename columns or build custom reports, **the header row can also contain untrusted content**. Do not inspect only data rows. Column names should come from an allowlist or follow the same text-cell policy.

## 12. Python: exporting CSV with a writer and applying field policies

Suppose an application must export CSV that users may open in a spreadsheet. We separate:

1. **CSV serialization**: `csv.writer` handles structure.
2. **Field validation**: IDs and numbers follow schemas.
3. **Spreadsheet text policy**: handles text that could be inferred as a formula.

The function below illustrates a **cautious strategy intended only for a tested consumer**: prepending an apostrophe to text fields with formula-like leading markers. It **does not provide cross-application guarantees** and **modifies data**.

```python
import csv
import io
import re

ID_RE = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")

FORMULA_STARTS = ("=", "+", "-", "@")
LEADING_IGNORABLE = " \t\r\n\u00a0\u200b\ufeff"
MAX_TEXT_CHARS = 2048

def spreadsheet_text_for_tested_importer(value: object) -> str:
    if type(value) is not str:
        raise TypeError("Text required")
    if len(value) > MAX_TEXT_CHARS:
        raise ValueError("Text too long")
    if "\x00" in value:
        raise ValueError("NUL not allowed")

    # Illustrative rule for a single-line report type.
    # Do not apply to multiline notes when business needs require preserving them.
    if "\r" in value or "\n" in value or "\t" in value:
        raise ValueError("Control characters not allowed")

    # Note: LEADING_IGNORABLE is an illustrative policy set,
    # not an exhaustive Unicode/parser list.
    candidate = value.lstrip(LEADING_IGNORABLE)

    if candidate.startswith(FORMULA_STARTS):
        return "'" + value

    return value

def export_ticket_csv(rows: list[dict]) -> str:
    buffer = io.StringIO(newline="")
    writer = csv.writer(
        buffer,
        dialect="excel",
        quoting=csv.QUOTE_MINIMAL,
    )

    writer.writerow(["ticket_id", "title", "priority"])

    for row in rows:
        ticket_id = row["ticket_id"]
        priority = row["priority"]

        if (
            type(ticket_id) is not str or
            ID_RE.fullmatch(ticket_id) is None
        ):
            raise ValueError("Invalid ticket ID")
        if type(priority) is not int or not 1 <= priority <= 5:
            raise ValueError("Invalid priority")

        writer.writerow([
            ticket_id,
            spreadsheet_text_for_tested_importer(row["title"]),
            priority,
        ])

    return buffer.getvalue()
```

**How to read this example accurately:**

- `csv.writer` handles delimiter escaping, double quotes, and record boundaries properly.
- `ticket_id` has a strict schema and cannot turn into a formula.
- `priority` is a validated integer emitted in canonical numeric form.
- `title` is untrusted text processed by an **application-specific rule** before CSV serialization.
- The prepended apostrophe is a **bounded compatibility measure** requiring testing on the target importer and subsequent saves.
- `lstrip(...)` here is only for **detecting candidates**; the code does not strip whitespace from the displayed value.
- This set of leading/whitespace characters **does not cover every possible behavior** of all spreadsheets.

**If the security requirement is zero formula evaluation in any spreadsheet**, do not treat this CSV helper as sufficient; choose a typed cell format or stricter import constraints. If the application requires exact byte-for-byte text fidelity, prepending an apostrophe may violate the contract and a different format is required.

### 12.1. Enforce quotas when exporting reports

The demo builds the entire CSV in memory. For real products:
- Limit row/column counts and text length.
- Stream output when appropriate, while handling validation errors **before committing the response** if policy requires.
- Export only records the principal is authorized to view.
- Enforce timeouts, byte quotas, rate limits, and background job budgets.
- Never log full report contents.
- Avoid making CSV a public distribution vector for private documents.

## 13. Fail-closed policy when data alteration is unacceptable

If a CSV export API serves only **ID codes** and strictly schematized fields, the application can **reject non-conforming values** instead of prepending apostrophes.

Example order ID:

```python
import re

ORDER_ID = re.compile(r"O-[A-Z0-9]{1,20}\Z")

def parse_export_order_id(value: object) -> str:
    if type(value) is not str or ORDER_ID.fullmatch(value) is None:
        raise ValueError("Invalid order ID")
    return value
```

This is a strong defense because **the business data grammar itself disallows formula-like syntax**. Yet you cannot apply the same regex to human names, addresses, or multilingual notes. **Do not arbitrarily restrict legitimate user data just to simplify exports**; choose the appropriate contract.

### 13.1. No user-authored formulas by default

If a field is explicitly designed to hold a **legitimate formula** such as a pricing calculation, do not treat it as free text:
- Permit formulas only within a reviewed sandbox/DSL.
- Enforce authorization on who may create or edit formulas.
- Never mix user-authored formulas into privileged workbooks without a dedicated threat model.
- Mark formulas explicitly on export rather than letting an importer infer them from strings.

**Permission to enter notes does not equal permission to author spreadsheet formulas.**

## 14. Node.js: CSV structure escaping differs from formula policy

Node.js lacks a built-in core CSV writer like Python's `csv.writer`. Applications usually adopt a CSV library capable of encoding delimiters, quotes, and multiline fields.

To illustrate minimal CSV structure:

```javascript
function quoteCsvField(value) {
  const text = String(value);
  return '"' + text.replaceAll('"', '""') + '"';
}

function csvRow(fields) {
  return fields.map(quoteCsvField).join(",") + "\r\n";
}

const row = csvRow(["T-42", "=1+1", "new issue"]);
```

The resulting `=1+1` field is properly quoted, yet **formula evaluation risk remains**.

In real products, use a **maintained CSV library** configured with the right dialect, encoding, and newlines. Simultaneously enforce a **field-specific formula policy** independent of the writer.

### 14.1. Illustrative policy for a tested consumer

```javascript
const FORMULA_PREFIX = /^[=+\-@]/u;
const LEADING = /^[ \t\r\n\u00a0\u200b\ufeff]+/u;

function guardedSpreadsheetText(value) {
  if (typeof value !== "string" || value.length > 2048) {
    throw new TypeError("Invalid text");
  }
  if (/[\u0000-\u001f\u007f]/u.test(value)) {
    throw new TypeError("Control character not allowed");
  }

  const candidate = value.replace(LEADING, "");
  return FORMULA_PREFIX.test(candidate)
    ? "'" + value
    : value;
}

// Then use a CSV library to serialize the entire row.
```

As in Python, **this apostrophe policy offers no cross-importer guarantee and alters data**. The goal of the snippet is to show that **formula policy runs before CSV serialization**, not to present a universal sanitizer.

### 14.2. Watch out for CSV-to-XLSX conversion in pipelines

If a Node service exports CSV and another worker converts it to XLSX using a library with automatic type inference, text protection can be undone. Set **cell types directly in the workbook writer** when generating XLSX, rather than assuming a CSV string stays safe across conversions.

## 15. Java/.NET: do not expect a CSV serializer to take spreadsheet responsibility

Regardless of language, a CSV serializer is typically responsible for:
- Escaping delimiters.
- Quoting/escaping double quotes.
- Preserving multiline fields per dialect.
- Serializing records and character encoding.

It is **not inherently responsible for**:
- Turning inputs into text-only spreadsheet cells.
- Blocking all formula-like strings across every locale.
- Controlling external formula links.
- Authorizing which data may be exported.

In Java, .NET, Go, Ruby, or PHP, when adopting a CSV library, check explicitly **whether the library provides formula-injection mitigation, what its exact policy is, and whether it is enabled**. API names like `Escape` or `Quote` are not proof that formula semantics are handled.

When exporting XLSX, use workbook APIs capable of **assigning cells as string or number** instead of APIs that auto-detect formulas. Disable or avoid auto-detect formula/hyperlink features when unnecessary.

## 16. Locales, separators, and import options

CSV has no single universal locale:
- Some files use commas.
- Some use semicolons.
- TSV uses tabs.
- Decimal separators and date formats vary.
- Spreadsheets offer import dialogs selecting encoding, delimiter, and column types.
- Software may behave differently on double-click auto-open versus manual import.

Example:

```text
name;price;note
Lan;12,50;=1+1
```

If an exporter uses semicolons while an importer defaults to commas, column counts and contents shift. **Incorrect delimiter parsing can cause text to look different from what the backend checked**, especially when a field is split or merged improperly.

### 16.1. Tabs, CR, and LF

Tabs can be treated as field separators in TSV. CR/LF can split records; a properly quoted CSV field may contain newlines. Yet different applications handle importing those characters differently.

If an application allows only **single-line** notes, rejecting CR/LF/tabs is appropriate. If business needs require multiline notes, preserve CSV structure properly and **test multiline data** in the target spreadsheet. Never silently strip newlines and corrupt content or audit evidence.

### 16.2. Text import column types

One operational approach instructs users to:
1. Open **Import / Text to Columns** rather than double-clicking CSV files.
2. Select the right encoding and delimiter.
3. Choose **Text** for columns containing untrusted data.
4. Inspect results and prevent automatic formula evaluation during import.

However, **user instructions are not a reliable server-side control** if users can bypass them. For production reports meant to be opened routinely in safety, prefer **exporting XLSX text cells**.

## 17. Leading whitespace, Unicode, and normalization

A naive check:

```python
if value.startswith(("=", "+", "-", "@")):
    # ...
```

misses cases where **the importer alters how the leading character is seen**. Examples:
- Strings with spaces or tabs before `=`.
- CR/LF inside a field.
- Non-breaking or zero-width characters.
- Unicode characters normalized or stripped by another system's cleanup step.
- BOMs handled specially at the start of a file by consumers.
- Data re-quoted or decoded across export/import cycles.

Conversely, **do not assume every spreadsheet strips all Unicode whitespace**. What gets normalized must be tested in the target importer.

### 17.1. Checking after appropriate canonicalization

For strings that must be ASCII IDs, it is best to **exclude such characters by schema**. For free text:
- Decide whether multiline or leading whitespace is permitted.
- Define normalization if business rules require it (e.g., Unicode NFC) without accidentally altering proper names.
- Apply the formula policy to the **final value** the exporter will write.
- Never run a trim/normalize step **after** the formula policy that re-exposes a leading formula character.
- Never rely on a homegrown Unicode allowlist as a multi-spreadsheet guarantee.
- Test in the target app and across save/reopen round-trips.

**Data is safe only when aligned with the consumer's final semantics**, not because a regex passed at an earlier layer.

## 18. How do CSV formula injection and log injection relate?

In the **Log and CSV injection** chapter, both risk classes can appear along the same data path:

1. A user submits text containing newlines into a field.
2. The backend writes the text into line-based logs unsafely.
3. Log parsers/SIEMs may treat it as multiple records (**log forging**).
4. Staff exports logs to CSV for analysis.
5. A text field from logs starts with a formula character.
6. A spreadsheet may evaluate that field upon opening the CSV (**CSV formula injection**).

```mermaid
flowchart TD
    A["Untrusted message"] --> B["Logger/collector"]
    B --> C{"Does log serializer preserve record boundary?"}
    C -->|"No"| D["Log forging / fake records"]
    C -->|"Yes"| E["Structured log"]
    D --> F["CSV export"]
    E --> F
    F --> G{"Spreadsheet text policy?"}
    G -->|"No"| H["Formula-like field may be evaluated"]
    G -->|"Yes"| I["Text-only import or XLSX text cells"]
```

**Protecting log records and protecting spreadsheet formulas are two distinct tasks.** Structured JSON logging keeps newlines inside a string field, but **does not automatically make `=1+1` safe during CSV export**. Conversely, prepending an apostrophe during CSV export does not fix log forging if raw newlines already broke record boundaries earlier.

### 18.1. Audit data is sensitive data

Logs can contain IPs, User-Agents, emails, activity details, or internal error codes. Making an export formula-safe does not authorize every employee to download logs. Enforce access controls, retention, redaction, byte/row limits, download auditing, and storage access restrictions.

## 19. When CSV is opened in a spreadsheet, what privileges are granted?

The author of a ticket field has permission to supply text, whereas the spreadsheet typically runs in the **environment of the person opening the file**, not the context of the person who entered the data. This is the **trust boundary** to understand:

- **Source:** users, customers, webhooks, imported files.
- **Intermediary:** backend, DB, queue, CSV exporter.
- **Recipient:** support staff, analysts, accountants, administrators.
- **Interpreter:** Excel/Calc/Sheets or another application.
- **Authority:** spreadsheet capabilities, filesystem, network, and privileges granted/constrained by the application and OS.

You cannot infer from a formula alone that all privileges are exposed; modern tools include warnings, disabled modes, or restrictions on external links and risky actions. Still, reporting systems **should never actively emit externally controlled formula syntax** when business intent is solely to display text.

### 19.1. Macros, DDE, and external links

Macros/VBA, DDE, external workbook references, and spreadsheet formulas are **distinct features**. Different versions of Microsoft Excel and other suites enforce different protections and execution capabilities.

Therefore:
- Do not call formula-like text an **auto-executing macro**.
- Do not assume legacy features like DDE work in every modern release.
- When assessing impact, specify the **application, version, open mode, warnings, user consent, and privileges**.
- Do not treat the presence of `=` as proof of exfiltration or RCE.
- Defensively, focus on **preventing data from becoming a formula** rather than predicting every behavior of formula engines.

## 20. Export HTTP headers, filenames, and download permissions

A CSV export endpoint might return:

```http
Content-Type: text/csv; charset=utf-8
Content-Disposition: attachment; filename="tickets.csv"
X-Content-Type-Options: nosniff
```

These are illustrative headers. They guide browsers on handling the download according to policy, yet **do not control how Excel or Calc infers a cell when opening the file**.

You also need:
1. Authentication and authorization for who may export which data.
2. Tenant, owner, role, and field-level access checks.
3. Explicit column selection rather than dumping full database records.
4. A CSV writer plus formula policy or typed workbook writer.
5. Never letting users control raw `Content-Disposition` or HTTP header names.
6. Filenames generated server-side or passed through a safe filename builder.
7. Never serving private exports from public caches.
8. Row/byte limits and file lifecycle bounds.
9. Review of scope, TTL, and recipients for any signed download URLs.
10. Never logging entire raw files or sensitive data.

**CSV formula mitigation does not replace report access control.**

## 21. Common anti-patterns

| Anti-pattern | Problem | Better approach |
| --- | --- | --- |
| "CSV already quoted fields, so formulas are impossible" | Quotes protect only CSV boundaries | Text-cell policy and importer testing |
| "Only block `=`" | `+`, `-`, `@`, and normalization vary | Policy tailored to consumer and schema |
| "Tab prefix is always safe" | Tabs can be trimmed or parsed differently | XLSX text or tested policy |
| "Adding an apostrophe is guaranteed safe in all apps" | Import/save behavior varies | Verify in target app; prefer typed text |
| "BOM makes CSV safe" | BOM does not assign cell types | Use proper encoding, but mitigate formulas separately |
| Concatenating CSV strings | Input can break columns/rows | Standard CSV writer |
| Using a CSV writer and ignoring formulas | Does not control cell types | Separate formula policy |
| Disabling macros is enough | Formulas and macros are separate mechanisms | Preserve text-only semantics |
| Checking only data rows | Column titles can also be untrusted | Control all cells |
| Blocklisting all minus signs | Breaks valid negative numbers | Typed numeric fields |
| Rejecting all plus signs | Breaks phone numbers | Explicitly typed text cells |
| "Data from the DB is trusted" | May have come from a user earlier | Check at the export sink |
| Auto-converting CSV to XLSX | Converters can auto-infer formulas | Workbook writer setting explicit cell types |
| Testing only by inspecting raw CSV text | Fails to test spreadsheet importers | Open/import/round-trip in target app |
| Assuming Excel always runs every formula | Ignores settings and warnings | Assess true impact by version |
| Logging or emailing exports publicly | Exposes PII even without formulas | ACLs, secret hygiene, retention |

## 22. Unit tests: both CSV structure and formula policy

### 22.1. Testing that CSV preserves columns

For `export_ticket_csv` in section 12:

```python
import csv
import io

def test_csv_writer_keeps_columns():
    output = export_ticket_csv([
        {
            "ticket_id": "T-42",
            "title": 'Lan, "khẩn"',
            "priority": 3,
        }
    ])

    parsed = list(csv.reader(io.StringIO(output)))

    assert parsed[0] == ["ticket_id", "title", "priority"]
    assert parsed[1] == ["T-42", 'Lan, "khẩn"', "3"]
    assert all(len(row) == 3 for row in parsed)
```

This test proves **CSV quoting/structure**, not that formulas won't evaluate when opened.

### 22.2. Testing formula candidates

```python
import pytest

@pytest.mark.parametrize("raw", [
    "=1+1",
    "+1+1",
    "-1+2",
    "@SUM(1,2)",
    "  =1+1",
    "\u00a0=1+1",
    "\u200b=1+1",
])
def test_formula_like_text_gets_marker_for_target_importer(raw):
    exported = spreadsheet_text_for_tested_importer(raw)
    assert exported.startswith("'")

@pytest.mark.parametrize("raw", [
    "\t=1+1",
    "\r=1+1",
    "\n=1+1",
    "hello\x00world",
])
def test_control_characters_are_rejected(raw):
    with pytest.raises(ValueError):
        spreadsheet_text_for_tested_importer(raw)

def test_plain_text_does_not_change():
    assert spreadsheet_text_for_tested_importer("Lan") == "Lan"
```

**Do not over-interpret results:** this test proves **the Python function enforces its internal policy**, not that Excel/Calc will preserve the marker across every save/import. Real-world testing as described next is required.

### 22.3. Testing after CSV serialization

```python
def test_formula_candidate_survives_csv_as_marked_text():
    output = export_ticket_csv([
        {
            "ticket_id": "T-42",
            "title": "=1+1",
            "priority": 2,
        }
    ])

    rows = list(csv.reader(io.StringIO(output)))
    assert rows[1][1] == "'=1+1"
```

This also confirms the **text marker is written into the expected field** without altering column counts.

### 22.4. Testing that numeric fields are not treated as text

```python
def test_numeric_priority_keeps_int_schema():
    output = export_ticket_csv([
        {
            "ticket_id": "T-42",
            "title": "Ưu tiên cao",
            "priority": 4,
        }
    ])
    rows = list(csv.reader(io.StringIO(output)))
    assert rows[1][2] == "4"
```

To verify XLSX numeric typing, test the workbook writer at the cell-metadata level rather than comparing CSV strings alone.

## 23. Integration tests: opening in target applications

Comprehensive testing must specify at least:

1. **Software:** Excel, LibreOffice Calc, Google Sheets, or other importer.
2. **Version:** features, warnings, and type inference can change.
3. **Import method:** double-click open, File → Open, Import wizard, or API.
4. **Encoding/delimiter:** UTF-8/BOM, comma vs. semicolon, locale, and line endings.
5. **Column type:** Text, General, Number, or importer-guessed type.
6. **Formula mode:** are formula cells created, or are text cells preserved?
7. **Display:** is data shown verbatim or as a computed result?
8. **After editing:** Save, Save As CSV/XLSX, close, and reopen.
9. **Round-trip result:** do formula-like values stay text?
10. **Automation path:** if files pass through converters/ETLs before reopening.
11. **Warnings/links:** are external references or hyperlinks handled differently?
12. **Permissions:** file opened in a test environment without real data or credentials.

### 23.1. Benign test case

Use `=1+1` as a canary: if the spreadsheet shows the addition result, **formula evaluation occurred**. Use synthetic data and an isolated test workbook—**there is no need for formulas that access networks, files, or secrets** to test the text-versus-formula boundary.

A good test does not need to prove a specific formula can run OS commands. The primary objective is **preventing attacker text from becoming a spreadsheet formula**.

### 23.2. Checking XLSX text cells

When exporting XLSX:
- Read cell metadata via a spreadsheet library in tests.
- Assert user-input columns have **string cell type**, not formula.
- Open the workbook in the target app with canary `=1+1`.
- Confirm verbatim text display with no formula evaluation.
- Save and reopen to verify data fidelity.

## 24. Boundary test matrix

| Data or scenario | Test layer | Expected result |
| --- | --- | --- |
| Normal title | CSV export | Content preserved verbatim |
| Title `=1+1` | Formula policy | Not evaluated in target importer |
| Title `+1+1` | Formula policy | Tested per target application |
| Title `-1+2` | Formula policy | Not confused with numeric data |
| Title `@SUM(1,2)` | Formula policy | Handled per target spreadsheet |
| Title with space before `=` | Normalization | Does not bypass via trim |
| Title with tab/CR/LF | CSV structure/import | Schema preserved or rejected per policy |
| Title with Unicode whitespace | Consumer-specific | Test actual normalization/import |
| Title with comma | CSV delimiter | One field, no column split |
| Title with double quotes | CSV quoting | Escaped properly |
| Legitimate multiline title | CSV writer/import | Field boundary preserved when allowed by business |
| Negative numeric amount | Typed numeric data | Remains a valid number |
| Phone number starting with `+` | Text semantics | Preserves `+` and all digits |
| Code with leading zeros | Text semantics | Leading zeros not dropped |
| User-named header column | CSV/XLSX header cells | Not auto-evaluated |
| CSV with BOM | Encoding | BOM not treated as formula mitigation |
| CSV opened via double-click | Spreadsheet importer | Actual behavior tested |
| CSV imported via import wizard | Column type | Text typing verified |
| File saved and reopened | Round-trip | Does not revert to formula |
| CSV converted to XLSX | Converter | Text cells remain text |
| XLSX using `write_string` | Workbook writer | String cell type |
| XLSX mistakenly using `write_formula` | Workbook writer | Caught by review/tests |
| Title from database | Second-order injection | Policy still applied |
| Logs exported to CSV | Cross-sink flow | Structured logging and separate formula policy |
| User A exports tenant B data | Authorization | Denied |
| Oversized row export | Availability | Resource limits hold |
| CSV response with `Content-Disposition` | HTTP output | Valid header, not a formula policy |
| Different spreadsheet version | Regression | Consumer-specific tests re-run |

## 25. Applied scenario: customer support ticket report

A customer support system lets submitters set `subject` and `description`. Internal staff exports all tickets to CSV for analysis.

### 25.1. Initial design

```python
# Illustrates anti-pattern only.
def export_bad(tickets):
    result = "id,subject,description\n"
    for ticket in tickets:
        result += (
            ticket.id + "," +
            ticket.subject + "," +
            ticket.description + "\n"
        )
    return result
```

At least three flaws:
- No CSV writer; commas or newlines can corrupt structure.
- No formula policy on `subject` and `description`.
- May fail to verify which tickets the exporter is permitted to view.

### 25.2. Recommended design

1. **Authentication:** exporter is an authorized employee/role.
2. **Authorization:** export only tickets belonging to permitted tenants/groups and scope.
3. **Field selection:** never dump secrets, tokens, internal notes, or unauthorized PII.
4. **Typed schema:** `ticket_id` is an ID, `created_at` is a formatted timestamp, `subject` is text.
5. **Format choice:** for opening in Excel, prefer XLSX text cells; if CSV is mandatory, use a consumer-specific text policy.
6. **CSV writer:** accurately quote/escape delimiters, newlines, and double quotes.
7. **Formula policy:** prevent arbitrary text from becoming formulas; verify in target apps.
8. **Quotas:** row/field/byte limits, background export jobs, rate limits.
9. **HTTP/download:** header builder, fixed filename, private cache, file ACLs.
10. **Audit:** log export job ID and row count without logging raw contents.
11. **Regression:** test formula canaries and round-trips in the tools support staff actually use.
12. **Training:** instruct recipients not to enable external links/macros outside policy, without substituting training for export mitigation.

### 25.3. Code review questions

- Which principals can create or edit `subject`? Do staff members opening reports trust those principals?
- Why can a standard CSV writer still produce files with formula-like cells?
- If a column contains phone numbers `+84...`, should it be typed as number or text?
- If the system prepends an apostrophe, does it alter data and survive save/reopen?
- If reports are converted CSV → XLSX in another service, which component decides cell types?
- Are tenant-defined column names checked?
- When files are opened in two different spreadsheet applications, what must be tested?
- When system logs are exported to CSV, what earlier injection class must also be prevented?
- Why are authorization and secret redaction still needed once formulas are handled?
- If CSV safety cannot be guaranteed across every importer, how should the format and UX change?

## 26. Code review checklist: CSV formula injection

Before deploying an export feature:

1. **Who controls the data:** request, CRM, webhook, ticket, log, partner import, or server?
2. **Consumer:** machine reading CSV as data, or staff opening in spreadsheets?
3. **Spreadsheet/version/locale:** identified and tested in the target application?
4. **CSV writer:** standard serializer used with matching dialect, delimiter, newline, and encoding?
5. **Column set:** schema and data types defined for every field?
6. **Free text:** can values start with `=`, `+`, `-`, `@`, or characters affected by import normalization?
7. **Tab/CR/LF:** handled per contract without raw concatenation splitting records?
8. **Header row:** can column names come from input?
9. **CSV quoting:** is it mistakenly assumed to block formulas?
10. **Apostrophe/tab policy:** limitations and data changes documented, and tested in target importers?
11. **XLSX:** are user strings written as text cells without formula inference?
12. **Numeric/date:** validated for type and precision instead of letting importers guess numbers from text?
13. **Phone numbers/codes:** text semantics, leading zeros, and `+` preserved?
14. **Round-trip:** open, save, close, and reopen tested?
15. **Conversion:** do converters/ETLs infer types or create formulas post-export?
16. **Stored input:** is data fetched from DB/queue/logs re-evaluated at the export sink?
17. **Log flow:** are log forging and formula injection handled separately?
18. **Access control:** is the user authorized to export/receive those exact records and fields?
19. **HTTP delivery:** do `Content-Disposition`, content type, caching, and filename follow policy?
20. **Sensitive data:** are secrets, tokens, and unauthorized PII excluded before export?
21. **Limits:** are rows, columns, bytes, field lengths, concurrency, and retention bounded?
22. **Tests:** writer/schema unit tests, importer integration tests, and post-upgrade regressions?
23. **Operational docs:** are modified fields under text markers and proper import steps documented?
24. **No inflated impact claims:** does reporting distinguish formula evaluation from macro/RCE/exfiltration?

This checklist cannot be answered by a single **"CSV escaped"** checkbox. Verify **what cell type data becomes inside the spreadsheet**.

## 27. Misconceptions to avoid

**"CSV is plain text, so nothing can execute."** — CSV itself is text, yet **importing software** can treat values as formulas. The new sink creates execution semantics.

**"Surrounding with double quotes makes it safe."** — Double quotes solve CSV delimiters, not text cell typing.

**"Any string starting with equals definitely runs OS code."** — Incorrect. Distinguish formula parsing, formula capabilities, app warnings, and actual privileges.

**"Prepending a tab or apostrophe is a standard fix for every tool."** — No universal guarantee exists; test especially after save/reopen.

**"Blocking all negative numbers removes the risk."** — Breaks legitimate data and misses other surfaces. Use typed schemas.

**"Data from the database is already sanitized."** — Data may have originated from users and only been protected at an earlier SQL sink. Export sinks need their own policy.

**"Switching to XLSX makes it automatically safe."** — Only safe when **writing explicit cell types** and disallowing arbitrary formulas through other APIs.

**"Excel's security warnings are enough."** — Warnings and defaults vary by version, environment, and user choice. Primary defense belongs in the output pipeline.

## 28. Summary

**CSV formula injection** occurs when text from low-trust sources is **interpreted by spreadsheet software as a formula** after CSV export. It is a common **second-order injection**: data stored safely in a DB or logs and serialized cleanly to CSV gains new semantics when opened in a spreadsheet.

Distinguish **CSV quoting/escaping** (protecting columns and rows) from **spreadsheet cell-type policy** (protecting text from formula interpretation). Leading prefixes such as `=`, `+`, `-`, `@`, and whitespace/control variants must be accounted for, yet **no single character list or apostrophe guarantees safety across all Excel/Calc/Sheets versions and save/reopen cycles**.

When the goal is viewing data in Excel, prefer **XLSX with untrusted fields written as text cells**. When CSV is unavoidable, define the **consumer and dialect**, use a standard CSV writer, enforce schema validation, apply a tested text-handling strategy, and run integration/round-trip tests. Never let a formula appear simply because a user was allowed to edit a description field.

Finally, formula defense does not replace **authorization, log record safety, secret hygiene, report download permissions, and resource limits**. A report with valid cell types can still leak data if exported beyond authorized scope.

The single most important question during code review: **"When a user-controlled text field passes through CSV export and is opened in a real spreadsheet, does it remain *text*, or is it promoted to a *formula* — and have we verified that even after saving and reopening?"**
