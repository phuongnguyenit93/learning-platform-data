# UTF-8, UTF-16, and Environment-Specific Code Pages

A program prints Vietnamese properly on a developer's machine, yet turns into `Tiáº¿ng Viá»‡t` when run through a pipeline. A CSV file reads cleanly in PowerShell 7, yet renders garbled in Windows PowerShell 5.1. A `.ps1` script containing accented characters works in Windows Terminal, then fails after being saved in another editor. Or someone runs `chcp 65001`, sees the console display improve, and concludes that all files and all Windows programs have switched to UTF-8.

These symptoms do not share the same root cause. Accurate diagnosis requires distinguishing **Unicode characters**, **stored/transmitted bytes**, **the character encoding used during decoding**, **environment locale/code page configuration**, and **terminal rendering capabilities**.

This lesson belongs to the **Localization and Encoding** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. Its goal is to understand UTF-8, UTF-16, and code pages in command-line environments; use Bash, PowerShell, and CMD to inspect bytes, handle streams, and configure `LANG`/`LC_CTYPE`, `chcp`, `PATH`, and program arguments safely; recognize *mojibake*, BOMs, replacement characters, and stdin/stdout transfer bugs; and design scripts/CI with explicit encodings instead of relying on host defaults.

## 1. General Model: Characters, Bytes, Locale, and Terminal Are Distinct Layers

Consider the string:

```text
Việt
```

You see four characters on the screen, yet to write a file or pass data through a pipe, the system must **represent them as bytes**. When reading them back, a program must know **which encoding rule produced those bytes**. Then the terminal must still render those characters as visible glyphs.

```mermaid
flowchart LR
    A["Unicode character string"] -->|"encode: UTF-8 / UTF-16 / legacy code page"| B["Byte sequence"]
    B -->|"file, pipe, socket, stdout"| C["Byte sequence reaching receiver"]
    C -->|"decode using chosen encoding"| D["Character string"]
    D -->|"font / terminal renderer"| E["Glyphs on screen"]
    F["locale / code page / API config"] -.->|"influences some conversions"| B
    F -.->|"influences some conversions"| D
```

An error can occur at the **encode step**, **decode step**, or **render step**, and each has a different fix:

| Problematic layer | Common symptom | How to inspect |
| --- | --- | --- |
| File written with wrong encoding | Actual bytes differ from expected format. | Inspect bytes and verify the writer's encoder. |
| Reader uses wrong decoder | Mojibake even though source bytes are intact. | Confirm source encoding; test-decode a copy. |
| Bytes lost during conversion | Characters become `?` or `�`; data may be unrecoverable. | Find the lossy conversion step and compare against original. |
| Terminal lacks glyph/font | Boxes/tofu appear while the file itself is valid. | Check code points/bytes and test another font/renderer. |
| Input code page differs from output code page | Keyboard input differs from what the app prints. | Inspect console input/output and the target program. |
| Locale affects classification/sorting | `sort`, `grep`, uppercase/lowercase behavior changes. | Inspect `LC_CTYPE`, `LC_COLLATE`, `LC_ALL`; test per task. |

**Do not fix encoding issues by changing fonts**, and **do not conclude a file is corrupt merely because the terminal draws boxes**. Always inspect the right layer.

## 2. Unicode Is Not Synonymous with UTF-8

**Unicode** defines characters and their numeric identifiers (*code points*), typically written `U+XXXX`. For example:

- `A`: U+0041.
- `é`: U+00E9.
- `😀`: U+1F600.

**UTF-8** and **UTF-16** are two mechanisms for representing Unicode code points as code units and bytes. The same character string can be represented by different byte sequences while still yielding **the exact same Unicode content** when decoded properly.

### 2.1. Three concepts to keep separate

| Concept | Explanation | Example |
| --- | --- | --- |
| **Code point** | Numeric Unicode value assigned to an encoded character element. | `é` = U+00E9. |
| **Code unit** | Unit of a UTF: UTF-8 uses 8-bit units, UTF-16 uses 16-bit units. | `😀` uses **two** UTF-16 code units. |
| **Byte** | 8-bit unit stored in a file or stream. | UTF-8 `é` has two bytes `C3 A9`. |

String length has no single universal definition:

- **Byte count** depends on the encoding.
- **Code unit count** depends on UTF-8/UTF-16 and the API.
- **Code point count** does not always equal user-perceived characters.
- **Grapheme cluster count** is the number of character clusters users perceive/display as one character.
- **Terminal width** also depends on combining marks, emojis, East Asian width, font, and terminal.

Never assume “one character = one byte” when processing Vietnamese or Unicode.

### 2.2. Visually identical strings may have different code points

The letter `é` can be represented as:

- One code point **U+00E9** (precomposed form).
- Two code points **U+0065 U+0301** (`e` + combining acute accent).

Two strings may appear nearly identical yet:

- Have different code point counts.
- Produce different UTF-8 bytes.
- Not necessarily compare equal under ordinal/code-unit comparison.
- Carry consequences for filenames, keys, matching, and data analysis.

Unicode normalization forms like **NFC** and **NFD** provide consistent text representations when business logic requires it. **Do not automatically normalize filenames, digital signatures, hashes, or identifier data** if the system contract requires byte preservation.

## 3. UTF-8: Variable-Length Byte Encoding

UTF-8 encodes Unicode code points into **1 to 4 bytes**; the ASCII range U+0000–U+007F shares identical byte values with ASCII. That is one reason UTF-8 is ubiquitous for source code, JSON, logs, and text protocols.

| Character | Code point | UTF-8 byte sequence (hex) | Byte count |
| --- | --- | --- | --- |
| `A` | U+0041 | `41` | 1 |
| `é` | U+00E9 | `C3 A9` | 2 |
| `😀` | U+1F600 | `F0 9F 98 80` | 4 |

UTF-8 **has no endianness issue** for ordering bytes within a code unit like UTF-16 does. Valid UTF-8 byte sequences also have a structure that allows decoders to detect code point boundaries and catch many forms of invalid bytes.

### 3.1. UTF-8 does not require a BOM

A BOM (*Byte Order Mark*) is a byte marker placed at the start of some text files. For UTF-8:

```text
EF BB BF
```

is the UTF-8 representation of U+FEFF when used as a leading file signature. UTF-8 **does not need** a BOM to determine byte order; many Unix tools and protocols expect **UTF-8 without BOM**.

Key points to remember:

- **UTF-8 with BOM** is still UTF-8, yet its leading three bytes can break programs expecting `#!` or an ASCII header starting at byte 0.
- **UTF-8 without BOM** cannot prove itself merely by inspecting a few ASCII bytes: an all-ASCII file is valid under many encodings.
- One decoder may strip the BOM automatically when opening a file, whereas another decoder may retain U+FEFF inside the resulting string.

### 3.2. UTF-8 and terminals

Modern terminals generally support UTF-8 well, yet proper display still depends on:

- The program emitting **valid UTF-8 bytes**.
- The terminal knowing to interpret output as UTF-8.
- The font having appropriate glyphs or font fallback.
- The renderer supporting the normal form / combining marks in the code point sequence.

Therefore, “selected a Unicode font” **does not determine file encoding**.

