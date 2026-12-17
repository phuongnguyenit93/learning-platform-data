# Keeping Results Deterministic Across Locale and Platform Changes

## 1. “It Runs” Differs from “It Produces Deterministic Results”

A script may succeed on a developer's laptop yet yield different output when moved to a Linux container, macOS, Windows, or CI. Both runs exit with `0`, yet line ordering, decimal points, dates and times, leading file bytes, or path handling can diverge.

For example, the same command:

```bash
printf 'z\nA\ná\na\n' | sort
```

`sort` applies sorting rules based on the process's **locale**. When `LC_COLLATE` changes, order can change. In another case, a PowerShell command writes a CSV cleanly, yet the file includes a BOM in one environment and omits it in another; a downstream reader may behave differently even though the text looks identical in a terminal.

This lesson belongs to the **Data Processing** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, tying together shells, paths, quoting, environment variables, I/O streams, pipelines, exit codes, and Bash/PowerShell scripting for safe, verifiable automation.

After this lesson, you can:

- Identify sources of divergence: locale, timezone, encoding, newlines, shell, tool versions, filesystem, and data ordering.
- Scope `LC_ALL=C` properly to enforce byte-order classification/sorting when required.
- Use explicit number, date, and timezone formats instead of relying on user settings.
- Explain why PowerShell `Sort-Object`, number/date formatting, and `-Encoding UTF8` can differ across versions.
- Distinguish **semantically equivalent** output from **byte-for-byte identical** output.
- Design CSV/JSON outputs, file lists, pipelines, and exit codes with explicit contracts.
- Build test matrices reproducible across Linux, macOS, and Windows without modifying system configuration.

## 2. Two Levels of Determinism to Distinguish

| Verification level | Example | When it matters |
|---|---|---|
| **Semantic equivalence** | Two JSON files with identical keys/values but different whitespace or key order | Data is consumed only by a JSON parser |
| **Byte-for-byte identical** | Two files with identical SHA-256, BOM, encoding, newlines, and record order | Caches, signed artifacts, checksums, golden files, byte-sensitive protocols |

Two CSV files may represent identical rows while differing in `LF`/`CRLF` line endings; two JSON files may represent the same object with different indentation. For semantic tests, parse and compare structures. For artifacts needing identical hashes, control **every byte**, including BOM, ordering, escaping, and trailing LF.

```mermaid
flowchart TD
    A["Input + environment"] --> B["Locale / Culture / timezone"]
    B --> C["Filter, sort, compute"]
    C --> D["Serialization + encoding"]
    D --> E["Line ending / BOM / file write"]
    E --> F{"Determinism requirement?"}
    F -->|"Semantic"| G["Parse and compare data"]
    F -->|"Byte-level"| H["Compare bytes and SHA-256"]
    G --> I["Verify status and schema"]
    H --> I
```

**First design step:** state whether output must be **semantically stable** or **byte-immutable**. You need not force human-facing output into rigid machine bytes, yet program-to-program interchange files must have a verifiable contract.

## 3. Environment Variables That Change Results

On Unix/POSIX systems, locale is a set of rules governing character classification, sorting, numbers, dates/times, and messages. Common variables:

| Variable / category | Primarily affects | Examples |
|---|---|---|
| `LANG` | Default locale when no higher-priority override is set | `en_US.UTF-8`, `vi_VN.UTF-8`, `C` |
| `LC_ALL` | Overrides all other locale categories when set to a valid locale | `LC_ALL=C` for tools needing C rules |
| `LC_COLLATE` | Character comparison and sorting order | `sort`, some pattern expressions |
| `LC_CTYPE` | Character classification and case conversion | `[[:alpha:]]`, Unicode/text processing |
| `LC_NUMERIC` | Decimal point and locale-specific number formatting | Some `printf`, `awk`, numeric parsers |
| `LC_TIME` | Month/weekday names and locale date formats | `date` with locale-dependent formats |
| `LC_MESSAGES` | Language of messages from many programs | Error/diagnostic text |
| `TZ` | Timezone rules for many Unix programs | `date`, displayed timestamps |
| `LANGUAGE` | Language preference list in some gettext systems | Not a standard replacement for `LC_ALL` |

In the standard POSIX model, **`LC_ALL` takes highest precedence**, followed by specific `LC_*` categories, and finally `LANG`. However, **the locale value must actually be supported by the OS and runtime**; setting a nonexistent locale name can trigger warnings or fallbacks.

`C` and `POSIX` are baseline standard locales. `C.UTF-8` is often useful for neutral UTF-8 handling, yet **is not guaranteed present on every machine or POSIX system**. Never assume `vi_VN.UTF-8` or `en_US.UTF-8` is always installed.

**Important:** locale does not control everything. Tool versions, Unicode tables, timezone databases, filesystems, and algorithms can alter results even with identical locale names.

## 4. Inspect Actual Locale, Do Not Guess from System Settings

On Unix/Linux/macOS with the `locale` utility, inspect:

```bash
printf 'LANG=<%s>\n' "${LANG-}"
printf 'LC_ALL=<%s>\n' "${LC_ALL-}"
printf 'LC_COLLATE=<%s>\n' "${LC_COLLATE-}"
printf 'LC_NUMERIC=<%s>\n' "${LC_NUMERIC-}"
printf 'TZ=<%s>\n' "${TZ-}"

locale
locale -a
```

`locale -a` lists locale names published by the system. Available locales and naming can differ between Linux and macOS; if `locale` is missing in a minimal container, inspect environment variables and system docs.

In PowerShell:

