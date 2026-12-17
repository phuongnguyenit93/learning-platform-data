# Unicode Filenames and Normalization Differences

## 1. Two Identical-Looking Filenames Can Be Two Different Names

Imagine two files appearing side by side in a folder both labeled **café.txt**. Visually they are nearly indistinguishable, yet the `é` portion can be represented in at least two ways:

- **Precomposed form:** the letter `é` is code point **U+00E9**, so the name holds `c a f é . t x t`.
- **Decomposed form:** the letter `e` is **U+0065**, followed by combining acute accent **U+0301**, so the name holds `c a f e ◌́ . t x t`.

Both representations can render identically while **not sharing the same code point sequence**. On some filesystems they can be treated as two distinct names; on other filesystems, lookup operations may treat them as the exact same name. Consequence: scripts fail to find files, copies get overwritten, or conflicts erupt when transferring folders across Windows, macOS, Linux, ZIP archives, Git, and cloud storage.

This topic, **“Unicode Filenames and Normalization Differences”**, belongs to the **“Localization and Encoding”** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. The lesson focuses on how shells, paths, quoting, runtimes, filesystems, and locales interact in cross-OS automation, using Bash/POSIX and PowerShell examples. The goal is not studying Unicode in a single programming language, but **understanding the exact boundary between text and file identity**.

After this lesson, you will be able to:

1. Distinguish **display characters**, **Unicode code points**, **grapheme clusters**, **code unit sequences**, and **filename bytes**.
2. Explain normalization forms **NFC, NFD, NFKC, and NFKD**, especially **canonical** vs. **compatibility equivalence**.
3. Predict why the same path can behave differently on NTFS/Windows, ext4/Linux, HFS+/APFS/macOS, or over network mounts.
4. Inspect Unicode code points and normal forms via PowerShell/.NET, and inspect filename bytes in Bash without creating untrusted paths.
5. Choose lookup, matching, renaming, syncing, packaging, and testing operations that **do not lose data**.
6. Separate **normalization** issues from **locale, encoding, case sensitivity, quoting, terminal rendering**, and security issues such as Unicode confusables.

## 2. Three Layers to Separate: Human Sight, Unicode Strings, and Filesystem

When someone types an accented Vietnamese filename, the system generally passes through several layers:

```mermaid
flowchart TD
    A["User types/sees filename"] --> B["Input method + text shaper<br/>displayed graphemes"]
    B --> C["String in shell/runtime<br/>Unicode code points / code units"]
    C --> D["OS API + encoding/conversion<br/>UTF-16 / UTF-8 / raw bytes"]
    D --> E["Filesystem / network share<br/>matching, storage, normalization rules"]
    E --> F["Entry identity: file or directory"]
    F -->|"Read name back"| D
    D -->|"Render via terminal"| A
```

These layers are **not equivalent**. Two strings can *draw the same glyph* yet contain different code points; two strings can be *canonically equivalent* yet still remain distinct on the filesystem; two different byte sequences can sometimes render identically in a font.

| Layer | Question to ask | Example |
|---|---|---|
| Display | Can a human tell them apart by sight? | Precomposed vs. combining `é` |
| Code point | What is the Unicode code point sequence? | `U+00E9` vs. `U+0065 U+0301` |
| Code unit | How does the runtime hold the string? | .NET/PowerShell typically uses UTF-16 code units |
| Byte | When entering an API or filesystem, how is the string encoded? | UTF-8 `C3 A9` vs. `65 CC 81` |
| Lookup rules | Does the filesystem treat both names as equivalent? | Depends on volume/filesystem/API |
| File identity | Do two paths point to the exact same file entry? | Requires real lookup, never infer from display text |

### 2.1. A user-perceived character is not necessarily one code point

Unicode defines **extended grapheme clusters** (units users typically perceive as single characters). A cluster can span multiple code points—such as accented letters, emojis with skin-tone modifiers, variation selectors, or zero-width joiners. Therefore:

- **String length** does not necessarily equal the count of visible “letters”.
- UTF-16 code unit count can differ from code point count for characters outside the Basic Multilingual Plane.
- UTF-8 byte length usually differs from both.
- Slicing a name by `.Length` or `wc -c` as if counting display characters can slice **mid-combining-sequence**.

Even for simple `é`, one form uses one code point and the other uses two. Never equate “two code points” with “two visible characters”.

### 2.2. Encoding is not synonymous with normalization

**Encoding** answers: *how is this character sequence represented as bytes?* E.g., UTF-8 and UTF-16. **Normalization** answers: *among multiple equivalent Unicode representations, which form do we pick?* E.g., NFC/NFD.

Converting UTF-16 to UTF-8 **does not automatically turn NFD into NFC**. Conversely, calling a normalization function on a string **does not convert a source file's content from one encoding to another**.

These are also two distinct targets:

- **Filename:** metadata/path used by the OS to locate an entry.
- **File content:** bytes stored inside the file; may be UTF-8, UTF-16, PDF, images, or binary data.

Normalizing a **filename** does not imply or authorize altering **contents** inside the file.

## 3. Canonical Equivalence: Same Character, Different Code Point Sequence

Two Unicode strings are **canonically equivalent** when Unicode defines them as representing the same abstract character content apart from valid encoding differences. Classic example:

```text
Displayed: "café.txt"

Name A: c a f U+00E9 . t x t
Name B: c a f U+0065 U+0301 . t x t

Code point sequence of A != code point sequence of B
Yet A and B are canonically equivalent under Unicode.
```

In UTF-8, the `é` segment alone has two corresponding byte forms:

```text
NFC: U+00E9          => C3 A9
NFD: U+0065 U+0301   => 65 CC 81
```

In UTF-16, that segment is **one code unit** `00E9` or **two code units** `0065 0301` (units shown in hex without specifying byte order). **Never look at the screen** to guess stored UTF-8/UTF-16 bytes.

### 3.1. Normalization also reorders combining marks

Normalization does not merely “merge marks into the preceding letter”. Unicode defines **canonical decomposition**, **canonical ordering** of combining marks by canonical combining class, and **canonical composition**. A string with multiple diacritics may require **reordering marks** before reaching a normal form.

Vietnamese is especially notable because vowels can combine **letter-shape diacritics** with **tone marks**. Depending on input method, the same displayed letter may be partially precomposed, fully precomposed, or a base letter with multiple combining marks.

Conceptual example:

```text
Target: letter "ắ"
Representable as precomposed U+1EAF
or sequence "a" + breve U+0306 + acute U+0301.
```

Those sequences are canonically equivalent; however, **do not** assume arbitrary mark orderings are all equivalent, because Unicode defines combining classes and canonical ordering. Use a standard normalization algorithm rather than hand-coding “if acute mark, replace with accented letter” rules.

### 3.2. Canonical equivalence differs from visual similarity

Two **visually similar** characters are not necessarily canonically equivalent. For instance, Latin `a` and Cyrillic `а` look nearly identical yet have **different code points**, and NFC/NFD will never turn them into the same character. Likewise `O` (letter O) and `0` (digit zero) have no canonical equivalence.

Therefore, if two visually identical filenames remain unequal even after normalization, look for **homoglyphs/confusables**, invisible characters, variation selectors, or special spaces. Handle those via identity/display policies, not merely by calling `Normalize()`.

## 4. Four Unicode Normalization Forms

Unicode defines four common normal forms:

| Form | Full name | Principle | When to consider |
|---|---|---|---|
| **NFD** | Normalization Form D | Canonical decomposition + canonical ordering | Decomposed canonical equivalence checks/lookups |
| **NFC** | Normalization Form C | Canonical decomposition, ordering, then canonical composition | App/manifest naming convention when a canonical form is desired |
| **NFKD** | Normalization Form KD | Compatibility decomposition + ordering | Controlled text search/analysis; avoid defaulting to renaming files |
| **NFKC** | Normalization Form KC | Compatibility decomposition then composition | Sanitizing specific business inputs while weighing lost character distinctions |

**NFC and NFD preserve canonical equivalence.** **NFKC and NFKD** go further: many formatting/compatibility characters collapse into ordinary characters, losing distinctions that carry meaning in product names, personal names, identifiers, or paths.

### 4.1. Example of a compatibility transformation

Characters such as Latin ligatures, fullwidth letters, and circled digits have **compatibility mappings**. Under NFKC, they turn into one or more ordinary characters. For example:

```text
U+FF21  FULLWIDTH LATIN CAPITAL LETTER A
NFKC   -> U+0041 LATIN CAPITAL LETTER A

U+2460  CIRCLED DIGIT ONE
NFKC   -> U+0031 DIGIT ONE
```

This helps certain search queries yet is **dangerous for automatic file renaming**: two distinct filenames before compatibility normalization can collapse into a single key. Never blindly apply `NFKC` to filenames merely because it sounds “more normalized” than `NFC`.

### 4.2. Normal forms do not change letter case

NFC does not turn `Report.txt` into `report.txt`. **Case mapping/case folding** is a separate mechanism with its own complex Unicode rules and locale/filesystem dependencies.

Distinguishing `File.txt` from `file.txt` is **case sensitivity**; distinguishing `café.txt` from `cafe◌́.txt` is **canonical normalization**. Both can cause copy collisions, yet they require checking **two independent properties**.

## 5. Filesystems May Store or Match Names Differently

Saying “Windows supports Unicode” or “Linux uses UTF-8” is **insufficient** to conclude that two canonically equivalent filenames refer to the same file. Lookup outcomes depend on filesystem, volume flags, OS API layer, drivers, network mounts, servers, and sometimes the creating app itself.

| Typical ecosystem | How names are stored/represented | Canonical normalization & lookup | What to verify |
|---|---|---|---|
| **Windows + NTFS** | UTF-16 strings via Win32; NTFS has its own naming and case rules | **Does not perform NFC/NFD normalization by default**; can keep canonically equivalent sequences distinct | Win32 path handling, per-directory case mode, namespaces, drivers |
| **Linux + ext4** | Entry names are fundamentally **byte sequences**, excluding `NUL` and `/` per component | Normally **does not auto-normalize Unicode**: two UTF-8 forms can coexist as two files | Mount options, per-directory casefold features, app locale |
| **macOS + HFS+** (historical) | Applies **variant canonical decomposition** when storing names | Can alter name representation; **not strictly identical** to modern Unicode NFD | Filesystem version, application, actual stored names |
| **macOS + APFS** | Generally **preserves stored representation** while matching can be **normalization-insensitive** | On common macOS APFS configs, canonically equivalent names resolve to the same entry | Case-sensitive vs. case-insensitive APFS, volume settings |
| **SMB / NAS / cloud sync** | May translate across Windows APIs, byte names, and server rules | Implementation-dependent; may normalize, preserve, rename, or reject collisions | Both client and server, protocol, sync engine |

This table describes **typical behaviors**, not a guarantee for every volume. Specifically, Linux ext4 supports optional case-insensitive directory matching in certain contexts; Windows supports per-directory case sensitivity; macOS supports case-sensitive APFS volumes. Never substitute **OS name** for **empirical testing on the real filesystem**.

### 5.1. Windows: Unicode filenames do not mean normalizing every path

Win32 Unicode APIs accept filenames as UTF-16 strings. Names passed by programs follow Windows/NTFS rules, yet there is **no universal contract that “every string is normalized to NFC on file creation”**. Two canonically equivalent Unicode encodings can exist as **two distinct names** when the filesystem/API does not normalize.

Common misconceptions:

- Windows on NTFS is **case-insensitive** by default; that is not sufficient for also being **NFC/NFD-insensitive**.
- Some paths are governed by Win32 rules such as trailing dots/spaces, reserved device names, and colon syntax; those are **path validation/parsing rules**, not Unicode normalization.
- While Windows offers UTF-16 APIs, legacy programs using code-page (ANSI) APIs can corrupt names **before** the filesystem ever sees them.
- Programs running inside WSL or over network mounts may observe different behavior than Win32 apps on the same host due to different API/driver paths.

### 5.2. Linux/ext4: filenames are byte sequences, while shells use locale for display

On typical Linux filesystems like ext4, a directory entry name is fundamentally a **byte sequence** that does not even have to be valid UTF-8. Two names:

```text
caf C3 A9 .txt
caf 65 CC 81 .txt
```

have different bytes and can normally coexist side by side. Terminals and apps may **decode both as UTF-8 and draw them identically**, tricking users into thinking only one file exists.

`LANG`, `LC_CTYPE`, and locale settings influence how **user-space tools** classify and display characters; changing locale **never alters stored entry bytes on disk**. When a tool prints `?` or escape sequences instead of Vietnamese letters, do not assume the on-disk filename was altered.

### 5.3. HFS+ and APFS cannot be lumped into “macOS always uses NFD”

On older macOS, HFS+ was famous for applying **modified canonical decomposition**. Yet claiming “HFS+ is always exact modern Unicode NFD byte-for-byte” overstates it: historical exceptions and Unicode version details exist.

APFS works differently: on standard macOS APFS configurations, it generally **preserves the character sequence of names on storage** while performing **normalization-insensitive matching** across canonically equivalent forms. Consequently, `readdir` returns one representation while lookups using the other **resolve to the exact same entry**.

Never run bulk `rename` scripts assuming “macOS always forces NFD”. Inspect the **specific filesystem/volume**, test in an isolated folder, and inspect names returned by APIs.

### 5.4. Filesystems also enforce case-sensitivity rules

Keep two tests separate:

1. **Case:** `Demo.txt` vs. `demo.txt`.
2. **Normalization:** `café.txt` (NFC) vs. `cafe◌́.txt` (NFD).

A volume can be case-insensitive yet normalization-sensitive, or case-sensitive yet normalization-insensitive, depending on filesystem and configuration. When building **collision keys** for copy/sync, evaluate **both axes**, not just `.ToLowerInvariant()` or `.Normalize(FormC)` alone.

## 6. PowerShell/.NET: Inspect Code Points Instead of Trusting Screen Text

PowerShell can call .NET's `System.String.Normalize`. In both Windows PowerShell 5.1 and PowerShell 7, `[System.Text.NormalizationForm]` provides `FormC`, `FormD`, `FormKC`, and `FormKD`.

### 6.1. Constructing two equivalent forms without typing combining marks manually

```powershell
$nfc = 'caf' + [char]0x00E9 + '.txt'
$nfd = 'caf' + 'e' + [char]0x0301 + '.txt'

"Display NFC: $nfc"
"Display NFD: $nfd"
"Raw ordinal equal: $([string]::Equals($nfc, $nfd, [System.StringComparison]::Ordinal))"
"NFC lengths (UTF-16 code units): $($nfc.Length)"
"NFD lengths (UTF-16 code units): $($nfd.Length)"

$c = [System.Text.NormalizationForm]::FormC
"Ordinal equal after FormC: $([string]::Equals($nfc.Normalize($c), $nfd.Normalize($c), [System.StringComparison]::Ordinal))"
```

Expected: `Raw ordinal equal` is `False`, whereas `Ordinal equal after FormC` is `True`. The NFD string is **one UTF-16 code unit longer** in this example. For strings containing non-BMP characters, never assume “code unit count = code point count”. Use `StringComparison.Ordinal` to check **exact code units**; PowerShell's default comparison operators follow culture/case rules that are unreliable for inspecting raw Unicode representations.

### 6.2. Printing Unicode codes (hex) for BMP-only characters

```powershell
function Show-Utf16Units {
    param([Parameter(Mandatory)][string]$Text)

    foreach ($unit in $Text.ToCharArray()) {
        'U+{0:X4}' -f [int][char]$unit
    }
}

Show-Utf16Units -Text $nfc
Show-Utf16Units -Text $nfd
```

The function is named **Utf16Units** because `.ToCharArray()` iterates over .NET **code units**. For `é` and combining acute (both inside the BMP), each unit corresponds to one code point, showing:

```text
NFC fragment: U+00E9
NFD fragment: U+0065 U+0301
```

This is an **excerpt of the accented portion**, not the entire output for `café.txt`. For emojis or non-BMP characters, pairs of UTF-16 surrogate code units must be combined to yield a code point; never call `ToCharArray` and claim the output is Unicode scalar values.

### 6.3. Checking normal form without modifying data

```powershell
$c = [System.Text.NormalizationForm]::FormC
$d = [System.Text.NormalizationForm]::FormD

[pscustomobject]@{
    NFCName       = $nfc
    NFCIsFormC    = $nfc.IsNormalized($c)
    NFCIsFormD    = $nfc.IsNormalized($d)
    NFDName       = $nfd
    NFDIsFormC    = $nfd.IsNormalized($c)
    NFDIsFormD    = $nfd.IsNormalized($d)
}
```