## 4. UTF-16: 16-Bit Code Units, Not Always Two Bytes Per Character

UTF-16 uses **16-bit code units**. For non-surrogate code points in the BMP, there is typically **one** code unit; for many emojis and non-BMP characters, a **surrogate pair** is used—meaning **two** code units (4 bytes).

| Character | UTF-16 code unit(s) | UTF-16LE bytes | Byte count (excl. BOM) |
| --- | --- | --- | --- |
| `A` | `0041` | `41 00` | 2 |
| `é` | `00E9` | `E9 00` | 2 |
| `😀` | `D83D DE00` | `3D D8 00 DE` | 4 |

### 4.1. LE and BE differ in byte order

- **UTF-16LE**: low byte of each code unit comes first. `A` → `41 00`.
- **UTF-16BE**: high byte comes first. `A` → `00 41`.

Common BOMs:

| Encoding and BOM | Leading bytes (hex) |
| --- | --- |
| UTF-8 BOM | `EF BB BF` |
| UTF-16LE BOM | `FF FE` |
| UTF-16BE BOM | `FE FF` |

**A BOM is a strong hint**, but not every UTF-16 file has a BOM. If a UTF-16 file lacks a BOM, the reader must know **LE vs. BE** from the format contract. Inspecting the start of a file can sometimes guess endianness, but guessing is not a reliable data strategy.

### 4.2. Why does UTF-16 often break command-line tools?

Many Unix tools assume ordinary text files are UTF-8/locale-encoded byte streams rather than UTF-16LE byte pairs. A file containing:

```text
A
```

in UTF-16LE has bytes:

```text
41 00
```

The `00` (NUL) byte interleaved between ASCII characters causes tools to treat the file as **binary** or split records incorrectly. Some tools understand BOMs and decode automatically; others do not.

**Do not feed a UTF-16LE file into a UTF-8 pipeline using `cat` and expect automatic transcoding.** `cat` transfers bytes; it does not act as a Unicode encoder/decoder.

### 4.3. `.NET String.Length` typically counts UTF-16 code units

In PowerShell (both Windows PowerShell 5.1 and .NET-based PowerShell 7+):

```powershell
$text = [char]::ConvertFromUtf32(0x1F600)

"UTF-16 code units: $($text.Length)"
"UTF-8 bytes: $([Text.Encoding]::UTF8.GetByteCount($text))"
```

For emoji U+1F600:

```text
UTF-16 code units: 2
UTF-8 bytes: 4
```

Both numbers are accurate according to **two different metrics**. Never use a .NET string's `.Length` as the byte count written to a UTF-8 file, nor assume it means “two user characters”.

## 5. Code Pages: Byte Mapping Tables of Legacy Environments

A **code page** is how systems name character tables used by legacy applications and text converters. Before widespread Unicode adoption, applications commonly read bytes under a code page and decoded them to characters.

On Windows, distinct concepts exist:

- **ANSI code page (ACP)**: the system-associated code page for many historical “non-Unicode” APIs/applications. **Not synonymous with ASCII.**
- **OEM code page**: traditional DOS/console-related code pages, which may differ from ACP.
- **Console input/output code page**: the code page the console uses for corresponding byte/legacy APIs; viewable/changeable via `chcp` in CMD contexts.
- **Code page 65001**: the Windows identifier commonly used for **UTF-8**.

Numbers like `437`, `850`, `1252`, `1258`, `932`, `936`, and `65001` appear in specific Windows contexts. **There is no single code page across all Windows machines**; region, system locale settings, applications, and console/terminal hosts produce different results.

### 5.1. The same bytes can mean different things under different code pages

The UTF-8 sequence:

```text
C3 A9
```

encodes `é`. If a program **reads these two bytes as Windows-1252**, the result can be:

```text
Ã©
```

That is **mojibake**: valid bytes, **wrong decoder**. Someone might try to “fix” it by converting multiple more times, layering encodings and making recovery harder.

**Changing the console code page after a file was written in the wrong encoding does not fix the bytes inside the file.**

### 5.2. Code pages do not cover all Unicode characters

A single-byte code page can only represent a finite character set. When trying to encode a character absent from the table:

- The encoder may **replace it with `?`**.
- The encoder may use a best-fit mapping depending on the API.
- Or a tool in strict mode will **throw an error**.

Once data has been replaced by `?`, it is usually **impossible to uniquely recover the original character** from the converted file alone.

Therefore, when formats and tools support it, **UTF-8 is the sensible default** for new cross-platform text data. However, do not arbitrarily transcode when working with legacy protocols/devices bound to a specific code page contract.

## 6. `chcp` on Windows: What It Changes and What It Does Not

In **CMD**:

```bat
chcp
```

typically displays the **active console code page**. To request the UTF-8 code page in the applicable console:

```bat
chcp 65001
```

That command **changes the console's configuration** via the `chcp` mechanism—it is not a command that converts a file's contents to UTF-8. Nor does it **guarantee** every application inside the console immediately switches to UTF-8: a program may choose its own encoding, use Unicode APIs, keep its startup code page, or process bytes by its own rules.

### 6.1. An important scope table

| What you change | May affect | Does not automatically guarantee |
| --- | --- | --- |
| `chcp 65001` | Console code page for APIs/apps relying on console code page. | Transcoding existing files, changing system-wide ACP, fixing fonts, fixing `.bat` source encoding. |
| Terminal font | Rendered glyphs. | Correct bytes in files or pipes. |
| `[Console]::OutputEncoding` in .NET | Corresponding console output operations in runtime. | Transcoding all native executables and file redirections. |
| `$OutputEncoding` in PowerShell | How PowerShell encodes text piped **into native command stdin** in applicable contexts. | Encoding of all `Out-File` files or output of all native executables. |
| `Get-Content -Encoding ...` | Decoder used by the cmdlet to read the file. | Modifying bytes inside the source file. |
| `Set-Content -Encoding ...` | How text is written to that file. | Restoring data lost by a bad decode in an earlier step. |

### 6.2. Checking the code page in CMD

```bat
@echo off
chcp
echo CMD session active
```

If you actually run `chcp 65001` in an active working console, recognize that it **alters console state** and can affect programs running in that console. For controlled testing, use a dedicated terminal, record the initial code page, and verify target applications.

### 6.3. Console input and output are two separate directions

A program may read input from keyboard, stdin pipe, or file. Console **input code page** and **output code page** can be separate concepts in Windows APIs, even though `chcp` typically changes both under its command behavior.

Specifically:

- Data from **files** does not automatically pass through the console code page.
- Data over **pipes** may be encoded/decoded by the programs themselves.
- Applications using Unicode APIs may not depend simply on `chcp`.
- When redirecting, encoding may **differ** from how text appeared in the console.

Do not diagnose using `chcp` alone if the real bug lies in a file or a PowerShell file-writing command.

## 7. CMD `/a` and `/u` Are Not “Convert Everything” Options

`cmd.exe` has switches affecting output of internal commands sent to files or pipes:

```bat
cmd /?
```

In many Windows versions, CMD documentation describes:

- `/A`: formats internal command output to **ANSI** for pipes/files.
- `/U`: formats internal command output to **Unicode**, typically UTF-16LE, for pipes/files.

Illustrative syntax example:

```bat
rem Example for use only in a test directory.
rem cmd /d /u /c "echo Hello" > "test-utf16.txt"
```

**Very important note:** these switches apply under conditions governing **CMD internal output**, not as a universal transcoder for all external executables. If you invoke a native CLI that prints UTF-8 on its own, `/u` does not automatically guarantee the CLI's STDOUT is converted to UTF-16.

When testing redirection bytes, verify **which CMD process handles the `>` operator**, rather than assuming nested quoting or parsers always behave identically.

## 8. Locale on Linux/macOS: `LANG`, `LC_CTYPE`, `LC_ALL`

In Unix-like environments, many programs use **locale** to determine language, character, and text-formatting behavior. A locale typically pairs a **language/region code** with a **character encoding name** (charmap), such as `en_US.UTF-8` or `vi_VN.UTF-8` when installed.

Key environment variables:

| Variable | Primary meaning |
| --- | --- |
| `LANG` | Default locale value for categories not overridden. |
| `LC_CTYPE` | Character classification, multibyte character handling, and related behaviors in locale-dependent programs. |
| `LC_COLLATE` | String comparison and sorting rules per locale. |
| `LC_MESSAGES` | Message language in supporting applications. |
| `LC_NUMERIC` | Numeric decimal/separator conventions. |
| `LC_TIME` | Date/time representation per locale. |
| `LC_ALL` | **Highest precedence** when set; overrides category variables and `LANG` when applications use locale. |
| `LANGUAGE` | Used by some gettext systems to pick message translation fallback order; **does not replace** `LC_CTYPE` charmap rules. |

General precedence for a specific category: **`LC_ALL`** (if non-empty and valid) → **`LC_<CATEGORY>`** → **`LANG`** → program/system default. Programs may ignore locale or enforce their own policies, so this is an inspection model rather than a guarantee for every executable.

### 8.1. Checking the active locale

In Bash or a Unix-like shell:

```bash
locale
locale charmap
printf 'LANG=%s\n' "${LANG-}"
printf 'LC_CTYPE=%s\n' "${LC_CTYPE-}"
printf 'LC_ALL=%s\n' "${LC_ALL-}"
```

If the system has the `locale` utility, `locale charmap` may print `UTF-8` or another charset name. Results depend on installed locales; setting a variable to `vi_VN.UTF-8` **does not prove that locale is available** on the host.

On many Unix-like environments you can check:

```bash
locale -a
```

Available locales can differ noticeably across glibc Linux, musl, BSD, macOS, and minimal container images.

### 8.2. `LC_ALL=C` is not a cross-platform UTF-8 configuration

Some scripts stabilize byte/sorting behavior with:

```bash
LC_ALL=C sort input.txt
```

In many implementations, the `C` locale applies traditional byte/ASCII classification rules. It is useful when needing **stable byte ordering**, but **should not be used as a way to enable Unicode/UTF-8 handling**.

Some systems provide `C.UTF-8` or `C.utf8` for a C-style locale with a UTF-8 charmap. **This name is not present on all systems**; check `locale -a` instead of hardcoding it unconditionally in CI.

### 8.3. Scoping locale to a single invocation

In Bash:

```bash
LC_ALL=C sort -- input.txt
```

This is an illustrative example on systems where `sort` supports the syntax. Writing `NAME=value command` sets the variable **only for that command invocation per shell rules**, without altering the user's entire profile.

To process Unicode data, choose an **actually installed UTF-8 locale** and state requirements explicitly, rather than assuming all modern environments share identical locales.

## 9. Bash and Unix Tools: Distinguish Byte Streams from Characters

Unix shells and pipelines generally connect **file descriptors and byte streams**. A pipe carries no “UTF-8” or “UTF-16” metadata. Receiving programs must know how to interpret the bytes to treat content as text.

### 9.1. Inspect bytes, don't just eyeball text

In an environment with `od`:

```bash
printf 'A' | od -An -tx1
```

Output typically shows:

```text
41
```

With Bash supporting hex escapes in `printf`:

```bash
printf '\xC3\xA9' | od -An -tx1
```

You will see the two bytes `c3 a9`, **without needing to assume the terminal has a font glyph for `é`**.

### 9.2. UTF-16LE contains NUL even for ASCII letters

To observe the UTF-16LE representation of `A`:

```bash
printf '\x41\x00' | od -An -tx1
```

Bytes are `41 00`. Traditional text tools or C programs expecting NUL-terminated strings may treat byte `00` differently from UTF-8 text.

**Do not use `echo` to construct exact byte sequences**, because `-n`, backslash, and newline handling vary across shells. For byte examples, prefer Bash `printf` or explicit binary APIs.

### 9.3. Byte count differs from character count

Example when terminal and shell script encode the literal cleanly as UTF-8:

```bash
printf 'é' | wc -c
printf 'é' | wc -m
```

- `wc -c` counts **bytes** (typically 2 for UTF-8 `é`).
- `wc -m` counts **characters** per the locale/charmap used by the tool.

Under non-UTF-8 locales or differing tool versions, `wc -m` may not return what you expect. To test a UTF-8 case, verify both **charmap** and input source.

Even when `wc -m` yields 1 for `é`, that is **one precomposed code point**; for `e` + combining accent, the code point count can be 2 while a user perceives one grapheme.

## 10. Transcoding on Unix with `iconv`

Once a source file is confirmed to use a legacy code page or UTF-16, tools like `iconv` (when installed) can convert bytes from source encoding to target encoding.

Common syntax:

```bash
iconv -f SOURCE_ENCODING -t TARGET_ENCODING input.txt > output.txt
```

Example **to run only if the source file is truly UTF-16LE**:

```bash
iconv -f UTF-16LE -t UTF-8 original-utf16le.txt > converted-utf8.txt
```

Do not run that command if `original-utf16le.txt` is actually UTF-8 or Windows-1258. **Choosing the wrong source encoding can corrupt data** while output still appears plausible in places.

### 10.1. Controlled transcoding workflow

1. **Preserve the original** (never redirect output back onto the input file).
2. Confirm encoding from **data contract**, metadata, or file producer—not by guessing from fonts.
3. Inspect BOM/sample bytes; treat encoding-detection tools **as hints only**.
4. Run the decoder in **strict error-reporting mode** if input contains invalid byte sequences.
5. Write output to a **separate file**, never truncating the source.
6. Check line counts, lengths, Vietnamese characters, combining marks, and Unicode sentinels.
7. Run round-trip comparisons when appropriate and verify business rules.
8. Replace production files only with backups and authorization.

### 10.2. Avoid silent error-dropping flags

Some `iconv` implementations offer flags like `-c` that silently drop unconvertible characters or invalid bytes. Using it merely to make the command exit `0` can **silently lose data** without operators noticing.

When converting critical data, track **error counts**, locations, and remediation—do not simply strip confusing bytes until the remainder looks clean.

### 10.3. Sandbox lab using only a temporary directory

Example on Unix-like systems with `mktemp`, `iconv`, `od`, `rm`, `rmdir`:

```bash
(
  demo_dir=$(mktemp -d) || exit 1
  trap 'rm -f -- "$demo_dir/utf16le.txt" "$demo_dir/utf8.txt"; rmdir -- "$demo_dir"' EXIT

  # Create 2 UTF-16LE bytes for letter A inside the lab's own temp directory.
  printf '\x41\x00' > "$demo_dir/utf16le.txt"

  if ! iconv -f UTF-16LE -t UTF-8 \
      "$demo_dir/utf16le.txt" > "$demo_dir/utf8.txt"; then
    printf 'Conversion failed\n' >&2
    exit 1
  fi

  printf 'Source bytes: '
  od -An -tx1 "$demo_dir/utf16le.txt"

  printf 'Output bytes: '
  od -An -tx1 "$demo_dir/utf8.txt"
)
```

Expected byte output:

```text
Source: 41 00
Output: 41
```

The script works inside a subshell `( ... )` and uses files in its own temporary directory. `trap EXIT` cannot guarantee cleanup on `SIGKILL` or power loss; this example is intended solely for test environments with the listed tools.

## 11. Files with a BOM: Recognize Them, Do Not Handle Blindly

A **BOM** can help select a decoder when the file format permits it. However, it also acts as a code point if a decoder does not strip it automatically.

Identifiable via leading bytes:

| Leading bytes | Possibility |
| --- | --- |
| `EF BB BF` | UTF-8 with BOM. |
| `FF FE` | UTF-16 little-endian with BOM, or another Unicode format in specific cases requiring further context. |
| `FE FF` | UTF-16 big-endian with BOM. |
| Absent | Could be UTF-8 without BOM, legacy code page, UTF-16 without BOM, or other data. |

For exact file analysis, do not inspect decoded text alone. A reader **may silently hide the BOM**, so verify with a byte tool if you suspect special leading bytes.

### 11.1. Unix script shebangs must sit at the start of the byte stream

A script executed directly on Unix usually begins with:

```text
#!/usr/bin/env bash
```

If saved as UTF-8 with BOM, the three bytes `EF BB BF` appear **before** `#!`; some Unix script execution mechanisms fail to recognize the shebang in that case.

For Bash/Python scripts invoked directly via shebang, **UTF-8 without BOM** is typically chosen, along with executable permissions and shebang verification. That is not an automatic requirement for every `.txt`, `.csv`, or `.ps1` file.

### 11.2. PowerShell 5.1 imposes a different requirement for Unicode source

**Windows PowerShell 5.1** has historical behavior when reading `.ps1` scripts **without a BOM**: non-ASCII bytes may be interpreted under Windows' ANSI code page rather than UTF-8. Consequently, when running a **PowerShell 5.1 script containing Unicode literals**, saving `.ps1` as **UTF-8 with BOM** is usually recognized more reliably.

For **PowerShell 7+**, UTF-8 without BOM is usually convenient, especially for cross-platform projects. If the same `.ps1` file must run across both editions, test its source encoding and **launch mechanism**, particularly if it also includes a Unix shebang. No single “enable chcp” trick solves all combinations.

## 12. Windows PowerShell 5.1: Default Encodings Vary by Cmdlet

A common misconception is saying “Windows PowerShell 5.1 always writes UTF-16” or “PowerShell 5.1 always uses ANSI”. In reality, different **cmdlets and output paths** have different defaults.

| Common operation in Windows PowerShell 5.1 | Historical default behavior to note |
| --- | --- |
| `Out-File` / `>` for PowerShell output | Usually writes **UTF-16LE with BOM**. |
| `Set-Content` creating new text | May use environment default **ANSI code page** if encoding is unspecified. |
| `Add-Content` | Probes existing file BOM/encoding; BOM-less files may fall back to ANSI. |
| `Export-Csv` default | Has its own historical encoding default, typically ASCII when unspecified in 5.1. |
| `Get-Content` reading BOM-less file | May assume ANSI code page rather than defaulting to UTF-8 like 7+. |
| `-Encoding UTF8` on many file cmdlets | May produce **UTF-8 with BOM**, unlike 7+'s modern default. |

These are **typical Windows PowerShell 5.1 behaviors**, not a claim that every third-party cmdlet follows the same table.

### 12.1. Why does console output look right while the file differs?

In a PowerShell 5.1 console, Unicode strings may render nicely thanks to .NET strings and the terminal renderer. Yet if you run:

```powershell
# Illustrative only: creates/overwrites file if executed.
# 'Xin chào' | Out-File -FilePath '.\report.txt'
```

`Out-File` in Windows PowerShell 5.1 may write **UTF-16LE with BOM**. An application that only reads UTF-8 will fail when consuming that file.

Therefore, **console output** and **file output** must be tested independently.

### 12.2. Specify explicitly when UTF-8 output is required

On Windows PowerShell 5.1:

```powershell
# Example writing to a dedicated test file; DO NOT overwrite real files.
# 'Xin chào' | Set-Content -LiteralPath '.\test.txt' -Encoding UTF8
```

In 5.1, `UTF8` may include a BOM. If the target contract requires **UTF-8 without BOM**, use .NET APIs with an explicit encoding (see section 15) or an appropriate tool, instead of assuming `-Encoding UTF8` means the same thing across all PowerShell versions.

### 12.3. Saving `.ps1` source differs from file output encoding

There are two separate questions:

1. **What does the engine use to decode the `.ps1` source itself?**
2. **What do commands inside `.ps1` use to write data files?**

A script saved with a BOM so Windows PowerShell 5.1 parses it properly **can still** write data as UTF-8 without BOM via .NET APIs. Conversely, a script saved as UTF-8 without BOM for PowerShell 7 can still invoke a native tool that writes a Windows-1252 file.

Do not conflate source encoding, stdout encoding, and data file encoding into one single option.

## 13. PowerShell 7+: UTF-8 Is the Default Across Many Text Paths

Modern PowerShell 7+ typically uses **UTF-8 without BOM** as the default for many file cmdlets and text redirection, making cross-platform workflows easier.

| Operation | Common expectation in modern PowerShell 7+ |
| --- | --- |
| `Set-Content` new text | Typically UTF-8 without BOM unless specified otherwise. |
| `Out-File` / PowerShell text redirection | Typically UTF-8 without BOM. |
| `Get-Content` BOM-less file | Typically decodes as UTF-8. |
| `Export-Csv` | Typically UTF-8 without BOM, with explicit encoding options if needed. |
| Invoking native processes | Has specific mechanisms for **argument passing, stdin/stdout/stderr**; do not assume always byte-transparent. |

### 13.1. Important note for PowerShell 7.4+

In certain forms of **direct native stdout-to-file redirection**, PowerShell 7.4+ includes **byte-preserving** behavior instead of converting text through PowerShell's encoder. This **does not trivially apply to every pipeline, version, or stream**.

For example:

```powershell
# Do not run without verifying the executable and output path.
# & $nativeExe @arguments > '.\output.bin'
```

To guarantee **byte-for-byte binary** output, confirm the exact PowerShell version, redirection form, and what bytes the native program actually emits. Do not place `Out-File` at the end of a pipeline to write binary data.

### 13.2. Why not summarize the engine as “7 is UTF-8”?

Even when PowerShell 7 defaults to UTF-8 in many places:

- A native CLI may use another encoding.
- A legacy file may be UTF-16LE or ANSI.
- A module may create/read files using its own APIs.
- Terminal host and fonts may cause display bugs.
- PowerShell input from files differs from keyboard or pipeline input.

