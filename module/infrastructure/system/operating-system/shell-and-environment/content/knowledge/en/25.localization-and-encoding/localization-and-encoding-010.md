# Setting Stable Data Formats for Automation

A script runs cleanly on the author's laptop yet fails in CI: `04/12/2026` is parsed as month/day instead of day/month; `1,234` is read as `1.234`; Vietnamese CSV loses diacritics; or a tool prints `Processing...` and breaks the downstream JSON reader. These failures rarely stem from wrong arithmetic—they happen because **outputs lack a stable data contract** across processes, shells, operating systems, and locales.

In the **Localization and Encoding** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module (mastering command-line environments, quoting, environment variables, I/O streams, pipelines, and exit codes across Bash/PowerShell), this lesson shows how to establish and verify **machine-readable interchange formats** rather than relying on how terminals render text for humans. Scope covers language/locale, encoding, Unicode, separators, timestamps, schema versioning, stdout/stderr, exit codes, and execution across SSH, CI, containers, and Windows.

After this lesson, you will be able to:

- Define an explicit **data contract** for both producer and consumer covering schema, data types, encoding, line endings, time, and errors.
- Separate **data values** from text formatted for display under a user's locale.
- Control `LANG`/`LC_*` on Unix, cultures in .NET/PowerShell, and `chcp` limits in CMD.
- Choose JSON, JSON Lines, CSV/TSV, or NUL-delimited records based on real data-handling needs.
- Ensure UTF-8, BOM, CRLF/LF, and Unicode work cleanly across cross-platform tools.
- Emit structured data on **stdout**, route diagnostics to **stderr**, and check exit statuses rather than parsing greeting banners.
- Verify contracts against edge cases: commas, quotes, newlines, emojis, decimals, timezones, empty strings, and malformed records.

## 1. Stable Formats Do Not Mean Every Machine Uses the Same UI Language

**Machine-readable data** needs uniform rules so receivers reconstruct exact values. **Human display**, meanwhile, can stay localized:

| Logical value | Human display | Stable interchange |
| --- | --- | --- |
| Decimal one thousand point five | `1.000,5` or `1,000.5` | JSON number `1000.5` |
| Instant with timezone | `04/12/2026 09:30` | `2026-12-04T02:30:00Z` (if truly that UTC instant) |
| Boolean true | `Có`, `Yes`, `True` | JSON boolean `true` |
| List of three files | Aligned terminal table | JSON array or schema-typed JSONL records |
| Operation error | Description in user's language | Error code, exit status, and separate diagnostic message |

The two time strings above represent the same instant **only when** `09:30` is in UTC+07:00. Without knowing the timezone, never blindly attach `Z` to local date-times.

A program can display Vietnamese messages and decimal commas in the UI while **still** exchanging standard JSON with another program. You do not need to force every human user into English; **separate presentation localization from interchange serialization**.

## 2. What Does a Data Contract Include?

Specify the interface before writing commands:

| Component | Questions to answer |
| --- | --- |
| Format | JSON document, JSON Lines, headered CSV, TSV, or binary framing? |
| Schema | Field names, types, required fields, nulls, and version |
| Encoding | UTF-8? BOM or no BOM? How are invalid bytes handled? |
| Record boundary | Single document, one record per line, or length-prefixed records? |
| Delimiter/escaping | How are commas, tabs, quotes, backslashes, and newlines represented? |
| Date/time | UTC or offset; ISO 8601/RFC 3339; second/millisecond precision |
| Number | Integer or decimal; dot or comma; precision bounds |
| Ordering | Must records be ordered; need stable sort and tie-breaker keys? |
| Streams | Does stdout hold data exclusively? Does stderr hold logs/errors? |
| Exit status | Does `0` mean success? How are partial failures signaled? |
| Evolution | Adding fields, renaming fields, backward/forward version compatibility? |

Minimal contract example:

```text
Command: report-tool --format=jsonl
stdout: UTF-8, no BOM, strictly one JSON object per line
fields: schema_version (integer), id (string), size_bytes (integer)
stderr: UTF-8 diagnostic text, never mixed into stdout
exit code: 0 success; 2 invalid input; other nonzero on error
time fields: ISO 8601 with explicit offset, UTC preferred
```

This is an **illustrative contract**, not a specification for an existing binary. What matters is that **both sides agree on one contract and test it against real bytes**.

## 3. Data Layer, Formatting Layer, and Presentation Layer

```mermaid
flowchart LR
    A["Source: typed objects/values"] --> B["Normalize schema and validate"]
    B --> C["Serialize: JSON/CSV/..."]
    C --> D["Encode to UTF-8 bytes"]
    D --> E["stdout / file / network"]
    E --> F["Decode UTF-8"]
    F --> G["Parse and validate schema"]
    G --> H["Consumer processes typed objects"]
    H --> I["Format for human viewer per locale"]
```

Common bugs occur when skipping layers: feeding `Format-Table` output into CSV consumers, parsing dates using default process locale, or using `split(',')` on CSV rows whose fields contain commas.

**Principle:** *serializing* turns values into rule-bound interchange representations; *formatting* renders readable text for humans. A pretty terminal table **is not** a stable interchange protocol.

## 4. Locale Can Change the Output of the Same Command

Locale encompasses rules for language, string collation, number formatting, date/time formatting, and character handling. On many Unix/Linux hosts, these environment variables apply:

| Variable/category | Common effect |
| --- | --- |
| `LANG` | Default locale when no category-specific override exists |
| `LC_ALL` | Overrides locale categories in many POSIX implementations |
| `LC_NUMERIC` | Decimal separator and digit grouping |
| `LC_TIME` | Month/weekday names and time formatting |
| `LC_COLLATE` | String comparison/sorting order |
| `LC_CTYPE` | Character classification and multibyte handling |
| `LC_MESSAGES` | Message language for localization-enabled programs |
| `TZ` | Time zone rules for supporting processes/tools |

Bash inspection example:

```bash
printf 'LANG=%s\n' "${LANG-unset}"
printf 'LC_ALL=%s\n' "${LC_ALL-unset}"
printf 'LC_NUMERIC=%s\n' "${LC_NUMERIC-unset}"
printf 'TZ=%s\n' "${TZ-unset}"
locale
```

`locale` is standard on most POSIX/Linux systems, though capabilities and installed locales **vary across OSes and containers**. It may print system paths/customizations; never dump entire environments when debugging CI logs containing secrets.

## 5. Scope Locale to a Single Command Only When Needed

To enforce fixed byte-order sorting for a **specific suitable task**:

```bash
LC_ALL=C sort input.txt
```

In Bash, `NAME=value command` sets the variable for that invocation (and its children per shell rules), rather than forcing the entire terminal session to switch locales.

Contrast with:

```bash
export LC_ALL=C
sort input.txt
```

The second affects subsequent commands in the **same shell process** until changed or unset, potentially altering messages, sorting, regexes, and Unicode handling.

**`LC_ALL=C` is not right for all multilingual data.** It helps with byte/ASCII comparisons and formatting in specific tools, yet lacks full Unicode behavior across APIs. When UTF-8 and stable locale are needed, use an **actually installed UTF-8 locale**, such as `C.UTF-8` on supporting systems, rather than assuming it exists on every machine.

## 6. Stable Data Formats Must Be Independent of Translated Messages

An anti-pattern script relies on prose text:

```bash
# FRAGILE: tool text can change across locales and versions.
# if my-tool --status | grep -q 'Success'; then ...
```

When another language is configured, the app may print `Thành công` or `Succès` instead of `Success`. Regardless of which word you grep, human text can also shift across tool versions.

Prefer this hierarchy:

1. **Exit status** when asking simply whether an action succeeded or failed.
2. **Machine-readable flags** such as `--json`/`--format=csv` when actually supported by the tool.
3. **APIs or libraries** returning structured values for rich schemas.
4. If forced to parse text, pin version, locale, escaping, error detection, and test thoroughly; treat it as lower-reliability.