```powershell
Get-Culture
Get-UICulture
[System.Globalization.CultureInfo]::CurrentCulture.Name
[System.TimeZoneInfo]::Local.Id
$PSVersionTable.PSVersion.ToString()
```

`Get-Culture` reflects the PowerShell session's culture; `Get-UICulture` relates to UI/message language. They are **not** one-to-one clones of Bash's `LC_ALL`. On Windows, setting `$env:LANG` does not automatically change .NET's `CurrentCulture` as it would on Unix.

When debugging, record the **actual values inside the running process**, rather than inferring from terminal language or the machine's geographic region.

## 5. Scoping Locale Changes: Limit to a Single Command

When byte-order sorting independent of user locale is desired in Bash, write:

```bash
printf 'z\nA\ná\na\n' | LC_ALL=C sort
```

The `LC_ALL=C` environment variable is passed **only to that `sort` process**. It requires no profile edits and does not alter `LANG` for the whole shell session.

To test a sequence of commands in a C environment:

```bash
(
  export LC_ALL=C
  printf 'z\nA\ná\na\n' | sort
)
```

The `(...)` subshell limits the effect from leaking to the outer environment.

**Do not apply this reflexively:**

```bash
# Do not choose when the app needs proper Vietnamese or Unicode classification:
# export LC_ALL=C
```

`LC_ALL=C` can make tools treat characters byte-by-byte or handle non-ASCII UTF-8 bytes unexpectedly. It fits when **the problem contract specifies byte order, ASCII tokens, or binary data**; it is not a solution for sorting Vietnamese personal names.

### The C Locale Is Not a Neutral UTF-8 Locale Everywhere

When true Unicode handling is required, pick an **installed** UTF-8 locale and define sorting rules explicitly. `C.UTF-8` may be available, yet is not universally portable. When byte-for-byte parity across platforms is mandatory, a versioned Unicode algorithm/collator is usually more reliable than merely picking a locale name.

## 6. Stabilizing Order with Explicit Comparison Rules

Two key questions:

1. Does output require **byte order**, **Unicode code-unit order**, or **natural linguistic order**?
2. If two records have **equal sort keys**, how is their relative order decided?

In Bash/Unix:

```bash
printf 'b\na\nc\n' | LC_ALL=C sort
```

Output:

```text
a
b
c
```

Under the C locale, sorting these strings by byte rules is generally consistent across compliant tools. This example uses ASCII characters to avoid Vietnamese collation ambiguity.

### Key Sorting and Tie-Breakers

Illustrative data: two TSV columns `name` and `score`, sorted by ascending numeric score then alphabetical name:

```bash
printf 'Lan\t9\nMinh\t7\nAn\t9\n' |
  LC_ALL=C sort -t "$(printf '\t')" -k2,2n -k1,1
```

Expected output:

```text
Minh    7
An      9
Lan     9
```

(In actual output, the column separator is a **tab**, not the spaces rendered visually above.)

`-t` sets tab delimiter, `-k2,2n` sorts column 2 numerically, and `-k1,1` breaks ties by name. When byte reproducibility is required, specify a **tie-breaker**. `sort -s` on many systems disables the fallback whole-line comparison on ties, though input order itself must then also be stable to repeat results.

### Do Not Rely on Directory Traversal Order as Canonical Order

`ls`, `find`, `Get-ChildItem`, and filesystem APIs do not guarantee identical ordering across OSes and filesystems. Collect the list, normalize names per contract, and sort explicitly. For POSIX filenames containing LF, avoid line-delimited lists (`ls | sort`) which lose boundaries; use argv or NUL-delimited protocols instead.

## 7. Byte Comparison Does Not Equal Correct Vietnamese Sorting

There are several definitions of “same order”:

- **UTF-8 bytes:** compares byte sequences; `LC_ALL=C sort` is often useful.
- **Ordinal Unicode/UTF-16:** compares code units; .NET's `[StringComparer]::Ordinal` is an explicit choice.
- **Culture-aware:** e.g., Vietnamese, English, or custom collation rules; can vary with runtime/Unicode tables and versions.
- **Business keys:** sorting by normalized ID, timestamp, or numeric field, often ideal for machine-readable data.

UTF-16 ordinal order **is not guaranteed to match** UTF-8 byte order across all Unicode sequences. When byte-identical output between Bash and PowerShell is needed, standardize the **exact sorting algorithm/key representation**, not merely the label “ordinal”.

Accented characters can also be represented in Unicode in multiple ways: precomposed (`é`) vs. decomposed (`e` + combining acute) look identical yet differ in code points and bytes. When formats demand “same Unicode text”, define a normalization policy such as NFC before sorting.

## 8. Locale and Pattern Expressions: `[[:alpha:]]` Varies

Pipelines with regex or character classification depend on `LC_CTYPE`:

```bash
printf 'ABC\nabc\nTếng\n123\n' |
  LC_ALL=C grep -E '^[[:alpha:]]+$'
```

In the C locale, `[:alpha:]` typically classifies only ASCII letters. Lines with non-ASCII characters may fail to match even though a reader considers them letters. Under a supported UTF-8 locale, behavior can differ.

**Two distinct problems:**

- Allowing only ASCII identifiers like `[A-Za-z0-9_-]`: specify the explicit ASCII character range.
- Allowing Unicode names/products: use Unicode-aware rules and dedicated validation; `LC_ALL=C` is unsuitable for deciding whether Vietnamese text is valid.

Also distinguish regexes in `grep`/`sed`/`awk` from PowerShell `-match` and Bash globs. Identical pattern text in different engines can produce different matches.

