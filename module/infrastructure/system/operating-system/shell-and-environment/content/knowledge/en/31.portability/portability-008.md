# Paths, separators, and case-sensitivity rules

A script that works on Linux:

~~~bash
cat "./Data/report.csv"
~~~

can fail on a colleague's machine even though the repository contains a file with an apparently identical name. Another user passes `C:\Work\project\data\report.csv` inside Bash and hits an error. A Linux CI job cannot find `config.json` because the real file is `Config.json`, while the exact same project runs fine on Windows. None of these symptoms can be explained by a single rule like "Windows uses backslashes, Linux uses forward slashes": **path syntax, current working directory, filesystem case sensitivity, Unicode, shell parsing, path APIs, and execution environments** all interact.

The lesson **"Paths, separators, and case-sensitivity rules"** belongs to the **Portability** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. The module teaches mastery of shells, paths, quoting, environment variables, PATH, I/O streams, pipelines, exit codes, scripting, and Bash–PowerShell differences. Here, the focus is designing commands/scripts that handle paths **for the right target object, right OS, right shell, and right filesystem**, rather than working by luck on a dev laptop.

> **Principle:** A path string lacks full meaning without knowing the **operating system, filesystem/mount, current directory, API, and shell** interpreting it. Never "fix" issues by blindly swapping every `\` to `/` or lowercasing every filename. Separate each layer and apply the matching API/path contract.

## 1. Learning objectives

After this lesson, you can:

- Distinguish absolute, relative, rooted, drive-relative, and UNC paths.
- Explain how directory separators (`/` or `\`) differ from PATH-list separators (`:` or `;`).
- Distinguish filesystem paths from URLs, URIs, command names, and application resource identifiers.
- Explain the roles of current working directory, script directory, home directory, and project root.
- Explain how Bash, PowerShell, and CMD interpret quotes, backslashes, tilde, and wildcards differently.
- Explain why `Readme.md` and `README.md` may be the same file or distinct files depending on filesystem.
- Distinguish **case-preserving** storage from **case-insensitive** lookup.
- Recognize common differences across ext4/Linux, NTFS/Windows, APFS/macOS, and WSL.
- Avoid assuming fixed case sensitivity solely from OS names like Windows/macOS/Linux.
- Explain Unicode normalization, case folding, locale, and raw byte sequences in paths.
- Understand Windows filename restrictions, reserved device names, and trailing dots/spaces.
- Use Python's `pathlib` and Node.js `path` appropriately for the active environment or target syntax.
- Handle paths containing spaces, `#`, `$`, `[`, `*`, Unicode, and newlines safely.
- Distinguish globs, regexes, expansions, shell quoting, and path literals.
- Understand symlinks/junctions, canonicalization, and limits of `realpath`/`resolve`.
- Separate PATH command lookup from input file path lookup.
- Diagnose case-only renames and file collisions in Git/CI.
- Design portable repository layouts, builds/tests, and file access patterns.
- Identify path traversal, TOCTOU, canonicalization pitfalls, and untrusted path handling risks.
- Verify paths using read-only tools and solve practice exercises with answers.

## 2. Three layers to separate before handling paths

~~~mermaid
flowchart LR
    A["String in code / script / config"] --> B["Shell or language parser"]
    B --> C["Path library / OS API"]
    C --> D["Filesystem / mount / volume"]
    D --> E["Actual file or directory"]
~~~

| Layer | Question | Examples |
| --- | --- | --- |
| **Shell/language syntax** | How are quotes, backslashes, `$`, and wildcards parsed? | Bash `"$path"`, PowerShell `-LiteralPath` |
| **OS/path API** | How are drives, roots, separators, and relative segments parsed? | `pathlib.Path`, `path.win32` |
| **Filesystem** | Does filename lookup enforce case, Unicode normalization, or symlinks? | ext4, NTFS, APFS, SMB share |

A path can be **syntactically valid for an API** yet **nonexistent on the filesystem**. Conversely, an existing file may fail to open because the **shell altered the argument string** before the OS ever saw it.

### Three first diagnostic questions

1. What is the exact original path string (not just how an editor displays it)?
2. Which shell/runtime is reading or passing that string?
3. Which filesystem/mount holds the file, and through which OS/API is it accessed?

These three questions are usually far more valuable than immediately adding `sudo`, tweaking `PATH`, or lowercasing strings.

## 3. Directory separators vs. PATH-list separators

These are **two independent concepts**.

| Purpose | Common on Unix-like | Common on Windows |
| --- | --- | --- |
| Separate **path components** | `/` | `\` by Win32 convention |
| Separate **multiple directories in PATH** | `:` | `;` |
| Example file path | `/opt/tools/bin/tool` | `C:\Tools\bin\tool.exe` |
| Example PATH value | `/usr/local/bin:/usr/bin` | `C:\Tools\bin;C:\Windows\System32` |

### Pitfall of mixing the two delimiters

~~~bash
# Unix-like example:
export PATH="/opt/tools/bin:$PATH"
~~~

In PowerShell on Windows:

~~~powershell
$env:PATH = 'C:\Tools\bin;' + $env:PATH
~~~

Using `:` to join Windows PATH entries simply because you are writing Bash-style syntax breaks command lookup. Furthermore, `:` also appears **inside drive prefixes like `C:`**: another reason Windows PATH cannot be split like Unix PATH.

### PATH is not a file path

A `PATH` value is a **list of search directories** for command resolution in an environment. `./data/input.csv` is a **path argument** to an application. Editing `PATH` normally cannot fix a relative file-open error caused by the wrong working directory.

## 4. Absolute paths vs. relative paths

On Unix-like systems:

~~~text
/etc/hosts                  absolute path
/home/dev/project/data.csv  absolute path
data.csv                    relative path
./data.csv                  relative path
../data.csv                 relative path
~~~

A relative path is normally resolved against the **current working directory** (cwd) of the performing process, not automatically against the script's location.

### Example

~~~bash
pwd
cat ./config/settings.json
~~~

Outcome depends on cwd. If you run the script from `/tmp`, `./config/settings.json` resolves inside `/tmp` unless the script changes cwd or builds paths differently.

### "Absolute" also depends on platform

`/opt/app` is a POSIX absolute path. `C:\App` is a Windows drive-root absolute path; passing that same string to a Linux filesystem API treats it as a filename containing backslashes/colon or a relative path depending on context. Never use a single string-prefix heuristic to detect absolute paths across all OSes.

## 5. CWD, script directory, and home directory are three distinct places

A script at `/srv/app/scripts/run.sh` may be invoked from `/tmp`:

~~~bash
cd /tmp
bash /srv/app/scripts/run.sh
~~~

When the script calls `cat ./config.json`, the relative path resolves inside `/tmp`, **not `/srv/app/scripts`**.

### Commonly misunderstood variables

- `PWD`: the shell's logical cwd (may retain symlink components).
- `pwd`: command/builtin inspecting cwd per options/implementation.
- `HOME`: user home directory convention, not project root.
- `~`: shell expansion depending on syntax and context, not a universal OS-understood token in APIs.
- `__file__` (Python): module-related path; requires checking invocation and resolution.
- `__dirname` (Node CommonJS): module directory, distinct from `process.cwd()`.

### Design

Pick **one documented base path**: caller-supplied cwd, explicit project root, or script/module directory. Then build paths via appropriate APIs rather than silently assuming every launcher/CI/container matches your interactive terminal.

## 6. Windows paths have drives, roots, and two kinds of relative paths

Windows path syntax introduces **drives** and **roots**. Four easily confused strings:

~~~text
C:\Work\app\config.json    absolute: drive C and root \
C:Work\app\config.json     drive-relative, not C:\Work\...
\Work\app\config.json      rooted on current drive, no explicit drive
Work\app\config.json       relative to cwd
~~~

### `C:foo` is not `C:\foo`

`C:foo` is a path **relative to the working directory associated with drive C** in Win32 semantics. APIs/commands can track per-drive current directories. Adding a missing `\` is not "cosmetic": it can point to a completely different object.

### `\foo` still hasn't chosen a drive

In supporting Win32 APIs, `\foo` is rooted on the **current drive**, not necessarily `C:`. If the process is on `D:`, it resolves under `D:\foo`.

### Never parse Windows absolute paths with naive regexes

`^[A-Za-z]:` only proves a drive-like prefix exists, not that the path is **absolute**: `C:foo` is a counterexample. Use APIs like Python `ntpath.isabs`/`PureWindowsPath` matching runtime semantics, and check both root and drive when needed.

## 7. UNC paths and network shares

A Windows UNC path typically looks like:

~~~text
\\fileserver\share\reports\2026.csv
~~~

where `fileserver` is the server and `share` is the share name. This is more than "a local path with extra backslashes."

### Things to remember

- Files on shares are accessed over SMB with their own ACLs/share permissions, network latency, and connectivity.
- Effective case sensitivity can depend on **server filesystem, SMB server behavior, and client API**.
- A mapped drive `Z:\reports\file.csv` can point to the same share, yet drive mappings are usually bound to a **logon session/user context**.
- Scheduled tasks or services running under another identity may lack interactive mapped drives.
- `\\server\share` is the UNC share root; `\\server` alone is usually incomplete as a file root.
- Never split a file server path on `\` and discard empty segments carelessly without understanding UNC prefixes.

### When scripts need network files

Use explicit UNC paths or managed resource paths if organizational policy permits; authenticate remote shares and check permissions. Do not immediately misdiagnose "file missing" errors caused by **network drops, missing mappings, or share access** as case-sensitivity bugs.

## 8. Extended-length / device-style Windows paths

You may encounter:

~~~text
\\?\C:\Long\Path\file.txt
\\?\UNC\fileserver\share\file.txt
\\.\PhysicalDrive0
~~~

These prefixes denote **Windows namespaced/device paths** with special semantics, not ordinary user-facing paths.

### Never blindly prepend `\\?\` to fix errors

Extended-length syntax changes how normalization runs, carries API/OS/application support conditions, and is rejected by many CLI tools. A path failing due to permissions or invalid filenames will not magically become valid with that prefix.

### Path length limits differ

Windows historically imposed `MAX_PATH` across many Win32 APIs/apps; long-path support depends on Windows version, policy/manifest, and API. POSIX systems also have path/component and filesystem limits. Never hard-code an absolute "portable" max length across all systems.

**Practice:** structure path components cleanly, avoid unnecessary deep nesting, use platform-aware APIs, and test on deployment targets rather than artificially crafting over-long paths to experiment.

## 9. `/` on Windows isn't always wrong — yet isn't universal

Many Win32 file APIs accept `/` as an alternate directory separator in certain contexts:

~~~text
C:/Work/app/config.json
~~~

However:

- CMD and many native utilities treat `/` as an option prefix like `/S`.
- Certain APIs, extended-namespace paths, and apps treat `/` differently.
- URLs follow URL rules, not Win32 file path rules.
- Using `/` inside Windows `PATH` does not change the `;` entry separator.
- Custom CLI parsers in executables may require exact separator syntax.

### Portable approach

When passing filesystem paths to a **library API**, let the library construct separators. When invoking a **command-line tool**, read its interface: does it accept `/` or `\`, how are options parsed, and does it support `--` to end options?

## 10. Windows UNC is not a POSIX network path

A POSIX path:

~~~text
/server/share/file
~~~

is simply a path rooted at the current filesystem namespace. It **does not automatically** imply SMB server/share resolution; if a network share happens to be mounted there, that comes from mount configuration, not UNC syntax.

Conversely:

~~~text
\\server\share\file
~~~

is parsed by Win32 APIs as a UNC path when passed appropriately. On Linux, `\` is normally a valid character inside a filename, so that string can be treated as **a single filename** instead of a network path.

### Moving across platforms

Never replace `\` with `/` expecting to access a share. Determine:

- Where is the file hosted?
- Is the mount/network client configured?
- Under the target runtime, which directory holds the resource?
- Are permissions, network identity, and encoding compatible?
- Is the target a filesystem path or a URI like `file://`?

