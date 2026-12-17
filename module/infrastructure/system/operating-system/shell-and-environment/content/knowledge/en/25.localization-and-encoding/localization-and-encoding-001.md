# Distinguishing Bytes, Characters, and Display Strings

> **Chapter:** Localization and Encoding  
> **Context:** In a command-line environment, a program may read **bytes**, decode them into **Unicode characters**, group them into units that a user perceives as a single character, and then render them on screen using **glyphs** and terminal display cells. This lesson belongs to the general shell and environment fundamentals, comparing POSIX shell/Bash with PowerShell without depending on any single programming language.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **bit**, **byte**, **Unicode code point**, **code unit**, **grapheme cluster**, **glyph**, and **terminal column**.
2. Explain why a Vietnamese character or an emoji can occupy multiple bytes in UTF-8.
3. Understand how two visually identical strings can have different numbers of code points or bytes, such as `é` and `e + combining acute accent`.
4. Distinguish UTF-8, UTF-16LE, and legacy encodings, as well as recognize BOM, LF, and CRLF at the byte level.
5. Understand the practical meaning of `LC_CTYPE`, `LANG`, `LC_ALL`, and `locale charmap` for text processing on Unix.
6. Use `printf`, `wc -c`, `wc -m`, `od`, and `iconv` to inspect data without corrupting the original data.
7. Avoid confusing `$` + parameter expansion character counting in Bash with terminal display width.
8. Distinguish PowerShell/.NET `.Length` (UTF-16 code units) from UTF-8 byte count and grapheme cluster count.
9. Understand why `chcp`, font, terminal, file encoding, and PowerShell output encoding are separate layers.
10. Write automation scripts that handle filenames, output, logs, and Unicode data safely with decoding error checks.

**Scope:** Shell examples are for observing behavior—not changing machine-wide locale, modifying encodings of real files, or transcoding unique unbacked-up data. Character/emoji width results may vary across terminals and Unicode library versions.

## 2. Six Layers of Text: From Bytes to Visual Output

Imagine a line of text in a file passing through these layers:

~~~text
File / pipe / network:
  [E1] [BA] [AF]                     <-- UTF-8 bytes
        |
        | decode UTF-8
        v
  U+1EAF                              <-- Unicode code point "ắ"
        |
        | segmentation / composition
        v
  grapheme cluster "ắ"                <-- a unit perceived by the reader
        |
        | text shaping / font
        v
  rendered glyph                      <-- shape on the screen
        |
        | terminal layout
        v
  display cells/columns              <-- depends on renderer/terminal
~~~

Not every case maps one-to-one across every layer. A single grapheme may consist of **multiple code points**, may be drawn by a font using **one or more glyphs**, and may occupy a **number of terminal columns** different from its byte count.

### 2.1. Bits and bytes

- A **bit** is a 0 or 1 unit.
- A **byte** on common modern systems consists of 8 bits, representing values from 0 to 255.
- Files, pipes, sockets, and many I/O APIs transport a **sequence of bytes**. Bytes by themselves do not declare “this is Vietnamese” or “this is an emoji”.
- A byte `0xE1` only has meaning when decoded with the right encoding at the right position in a byte stream.

### 2.2. Character, code point, and code unit

The word “character” is often used in multiple senses. In programming, you need to be specific:

| Concept | Primary meaning | Example |
|---|---|---|
| **Unicode code point** | A position in the Unicode code space, written `U+...`. | `U+1EAF` is the precomposed letter `ắ`. |
| **Unicode scalar value** | A code point valid for UTF-8 encoding; excludes the surrogate range U+D800–U+DFFF. | `U+1F600`. |
| **Code unit** | The storage unit of a specific encoding. | UTF-16 uses 16-bit code units; non-BMP emojis typically require two units. |
| **Grapheme cluster** | The unit a reader typically perceives as one character. | `e` with a combining acute accent is perceived as `é`. |
| **Glyph** | The visual shape drawn by a font/text renderer. | Rendered accent marks, ligatures, or emojis. |
| **Terminal display cell** | A display cell in a terminal's grid layout. | Latin letters are usually 1 cell; many emojis are usually 2 cells. |

**There is no single `length` operation** that is accurate for all of these concepts. Whenever you see “string length = 5”, ask: 5 **bytes**, 5 **UTF-16 code units**, 5 **code points**, 5 **grapheme clusters**, or 5 **display columns**?

### 2.3. Unicode is not a specific encoding

**Unicode** is a character encoding standard defined in terms of code points and associated rules. **UTF-8** and **UTF-16** are ways of representing Unicode text as code units/bytes.

For the same code point `U+1EAF`, UTF-8 writes three bytes `E1 BA AF`, whereas UTF-16LE writes two bytes `AF 1E` (excluding BOM). Both decode to the **same Unicode character**, yet the byte data is **not identical**.

### 2.4. What the user sees is not synonymous with a code point

The sequence `e` followed by **combining acute accent** `U+0301` has two code points:

~~~text
U+0065  LATIN SMALL LETTER E
U+0301  COMBINING ACUTE ACCENT
                    |
                    v
                   é       (typically renders as a single accented letter)
~~~

Meanwhile, the precomposed letter `é` is **one** code point `U+00E9`. Both typically render identically, yet their byte sequences, code point counts, and byte-level comparisons **differ**.

### 2.5. Glyphs are not units for slicing strings

Fonts may combine two characters into a ligature, position diacritics specially, or render emojis with custom artwork. A code point may also require font fallback to have a drawable shape.

**Do not count glyphs by counting code points**, and **do not slice strings by glyph**: glyphs are the output of rendering, not a fixed structure of the byte stream.

## 3. UTF-8 Represents Code Points Using One to Four Bytes

In valid UTF-8, each Unicode scalar value is encoded using **1–4 bytes**:

| Code point range | UTF-8 length | Examples |
|---|---:|---|
| U+0000–U+007F (ASCII) | 1 byte | `A`, digit 7, space, LF. |
| U+0080–U+07FF | 2 bytes | `é` (U+00E9). |
| U+0800–U+FFFF, excluding surrogates | 3 bytes | `ắ` (U+1EAF), many Asian characters. |
| U+10000–U+10FFFF | 4 bytes | `😀` (U+1F600). |

### 3.1. Exact byte-level examples

| String | Code points | UTF-8 bytes (hex) | Total bytes |
|---|---|---|---:|
| `A` | U+0041 | `41` | 1 |
| Precomposed `é` | U+00E9 | `C3 A9` | 2 |
| `e` + U+0301 | U+0065, U+0301 | `65 CC 81` | 3 |
| Precomposed `ắ` | U+1EAF | `E1 BA AF` | 3 |
| `😀` | U+1F600 | `F0 9F 98 80` | 4 |
| `👩‍💻` | U+1F469, U+200D, U+1F4BB | `F0 9F 91 A9 E2 80 8D F0 9F 92 BB` | 11 |

**Observation:** The emoji `👩‍💻` is typically perceived by users as a single icon, yet it consists of three code points, five UTF-16 code units, and **11 bytes** in UTF-8.

### 3.2. Why isn't UTF-8 “one byte per character”?

UTF-8 keeps basic ASCII characters at one byte for compatibility with many legacy tools, while expanding up to four bytes to represent all Unicode scalar values. Therefore, a Vietnamese text file can have more bytes than the number of visible letters.

Byte length is insufficient to estimate word count, character count, column width, or input character count.

### 3.3. UTF-8, UTF-16, and UTF-16LE differ

| Encoding | Primary unit | Key properties |
|---|---|---|
| UTF-8 | 8-bit byte | ASCII uses 1 byte; scalar values use 1–4 bytes; byte-order independent. |
| UTF-16 | 16-bit code unit | Code points outside BMP use a **surrogate pair** of 2 units; byte order must be known. |
| UTF-16LE | UTF-16 little-endian | `A` becomes `41 00` without BOM. |
| UTF-16BE | UTF-16 big-endian | `A` becomes `00 41` without BOM. |
| Windows legacy code pages | Depends on code page | Not guaranteed to represent all Unicode characters; prone to data loss during transcoding. |

**UTF-16 does not mean every code point is exactly two bytes**: characters outside the BMP require four bytes (two UTF-16 code units). And a **UTF-16 code unit is not necessarily a displayable character**.

## 4. Grapheme Cluster: The Character Users Usually Perceive

### 4.1. A grapheme can consist of multiple code points

Unicode defines rules for **grapheme segmentation** (grapheme cluster boundaries). In many interfaces, when a user presses Backspace or moves the cursor by character, the application aims for **grapheme** units rather than individual bytes.

| Content | Code points | *Typical* grapheme count | Explanation |
|---|---:|---:|---|
| `A` | 1 | 1 | ASCII letter. |
| Precomposed `é` | 1 | 1 | U+00E9. |
| `e` + U+0301 | 2 | 1 | Base letter and combining mark. |
| `🇻🇳` | 2 | 1 | Two regional indicator code points forming a flag. |
| `👩‍💻` | 3 | 1 | Emoji sequence with zero width joiner (ZWJ). |