## 9. Number Formatting: Decimal Dots vs. Commas

In some cultures, decimals display as `3,14`; in others, `3.14`. Machine-readable data should follow **one invariant convention**, e.g.:

```text
amount=3.14
```

If an internal standard defines dot as the decimal separator, ensure both **parsing** and **formatting** adhere to that rule.

On Unix, with tools supporting the C locale cleanly:

```bash
LC_ALL=C awk 'BEGIN { printf "%.2f\n", 3.5 }'
```

Expected output:

```text
3.50
```

Here `LC_ALL=C` applies to the `awk` process. If parsing input that uses decimal commas, do not just switch locales expecting `"3,5"` to turn into `3.5` cleanly across every tool; verify the exact input format first.

### Why Not Just Strip Commas?

The string `1,234` can mean **one point two three four** or **one thousand two hundred thirty-four** depending on culture. Using a blind `replace` without format rules corrupts numeric values. For critical data, enforce the source's schema and culture, validate, and then parse explicitly.

Monetary values should favor decimal types over binary floating point when precision matters; identical formatting does not guarantee internal arithmetic produced identical results across different numeric types.

## 10. PowerShell: Using `InvariantCulture` for Interchange Numbers

PowerShell runs on .NET. To format numbers into strings independent of current culture:

```powershell
$culture = [System.Globalization.CultureInfo]::InvariantCulture
$value = [decimal]1.25

$formatted = $value.ToString('0.00', $culture)
Write-Output $formatted
```

Output:

```text
1.25
```

Parsing a string under an invariant contract:

```powershell
$culture = [System.Globalization.CultureInfo]::InvariantCulture
$number = [decimal]::Parse('1234.50', $culture)
Write-Output $number.ToString('0.00', $culture)
```

This does not auto-detect arbitrary user formats. If input arrives in `vi-VN` or another culture, you must know the source's decimal and thousands separators.

Do not rely on string interpolation `"$value"` when byte-for-byte determinism is required; when generating interchange data, format explicitly with specified culture and precision.

### Checking Process Culture vs. Source Format

```powershell
Get-Culture
[System.Globalization.CultureInfo]::CurrentCulture.Name
[System.Globalization.CultureInfo]::InvariantCulture.Name
```

`InvariantCulture.Name` is normally an empty string, not a locale like `en-US`. “Invariant” does not mean identical to any specific country's English locale, nor does it make third-party libraries use invariant culture unless explicitly requested.

## 11. Time: Timezones and Formats Must Both Be Pinned

A timestamp can represent:

- An **actual instant** on the timeline, convertible to UTC.
- **Local wall-clock time** tied to a timezone and DST rules.
- **A formatted display string** per culture, with month or weekday names.

Example:

```text
2026-05-10T01:30:00Z
2026-05-10T08:30:00+07:00
```

These two strings represent **the same instant** once offsets are applied, yet their bytes differ. If output feeds a hash check, choose a canonical representation, such as UTC and a specific ISO 8601 format.

On Unix, current UTC time in an explicit numeric format:

```bash
LC_ALL=C date -u '+%Y-%m-%dT%H:%M:%SZ'
```

The command pins format and timezone, yet **the current time changes between runs**. For a byte-for-byte reproducible build, never embed `date now` into artifact content, or use a fixed timestamp provided from inputs.

`TZ` affects many Unix programs, though `TZ` syntax, tzdata, and runtime lookup can differ. `date -u` is clearer when displaying UTC with `date`.

## 12. PowerShell: Formatting Instants with UTC and `InvariantCulture`

Use an input with an explicit offset to produce **deterministic** output:

```powershell
$culture = [System.Globalization.CultureInfo]::InvariantCulture
$source = [DateTimeOffset]::Parse('2026-05-10T08:30:00+07:00', $culture)

$utcText = $source.ToUniversalTime().ToString(
    "yyyy-MM-dd'T'HH:mm:ss'Z'",
    $culture
)

Write-Output $utcText
```

Output:

```text
2026-05-10T01:30:00Z
```

`DateTimeOffset` preserves the source instant's offset. `ToUniversalTime()` converts to UTC, while literal `'T'` and `'Z'` in the format string keep formatting independent of month names or local timezone.

If millisecond or microsecond precision is required, the schema must specify fractional digit count, rounding policy, and whether trailing zeros are fixed. Never pick one format string assuming every time source shares the same precision.

### Risks from Parsing Dates Without Offsets

`05/06/2026` can mean May 6 or June 5. Date strings without timezones can also be interpreted in local time. For cross-system exchange, prefer ISO 8601 with explicit offset/UTC and parse with a specified format and culture.

## 13. Encoding: Same Visible Text Does Not Mean Same Bytes

Consider three representations:

| Data type | Example | Meaning |
|---|---|---|
| Unicode string | `'Tiếng Việt'` in PowerShell | .NET string; not already a UTF-8 file |
| UTF-8 bytes | Byte sequence encoding the string | On-disk / pipe format |
| UTF-16LE bytes | Byte sequence encoding the same string | Differs byte-for-byte from UTF-8 |

Two files showing identical text in an editor under different encodings have different checksums. Moreover, a byte order mark (**BOM**) may appear at the start of UTF-8 (`EF BB BF`) or UTF-16LE (`FF FE`), changing file bytes and how parsers read headers.

Inspecting bytes on Unix:

```bash
printf 'ABC\n' | od -An -tx1
```

Expected output:

```text
41 42 43 0a
```

This is the ASCII subset of UTF-8; with a UTF-8 BOM, the file starts with `ef bb bf`. A parser not stripping BOM properly may treat the BOM as part of the first column name.