Never assume `--json` or `--quiet` exists on every tool: check `--help` and the contract of the **exact executable/version** running.

## 7. `LC_ALL=C` and `C.UTF-8` Solve Different Goals

Key distinction when building pipelines handling filenames or Vietnamese text:

| Goal | Viable choice | Watch out for |
| --- | --- | --- |
| Deterministic byte/ASCII sort | `LC_ALL=C` where tool supports | Lacks full Unicode rules for many operations |
| Programs needing Unicode/UTF-8 | Installed UTF-8 locale, e.g., `C.UTF-8` | Not every Unix system ships that locale name |
| Language-independent timestamps | Explicit format, UTC/offset | Do not rely on default `date` formatting |
| App-to-app JSON/CSV exchange | Serializer with UTF-8 and explicit schema | Locale never replaces a data specification |

Check installed locales:

```bash
locale -a
```

If a minimal container only has `C` and `POSIX`, setting `LANG=vi_VN.UTF-8` will not conjure that locale into existence. Provision locales via the image/OS mechanism, or use Unicode libraries/serializers independent of human locale formatting.

**Never set `LC_ALL=C` globally to patch one command**, as programs needing accented letters and graphemes will change behavior. Isolate each concern separately: encoding, collation, numeric culture, or timezone.

## 8. UTF-8 Is the Common Interchange Choice, Yet Specify Bytes Explicitly

Unicode defines characters and code points; **UTF-8** encodes code points into bytes. Examples:

| Character | Unicode code point | UTF-8 bytes (hex) |
| --- | --- | --- |
| `A` | U+0041 | `41` |
| `é` | U+00E9 | `C3 A9` |
| `€` | U+20AC | `E2 82 AC` |
| `😀` | U+1F600 | `F0 9F 98 80` |

A code point spans **1–4 UTF-8 bytes**. A user-perceived grapheme can combine **multiple code points** (e.g., base letter + combining mark). Therefore:

- **Byte length** does not equal code point count.
- **Code point count** does not equal grapheme count.
- **Visible character count** does not equal terminal column width.

When logging, slicing strings, aligning tables, or enforcing protocol byte limits, know **which unit** you are measuring. Never slice UTF-8 at arbitrary byte offsets expecting valid text.

## 9. Output Encoding Must Be Chosen Where Serialization or File Writing Occurs

A data-producing tool typically follows:

```text
in-memory object/string
  -> serializer
  -> bytes via encoder (UTF-8)
  -> stdout/file/socket
  -> consumer decoder (UTF-8)
  -> parser -> object
```

If the producer writes UTF-8 while the consumer reads an ANSI code page, accented characters break. If the producer writes UTF-16LE while the consumer expects UTF-8, JSON/CSV parsers fail at byte zero.

**You cannot fix encoding bugs by changing the terminal font.** Fonts control **glyph rendering**, whereas encoding controls **byte interpretation**. A terminal missing an emoji glyph may still receive valid UTF-8; conversely, a rich font cannot undo mis-decoded bytes.

In a data contract, specify at least `encoding=UTF-8` and invalid-byte handling: **reject**, replace invalid characters, or decode under another mutually agreed codec. For machine-readable data, **rejecting rather than silently replacing** surfaces errors early.

## 10. BOM: Leading Marker Bytes Can Break Machine Protocols

Some Unicode files begin with a **byte order mark (BOM)**:

| Encoding/BOM | Typical leading bytes |
| --- | --- |
| UTF-8 BOM | `EF BB BF` |
| UTF-16 little-endian BOM | `FF FE` |
| UTF-16 big-endian BOM | `FE FF` |
| UTF-8 without BOM | No BOM prefix |

In UTF-8, a BOM is unnecessary for byte ordering. Some consumers tolerate UTF-8 BOMs, while many parsers/protocols require byte zero to be `{`, `[`, or another valid token. **UTF-8 without BOM** is usually best for JSON Lines, scripts, and cross-platform interchange.

Not all software handles `EF BB BF` uniformly: some tools strip it silently while others keep `U+FEFF` inside the data.

If integration with a legacy app mandates a BOM (e.g., an older CSV importer), document **that exception in the contract** and test it, rather than altering the default across your whole pipeline.

## 11. PowerShell 5.1 and PowerShell 7+ Have Different Encoding Defaults

In **Windows PowerShell 5.1**, several file-output cmdlets default to **UTF-16LE with BOM** (such as `Out-File` and `>` redirection in ordinary contexts). `Set-Content` and `Export-Csv` have distinct defaults/options—never assume every cmdlet uses the same codec.

In **PowerShell 7+**, many text cmdlets default to **UTF-8 without BOM**. Thus the exact same command:

```powershell
'Xin chào' | Out-File -LiteralPath './demo.txt'
```

can write **different bytes** across versions if encoding is omitted. This is a behavioral illustration; you do not need to run it if you do not want to create a file.

To write **BOM-less** UTF-8 consistently on both Windows PowerShell 5.1 and PowerShell 7+ via .NET:

```powershell
$utf8NoBom = [System.Text.UTF8Encoding]::new($false)
$target = Join-Path (Get-Location) 'demo-output.json'
$payload = '{"message":"Xin chào","count":2}'

[System.IO.File]::WriteAllText(
    $target, $payload + "`n", $utf8NoBom
)
```

This **writes a file in the CWD** and overwrites if present; test only in a temporary directory you own. In PowerShell double-quoted strings, **backtick** followed by `n` emits a newline—specifically **LF**, not CRLF.

When passing `-Encoding utf8`, verify the runtime: in Windows PowerShell 5.1 it typically writes **UTF-8 with BOM**, whereas in PowerShell 7+ `utf8` typically writes UTF-8 without BOM. Never equate a parameter name with identical byte output across versions.

## 12. Console Encoding Is Not File Encoding

On Windows, three concepts are often conflated:

1. **File encoding** chosen by application/file APIs.
2. **Process communication encoding** across stdin/stdout per PowerShell or runtime conversions.
3. **Console code page and display capability** of the terminal/console host.

CMD provides:

```bat
chcp
rem chcp 65001
```

`chcp 65001` requests UTF-8 as the active console code page in supporting environments, yet **does not force every app to write UTF-8 files**, reconfigure all runtime Unicode settings, or make legacy native tools handle Unicode properly.

In PowerShell, `[Console]::InputEncoding`, `[Console]::OutputEncoding`, and `$OutputEncoding` serve distinct roles depending on host/runtime; `$OutputEncoding` primarily governs how PowerShell encodes text passed into **native process stdin** in applicable contexts.

Never tweak system console code pages or global variables to fix a mis-decoded JSON file. Inspect **the file's bytes** and **the consumer's actual decoder** first.

## 13. LF and CRLF: Standardize Protocol Newlines

Two common line endings:

| Name | Hex bytes | Where commonly seen |
| --- | --- | --- |
| LF | `0A` | Unix/Linux, many interchange protocols |
| CRLF | `0D 0A` | Traditional Windows text files, certain protocol standards |

In text files, newlines **separate lines**. In JSON Lines, newlines serve as **record boundaries**. If a consumer strips only LF and leaves trailing CR behind, key lookups or validation can break.

Adopt an explicit policy: e.g., `line_ending=LF` for JSONL in repos/CI, `encoding=UTF-8`, **one complete JSON object per line**, each terminated by LF. For CSV, parsers must obey quoted-field rules because **newlines can appear inside quoted fields**.

Never convert CRLF to LF via blind byte replacement on binary files, non-UTF-8 encodings, or signed/hashed files prohibiting edits. When normalization is needed, perform it at the **format-aware parse and serialize layer**.

## 14. JSON: Typed Values and Locale-Independent Syntax

JSON strictly distinguishes string, number, boolean, null, array, and object:

```json
{
  "schema_version": 1,
  "id": "vn-001",
  "name": "Cà phê sữa",
  "size_bytes": 1234,
  "ratio": 0.75,
  "active": true,
  "deleted_at": null,
  "tags": ["bán hàng", "quý 4"]
}
```

In JSON:

- Numbers like `0.75` use a **decimal point**, never `0,75`.
- Booleans are `true`/`false`, not strings `"true"`.
- `null` differs from empty string `""`, numeric `0`, and missing properties.
- Strings are double-quoted with standard escapes `\"`, `\\`, `\n`, etc.
- Unicode can be encoded directly as UTF-8 or JSON-escaped; both yield equivalent values after parsing.