**Convenient defaults do not replace explicit encoding contracts for production I/O.**

## 14. PowerShell: Distinguishing `$OutputEncoding` from Console Encoding

Two variables/states commonly used to diagnose native commands:

```powershell
$OutputEncoding
[Console]::InputEncoding
[Console]::OutputEncoding
```

Common meanings:

- **`$OutputEncoding`**: encoding PowerShell uses when **converting objects/strings to text sent to a native executable's stdin** via pipeline in applicable contexts.
- **`[Console]::InputEncoding`**: encoding related to console input communication per .NET APIs.
- **`[Console]::OutputEncoding`**: encoding related to console output in .NET APIs and native integration depending on context.

In Windows PowerShell 5.1, `$OutputEncoding` could historically default to ASCII, dropping accents when piping PowerShell strings into an external program's stdin. In PowerShell 7+, defaults and integration align more closely with UTF-8, though version verification is still necessary.

### 14.1. A pipeline has two independent encoding sides

```mermaid
flowchart LR
    P["PowerShell string"] -->|"serialize/encode via $OutputEncoding when applicable"| N["native.exe stdin bytes"]
    N -->|"native processes internally"| X["native stdout/stderr bytes"]
    X -->|"PowerShell decodes / host renders per version rules"| R["Result in PowerShell"]
```

**Do not conflate the two steps.** Changing stdin encoding does not mean the stdout reader automatically uses the same encoding. A tool can accept UTF-8 input yet still print text using another code page.

### 14.2. Do not mutate session-wide variables when only one file needs it

Many blog posts recommend assigning:

```powershell
# Controlled example; do not apply blindly to every session.
# $OutputEncoding = [Console]::OutputEncoding
```

That may work in **some** legacy scenarios, but it is not a universal fix:

- Console `OutputEncoding` is not necessarily what a native tool expects on stdin.
- Console APIs may not apply identically to redirected streams.
- Different native tools may require different encodings.
- Mutating session state affects subsequent pipelines.

Better: identify each tool's contract, test in an **isolated process**, and use explicit I/O APIs whenever exact byte transfer is needed.

## 15. PowerShell/.NET: Explicit Encode, Decode, and Byte Inspection

Built-in .NET APIs in PowerShell let you inspect encodings without relying on `chcp` or fonts.

### 15.1. Comparing UTF-8 and UTF-16LE bytes in memory

```powershell
$text = 'é'

$utf8Bytes = [Text.Encoding]::UTF8.GetBytes($text)
$utf16Bytes = [Text.Encoding]::Unicode.GetBytes($text)

'UTF-8:    ' + [BitConverter]::ToString($utf8Bytes)
'UTF-16LE: ' + [BitConverter]::ToString($utf16Bytes)
```

Expected output:

```text
UTF-8:    C3-A9
UTF-16LE: E9-00
```

`[Text.Encoding]::Unicode` in .NET denotes **UTF-16 little-endian**, not a generic endian-agnostic “Unicode” encoding.

### 15.2. Writing UTF-8 without BOM explicitly

When you explicitly want UTF-8 without BOM:

```powershell
$utf8NoBom = [System.Text.UTF8Encoding]::new($false)

# DO NOT run against important files: WriteAllText creates/overwrites path.
# [System.IO.File]::WriteAllText(
#     'C:\Demo\output.txt',
#     'Xin chào',
#     $utf8NoBom
# )
```

`$false` instructs the encoder **not to emit a BOM** when writing via applicable APIs. This pattern works in both Windows PowerShell 5.1 and PowerShell 7+ when the runtime supports the constructor.

**Proper workflow still requires picking a separate output path**, verifying permissions, logging, and backing up before replacing real files.

### 15.3. Strict UTF-8 decoder instead of silent character replacement

Example decoding bytes **in memory**:

```powershell
$utf8Strict = [System.Text.UTF8Encoding]::new($false, $true)

[byte[]]$bytes = @(0x56, 0x69, 0xE1, 0xBB, 0x87, 0x74)
$text = $utf8Strict.GetString($bytes)

"Decoded: $text"
```

The byte sequence is UTF-8 for `Việt`. The second parameter `$true` instructs the decoder to **throw an exception on invalid UTF-8 byte sequences**, rather than silently substituting U+FFFD as lenient configurations do.

If the source contains a UTF-8 BOM, you must **detect and handle the BOM per contract** before decoding business content; `GetString` does not automatically strip BOMs in all cases. Do not apply a strict UTF-8 decoder to bytes known to be UTF-16LE.

### 15.4. Writing/reading test files in the exercise's own temp directory

PowerShell example conceptually compatible with Windows PowerShell 5.1 and PowerShell 7+, without altering User/Machine settings:

```powershell
$demoDir = Join-Path ([IO.Path]::GetTempPath()) `
    ([Guid]::NewGuid().ToString('N'))

New-Item -ItemType Directory -Path $demoDir -ErrorAction Stop |
    Out-Null