**Do not rely on the terminal to guess file encoding.** Terminals decode and render characters themselves; when byte reproducibility is needed, use byte-inspection tools (`od`, hex viewer, or byte APIs).

## 14. PowerShell 5.1 vs. PowerShell 7+: Different Default Encodings

PowerShell versions have **different text-writing defaults**:

| Operation | Windows PowerShell 5.1 | PowerShell 7+ |
|---|---|---|
| Standard `Out-File` and `>` | Typically writes UTF-16LE with BOM | Typically uses UTF-8 without BOM |
| `Set-Content` without explicit encoding | May use system code page depending on provider/path | Typically uses UTF-8 without BOM |
| `Export-Csv` without explicit encoding | Has a default other than UTF-8 no BOM; check cmdlet | Typically uses UTF-8 without BOM |
| `-Encoding UTF8` | Typically creates UTF-8 **with BOM** | On common cmdlets creates UTF-8 **without BOM** |

This table reflects common behavior, not an immutable contract across every command, redirection case, and minor version. Notably, PowerShell 7.4 added byte preservation in certain **native command** stdout-to-file redirections; do not assume all object pipelines copy raw bytes verbatim.

**Therefore:** writing `... | Out-File file.txt` and expecting identical bytes on PS 5.1 and PS 7 is not enough. Specify format, encoding/BOM, and newlines per requirements, and verify actual bytes.

### When Is `-Encoding UTF8` Enough?

If you only need UTF-8 text and consumers accept both BOM and no-BOM, `-Encoding UTF8` may suffice. When **byte-for-byte parity** is required, control BOM explicitly. The next section uses .NET `UTF8Encoding($false)` to write UTF-8 **without BOM** identically on both Windows PowerShell 5.1 and PowerShell 7+.

## 15. Explicitly Writing UTF-8 Without BOM and LF

PowerShell example creating deterministic bytes in memory, then writing to a **script-created temporary file**:

```powershell
$culture = [System.Globalization.CultureInfo]::InvariantCulture
$encoding = [System.Text.UTF8Encoding]::new($false)

$lines = @(
    'name,score'
    'Lan,8'
    'Minh,7'
)

$text = ($lines -join "`n") + "`n"
$bytes = $encoding.GetBytes($text)

$hexPrefix = ([BitConverter]::ToString($bytes)).Substring(0, 17)
Write-Output "Dau byte hex: $hexPrefix"
```

The data above is **known simple CSV**; the snippet builds bytes only in memory without writing a file yet. `$false` in the `UTF8Encoding` constructor means **emit no BOM preamble**, not “disable UTF-8”.

When data comes from users and can contain commas, quotes, or newlines inside fields, **never assemble CSV manually with commas**. Use `ConvertTo-Csv`/`Export-Csv` to escape fields properly, and then enforce encoding and line endings when writing.

Explicit-encoding file-writing API:

```powershell
$path = Join-Path ([IO.Path]::GetTempPath()) (
    'stable-text-' + [guid]::NewGuid().ToString('N') + '.txt'
)

try {
    [IO.File]::WriteAllText($path, $text, $encoding)
    $reloaded = [IO.File]::ReadAllBytes($path)
    Write-Output "So byte: $($reloaded.Length)"
}
finally {
    if (Test-Path -LiteralPath $path) {
        Remove-Item -LiteralPath $path
    }
}
```

This assumes `$text` and `$encoding` were defined in the immediately preceding block. The file is created under a random name in the temp directory and deleted at that exact path. This lesson never alters user config files.

## 16. LF, CRLF, and Trailing Lines: Why Golden-File Tests Fail

On Unix, text normally uses LF (`0x0A`). On Windows, CRLF (`0x0D 0x0A`) commonly appears in text files. Visually identical text can have different byte counts:

```text
LF:    41 0A
CRLF:  41 0D 0A
```

Bash `printf` creates LF explicitly:

```bash
printf 'alpha\nbeta\n' | od -An -tx1
```

PowerShell creates LF with backtick escapes:

```powershell
$text = "alpha`nbeta`n"
[BitConverter]::ToString([Text.Encoding]::UTF8.GetBytes($text))
```

The hex bytes show `0A` between and at the end of lines. When using `Out-File` or other text cmdlets, check both encoding and how trailing newlines are appended.

### Do Not Normalize Newlines Across Arbitrary Data

Some protocols, CSV files with multi-line fields, or binary files have strict byte rules. Never blindly replace `\r\n` with `\n` across every file before checking data type. Decide at the **text layer** what normalization is allowed, choose an appropriate parser, and convert formats only when data permits.

Whether the final line ends with LF must also be specified. `wc -l` counts LF bytes, so `'a\nb'` typically yields `wc -l` equal to `1`, even though a reader sees two lines.

## 17. PowerShell: Ordinal Sorting When Technical Ordering Is Needed

`Sort-Object` is convenient for interactive use, yet string comparison can be affected by culture, flags, and versions. When a system requires **explicit .NET ordinal order**, use `StringComparer.Ordinal`:

```powershell
[string[]]$names = @('beta', 'Alpha', 'alpha')

[Array]::Sort($names, [StringComparer]::Ordinal)

$names | ForEach-Object { "Name=<$_>" }
```

Expected order:

```text
Name=<Alpha>
Name=<alpha>
Name=<beta>
```

`Ordinal` compares by UTF-16 code units, not Vietnamese collation. If case-insensitive matching is needed, `OrdinalIgnoreCase` helps, though you must define a **tie-breaker** because distinct strings can compare equal when ignoring case.