`IsNormalized` checks only the in-memory string against runtime Unicode rules. It does not report **which form the filesystem stores on disk** and does not rename any file.

### 6.4. Canonical equality is for **metadata**, not replacing all filesystem lookups

```powershell
$left  = 'caf' + [char]0x00E9
$right = 'cafe' + [char]0x0301
$formC = [System.Text.NormalizationForm]::FormC

$leftKey  = $left.Normalize($formC)
$rightKey = $right.Normalize($formC)

"Same canonical key (ordinal): $([string]::Equals($leftKey, $rightKey, [System.StringComparison]::Ordinal))"
```

Normalizing to `FormC` helps when **intentionally comparing metadata**. Yet when an app must open the exact file chosen by a user, never swap the original path for a canonical key assuming it points to the same entry on every filesystem. At I/O time, **keep the exact path returned by listing/identity APIs**, or open a file handle to protect against mid-flight renames.

## 7. PowerShell Lab: Does the Filesystem Treat NFC and NFD as Two Names?

Testing Unicode strings in memory differs from testing **filesystem lookup**. The snippet below creates an **isolated test folder** in temp storage, uses `FileMode.CreateNew` to avoid overwriting anything, attempts to create two canonically equivalent filenames, and lists what the API returns.

```powershell
# Run in Windows PowerShell 5.1 or PowerShell 7 with compatible .NET.
$formC = [System.Text.NormalizationForm]::FormC
$firstName  = 'caf' + [char]0x00E9 + '.txt'
$secondName = 'cafe' + [char]0x0301 + '.txt'

# Create a dedicated unique folder under OS temp.
$sandbox = Join-Path ([IO.Path]::GetTempPath()) (
    'unicode-name-lesson-' + [guid]::NewGuid().ToString('N')
)
[IO.Directory]::CreateDirectory($sandbox) | Out-Null

try {
    $firstPath = Join-Path $sandbox $firstName
    $secondPath = Join-Path $sandbox $secondName

    # CreateNew: fails rather than overwriting if the name already exists per filesystem rules.
    $handle = [IO.File]::Open(
        $firstPath, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write
    )
    $handle.Dispose()

    $secondCreated = $false
    try {
        $handle = [IO.File]::Open(
            $secondPath, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write
        )
        $handle.Dispose()
        $secondCreated = $true
    }
    catch [System.IO.IOException] {
        'Second create was rejected (inspect actual error / filesystem policy)'
    }

    "Second created: $secondCreated"
    Get-ChildItem -LiteralPath $sandbox -File |
        ForEach-Object {
            $units = @(
                foreach ($u in $_.Name.ToCharArray()) {
                    'U+{0:X4}' -f [int][char]$u
                }
            )
            [pscustomobject]@{
                Name      = $_.Name
                Utf16     = $units -join ' '
                FormC     = $_.Name.IsNormalized($formC)
                FullName  = $_.FullName
            }
        }
}
finally {
    # Delete ONLY the unique sandbox folder created above and its demo data.
    if ([IO.Directory]::Exists($sandbox)) {
        [IO.Directory]::Delete($sandbox, $true)
    }
}
```

**How to interpret results:**

- If both files are created, the filesystem/API distinguished both forms in this test. They **do not merge into one file** merely because their names look alike.
- If creating the second file fails because an equivalent name exists, that suggests **normalization-insensitive lookup** or another collision rule. Inspect the exact exception and volume settings rather than treating a boolean alone as proof of filesystem type.
- If the directory listing returns a converted form, **normalization happened on save or listing**.
- If two rows appear with identical-looking `Name` values, check the `Utf16` column instead of relying on `Name`.

**Safety bounds:** uses a new temp directory without scanning/renaming user files; `CreateNew` prevents overwrites. The `finally` block deletes only the sandbox directory it created, so **run it intact only in an environment you control without placing external files inside the sandbox**. On shared temp directories with untrusted processes, restrict directory permissions to prevent tampering.

### 7.1. Never blindly normalize paths before opening files

Imagine a directory holding **both** an NFC file and an NFD file. If an app lists the NFD path and then executes:

```powershell
# String manipulation demo; DOES NOT rename files:
$original = 'cafe' + [char]0x0301 + '.txt'
$normalized = $original.Normalize(
    [System.Text.NormalizationForm]::FormC
)

"Original path component: $original"
"Canonical key: $normalized"
```

then `$normalized` **points to the other NFC file** on a form-sensitive volume. Therefore, keep separate:

- **Path identity used for access:** preserve exactly what the API returned to open the real file, ideally via handle/entry when race safety is needed.
- **Comparison key used to detect collisions:** a normalized key kept separately to warn about confusable names.

Never replace `original` with `normalized` and overwrite a target merely because both render the same letters.

### 7.2. `-LiteralPath` prevents wildcard expansion, not normalization mismatches

```powershell
$folder = 'C:\Data'
$name = 'cafe' + [char]0x0301 + '.txt'
$path = Join-Path -Path $folder -ChildPath $name

# Run only when the real file exists and you intend to read metadata.
if (Test-Path -LiteralPath $path -PathType Leaf) {
    Get-Item -LiteralPath $path
}
```

`-LiteralPath` stops cmdlets from treating `[` and `]` in names as wildcards, yet **does not force the filesystem to match NFD strings with NFC names**. `Join-Path` joins components per provider syntax; it is **not a Unicode Normalize function** either.

## 8. Bash on Unix: Inspect Name Bytes Instead of Trusting Locale

In Bash/POSIX shells, variables generally store byte strings while terminals decode them under an encoding like UTF-8. To construct two equivalent strings **without relying on Vietnamese keyboard input**, use octal escapes supported by `printf` on Unix systems.

```sh
# Two UTF-8 strings: full name "café.txt" in both forms.
nfc=$(printf 'caf\303\251.txt')
nfd=$(printf 'cafe\314\201.txt')

printf 'NFC displayed: %s\n' "$nfc"
printf 'NFD displayed: %s\n' "$nfd"

printf '%s' "$nfc" | od -An -tx1
printf '%s' "$nfd" | od -An -tx1

if [ "$nfc" = "$nfd" ]; then
    printf 'Same byte sequence\n'
else
    printf 'Different byte sequences\n'
fi
```

Expected: both look virtually identical in a UTF-8 terminal, yet `od` prints different bytes and shell string equality reports them as unequal. Never substitute `echo` for `printf '%s'` when preserving exact data: `echo` differs in flag/backslash handling across shells.

### 8.1. Locale governs interpretation/display, not disk names

```sh
# Current locale info (when the 'locale' utility is present).
locale

# Counts UTF-8 bytes, not user-perceived characters.
printf '%s' "$nfc" | wc -c
printf '%s' "$nfd" | wc -c
```

`wc -c` counts bytes emitted by `printf`. Here the two counts differ because NFC and NFD have different UTF-8 byte lengths. `LC_ALL=C` helps test **byte-oriented** utility behavior, yet **never** normalizes names between NFC and NFD.

If `LANG` or `LC_CTYPE` is non-UTF-8, terminals/apps may render both strangely. When diagnosing, note locale while **measuring bytes independently**—never infer filename identity solely from rendered glyphs.

### 8.2. `iconv` is not a default Unicode normalization tool

`iconv` primarily performs **encoding conversion** (e.g., UTF-8 to UTF-16LE) across supported charsets. It is **not** a promise to turn NFD strings into NFC. Normalizing requires tools/APIs supporting Unicode normalization such as ICU or language `Normalize` APIs. When touching files:

- Verify whether the tool supports the exact **normal form** and Unicode version needed.
- Separate **converting filename bytes** from **converting file-content encoding**.
- Never run a batch rename merely because a tool mentions “convert encoding”.

### 8.3. Bash quoting protects paths from word splitting, not normalization

```sh
name=$(printf 'cafe\314\201.txt')

# Quote the value to preserve the entire path component passed to commands.
printf 'Name: [%s]\n' "$name"
```

In Bash, `"$name"` prevents unintended word splitting or pathname expansion. Quoting, however, **does not change NFD bytes into NFC**. Names containing newlines or control characters also break line-based listing output; when building inventory tools on Unix, use APIs returning per-entry names or proper **NUL** delimiters.

## 9. From Shell to File: At Which Layer Does the Failure Occur?

A script reading `report_đẹp.txt` can fail for **at least five distinct reasons**:

1. **Wrong bytes/code points:** the script looks for NFC while the entry exists as NFD.
2. **Wrong encoding:** a legacy program replaced a Unicode character with `?` or undecodable bytes.
3. **Wrong quoting:** a path with spaces, wildcards, or shell metacharacters got split or parsed as syntax.
4. **Wrong locale/rendering:** the file exists properly, yet the terminal misdraws accents or lacks glyphs.
5. **Wrong lookup/case/permission rules:** the name matches differently or lacks access despite matching code points.

**Never try to solve everything by normalizing filenames.** Place checks at the exact boundary:

```mermaid
flowchart TD
    A["Cannot open filename"] --> B{"Does directory listing API see the entry?"}
    B -->|"No"| C["Check parent path, permissions, mount, case, and location"]
    B -->|"Yes"| D["Fetch real name from API, print code units/bytes"]
    D --> E{"Does user-supplied name have a canonical equivalent?"}
    E -->|"Yes"| F["Check filesystem normalization/collision"]
    E -->|"No"| G["Check homoglyphs, zero-width chars, wrong encoding"]
    F --> H["Preserve original path; apply safe mapping policy"]
    G --> H
    H --> I["Open via original path/handle, check outcome"]
```

### 9.1. Locate paths via directory listing instead of guessing representations

If a user sees `café.txt` yet a command cannot open it, follow a safe procedure:

- **List the parent directory** using an appropriate API to obtain actual entry names.
- Print **code units/code points** of candidate names to compare; on Linux, inspect raw bytes.
- Build **canonical comparison keys** in memory to identify matching candidates without altering disk names.
- If **multiple entries** share one key, report **ambiguous/collision** and require exact selection via path/handle—never silently pick the first item.
- Only when a single unique candidate matches under policy, open using the **exact original name returned by the API**.

### 9.2. Why not replace “all accented letters” with ASCII?

Stripping Vietnamese accents to plain ASCII is **not Unicode NFC/NFD**. It is **transliteration/slugification**, which loses information:

```text
ma.txt / má.txt / mà.txt / mạ.txt
```

Stripping accents collapses all four distinct names into one key `ma.txt`. While useful for a **fuzzy search index**, it must never serve as a default overwrite path. Personal names, product names, and business records depend on diacritics for meaning.

### 9.3. Invisible characters and Unicode confusables

Beyond combining marks, filenames can contain zero-width characters, alternate space characters, bidirectional formatting controls, or lookalike letters from other scripts. Examples:

- `A.txt` using Latin A alongside another name using a lookalike letter from another script.
- A name with `U+200B ZERO WIDTH SPACE` inserted between two letters.
- A name with directional formatting marks causing visual character order to diverge from code point order.

NFC/NFD **does not eliminate** these risks. Systems accepting external filenames should enforce an **allowed-format policy**, warn on control/invisible characters, and display escaped/code-point forms during sensitive operations.

## 10. Git, Archives, and Sync: Why Do Conflicts Appear After Moving Between Machines?

A repository or ZIP archive can carry **filenames from a source host**, then get extracted or checked out on a target host with different rules. If two Unicode-distinct names collide on the target, one or both files may:

- Fail to create the second entry.
- Be renamed or overwritten depending on tool and policy.
- Be written out yet fail lookup under one expected representation.
- Show up as spuriously renamed/modified despite unchanged contents.
- Trigger conflicts in A → B → A two-way sync loops.

### 10.1. Git and filename normalization

Git stores paths in trees/indexes per repository byte conventions, whereas the working tree obeys the host filesystem. Therefore:

- Two byte-distinct paths can **display** the exact same name.
- Checking out onto a normalization-insensitive filesystem can collide even when the repository stores two distinct paths.
- Certain Git platforms/configs handle precomposition/decomposition for filesystem compatibility, yet **you should not rely on a single Git option to fix all Unicode naming issues**.
- `core.ignorecase` governs case handling, not Unicode normalization; `core.precomposeunicode` governs how Git interacts with precomposed names in supporting environments, not as a universal standard across NTFS and Linux.

When a repo contains colliding filenames, run an inventory script inspecting **index/tree names** and working-tree names with logged mappings. Never fix it by mass-renaming in the working tree and committing blindly before checking cross-platform collisions.

### 10.2. ZIP, TAR, and entry-name encoding

Archives store **entry names** with format-specific encoding/flag rules:

- **ZIP:** tools may use UTF-8 flags or historical code pages; older archives may lack consistent encoding metadata.
- **TAR:** entry names and metadata follow conventions such as PAX headers for long/Unicode paths, yet tools/locales must decode them properly.
- **Extraction:** tools may transcode, keep original Unicode representation, normalize, or sanitize names for the target filesystem.

Before extracting untrusted archives, also block **path traversal** (`..`, absolute paths, symlink tricks)—not just normalization issues. Two canonically equivalent entries can target the same path; if extraction runs in **silent overwrite** mode, data integrity is compromised.

### 10.3. SMB, NAS, cloud storage, and bidirectional sync loops

A dangerous scenario:

```text
Linux host: two entries (NFC and NFD) in the same folder
      ↓  upload/copy
NAS or macOS volume: canonically equivalent lookup
      ↓
Only one entry can be created, or one gets renamed
      ↓  reverse sync
Linux sees altered state => reports delete/rename/conflict
```

To prevent this:

1. Inventory collisions **before copying**.
2. Document **target storage policy**: case sensitivity, normalization, reserved names, path length.
3. Choose **fail-fast, mapped rename, or separate containers**—never silent overwrite.
4. Write a manifest mapping **original name → target name**, content hash, timestamp, and transformation reason.
5. Verify round-trip restoration on the real filesystem rather than trusting exit code 0 alone.

### 10.4. Identical filenames do not mean identical contents

NFC/NFD concerns **name representation**, not file content bytes. Two canonically equivalent filenames can have **completely different contents**, owners, permissions, timestamps, or File IDs.

Never use normalization as a method to conclude **two files are duplicates**. Deduplication requires dedicated criteria such as content hashes, sizes, metadata, and permission policies—never visual names.

## 11. Case and Normalization Comparison: Designing Collision Keys Intentionally

When migrating thousands of files to a target volume, the right question is not “do two strings match under `==`?” but **“can two names collide under the target's lookup and naming rules?”**

### 11.1. Do not equate `ToLowerInvariant()` with filesystem case folding

Unicode case mappings are more complex than ASCII lowercasing; mappings can expand to multiple characters or vary by context. Filesystems can also use **their own** case-folding tables differing from an application's Unicode/runtime version.

```powershell
$original = 'cafe' + [char]0x0301 + '.txt'
$canonical = $original.Normalize([Text.NormalizationForm]::FormC)
$simpleKey = $canonical.ToUpperInvariant()
```

`$simpleKey` can **group candidate collisions in an application-defined inventory**, yet is **not an exact simulation of every NTFS/APFS/SMB case-folding table**. For critical data, always verify collisions on the target or use APIs matching its comparison rules.

### 11.2. Collision example table

| Two names | Differ in code points/bytes? | Same NFC key? | Possible collision on target? |
|---|---|---|---|
| `café.txt` NFC / NFD | Yes | Yes | Yes, if normalization-insensitive |
| `Demo.txt` / `demo.txt` | Yes | No | Yes, if case-insensitive |
| Latin `a.txt` / Cyrillic `а.txt` | Yes | No | Visually confusable; **not an NFC collision** |
| `①.txt` / `1.txt` | Yes | No | Yes if **app uses NFKC**, not default filesystem collision |
| `ma.txt` / `má.txt` | Yes | No | Yes if app strips accents when naming |

Note: entries in **“Possible collision on target?”** depend on policies and app transformations; **this does not claim** every OS automatically merges these pairs.

### 11.3. Handle collisions at the directory level too

Two files with different full paths yet canonically equivalent basenames **do not collide** if located in **separate directories**. However, **parent directory** names themselves can collide. Inventories must check every path component under target rules, not merely the final filename.

Example:

```text
source/
  Café/
    report.txt
  Cafe◌́/
    report.txt
```

If `Café` and `Cafe◌́` are canonically equivalent on the target volume, both directories collapse into one, causing `report.txt` to collide even though the basename itself has no accents. **Inspect paths at every level.**

## 12. Inventorying Collisions Before Renaming: A Read-Only PowerShell Tool