The grapheme count may differ when using older Unicode libraries or environments without full support for newer emoji rules. A “grapheme” is also not synonymous with a **terminal cell**.

### 4.2. Precomposed vs. combining Vietnamese diacritics

A Vietnamese word can be constructed using different Unicode representations:

~~~text
Precomposed ắ:
   U+1EAF

a + breve + acute accent:
   U+0061 U+0306 U+0301

Readers typically see:
   "ắ" and "ắ"

Yet the byte sequence, code point count, and code unit length differ.
~~~

This is why **byte counting** should not be used to enforce a “maximum 10 characters” limit in a name input form or text UI. A sound limit must explicitly specify whether it restricts **transport byte size** or **user-perceived characters**.

### 4.3. ZWJ and emoji sequences

U+200D (ZERO WIDTH JOINER) can join emojis into a single sequence. For example, `👩‍💻` contains:

~~~text
U+1F469  WOMAN
U+200D   ZERO WIDTH JOINER
U+1F4BB  PERSONAL COMPUTER
~~~

In a supporting terminal, it typically looks like one emoji. On an unsupported renderer, it may appear as two separate icons or replacement glyphs. **The bytes do not change just because rendering differs.**

### 4.4. Unicode segmentation is not version-invariant

Grapheme cluster rules, emoji data, text shaping, and font support evolve across Unicode/OS/runtime versions. If a product requires exact grapheme limits, test with a **version-pinned** segmentation library rather than counting combining marks or ZWJ with a few `if` statements.

## 5. Unicode Normalization: Looking Alike Does Not Mean Identical Bytes

### 5.1. NFC and NFD

Unicode defines normalization forms such as:

- **NFC:** Normalizes by canonical composition where possible; `e` + U+0301 typically becomes `é`.
- **NFD:** Canonical decomposition; `é` typically splits into `e` + U+0301.
- **NFKC/NFKD:** Also applies **compatibility equivalence**, which may alter formatting-significant representations; do not automatically alter user data without an explicit contract.

Example with the exact same content “é”:

~~~text
NFC:    U+00E9               UTF-8: C3 A9
NFD:    U+0065 U+0301        UTF-8: 65 CC 81
~~~

The two byte sequences differ, and raw ordinal string comparisons may return different results. Some systems have built-in normalized comparison mechanisms, but **you cannot assume every API, filesystem, or database normalizes automatically**.

### 5.2. Encoding does not perform normalization automatically

**Encoding to UTF-8 does not automatically convert a string to NFC.** UTF-8 only specifies how to turn each Unicode scalar value into bytes. If the data before encoding is `U+0065 U+0301`, UTF-8 still stores those two code points unless the program explicitly performs normalization.

This matters when:

1. Comparing accented filenames.
2. Searching for text inside files.
3. Computing hashes from content.
4. Generating database/cache keys.
5. Verifying data signatures and protocols with canonicalization.

Do not blindly normalize content used as input for **digital signatures, published hashes, or byte-exact protocols**: changing bytes changes the result. When canonicalization is needed, agree on it at the **data boundary**, test it, and preserve the original.

### 5.3. Locale-sensitive comparison is a separate concern

Unicode normalization (NFC/NFD), ordinal byte/codepoint comparison, and **locale-based** sorting are **three different layers**. Two visually identical names may compare equal under a linguistic comparison yet differ by bytes. Conversely, two strings in the same normalization form may still sort differently across different locales.

## 6. Terminal Column Count Is Not String Length

### 6.1. The grid-based terminal model

Many terminals lay out the screen in **character columns**. A simple Latin character typically occupies one cell, while many East Asian wide characters or emojis typically occupy two cells. Combining marks usually add zero columns, though this depends on the terminal, font, and Unicode width table.

~~~text
Columns: 1 2 3 4 5 6 7 8 ...
         A B C                       three cells (typical)
         [漢]                        two cells (typical)
         [😀]                        two cells (typical)
~~~

**There is no universal formula:** column count = Unicode code point count. Terminals may handle ZWJ emojis, East Asian ambiguous width, control characters, and font fallback differently.

### 6.2. Combining marks usually have width 0, not the whole cluster

For `e` + U+0301, the base glyph occupies a column, and the acute accent is drawn over the base character. Naively summing per-code-point widths can still fail for ZWJ emojis or cluster rules.

**Grapheme count is not display width either:** one emoji grapheme may occupy two columns; one Latin grapheme typically occupies one column.

### 6.3. Tabs do not have a fixed width

Byte `09` is TAB. It typically moves the cursor to the **next tab stop**, so how many columns it “occupies” depends on the **current cursor position** and how the terminal configures tab stops. `\t` does not always equal four or eight spaces.

Similarly, `\r` (carriage return), `\b` (backspace), and control sequences can **move the cursor**. When encountering them, “display length” cannot be computed from code point counts alone.

### 6.4. ANSI escape sequences carry bytes but usually draw no characters

A program may print color codes:

~~~text
ESC [ 3 1 m   RED   ESC [ 0 m
^^^^^^^^^^^         ^^^^^^^^^
change color        reset style
~~~

The ESC character, brackets, digits, and `m` are present in the byte stream, but an ANSI-supporting terminal uses them to **change color** rather than displaying them as text columns. Therefore, byte/character counts can be much larger than the visible `RED` characters.

### 6.5. Fonts and glyph fallback

Not seeing a nice emoji does not mean data was lost: the terminal may be using a font missing that glyph or lacking shaping support. Conversely, seeing “�” may indicate that **decoding replaced invalid bytes**, which is different from lacking a font glyph for a valid code point.

When debugging, inspect **source bytes** first, then encoding, Unicode code points, and finally the renderer/font.

## 7. Locale on Unix: Encoding Does Not Live Solely in the File

### 7.1. Environment locale affects how programs interpret text

On POSIX/Unix, locale is a set of language and regional settings. Common variables:

| Variable | Role |
|---|---|
| `LANG` | Default locale value for categories not explicitly overridden. |
| `LC_CTYPE` | Character classification and multibyte character handling; affects how many characters utilities recognize. |
| `LC_COLLATE` | Sorting order and ranges/patterns depending on the utility. |
| `LC_MESSAGES` | Language for diagnostic messages in supporting tools. |
| `LC_NUMERIC` | Number representation (e.g., decimal separator) in applicable APIs/utilities. |
| `LC_TIME` | Date and month formatting in supporting programs. |
| `LC_ALL` | Overrides all locale categories for the process. |

The general precedence for a category such as `LC_CTYPE` is usually:

~~~text
LC_ALL (if set)
   > LC_CTYPE (if set)
       > LANG
           > program/system default locale
~~~

You do not need to change machine-wide locale to test this lesson. Use a **per-command environment assignment** or an isolated subshell.

### 7.2. Inspecting locale in the current terminal

~~~sh
locale
locale charmap
printf 'LANG=<%s> LC_CTYPE=<%s> LC_ALL=<%s>\n' \
    "${LANG-}" "${LC_CTYPE-}" "${LC_ALL-}"
~~~

`locale charmap` reports the character encoding name of the active locale, such as `UTF-8` or an equivalent name. If the system lacks the `locale` utility, the first two commands may not run; do not treat that as proof that files lack Unicode.

### 7.3. The C/POSIX locale is typically byte/ASCII-oriented

~~~sh
LC_ALL=C locale charmap
~~~

On many Unix systems, this yields something like `ANSI_X3.4-1968` or `US-ASCII`. It indicates that the C locale environment uses a restricted character set—not that UTF-8 bytes in files have disappeared.

Use `LC_ALL=C` to request deterministic byte-level processing in many utilities, such as comparing ASCII-only protocol data; do not use it when you actually want to count Vietnamese **Unicode characters**.

### 7.4. Do not assume C.UTF-8 exists on every machine

Some Linux environments have `C.UTF-8` or `en_US.UTF-8`, but installed locale names and lists **vary across OSes/images**. Before setting a specific locale in CI:

~~~sh
locale -a
~~~

If a minimal image lacks the desired locale name, commands may emit warnings and accented character counts may produce different results. Identify locales actually supported by the environment rather than guessing locale names.

### 7.5. LC_CTYPE and LANG do not govern decoding in every program

An application may hardcode its input encoding as UTF-8 **independently of locale**, or expose its own `--encoding` option. Conversely, some Unix utilities rely on locale to decide which byte sequences form a “character”.

Therefore:

- **File encoding** is how data is written to bytes.
- **Locale** is the environment policy a program may consult.
- **Terminal encoding** is how the terminal communicates text bytes, which must also stay consistent.
- **Font/rendering** determines how code points appear on screen.

Adjusting one of the four layers does not automatically fix the other three.

## 8. POSIX Shell: Counting Bytes and Characters with wc

### 8.1. wc -c counts bytes

~~~sh
printf '%s' 'é' | wc -c
~~~

In an environment where the command is entered in UTF-8, the numeric output is:

~~~text
2
~~~

`printf '%s'` avoids appending a trailing newline. Using `echo` typically adds a trailing newline (**one byte** for LF, or more depending on context), causing the measurement to include more than just the target text.

### 8.2. wc -m counts characters according to locale

~~~sh
printf '%s' 'é' | wc -m
~~~

In a UTF-8-capable locale with valid data, the typical result is:

~~~text
1
~~~

`wc -m` counts **characters recognized by the locale**—for valid UTF-8 input, this usually corresponds to Unicode code points. It **does not count grapheme clusters**.

### 8.3. Same bytes, different locale, different character count

~~~sh
printf '%s' 'é' | LC_ALL=C wc -m
~~~

In a typical byte-oriented C locale, the character count may become:

~~~text
2
~~~

The key point is that **the bytes did not change**: `printf` still emits two UTF-8 bytes, but `wc -m` interprets them according to the `LC_CTYPE` of the `wc` process itself. If data contains bytes invalid under the locale, utilities may skip them or behave differently; **do not mechanically assume `wc -m` always equals `wc -c` across all implementations**.

### 8.4. wc -l counts newlines, not intuitive lines

~~~sh
printf '%s' 'hello' | wc -l
printf 'hello\n' | wc -l
~~~

Outputs in order:

~~~text
0
1
~~~

`wc -l` typically counts **newline characters**; a file whose final line does not end with LF may still be considered one line by a reader, yet `wc -l` returns `0`. Do not use `wc -l` as a character count.

### 8.5. Bash parameter expansion length differs from byte count

In Bash:

~~~bash
text='é'
printf 'bash-length=%s\n' "${#text}"
printf '%s' "$text" | wc -c
printf '%s' "$text" | wc -m
~~~

With Bash and a UTF-8 locale, the `$` + `{#text}` syntax typically returns `1` for one Unicode code point, while `wc -c` returns `2`. With `LC_ALL=C`, Bash's measurement may be byte-based instead of Unicode character-based.

**Startup-session caution:** Locale affects how Bash and utilities parse characters; the reliable approach is to spawn a **child** Bash process with the locale set **before startup**, rather than arbitrarily toggling `LC_ALL` mid-way through a complex running script.

### 8.6. printf is better suited than echo for experiments

`echo` has historical differences regarding `-n`, backslash escapes, and newlines across shells and environments. When exact bytes matter, use:

~~~sh
printf '%s' "$text"
printf '%s\n' "$text"
~~~

The first **does not add a newline**; the second adds `\n`. To emit a NUL byte for pipe inspection, you can use `printf '\000'`, but **do not try to store NUL bytes in a shell variable**: standard shell variables cannot safely represent strings containing NUL.

## 9. Reading Raw Bytes with od: Do Not Guess from the Screen

### 9.1. od -An -tx1 prints hex bytes

~~~sh
printf '%s' 'é' | od -An -tx1
~~~

Typical output (spacing formatted by `od`):

~~~text
 c3 a9
~~~

`od` inspects **bytes** without decoding them as Unicode. It is useful when the terminal displays replacement characters, question marks, or garbled text.

### 9.2. Comparing two representations of é

~~~sh
# Precomposed letter:
printf '%s' 'é' | od -An -tx1

# Letter e and combining acute accent:
printf 'e\0314\0201' | od -An -tx1
~~~

Expected results when the precomposed string is passed as UTF-8:

~~~text
 c3 a9
 65 cc 81
~~~

`printf 'e\0314\0201'` uses POSIX `\0ddd` escapes to emit the two octal bytes `314` = `CC` and `201` = `81`, avoiding reliance on an invisible combining mark character in the editor.

### 9.3. od alone does not tell you which encoding the bytes belong to

The sequence `C3 A9` is valid UTF-8 for `é`. If read as Windows-1252 or Latin-1, the screen may display `Ã©`. `od` reveals the underlying bytes, while the true encoding must come from the **protocol, metadata, configuration, or data source contract**—not from a single display rendering.

Do not randomly try multiple encodings and overwrite the source file when the origin of the bytes is unknown.

## 10. wc -L and Terminal Width: Use Within Its Limits

### 10.1. wc -L is a GNU extension

GNU Coreutils supports:

~~~sh
printf '%s\n' 'abc' | wc -L
~~~

Typical result:

~~~text
3
~~~

GNU `wc -L` returns the **maximum display width in columns** across lines, based on the locale and GNU `wc`'s own assumptions (such as tab stops every eight columns). This is **not a portable POSIX option**, and there is no guarantee it matches every terminal's renderer.

### 10.2. Why not use wc -L to count graphemes?

With East Asian wide characters, combining marks, ZWJ emojis, ANSI escapes, and varying Unicode versions, `wc`'s width algorithm does not necessarily match a real terminal. It also has to account for tabs, CR, and backspaces at the column level.

If you need simple text table alignment in a GNU environment with a pinned locale, `wc -L` can serve as a rough indicator. If you need accurate Unicode UI layout, use a width/grapheme library matching the **target terminal**, rather than just calling `wc -L`.

### 10.3. Experiment with ANSI colors

~~~sh
printf '\033[31mRED\033[0m' | wc -c
~~~

The expected result is `12` bytes (5-byte color start code + 3-byte `RED` + 4-byte reset code), while a terminal supporting escape sequences typically draws only the three letters `RED`.

Do not treat `wc -L` output on strings containing ANSI sequences as a verification standard for renderer colors/widths. If logs are machine-parsed, **disable ANSI color output from the emitting program** instead of stripping ESC bytes with unsafe regexes.

### 10.4. Tabs, control characters, and terminal wrapping

| Component | Bytes in stream? | Code point? | Effect on terminal |
|---|---|---|---|
| ASCII `A` | Yes: `41` | Yes: U+0041 | Usually one cell. |
| TAB | Yes: `09` | Yes: U+0009 | Advances to next tab stop. |
| LF | Yes: `0A` | Yes: U+000A | Moves to next line. |
| CR | Yes: `0D` | Yes: U+000D | Returns to start of line on many terminals. |
| ANSI `ESC[31m` | Multiple bytes | Escape/control characters | Changes color/attributes; usually draws no text. |
| Combining mark | Bytes in UTF-8 | Code point | Usually drawn over the base character. |

When a terminal automatically **wraps** because it hits the line width, the number of displayed lines can exceed the number of newlines in the byte stream. Hence `wc -l` does not measure “number of lines on screen” either.

## 11. Byte-Order Mark, LF/CRLF, and Invisible Bytes

### 11.1. A BOM can appear before the first character

Some Unicode files include a **byte-order mark (BOM)**:

| Form | Leading bytes in file |
|---|---|
| UTF-8 with BOM | `EF BB BF`. |
| UTF-16LE with BOM | `FF FE`. |
| UTF-16BE with BOM | `FE FF`. |

UTF-8 does not need byte ordering, so a BOM serves no endian-selection purpose in UTF-8. In some environments a UTF-8 BOM is used as a signature; in other Unix environments, it may be treated as a `U+FEFF` character at the start of input and break shebang, CSV header, or key parsing.

### 11.2. LF and CRLF differ at the byte level

~~~text
Text: "A" + line break

Unix LF:
  41 0A               (2 bytes)

Windows CRLF:
  41 0D 0A            (3 bytes)

Text UTF-8 BOM + A + LF:
  EF BB BF 41 0A      (5 bytes)
~~~

All three may be displayed by an editor as **a line with the letter A followed by a line break**, yet their byte counts differ. Byte-counting tools, checksums, and binary diffs detect the difference.

### 11.3. NUL is not an empty character

Byte `00` is NUL. It is **not the same as a zero-length string**:

~~~text
empty byte sequence:   (no bytes)
one NUL byte:          00
empty string:          data may be stored with length = 0
NUL character:         data containing byte 00 in UTF-8/ASCII
~~~

In many Unix shells, shell variables cannot hold NUL as an ordinary character. In some C APIs, NUL is the **string terminator**. Distinguish data bytes, runtime strings, and command-line argument passing rules.

### 11.4. Do not assume a file that looks like text is definitely UTF-8

Leading bytes `FF FE` may suggest UTF-16LE with BOM, but they are not absolute proof in unformatted data. For files **without a BOM**, encoding detection can be ambiguous; rely on the data source or metadata.

### 11.5. Line endings are a byte property, not geography

A file on Windows can use LF, and a file on Unix can contain CRLF. Editors, Git, formatters, network protocols, or libraries may alter newlines when writing. Do not infer from **which OS is currently opening the file** that the file definitely uses that OS's newline convention.

Do not modify line endings on files used for **digital signatures, hash verification, binary protocols, or byte-sensitive scripts** unless you understand the contract.

## 12. Reading, Decoding, and Transcoding Are Not the Same Operation

### 12.1. Three distinct operations

~~~text
read raw bytes     ->  0xC3 0xA9                 (no encoding knowledge needed)
decode UTF-8       ->  code point U+00E9        (requires correct encoding)
encode UTF-16LE    ->  0xE9 0x00                 (produces new output bytes)
~~~

Choosing the wrong encoding when decoding causes the program to display strange characters even when **the source bytes are completely valid**. If a decoder uses replacement fallback, invalid bytes may be replaced with `U+FFFD`—the replacement character `�`—and original information is lost in the decoded string.

### 12.2. Transcoding with iconv

On Unix, `iconv` supports converting between several encodings:

~~~sh
# Syntax example, NOT required to run on real files:
# iconv -f UTF-16LE -t UTF-8 source.txt > converted.txt
~~~

`-f` is **from encoding**; `-t` is **to encoding**. Only convert once you have confirmed source and target encodings and have a plan to verify output. Some utilities offer `//TRANSLIT` or `//IGNORE` options, which are non-portable and can drop or alter characters.

### 12.3. Fileless experiment

If `iconv` is already available, test with valid UTF-8 data:

~~~sh
printf '%s' 'é' |
    iconv -f UTF-8 -t UTF-16LE |
    od -An -tx1
~~~

Typical result:

~~~text
 e9 00
~~~

Transcoding **does not change the Unicode code point**, but changes the byte representation. If `iconv` is absent in a minimal image, you may skip this optional lab; do not install/run extra administrative packages solely for this lesson.

### 12.4. When to report an error instead of replacing characters?

If a program handles configs, paths, identifiers, JSON, or data used for hashes/signatures, encountering invalid UTF-8 bytes should **raise an error and preserve original bytes** rather than silently substituting `�`. For display UIs, replacement may be acceptable by contract, provided you recognize that data lost information.

### 12.5. Double encoding and mojibake

One mis-decoding pass can turn UTF-8 bytes `C3 A9` into `Ã©`. If that corrupted string is encoded as UTF-8 again, the output bytes change once more. This is not a simple font bug.

Investigation workflow:

1. Identify the bytes **actually** stored/transmitted.
2. Identify the encoding the source program **used**.
3. Identify the decoder the target program **used**.
4. Check whether the corrupted string was written/re-encoded again.
5. Test on sample data; never overwrite the sole original file.

## 13. PowerShell and .NET: String.Length Is Not Byte Count

### 13.1. Strings in .NET are based on UTF-16 code units

PowerShell uses .NET's `System.String` for text strings. `$text.Length` returns the count of **UTF-16 code units**, not the count of UTF-8 bytes.

~~~powershell
$ascii = 'A'
$accented = [string][char]0x00E9
$emoji = [char]::ConvertFromUtf32(0x1F600)

Write-Output ('A length={0}' -f $ascii.Length)
Write-Output ('é length={0}' -f $accented.Length)
Write-Output ('emoji length={0}' -f $emoji.Length)
~~~

Output:

~~~text
A length=1
é length=1
emoji length=2
~~~

`U+1F600` is a code point outside the BMP, represented in UTF-16 by a **surrogate pair**, so `.Length` is 2 even though users typically see **one emoji**.

### 13.2. Counting UTF-8 bytes with Encoding

~~~powershell
$text = [char]::ConvertFromUtf32(0x1F600)
$byteCount = [System.Text.Encoding]::UTF8.GetByteCount($text)

Write-Output ('utf16-units={0}' -f $text.Length)
Write-Output ('utf8-bytes={0}' -f $byteCount)
~~~

Output:

~~~text
utf16-units=2
utf8-bytes=4
~~~

`GetByteCount()` **simulates UTF-8 encoding of the in-memory string**; it does not measure the original byte size of a file if the file used another encoding or if data was decoded incorrectly.

### 13.3. Viewing hex bytes in PowerShell

~~~powershell
$s = [string][char]0x00E9
$bytes = [System.Text.Encoding]::UTF8.GetBytes($s)

$hex = ($bytes | ForEach-Object { $_.ToString('X2') }) -join ' '
Write-Output $hex
~~~

Output:

~~~text
C3 A9
~~~

Here the bytes are generated in memory from the string `é`, without modifying files. To inspect what a file **actually stores on disk**, use a raw-byte reading API rather than reading text with `Get-Content` and re-encoding it.

### 13.4. Two visually identical strings in .NET

~~~powershell
$nfc = [string][char]0x00E9
$nfd = 'e' + [char]0x0301

Write-Output ('nfc utf16-units={0} utf8-bytes={1}' -f
    $nfc.Length, [Text.Encoding]::UTF8.GetByteCount($nfc))

Write-Output ('nfd utf16-units={0} utf8-bytes={1}' -f
    $nfd.Length, [Text.Encoding]::UTF8.GetByteCount($nfd))

Write-Output ('ordinal-equal={0}' -f
    [string]::Equals($nfc, $nfd, [StringComparison]::Ordinal))
~~~

Output:

~~~text
nfc utf16-units=1 utf8-bytes=2
nfd utf16-units=2 utf8-bytes=3
ordinal-equal=False
~~~

Although both strings typically render as `é`, their code unit sequences differ, so ordinal comparison returns `False`.

### 13.5. Normalize before comparing when the contract allows

~~~powershell
$nfc = [string][char]0x00E9
$nfd = 'e' + [char]0x0301

$normalizedA = $nfc.Normalize([Text.NormalizationForm]::FormC)
$normalizedB = $nfd.Normalize([Text.NormalizationForm]::FormC)

Write-Output ('equal-after-NFC={0}' -f
    [string]::Equals($normalizedA, $normalizedB, [StringComparison]::Ordinal))
~~~

Output:

~~~text
equal-after-NFC=True
~~~

Do not automatically normalize data used for hashes, signatures, protocol keys, or inputs defined as **byte-exact**.

## 14. Counting Text Elements: StringInfo Is Not Screen Width

### 14.1. .NET StringInfo segments text elements

`[System.Globalization.StringInfo]` provides an API to iterate over **text elements**, which approximate grapheme clusters:

~~~powershell
function Get-TextElementCount {
    param([Parameter(Mandatory = $true)][string]$Text)

    $enumerator = [Globalization.StringInfo]::GetTextElementEnumerator($Text)
    $count = 0

    while ($enumerator.MoveNext()) {
        $count++
    }

    return $count
}

$precomposed = [string][char]0x00E9
$decomposed = 'e' + [char]0x0301

Write-Output (Get-TextElementCount -Text $precomposed)
Write-Output (Get-TextElementCount -Text $decomposed)
~~~

Result for both representations of `é`:

~~~text
1
1
~~~

**Note:** Prior to .NET 5, `StringInfo` had limitations with complex grapheme cluster segmentation. For ZWJ emojis, do not assume identical text element counts between Windows PowerShell 5.1 and modern PowerShell 7. This is a **runtime/Unicode data version dependency**, not altered bytes.

### 14.2. Counting Unicode scalar values requires a different API

On .NET runtimes that support `System.Text.Rune`, you can iterate over Unicode scalar values instead of individual UTF-16 code units. Conceptual example on .NET 5+:

~~~csharp
string text = "😀";

int codePoints = 0;
foreach (System.Text.Rune rune in text.EnumerateRunes())
{
    codePoints++;
}

Console.WriteLine(text.Length); // 2 UTF-16 code units
Console.WriteLine(codePoints);   // 1 Unicode scalar value
~~~

This is a **C#** example, not a command to run directly in a PowerShell console. Windows PowerShell 5.1 runs on .NET Framework and does not include a built-in `Rune` API by default.

### 14.3. Do not blindly use Substring on emojis

In .NET:

~~~powershell
$emoji = [char]::ConvertFromUtf32(0x1F600)
# Taking only one UTF-16 code unit from a surrogate pair:
$broken = $emoji.Substring(0, 1)
Write-Output ('fragment length={0}' -f $broken.Length)
~~~

`$broken` may contain an **unpaired surrogate**, which is no longer a valid Unicode scalar value. When encoded to UTF-8, the encoder may substitute a replacement character or throw an error depending on fallback settings. **Do not do this to truncate display text**; use grapheme-based segmentation and appropriate APIs.

### 14.4. Text element count still does not imply column count

`StringInfo` returns text elements; it does not know which font the terminal uses, which emoji width rules apply, or how tab stops behave. To align CLI tables, use a **display-width** mechanism suited to the terminal, handle ANSI escapes, and test across multiple OSes/fonts.

## 15. PowerShell File Reading and Writing: Specify Encoding Explicitly

### 15.1. PowerShell 5.1 and 7+ have different defaults

| Operation | Windows PowerShell 5.1 | PowerShell 7+ |
|---|---|---|
| `Out-File`, `>` | Usually defaults to UTF-16LE with BOM. | Defaults to UTF-8 without BOM in modern versions. |
| `Set-Content` creating a new file without BOM/specified encoding | May default to Windows active ANSI code page. | Usually defaults to UTF-8 without BOM. |
| `-Encoding utf8` | Usually creates UTF-8 **with BOM**. | Starting in PowerShell 7, usually writes UTF-8 **without BOM**. |
| `-Encoding utf8BOM` | Not a portable option name in PS 5.1. | Selects UTF-8 with BOM. |
| `-Encoding utf8NoBOM` | Not a portable option name in PS 5.1. | Selects UTF-8 without BOM. |
| `Get-Content` on files without BOM | May fall back to ANSI code page. | Usually assumes UTF-8 if no BOM is present. |

Do not just write “PowerShell uses Unicode” and assume every output file is UTF-8. **In-memory strings** and **bytes written to disk** are two separate concerns.

### 15.2. Specify encoding explicitly when an exchange contract exists

In PowerShell 7+:

~~~powershell
# Syntax example (do NOT run blindly on existing files):
# Set-Content -LiteralPath './sample.txt' -Value 'Xin chào' -Encoding utf8NoBOM
~~~

In Windows PowerShell 5.1, `-Encoding UTF8` usually adds a BOM; if the receiving system requires **UTF-8 without BOM**, you can use .NET APIs with `UTF8Encoding(false)` when writing to a new script-owned file.

### 15.3. .NET APIs allow explicit UTF-8 BOM / no-BOM selection

~~~powershell
# Example encoding objects in memory, no file written yet:
$utf8NoBom = [Text.UTF8Encoding]::new($false)
$utf8WithBom = [Text.UTF8Encoding]::new($true)

$utf8NoBom.GetPreamble().Length   # 0 bytes
$utf8WithBom.GetPreamble().Length # 3 bytes
~~~

`GetPreamble()` returns the **BOM bytes** an encoding object can emit into a file. `GetBytes()` on a string **only encodes content**, without automatically prepending a BOM:

~~~powershell
$encoding = [Text.UTF8Encoding]::new($true)
$payload = $encoding.GetBytes('A')
Write-Output ('payload-bytes={0}' -f $payload.Length)       # 1
Write-Output ('preamble-bytes={0}' -f $encoding.GetPreamble().Length) # 3
~~~

Therefore, if you need the byte size of a file with a BOM, you cannot just call `GetByteCount('A')` and treat that as the file size.

### 15.4. Get-Content already decodes data

~~~powershell
# On a user-specified file:
# $text = Get-Content -LiteralPath './sample.txt' -Raw -Encoding UTF8
# [Text.Encoding]::UTF8.GetByteCount($text)
~~~

The snippet above measures the byte count **when re-encoding the decoded string**, which is not necessarily equal to the original file size: different encodings, BOMs, newline conversions, or decoder replacements can create discrepancies.

To know the original byte count:

~~~powershell
# Read-only pattern, for accessible files:
# $raw = [System.IO.File]::ReadAllBytes((Resolve-Path -LiteralPath './sample.txt').Path)
# Write-Output ('actual-bytes={0}' -f $raw.Length)
~~~

Do not use `Get-Content` to assert byte-for-byte identity of binary or mixed-text files.

### 15.5. Strict decoder detects invalid UTF-8

~~~powershell
& {
    # C3 must be followed by a valid continuation byte.
    $invalidBytes = [byte[]](0xC3, 0x28)
    $strictUtf8 = [Text.UTF8Encoding]::new($false, $true)

    try {
        $strictUtf8.GetString($invalidBytes) | Out-Null
        Write-Output 'unexpected: valid'
    }
    catch [Text.DecoderFallbackException] {
        Write-Output 'invalid UTF-8 rejected'
    }
}
~~~

Output:

~~~text
invalid UTF-8 rejected
~~~

The `throwOnInvalidBytes = true` parameter of `UTF8Encoding` prevents **silently replacing invalid bytes with replacement characters** in the experiment. In sensitive data-processing workflows, prefer an “input must be valid UTF-8” contract when the protocol requires it.

## 16. Windows Console, Code Pages, and $OutputEncoding

### 16.1. A garbled string can break at multiple layers

~~~text
File UTF-8 bytes
       |
       v
Did PowerShell decode properly?
       |
       v
Does the .NET string hold the right Unicode?
       |
       v
How does PowerShell -> native executable encode?
       |
       v
How does the native executable decode stdin/stdout?
       |
       v
Does the console/terminal have the right font and renderer?
~~~

If a terminal shows `???` or `Ã©`, pinpoint the **first broken layer** instead of changing one code page and calling it done.

### 16.2. chcp does not fix file bytes

On Windows, `chcp` can display or change the **console code page** in an applicable CMD/console environment:

~~~bat
chcp
~~~

`chcp 65001` is used to select the UTF-8 code page in certain situations, but it **does not transcode files**, fix strings stored inside applications, or guarantee every native executable uses UTF-8.

Do not alter the system or active working terminal session's code page just to experiment; use a separate process/console if real testing is needed.

### 16.3. $OutputEncoding is not file -Encoding

In PowerShell, `$OutputEncoding` affects how PowerShell **encodes text passed through a pipeline to native commands**. It differs from `-Encoding` on `Set-Content` or `Out-File`, and does not control the encoding of every file.

~~~powershell
# Observe only, do not modify:
$OutputEncoding.WebName
[Console]::OutputEncoding.WebName
~~~

`[Console]::OutputEncoding` controls encoding related to console output communication in .NET/console contexts; neither replaces verifying the **actual encoding** of a file.

### 16.4. Windows PowerShell 5.1 and PowerShell 7 have different defaults

Windows PowerShell 5.1 historically used different defaults across file cmdlets, redirection, and sending input to native executables (in some scenarios `$OutputEncoding` defaulted to ASCII). PowerShell 7 moved many defaults to **UTF-8 without BOM**, making cross-platform work easier.

**Do not assume** that switching from `powershell.exe` to `pwsh` automatically fixes all legacy native tools: if a tool still reads a legacy code page, configure **both ends** of the pipe properly.

### 16.5. Terminal Unicode support does not guarantee glyphs

A terminal may receive valid Unicode yet display boxes because the font lacks the glyph. Conversely, a complete font cannot repair bytes that were decoded incorrectly. For SSH/WSL/Git Bash, also consider which OS hosts the shell process versus the terminal.

## 17. Filenames, Command Arguments, and Environment Also Contain Text

### 17.1. Filenames are not just printed text lines

On many Unix filesystems, filenames are represented as byte sequences with specific disallowed rules (typically NUL and `/`). On Windows, filename APIs are typically Unicode/UTF-16-based with their own naming/path rules.

Do not conclude from `ls` or `Get-ChildItem` displaying accented letters properly that **path byte encodings** are identical across other OSes.

### 17.2. Unicode normalization can affect lookups

Two visually identical names like `é.txt` and `é.txt` may collide or differ across filesystems, programs, or APIs with distinct normalization/case rules. Do not blindly normalize a filename and try to access a new path unless the OS/filesystem specifies it.

### 17.3. Quote paths to prevent token splitting

POSIX shell:

~~~sh
file='./báo cáo 2026.txt'
# Read-only example when the file actually exists:
# wc -c < "$file"
~~~

PowerShell:

~~~powershell
$path = '.\báo cáo 2026.txt'
# If the file exists and is readable:
# Get-Item -LiteralPath $path
~~~

Quoting solves **argument splitting and wildcard expansion**, not wrong encoding. If filename bytes cannot be decoded, adding quotes cannot turn them into valid Unicode.

### 17.4. Command-line argument length does not equal bytes on the wire

A Unix application receives arguments from the OS as byte strings, whereas Windows native apps have UTF-16-based command line/argv APIs with their own parsing rules. When passing between shell/OS/runtime, byte counts may differ from code unit counts in the active language.

If an API enforces a **byte** limit, measure in the protocol's exact encoding. If a UI enforces a **grapheme** limit, segment according to Unicode. Do not use `String.Length` as the answer for both.

## 18. Operational Consequences and Preventing Data Loss

### 18.1. Byte capacity limits vs. character count limits

Suppose an API restricts UTF-8-encoded strings to at most **100 bytes**, while the UI permits **50 graphemes**. The two checks are independent:

~~~text
Precomposed "é":  2 UTF-8 bytes, 1 code point, 1 grapheme.
Combining "é":    3 UTF-8 bytes, 2 code points, 1 grapheme.
"👩‍💻":            11 UTF-8 bytes, 3 code points, 1 grapheme.
~~~

Do not use `$text.Length` in PowerShell or `wc -m` on Unix for byte limits if the contract requires a UTF-8 byte count.

### 18.2. Truncating by bytes can slice mid-UTF-8 sequence

~~~text
"é" -> C3 A9
taking only first byte -> C3         (invalid UTF-8)
~~~

If text must be truncated not to exceed N bytes, identify the target encoding, iterate over appropriate units (at least never splitting a scalar; for UIs usually never splitting a grapheme), accumulate each cluster's byte count, and stop **before exceeding the limit**.

### 18.3. Truncating by UTF-16 code unit can create an unpaired surrogate

With non-BMP emojis in .NET, `Substring(0, 1)` can leave half of a surrogate pair. The result is no longer a valid Unicode scalar value. Never use `.Length` + `Substring` as a safe grapheme truncation algorithm.

### 18.4. Sorting, searching, and regexes are affected by locale/normalization

- `sort` and utilities may compare text according to locale.
- `LC_ALL=C` gives stable byte order for some ASCII protocol data, but is not natural Vietnamese alphabetical order.
- Regexes, character classes, case mapping, and word boundaries depend on the Unicode engine/locale.
- Composed/decomposed strings may not compare equal under raw-byte/ordinal comparison.

When designing filters, specify collation, normalization, and encoding at the right layer; changing locale does not normalize data automatically.

### 18.5. Terminal control sequences can make logs dangerous

If logs contain escape/control sequences, log viewers may change colors, move the cursor, or hide parts of text. With user-supplied text, there is also a risk of **terminal control injection**.

In critical logging systems, escape or filter control sequences using a trusted parser and retain original data for forensics; do not trust simple regexes to strip every kind of terminal control.

### 18.6. “Copy/paste looks identical” does not prove identical bytes

Copy/paste can alter newlines, normalization, or drop invisible characters. When debugging, record hex bytes, encoding, code points, and tool versions from dummy data; do not put raw tokens or sensitive data into logs.

### 18.7. Shell text variables are not binary containers

Bash/shell variables cannot safely hold NUL; command substitution strips trailing newlines from output. To transport binary or byte-exact files, use **pipes, file descriptors, byte arrays, or streams** rather than forcing everything through a shell variable.

PowerShell strings are also Unicode text; when raw bytes are needed, use `[byte[]]` or streams instead of relying on implicit encoding of `Write-Output`.

### 18.8. Encoding errors can occur before a script even runs

A shell script with a BOM before `#!` may not be recognized by the kernel as having a shebang at byte zero. A CRLF script on Unix can cause `\r` to become part of the interpreter path. These are **byte format** errors, not PATH or permission errors.

Before running `chmod` or editing profiles, inspect the file's leading bytes and line endings using **read-only** tools.

## 19. POSIX Shell Lab: Comparing wc -c, wc -m, and od

**Objective:** Using a single UTF-8 byte sequence, observe how byte count remains fixed while recognized character count changes with locale. This lab writes no files and leaves the parent shell environment unmodified.

### 19.1. Run in a subshell

~~~sh
(
    # UTF-8 for é: C3 A9, written in POSIX octal escapes.
    sample=$(printf '\0303\0251')

    printf 'raw hex: '
    printf '%s' "$sample" | od -An -tx1

    printf 'bytes: '
    printf '%s' "$sample" | wc -c

    printf 'current-locale chars: '
    printf '%s' "$sample" | wc -m

    printf 'C-locale chars: '
    printf '%s' "$sample" | LC_ALL=C wc -m
)
~~~

### 19.2. Expected output

In an environment with a **UTF-8 locale** recognized by `wc`:

~~~text
raw hex:  c3 a9
bytes: 2
current-locale chars: 1
C-locale chars: 2
~~~

`wc` may pad numbers with leading spaces. If the current locale is C/ASCII, the third line may differ from the example; do not treat that as a failure, as the exercise specifically illustrates **locale dependency**.

### 19.3. Explanation

1. `printf '\0303\0251'` emits the two UTF-8 bytes `C3 A9`.
2. `$(...)` places the sample data into a shell variable; in this case there is no NUL or trailing newline.
3. `wc -c` counts 2 **bytes**.
4. `wc -m` counts characters according to locale. Under a UTF-8 locale, `é` is 1 Unicode code point.
5. `LC_ALL=C wc -m` applies the C locale **only to that `wc` command**, without altering the parent terminal.

### 19.4. Exercises with answers

1. **Change `sample` to ASCII `A`.** What are the byte count and char count? **1** and **1**.
2. **Change to UTF-8 emoji `😀`.** How many bytes? **4**, if the UTF-8 sequence is valid.
3. **Use `echo` instead of `printf '%s'`.** Why might byte count increase? Because `echo` typically appends a newline.
4. **Set `LC_ALL=C` only on `wc -m`.** Does raw hex change? **No**, the source bytes remain unchanged.
5. **Compare composed vs. decomposed `é`.** Must their byte sizes be equal? **No**, 2 vs. 3 UTF-8 bytes.

**Pass criteria:** Correctly explain byte count, char count, locale impact, and the difference from grapheme count.

## 20. PowerShell Lab: UTF-16 Units, UTF-8 Bytes, and Text Elements

**Objective:** Observe three different measurement units on the **same string**. The lab runs in memory with synthetic data, without modifying environment variables or user files.

### 20.1. Run the script block

~~~powershell
& {
    function Count-TextElements {
        param([string]$Value)

        $e = [Globalization.StringInfo]::GetTextElementEnumerator($Value)
        $count = 0
        while ($e.MoveNext()) {
            $count++
        }
        return $count
    }

    $values = @(
        [pscustomobject]@{ Name = 'ASCII'; Text = 'A' },
        [pscustomobject]@{ Name = 'composed'; Text = [string][char]0x00E9 },
        [pscustomobject]@{ Name = 'decomposed'; Text = ('e' + [char]0x0301) },
        [pscustomobject]@{ Name = 'emoji'; Text = [char]::ConvertFromUtf32(0x1F600) }
    )

    foreach ($item in $values) {
        $bytes = [Text.Encoding]::UTF8.GetBytes($item.Text)
        $graphemes = Count-TextElements -Value $item.Text

        Write-Output ('{0}: utf16={1}, utf8={2}, elements={3}' -f
            $item.Name, $item.Text.Length, $bytes.Length, $graphemes)
    }
}
~~~

### 20.2. Expected output for simple strings

~~~text
ASCII: utf16=1, utf8=1, elements=1
composed: utf16=1, utf8=2, elements=1
decomposed: utf16=2, utf8=3, elements=1
emoji: utf16=2, utf8=4, elements=1
~~~

For these four samples, text element counts are typically consistent. **Do not generalize** that complex ZWJ emoji sequences will be segmented identically by `StringInfo` between older .NET Framework and newer .NET.

### 20.3. Interpreting the results

1. ASCII `A` occupies one UTF-16 code unit and one UTF-8 byte.
2. Precomposed `é` occupies one UTF-16 unit but two UTF-8 bytes.
3. `e` + acute accent occupies two UTF-16 units yet typically remains one text element.
4. A non-BMP emoji has one code point but two UTF-16 units and four UTF-8 bytes.
5. None of these three numbers is a **guaranteed terminal column count**.

### 20.4. Mini-exercises

1. Change `'A'` to `'Xin chào'`. Compare byte count and `.Length`. How many bytes do the accented characters contribute?
2. Append a `[char]0x0301` after `e`. Why does `utf16` increase while `elements` does not?
3. Construct `👩‍💻` from three code points. Should `.Length` be treated as the number of displayed emojis? **No**.
4. Normalize the decomposed string to `FormC`. Can UTF-16 length and UTF-8 byte count change? **Yes**; text element count remains 1 in this example.

**Pass criteria:** Correctly interpret all three columns and never substitute any of them for display width.

## 21. PowerShell Lab: BOM, CRLF, and Detecting Invalid UTF-8

**Objective:** Inspect output bytes of in-memory strings and handle invalid UTF-8 sequences. This lab **creates, writes, or deletes no files**.

### 21.1. Creating different byte arrays

~~~powershell
& {
    $utf8NoBom = [Text.UTF8Encoding]::new($false)
    $utf8WithBom = [Text.UTF8Encoding]::new($true)

    $lfText = 'A' + [char]10
    $crlfText = 'A' + [char]13 + [char]10

    [byte[]]$lfBytes = $utf8NoBom.GetBytes($lfText)
    [byte[]]$crlfBytes = $utf8NoBom.GetBytes($crlfText)
    [byte[]]$bomLfBytes = $utf8WithBom.GetPreamble() + $utf8WithBom.GetBytes($lfText)

    function Format-HexBytes {
        param([byte[]]$Bytes)
        return (($Bytes | ForEach-Object { $_.ToString('X2') }) -join ' ')
    }

    Write-Output ('LF={0}' -f (Format-HexBytes $lfBytes))
    Write-Output ('CRLF={0}' -f (Format-HexBytes $crlfBytes))
    Write-Output ('BOM+LF={0}' -f (Format-HexBytes $bomLfBytes))
}
~~~

### 21.2. Expected output

~~~text
LF=41 0A
CRLF=41 0D 0A
BOM+LF=EF BB BF 41 0A
~~~

Notice all three outputs represent **the text A** and may appear identical in an editor, yet their byte counts are **2, 3, and 5** respectively.

### 21.3. Testing the strict decoder

~~~powershell
& {
    $bytes = [byte[]](0xC3, 0x28)
    $strict = [Text.UTF8Encoding]::new($false, $true)

    try {
        $text = $strict.GetString($bytes)
        Write-Output ('decoded={0}' -f $text)
    }
    catch [Text.DecoderFallbackException] {
        Write-Output 'invalid UTF-8 detected'
    }
}
~~~

Output:

~~~text
invalid UTF-8 detected
~~~

### 21.4. Reasoning exercises

1. If a file starts with `EF BB BF` followed by `A`, does `GetByteCount('A')` automatically return 4? **No**, because the BOM is not part of the string `'A'`.
2. If you omit `$utf8WithBom.GetPreamble()` when building `$bomLfBytes`, does it still include a BOM? **No**.
3. If you replace `[char]10` with `[char]13 + [char]10`, by how much does byte length increase? **One**.
4. Why does the strict decoder snippet use `throwOnInvalidBytes = true`? To detect invalid input rather than silently substituting `�`.

**Pass criteria:** Identify all three byte sequences, understand that a BOM is not part of `GetBytes()`'s default payload, and know when a decoder must raise an error.

## 22. Common Pitfalls and How to Diagnose Them

### 22.1. “One Vietnamese character increases byte count by more than one”

**Cause:** UTF-8 uses 1–4 bytes per Unicode scalar value. **Fix:** Measure with `wc -c` or `Encoding.UTF8.GetByteCount`; do not infer byte count from visible character count.

### 22.2. “wc -m returns different numbers on personal machine vs. container”

**Cause:** `LC_CTYPE` and active locale differ; the container may lack a UTF-8 locale installed. **Fix:** Check `locale charmap`, `locale -a`, and inspect the actual environment.

### 22.3. “wc -m differs from wc -c for Vietnamese text”

**Cause:** `-c` counts bytes, `-m` counts characters by locale. **Fix:** Pick the measurement matching the data contract.

### 22.4. “wc -l returns 0 even though the file has one line”

**Cause:** The last line lacks a trailing LF; `wc -l` counts newlines. **Fix:** Distinguish newline count from intuitive line count.

### 22.5. “wc -L does not match emoji columns in terminal”

**Cause:** Width tables/segmentation/fonts/terminals differ; `-L` is not Unicode grapheme count. **Fix:** Use a display-width library suited to the target terminal and test on it.

### 22.6. “Bash parameter length differs from PowerShell $text.Length”

**Cause:** Bash length counts characters per locale where applicable, whereas .NET `.Length` measures UTF-16 code units. **Fix:** Specify the unit being counted and use the appropriate API.

### 22.7. “Typed é and pasted é fail raw comparison”

**Cause:** One string is composed and the other is decomposed. **Fix:** Inspect code points/bytes and consider NFC/NFD if the contract permits.

### 22.8. “Converted encoding to UTF-8, yet data is still NFD”

**Cause:** Encoding does not perform Unicode normalization. **Fix:** Normalize separately when needed and when it does not break byte-exact data.

### 22.9. “Sliced a string in the middle of an emoji and got �”

**Cause:** Sliced in the middle of a UTF-8 sequence or surrogate pair. **Fix:** Slice by grapheme/Unicode scalar and enforce byte limits after encoding.

### 22.10. “ZWJ emoji has a huge .Length despite rendering as one icon”

**Cause:** Multiple code points and surrogate pairs. **Fix:** Use proper Unicode segmentation; do not treat `.Length` as grapheme count.

### 22.11. “Emoji does not render even though UTF-8 bytes are valid”

**Cause:** Font, terminal, or renderer lacks the glyph/shaping. **Fix:** Verify code points are right, then check font/rendering.

### 22.12. “Vietnamese turns into Ã© or similar characters”

**Cause:** UTF-8 was decoded using another code page, or double encoding occurred. **Fix:** Trace source bytes and the first misbehaving decoder; do not just change fonts.

### 22.13. “Seeing � in the middle of a filename”

**Possible cause:** Decoder encountered bytes invalid under its chosen encoding. **Fix:** Preserve raw bytes if possible, verify the true encoding, and test with a strict decoder.

### 22.14. “PowerShell 5.1 and PowerShell 7 write different bytes to files”

**Cause:** Default encodings and BOM handling differ. **Fix:** Specify encoding explicitly and inspect raw bytes.

### 22.15. “-Encoding utf8 adds a BOM on one machine and not on another”

**Cause:** `utf8` has different semantics between Windows PowerShell 5.1 and modern PowerShell 7. **Fix:** Use byte-level APIs or `utf8BOM`/`utf8NoBOM` in supporting versions.

### 22.16. “File shows alternating NUL bytes when opened in another program”

**Possible cause:** A UTF-16LE file was read as ASCII/UTF-8; the high `00` byte of ASCII letters appears interleaved. **Fix:** Verify BOM, encoding, and byte sequence.

### 22.17. “BOM breaks the #! shebang”

**Cause:** BOM precedes the `23 21` bytes of `#!`. **Fix:** Save scripts per the encoding/shebang contract—typically UTF-8 without BOM for Unix scripts.

### 22.18. “LF script runs, CRLF fails with interpreter error”

**Cause:** Byte `0D` can leak into the interpreter path. **Fix:** Inspect raw newlines and convert on an authorized copy.

### 22.19. “chcp 65001 did not fix garbled text”

**Cause:** Console code page is only one layer; data may already be mis-decoded or native tools may use another code page. **Fix:** Identify encoding at each boundary.

### 22.20. “Changed $OutputEncoding, yet Out-File still writes the old encoding”

**Cause:** `$OutputEncoding` governs text sent to native programs, not `Out-File -Encoding`. **Fix:** Configure the proper file API.

### 22.21. “iconv lost characters”

**Cause:** Wrong source encoding chosen or lossy transcoding used. **Fix:** Keep original file, check exit status and postconditions, and avoid arbitrary `//IGNORE`.

### 22.22. “Hashes of two visually identical names do not match”

**Cause:** Normalization, BOM, newlines, or encoding bytes differ. **Fix:** Compare raw bytes and apply canonicalization **only if the contract allows**.

### 22.23. “Tab was assumed to be eight spaces, yet sometimes takes one column”

**Cause:** Tab advances to the next tab stop, depending on cursor position. **Fix:** Do not assign a fixed column width to tabs regardless of position.

### 22.24. “ANSI colors inflate byte count beyond visible text”

**Cause:** Escape sequences consume bytes without drawing regular text. **Fix:** Disable colors when generating output for parsers; do not rely on byte count to align columns.

### 22.25. “Shell variable cannot preserve NUL”

**Cause:** Text shell variables are not binary containers. **Fix:** Use pipes, streams, file descriptors, or byte arrays.

### 22.26. “Logging raw hex leaked a secret”

**Cause:** Hex is a byte representation, not a security mechanism. **Fix:** Use dummy data only, redact secrets, and control log access.

## 23. Self-Check Questions

1. How many bits make up a byte on common systems?
2. Does a byte sequence carry a self-describing label saying “this is UTF-8”?
3. How does a Unicode code point differ from a code unit?
4. Does a Unicode scalar value include surrogate code points?
5. How many bytes does valid UTF-8 use for a scalar value?
6. How many bytes is UTF-8 for ASCII `A`?
7. How many bytes is UTF-8 for `é` (U+00E9)?
8. How many bytes is UTF-8 for `ắ` (U+1EAF)?
9. How many bytes is UTF-8 for `😀` (U+1F600)?
10. How many code points and usually how many graphemes are in `e` + U+0301?
11. Why does `👩‍💻` look like one emoji yet have multiple code points?
12. Must a grapheme cluster occupy exactly one terminal column?
13. What is a glyph, and why shouldn't glyph count be used to count bytes?
14. How do NFC and NFD differ?
15. Does converting data to UTF-8 automatically normalize to NFC?
16. Must two visually identical strings be equal under ordinal comparison?
17. Which locale behavior category does `LC_CTYPE` control?
18. Between `LC_ALL` and `LANG`, which has higher precedence when set?
19. Why shouldn't you assume every container has `C.UTF-8`?
20. What does `wc -c` count?
21. What does `wc -m` count, and is it grapheme count?
22. Why can `wc -m` output change even when raw bytes stay identical?
23. Does `wc -l` count newlines or visually wrapped terminal lines?
24. What does GNU `wc -L` measure, and is it portable POSIX?
25. Why is `printf '%s'` more reliable than `echo` when measuring bytes?
26. When is `od -An -tx1` useful?
27. What does UTF-8 decode byte sequence `C3 A9` into?
28. What happens if `C3 A9` is read with the wrong code page?
29. Is NUL `00` the same as an empty byte sequence?
30. What is the byte prefix of a UTF-8 BOM?
31. How do LF and CRLF differ at the byte level?
32. Why can a leading BOM break a Unix script's `#!` shebang?
33. Does a file with CRLF necessarily reside on Windows?
34. What unit does `String.Length` measure in .NET?
35. Why does `😀` have `String.Length = 2` yet only one Unicode code point?
36. What is `StringInfo` used for, and what is an important limitation?
37. Do PowerShell 5.1 and PowerShell 7 share identical text-writing defaults?
38. Does `$OutputEncoding` directly change `Out-File -Encoding`?
39. Does `chcp 65001` transcode all saved files to UTF-8?
40. When an API limits UTF-8 bytes while a UI limits graphemes, how should you validate?

## 24. Suggested Answers

1. Typically 8 bits.
2. No; encoding must be known from the source/protocol/metadata or verified through controlled inspection.
3. A code point is a Unicode position; a code unit is an encoding's storage unit such as in UTF-16.
4. No; scalar values exclude U+D800–U+DFFF.
5. From 1 to 4 bytes.
6. One byte: `41`.
7. Two bytes: `C3 A9`.
8. Three bytes: `E1 BA AF`.
9. Four bytes: `F0 9F 98 80`.
10. Two code points, typically one grapheme cluster.
11. Because multiple emoji code points are joined via U+200D (ZWJ).
12. No; an emoji grapheme typically occupies two columns, depending on the terminal/renderer.
13. A glyph is the shape drawn by a font/text renderer; it does not map one-to-one to bytes or code points.
14. NFC performs canonical composition; NFD performs canonical decomposition.
15. No. Encoding only turns scalar values into bytes; normalization is a separate step.
16. No; composed and decomposed forms can differ as raw strings.
17. Character classification and multibyte processing in locale-aware utilities.
18. `LC_ALL`, when set.
19. Because installed locale lists differ across distros/images.
20. Byte count.
21. Character count according to locale; not grapheme count.
22. Because the same bytes are decoded/recognized under different `LC_CTYPE` settings.
23. Newlines in the stream, not lines wrapped by the terminal.
24. Maximum display width under GNU `wc` assumptions; `-L` is not portable POSIX.
25. `printf '%s'` does not append a newline and has fewer historical quirks than `echo`.
26. When you need to inspect raw hex bytes to investigate encoding, BOM, or line endings.
27. `é` (U+00E9).
28. It may render as mojibake such as `Ã©`.
29. No; NUL is one `00` byte, whereas an empty sequence has zero bytes.
30. `EF BB BF`.
31. LF is `0A`; CRLF is `0D 0A`.
32. Because the BOM sits ahead of the `#!` two-byte signature expected at byte 0.
33. No; line endings are a content property, not determined by the OS opening the file.
34. Number of UTF-16 code units.
35. Because a non-BMP code point is represented as a surrogate pair of two UTF-16 units.
36. Iterating/counting text elements approximating grapheme clusters; older runtime data/rules have limitations with compound emojis.
37. No; several defaults and BOM behaviors differ between Windows PowerShell 5.1 and PowerShell 7+.
38. No; `$OutputEncoding` applies when sending text to native programs via pipeline, whereas file encoding is determined by file-writing APIs/cmdlets.
39. No; `chcp` only affects one console code page layer in applicable contexts.
40. Run **two independent checks**: UTF-8 byte count after proper encoding, and grapheme segmentation under an appropriate Unicode version; never slice mid-cluster.

## 25. Byte, Text, and Display Checklist

| Question | Recommended approach |
|---|---|
| **What am I counting?** | Specify bytes, code units, code points, graphemes, or terminal columns. |
| **How is the source data encoded?** | Check contract/protocol/metadata; inspect raw bytes when permitted. |
| **Is there a UTF-8 BOM?** | Check leading three bytes `EF BB BF`; do not guess from displayed text. |
| **Is the file LF or CRLF?** | Inspect bytes `0A` vs. `0D 0A`. |
| **Is there a trailing newline?** | Distinguish `wc -l` from logical line count. |
| **What is wc's locale?** | Check `locale charmap`, `LC_CTYPE`, and `LC_ALL`. |
| **Can I use C.UTF-8?** | Check `locale -a` before choosing a locale name. |
| **Want to count bytes in shell?** | `printf '%s' ... \| wc -c`. |
| **Want to count characters per locale?** | `wc -m`; remember it does not count graphemes. |
| **Want to inspect hex bytes?** | `od -An -tx1` or reliable byte-array tooling. |
| **Using Bash string length?** | Understand the active locale and do not confuse it with grapheme count. |
| **Using .NET string.Length?** | Remember that is a UTF-16 code-unit count. |
| **Want UTF-8 byte count in PowerShell?** | `[Text.Encoding]::UTF8.GetByteCount($text)`. |
| **Need text element segmentation?** | `StringInfo`/Unicode library; verify version if ZWJ emojis are present. |
| **Need terminal display width?** | Account for renderer, tabs, ANSI, and wide characters; do not infer from bytes. |
| **Dealing with composed/decomposed text?** | Verify normalization; normalize only if the contract permits. |
| **Truncating strings by bytes?** | Avoid cutting mid-UTF-8 sequence or mid-grapheme. |
| **Handling surrogate pairs in .NET?** | Do not blindly call `Substring` at UTF-16 indices. |
| **Seeing invalid encoding data?** | Prefer a strict decoder if required by protocol; do not silently substitute question marks. |
| **PowerShell 5.1 or 7+?** | Specify output encoding explicitly and check BOM behavior. |
| **Native process in the pipeline?** | Identify `$OutputEncoding` and the receiving program's code page/decoder. |
| **Experimenting with chcp?** | Do not treat changing the console code page as transcoding files. |
| **Does data contain secrets?** | Never put raw byte dumps or secret strings into shared logs. |
| **Need reproducibility in CI/containers?** | Pin locale/encoding/tool versions and test on the target image. |

### 25.1. Quick decision tree

~~~text
         User reports "wrong string length" / "garbled text"
                            |
                            v
                  Is the source data bytes or text?
                       /                  \
                    Bytes                 Text
                     |                      |
                     v                      v
             Verify encoding         Choose unit to measure
             and raw bytes           /      |       \
                     |             Bytes   Code    Display
                     v                    points/     |
                Decode properly          graphemes    |
                     |                              v
                     v                     Terminal/font/ANSI
              Unicode code points           /layout rules
                     |
                     v
              Normalize if contract allows
                     |
                     v
             Verify output on actual target
~~~

### 25.2. Five closing rules

1. **Bytes are transported data**, not the characters users see.
2. **Code points differ from graphemes**, and UTF-16 code units are yet another unit.
3. **Display width depends on the terminal**, and cannot be derived from any single general count.
4. **Locale, file encoding, and console code page are separate layers**; align them only at actual boundaries.
5. **Never transcode, truncate, or normalize real data blindly**; always know the contract and preserve originals while investigating.

## 26. Official References

These resources help verify definitions and version-specific behavior:

- [Unicode — UAX #29: Unicode Text Segmentation](https://www.unicode.org/reports/tr29/): grapheme clusters, ZWJ emojis, and regional indicators.
- [Unicode — UAX #15: Unicode Normalization Forms](https://www.unicode.org/reports/tr15/): NFC, NFD, NFKC, and NFKD forms.
- [Unicode FAQ — UTF-8/UTF-16/BOM](https://www.unicode.org/faq/utf_bom.html): encodings and byte-order marks.
- [GNU Coreutils — wc](https://www.gnu.org/software/coreutils/manual/coreutils.html#wc-invocation): `-c` counts bytes, `-m` counts characters per locale, `-L` measures width under GNU assumptions.
- [POSIX printf Utility](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/printf.html): `printf` syntax and octal escapes `\0ddd`.
- [Microsoft Learn — Character encoding in PowerShell](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_character_encoding): differences between Windows PowerShell 5.1 and PowerShell 7, UTF-8 BOM/no-BOM, and `$OutputEncoding`.
- [Microsoft Learn — Introduction to character encoding in .NET](https://learn.microsoft.com/en-us/dotnet/standard/base-types/character-encoding-introduction): UTF-16 code units, Unicode scalar values, `Rune`, and `StringInfo`.

**Version note:** Unicode segmentation, fonts, and terminal support evolve. For the same emoji string, older runtimes may count text elements differently than newer ones. Consult the documentation of the target OS, shell, and application to confirm the actual contract.

## 27. Summary

A string does not have a single “length”:

| Practical question | Correct unit to measure |
|---|---|
| How much data does the file/payload contain? | **Bytes** in the stored or transmitted encoding. |
| How many Unicode scalar values are in decoded text? | **Code points**. |
| What is `String.Length` in .NET? | **UTF-16 code units**. |
| How many characters does the user perceive? | **Grapheme clusters**, per Unicode library/version. |
| How many terminal columns are needed? | **Display cells**, depending on renderer, font, ANSI, and tabs. |

UTF-8 represents Unicode as bytes, while Unicode normalization addresses equivalence among certain code point sequences; these are **two different processes**. In Unix, `wc -c` and `wc -m` differ, and locale affects how utilities recognize characters. GNU `wc -L` measures columns under its own assumptions, not grapheme counts. In PowerShell, `String.Length` counts UTF-16 code units; to measure UTF-8 bytes, use `Encoding.UTF8`.

When encountering Vietnamese text or emoji issues, follow the order **raw bytes → encoding/decoding → Unicode code points → grapheme segmentation → rendering**. Do not tweak locale, code page, fonts, or transcode files by trial and error before pinpointing the failing layer. For scripts/CI, declare encoding/locale explicitly and test at the **actual receiving end**.

**Key takeaway:** Count bytes to understand transported data, count code points/graphemes to process Unicode text, and compute display width separately for terminal layout. These three tasks are related, not interchangeable.