## 11. A backslash can be a path separator or an escape character

In Bash, `\` normally **escapes the following character** in unquoted shell source.

~~~bash
# Bash: backslash before special chars/spaces alters parsing.
printf '%s\n' C:\Work\demo
~~~

This **is not a safe way to pass Windows paths**: unquoted backslashes are consumed by the shell during quote removal.

### Handling the string as data in Bash

~~~bash
windows_path='C:\Work\demo'
printf '%s\n' "$windows_path"
~~~

Single quotes preserve backslashes literally in Bash (unless the string itself must contain a single quote). Yet keeping the string intact **does not make a Linux filesystem API understand a Windows path**. You still must hand it to the right consumer, such as a Windows/WSL translation tool or an API built for Windows paths.

### In PowerShell

The backtick (Unicode U+0060) is PowerShell's escape character in many string contexts; **backslash is not a general escape** in PowerShell string literals the way Bash or JSON use it.

~~~powershell
$path = 'C:\Work\demo'
Write-Output $path
~~~

PowerShell native commands also have differing argument-passing rules between Windows PowerShell 5.1 and PowerShell 7, especially for quotes/backslashes passed to external executables. Never equate "PowerShell reads the string right" with "every native CLI receives identical argv."

## 12. PowerShell: `-Path`, `-LiteralPath`, and wildcards

The PowerShell filesystem provider normally accepts wildcard patterns in `-Path`. Real paths containing `[`, `]`, `*`, or `?` can be interpreted as patterns instead of literal names.

### Example

Suppose a file is named:

~~~text
C:\Data\report[final].txt
~~~

Check the literal path:

~~~powershell
Test-Path -LiteralPath 'C:\Data\report[final].txt'
Get-Item -LiteralPath 'C:\Data\report[final].txt'
Get-Content -LiteralPath 'C:\Data\report[final].txt'
~~~

`-LiteralPath` states that special characters belong to the **filename**, not wildcards. It does not guarantee the file exists, is readable, or won't change between check and use.

### `Join-Path`

~~~powershell
$base = 'C:\Data'
$child = 'reports\summary.txt'
$full = Join-Path -Path $base -ChildPath $child
~~~

`Join-Path` joins paths under provider/PowerShell rules. Never assume every string containing `:` is a Windows filesystem path: PowerShell also has providers like `Env:` and `HKLM:`, which are not disk directories.

## 13. CMD: quoting paths and batch expansion

In CMD, paths containing spaces require quoting:

~~~bat
type "C:\My Reports\monthly.txt"
~~~

With variables:

~~~bat
set "REPORT_DIR=C:\My Reports"
type "%REPORT_DIR%\monthly.txt"
~~~

### Why use `set "NAME=value"`?

This syntax avoids accidentally capturing trailing spaces at the end of the line into the value. Quotes **wrap the entire assignment statement**, not become part of the value.

### Watch `%` and `!`

In batch/CMD, `%VAR%` expansion happens when parsing a `(...)` block, yielding stale values inside loops. `!VAR!` enables delayed expansion when turned on, yet real data containing `!` requires care.

### Never use Bash quoting/escaping in CMD

Bash single quotes do not quote literals in CMD, and `\` is not CMD's universal escape character. When invoking native executables, check both `cmd.exe` parsing and the target command's parser.

## 14. POSIX shells: quoting paths and handling globs

A path in a variable should be quoted:

~~~bash
file='./Data/Quarter 1 [draft].csv'
cat -- "$file"
~~~

Double quotes prevent field splitting and pathname expansion on variable content in POSIX-like shells. `--` prevents utilities from treating paths starting with `-` as options **if the utility supports `--`**.

### Passing filenames starting with a hyphen

~~~bash
cat -- ./-report.txt
~~~

Using `./` prevents the path from starting with `-`. For utilities lacking `--`, prefixing the relative path works; absolute paths never start with `-`.

### Globs vs. literal paths

~~~bash
printf '%s\n' *.txt
~~~

`*.txt` is a **shell glob pattern**. Conversely:

~~~bash
pattern='*.txt'
printf '%s\n' "$pattern"
~~~

prints the literal string `*.txt` without expanding to matching files. This distinction is vital when user input contains `*` or `?`.

### Never use `for f in $(ls ...)`

Command substitution plus word splitting corrupts filenames with spaces/newlines and can expand globs unintendedly. In Bash, loop directly over globs or use `find ... -print0`/`read -d ''` when arbitrary filenames must be supported with compatible tools.

## 15. Filenames with spaces, tabs, and newlines

On many Unix-like filesystems, filenames can contain almost any byte except NUL and `/`. Thus a filename can contain leading/trailing spaces, tabs, quotes, newlines, backslashes, and colons.

### Consequence of line-oriented processing

~~~bash
find . -type f | while IFS= read -r file; do
    printf 'file=%s\n' "$file"
done
~~~

This pattern **is unsafe for arbitrary filenames** if newlines appear: one line of `find` output does not reliably correspond to one filename.

### With GNU/Bash when `find -print0` is supported

~~~bash
while IFS= read -r -d '' file; do
    printf 'file=%q\n' "$file"
done < <(find . -type f -print0)
~~~

`-print0` terminates entries with NUL, and Bash `read -d ''` reads up to NUL. `%q` is a Bash `printf` extension printing a shell-escaped representation; it is not JSON or URL encoding.

### Limitations

This pattern requires **Bash and a `-print0`-capable utility**, so it is not pure portable POSIX `sh`. In applications, prefer filesystem APIs returning structured filename strings instead of parsing `ls`/`find` output.

## 16. Windows filenames have distinct restrictions

In standard Win32 paths, the following characters are typically disallowed in filename components:

~~~text
< > : " / \ | ? *
~~~

Additional restrictions apply to control characters, trailing spaces/dots in many Windows APIs, and reserved device names such as:

~~~text
CON
PRN
AUX
NUL
COM1
LPT1
CON.txt
NUL.log
~~~

### Avoid oversimplifying

- NTFS can store names that standard Win32 path APIs treat counterintuitively.
- Colons carry special meaning in drive prefixes and NTFS alternate data streams.
- Windows path namespaces and extended prefixes apply distinct normalization rules.
- Network shares may impose server-side constraints beyond local NTFS.
- Case-only distinct names may work in specially configured directories yet fail elsewhere.

**Safe design:** for cross-platform repository assets, avoid reserved device names, trailing spaces/dots, forbidden characters, and names differing only by case.

## 17. A portable filename convention

For module code/config assets, you can adopt:

~~~text
src/
  config/
    app-settings.json
  scripts/
    run-tests.sh
  data/
    sample-input.csv
~~~

Project conventions:

- Choose lowercase ASCII for **technical names**, referencing them consistently.
- Use `-` or `_` instead of spaces where practical.
- Never place both `Report.csv` and `report.csv` in the same project.
- Never rely on trailing dots or spaces.
- Never use Windows reserved device names.
- Avoid needlessly deep path nesting.
- Use path-building APIs rather than ad-hoc string concatenation.
- Keep **user display names** intact per business requirements; never silently lowercase or rename user data.

These conventions prevent friction moving Linux ↔ Windows/macOS, yet **do not replace testing** on the target filesystem.

## 18. "Case-preserving" vs. "case-sensitive"

Do not confuse two distinct properties:

- **Case-preserving:** the filesystem stores the filename using the casing the user chose, e.g., displaying `Report.csv`.
- **Case-sensitive lookup:** when opening `report.csv`, does the system treat it as a **different** file from `Report.csv`?

A filesystem can be **case-preserving yet case-insensitive** during lookups.

### Example

If a directory contains `Report.csv`:

| Operation | Case-sensitive filesystem | Case-insensitive filesystem |
| --- | --- | --- |
| Open `Report.csv` | Finds exact file | Finds exact file |
| Open `report.csv` | Likely not found | Likely opens same file |
| Create `report.csv` | Creates a second file | Collides with existing file |
| List directory | Shows stored casing | Usually still shows stored casing |

Never infer case-insensitivity or sensitivity simply from Finder/Explorer showing your chosen capitalization: **case preservation** does not prove **case sensitivity**.

## 19. Common operating systems and filesystems

| Typical environment | Common tendency | Must not be treated as an absolute rule |
| --- | --- | --- |
| Linux on ext4 | Case-sensitive by default in most configs | ext4 supports optional casefold features; other mounts differ |
| macOS on typical default APFS | Case-preserving, case-insensitive | Case-sensitive APFS volumes exist |
| Windows on typical NTFS | Case-preserving, case-insensitive in Win32 defaults | Windows/NTFS supports per-directory case sensitivity/lookup flags |
| WSL distro filesystem (ext4/VHDX) | Normally Linux case-sensitive | Distro, mount, and filesystem configs can vary |
| WSL accessing Windows drives via `/mnt/c` | Usually follows Windows/DrvFs behavior | Per-directory case sensitivity and mount options apply |
| SMB/NFS/network shares | Depends on server, filesystem, and protocol/client | Cannot be inferred solely from client OS |
| Container volumes/bind mounts | Depends on underlying filesystem and mount | Linux containers do not guarantee bind mounts are case-sensitive |

### Accurate mental model

**Case sensitivity is a property of a lookup operation within a filesystem/mount/API context**, not a fixed Boolean tied to "Windows" or "Linux."

### Typical CI bug example

A repo holds `src/Config.json` while code opens `src/config.json`. On default Windows/macOS volumes it passes; on Linux ext4 CI it fails with `ENOENT`. Fix the **exact referenced filename** rather than adding silent lowercase/uppercase fallbacks.

## 20. Git and case-only filename bugs

A repository created on a case-sensitive filesystem might contain:

~~~text
src/Config.ts
src/config.ts
~~~

On typical case-insensitive filesystems, the two paths **collide**, breaking checkouts/builds or silently overwriting one file.

### Case-only rename issue

A developer renames `readme.md` to `README.md` in an IDE, yet Git on a case-insensitive host may fail to track the rename as expected depending on index state and `core.ignorecase`.

### Safe handling

- Standardize naming conventions for code/config assets.
- Never allow case-only duplicates in the same repository.
- Verify case-only renames via `git status`/`git diff` on an authorized host with review.
- When renaming, use reviewed `git mv` workflows—sometimes via a temporary intermediate name to bypass filesystem/IDE caching.
- Never tweak `core.ignorecase` expecting it to make the filesystem do the impossible.
- Run builds/tests on a case-sensitive filesystem in CI to catch mismatched references.

### `core.ignorecase` does not change the filesystem

This Git config setting governs how Git detects/tracks filenames—**it does not turn a case-insensitive NTFS volume into a case-sensitive one**, nor does it fix broken casing in source imports.

## 21. Module/import resolution can have its own casing rules

Beyond `open()` and `cat`, language runtimes and build tools resolve paths when importing source modules.

Example import:

~~~javascript
import { settings } from "./Config.js";
~~~

If the actual file is `config.js`, builds on case-sensitive Linux fail even though it worked on Windows.

### Layers to distinguish

- Filesystem lookup.
- Language/toolchain module resolver.
- Package manager and registry naming.
- Path aliases/virtual filesystems.
- Editor, bundler, or compiler caches.
- Generated build artifacts with their own naming rules.

### Rule

Import using the **exact casing** of the actual filename; enforce a consistent naming convention. Never let import resolution depend on a local volume allowing case-insensitive matches.

## 22. Case-insensitive does not mean "lowercase both sides and compare"

In Unicode, case conversion can be subtle:

- Some characters have multiple mappings.
- Lowercasing/uppercasing can change character count depending on language or Unicode rules.
- Locale affects certain case conversions.
- Unicode normalization and case folding are **two separate operations**.
- Filesystem lookups may follow internal tables differing from a runtime's `string.toLowerCase()`.

### Example

Comparing filenames via:

~~~python
left.lower() == right.lower()
~~~

does not guarantee accurately reflecting **filesystem entry identity** on NTFS, APFS, ext4, or SMB. To verify whether two paths point to the same file, inspect OS filesystem identity/handle metadata after opening, accounting for permissions and race conditions.

### Never build security checks on lowercasing

An allowlist that "lowercases user paths and checks a string prefix" is easily bypassed via separators, `..`, symlinks, Unicode tricks, or filesystem-specific rules. Containment and path traversal checks require dedicated OS/API strategies.

## 23. Unicode normalization: identical appearance, different code points

A filename containing accents can be encoded with different Unicode code point sequences. For example, `é` can be represented as:

- **Precomposed:** U+00E9 (LATIN SMALL LETTER E WITH ACUTE).
- **Decomposed:** U+0065 (e) + U+0301 (COMBINING ACUTE ACCENT).

Both strings **render nearly identically** yet have different bytes and code points.

### Why might paths go missing?

- Editors, archive tools, or VCS workflows may create/read filenames under different normalizations.
- One filesystem/API may normalize on storage/lookup; another may keep them distinct.
- macOS filesystems and APIs apply specific Unicode normalization rules depending on filesystem type/version.
- Linux filenames are treated largely as raw byte sequences across many filesystems, so different byte encodings create distinct entries.
- Windows APIs normally accept UTF-16 strings; lookup behavior depends on filesystem, casefolding, and normalization rules.

### Observing in Python (without modifying files)

~~~python
import unicodedata

precomposed = "\u00E9"
decomposed = "e\u0301"

print(precomposed == decomposed)  # False
print(unicodedata.normalize("NFC", decomposed) == precomposed)  # True
~~~

This performs **string comparison**, not proof that the host filesystem stores names as NFC. Distinguish "normalizing text data" from "renaming files on disk."

### Rule

Never silently re-normalize **arbitrary user filenames**. If canonical naming is needed, enforce policy at creation time, detect collisions, and test on target filesystems.

## 24. Locale and case-insensitive matching in shells

Bash globbing and pattern matching can be affected by locale and shell options, while filesystem lookups follow their own rules.

~~~bash
printf '%s\n' *.TXT
~~~

On a case-sensitive filesystem, `*.TXT` normally does not match `report.txt` due to casing, though shell options like `nocaseglob` and locale behavior still matter.

### What is Bash `nocaseglob`?

In Bash, `shopt -s nocaseglob` makes shell globbing match filenames case-insensitively per shell rules. However:

- It does not change filesystem lookup semantics.
- It does not make external programs open filenames case-insensitively.
- It can match more files than intended.
- It is a Bash setting, not a POSIX `sh` feature.
- It can cause side effects if enabled script-wide without restoration.

### Never confuse string comparison with file lookup

~~~bash
[[ "Config" == "config" ]]
~~~

is a Bash string comparison, not a file lookup. PowerShell `-eq` compares strings case-insensitively by default while `-ceq` is case-sensitive; this **does not change how the Windows filesystem resolves files**.

## 25. Symlinks, junctions, and logical/physical paths

Two distinct paths can refer to the same target:

~~~text
/project/current/config.json
/releases/v3/config.json
~~~

If `/project/current` is a symbolic link to `/releases/v3`, both resolve to the same file. On Windows, alongside symbolic links, there are **junctions**, mount points, and reparse points with distinct semantics.

### Logical vs. physical cwd

In Bash:

~~~bash
pwd -L
pwd -P
~~~

- `-L` displays the logical path tracked in `PWD`, potentially keeping symlink segments.
- `-P` resolves the physical cwd path per OS/shell semantics.

Never treat `pwd -P` output as a universal canonical safety guarantee for **other** files you open later.

### Risks

- Symlink targets can change while the program runs.
- Symlinks can point outside an authorized directory.
- Junctions can target different volumes or paths.
- A path string appearing inside a trusted parent may traverse elsewhere on disk.
- Permissions must be evaluated on both intermediate components and targets.

**Never rely on text prefix checks** to verify a real file sits inside a parent directory, especially with symlinks/junctions or untrusted paths.

## 26. Lexical normalization differs from filesystem resolution

A path:

~~~text
/app/data/../config/settings.json
~~~

can be **lexically normalized** to:

~~~text
/app/config/settings.json
~~~

Yet lexical simplification does not always match OS traversal when symlinks exist.

### Conceptual example

If `/app/data` is a symlink to `/mnt/shared`, walking `data/..` on the filesystem may differ from stripping `data/..` lexically depending on the library API and resolution order.

### Two operation families

- **Normalize/join text:** applies lexical rules without touching the filesystem.
- **Resolve/canonicalize:** queries the filesystem to follow symlinks, absolutize paths, and check existing targets depending on API/flags.

### Never assume `realpath`/`Path.resolve()` always behaves identically

Some implementations tolerate nonexistent paths; `strict` modes require existence; symlink loops, permission errors, and races alter outcomes. Verify the exact API, version, and intent.

## 27. Two different path strings don't prove two distinct files

On Unix-like systems, hard links can share an inode within one filesystem. Symlinks or bind mounts can expose the same data at different paths. On Windows, hard links and reparse points can also point multiple names to one file.

### Checking whether two paths refer to the same file

In Python:

~~~python
from pathlib import Path

a = Path("data/report.csv")
b = Path("archive/latest.csv")

try:
    same = a.samefile(b)
    print("same file:", same)
except (OSError, FileNotFoundError) as exc:
    print("Could not compare file identities:", type(exc).__name__)
~~~

`samefile` compares underlying filesystem identity via OS APIs rather than lowercased path strings. It remains subject to access errors and **TOCTOU**: links/objects can change right after the check.

### Why is case normalization insufficient?

On a case-sensitive filesystem, `A.txt` and `a.txt` can be two separate files; lowercasing wrongly treats them as identical. On a case-insensitive filesystem, two differently cased paths can hit the same file. And via symlinks/hard links, totally unrelated strings can point to the same object.

## 28. Path traversal: `..` is meaningful data, not plain text

Suppose an application may only read files inside:

~~~text
/srv/app/public/
~~~

yet receives input `../secrets.txt` and joins it onto the base:

~~~text
/srv/app/public/../secrets.txt
~~~

Without controls, the filesystem resolves outside the permitted directory.

### Variants that complicate checks

- `../` in POSIX paths.
- `..\` in Windows paths.
- Mixed separators and URL encoding layers.
- Absolute paths overriding the base path.
- Symlinks/junctions inside the permitted directory.
- Double URL percent-decoding across layers.
- Unicode, case-insensitive matching, and inconsistent path normalization.
- TOCTOU races between validation and open.

### Do not use broken checks

~~~python
# Never use this check as a security boundary:
if user_path.startswith("/srv/app/public/"):
    open(user_path)
~~~

`startswith` is a raw character prefix check easily bypassed via `/srv/app/public-other`, `..`, symlinks, and normalization quirks.

### One part of the containment problem

Libraries can resolve paths and check relative-to containment, yet facing **untrusted inputs on concurrently mutable filesystems**, you need OS APIs like directory handles/`openat`-family calls, no-symlink-follow policy flags, appropriate sandboxes/chroots/containers, and opening at trusted boundaries. Calling `resolve()` then `open()` is two steps and still leaves a race window.

**Goal:** identify resources by application IDs/APIs whenever possible instead of letting untrusted inputs supply arbitrary filesystem paths.

## 29. Absolute-path override during path joining

Many path libraries define that if a later component **is an absolute path**, it discards preceding components.

In Python POSIX:

~~~python
from pathlib import Path

base = Path("/srv/app/uploads")
print(base / "photo.png")       # /srv/app/uploads/photo.png
print(base / "/etc/passwd")     # /etc/passwd
~~~

In Windows-style path parsing, drive/root components complicate this further.

### Why is this security-relevant?

If a user-supplied `filename` begins with `/` or a Windows drive/UNC prefix, path joining **does not guarantee** the result remains inside `base`.

### Safe upload contract

- Use a server-generated filename/ID instead of trusting user-supplied path strings.
- If accepting a user filename, accept only a sanitized basename under strict naming policies.
- Validate characters, length, and collisions per target filesystem.
- Reject separators and special components (`..`, absolute/drive/UNC forms).
- Enforce containment at the OS boundary and mitigate symlink races if untrusted users can write in the directory.
- Never infer safety merely because a filename was lowercased or URL-decoded.

## 30. `..` and symlinks can subtly change meaning

Lexically, `/a/link/../x` appears to simplify to `/a/x`. Yet if `link` is a symlink to `/b/c`, kernel component resolution and lexical normalization can diverge in certain contexts.

### Working rules

- Pick an API with documented semantics: lexical normalization or filesystem resolution?
- Never strip `../` with a regex and assume the path is safe.
- Never split/rejoin path components without handling roots/drives/UNC.
- For security boundaries, use directory handles/capability-based access or sandboxes.
- Even without untrusted paths, test symlink behavior to avoid reading unintended configs/data.

### Comparing "project directory" and "path on disk"

A script may report a logical cwd containing symlinks, while file opens resolve physically on the filesystem. Never base authorization on shell `PWD`, as it is an environment/shell variable that may not represent the protected resource identity.

## 31. Path separators in URLs, JSON, and regular expressions

One path string may travel through multiple grammars:

~~~text
Windows path: C:\Work\data\file.txt
JSON string:  "C:\\Work\\data\\file.txt"
Regex source:  needs regex-specific escaping
URL path:     /files/report.txt
~~~

### JSON escaping is not filesystem escaping

In JSON, `\` is an escape character, so literal backslashes must be encoded as `\\`. Once parsed by a JSON decoder, the application string receives single `\`. Never add extra backslashes manually on top of a standard JSON serializer.

### URL paths are not filesystem paths

`https://example.invalid/a/b` uses slashes per URL syntax. `file://` URIs carry percent-encoding, authorities, and platform mappings; never strip `file://` and pass URL paths straight into filesystem opens without decoding and validating against security policy.