On Windows or PowerShell 7, you can combine `Get-ChildItem` and `String.Normalize(FormC)` to **report names sharing the same NFC key** inside a directory. This tool **never renames**, **writes no files**, and **never picks a winner automatically**.

```powershell
function Find-NfcNameCollisions {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [ValidateNotNullOrEmpty()]
        [string]$Directory
    )

    if (-not (Test-Path -LiteralPath $Directory -PathType Container)) {
        throw "Not a directory: $Directory"
    }

    # Ordinal comparer: groups solely by identical NFC code units,
    # avoiding accidental case-insensitive merging via culture-aware comparison.
    $buckets = [System.Collections.Generic.Dictionary[string,object]]::new(
        [System.StringComparer]::Ordinal
    )
    $form = [System.Text.NormalizationForm]::FormC

    foreach ($entry in (Get-ChildItem -LiteralPath $Directory -Force -ErrorAction Stop)) {
        $key = $entry.Name.Normalize($form)
        if (-not $buckets.ContainsKey($key)) {
            $buckets[$key] = [System.Collections.Generic.List[string]]::new()
        }
        $buckets[$key].Add($entry.Name)
    }

    foreach ($pair in $buckets.GetEnumerator()) {
        if ($pair.Value.Count -gt 1) {
            [pscustomobject]@{
                CanonicalKey = $pair.Key
                Count        = $pair.Value.Count
                ActualNames  = $pair.Value.ToArray()
                Directory    = $Directory
            }
        }
    }
}

# Replace with a directory you are authorized to list; read-only command:
# Find-NfcNameCollisions -Directory 'C:\Some Folder'
```

**Important technical points:**

1. `Get-ChildItem -LiteralPath` lists entries currently visible on the **filesystem via the provider**.
2. `Normalize(FormC)` constructs an **in-memory comparison key only**, without altering filenames.
3. `StringComparer.Ordinal` avoids inadvertently folding case in an **NFC-specific audit**. Run a separate **case collision** check matching target rules.
4. This function inspects **direct entries** in one directory only; it does not recurse, analyze ancestor path collisions, or capture names altered earlier by source storage/transport.
5. A dictionary finds **candidates**; it does not prove two entries collide on a target volume with differing matching rules.
6. If the source filesystem forbids two canonically equivalent names in one directory, this report finds **no internal collisions**, yet **copying from another source** can still trigger target collisions.

For deep scans, track per-directory metrics and handle permissions, symlinks/reparse points, access errors, and resource limits. Never recurse blindly through junctions/symlinks and overwrite data.

### 12.1. Why not use PowerShell `-eq` for keys?

PowerShell's standard string comparison carries case/culture semantics; when verifying **UTF-16 code unit sequences**, use:

```powershell
$equalRaw = [string]::Equals(
    $nfc, $nfd, [System.StringComparison]::Ordinal
)

$formC = [Text.NormalizationForm]::FormC
$equalNfc = [string]::Equals(
    $nfc.Normalize($formC),
    $nfd.Normalize($formC),
    [System.StringComparison]::Ordinal
)
```

`$nfc` and `$nfd` were created in section 6.1; recreate them if running standalone. `Ordinal` cleanly separates **raw representation** from **canonical comparison** without locale interference.

### 12.2. Never treat a filename as a globally unique identifier

In system scripts, file identity depends on **filesystem, parent directory, volume/mount, API path namespace, case policy, symlinks, and state over time**. `foo.txt` in two different directories is obviously not the same file; a path can also change targets via rename/symlink between two accesses.

For high-risk workflows, after resolving a path **open a file handle with appropriate permissions** and operate on that handle (or use safe filesystem APIs), rather than repeatedly re-resolving a user-supplied path after normalization.

## 13. Safe Renaming or Migration Strategies

**There is no universal “normalize all filenames” operation that is both safe and right for every filesystem.** The first step should always be a **read-only inventory**, never bulk `Rename-Item` or `mv`.

### 13.1. Six-phase workflow

1. **Inventory:** list original filenames, parent paths, entry types, sizes/mtimes, permissions, and file IDs where APIs expose them. Record originals losslessly, **without dropping code points** in logs.
2. **Define policy:** pick NFC (often suitable for app metadata) or preserve as-is; specify **case**, Windows-forbidden names, long paths, and anomalous Unicode handling. Do not apply NFKC or accent stripping merely for convenience.
3. **Dry-run collision detection:** map source path → proposed destination path, flagging collisions after **every transformation** (normalization, case policy, reserved names, sanitization), including **parent directory** collisions.
4. **Resolve ambiguities:** whenever two source entries map to one destination, halt with explicit diagnostics; let operators pick another name, add managed suffixes, or separate directories. **Never overwrite silently.**
5. **Controlled migration:** use staging, least privilege, **no-overwrite** target creation, copy/hash/metadata verification, and controlled cutover. Renaming only case or NFC/NFD on case-/normalization-insensitive filesystems may require an intermediate temporary name.
6. **Verify and rollback:** check file counts, real paths, contents, permissions, and application/Git references. Keep a manifest to reverse exact mappings rather than trying to invert normalization algorithmically.

### 13.2. Why can an “in-place” rename fail when only the form differs?

Some filesystems/APIs treat two canonically equivalent names as the **same lookup key**. Renaming NFD to NFC may be seen as:

- No change required.
- An intra-entry rename poorly supported by the API.
- A collision with another entry at the destination.

To change the **stored representation itself**, you may need to rename via a **unique temporary name** and then to the target name—requiring a **transaction/recovery plan**, since a mid-operation crash leaves the temporary name behind. Basic labs omit bulk rename commands deliberately.

### 13.3. `mv` and `Rename-Item` do not automatically prevent collisions

On Unix, `mv` may overwrite targets depending on flags and context, while `mv -n` is not uniformly supported or defined across all implementations. In PowerShell, `Rename-Item` has provider-specific policies and error modes; never assume it provides **atomic no-overwrite** in all cases.

For critical data, use APIs supporting **exclusive creation**, verify targets are not overwritten, and check outcomes; never rely on `if (-not (Test-Path ...)) { Rename-Item ... }` as an absolute lock—a **race condition** exists between check and rename.

### 13.4. At which contract layer should normalization live?

A practical application strategy usually looks like:

- **On user input:** validate Unicode, length, and forbidden characters per app policy; consider normalizing **display/metadata strings stored by the app**.
- **When creating new filenames:** enforce a consistent policy such as NFC, while checking collisions on actual storage with **no-overwrite**.
- **When opening existing files:** prefer the exact **name/handle returned by filesystem listing**, rather than mutating paths where doing so could open the wrong file.
- **When syncing:** maintain explicit mappings between source and target representations rather than assuming identical platform policies.
- **When fuzzy searching:** build a **separate** accent-insensitive/compatibility-normalized search index; never use search keys to overwrite files.

## 14. Terminal Encoding Differs from Filename Unicode Normalization

“Garbled filenames” frequently stem from **display/encoding**, not wrong normalization on disk. Separate the two layers:

| Action | What it can change | What it does NOT automatically do |
|---|---|---|
| CMD `chcp 65001` | Console code page for supporting console apps | Convert NFC/NFD of entries on disk |
| PowerShell `$OutputEncoding` | Encoding PowerShell uses when sending stdin to native processes | Normalize filenames |
| `LANG=...UTF-8` on Unix | How many tools interpret/render text per locale | Rewrite raw bytes of ext4 filenames |
| Changing terminal font | How glyphs/diacritics are drawn | Change code points or paths |
| `iconv` | Transcode strings/text via byte conversion | Convert NFD to NFC by default |
| `Normalize(FormC)` | In-memory Unicode representation of a string | Rename entries on the filesystem |

### 14.1. CMD and console code pages

On Windows, `cmd.exe` and native console apps can use different code pages:

```bat
chcp
```

prints the current console code page per CMD mechanics. `chcp 65001` switches console code page to UTF-8 in supporting contexts, yet **does not guarantee all legacy apps handle UTF-8 cleanly** and **does not fix filename normalization**.

Never change a CI/service code page and assume existing NFD-named files were repaired. If filenames look different in `dir` vs. a .NET app, inspect **Win32 APIs**, code pages, locales, and bytes/UTF-16 units.

### 14.2. PowerShell 5.1 and PowerShell 7 have different encoding defaults