### Why Must You Still Be Careful Comparing Against Bash?

`LC_ALL=C sort` normally compares by byte; `StringComparer.Ordinal` compares .NET strings by UTF-16 code units. Over a restricted ASCII set, matching order is easy; across full Unicode, identical order is not guaranteed. If byte-identical cross-language output is required, standardize one shared comparison algorithm or convert keys into a canonical byte representation before sorting.

## 18. CSV: Pinning Schema, Field Order, and Delimiters

CSV is readable yet has many dialects. For a deterministic report, specify:

- Encoding and BOM: e.g., UTF-8 without BOM.
- Delimiter: e.g., ASCII comma, never culture-dependent list separators.
- Quoting: supports commas, quotes, and newlines inside fields.
- Header: column order and names fixed.
- Numerics/dates: pre-formatted to strings under invariant rules.
- Line endings and trailing LF: explicitly specified.
- Row order: sorted by primary key and explicit tie-breaker.

Example building objects with explicit field order:

```powershell
$rows = @(
    [pscustomobject][ordered]@{ Id = 'A01'; Score = '7.50' }
    [pscustomobject][ordered]@{ Id = 'A02'; Score = '8.25' }
)

$csvLines = $rows | ConvertTo-Csv -NoTypeInformation -Delimiter ','
$csvLines
```

`ConvertTo-Csv` handles escaping CSV fields. Here `Score` is represented as an **explicitly pre-formatted invariant string**, avoiding `CurrentCulture` affecting decimal formatting.

To export byte-identically:

```powershell
$encoding = [Text.UTF8Encoding]::new($false)
$csvText = ($csvLines -join "`n") + "`n"
$csvBytes = $encoding.GetBytes($csvText)

Write-Output "CSV bytes: $($csvBytes.Length)"
```

This builds the byte array; you can write via `[IO.File]::WriteAllBytes` to an appropriate temporary file. In real applications, test how `ConvertTo-Csv` escapes data across your **target PowerShell versions** rather than assuming every serializer version emits identical bytes. When strict canonical CSV is needed, pin quoting rules, schema, and serializer/version.

## 19. JSON: Equivalent Content Does Not Guarantee Identical Strings

Two strings:

```json
{"a":1,"b":2}
```

and

```json
{
  "b": 2,
  "a": 1
}
```

represent objects with identical properties and values, yet different bytes. JSON objects carry no ordered-list semantics for keys; if a stable hash is needed, apply an agreed **canonicalization** specification.

In PowerShell:

```powershell
$data = [ordered]@{
    Name = 'Lan'
    Score = 8
}

$json = $data | ConvertTo-Json -Depth 4 -Compress
Write-Output $json
```

`[ordered]` preserves hashtable insertion order across many PowerShell operations, yet **does not turn output into universally canonical JSON across all runtimes**. Differences in nested key order, Unicode escaping, number formatting, or depth can still occur.

**Rule:** if only data correctness matters, parse JSON and compare values by schema; if checksums must match, apply a fully specified canonicalization standard rather than merely passing `-Compress`.

## 20. GNU/Linux vs. BSD/macOS: Same Tool Names, Different Options

A Unix script may fail on macOS even though `sort`, `date`, `stat`, and `sed` exist, because many commands belong to **GNU coreutils** on Linux versus **BSD utilities** on macOS.

| Task | Common GNU/Linux | Common macOS/BSD | Portable direction |
|---|---|---|---|
| Inspect timestamps/metadata with `stat` | `stat -c ...` | `stat -f ...` | Target a known OS or use runtime APIs |
| In-place edit with `sed -i` | Many GNU builds accept `-i` | BSD/macOS typically require different backup-extension syntax | Write a new file and replace safely |
| Parse text dates | GNU `date -d` | BSD `date` uses `-j -f` with differences | Use a datetime library with explicit format |
| Version sorting | GNU `sort -V` | Not a portable POSIX option | Use a semantic-version parser if required |
| PCRE grep | GNU `grep -P` in some builds | Not guaranteed available | Use portable regex or a language with PCRE |
| Dump bytes | `od -An -tx1` | POSIX `od` usually available | Stick to POSIX-supported format flags |
| SHA-256 file hash | `sha256sum` very common | `shasum -a 256` or another tool | Call hash APIs or detect available tool |

Never pick options from command names alone. If **POSIX portability** is needed, avoid GNU-only flags and verify target docs. If a workflow runs a pinned tool version inside a container, document and pin that environment rather than claiming universal portability.

### Do Not Use `sed -i` Carelessly on Important Files

Beyond syntax differences, in-place edits may create temp files, alter metadata/permissions, and corrupt files if substitutions miss edge cases. For critical files, parse properly, write a verified new file, and replace under controlled policies.

## 21. Filenames, Directory Ordering, and Special Characters

POSIX filenames can contain spaces, tabs, and LF; Windows forbids several characters and has distinct path rules. Avoid:

```bash
# Wrong for arbitrary filenames:
# for file in $(ls); do ...; done
```

Bash pattern avoiding name splitting:

```bash
files=(./*.txt)

for path in "${files[@]}"; do
  [[ -e "$path" || -L "$path" ]] || continue
  printf 'Path: <%q>\n' "$path"
done
```

Bash arrays keep each path's boundary intact. When searching with `find`, use `-print0` and read NUL in Bash where supported:

```bash
find . -type f -print0 |
while IFS= read -r -d '' path; do
  printf 'Path: <%q>\n' "$path"
done
```

Note that `printf '%q'` formats strings for Bash debugging, **not as a general encoding** to reload with `eval`. To store file lists across systems, use structured formats or path APIs with explicit serializers.