### Regexes also have metacharacters

A path containing `.`, `[`, `\`, or `?` embedded inside a regex must be regex-escaped for that runtime. Still, **never use regexes just to join or compare filesystem paths** when path libraries provide dedicated APIs.

## 32. Case collisions in cross-platform archive extraction

A ZIP/TAR archive may contain both:

~~~text
docs/Guide.md
docs/guide.md
~~~

On a case-sensitive filesystem, both extract as two files. On a case-insensitive target, they collide or one overwrites the other depending on extractor and options.

### Other hazards

- Path traversal entries such as `../../outside.txt`.
- Absolute path entries.
- Symlinks pointing outside the extraction root.
- Differing filename encodings/normalizations.
- Device files or metadata unsupported by the target OS.
- Windows reserved names.
- Duplicate entries even with identical casing.

### Never extract untrusted archives with naive path joins

Use hardened extractor libraries validating entry names and target containment, blocking symlink/absolute entries. For backups/restores, define explicit collision and invalid-name policies.

### Portability lesson

Portability isn't only "the script executes"; **outputs generated by the script** must also use valid filenames and layouts on target machines.

## 33. Python `pathlib`: use path objects instead of joining separators manually

Python `pathlib` provides `Path` and platform-specific flavors:

~~~python
from pathlib import Path

project = Path.cwd()
config = project / "config" / "app-settings.json"

print(config)
print(config.is_absolute())
print(config.parent)
print(config.name)
print(config.suffix)
~~~

Here `/` is **Python's path composition operator**, not forcing forward slashes on every OS. `Path` instantiates the concrete path flavor of the host OS.

### Parsing Windows paths on Linux

~~~python
from pathlib import PureWindowsPath, PurePosixPath

win = PureWindowsPath(r"C:\Work\app\config.json")
posix = PurePosixPath("/srv/app/config.json")

print(win.drive, win.root, win.name)
print(posix.parent)
~~~

`PureWindowsPath` and `PurePosixPath` perform **lexical parsing and manipulation** for that platform's syntax even on another OS. They **cannot open a Windows `C:` file on Linux**.

### When to use `Path` vs. `PureWindowsPath`?

- `Path`: interact with the **current** OS filesystem (`exists`, `open`, `resolve`) when permitted.
- `PureWindowsPath`: parse/transform Windows paths purely as **data**.
- `PurePosixPath`: parse/transform POSIX paths purely as **data**.
- Never instantiate `Path("C:\\...")` on Linux expecting to access an NTFS drive.

## 34. Python: build stable paths relative to file/module

If `src/main.py` needs `config/app.json` at project root:

~~~python
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PROJECT_ROOT / "config" / "app.json"

with CONFIG_PATH.open("r", encoding="utf-8") as fh:
    content = fh.read()
~~~

This assumes the exact project layout described, that the file exists, and that the caller has read permission.

### Why avoid `Path.cwd()` here?

`cwd` depends on the caller/IDE/CI/process launcher. `__file__` relates to the module file. Pick the base according to the **application contract**; a CLI operating on user workspace files may intentionally use cwd rather than project root.

### `resolve()` and permissions

`resolve()` follows symlinks and constructs absolute paths per runtime rules; if the filesystem mutates concurrently, the result may become stale before use. Never treat `resolve()` alone as sufficient authorization for untrusted file access.

## 35. Python: case sensitivity doesn't reside inside `Path` itself

~~~python
from pathlib import Path

target = Path("data/Report.csv")
print(target.exists())
~~~

`exists()` depends on the **actual filesystem and permissions**, not the Python class alone. `Path` does not make every filesystem case-insensitive.

### Distinguish

- `str(target)`: string representation of the path.
- `target.name`: lexical final component.
- `target.exists()`: filesystem check (subject to errors/races).
- `target.samefile(other)`: compares filesystem identity where supported.
- `target.resolve()`: absolutizes/resolves symlinks per API, not proof of security.

### Check-then-use race

~~~python
if target.exists():
    with target.open("rb") as fh:
        data = fh.read()
~~~

Between `exists` and `open`, the file can be deleted or swapped. Usually it is safer to **attempt opening directly** and catch `FileNotFoundError`, `PermissionError`, or `OSError`, especially under concurrent changes.

## 36. Node.js `node:path` uses the running OS's flavor

Node.js provides `node:path`:

~~~javascript
const path = require("node:path");

const base = process.cwd();
const config = path.join(base, "config", "app.json");

console.log(config);
console.log(path.isAbsolute(config));
console.log(path.basename(config));
~~~

`path.join` joins and normalizes using the active Node runtime's platform flavor—ideal when opening files on **that OS's filesystem**.

### Parsing Windows paths on Linux

~~~javascript
const path = require("node:path");

const win = path.win32.parse("C:\\Work\\app\\config.json");
const posix = path.posix.parse("/srv/app/config.json");

console.log(win.root, win.base);
console.log(posix.dir, posix.base);
~~~

`path.win32` and `path.posix` parse different grammars as data without mounting remote filesystems.

### `path.sep` differs from `path.delimiter`

~~~javascript
console.log(path.sep);       // platform directory separator
console.log(path.delimiter); // platform PATH list delimiter
~~~

On Windows, `path.sep` is `\` and `path.delimiter` is `;`; on POSIX, they are `/` and `:`. These match the distinction in Section 3.

## 37. Node: `resolve`, `join`, and file URLs

In Node:

~~~javascript
const path = require("node:path");

const p1 = path.join("/srv/app", "config", "app.json");
const p2 = path.resolve("/srv/app", "config", "app.json");

console.log(p1, p2);
~~~

These APIs are not identical: `resolve` produces an absolute path using `process.cwd()` if needed and evaluates segments right-to-left per platform rules; `join` concatenates and normalizes segments per its rules.

### Never treat URL `.pathname` directly as a filesystem path

In ESM, module location is `import.meta.url` (a file URL) with percent-encoding and URL rules. Node offers `fileURLToPath` to convert file URLs to platform filesystem paths:

~~~javascript
import { fileURLToPath } from "node:url";
import { dirname } from "node:path";

const filePath = fileURLToPath(import.meta.url);
const moduleDir = dirname(filePath);
~~~

On Windows, `fileURLToPath` handles drive letters, UNC paths, and percent-encoded characters properly, unlike manually grabbing `new URL(import.meta.url).pathname`.

### Reminders

- `process.cwd()` is the process working directory.
- `__dirname` exists in CommonJS modules, not automatically in Node ESM.
- `path.join`/`path.resolve` do not verify file existence.
- `path.win32` parses Windows paths without turning a Linux process into Windows.
- Convert file URLs via URL-to-path APIs rather than manually stripping prefixes or decoding.

## 38. Bash: `realpath`, `readlink`, and portability levels

Many Linux systems have `realpath` and `readlink -f` to resolve paths, yet **flags and availability vary** across GNU, macOS, and BSD.

~~~bash
realpath -- ./config/app.json
readlink -f -- ./config/app.json
~~~

This illustrates implementations supporting these options. Never assume every `realpath` accepts `--` or handles nonexistent targets identically.

### When writing cross-OS shell scripts

- Explicitly identify target OS and shell: POSIX `sh`, which Bash version, GNU/Linux or macOS?
- If exact symlink resolution is needed, use a documented path library instead of ad-hoc `cd`/`pwd`/`readlink` chains.
- If only lexical paths are needed, do not hit the filesystem to "canonicalize" unnecessarily.
- `pwd -P` shows physical cwd, not arbitrary input file paths.
- Never treat `realpath` alone as sufficient authorization against untrusted paths and TOCTOU.

## 39. PATH command lookup differs from input file lookup

~~~bash
mytool --version       # shell normally searches PATH/command resolution
./mytool --version     # command with slash: uses explicit path
~~~

### Independent layers

- A command name may collide with a Bash alias, function, or builtin.
- `PATH` is the directory search list; Windows CMD also uses `PATHEXT` rules.
- POSIX execute bits, shebang interpreters, or `noexec` mounts can block execution even if the file exists.
- Input files like `./config.json` are resolved by the application relative to cwd, not searched via `PATH`.
- A script working locally via profile-configured tools does not prove CI/services have the same environment.

### Read-only checks

~~~bash
command -v mytool
type -a mytool
~~~

In PowerShell:

~~~powershell
Get-Command mytool -All -ErrorAction SilentlyContinue
~~~

Never treat `which` as conclusive across all shell aliases and functions.

## 40. PowerShell string casing differs from filesystem casing

~~~powershell
'Report' -eq 'report'   # usually True: default case-insensitive
'Report' -ceq 'report'  # False: explicitly case-sensitive
~~~

These are **string comparisons**. Their result does not prove `Report.txt` and `report.txt` are the same file on the active filesystem.

PowerShell `Get-Item -LiteralPath` operates within a provider context; `Env:`, registry providers, and the filesystem have different lookup semantics. String equality never establishes resource identity.

## 41. WSL: two path systems inside one workflow

In a WSL Linux shell you encounter:

~~~text
/home/dev/project/config.json       Linux filesystem path
/mnt/c/Users/dev/project/file.txt  Windows drive mount
C:\Users\dev\project\file.txt     Windows syntax, not natively a Linux path
~~~

`/home/dev` normally lives on a case-sensitive Linux filesystem; `/mnt/c` normally goes through NTFS/DrvFs subject to Windows directory/mount case-sensitivity settings. One Bash process can encounter **two different lookup behaviors**.

### Conversion tool

WSL provides `wslpath` in supporting setups:

~~~bash
wslpath -w /home/dev/project
wslpath -u 'C:\Users\dev'
~~~

Paths are illustrative. Never blindly swap `C:\` for `/mnt/c/` across every WSL setup: custom mounts, UNC shares, and volume mappings can differ.

### Application boundary

When WSL Bash invokes a Windows executable, APIs and path mappings shift across the WSL ↔ Win32 boundary. Identify **which process actually performs file I/O** before selecting path syntax.

## 42. Container bind mounts: host path vs. container path

A Windows host has a repository at:

~~~text
C:\Users\dev\project
~~~

yet a Linux container mounts it at:

~~~text
/workspace
~~~

An application **inside the container** opens `/workspace/config/app.json`, not `C:\Users\dev\project\config\app.json`.

~~~mermaid
flowchart LR
    A["Host path C:\\Users\\dev\\project"] -->|"Bind mount mapping"| B["Container path /workspace"]
    B --> C["Linux app opens /workspace/config/app.json"]
~~~

### Common pitfalls

- Host path is right, yet target container mount path is wrong.
- Build context/`WORKDIR` differs from runtime cwd.
- Windows/macOS bind mounts inherit host filesystem case semantics.
- Container Linux image has case-only filenames that a host checkout rejects.
- Host path contains spaces while volume mount quoting breaks.
- Container user/permissions lack read access to the mount.

**Diagnostics:** verify both mount endpoints and which process opens the file. Never feed host paths to an app living inside the container namespace; never run privileged just to bypass a path-mapping bug.

## 43. CI matrix checking cross-platform paths

Illustrative GitHub Actions workflow:

~~~yaml
name: Portable path checks
on: [push, pull_request]

jobs:
  paths:
    strategy:
      matrix:
        os: [ubuntu-latest, macos-latest, windows-latest]
    runs-on: ${{ matrix.os }}
    steps:
      - uses: actions/checkout@v4
      - name: Check example path
        shell: pwsh
        run: |
          python -c 'import os; from pathlib import Path; print("separator:", os.sep); print("file exists:", Path("config/app-settings.json").exists())'
~~~

When applying, verify Python/shell availability on the runner, pin actions/runtimes per security policy, and check actual repository layout.

### Why doesn't a matrix prove every filesystem?

- Windows directories can enable per-directory case-sensitive lookup.
- macOS volumes can be formatted case-sensitive.
- WSL/containers/network shares can differ from the runner host.
- Checkout itself can fail if a repo holds case-only colliding names.
- A path existing on the runner does not guarantee a containerized app sees the same namespace.

## 44. Test path-building rather than simple text comparisons

| Test | Input | What to prove |
| --- | --- | --- |
| Normal | `config/app.json` | Resolves cleanly under base |
| Dot components | `./config/app.json` | Normalizes intentionally |
| Parent traversal | `../secret.txt` | Rejected if untrusted |
| Absolute override | `/etc/passwd` or `C:\Temp\x` | Cannot escape base |
| Spaces | `Quarter 1.csv` | Not split by shell |
| Wildcard literal | `report[final].txt` | Not glob-expanded |
| Unicode | NFC/NFD variants | Matches target rule/behavior |
| Case mismatch | `Config.json` vs. `config.json` | Fails/matches per tested filesystem |
| Windows reserved | `CON.txt` | Complies with naming policy |
| Symlink | `data/link/other` | Containment respects OS boundaries |
| UNC | `\\server\share\file` | Parses right Windows flavor |

When testing paths on the active OS, exercise real filesystem calls and error handling; when testing **Windows path strings on Linux**, use pure parsers rather than pretending you accessed NTFS.

## 45. Scenario A: wrong import casing in Linux CI

Passes locally on Windows:

~~~javascript
import { settings } from "./Components/Config.js";
~~~

while the tracked file is:

~~~text
components/config.js
~~~

Linux CI fails with module not found.

**Primary cause:** case-sensitive filesystem and module resolver reject the mismatched path. Fix the reference to match the real filename rather than changing PATH or enabling global case-insensitive hacks.

**Lesson:** building on a case-sensitive runner is an essential check; if a repo has case-only duplicates, checkouts on case-insensitive hosts can fail before tests even run.

## 46. Scenario B: Git misses a case-only rename

A developer renames `readme.md` to `README.md`, yet `git status` fails to show the rename as expected on a case-insensitive machine.

**Check:** inspect Git index/worktree real names, staged changes, and rename detection. Use reviewed `git mv` (potentially via an intermediate name) so the index updates properly. Verify the final commit in case-sensitive CI.

**Do not:** toggle `core.ignorecase` expecting the filesystem to store case-only duplicates or all collaborators to check out cleanly.

## 47. Scenario C: paths with spaces and wildcards

Bash script:

~~~bash
file="./reports/Quarter 1 [draft].csv"
cat $file
~~~

splits `$file` into multiple arguments and glob-expands the bracket expression.

**Fix:**

~~~bash
cat -- "$file"
~~~

In PowerShell, when names include `[`/`]` and cmdlets support it, pass `-LiteralPath`. Never force users to rename valid files just to hide quoting bugs.

## 48. Scenario D: Windows drive-relative paths

A config reads:

~~~text
C:reports\out.csv
~~~

while the author meant:

~~~text
C:\reports\out.csv
~~~

The first path is **drive-relative** to drive C's current directory in Win32 contexts. Results can shift depending on process/launcher.

**Fix:** when an absolute path is intended, specify drive + root explicitly or join onto a defined base. Never validate absolute paths with a regex checking only `C:`.

## 49. Scenario E: WSL reading files across mounts

A WSL Bash script opens:

~~~text
/mnt/c/Repo/Data/report.csv
~~~

while the file on Windows is `Report.csv`. On a case-insensitive mount it may succeed; on a WSL Linux ext4 path it can fail.

**Never conclude "Bash is always case-sensitive" or "Windows is always case-insensitive."** Inspect the filesystem/DrvFs mount and per-directory case sensitivity; fix the code to use exact casing.

## 50. Scenario F: same path string, containerized app

CI passes a host path:

~~~text
C:\Users\dev\repo\config.json
~~~

to a Linux process inside a container that only mounts `/workspace/config.json`.

**Cause:** differing path namespaces. It is not a permissions error just because the host file exists.

**Fix:** pass the **in-container** path, verify mount mappings and process cwd. When paths come from app configs, parameterize configs per target environment rather than hard-coding laptop paths.

## 51. Practice exercises with answers

These exercises require analysis or **read-only** commands on sample inputs, without changing filesystem permissions, bulk renaming, altering Git config, or running commands on unauthorized hosts. Pick the right shell/OS for each example; never generalize one volume's behavior to all volumes.

### Exercise 1 — Two types of separators

**Question:** What do `/` and `:` represent in Unix `PATH=/usr/local/bin:/usr/bin`?

**Answer:** `/` separates **components within a directory path**; `:` separates **entries in `PATH`**. Never mix them.

### Exercise 2 — Windows PATH

**Question:** Why can't Windows `PATH=C:\Tools;C:\Windows` be split on `:`?

**Answer:** `;` delimits entries in standard Windows `PATH`, while `:` belongs inside drive prefixes like `C:`.

### Exercise 3 — POSIX absolute paths

**Question:** How do `/srv/app/config.json` and `./config.json` differ?

**Answer:** The first is absolute from the POSIX root; the second is relative to the process's cwd.

### Exercise 4 — `C:foo`

**Question:** On Windows, is `C:foo` synonymous with `C:\foo`?

**Answer:** No. `C:foo` is drive-relative; `C:\foo` is drive-root absolute.

### Exercise 5 — Root without a drive

**Question:** What does `\reports\file.txt` mean in a Win32 context?

**Answer:** A path rooted on the **current drive** in supporting APIs; it specifies neither drive C nor D.

### Exercise 6 — UNC

**Prompt:** Give a UNC example showing server, share, and filename.

**Answer:** `\\fileserver\reports\annual.csv`. It differs from POSIX `/fileserver/reports/annual.csv` unless a matching network mount exists.

### Exercise 7 — Windows forward slashes

**Question:** Is `C:/Data/file.txt` always invalid on Windows?

**Answer:** No. Many Win32 APIs accept forward slashes in certain contexts, yet it isn't portable across all native tools/extended paths; CMD treats `/` as option syntax.

### Exercise 8 — Backslashes in Bash

**Scenario:** `C:\Work\demo` is typed unquoted in Bash. Are backslashes preserved as a Windows path?

**Answer:** Not guaranteed. Bash interprets backslashes as escapes. Preserve it as literal data with single quotes `'C:\Work\demo'`; the consumer still needs to understand Windows syntax.

### Exercise 9 — PowerShell literal paths

**Prompt:** Test whether a file literally named `report[final].txt` exists in PowerShell.

**Answer:**

~~~powershell
Test-Path -LiteralPath '.\report[final].txt'
~~~

`-LiteralPath` prevents the cmdlet provider from interpreting brackets as wildcards.

### Exercise 10 — Bash path with spaces

**Prompt:** Read `$file` holding `./Quarter 1.csv` without splitting arguments.

**Answer:**

~~~bash
cat -- "$file"
~~~

`--` only works on utilities supporting it; double quotes are what preserve one argument.

### Exercise 11 — CMD path with spaces

**Prompt:** Read `C:\My Reports\monthly.txt` in CMD.

**Answer:**

~~~bat
type "C:\My Reports\monthly.txt"
~~~

### Exercise 12 — Globs vs. literals

**Question:** How does `printf '%s\n' *.txt` differ from `pattern='*.txt'; printf '%s\n' "$pattern"`?

**Answer:** The first can glob-expand to matching filenames; the second prints the literal string `*.txt`.

### Exercise 13 — Filenames with newlines

**Question:** Does `find . -type f | while read line` handle all POSIX filenames safely?

**Answer:** No. A filename containing a newline breaks line-based protocols. Use a filesystem API or NUL-delimited `find -print0` with a compatible reader.

### Exercise 14 — Case-preserving

**Question:** If a filesystem displays `Report.csv` with the exact capitalization saved, does that prove it is case-sensitive?

**Answer:** No. It can be case-preserving yet case-insensitive during lookups.

### Exercise 15 — ext4 and APFS

**Question:** Why can `config.json` open as `Config.json` on one machine yet fail on another?

**Answer:** Filesystem/mount lookups differ in case sensitivity. ext4/Linux is normally case-sensitive; APFS/macOS defaults to case-insensitive in many setups yet supports case-sensitive volumes.

### Exercise 16 — NTFS casing

**Question:** Is it accurate to say "Windows NTFS is always case-insensitive"?

**Answer:** No. Windows/NTFS is normally case-insensitive by default in many Win32 contexts, yet supports case-sensitive directories and lookups depending on configuration.

### Exercise 17 — Git case collisions

**Scenario:** A repo contains both `Config.ts` and `config.ts`. What is the cross-platform risk?

**Answer:** Checkouts/builds on case-insensitive volumes collide. Fix repository naming conventions; never rely on `core.ignorecase` to make a filesystem case-sensitive.

### Exercise 18 — Git case-only renames

**Question:** `readme.md` → `README.md` isn't picked up properly by Git on one host. What should you do?

**Answer:** Inspect index/worktree/`git status`, use a reviewed rename workflow (potentially via an intermediate name), then verify commits and checkouts on case-sensitive CI.

### Exercise 19 — Import case mismatches

**Scenario:** File is `components/button.js`, code imports `Components/Button.js`, and Linux CI fails.

**Answer:** Update the import path to **match the exact casing of the tracked file**. Never enable case-insensitive globs to mask module resolution bugs.

### Exercise 20 — String comparisons

**Question:** In PowerShell, `'A' -eq 'a'` is true; can you conclude files `A` and `a` are identical?

**Answer:** No. Default case-insensitive string operators prove nothing about filesystem identity; `-ceq` only changes string comparison.

### Exercise 21 — Identical-looking Unicode

**Question:** Do `é` (U+00E9) and `e` + U+0301 have the same code point sequence?

**Answer:** No. They render alike yet have different representations. Normalization makes text strings equivalent; never infer filesystem storage rules solely from string normalization.

### Exercise 22 — Normalizing does not rename

**Question:** Does `unicodedata.normalize("NFC", path)` rename the file on disk?

**Answer:** No. It only transforms a string in memory. Renaming and collision resolution are separate filesystem operations.

### Exercise 23 — Bash `nocaseglob`

**Question:** Does enabling `nocaseglob` turn ext4 case-insensitive?

**Answer:** No. It only changes Bash glob matching, not filesystem lookups performed by external programs.

### Exercise 24 — Symlinks

**Scenario:** `/app/current` symlinks to `/releases/v2`. Can two differently spelled paths point to the same file?

**Answer:** Yes. Symlinks, hard links, and bind mounts create multiple paths to one object; string comparison does not prove identity.

### Exercise 25 — Logical/physical cwd

**Prompt:** In Bash, inspect logical and physical cwd.

**Answer:**

~~~bash
pwd -L
pwd -P
~~~

Never treat either as authorization across other files.

### Exercise 26 — Python `Path.samefile`

**Prompt:** Check in Python whether two paths refer to the same file.

**Answer:**

~~~python
from pathlib import Path
print(Path("a.txt").samefile(Path("b.txt")))
~~~

Can raise `OSError` if inaccessible, and is not immune to TOCTOU.

### Exercise 27 — Traversal

**Scenario:** An app joins `base=/srv/app/public` with user input `../secret.txt`. Is that safe?

**Answer:** No. Resource restrictions, validation, and OS-level containment are required for untrusted paths.

### Exercise 28 — Absolute overrides

**Question:** In Python POSIX, is `Path("/srv/app") / "/etc/passwd"` inside `/srv/app`?

**Answer:** No. An absolute right-hand segment replaces the base.

### Exercise 29 — Prefix security

**Question:** Is `user_path.startswith("/srv/app/public")` enough to block path traversal?

**Answer:** No. `/srv/app/public-other`, `..`, symlinks/junctions, and races can bypass it.

### Exercise 30 — Archive collisions

**Scenario:** A ZIP holds `Guide.md` and `guide.md`. Why can extracting on Windows/macOS fail?

**Answer:** Case-insensitive targets collide; extractors must also block absolute/traversal/symlink entries and handle reserved names.

### Exercise 31 — Python `PureWindowsPath`

**Prompt:** Parse a Windows path on Linux without touching the filesystem.

**Answer:**

~~~python
from pathlib import PureWindowsPath
p = PureWindowsPath(r"C:\Work\demo\file.txt")
print(p.drive, p.root, p.name)
~~~

This is purely lexical parsing; Linux still lacks drive `C:`.

### Exercise 32 — Python `Path`

**Prompt:** Build a config path relative to cwd on the active OS.

**Answer:**

~~~python
from pathlib import Path
config = Path.cwd() / "config" / "app.json"
~~~

CWD must be a documented base for the app, not assumed to be the script's directory.

### Exercise 33 — Python `__file__`

**Question:** Why can reading `./config.json` in a Python script fail when launched from an IDE/CI?

**Answer:** `./` resolves against cwd, not always the script directory. Use `Path(__file__).resolve().parent` when resources ship next to code, accounting for symlink/packaging semantics.

### Exercise 34 — Node `path.sep`

**Question:** How does `path.sep` differ from `path.delimiter`?

**Answer:** `sep` is the OS directory separator; `delimiter` is the PATH-list separator. On Windows typically `\` and `;`; on POSIX `/` and `:`.

### Exercise 35 — Node Windows parsing

**Prompt:** Parse `C:\Work\app.json` inside Node running on Linux.

**Answer:**

~~~javascript
const path = require("node:path");
console.log(path.win32.parse("C:\\Work\\app.json"));
~~~

Does not mean a Linux Node process can read Windows host paths.

### Exercise 36 — File URLs

**Question:** Why shouldn't Node ESM use `new URL(import.meta.url).pathname` directly as a Windows filesystem path?

**Answer:** File URLs have percent-encoding, drive, and UNC semantics. Use `fileURLToPath(import.meta.url)` to convert properly.

### Exercise 37 — WSL mounts

**Question:** Do `/home/dev/A.txt` and `/mnt/c/Repo/A.txt` in WSL Bash follow identical casing rules?

**Answer:** No. Linux filesystems and DrvFs/NTFS mounts can have different settings, including per-directory case sensitivity.

### Exercise 38 — Container paths

**Scenario:** Windows host path `C:\Repo\config.json` is passed to a Linux container where it is mounted at `/workspace/config.json`.

**Answer:** The containerized app must use `/workspace/config.json`. Verify mount mappings and cwd; never mix host and guest namespaces.

### Exercise 39 — Command vs. input paths

**Question:** Do `mytool` command not found and `mytool --config ./missing.json` reporting a missing file have the same `PATH` fix?

**Answer:** No. The first is command lookup; the second is application-resolved input path lookup.

### Exercise 40 — Minimum diagnostics

**Prompt:** Name at least six facts to check before blaming a "file not found" error on casing.

**Answer:** You need OS, shell, exact path string/encoding, cwd, absolute base, filesystem/mount casing rules, symlinks/permissions, launcher/container namespace, whether the file exists/was checked out, and exact error/exit status. Never guess from a single message.

## 52. Portable path design checklist

- [ ] I distinguish filesystem paths, URLs, shell command names, and resource identifiers.
- [ ] I recognize shell parsers, path APIs, and filesystems as three distinct layers.
- [ ] I know `/` or `\` separates path components, distinct from PATH-list delimiters.
- [ ] I join PATH with `:` on POSIX and `;` on Windows where applicable.
- [ ] I distinguish absolute, relative, rooted, and drive-relative paths.
- [ ] I never treat `C:foo` as equivalent to `C:\foo`.
- [ ] I know `\foo` on Windows can be rooted on the current drive.
- [ ] I recognize UNC `\\server\share\path` and do not assume it maps to a POSIX mount automatically.
- [ ] I never prepend `\\?\` indiscriminately to cure path errors.
- [ ] I never assume `C:/...` is handled identically by every Windows CLI/API.
- [ ] I know process cwd does not automatically equal script directory.
- [ ] I distinguish home directory, project root, and current working directory.
- [ ] I establish an explicit base path for applications and test from other cwds.
- [ ] I quote `"$path"` in Bash when a path is an argument.
- [ ] I distinguish Bash backslash escaping from Windows backslash separators.
- [ ] I never mix CMD `%VAR%` syntax into Bash/PowerShell.
- [ ] I use PowerShell `-LiteralPath` when filenames contain wildcard characters.
- [ ] I distinguish literal filenames from glob/regex patterns.
- [ ] I never parse `ls`/`find` output line-by-line when filenames can contain newlines.
- [ ] I use filename APIs or NUL-delimited protocols when needed.
- [ ] I know Win32 restricts specific characters and reserved device names.
- [ ] I avoid `CON`, `NUL`, `AUX`, `COM1`, and other reserved names in assets.
- [ ] I never create cross-platform paths with trailing spaces or dots.
- [ ] I understand case-preserving differs from case-sensitive lookup.
- [ ] I never equate case sensitivity with an OS name.
- [ ] I know ext4, NTFS, APFS, WSL/DrvFs, and network shares can behave differently.
- [ ] I maintain exact casing for imports and file references in repositories.
- [ ] I avoid two filenames differing only by case in portable projects.
- [ ] I check Git index/worktree when performing case-only renames.
- [ ] I never rely on `core.ignorecase` to alter filesystem semantics.
- [ ] I distinguish Unicode normalization from case folding.
- [ ] I never silently lowercase all user file paths without an explicit naming policy.
- [ ] I know symlinks, junctions, and hard links can alias multiple paths to one file.
- [ ] I distinguish lexical normalization from filesystem resolution.
- [ ] I never use lowercased string comparison to infer filesystem identity.
- [ ] I use `Path.samefile`/file-identity APIs when checking object identity.
- [ ] I understand TOCTOU between validation/resolution and opening.
- [ ] I never use `startswith(base)` as a security boundary for untrusted paths.
- [ ] I recognize `..`, absolute overrides, symlinks, and archive traversal risks.
- [ ] I design file access using directory/handle containment compliant with policy.
- [ ] I choose Python `Path` for the current OS filesystem and `PureWindowsPath` for parsing Windows syntax as data.
- [ ] I never use Python `Path("C:\\...")` on Linux expecting to open a Windows drive.
- [ ] I know Python `resolve()` neither grants permissions nor guarantees containment alone.
- [ ] I distinguish Node `path.sep` and `path.delimiter`.
- [ ] I know `path.win32`/`path.posix` parse grammar without mounting filesystems.
- [ ] I convert Node ESM file URLs via `fileURLToPath` when needing filesystem paths.
- [ ] I check `realpath`/`readlink` flags before relying on them across GNU/macOS/BSD.
- [ ] I distinguish PATH command lookup from input file resolution.
- [ ] I never treat `which` as an exhaustive check for aliases/functions/builtins.
- [ ] I understand WSL Linux filesystems and Windows mounts can enforce different case rules.
- [ ] I never rewrite all `C:\...` into `/mnt/c/...` without checking mounts.
- [ ] I separate host paths from container mount target paths.
- [ ] I never tweak container/CI PATH to work around wrong resource paths.
- [ ] I verify Git checkouts and imports on a case-sensitive CI runner.
- [ ] I maintain a Linux/macOS/Windows matrix when the project targets multiple OSes.
- [ ] I recognize one OS runner does not represent every filesystem/mount.
- [ ] I test spaces, wildcards, Unicode, casing, reserved names, and UNC paths.
- [ ] I inspect exact paths, cwd, filesystem, and operation errors before making changes.
- [ ] I never tweak permissions, rename data, or alter Git config by guesswork.
- [ ] I can explain why the same path string can mean different things across two OSes.

## 53. Takeaways

**A path is not just a string with slashes.** Separate shell syntax, path API semantics, and filesystem lookup rules. Unix-like systems typically use `/` for directory separators and `:` for PATH lists; Windows typically uses `\` for path components, `;` for PATH entries, and includes drive prefixes, drive-relative paths, UNC paths, and special namespaces. Forward slashes work in many Windows APIs yet are not universally interchangeable across all commands or path types. CWD, script directory, home, and project root are separate bases.

**Case-sensitivity rules belong to the filesystem/mount/API context.** ext4/Linux is typically case-sensitive; NTFS/Windows is usually case-preserving yet case-insensitive in default Win32 contexts; APFS/macOS is often formatted case-insensitive though case-sensitive volumes exist; WSL, SMB, bind mounts, and per-directory Windows flags can vary. Two names differing only in case may be distinct files or a collision depending on location. Never use lowercasing to determine file identity or patch Git import mismatches.

**Special characters concern both shells and filesystems.** Bash backslashes and quoting, PowerShell `-LiteralPath`, CMD percent expansion, globbing, spaces, newlines, and Unicode normalization can all corrupt data before the OS opens a file. Pass paths as quoted arguments or via structured APIs; never parse filenames from line-oriented `ls` output when arbitrary names must be supported. Never strip or alter users' original filenames just to dodge bugs in your scripts.

**Path composition and path identity are two separate tasks.** `pathlib.Path`, `PureWindowsPath`, Node `path.join`, `path.win32`, and `fileURLToPath` interpret platform path grammars correctly. Lexical normalization differs from filesystem resolution; symlinks, junctions, and hard links let multiple paths point to one object. For untrusted inputs, path traversal, absolute overrides, and TOCTOU mean prefix string checks cannot protect directory roots; apply proper resource-access policies and OS-level containment.

**Portability comes from clear contracts and testing on real targets.** Pick an intentional base path, use path-building APIs, enforce consistent repository casing, avoid Windows reserved names and case-only duplicates, keep host/container/WSL namespaces clear, and test across Linux/macOS/Windows when required. On "file not found," inspect **exact path bytes/Unicode, cwd, OS/shell, mount/filesystem, symlinks, permissions, and command vs. file lookup** before changing code. That is the foundation of testable shell automation free from accidental reliance on a developer's machine.