Windows PowerShell 5.1 and PowerShell 7 differ across file-output encoding, redirection, and native process integration. For example, `Out-File` and `Set-Content` defaults vary by version and context.

For a **manifest listing filenames**:

```powershell
# Example choosing explicit UTF-8 when genuinely creating a manifest;
# do not run unless you intend to create/overwrite manifest-demo.txt.
# $names | Set-Content -LiteralPath 'manifest-demo.txt' -Encoding UTF8
```

Specifying `UTF8` still does not specify **NFC or NFD**. If a manifest needs a normalization policy, specify **two separate properties**: manifest encoding and normal form used for stored keys/names.

**Version note:** whether `-Encoding UTF8` emits a BOM differs between PowerShell 5.1 and 7.x. When a format mandates BOM-less UTF-8, write via runtime-appropriate explicit encoding APIs and inspect real bytes rather than relying on parameter names.

### 14.3. Reading/writing paths over stdin/stdout is a separate protocol

Tools listing paths **one name per line** break if a Unix filename contains a valid newline or if terminals process control characters. On Unix, prefer **NUL-delimited filenames** when supported:

```bash
# Bash + find supporting -print0 (common on GNU/BSD).
# Example reading files only under a practice directory.
find './sample-directory' -type f -print0 |
while IFS= read -r -d '' path; do
    printf 'Path bytes: '
    printf '%s' "$path" | od -An -tx1
done
```

`find ... -print0` emits **NUL** between paths; Unix filenames cannot contain NUL bytes, so the delimiter never collides with payload. `read -d ''` is a **Bash** feature, not universal POSIX `sh` `read`. Never replace it with `for f in $(find ...)`: command substitution, word splitting, and globbing break names containing spaces or newlines.

NUL delimiters preserve **name boundaries**, yet still **do not normalize Unicode**. Receivers must preserve bytes or decode under controlled policies.

### 14.4. Escaped display during audits

In Bash, `printf '%q'` prints strings in Bash-reusable quoted form, not Unicode normalization:

```bash
name=$(printf 'cafe\314\201.txt')
printf 'Escaped for Bash display: %q\n' "$name"
printf '%s' "$name" | od -An -tx1
```

`%q` is **Bash-specific**, not POSIX `printf`, and output can depend on locale. Hex output from `od` is more direct evidence of raw bytes when verifying filenames.

## 15. Limits of Unicode Comparison: Runtime Upgrades and Key Stability

Applications using Unicode normalization depend on **Unicode data tables/implementations** supplied by the runtime or OS. Unicode and API updates can alter edge-case characters or subsystem case/normalization behavior. Long-term file management policies should define:

- Explicit **normalization form**: `FormC` rather than vague “Unicode normalized”.
- Tested **Unicode/runtime versions** across target platforms.
- **Case comparison mode**: ordinal, filesystem case-insensitive lookup, or locale collation are three distinct goals.
- **Manifest schema**: store both original name and comparison key, rather than discarding the original.
- **Collision/ambiguity handling** across volume, runtime, or OS migrations.

### 15.1. Ordinal vs. linguistic comparison

```powershell
$x = 'caf' + [char]0x00E9
$y = 'cafe' + [char]0x0301

$rawSame = [string]::Equals(
    $x, $y, [StringComparison]::Ordinal
)
$c = [Text.NormalizationForm]::FormC
$canonSame = [string]::Equals(
    $x.Normalize($c), $y.Normalize($c), [StringComparison]::Ordinal
)

"Raw same: $rawSame"
"Canonical same: $canonSame"
```

**Ordinal** comparison checks exact code unit sequences; canonical comparison here normalizes first and then compares ordinally. Meanwhile, **linguistic/culture-aware comparisons** may treat strings as equal under linguistic rules, which is **not** a reliable model of filesystem lookup across volumes.

### 15.2. Inspect every transformation step, not just the final output

When an app builds filenames through a pipeline:

```text
User-typed name
  -> trim whitespace
  -> normalize FormC
  -> replace forbidden characters with "_"
  -> resolve case/collision
  -> create file
```

step order **affects the outcome**. Two distinct names can collapse to one after replacing forbidden characters, even if they were not canonically equivalent beforehand. And even with distinct NFC keys, a target filesystem may merge them via case-insensitivity.

Sound design requires:

1. Documenting policies for **every transformation**.
2. Checking collisions **after every potentially lossy transformation**, not just upfront.
3. Enforcing a clear rule to add suffixes or halt—never silently overwriting.
4. Checking the **actual file-creation outcome** rather than relying on pre-check `Test-Path` as a lock.
5. Storing mappings/metadata to trace back to original names when needed.

### 15.3. Security: normalization is not sanitization

Unicode normalization **does not replace**:

- Checking path traversal (`..` or separators) on user-supplied path components.
- Platform reserved/invalid name checks, including Windows device names and drive/UNC syntax.
- Permission checks and symlink/reparse-point controls.
- Filename/path length limits and file count quotas.
- Detecting control characters, invisible characters, or visually deceptive names.
- Ensuring target names do not overwrite or alias other objects.

For example, NFC does not remove `..\` in Windows paths or `../` in Unix paths. Applications receiving untrusted paths must enforce **path resolution and access controls** at the OS boundary—never normalize a string and declare it safe.

## 16. Unicode Filename Diagnostic Runbook

When seeing “the file is right there, yet the command says not found”, resist renaming immediately. Follow this sequence:

### Step 1 — Record where and how it is invoked

- Shell: CMD, Windows PowerShell 5.1, PowerShell 7, Bash, Zsh, or GUI app?
- OS and filesystem **of the actual volume holding the entry**, not just the local machine OS.
- Local path, UNC/SMB path, network mount, or cloud-synced folder?
- Was the path typed by hand, pasted from a browser, read from CSV/JSON, Git/ZIP, or returned by a listing API?
- Could the string have passed through **multiple encode/decode or escape passes**?

Only after mapping these boundaries should you decide whether to inspect Unicode strings, raw bytes, or path lookups.

### Step 2 — Inspect actual entry names

In PowerShell, list **one specified directory** and print UTF-16 code units:

```powershell
$folder = 'C:\Data'

# Run only when the folder exists and you have listing permission.
Get-ChildItem -LiteralPath $folder -Force -ErrorAction Stop |
    ForEach-Object {
        $units = foreach ($unit in $_.Name.ToCharArray()) {
            '{0:X4}' -f [int][char]$unit
        }
        [pscustomobject]@{
            Name     = $_.Name
            Utf16Hex = $units -join ' '
            FormC    = $_.Name.IsNormalized([Text.NormalizationForm]::FormC)
        }
    }