### PowerShell Uses `-LiteralPath` When Names Contain Wildcards

```powershell
$path = './report[final].txt'
# Illustrative only; neither deletes nor opens files:
Test-Path -LiteralPath $path
```

In PowerShell, `-Path` typically enables wildcards on supporting cmdlets, while `-LiteralPath` treats paths verbatim. Passing paths properly still requires checking permissions, item type, working directory, and target filesystem traits.

## 22. Use Fixed Root Paths Instead of Depending on Working Directory

`./result.csv` depends on the **current working directory**. CI, services, schedulers, or IDEs may launch scripts from a different directory than your terminal. Thus the same write command can write outputs to two different places.

In Bash, for scripts invoked via a file, you can often anchor from the script's directory:

```bash
# Use only in Bash scripts; do not assume this syntax works in POSIX sh:
script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)" || exit 1
printf 'Script directory: %s\n' "$script_dir"
```

This suits many simple scripts, though complex symlinks or paths with newlines/edge cases need extra care. Never use command substitution to copy arbitrary byte paths without accounting for trailing LF stripping.

In PowerShell:

```powershell
# Inside a .ps1 file:
$scriptDir = $PSScriptRoot
Write-Output "Script directory: $scriptDir"
```

`$PSScriptRoot` reflects the executing script's directory in script contexts; in interactive terminals it can be empty. For output files, build paths with `Join-Path` and path APIs rather than ad-hoc string concatenation.

**Remember:** “identical file bytes” is not enough if platforms write to **different paths** or create/overwrite files in the wrong location.

## 23. Check Exit Codes; Do Not Treat Non-Empty Output as Success

A pipeline can create an output file even though an early stage failed. In Bash:

```bash
false | true
pipeline_status=$?
printf 'Status mac dinh: %s\n' "$pipeline_status"
```

Default Bash takes the last command's status, so this returns `0` even though `false` failed. Capture each stage's status:

```bash
false | true
parts=("${PIPESTATUS[@]}")
printf 'false=%s; true=%s\n' "${parts[0]}" "${parts[1]}"
```

Or enable `pipefail` inside a controlled scope:

```bash
(
  set -o pipefail
  false | true
  status=$?
  printf 'Status voi pipefail: %s\n' "$status"
)
```

`pipefail` is not portable across all POSIX `sh` shells. Nor should every non-zero code be treated as fatal: e.g., `grep` returns `1` for no match, which can be a normal outcome.

In PowerShell, distinguish `$?` (status of the last PowerShell command) from `$LASTEXITCODE` (exit code of the last native process in applicable contexts). Cmdlets can emit **non-terminating errors**, requiring `-ErrorAction Stop` to catch via `try/catch`.

**Deterministic output is not just bytes**: a reproducible workflow must define clear policies for errors, partial outputs, and artifact-publishing gates.

## 24. Hashing and Golden-File Testing: Know What You Compare

To verify byte-for-byte identity, SHA-256 is a common checksum. Tool invocations vary by platform:

```bash
# GNU/Linux typically has:
# sha256sum ./report.csv

# macOS typically has:
# shasum -a 256 ./report.csv
```

In PowerShell 5.1 and 7+, given a file:

```powershell
Get-FileHash -LiteralPath './report.csv' -Algorithm SHA256
```

A hash does not prove content is “business-valid”; it only confirms compared bytes match under that algorithm. If cross-OS golden tests mismatch hashes, investigate:

1. BOM and encoding.
2. LF/CRLF and trailing newline.
3. Row/property ordering.
4. Number and timestamp formatting.
5. Whitespace/indentation/serialization escaping.
6. Tool and library versions.
7. Actual data differences rather than formatting differences.

For JSON, parse and compare schema/semantics before applying canonical byte requirements. For CSV, never compare raw lines if fields contain quoted newlines or row order is undefined.

## 25. Practice Exercise A: Scoping Locale in Bash Where Needed

This exercise prints only to stdout and modifies no files:

```bash
printf '%s\n' '--- Sap xep chuoi ASCII ---'
printf 'b\na\nc\n' | LC_ALL=C sort

printf '%s\n' '--- Sap xep TSV theo diem, roi ten ---'
printf 'Lan\t9\nMinh\t7\nAn\t9\n' |
  LC_ALL=C sort -t "$(printf '\t')" -k2,2n -k1,1

printf '%s\n' '--- Dinh dang so ---'
LC_ALL=C awk 'BEGIN { printf "%.2f\n", 3.5 }'

printf '%s\n' '--- Quan sat bytes ---'
printf 'alpha\nbeta\n' | od -An -tx1
```

Expected output:

- The first part prints `a`, `b`, `c` in order.
- The TSV part prints `Minh` first (score 7), then `An` before `Lan` on score tie 9 via the secondary key.
- `awk` prints `3.50`.
- `od` displays ASCII bytes for `alpha`/`beta` and `0a` LF bytes.

**Self-check:** remove `LC_ALL=C` before `sort` on a machine with a different locale and compare if output changes. If ASCII-only data shows no change, that does not prove locale has no effect; test inputs with uppercase, lowercase, and Unicode characters allowed by available locales.

## 26. Practice Exercise B: PowerShell Producing Deterministic Bytes in a Temp Directory

This snippet uses `InvariantCulture`, UTF-8 without BOM, LF, and a random temp filename; it alters no user configuration:

```powershell
$culture = [System.Globalization.CultureInfo]::InvariantCulture
$encoding = [System.Text.UTF8Encoding]::new($false)

[string[]]$names = @('beta', 'Alpha', 'alpha')
[Array]::Sort($names, [StringComparer]::Ordinal)

$numberText = ([decimal]1.25).ToString('0.00', $culture)
$timestamp = [DateTimeOffset]::Parse(
    '2026-05-10T08:30:00+07:00',
    $culture
).ToUniversalTime().ToString("yyyy-MM-dd'T'HH:mm:ss'Z'", $culture)

$lines = @('name') + $names + @("amount=$numberText", "time=$timestamp")
$text = ($lines -join "`n") + "`n"

$file = Join-Path ([IO.Path]::GetTempPath()) (
    'locale-stable-' + [guid]::NewGuid().ToString('N') + '.txt'
)

try {
    [IO.File]::WriteAllText($file, $text, $encoding)
    $bytes = [IO.File]::ReadAllBytes($file)
    $hex = [BitConverter]::ToString($bytes)

    Write-Output "Byte count: $($bytes.Length)"
    Write-Output "Has UTF-8 BOM: $($hex.StartsWith('EF-BB-BF'))"
    Write-Output "Has CRLF: $($hex.Contains('0D-0A'))"
    Write-Output "Amount: $numberText"
    Write-Output "Timestamp: $timestamp"
}
finally {
    if (Test-Path -LiteralPath $file) {
        Remove-Item -LiteralPath $file -Force
    }
}
```

Expected: no UTF-8 BOM, no CRLF, amount `1.25`, and timestamp `2026-05-10T01:30:00Z`. Total byte count depends strictly on the fixed strings in the exercise, independent of current wall-clock time.

**Note:** checking bytes via hex string `Contains('0D-0A')` is a simple illustration for `BitConverter` output; for arbitrary binary files, scan the byte array directly to detect CRLF rather than searching display strings.

## 27. Practice Exercise C: Checking Unicode Normalization

In PowerShell, two strings can look nearly identical:

```powershell
$composed = [string][char]0x00E9
$decomposed = 'e' + [char]0x0301

$composedBytes = [Text.Encoding]::UTF8.GetBytes($composed)
$decomposedBytes = [Text.Encoding]::UTF8.GetBytes($decomposed)

Write-Output ("Composed: " + [BitConverter]::ToString($composedBytes))
Write-Output ("Decomposed: " + [BitConverter]::ToString($decomposedBytes))
Write-Output ("Ordinal equal: " + [string]::Equals(
    $composed,
    $decomposed,
    [StringComparison]::Ordinal
))

$normalized = $decomposed.Normalize([Text.NormalizationForm]::FormC)
Write-Output ("NFC equal: " + [string]::Equals(
    $composed,
    $normalized,
    [StringComparison]::Ordinal
))
```

Expected:

- Bytes differ before normalization.
- Ordinal comparison before normalization returns `False`.
- After NFC normalization (Form C), ordinal comparison returns `True` for this character pair.

This explains why two visually identical names/values can produce different checksums. **Do not blindly normalize filenames on disk without understanding filesystem rules**; normalize application data or comparison keys per contract instead of mutating physical paths arbitrarily.

## 28. Cross-Platform Test Matrix

“Works on my machine” is insufficient. Build an intentional test matrix:

| Varying dimension | Minimum cases | What to measure |
|---|---|---|
| Unix locale | `C` and an available UTF-8 locale | Sort, regex, numeric parsing |
| PowerShell culture | `InvariantCulture` and CurrentCulture | Decimal/date formatting and parsing |
| Timezone | UTC and a non-UTC offset | Canonical timestamps |
| OS | Linux, macOS, Windows (if supported) | Paths, newlines, tool flags |
| Shell | Bash, POSIX `sh`, PS 5.1, PS 7+ (per support) | Valid syntax, objects vs. bytes |
| Encoding | UTF-8 no BOM, with BOM, UTF-16LE | File bytes, parsers, headers |
| Newline | LF, CRLF, missing trailing LF | Line counts and golden files |
| Unicode | ASCII, Vietnamese, combining characters | Collation, normalization, byte counts |
| Boundary data | Empty, commas, quotes, newlines inside fields | CSV/JSON parsers and quoting |
| Filesystem | Names with spaces, wildcards, case differences | Traversal order, path resolution |
| Pipeline | Producer fails, consumer succeeds | Status, partial output |

Not every project must run every combination. Pick dimensions directly affecting your data contract. In CI, log **runtime, tool versions, locale/culture, TZ, encoding, and hashes or parse results** sufficient to reproduce failures.

For byte-stable outputs, include both semantic/schema tests and byte tests. A byte-only golden check catches differences without pinpointing business causes.

## 29. Security and Operational Risks Tied to Reproducibility

1. **Fixed locale does not sanitize input.** `LC_ALL=C` does not strip shell metacharacters, block path traversal, or make arbitrary CSV safe.
2. **Quoting remains mandatory.** In Bash, `"$path"` preserves argument boundaries; in PowerShell, use `-LiteralPath` to avoid wildcards.
3. **Never parse human-facing output.** `ls`, `Format-Table` tables, error text, and culture-formatted text are not stable machine-data APIs.
4. **Never put secrets in artifacts or logs.** Deterministic output that leaks a token is still a vulnerability.
5. **Never overwrite real files when testing encodings.** `>` can truncate files; use fresh randomly named temporary files.
6. **Never pin timezone while ignoring calendar semantics.** Local schedules may require a specific timezone and DST rules; UTC fits instants needing normalization.
7. **Never assume every step is pure.** Random filenames, current wall-clock time, process order, network data, or concurrency can vary output even with a pinned locale.
8. **Never execute input content as shell commands.** Data from files, APIs, or users must not pass through `eval`, `Invoke-Expression`, or `shell=True` without valid technical reasons and strict protections.
9. **Check exit codes alongside output.** A file with a few lines does not prove a pipeline succeeded if the producer failed mid-run.
10. **Pin influential dependencies.** When strict byte reproducibility is required, serializer versions, sort algorithms, runtimes, and timezone/Unicode data may need pinning alongside inputs.