**Never assemble JSON via string concatenation**:

```bash
# WRONG when name contains quotes, backslashes, or control characters:
# printf '{"name":"%s"}\n' "$name"
```

Always use a **serializer** handling escaping and types. In Bash, invoke a JSON-capable language/library or tools like `jq` **when installed**; `printf` itself is not a JSON encoder.

## 15. JSON Lines (NDJSON): One Record Per Line

JSON Lines works well for streaming multi-record outputs:

```jsonl
{"schema_version":1,"id":"a","size_bytes":1024}
{"schema_version":1,"id":"b","size_bytes":2048}
{"schema_version":1,"id":"c","size_bytes":0}
```

Example contract:

1. Every non-empty line is **one complete JSON value**; here an **object** is mandated.
2. Every record uses **UTF-8 without BOM**.
3. Records are delimited by **LF**.
4. Never print progress, banners, warnings, or stack traces to stdout.
5. On invalid input, producer exits **nonzero** with diagnostics on stderr; handling of already-emitted partial output must be specified.

Advantage: consumers parse **line by line** without loading the whole file into RAM. However, it is **not a single JSON document**: passing three consecutive lines to a single-document JSON parser fails with `Extra data` or similar.

When `name` contains a newline, the JSON serializer escapes it to `\n` (literal backslash and `n`) inside the serialized string rather than breaking into a **new physical line**. Injecting raw newlines into JSON strings breaks the JSONL contract.

## 16. CSV: Cannot Be Reliably Parsed with `split(',')`

CSV typically has a header line followed by records:

```csv
id,name,amount
a,"Hà Nội, Việt Nam",12.50
b,"Tên có ""nháy kép""",0.75
c,"Dòng 1
Dòng 2",10.00
```

Per CSV dialects, fields containing commas must be quoted, inner double quotes escape as `""`, and quoted fields may contain **real newlines**.

Therefore:

```text
line.split(',')
```

is not a valid CSV parser. It breaks `"Hà Nội, Việt Nam"`, quoted-quote fields, and multi-line records.

When both sides adopt **RFC 4180 or a specific dialect**, specify delimiter, quoting/escaping, header presence, CRLF/LF, encoding, null/empty rules, and number/date formatting.

Some spreadsheet apps export CSV with `;` delimiters under decimal-comma locales. **Never assume CSV always uses commas**; state it in the contract.

## 17. TSV Does Not Automatically Solve Tabs and Newlines in Data

TSV separates columns by **tabs** and records by newlines:

```text
id<TAB>name<TAB>count
a<TAB>Alpha<TAB>2
b<TAB>Beta<TAB>3
```

`<TAB>` here is an **illustrative marker**, not a literal tab. When using TSV, specify what happens if `name` contains a tab or newline:

- Forbid and **validate/reject** invalid inputs?
- Apply a specific escape scheme?
- Or switch to JSON/CSV with explicit parsers and dialects?

TSV is handy when data is genuinely simple and strictly bounded. Calling it “safe because there are fewer commas” is insufficient: tabs, CR, LF, and nulls still cause bugs without explicit rules.

## 18. Filenames Need Safe Delimiters; Never Parse `ls` Output

On common Unix filesystems, filenames can contain **spaces, tabs, newlines, and special bytes**, excluding NUL; `/` is the path separator. Thus:

```bash
ls -l
```

is formatted for human eyes, **not as a safe record protocol**. Loops like `for file in $(ls)` trigger word splitting and globbing, mangling filenames.

In Bash on Unix, when streaming **filenames** through pipelines, use NUL record separators:

```bash
find . -type f -print0 |
while IFS= read -r -d '' file; do
    printf 'Found: <%s>\n' "$file" >&2
done
```

`find -print0` emits each path terminated by NUL; `read -d ''` is a Bash capability reading NUL-delimited records. This prevents splitting on spaces or newlines.

Printing filenames with newlines here is **for observation only**, not re-emitting a NUL protocol; to forward paths downstream, use `printf '%s\0' "$file"` per `printf` semantics and inspect actual bytes.

`NUL` excels for **Unix path streams**, though it does not replace JSON when typed fields, nested objects, or versioned schemas are required.

## 19. Choosing Formats by Data and Processing Needs

| Format | Advantages | Risks / contract requirements |
| --- | --- | --- |
| JSON document | Native primitives, nested objects, single complete document | Must buffer/parse whole document; standard JSON forbids comments |
| JSON Lines | Streams independent records; easy tool chaining | Needs clean line boundaries, no banners; define mid-stream error policy |
| CSV | Ubiquitous for reports and spreadsheets | Dialect, delimiter, quoting, nulls, headers, number formats, newlines |
| TSV | Readable when data lacks tabs/newlines | Must forbid/escape tabs, LF, CR; lacks native types |
| NUL-separated paths | Safe for Unix filenames with whitespace/newlines | Cannot embed NUL in Unix filenames; no JSON schema |
| Length-prefixed binary | Preserves arbitrary bytes without newline escaping | Must define endianness, framing, version, memory bounds |

Pick JSON/JSONL for schema-driven cross-platform exchange. Pick CSV/TSV for flat tables with strict dialect parsers. Pick NUL specifically for **Unix pathname lists**. Never pick a format just because “it's easiest to `printf`” if consumers have to guess.

## 20. Integers, Decimals, and Precision Are Not Mere Locale Details

Questions to decide upfront:

- Can `size_bytes` be negative? What is its maximum value?
- Does `amount` require exact decimal arithmetic for money, or approximate floats?
- Does the receiver use 64-bit integers, decimals, or JavaScript Numbers?
- Could huge values exceed the consumer's **safe integer precision**?

Example:

```json
{
  "size_bytes": 1234567890123,
  "ratio": 0.875,
  "currency": "VND",
  "amount_minor": 125000
}
```

Here `amount_minor` is defined as an **integer count of minor currency units per contract**, without assuming every currency has two decimal places. Always declare units and scale explicitly.

JSON numbers are locale-independent in syntax, yet **parsers are not required to preserve infinite integer precision**. Consumers decoding into IEEE-754 doubles lose precision on large integers beyond the safe-integer range.

When cross-language exact decimal precision is required, consider **integer + scale** or validated **canonical decimal strings** such as `"1250.50"`, explicitly specifying dot decimal and no thousands separators.

## 21. Locale-Formatted Numbers Are Not an Interchange Protocol

Across locales, the exact same number may display as:

```text
vi-VN (illustrative): 1.234,50
en-US (illustrative): 1,234.50
canonical decimal:    1234.50
```

Never write a parser that says:

```text
remove all commas, then parse as decimal
```

because in `1.234,50` the comma is the decimal separator, whereas in `1,234.50` the comma is the thousands separator.

Instead, the **producer** emits an agreed canonical format (e.g., JSON number `1234.5` or canonical decimal string), and the **consumer** parses per contract. Apply UI locale formatting only at display time.

.NET/PowerShell example parsing **under invariant culture**:

```powershell
$culture = [System.Globalization.CultureInfo]::InvariantCulture
$number = [decimal]::Parse(
    '1234.50',
    [System.Globalization.NumberStyles]::Number,
    $culture
)

$number.ToString(
    '0.00', [System.Globalization.CultureInfo]::InvariantCulture
)
```