```

`C:\Data` is only an example. Never scan whole drives or send path listings to third parties if filenames contain sensitive data.

In Bash on Unix, to **inspect bytes of a known name**:

```bash
# The variable name must come from a verified source.
printf '%s' "$name" | od -An -tx1
```

When names come from `find`, use `-print0` and `read -r -d ''` as in section 14 so names containing newlines stay intact.

### Step 3 — Compare at the right layer

| Symptom | Primary suspect | Next check |
|---|---|---|
| Looks identical, UTF-16/UTF-8 hex differs | NFC/NFD or lookalike characters | Normalize both to FormC and test ordinal equality |
| Still differs after FormC | Confusables, zero-width chars, actually different letters | Print full code points/units and check policy |
| Two paths differ in case | Case sensitivity | Test lookup on the exact target volume and settings |
| Name shows `?` or boxes | Encoding/code page/font | Query name via Unicode API and raw bytes |
| Opens on Linux, missing files after sync to macOS | Normalization collision or target storage rules | Inventory source/target, map names and contents |
| Git shows odd renames after checkout | Filesystem transform or Git path quoting | Compare tree/index paths with working tree; check config |
| Fails only in CMD, PowerShell reads fine | ANSI/code page, quoting, or CMD parser | Test .NET `-LiteralPath` API and inspect layers |
| `Test-Path` succeeds, next command fails | Rename/race, permissions, or resolution difference | Inspect actual failing operation; open handle if needed |
| Emoji name has surprising code-unit length | UTF-16 surrogate pair | Use scalar-aware enumeration instead of assuming 1 `char` = 1 code point |
| Windows fails extracting ZIP entry | Reserved name, path length, case, or Unicode collision | Read file-creation error and volume policy; don't blindly normalize |

### Step 4 — Preserve evidence

During investigation, **never** bulk-rename before mapping collisions, open files in overwrite mode just to test paths, strip all accents to ASCII, run `chcp 65001` and assume the bug vanished, ignore invisible characters, or dump sensitive filename lists into public logs.

### Step 5 — Document verifiable conclusions

A technical report should include:

```text
OS / volume / filesystem / mount:
Shell + version:
Actual entry name (escaped or UTF-16/UTF-8 hex):
Requested name (escaped or hex):
Canonical FormC equal?:
Case-only difference?:
Directory lookup result:
Observed error code and stage:
Potential collision at destination?:
Proposed action (no overwrite / manual mapping):
```

Log code points/hex only when authorized and without exposing sensitive filenames. If filenames contain personal data, reproduce the bug using synthetic demo names.

## 17. Test Matrix Before Deploying Across Multiple Filesystems

A test suite creating only `hello.txt` is insufficient. Cover **Unicode variants, case variants, tricky paths, and invalid inputs**.

| Scenario | Sample names / inputs | What to verify |
|---|---|---|
| NFC vs. NFD | `café.txt` / `cafe◌́.txt` | Whether lookup resolves to same entry or distinct entries |
| Vietnamese double diacritics | `ắ.txt` and multi-combining-mark form | FormC/FormD yield expected canonical key |
| Case differences | `Report.txt` / `report.txt` | Case-sensitive vs. insensitive on volume |
| Cross-script confusables | Latin `a` / Cyrillic `а` | Never treated as identical via NFC alone |
| Invisible characters | Name containing `U+200B` | Highlighted/warned to prevent wrong selection |
| Fullwidth vs. ASCII | `Ａ.txt` / `A.txt` | NFKC merges; NFC keeps separate |
| Whitespace | `my report.txt` | Proper quoting and argument binding |
| Square brackets | `[draft].txt` | Cmdlets receive `-LiteralPath` |
| Control chars / newlines | Unix filename containing LF | NUL-delimited transport; never line-parse `ls` |
| Non-BMP emojis | Name containing emoji | UTF-16 code unit count not misinterpreted |
| Target-reserved names | `CON.txt` copied to Windows | Handled per reserved-name policy |
| Canonically equivalent folders | NFC/NFD in parent folder | Ancestor path collisions detected |
| ZIP/Git checkout | Multiple representations | No silent overwrite or rename |
| Round-trip copy test | Linux → macOS → Linux | Mappings and hashes/metadata survive round-trip |
| Different code page / locale | CMD `chcp` and Unix `LANG` | Display changes while disk names stay un-normalized |
| Mid-flight file rename | Concurrent path access | Never treat `Test-Path` as a lock |

### 17.1. Write conditional expectations instead of hardcoding all OSes

An integration test should follow a contract like:

```text
IF target filesystem distinguishes two canonical forms:
    creating both may succeed;
    inventory must report their shared NFC key.
ELSE IF target filesystem matches canonically equivalent forms:
    second CreateNew may fail with collision/exists-related error.

IN EITHER CASE:
    never overwrite an existing file silently;
    record exact entry names and the observed policy.
```

Never assert “every Mac must hold two files” or “every Windows host must reject NFD files”: verify behavior on the **actual volume**. Record volume type, mount options, and runtime versions as test context.

### 17.2. Normalization unit tests differ from filesystem integration tests

Pure string **unit test**:

```powershell
$c = [Text.NormalizationForm]::FormC
$nfc = 'caf' + [char]0x00E9
$nfd = 'cafe' + [char]0x0301

if ([string]::Equals($nfc, $nfd, [StringComparison]::Ordinal)) {
    throw 'Unexpected raw equality'
}

if (-not [string]::Equals(
    $nfc.Normalize($c),
    $nfd.Normalize($c),
    [StringComparison]::Ordinal
)) {
    throw 'Canonical normalization comparison failed'
}