## 30. Troubleshooting Checklist When Two Environments Diverge

| Symptom | Likely cause | Verification step |
|---|---|---|
| CSV rows out of order | Locale/culture, input order, or missing tie-breaker | Log sort keys, culture, and original record order |
| `3.5` becomes `3,5` | Culture/`LC_NUMERIC` | Parse/format under invariant contract |
| Month names change language | `LC_TIME` or CurrentCulture | Use explicit UTC ISO timestamps |
| Same JSON, different hash | Whitespace, key order, numeric/escape format | Compare parsed JSON first, then bytes |
| Unexpected leading bytes `EF BB BF` | UTF-8 BOM | Inspect leading bytes; specify writer explicitly |
| File starts with `FF FE` | Common UTF-16LE BOM | Check encoding before parser reads |
| Differs only by `0D` at line ends | CRLF vs. LF | Inspect hex and newline policy |
| `sed -i` fails on macOS | GNU vs. BSD syntax differences | Use compatible commands or runtime APIs |
| `sort -V` missing | Non-portable flag | Use a real version parser |
| Filename splits into parts | `ls`/word splitting, LF in filename | Use arrays and NUL-delimited streams |
| Output written to different path | Different working directory | Anchor to an explicit root directory |
| Regex returns different matches | `LC_CTYPE`/regex engine/Unicode | Specify character set and engine |
| Different hashes despite identical visible text | Unicode normalization or encoding | Inspect code points and byte stream |
| Pipeline reports success despite upstream error | Exit code from final command | `PIPESTATUS`/`pipefail` or equivalent |
| PowerShell 5.1 and 7+ write different bytes | Encoding/BOM/newline/cmdlet behavior | Write bytes explicitly; test both versions |

**Diagnostic sequence:** first determine whether **data differs or representation differs**, then check **locale/culture → sort/parse rules → timezone → encoding/BOM → newlines → tools/runtime → pipeline status**. Change only one factor per test to isolate the root cause.

## 31. Self-Check Questions and Guided Answers

1. Must two JSON files with identical data but different key order have the same SHA-256?
2. How do `LC_ALL`, `LC_COLLATE`, and `LANG` take precedence in POSIX locales?
3. When is `LC_ALL=C sort` appropriate? When can it not replace Vietnamese collation?
4. Is `C.UTF-8` guaranteed to be installed on every POSIX machine?
5. Why does `sort` with tied keys need an explicit tie-breaker?
6. Does PowerShell's `[StringComparer]::Ordinal` guarantee the exact same Unicode order as Bash `LC_ALL=C sort`?
7. Does `3,14` always mean three point one four in every culture?
8. Why use `InvariantCulture` for numbers exported as machine-readable data?
9. Can two timestamps with different offsets represent the same instant?
10. Why does `date -u` with a fixed format still fail to produce byte-identical artifacts if the data is current time?
11. Which bytes make up a UTF-8 BOM? Why can it affect CSV column names?
12. Does `-Encoding UTF8` automatically produce the same BOM on Windows PowerShell 5.1 and PowerShell 7+?
13. Which byte differs between LF and CRLF?
14. Why should `Format-Table` never be an interchange format for other applications?
15. Does `ConvertTo-Json -Compress` guarantee canonical JSON across all runtimes?
16. Why must `date -d`, `sort -V`, and `sed -i` be reviewed when running on macOS?
17. Why is `files=($(ls))` unsafe for POSIX filename lists?
18. Why can UTF-8 byte comparison and .NET ordinal comparison disagree?
19. Can `Get-FileHash` prove business data is valid without parsing/validation?
20. Why check pipeline status even when the output file exists?
21. In PowerShell, does `$LASTEXITCODE` always reflect the latest cmdlet error?
22. When running cross-platform CI, which environment details should be logged at minimum?

**Suggested answers:** (1) no; (2) `LC_ALL` takes highest priority, then specific categories, then `LANG`; (3) suits byte order, does not replace linguistic sorting; (4) no; (5) guarantees deterministic order among tied records; (6) no, UTF-16 ordinal differs from UTF-8 bytes on certain characters; (7) no, depends on source rules; (8) pins decimal separator and format; (9) yes, after converting offsets; (10) current wall-clock value changes; (11) `EF BB BF`, parsers may treat it as header data; (12) no; (13) CRLF adds `0D`; (14) it is presentation formatting; (15) no; (16) they may be GNU-specific or differ in BSD syntax; (17) filenames can contain spaces/LF; (18) they compare different encoding units; (19) no, hashes verify only bytes; (20) producer may have failed; (21) no; (22) shell, runtime/tool versions, locale/culture, timezone, encoding/newline policy, cwd, and exit statuses.

**Remember:** to keep data-processing results deterministic across locale and platform changes, define the **output contract** first: comparison order, numbers, timestamps, encoding, BOM, newlines, serialization format, and error policy. Apply Bash/POSIX tools or PowerShell within their proper scope, pin every influential factor, and verify **both semantics and bytes** when required. Reproducibility comes from a chain of explicit decisions, not from setting one environment variable and hoping everything matches.