This performs **explicit decimal parsing and formatting**; to disallow thousands separators or tighten input grammar, restrict `NumberStyles` and add schema validation rather than assuming `Number` permits only what you expect.

## 22. Stable Timestamps: UTC or Explicit Offsets

`04/12/2026 09:30` omits critical information: locale decides day/month order, timezone is unknown, and in DST-observing zones some local wall times repeat or never exist.

Protocols should choose:

```text
2026-12-04T02:30:00Z
2026-12-04T09:30:00+07:00
```

Both denote **the exact same instant** (for UTC+07:00), though not every instant in every region forever stays at a fixed 7-hour shift.

Rules:

- Use **ISO 8601/RFC 3339** with explicit offset or `Z` (UTC) for interchange timestamps.
- Agree on fractional-second precision (e.g., 3 or 6 digits) and rounding rules.
- Use `Z` only when the timestamp has actually been converted **to UTC**.
- For **calendar dates** without time of day, use `YYYY-MM-DD` and document it as a date, not a UTC instant.
- When regional schedules depend on future local rules, store the **timezone ID** alongside offsets, because offsets do not encode future DST transitions.

Never emit localized month names (`Dec`/`Tháng 12`) or ambiguous abbreviations (`CST`) in machine data.

## 23. Bash: Printing Deterministic Timestamps

Where `date` supports standard UTC options:

```bash
date -u '+%Y-%m-%dT%H:%M:%SZ'
```

`-u` requests UTC; the format string picks numeric year-month-day hour:minute:second rather than locale defaults. While this basic format is widespread on Unix, `date` implementations vary on extended flags.

When retaining offsets, `%z` typically prints `+0700` **without a colon**, differing from RFC 3339's `+07:00`. For strict protocols, use a datetime API supporting RFC 3339 natively rather than blindly injecting `%z` and assuming universal compliance.

When receiving user-entered date-times, determine their source timezone before converting to UTC. Never “fix” local strings by tacking `Z` onto the end.

## 24. PowerShell: Formatting Timestamps with `InvariantCulture`

Windows PowerShell 5.1 and PowerShell 7+ provide .NET `DateTimeOffset`:

```powershell
$nowUtc = [System.DateTimeOffset]::UtcNow
$nowUtc.ToString(
    'o', [System.Globalization.CultureInfo]::InvariantCulture
)
```

The round-trip `'o'` format for `DateTimeOffset` emits date, time, and explicit offset (typically `+00:00` for UTC), producing an ISO 8601 string preserving offset per contract.

If receivers require `Z` instead of `+00:00`, specify the **canonical format** in serializers/parsers rather than blindly rewriting `+00:00` across arbitrary inputs.

In PowerShell:

```powershell
$nowUtc.ToString('d')
```

outputs a **human date formatted under current culture**, not a machine-readable `YYYY-MM-DD`. Use explicit formats and invariant culture at interchange boundaries; localize only at human presentation.

## 25. Sorting and Collation: “Right Order” Must Be Defined

A set of strings:

```text
a
A
á
b
10
2
```

sorts differently depending on byte order, cultural collation, case-insensitive comparison, or numeric “natural sort”.

In Bash, when data genuinely requires **fixed byte order**:

```bash
LC_ALL=C sort input.txt
```

Note that UTF-8 byte order **is not** Vietnamese dictionary order for human readers. In PowerShell, `Sort-Object` follows runtime culture/comparison rules; never assume it matches GNU coreutils `sort` or a database collation.

To make a pipeline reproducible:

1. Define the **sort key** and its data type.
2. Choose the **comparer/collation**: ordinal/byte, culture-specific, or numeric.
3. Specify **ascending/descending**, null handling, and case sensitivity.
4. Add a **tie-breaker key** for determinism.
5. Never rely on filesystem/API enumeration order unless guaranteed by contract.

For example, sort financial reports internally by stable `id`, not by translated titles; the UI can re-sort by user language for display.

## 26. Unicode Normalization: Visually Identical Strings Can Differ in Bytes

The character `é` can be encoded as:

- **NFC**: one code point `U+00E9`.
- **NFD**: `U+0065` plus combining acute accent `U+0301`.

Both render identically while having **different UTF-8 bytes and lengths**. This impacts ID comparisons, filenames, checksums, signatures, and lookup keys.

In PowerShell/.NET:

```powershell
$composed = [string][char]0x00E9
$decomposed = "e$([char]0x0301)"

$composed.Length
$decomposed.Length
$composed.Normalize(
    [System.Text.NormalizationForm]::FormC
) -ceq $decomposed.Normalize(
    [System.Text.NormalizationForm]::FormC
)
```

This snippet only inspects strings without writing files. In .NET, `String.Length` counts **UTF-16 code units**, not graphemes; code points outside the Basic Multilingual Plane take two code units.

Protocols may mandate **NFC** on designated text fields when both sides agree. However, **never blindly normalize byte identifiers, hashes, digital signatures, paths, or tokens**, as normalization can alter values treated as distinct by the issuing system. OSes also enforce distinct filename normalization and case-folding rules.

## 27. Case Folding Differs from Naive Lowercasing

Never assume `ToLower()`, `-tolower`, or `tr '[:upper:]' '[:lower:]'` matches **Unicode case folding**. Case rules depend on locale, library version, and special characters.

When comparing **technical IDs** ASCII-case-insensitively, restrict to `[A-Za-z0-9_-]` and compare using explicit ASCII/ordinal rules. Never use “system-locale lowercasing” to normalize arbitrary IDs when international users can supply Unicode.

In PowerShell, many string operators default to case-insensitive matching while `-c...` variants (e.g., `-ceq`) are case-sensitive. Case sensitivity alone **is insufficient** for a byte-comparison contract; specify culture, Unicode normalization, and runtime too.

For sorting/validating human names, places, or vocabulary, use proper globalization libraries and preserve original data so users keep their true diacritics.

## 28. Keep stdout Clean: Data Is Data, Logs Are Logs

A CLI invoked by scripts should separate channels:

```text
stdout (1): committed JSONL/CSV for the consumer
stderr (2): debug/progress/error messages
exit status: success or failure
```

Poor design:

```text
Processing 3 records...
{"id":"a","count":2}
{"id":"b","count":3}
Done.
```

When a consumer expects JSONL, `Processing...` and `Done.` **are not JSON records**, breaking the contract.

Right design:

```text
stdout:
{"id":"a","count":2}
{"id":"b","count":3}

stderr:
INFO processing 2 records
INFO done
```

Not every message on stderr is an error. `stderr` is the diagnostic channel carrying progress or warnings; failures should be communicated via **exit status** and/or structured error records per protocol.

If a consumer requires **zero bytes** on stdout upon failure, buffer/serialize to a temp file, validate, and emit atomically where supported; streaming records directly cannot retract bytes already sent before an error occurs.

## 29. Bash: Redirecting stderr and Checking Exit Statuses

Pipeline example using `jq` if installed:

```bash
# Sample stdin data; jq is an optional pre-installed tool.
printf '%s\n' '{"id":"a","count":2}' |
    jq -e '.count >= 0'
```

`jq -e` follows specific exit-status rules; check docs for your installed version in CI. To catch errors **both upstream and downstream** in Bash:

```bash
set -o pipefail
producer_command | consumer_command
rc=$?
printf 'Pipeline status=%s\n' "$rc" >&2
```

`producer_command` and `consumer_command` are placeholders, not built-in commands. `pipefail` is a Bash (and selected shells) feature, **not guaranteed in POSIX `sh`**; know your shell's exit-code rules when multiple stages fail.

**Never blindly use `2>&1`** to merge logs into a JSONL stream, as text logs corrupt JSON parsing:

```bash
# Anti-pattern illustration:
# producer_command 2>&1 | json_consumer
```