'PASS: Unicode canonical equivalence in this runtime'
```

This tests only .NET's `Normalize(FormC)`. It **does not** prove two paths resolve to one entry on disk. **Integration tests** must run inside a test folder on the real target filesystem, as in section 7, with no-overwrite guards and cleanup.

### 17.3. Cross-platform tool checks

When running real tests across Windows, Linux, and macOS, capture:

- OS version, filesystem type, and volume flags affecting case/normalization.
- PowerShell/.NET or shell/locale versions if tools depend on them.
- `CreateNew`/`open(O_EXCL)` outcomes and errors when creating the second name.
- **Actual entry names returned** by listing APIs vs. requested names.
- Entry counts, file contents, hashes, permissions, and readability after copy.
- Unrecoverable or operator-intervention **collision** scenarios.

Never rely solely on terminal output that may be misrendered; log **hex or JSON-escaped** names under an explicit application encoding.

## 18. Practice Exercises with Answers

### Exercise A — One character, two code point sequences

**Question:** Two names both display `café.txt`. One contains `U+00E9`; the other contains `U+0065 U+0301`. Are the two filename strings identical?

**Answer:** No. Their code point sequences differ, so raw **ordinal** comparison returns false. They are **canonically equivalent** and share the same NFC form here; whether they point to the same file depends on filesystem rules.

### Exercise B — UTF-8 hex of both forms

**Question:** For just the `é` part in NFC vs. `e + ◌́`, what are the UTF-8 bytes?

**Answer:** NFC `U+00E9` is `C3 A9`. NFD `U+0065 U+0301` is `65 CC 81`. Both can render identically yet have different bytes.

### Exercise C — Does `UTF8` automatically convert to NFC?

An app reads an NFD string and encodes it as UTF-8. **Question:** Are the resulting UTF-8 bytes guaranteed to be precomposed NFC?

**Answer:** No. Encoding maps the **existing Unicode sequence** to bytes without running normalization. To obtain NFC, explicitly call `Normalize(FormC)` before encoding.

### Exercise D — Distinguishing NFD and NFKD

**Question:** Is using NFKD when renaming files just as safe as NFD?

**Answer:** No. NFKD applies compatibility decomposition, altering characters like fullwidth A or circled digits into ordinary characters and erasing meaningful distinctions. NFD applies only canonical decomposition and ordering. Never apply NFKC/NFKD automatically to user filenames.

### Exercise E — Does case-insensitive mean normalization-insensitive?

**Answer:** No. Just because `File.txt` and `file.txt` resolve to the same entry does not prove `café.txt` NFC and NFD also resolve to the same entry. Test case and canonical normalization separately.

### Exercise F — Does Windows NTFS automatically normalize names to NFC?

**Answer:** There is no default contract that “NTFS always NFC-normalizes every name”. NTFS/Win32 generally does not enforce universal Unicode canonical normalization on filenames. On typical volumes, two canonically equivalent forms can coexist as separate names; verify against the real volume and API.

### Exercise G — Can HFS+ and APFS be treated as sharing the same rule?

**Answer:** No. Historical HFS+ applied a variant decomposition on storage, whereas modern macOS APFS typically preserves stored representation while performing normalization-insensitive matching on canonically equivalent names. Behavior also depends on volume settings and APIs. Never generalize all Macs as “always NFD”.

### Exercise H — Must Linux filenames be valid UTF-8?

**Answer:** No. On standard ext4, directory entry names are primarily **byte sequences**, forbidden only from containing NUL or `/` within a component. User space typically follows UTF-8 conventions, yet the filesystem does not enforce valid UTF-8.

### Exercise I — Why did `Get-ChildItem` return a different representation than the user typed?

**Answer:** The filesystem/driver may have converted or preserved another Unicode form, the user may have entered different code points, the input method/text source may have transformed it, or the terminal may render differently. Print **UTF-16 code units** from the API and compare against the exact requested string rather than judging by appearance.

### Exercise J — Right comparison for raw Unicode representation

```powershell
$nfc = 'caf' + [char]0x00E9
$nfd = 'cafe' + [char]0x0301
```

**Task:** Prove the two strings do not share the same UTF-16 code unit sequence.

**Answer:**

```powershell
[string]::Equals($nfc, $nfd, [System.StringComparison]::Ordinal)
```

Result is `False`. Ordinal comparison differs from linguistic/culture-aware comparisons and is unaffected by visual similarity.

### Exercise K — Comparing after NFC

**Question:** After normalizing both strings from Exercise J to `FormC`, what does ordinal comparison return?

**Answer:**

```powershell
$c = [System.Text.NormalizationForm]::FormC
[string]::Equals(
    $nfc.Normalize($c),
    $nfd.Normalize($c),
    [System.StringComparison]::Ordinal
)
```

Result is `True`, because both belong to the same canonical equivalence class. **This still does not determine** whether a filesystem treats both names as the same entry.

### Exercise L — What does `String.Length` tell you?

**Question:** Can `"café".Length` differ from `"cafe" + combining acute`? Can `Length` be used as a glyph count?

**Answer:** Yes; here the precomposed string has 4 UTF-16 code units while the decomposed string has 5. `.NET` `.Length` counts UTF-16 code units, **not** grapheme clusters; for non-BMP emojis, a single code point uses two code units.

### Exercise M — Does `-LiteralPath` convert NFD to NFC?

**Answer:** No. `-LiteralPath` prevents cmdlet wildcard expansion on paths; normalization/canonical-equivalent lookup depends on filesystem and API. Passing the exact name returned by listing APIs is far more reliable for opening an entry accurately.

### Exercise N — Why do two identical-looking files appear on Linux?

**Scenario:** A directory listing prints `café.txt` twice. Should you delete one to clean up duplicates?

**Answer:** No. They may be two distinct entries (NFC vs. NFD) with **different contents and metadata**. Inspect filename bytes, canonical comparison keys, contents, and metadata, and only perform authorized delete/rename actions under policy. Never deduplicate by eye or by normalization key alone.

### Exercise O — Does `chcp 65001` fix normalization bugs?

**Answer:** No. Changing the console code page can improve display/encoding for compatible console programs, yet **does not alter stored filename code points**, guarantee lookup fixes, or turn NFD into NFC.

### Exercise P — Why use `NUL` delimiters when passing file lists on Unix?

**Answer:** Unix filenames can contain newlines and spaces, making newline or space splitting unsafe. NUL bytes cannot appear in filenames, so `find -print0` paired with a NUL-aware consumer preserves **exact name boundaries**. This secures the transport protocol, not Unicode normalization.

### Exercise Q — Names colliding after NFKC yet distinct after NFC

**Question:** Are `Ａ.txt` (fullwidth A) and `A.txt` canonically equivalent?

**Answer:** No. NFC does not merge them. NFKC turns fullwidth A into Latin A, so if an app enforces NFKC naming policies, it **must** check for collisions because two distinct input names can collapse to one key.

### Exercise R — Two distinct paths sharing a `FormC` parent directory key

```text
source/Café/report.txt
source/Cafe◌́/other.txt
```

**Question:** When copying to normalization-insensitive storage, is checking only `report.txt` vs. `other.txt` enough?

**Answer:** No. Both **parent directories** can resolve to a single destination directory even though file basenames differ. Compare/map every path component and check collisions emerging after folder merges.

### Exercise S — Comparing content after migration

**Question:** After renaming NFC/NFD files to a unified representation, does matching file counts prove no data was lost?

**Answer:** Insufficient. Verify **contents (hashes/sizes), permissions, metadata, path mappings, and application references**; matching file counts do not prove the right files survived. On any collision, halt before overwriting rather than relying solely on counts.

### Exercise T — Designing a filename ingestion policy

**Scenario:** A service accepts filenames from Linux users and syncs them to Windows and macOS. What three minimum decisions do you need?

**Answer:** (1) Choose an explicit **application normal form** (typically considering NFC) and preserve original names for traceability; (2) check **collisions, case rules, forbidden characters, path traversal, and reserved names** across every target before creating files; (3) enforce **no silent overwrite**, maintain mappings, logs/manifests, data verification, and rollback plans. NFC alone cannot guarantee cross-platform safety.

## 19. Summary and Practical Checklist

**Key message:** a filename is not just text humans see on screen. It is a **sequence of code points/code units or bytes** traversing shells, OS APIs, and filesystems subject to differing encoding, normalization, case-matching, and path-parsing rules.

### 19.1. Ten principles to remember

1. **Identical appearance does not imply identical sequences:** `U+00E9` differs from `U+0065 U+0301`, even though both render as `é`.
2. **Encoding differs from normalization:** UTF-8/UTF-16 govern byte/code-unit representations; NFC/NFD govern canonical Unicode forms.
3. **NFC/NFD differ from NFKC/NFKD:** compatibility normalization erases distinctions in fullwidth characters, circled digits, and more.
4. **Case and normalization are independent:** case-insensitive does not automatically mean normalization-insensitive.
5. **Filesystems govern lookup:** NTFS, ext4, HFS+, APFS, SMB, and cloud layers follow distinct rules; test on the real volume/API.
6. **Shell quoting does not normalize Unicode:** quoting protects argument passing without altering NFC/NFD.
7. **Terminal rendering is not proof:** print code units/hex bytes to spot differences rather than trusting glyphs.
8. **Never use normalized keys as overwrite paths:** keep original paths/handles to open chosen files; keep normalized keys strictly for **collision detection**.
9. **Migrations need dry runs, no-overwrite, and rollback:** filenames can carry business identity; never convert blindly to accent-free ASCII or NFKC.
10. **Security requires layered checks:** Unicode confusables, invisible characters, reserved names, traversal, and permissions are never solved by `Normalize()` alone.

### 19.2. Checklist before deploying a Unicode filename script

- [ ] Confirmed exact **shell/runtime/locale** and target filesystem.
- [ ] Specified `encoding` for manifests/outputs and `normalization form` for comparison keys (if used).
- [ ] Used **ordinal** comparison on raw strings when verifying exact code-unit matches.
- [ ] Separated string normalization from creating or renaming real files.
- [ ] Tested Vietnamese NFC/NFD, case differences, spaces, brackets, emojis, and target-invalid names.
- [ ] Used `-LiteralPath`, proper quoting, or explicit path APIs.
- [ ] Handled Unix names containing newlines via **NUL delimiters** in CLI streams.
- [ ] Checked collisions at basenames and every ancestor path component.
- [ ] Avoided silent overwrites; used no-overwrite APIs and verified return statuses.
- [ ] Maintained source-to-destination mappings and a **rollback** plan.
- [ ] Avoided printing sensitive filename lists or tokens into public logs.
- [ ] Verified **entry counts, contents, permissions, and reopenability** after synchronization.

**Conclusion:** Solving Unicode filename bugs starts by identifying **exact character sequences**, **normal forms**, **filesystem rules**, and **shell/encoding layers**—not by mass-renaming everything into one form. Safe inventories, intentional comparisons, and no-overwrite file creation keep cross-platform automation reliable across Windows, Linux, and macOS.

### Technical References

- [Unicode Standard Annex #15 — Unicode Normalization Forms](https://www.unicode.org/reports/tr15/).
- [Unicode Standard Annex #29 — Unicode Text Segmentation](https://www.unicode.org/reports/tr29/).
- [Unicode Technical Standard #39 — Unicode Security Mechanisms](https://www.unicode.org/reports/tr39/).
- [Microsoft Learn — String.Normalize](https://learn.microsoft.com/en-us/dotnet/api/system.string.normalize).
- [Microsoft Learn — NormalizationForm](https://learn.microsoft.com/en-us/dotnet/api/system.text.normalizationform).
- [Microsoft Learn — StringComparison](https://learn.microsoft.com/en-us/dotnet/api/system.stringcomparison).
- [Microsoft Learn — FileMode.CreateNew](https://learn.microsoft.com/en-us/dotnet/api/system.io.filemode).
- [Microsoft Learn — Naming Files, Paths, and Namespaces](https://learn.microsoft.com/en-us/windows/win32/fileio/naming-a-file).
- [Microsoft Learn — Get-ChildItem](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/get-childitem).
- [Microsoft Learn — about_Character_Encoding](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_character_encoding).
- [Apple — Technical Note TN1150: HFS Plus Volume Format, Unicode Subtleties](https://developer.apple.com/library/archive/technotes/tn/tn1150.html#UnicodeSubtleties).
- [Apple — Apple File System Guide (APFS)](https://developer.apple.com/library/archive/documentation/FileManagement/Conceptual/APFS_Guide/Introduction/Introduction.html).
- [Linux kernel — ext4 casefold](https://www.kernel.org/doc/html/latest/filesystems/ext4/casefold.html).
- [Git — git-config (core.precomposeUnicode, core.ignoreCase)](https://git-scm.com/docs/git-config).
- [GNU Findutils — Safe File Name Handling](https://www.gnu.org/software/findutils/manual/html_node/find_html/Safe-File-Name-Handling.html).