try {
    $source = Join-Path $demoDir 'sample.txt'

    $encoding = [Text.UTF8Encoding]::new($false)
    [IO.File]::WriteAllText($source, 'Xin chào', $encoding)

    [byte[]]$raw = [IO.File]::ReadAllBytes($source)
    'First bytes: ' + [BitConverter]::ToString($raw)

    $strictDecoder = [Text.UTF8Encoding]::new($false, $true)
    $decoded = $strictDecoder.GetString($raw)
    "Decoded again: $decoded"
}
finally {
    Remove-Item -LiteralPath $demoDir -Recurse -Force `
        -ErrorAction SilentlyContinue
}
```

When run in a test environment with write access to the temp folder, the code creates **one new directory with a random name** and removes that exact directory in `finally`. If the process is terminated with `SIGKILL` or forced kill, cleanup is not guaranteed to run.

**Never replace `$demoDir` with a path holding important data**: `Remove-Item -Recurse` is a deletion operation and the example is only safe within the directory created by the code itself.

## 16. Checking File Encoding Before Parsing

A tool reporting “UTF-8 file” might merely be **guessing from sample bytes**. Many pure-ASCII files are valid in both UTF-8 and numerous other code pages. BOM-less UTF-16LE can also be misidentified if software inspects only a few bytes.

### 16.1. Levels of evidence

From stronger to weaker depending on context:

1. **Format/protocol specification** mandating an encoding.
2. **Explicit contract metadata/header**, verified to match the payload.
3. **File producer** and verified encoder configuration.
4. **BOM** if permitted by the format and consistent with actual bytes.
5. **Strict validity check** of bytes using a strict encoder/decoder.
6. **Heuristics** based on character frequency, locale, probability; hints only.
7. **Looking at the terminal and guessing**; the weakest evidence.

A file containing valid UTF-8 bytes **was not necessarily defined as UTF-8 by its author** if it contains only ASCII or bytes overlapping another encoding.

### 16.2. Checking BOM read-only with PowerShell

```powershell
# Run only if the file is an authorized readable source and exists.
$path = '.\input.txt'

if (Test-Path -LiteralPath $path -PathType Leaf) {
    $stream = [IO.File]::OpenRead(
        (Resolve-Path -LiteralPath $path).ProviderPath
    )

    try {
        [byte[]]$prefix = New-Object byte[] 4
        $read = $stream.Read($prefix, 0, $prefix.Length)

        if ($read -gt 0) {
            [BitConverter]::ToString($prefix, 0, $read)
        }
        else {
            'File is empty'
        }
    }
    finally {
        $stream.Dispose()
    }
}
```

The snippet reads at most the first four bytes, without transcoding or overwriting the source file. Leading `EF-BB-BF` signals a UTF-8 BOM; `FF-FE` usually suggests a UTF-16LE BOM. **Absence of a BOM does not prove a file is not Unicode.**

## 17. Mojibake, Replacement Characters, and Question Marks

When text is corrupted, inspect the **failure pattern** to guide investigation.

| Visible pattern | Possible explanation | What to check |
| --- | --- | --- |
| `Ã©`, `Tiáº¿ng` | UTF-8 bytes decoded as Windows-1252 or a similar legacy encoding. | Source bytes, receiving decoder, whether corrupted data was re-saved. |
| `�` (U+FFFD) | Decoder replaced an invalid byte sequence with the replacement character. | Strict/lenient decoder mode; whether a conversion step lost original bytes. |
| `?` replacing accented letters | Legacy encoder could not represent the code point and substituted `?`. | Output encoding; whether the original Unicode source still exists. |
| Boxes/missing glyphs | Font/renderer cannot draw the character even if the string is valid. | Actual code points/bytes and font fallback. |
| Letters interleaved with NUL or weird symbols | UTF-16 read as 8-bit byte text or wrong endianness. | BOM and alternating `00` bytes. |
| Combining Vietnamese marks render strangely | Normalization/font shaping/width or improper conversion. | Code point sequence and NFC/NFD normalization. |
| Weird leading line / command not found | BOM preceding header/shebang or misread metadata. | Leading hex bytes of the file. |

### 17.1. Two consecutive errors can mask each other

For example:

1. Unicode string `é` is UTF-8-encoded to `C3 A9`.
2. A reader decodes using Windows-1252, producing mojibake `Ã©`.
3. The reader writes this mojibake string back out as UTF-8.

Now the new file is **byte-valid UTF-8**, yet **semantically corrupted**. Running a “UTF-8 validator” will not catch the corruption. Fixing it requires knowing the encoding/decoding history and having the original source for reference.

### 17.2. U+FFFD alone does not prove the source file was corrupt

If the wrong decoder is used, it can emit `�` for bytes invalid under that decoder **even when the source is completely valid in another code page**. The fix is not “delete all `�`”; you must determine the **source's actual encoding** and re-decode **from raw source bytes**.

If the source file was overwritten with output containing replacement U+FFFD characters, the replaced original information is usually **impossible to recover reliably**.

## 18. Encodings for stdin, stdout, stderr, and Files Are Separate Contracts

A process can have four text paths:

1. **Input file** read from the filesystem.
2. **stdin** from terminal or pipe.
3. **stdout** going to terminal, pipe, or file.
4. **stderr** going to terminal, pipe, or file.

Each path may have its own encoder/decoder or carry raw bytes. When connecting two programs:

```text
Producer stdout bytes ---> Consumer stdin bytes
```

**No mandatory encoding metadata travels along a pipe.** If the producer prints UTF-8 while the consumer assumes Windows-1252, the receiver will produce mojibake even if each program displays cleanly when run alone in a terminal.

### 18.1. `2>&1` merges channels, not encodings

In CMD and Bash FD-redirection syntax, `2>&1` routes stderr into stdout at the descriptor level per shell rules. That **does not transcode** stderr into stdout's encoding.

A CLI may emit error messages in a different encoding than stdout. Merging both channels can also blur errors with data. Establish clear logging and parsing policies.

PowerShell has **logical streams** (success/error/warning/verbose); when interacting with native streams, redirection rules vary by version. Do not assume `2>&1` in PowerShell preserves identical byte or object semantics as in Bash.

### 18.2. Check errors instead of judging solely by pretty output

A transcoding program may write **incomplete output** and exit nonzero. A pipeline may filter some valid lines before the upstream command fails.

In Bash, check upstream/pipe exit statuses using appropriate mechanisms (`PIPESTATUS`, `pipefail` in Bash). In PowerShell, check `$LASTEXITCODE` for native commands and `-ErrorAction Stop`/`try/catch` for cmdlets. In CMD, inspect `ERRORLEVEL` immediately after commands per program contract.

**Readable text output does not guarantee the I/O operation succeeded.**

## 19. Unicode Filenames: Not All Shells Treat Them the Same

A filename can contain Vietnamese characters or emojis. However:

- **Windows NT filesystems and Unicode APIs** generally use UTF-16-related character representations for paths, rather than defaulting to UTF-8 byte paths.
- **Unix-like filenames** are generally represented as byte strings per filesystem/API rules; many tools assume UTF-8 per locale, yet not every filename byte sequence is guaranteed to be valid UTF-8.
- Case sensitivity differs across Windows/Linux/macOS, and macOS carries historical filesystem normalization details.
- CMD, PowerShell, and Bash have **different quoting, wildcard, and escape parsing rules**.

### 19.1. Do not split pathnames by newline

On Unix-like systems, filenames can contain newlines. Using:

```bash
find . -type f | while read line; do ...
```

as an arbitrary filename transport can confuse line boundaries. With supporting tools, use **NUL-delimited** mechanisms such as `find -print0`, Bash's `read -d ''`, or filesystem APIs.

On Windows CMD, `for /F` also has its own constraints regarding lines, `eol`, encoding, and special characters. Do not use it as a general filename parser.

### 19.2. Do not use `chcp` to fix Unicode path errors across all apps

A legacy executable calling byte-oriented Windows APIs may depend on code pages, while PowerShell using .NET Unicode APIs handles paths more reliably. Changing the console code page may not fix a third-party program still calling a different API/encoding.

For file operations, **prefer explicit Unicode APIs**, quote properly per shell, and verify the path at operation time.

## 20. Source Code, Data, and Logs Need Separate Encoding Policies

Three file categories have distinct requirements:

| Category | Typical sensible default | Additional checks |
| --- | --- | --- |
| Bash scripts run directly on Unix | UTF-8 without BOM; shebang at byte 0. | LF, executable permissions, locale, version. |
| PowerShell 7+ scripts | UTF-8 without BOM is usually convenient. | Platform, version, Unicode in source, shebang. |
| `.ps1` scripts needing Windows PowerShell 5.1 | UTF-8 with BOM helps recognize Unicode source. | Editor/CI, launch method, BOM if run directly on Unix. |
| JSON/CSV data files | Per **spec/contract**; UTF-8 is usually good if format permits. | BOM, delimiter, newline, escaping, schema, charset header. |
| Machine-readable logs | Explicitly defined encoding/line ending/version; typically UTF-8. | stdout/stderr, rotation, redaction, parser, and exit code. |
| Third-party legacy data | **Keep the exact encoding required by the third party** until verified transcoding. | Actual code page, encode/decode errors, backup. |

Do not enforce “UTF-8 always” on a protocol mandating UTF-16LE or a legacy app accepting only a specific code page. Conversely, do not retain legacy code pages for new data when all components support UTF-8.

## 21. Designing CI/CD Less Dependent on Host Defaults

A reliable CI job exhibits these traits:

1. **Specify the engine**: Bash vs. PowerShell 7+ vs. Windows PowerShell 5.1/CMD.
2. **Declare input/output file encodings** via contracts and tests.
3. **Select a valid locale** on Unix if programs depend on `LC_CTYPE`/`LC_COLLATE`.
4. **Set code page only when a Windows program truly needs it**, rather than changing `chcp` globally for every step.
5. **Verify BOM and newlines** wherever formats require them.
6. **Use strict codecs** to fail fast on invalid byte sequences.
7. **Keep output separate from input** when converting, avoiding source truncation.
8. **Check exit codes** of transcoders and native CLIs.
9. **Test representative characters**: ASCII, accented Vietnamese, combining marks, non-BMP emojis.
10. **Never dump environment/locale/paths containing secrets** into public logs.
11. **Pin versions** of runtimes/native tools if encoder behavior varies across releases.
12. **Maintain rollback** in case migrating file encodings corrupts semantics.

### 21.1. Minimum test matrix

| Environment | What to verify |
| --- | --- |
| Linux Bash with installed UTF-8 locale | UTF-8 stdin/stdout, `wc -m`, `sort`, bytes, BOM. |
| Linux Bash with `C` locale | Character classification/sorting differences; avoid Unicode-aware assumptions. |
| Windows PowerShell 5.1 | `.ps1` Unicode source, `Out-File` UTF-16LE, `Set-Content -Encoding UTF8` BOM. |
| Windows PowerShell 7+ | Default UTF-8, native argv/streams, version-specific redirection. |
| CMD with initial console code page | Legacy output, batch encoding, `for /F`. |
| CMD with `chcp 65001` in test environment | Verify specific applications instead of assuming all programs switch encoding. |
| macOS PowerShell/Bash if applicable | Locale, filesystem, newlines, native executables. |

Run only cells matching **officially supported platforms**; do not alter code pages, services, or registry on shared machines just to fill a test matrix.

## 22. A Repeatable Workflow for Diagnosing Vietnamese Text Errors

A sound workflow avoids “trying 10 encodings until it looks like Vietnamese”.

### Step 1 — Record the source and where the error appears

- Was original text entered via keyboard, read from a file, API, or database?
- Did it break during file write, pipe transfer, read-back, or only on display?
- Does it occur on one host or all hosts?
- Is the runtime Windows PowerShell 5.1, PowerShell 7+, CMD, Bash, or a native tool?
- Were `chcp`, `LANG`, `LC_ALL`, or `$OutputEncoding` changed prior to the failure?

### Step 2 — Preserve original bytes

Do not open the file in an editor and click Save with a guessed encoding. Back up the original file per policy; capture a controlled **byte-level sample** and BOM. If data arrives from a pipe, use a test capturing raw bytes with an appropriate tool.

### Step 3 — Confirm the encoding contract

Rely on specs, producer details, HTTP charset, file headers, manifests, or application config. If you only have heuristics, label them explicitly as **hypotheses**.

### Step 4 — Test-decode a copy using a strict codec

If confirmed UTF-8, use a strict UTF-8 decoder. If confirmed UTF-16LE, use a UTF-16LE decoder with the right endianness. If legacy, pick the right code page and verify sentinel characters.

**Never run multiple encode/decode passes over the same source file.**

### Step 5 — Check terminal and font separately

If bytes and decoded strings are already accurate yet the screen still looks wrong, inspect the terminal app, display-time code page/locale, font, and Unicode shaping.

### Step 6 — Verify status, rollback, and business results

A readable file does not guarantee record counts, JSON schema, CSV quoting, or required hashes remain intact. Verify record counts, values, file size, and checksum/round-trip where appropriate; only then deploy real conversion with backups and rollback capability.

## 23. Common Pitfalls

| Symptom | Misconception | Remedy |
| --- | --- | --- |
| Changed font, yet CSV stays garbled. | A font is not a decoder. | Inspect bytes/encoding used by the CSV reader. |
| Ran `chcp 65001`, yet UTF-16 file still breaks. | `chcp` does not rewrite file bytes. | Use a UTF-16 decoder with the right endianness. |
| `Ã©` appears after transferring a UTF-8 file. | UTF-8 was read as a legacy code page. | Re-decode from original bytes as UTF-8. |
| `�` appears in saved output. | Replacement erased original data. | Locate original raw bytes; enable strict decoding. |
| PowerShell 5.1 writes files full of NULs. | `Out-File` may default to UTF-16LE. | Inspect BOM/bytes; specify explicit encoding per contract. |
| PowerShell 7 writes files without BOM. | Default is UTF-8 without BOM across many cmdlets. | Add BOM only when required by the consumer. |
| BOM-less UTF-8 `.ps1` breaks accents in 5.1. | Older engine may read source as ANSI. | Use UTF-8 with BOM for 5.1 source when Unicode is needed. |
| Bash shebang is not recognized. | BOM precedes `#!`. | Keep `#!` at byte 0 in Unix scripts. |
| `wc -c` and `wc -m` return different numbers. | Byte count differs from character count. | Check locale and encoding. |
| `sort` differs between CI and dev laptop. | `LC_COLLATE`/locale differs. | Pin an installed locale for the task. |
| Unicode filenames passed through `for /F` get mangled. | CMD parser/encoding/delayed expansion. | Use strongly typed file APIs or safe filename handling. |
| Emoji has `.Length` of 2. | .NET strings use UTF-16 code units. | Distinguish code unit, code point, and grapheme. |
| Changed `$OutputEncoding`, yet native stdout stays broken. | It mainly governs stdin text sent to native apps. | Inspect stdout/console/API decoding at the target. |
| Pipe displays fine, yet receiving program fails. | Producer/consumer decoders differ. | Capture raw bytes at the pipe boundary. |
| `iconv` yields clean-looking file with missing accents. | Wrong source charset or lossy skip flags used. | Use strict conversion; verify records/sentinels. |
| BOM-less file misguessed. | Absence of BOM does not identify charset. | Rely on source contract and strict validation. |
| `LC_ALL=C` breaks Unicode regexes. | C locale is not UTF-8. | Use an actually installed UTF-8 locale when multibyte characters are needed. |
| Redirected stdout is right, yet stderr is garbled. | The two channels may encode differently. | Inspect each stream and program separately. |

## 24. Security and Reliability When Transcoding

Encoding carries security implications beyond visual display:

- **Unicode confusables/homoglyphs:** two names look nearly identical yet use different code points, enabling user/file/host spoofing.
- **Normalization:** one letter can have multiple Unicode representations; inconsistent comparison can impact authorization, identity, and hashes.
- **Lenient decoders:** invalid bytes get replaced with `�` or `?`, destroying distinguishing data.
- **Byte order and BOM:** parsers trusting the file starts with a header can be tricked or fail.
- **NULs in UTF-16:** byte-oriented programs may truncate prematurely at string boundaries.
- **Input injection:** never interpolate untrusted filenames or data into `cmd /c`, `call`, `eval`, or `Invoke-Expression`, even if you believe the string is “properly encoded”.
- **Logs and secrets:** byte dumps can expose tokens, private paths, or customer data; retain only minimal authorized samples.
- **Non-atomic transcoding:** overwriting a source file with a transcoder's stdout can truncate data before an error occurs.
- **Unvalidated charsets:** clients and servers disagreeing on percent-escaping, normalization, or line endings can cause vulnerabilities when validation and execution interpret bytes differently.

Principle: **define the contract → decode explicitly → validate in appropriate canonical form → process → encode explicitly → check exit status**. Unicode encoding **does not replace** access control, input validation, parser-specific escaping, or filesystem protections.

## 25. Exercises

### Exercise A — Distinguishing code points and bytes

Given three characters `A`, `é`, `😀`, fill in a table of UTF-8 byte count, UTF-16 code unit count, and BOM-less UTF-16LE byte count. Why is `.Length` of `😀` 2 in a .NET string while a user sees one emoji?

### Exercise B — Comparing bytes via PowerShell

Use `[Text.Encoding]::UTF8.GetBytes('é')` and `[Text.Encoding]::Unicode.GetBytes('é')`, printing results with `[BitConverter]::ToString`. Compare `C3-A9` with `E9-00`. Why does `[Text.Encoding]::Unicode` specifically mean UTF-16LE rather than an arbitrary encoding?

### Exercise C — Identifying BOMs

Given three files with leading bytes:

```text
EF BB BF 41
FF FE 41 00
41
```

For each file, state which encodings can be inferred and what **cannot yet be concluded**. Why is a single `41` byte insufficient to determine source encoding?

### Exercise D — What does `chcp` change?

In CMD on a test machine, run `chcp` to note the console code page. Suppose a file is UTF-16LE—does switching to `chcp 65001` convert that file to UTF-8? Describe at least three separate layers: console, file, and native application.

Never modify a shared machine's configuration just to do an exercise.

### Exercise E — `LANG`, `LC_CTYPE`, `LC_ALL`

In Bash with the `locale` utility, run `locale charmap` and `locale -a`. Explain precedence for `LC_CTYPE`. If `LC_ALL=C` is set, can you assume `wc -m` processes UTF-8 Vietnamese the same way as a UTF-8 locale? Why or why not?

### Exercise F — Byte count vs. character count

In an actual installed UTF-8 locale, predict the output of:

```bash
printf 'é' | wc -c
printf 'é' | wc -m
```

Repeat with `e` + combining acute accent using controlled input generation. Explain the difference between **byte**, **code point**, and **grapheme cluster**.

### Exercise G — Converting UTF-16LE to UTF-8

Using the `mktemp` + `iconv` example in section 10.3 (if tools are available), compare source `41 00` and output `41`. Why does `cat` on a UTF-16 file not transcode it? Why must you write to a **separate output file**?

### Exercise H — PowerShell 5.1 and 7+

Build a comparison table for `Out-File`, `Set-Content`, `Get-Content`, and `-Encoding UTF8` in Windows PowerShell 5.1 vs. PowerShell 7+. Point out where UTF-8 **with BOM** and **without BOM** differ. Why can't you infer a `.ps1` file's source encoding from the encoding of files that the script writes?

### Exercise I — BOM and Unix shebangs

A Bash script starts with bytes `EF BB BF 23 21`, where `23 21` is `#!`. Why do some Unix systems fail to execute the script directly via shebang? If a `.ps1` script must run under Windows PowerShell 5.1 and contains Vietnamese text, how do its BOM needs differ?

### Exercise J — Strict decoder and lost accents

Use `[Text.UTF8Encoding]::new($false, $true)` to decode a valid UTF-8 byte sequence. Test an invalid UTF-8 byte sequence **in memory** and catch the exception. Why shouldn't you use automatic `�` replacement mode when converting critical records?

### Exercise K — Multi-layered mojibake

Suppose bytes `C3 A9` are valid UTF-8 for `é`, yet a reader decodes them as `Ã©` and re-saves the corrupted string as UTF-8. Why is the new file still valid UTF-8? To recover reliably, what evidence do you need and why shouldn't you keep toggling encodings on that file?

### Exercise L — Native stdin/stdout

In PowerShell, compare the purposes of `$OutputEncoding` and `[Console]::OutputEncoding`. If an external program reads UTF-8 stdin yet writes a Windows code page on stdout, is changing `$OutputEncoding` enough to fix its output? Which boundary must be measured?

### Exercise M — CMD `/u` and redirection

Read `cmd /?` to confirm `/a` and `/u` on your Windows environment. Why does `cmd /u` affect **output of internal commands to files/pipes** without guaranteeing every external executable prints UTF-16?

### Exercise N — CI producing Vietnamese logs

Design a job running on UTF-8 Linux and Windows PowerShell 7:

1. Confirm the exact shell/runtime.
2. Define UTF-8 logging, newline policy, and error handling.
3. Produce a line containing Vietnamese, combining marks, and an emoji in a test directory.
4. Verify raw bytes, strict decoding, and BOM per contract.
5. Capture exit codes of writing/transcoding programs.
6. Avoid logging environment variables containing secrets.
7. Maintain backups and rollback if converting production output.

Explain why a pretty terminal screenshot is insufficient as an encoding test.

### Exercise O — Unicode filenames in Bash/CMD/PowerShell

A directory contains a filename with Vietnamese characters, spaces, and `!`. Compare:

- CMD's `for /F` with delayed expansion.
- A Bash loop reading lines from `find` without NUL delimiters.
- `Get-ChildItem -LiteralPath` or .NET filesystem APIs in PowerShell.

Analyze where each can misidentify name boundaries, lose accents, or reinterpret special characters. Do not use examples that delete files.

### Exercise P — Diagnosing `???` or `�`

A system receives logs containing `"L?i"` or `"L�i"`. Outline two distinct investigative paths: a legacy encoder replacing characters on write, and a misconfigured decoder on read. When is the original needed for recovery? Why won't `chcp 65001` on the log-reading machine reconstruct the lost letters?

### Exercise Q — Normalization and identity

Two strings `é` (U+00E9) and `e` + U+0301 look nearly identical. Compare their code point counts and UTF-8 byte counts. For an application using strings as data keys or filenames, when should you normalize to NFC/NFD, and when must you preserve exact bytes due to digital signatures/hashes or protocol contracts?

### Exercise R — Choosing encodings by contract

Given three requirements:

1. New JSON data exchanged between Linux and Windows.
2. A Vietnamese `.ps1` source file that must run in Windows PowerShell 5.1.
3. A legacy device supporting only a manufacturer-specified code page.

Choose the encoding for each case, list the BOM/decoder/output encoding items to verify, and explain why no single `chcp` value or “UTF-8 everywhere” rule can replace per-contract engineering.

**Expected learning outcomes:** learners can distinguish **Unicode code points, UTF-8 bytes, and UTF-16 code units**, understand BOM/LE/BE and how code pages, locale, and terminal fonts differ; know how to query `chcp`, `LANG`/`LC_CTYPE`/`LC_ALL`, inspect raw bytes via `od` and .NET APIs, recognize encoding differences between Windows PowerShell 5.1 and PowerShell 7+, transcode with explicit source/target encodings, avoid mojibake or data loss, and design Bash/PowerShell/CMD pipelines and scripts with safe, verifiable text I/O.