Keep stderr separate or route it to a managed log file, and verify pipeline exit codes.

## 30. PowerShell: Internal Object Pipelines Differ from Native stdout

In PowerShell:

```powershell
[pscustomobject]@{ Id = 'a'; Count = 2 } |
    Select-Object Id, Count |
    ConvertTo-Json -Compress
```

Stages before `ConvertTo-Json` pass **.NET objects**; `ConvertTo-Json` serializes objects into a **JSON string** on the Success output stream.

When emitting data for files or external consumers, **never place `Format-Table` before a serializer**:

```powershell
# WRONG goal:
# Get-Process | Format-Table Name, Id | ConvertTo-Json
```

`Format-Table` emits **display-formatting objects**, not process records with your expected `Name`/`Id` schema.

Similarly, `Write-Host` targets the host/information stream rather than primary data output. `Write-Output`/expressions emit to Success; `Write-Error` and `Write-Warning` use separate diagnostic streams. When mixing with native executables, handle encoding, argv, and `$LASTEXITCODE` explicitly.

## 31. Python Producer Emitting Stable UTF-8 JSONL

A producer must avoid host default encodings and newlines. Example `emit_records.py` (created by the learner **in a test folder**, not pre-bundled):

```python
#!/usr/bin/env python3
import json
import sys
from datetime import datetime, timezone

def main():
    if not hasattr(sys.stdout, "reconfigure"):
        raise RuntimeError("Requires Python 3.7+ with stdout reconfigure support")

    sys.stdout.reconfigure(
        encoding="utf-8", errors="strict", newline="\n"
    )

    timestamp = (
        datetime.now(timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )
    records = [
        {"schema_version": 1, "id": "a", "name": "Cà phê", "size_bytes": 12},
        {"schema_version": 1, "id": "b", "name": "Đường, sữa", "size_bytes": 34},
    ]

    for record in records:
        record["created_at"] = timestamp
        serialized = json.dumps(
            record, ensure_ascii=False, separators=(",", ":"),
            allow_nan=False,
        )
        sys.stdout.write(serialized + "\n")

    print(f"INFO emitted {len(records)} records", file=sys.stderr)
    return 0

if __name__ == "__main__":
    sys.exit(main())
```

Explanation:

- `json.dumps` is the **serializer**, automatically escaping quotes, backslashes, newlines, and control characters.
- `ensure_ascii=False` writes Vietnamese characters directly in UTF-8 instead of forcing `\u...` escapes; both decode to identical values.
- `separators=(",", ":")` trims unnecessary whitespace; `allow_nan=False` rejects non-standard NaN/Infinity numbers.
- `stdout.reconfigure` enforces strict UTF-8 with **LF**; `Z` is attached only after generating UTC time.
- Progress logs go to **stderr**, keeping stdout clean JSONL.

This assumes **Python 3.7+** where stdout is a `TextIOWrapper` supporting `reconfigure`. Embedded runtimes or notebooks may wrap stdio; for absolute byte control, write directly to the binary stream via `encode('utf-8', 'strict')` with explicit flushing and error handling.

## 32. Python Consumer Validating Each JSONL Record Before Aggregating

Test file `consume_records.py`:

```python
#!/usr/bin/env python3
import json
import sys

def main():
    if not hasattr(sys.stdin, "reconfigure"):
        raise RuntimeError("Requires Python 3.7+ with stdin reconfigure")
    sys.stdin.reconfigure(
        encoding="utf-8", errors="strict", newline="\n"
    )

    total_bytes = 0
    count = 0
    try:
        for line_number, raw_line in enumerate(sys.stdin, start=1):
            if not raw_line.endswith("\n"):
                raise ValueError(f"line {line_number}: missing trailing LF")
            if raw_line.endswith("\r\n"):
                raise ValueError(f"line {line_number}: contract requires LF, not CRLF")
            if len(raw_line) > 1_000_000:
                raise ValueError(f"line {line_number}: record too long")

            record = json.loads(raw_line)
            if not isinstance(record, dict):
                raise ValueError(f"line {line_number}: expected JSON object")
            version = record.get("schema_version")
            if type(version) is not int or version != 1:
                raise ValueError(f"line {line_number}: unsupported version")

            record_id = record.get("id")
            size = record.get("size_bytes")
            if not isinstance(record_id, str) or not record_id:
                raise ValueError(f"line {line_number}: invalid id")
            if type(size) is not int or size < 0:
                raise ValueError(f"line {line_number}: invalid size_bytes")

            total_bytes += size
            count += 1
    except (UnicodeError, json.JSONDecodeError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    print(json.dumps(
        {"schema_version": 1, "count": count, "total_bytes": total_bytes},
        separators=(",", ":"), allow_nan=False,
    ))
    return 0

if __name__ == "__main__":
    sys.exit(main())
```

The consumer emits the summary **only after all records validate**, preventing silent partial-success reports. `type(size) is int` intentionally **rejects booleans** because in Python `bool` subclasses `int`; `isinstance(size, int)` alone would accept schema-invalid `true`.

**Study-sample limitation:** `len(raw_line)` measures length **after decoding**, without bounding pre-allocated input bytes. For huge untrusted streams, use a bounded binary frame reader, cap total record counts, and handle allocation/IO errors. This snippet also validates only fields needed for the calculation, not timestamps or extra properties.

## 33. Running Producer–Consumer Without Polluting stdout

Once both Python files exist in your test folder:

```bash
set -o pipefail

python3 emit_records.py | python3 consume_records.py
rc=$?
printf 'Pipeline status=%s\n' "$rc" >&2
```

Data output from the consumer:

```json
{"schema_version":1,"count":2,"total_bytes":46}
```

The producer sends two JSON objects over stdout; the consumer validates and emits the summary. `INFO` on stderr may appear on screen yet **is never parsed as a record**.

Never merge diagnostics into JSON input:

```bash
# WRONG contract: producer stderr enters consumer stdin.
# python3 emit_records.py 2>&1 | python3 consume_records.py
```

When chaining producer and consumer, `pipefail` catches upstream failures in Bash instead of seeing only the last command's exit code. In POSIX `sh` lacking `pipefail`, use explicit mechanisms or run Bash per contract.

## 34. PowerShell: Writing BOM-Less UTF-8 JSONL with Explicit LF

PowerShell provides `ConvertTo-Json` to serialize each object, followed by .NET file APIs with explicit encoding:

```powershell
$records = @(
    [pscustomobject]@{
        schema_version = 1
        id = 'a'
        name = 'Cà phê'
        size_bytes = 12
    },
    [pscustomobject]@{
        schema_version = 1
        id = 'b'
        name = 'Đường, sữa'
        size_bytes = 34
    }
)

$lines = foreach ($record in $records) {
    ConvertTo-Json -InputObject $record -Compress -Depth 5
}

$utf8NoBom = [System.Text.UTF8Encoding]::new($false)
$payload = ($lines -join "`n") + "`n"
$target = Join-Path (Get-Location) 'records.jsonl'
[System.IO.File]::WriteAllText($target, $payload, $utf8NoBom)
```

`ConvertTo-Json -InputObject` serializes **each record individually**, rather than wrapping the whole collection in a JSON array. `-Compress` strips excess whitespace; it **does not set file encoding**.

`"`n"` in PowerShell represents LF. This **creates/overwrites `records.jsonl` in the CWD**; run only in an authorized test folder. For large datasets, stream record by record via a writer/encoder instead of building one huge string in RAM.

Special types like `DateTime`, `NaN`, nested `PSCustomObject`, and out-of-range numbers have serialization quirks that must be verified on the target PowerShell version. Too low a `-Depth` truncates nested structures; validate outputs with the real consumer parser.

## 35. PowerShell: Reading JSONL Without Feeding Whole Multi-Object Files to `ConvertFrom-Json`

In a **JSON Lines** file, each line is a separate JSON object; do not parse **all lines concatenated** as one single JSON document:

```powershell
$records = Get-Content -LiteralPath './records.jsonl' -Encoding UTF8 |
    ForEach-Object {
        if ([string]::IsNullOrWhiteSpace($_)) {
            throw 'JSONL must not contain blank lines'
        }
        $_ | ConvertFrom-Json -ErrorAction Stop
    }

$records | Select-Object id, size_bytes
```

This reads line by line and parses each record independently. It **does not verify** absence of BOM, invalid bytes, LF endings, or line-length limits before `Get-Content` decodes. When strict byte contracts matter, use `StreamReader` with strict `UTF8Encoding` or inspect raw bytes beforehand.

`size_bytes` from JSON maps to whichever numeric .NET type the parser selects; if downstream code requires `Int64` or explicit bounds, validate type and range.

`Get-Content -Encoding UTF8` differs in BOM/decoder behavior across runtimes; reading the script alone cannot prove inputs comply with **UTF-8 without BOM**. Use byte tests when BOMs are forbidden.

## 36. CMD Batch: Orchestrate Tools, Never Parse Complex Unicode Yourself

In Windows CMD, `set`, `for /f`, `type`, and redirection follow distinct parsing and code-page rules. Parsing CSV via `for /f "tokens=1,2 delims=,"` breaks on quoted commas or embedded newlines.

```bat
@echo off
setlocal

rem Boundary illustration only; NOT a valid CSV parser.
rem for /f "tokens=1,2 delims=," %%A in (records.csv) do ...

python emit_records.py
set "RC=%ERRORLEVEL%"

endlocal & exit /b %RC%
```

This pattern shows **CMD orchestrating** a program with a dedicated JSON serializer while **preserving its exit code**. It writes no files unless the invoked program does; the learner needs the script and interpreter available.

If stdout goes to a consumer, ensure batch `echo`, AutoRun banners, and tool logs never mix into JSONL. When invoking via `cmd /c`, never interpolate untrusted input into command strings: `&`, `|`, `%`, `^`, and quotes carry special shell meaning.

## 37. Environment Variables Help Select Formats, Yet Do Not Replace Serializers

Some runtimes offer variables controlling I/O or locale, e.g., Python:

```bash
PYTHONIOENCODING=utf-8 python3 emit_records.py
```

or Bash setting locale for one command:

```bash
LC_ALL=C sort input.txt
```

These affect only **supporting parts of that runtime/library**; setting a similarly named environment variable does not force arbitrary C++/Java/PowerShell/native tools to change encodings or schemas.

In modern Python, `PYTHONUTF8=1` or `-X utf8` enables UTF-8 mode (depending on version), yet **never replaces explicit encodings in file writes or serializers**. For cross-system compatibility, verify exact interpreter versions, environment variables, and CLI flags.

Furthermore, **never mutate persistent User/Machine environments to force formats across all processes** when only one job needs stability. Prefer CLI flags, serializer code, job config, and **process-scoped** environment settings.

## 38. Case Study: Decimal Numbers in CSV Change Meaning Between Two Hosts

**Context:** Machine A creates:

```csv
item,amount
coffee,"1,25"
milk,"2,50"
```

On a host using decimal commas, `"1,25"` may be read as one point two five if the importer uses that locale. On another host, the parser reads the string and interprets it differently or rejects it. **CSV has no inherent numeric type**: it holds only text and dialect rules.

Design fix:

1. Mandate `amount` as a **canonical decimal string** with `.` and no thousands separators, or switch to integer `amount_minor` with an explicit scale.
2. Use a real CSV writer with explicit delimiter/quoting; **never concatenate** `item,amount` when values may contain commas or quotes.
3. Consumer parses per invariant schema rather than receiver locale.
4. Test `0`, negatives (if allowed), large values, trailing zeros, leading `+`, and empty fields.

More strongly typed JSON alternative:

```json
{"item":"coffee","amount_minor":125,"currency":"TEST","scale":2}
```

`TEST` here is a synthetic unit code illustrating **`scale=2`**; it does not represent a real currency's rules. Real systems must specify currency units, precision, and rounding explicitly.

## 39. Case Study: Logs Mixed into JSONL Break CI Parsing

**Context:** a producer prints:

```text
INFO Starting...
{"id":"a","size_bytes":12}
INFO Done.
```

all to stdout. The consumer expects **every stdout line to be JSON** and fails on line 1.

Design fix:

- Use a JSON serializer for every record.
- Move `INFO` and warnings to stderr.
- Specify whether invalid inputs emit partial records and which exit code is returned.
- Ensure producer exits `0` only when the entire contract succeeds.
- Test the consumer directly with synthetic inputs including quotes, Unicode, escaped newlines, and invalid records.

Never work around it with `grep -v '^INFO'`: a valid message or JSON value could match that pattern, and a new error not starting with `INFO` will break the pipeline again.

## 40. Case Study: PowerShell Writes UTF-16LE When Consumer Requires UTF-8

**Context:** in Windows PowerShell 5.1, a script runs:

```powershell
'{"ok":true}' | Out-File -LiteralPath './result.json'
```

producing **UTF-16LE with BOM**. A consumer accepting only BOM-less UTF-8 JSON fails, even though the terminal displays the text cleanly.

Remediation steps:

1. Check the actual PowerShell version.
2. Inspect **leading file bytes**, not just editor rendering.
3. Serialize objects via a JSON serializer rather than formatting tables.
4. Write files using **`UTF8Encoding($false)`** or a verified compatible API.
5. Validate with the real consumer parser and schema checks.

Never just rename `.txt` to `.json`: file extensions change neither bytes nor content. Never add a BOM to “mark UTF-8” if the downstream contract forbids BOMs.

## 41. Case Study: Timezones Shift Dates in Periodic Reports

**Context:** a job sends:

```text
2026-12-04 00:30:00
```

with no offset. One remote consumer reads it as UTC; another local user reads it as local time. Daily rollups near midnight shift across dates.

Fix:

- For **event instants**, emit timestamps with `Z` or offset, e.g., `2026-12-04T00:30:00Z`.
- For **business dates**, pass a calendar `business_date` field alongside the **business timezone/calendar definition**, never treating UTC date as business date unconditionally.
- For intervals, specify inclusive/exclusive bounds, DST handling, and late-arriving data.
- Test with consistent clocks and timezone IDs; never assume regional calendars keep fixed offsets forever.

An event's UTC `occurred_at` and its calendar `business_date` carry **two distinct meanings** and should not be collapsed into one field.

## 42. Case Study: Unicode Normalization Breaks Signatures or Lookup Keys

**Context:** two files both display `Café`, yet one stores NFC `é` and the other stores NFD `e` + combining mark. Raw-byte hashes therefore differ.

Rules:

1. Never alter signed or hashed payloads after signing; consumers must verify **exact original bytes** per protocol.
2. If a contract mandates normalized text, normalize **before serialization and before signing** on permitted fields.
3. Never arbitrarily normalize paths, tokens, byte-semantic identifiers, or signed payloads.
4. Test NFC/NFD, ZWJ emojis, accented characters, and non-ASCII text.
5. Document whether ID comparisons are ordinal/byte or linguistic.

Locale sorting, Unicode normalization, and encoding are **three separate steps**: changing locale does not normalize strings; converting to UTF-8 does not make visually identical strings byte-equal.

## 43. Debug Bytes, Not Just Decoded Text

When suspecting BOM/CRLF/encoding bugs, inspect the leading bytes of a **non-sensitive test file** in PowerShell:

```powershell
$path = Join-Path (Get-Location) 'records.jsonl'
$stream = [System.IO.File]::OpenRead($path)
try {
    $buffer = New-Object byte[] 16
    $read = $stream.Read($buffer, 0, $buffer.Length)
    $bytes = if ($read -gt 0) {
        $buffer[0..($read - 1)]
    } else {
        @()
    }
    [BitConverter]::ToString([byte[]]$bytes)
}
finally {
    $stream.Dispose()
}
```

This **reads at most 16 bytes** and prints hex; if the file does not exist it throws an error—create a test file in an authorized directory. Leading `EF-BB-BF` suggests UTF-8 BOM; `FF-FE` suggests UTF-16LE BOM; `0D-0A` is CRLF.

On Unix, `od` inspects bytes:

```bash
od -An -tx1 -N 32 records.jsonl
```

**Never dump full bytes of logs/tokens/secrets** to debug encoding, because hex still exposes raw data. Test with a fixed synthetic record, bound byte counts, and restrict access to diagnostic outputs.

## 44. A Stable Format Alone Does Not Guarantee Fully Reproducible Output

Suppose two hosts both serialize JSON in BOM-less UTF-8. Outputs **can still differ in bytes** because:

- Producers embed **wall-clock timestamps** that differ across runs.
- File or record traversal order is unspecified.
- JSON key ordering differs unless serializers/structures enforce it.
- Decimals round under differing rules.
- Unicode strings differ in NFC/NFD.
- Files use LF vs. CRLF.
- One process receives different `TZ`/locale/config env vars.
- Embedded tool/module versions or random IDs differ.

For **reproducible builds / deterministic output**, freeze or explicitly inject every input:

```text
schema_version = 1
encoding = utf-8
bom = none
newline = LF
sort_key = id (ordinal ascending)
timestamp = injected value, not wall clock
decimal = integer + scale or canonical decimal
Unicode text = NFC on specified fields
runtime version = pinned and tested
```

That is an **illustrative contract**. When hashes or signatures cover JSON bytes, adopt a defined **canonical JSON** specification (key ordering, escaping, number serialization, etc.) rather than assuming `json.dumps(sort_keys=True)` or `ConvertTo-Json` emits identical bytes across all runtimes.

## 45. Schema Versioning and Forward Evolution

A valid JSONL stream today may gain fields tomorrow. Never silently change existing field semantics:

```json
{"schema_version":1,"id":"a","size_bytes":1024}
```

Suppose v2 adds `created_at` and turns `size_bytes` into `"1 KB"`. Changing **type and units** of an existing field breaks older consumers' calculations.

Clean evolution:

- Keep `size_bytes` as **integer bytes** if v1 promised that.
- Add `display_size` for human text without using it for arithmetic.
- Add `created_at` in an explicit offset timestamp format.
- Use `schema_version` so consumers detect breaking incompatibilities.
- Define **unknown-field** policy: ignore, warn, or reject?
- Specify required, optional, nullable, defaults, and migration rules.

**Never use translated UI text as field names**: pick stable technical keys like `size_bytes`, leaving `"Dung lượng"` to the UI.

## 46. CI Test Matrix for Stable Data Formats

| Test case | Input | Pass criteria |
| --- | --- | --- |
| Vietnamese UTF-8 | `"Cà phê sữa"` | Strict decode preserves Unicode accurately |
| Emoji | `"😀"` | Never sliced mid-code-point |
| Quotes in JSON | `a"b` | Serializer escapes and parser restores exact text |
| Backslashes | `C:\\data\\file` as JSON string | Parsed value retains path separators |
| Embedded field newline | `"dòng 1\\ndòng 2"` | Does not split into a second JSONL record |
| UTF-8 BOM | Leading `EF BB BF` before JSONL | Rejected if contract forbids BOM |
| CRLF | Record ending `0D 0A` | Normalized per contract or rejected explicitly |
| Decimal locale | `1234.50` | Parsed as canonical decimal regardless of `vi-VN`/`en-US` |
| Thousands separator | `"1,234.50"` string | Rejected if schema forbids grouping |
| Time offset | `2026-12-04T09:30:00+07:00` | Matches instant of `2026-12-04T02:30:00Z` |
| Offset-less date | `2026-12-04 09:30` | Rejected when field requires absolute instant |
| NFC/NFD | Both forms of `é` | Handled per field policy |
| Filename with newline | Unix path containing LF | NUL-based traversal keeps record intact |
| stdout/stderr | `INFO` log on stderr | JSONL consumer receives only records |
| Mid-stream producer failure | Record 1 valid, record 2 invalid | Nonzero exit code; partial output per contract |
| Unknown schema version | `schema_version=99` | Rejected or handled per compatibility policy |
| Sort order | Inputs arrive in shuffled order | Deterministic output when contract mandates |
| PowerShell 5.1 vs 7+ | Writing same JSONL | Verified UTF-8 bytes, BOM, and actual newlines |
| CI vs. terminal | Differing `LANG`/`TZ` | Canonical data unchanged for equivalent logical input |

Combine **post-parse type assertions**, **raw-byte checks**, and **exit-code checks**. Terminal screenshots alone cannot verify BOM-less UTF-8 or LF delimiters.

## 47. Implementation Workflow for a Stable Data-Exporting Tool

1. **List consumers:** which systems read stdout, files, or APIs, and what are their encoding/format constraints?
2. **Lock down schema:** keys, types, nulls, units, version, timestamps, integer limits.
3. **Choose serialization:** JSON document or JSONL; CSV dialect only if flat tables are required.
4. **Lock down byte details:** BOM-less UTF-8, newlines, delimiters, escaping, invalid-byte policy.
5. **Isolate locale:** apply viewer locale only in the UI, never in canonical data.
6. **Define sorting:** if reproducible output is needed, specify comparer and tie-breaker keys.
7. **Define streams:** stdout machine-readable, stderr diagnostics, exit status per contract.
8. **Verify runtimes:** test Bash, PowerShell 5.1/7+, Python, and native tools on actual target platforms.
9. **Test across environments:** Windows/Unix, SSH, containers, CI, differing CWDs, differing locales, redirected stdin.
10. **Test boundary inputs:** Unicode, quotes, newlines, tabs, commas, nulls, huge numbers, timezones, invalid records.
11. **Check security:** never log secrets; never pass untrusted text/argv to shell evaluation.
12. **Package the contract:** document format, sample fixtures, negative tests, and versioned schema changes.

Final rule: **reliable outputs must be tested by both post-parse values and raw bytes where needed**, not merely by terminal appearance.

## 48. Practice Exercises

Exercises prefer **synthetic data**, read-only utilities, or a test directory you own. Never alter system-wide locales, print environments containing secrets, or overwrite production files.

**Exercise 1 — Data contract.** Design a `report --format=jsonl` command emitting filename and size records. Define at least 10 contract items: schema, encoding, newlines, error policy, timestamps, and exit status.

**Exercise 2 — Data vs. display.** Explain the difference between `1.000,5` in a UI and `1000.5` as a JSON number. Why shouldn't changing a user's culture change exchanged numeric payloads?

**Exercise 3 — Locale environment.** In a test Unix environment, inspect `LANG`, `LC_ALL`, `LC_NUMERIC`, `LC_COLLATE`, and `TZ`. State which behavior category each can affect.

**Exercise 4 — Scoped locale.** Compare `LC_ALL=C sort input.txt` vs. `export LC_ALL=C; sort input.txt`. Which causes less side-effect drift in the calling session?

**Exercise 5 — UTF-8 locale.** Use `locale -a` to find an actually installed UTF-8 locale. If `C.UTF-8` is absent, why shouldn't you blindly set it assuming tools will process Unicode cleanly?

**Exercise 6 — UTF-8 bytes.** Build a string containing `A`, `é`, `€`, and emoji `😀`. Use a UTF-8 serializer/encoder to count bytes and code points. Why aren't those two numbers equal?

**Exercise 7 — Font vs. encoding?** A terminal fails to render an emoji while the file reads cleanly as UTF-8. Is this necessarily an encoding error? Outline a workflow to separate the two.

**Exercise 8 — BOM.** Distinguish `EF BB BF`, `FF FE`, and BOM-less UTF-8. Run a byte viewer on a test file; explain why a file can look normal in an editor yet fail a strict parser.

**Exercise 9 — PowerShell 5.1/7+.** Create test files with `Out-File` and with `UTF8Encoding($false)`. Inspect actual bytes rather than checking only `Get-Content`. Note your PowerShell version.

**Exercise 10 — `chcp`.** Explain why `chcp 65001` does not guarantee every native program, text file, and JSON serializer automatically uses UTF-8.

**Exercise 11 — Newlines.** Compare bytes `0A` and `0D 0A`. For JSONL, how do you verify every record ends with LF per contract?

**Exercise 12 — JSON types.** Write an object containing a boolean, number, string, null, and array. Explain why `true`, `"true"`, `0`, `""`, and `null` are distinct values.

**Exercise 13 — JSON escaping.** Serialize a name `A "quoted" path \\demo` and content with a newline using a JSON serializer. Why isn't `printf '{"name":"%s"}'` a safe serializer?

**Exercise 14 — JSONL.** Create three JSON objects across three LF lines and read line by line with a JSON parser. What happens if you feed all three lines at once into a parser expecting **a single JSON document**?

**Exercise 15 — CSV quoting.** Parse `"Hà Nội, Việt Nam"` and `"Tên có ""nháy"""` with a proper CSV parser. Point out where `split(',')` breaks.

**Exercise 16 — Multi-line CSV.** Create a CSV record whose field holds an embedded newline. Why doesn't one `readline` always equal one CSV record?

**Exercise 17 — TSV.** A field contains a tab. Choose a reject, escape, or format-change policy and justify it via the data contract.

**Exercise 18 — Filenames with newlines.** In a Unix test directory, create a filename containing spaces and a newline, then traverse with `find -print0` and Bash `read -d ''`. Why shouldn't you parse `ls -l` output?

**Exercise 19 — Format selection.** Choose JSON, JSONL, CSV, TSV, or NUL for three scenarios: API communication with nested objects; streaming millions of records; passing Unix paths containing newlines.

**Exercise 20 — Integer limits.** A JSON `size_bytes` exceeds JavaScript Number's safe integer range. Propose a schema and tests so consumers lose no precision.

**Exercise 21 — Decimals.** Convert a synthetic amount `"1250.50"` to `amount_minor` with a defined scale and explicit rounding. Never use binary floats for money calculations requiring exact decimal precision.

**Exercise 22 — Timestamps.** Prove `2026-12-04T09:30:00+07:00` and `2026-12-04T02:30:00Z` represent the same instant. Why is `2026-12-04 09:30` underspecified?

**Exercise 23 — Bash `date`.** Use `date -u '+%Y-%m-%dT%H:%M:%SZ'` to print UTC. State the conditions needed to rely on the same format on a target Unix host.

**Exercise 24 — PowerShell datetime.** Run `DateTimeOffset.UtcNow.ToString('o', InvariantCulture)` and parse it back. What offset appears, and why shouldn't you force `Z` onto arbitrary timestamps by string concatenation?

**Exercise 25 — Sorting.** Build a list `a`, `A`, `á`, `b`. Compare `LC_ALL=C sort` against the active locale collation (if installed). Define sort key, comparer, and tie-breaker for deterministic reports.

**Exercise 26 — Unicode normalization.** Create NFC `é` and NFD `e` + combining acute. Compare lengths, UTF-8 bytes, and equality after `Normalize(FormC)`; distinguish text fields safe to normalize from digitally signed tokens.

**Exercise 27 — stdout/stderr.** Write a producer emitting JSONL to stdout and `INFO` logs to stderr. Then test merging `2>&1` in a sandbox to observe the parse failure, and restore separated streams.

**Exercise 28 — Python producer.** Run `emit_records.py`, verifying UTF-8, LF, timestamps, and Vietnamese names. Add a name containing quotes and a newline and confirm each record stays on a single physical JSONL line.

**Exercise 29 — Python consumer.** Run `consume_records.py` against valid records, missing `size_bytes`, `size_bytes=true`, negative numbers, and malformed JSON. Record exit codes and stderr diagnostics.

**Exercise 30 — PowerShell JSONL.** Use `ConvertTo-Json -Compress` and `WriteAllText` with `UTF8Encoding($false)` in a test folder. Verify no BOM is present and records use LF delimiters.

**Exercise 31 — CMD and processes.** Explain why batch files should invoke a tool with a JSON serializer instead of using `for /f` to parse CSV with quotes/newlines. Show how to preserve `%ERRORLEVEL%` across `endlocal`.

**Exercise 32 — Schema evolution.** Add `created_at` to v1 records without changing `size_bytes` semantics. Propose consumer policies for unknown fields and unsupported versions.

**Exercise 33 — Safe byte debugging.** Use `od` or PowerShell to read the first 16/32 bytes of a test file. Identify BOM and LF/CRLF; why shouldn't sensitive payloads be hex-dumped into logs?

**Exercise 34 — Reproducible output.** List sources of nondeterminism remaining even with BOM-less UTF-8: timestamps, record/key order, float formatting, Unicode normalization, and runtime versions.

**Exercise 35 — Capstone design.** Build a demo CLI emitting BOM-less UTF-8 JSONL records with `schema_version`, `id`, `size_bytes`, and UTC `occurred_at`; warnings on stderr; nonzero exit code on bad input. Write a test matrix covering two locales, Windows/Unix, Unicode, CSV text, newlines, BOMs, huge integers, invalid JSON, stdout/stderr, and upstream pipeline failures.

## 49. Takeaways

- **Data contracts must specify schema, format, encoding, newlines, delimiter/escaping, timezone, numeric types, exit status, and error policy**—not merely “write a text file”.
- **Canonical data differs from localized UIs.** User-facing dates, months, numeric separators, translated labels, and display sorting should never automatically become wire interchange standards.
- **`LANG`/`LC_*` and `TZ` can affect Unix utilities**, yet locale never replaces a serializer; `LC_ALL=C` helps with bytes/ASCII, without guaranteeing right Unicode handling for every goal.
- **Prefer BOM-less UTF-8 for modern interchange** when both sides support it; inspect actual bytes, as PowerShell 5.1 and 7+ differ in default file encodings.
- **CRLF differs from LF**, and JSONL demands clean line boundaries. In CSV, newlines inside quoted fields do not necessarily terminate records.
- **JSON preserves primitive types**, while JSONL fits streaming; CSV/TSV need explicit dialect/escaping and typed parsing; NUL helps pass Unix pathname lists safely.
- **Never parse human display output** like `ls -l`, `Format-Table`, translated success banners, or `1.2K` human sizes as machine-readable input.
- **Numbers, dates, and timestamps need canonical forms:** explicit decimal point/scale, ISO 8601 with offset or UTC, and controlled integer/precision limits.
- **UTF-8 bytes, Unicode code points, and graphemes differ**; NFC/NFD can look identical yet have different bytes. Normalize only fields permitted by the contract.
- **Reserve stdout for data, stderr for diagnostics, and exit status for status.** Reckless `2>&1` merging corrupts JSONL.
- **Apply locale, encoding, and configuration at the right process**, avoiding system-wide User/Machine edits when only one job needs stability.
- **Reproducibility also depends on record ordering, timestamps, runtime versions, and canonicalization**, not UTF-8 alone.
- **Test both raw bytes and parsed typed values** across accents, emojis, quotes, tabs/newlines, BOMs, CRLF, timezones, huge numbers, and invalid records.

Setting **stable data formats for automation** means eliminating implicit assumptions about the script author's environment and turning them into explicit, testable contracts. When producers and consumers agree on schema, encoding, time, record boundaries, errors, and exit codes, Bash–PowerShell–CMD workflows communicate reliably across terminals, IDEs, SSH, CI, and containers without ever guessing from screen output.
