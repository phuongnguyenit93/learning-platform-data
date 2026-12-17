# Differences between GNU and BSD tools

You write a Bash script on Ubuntu:

```bash
sed -i 's/debug=false/debug=true/' settings.conf
stat -c '%s' settings.conf
date -d 'tomorrow' '+%Y-%m-%d'
```

All three commands work on a system with **GNU sed and GNU coreutils**. Yet when a colleague runs them on macOS, the script errors on `-i` usage, rejects `stat -c`, and refuses `date -d`. The root cause is not really Bash or the config file: **identically named utilities have GNU/BSD implementations with different option sets**.

In the **Portability** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson helps you build predictable scripts across Linux, macOS, FreeBSD, Windows via WSL, and CI. It brings together shell syntax, paths, quoting, environment variables, `PATH`, stdin/stdout/stderr streams, pipelines, and exit codes. When using PowerShell on Windows, remember that commands sharing Unix names may be **cmdlets or aliases**, not GNU/BSD executables.

**After this lesson, you can:**

- Distinguish **GNU userland**, **BSD userland**, **POSIX utilities**, shells, and operating systems.
- Identify when a script depends on an **implementation extension** rather than a standard feature.
- Recognize differences across `sed`, `grep`, `find`, `stat`, `date`, `readlink`, `sort`, `xargs`, `tar`, and other common utilities.
- Use the **portable subset** when sensible, or probe capabilities and declare GNU/BSD dependencies explicitly.
- Handle filenames with spaces, newlines, leading dashes, encoding, locale, and exit codes safely.
- Design a **test matrix** to verify scripts on target systems rather than relying on OS names alone.

> File-modifying examples are intended strictly for **test files you own**. Never copy `sed -i`, `rm`, `find -exec`, or overwriting commands onto production data before reading and controlling side effects.

## 1. GNU and BSD are not two names for Bash

**GNU** is a project developing numerous utilities and libraries, including GNU coreutils, GNU sed, GNU grep, and GNU findutils. **BSD** is a family of operating systems and open-source ecosystems with its own utility implementations such as `sed`, `grep`, `find`, `stat`, and `date`. macOS includes many BSD-derived tools, though **not every preinstalled command on macOS is BSD**.

Linux systems commonly use GNU utilities, though not necessarily: minimal containers may use BusyBox; other Linux setups may install toybox or alternative implementations. A macOS machine may also install **GNU coreutils** alongside system utilities. The same command name `sed` or `date` can point to a different executable whenever `PATH` changes.

**Bash is the shell**, whereas `sed`/`find`/`date` are typically external programs. Installing a newer Bash does not turn BSD `sed` into GNU `sed`.

## 2. POSIX is a minimum contract, not the name of a utility suite

POSIX specifies a standardized interface and behavior for a set of shells and utilities. When a feature is mandated by POSIX, it has a better chance of working across compliant systems. **GNU and BSD frequently add options beyond the standard.**

A useful mental model:

| Level | Examples | Portability |
| --- | --- | --- |
| Utility semantics in applicable standard | `grep -E`, `sort -n` | Generally good on systems supporting that standard |
| Common GNU/BSD extension | `find -print0` and `xargs -0` | Very useful, though absent from older POSIX editions |
| Implementation-specific extension | GNU `find -printf` | Must verify the specific program |
| Shell-specific syntax | Bash arrays, `[[ ... ]]` | Not POSIX `sh` |
| OS-specific API | Linux `/proc`, Windows PowerShell cmdlets | Requires platform branching |

POSIX editions and tools add features over time. Therefore, **never declare a flag "POSIX" merely because you saw it on both Linux and macOS**; verify the standard edition or inspect the target system's documentation.

## 3. Operating system name is insufficient to identify implementations

```mermaid
flowchart TD
    A["Script calls sed / find / date"] --> B["Shell looks up name via PATH"]
    B --> C{"Actual executable?"}
    C --> D["GNU implementation"]
    C --> E["BSD implementation"]
    C --> F["BusyBox / Toybox / other"]
    D --> G["Options, output, exit status"]
    E --> G
    F --> G
    G --> H["Script result"]
```

Even on one Linux host, `find` might be GNU findutils while `awk` is mawk, `sh` is dash, and `sed` inside a container is BusyBox. On macOS, `gsed` or `gdate` may be user-installed.

**What decides behavior is the program actually resolved by the shell at runtime.** Saying "this machine is macOS so `date` must be BSD" is a weak prediction if the environment customizes `PATH`.

## 4. Inspect the running executable before guessing syntax

In Bash:

```bash
type -a sed
type -a grep
type -a find
command -v date
```

`type -a` is a Bash utility/builtin showing all matching names, aliases, functions, or executables. `command -v` is a more portable lookup command, though **its output can be a builtin/function/alias**, not always an absolute path.

In PowerShell:

```powershell
Get-Command sed, grep, find, date -All -ErrorAction SilentlyContinue |
    Select-Object Name, CommandType, Source
```

Windows PowerShell may define aliases/cmdlets sharing Unix command names, while `sed.exe` if present is a native executable. Inspect **CommandType** and **Source** instead of guessing from the name.

If a script must invoke a specific installed GNU implementation, use a trusted path or distinct name such as `gsed` once verified, rather than silently replacing every `sed` on the machine-wide `PATH`.

## 5. `--version` is a GNU hint, not a universal standard check

Some GNU utilities support:

```bash
sed --version
sort --version
date --version
```

However, those flags **are not required interfaces for BSD/POSIX utilities**. A BSD command may report an illegal option; a wrapper might handle `--version` differently from GNU.

Some systems use `-V`, `-v`, or `--help` with inconsistent meanings. **Never run a chain of probes and parse version text with ad-hoc guesses** in sensitive workflows.

When deciding whether to use a feature, **test the exact capability against dummy data in a temporary environment** and inspect both exit code and output. When compatibility branches grow complex, document dependencies explicitly—e.g., "requires GNU sed ≥ tested version"—so failing early yields a clear message.

## 6. Comparing GNU and BSD: map of common pitfalls

| Utility | Extension / difference | Typical outcome |
| --- | --- | --- |
| `sed` | `-i` with/without backup suffix | Test file isn't edited; parser reports missing argument |
| `grep` | `-P`, GNU-only flags in some versions | Illegal option or wrong regex matching |
| `find` | `-printf`, `-maxdepth`/`-mindepth` | Unsupported predicate error |
| `stat` | GNU `-c FORMAT` vs. BSD `-f FORMAT` | Option error or wrong output |
| `date` | GNU `-d` vs. BSD options | Fails to parse dates as intended |
| `readlink` | `-f` canonicalization | Option absent on some BSD/macOS versions |
| `sort` | `-V`/`-h` and locale behavior | Incompatible ordering |
| `xargs` | `-r`, empty-input handling | May run command even on empty input |
| `tar` | GNU tar vs. bsdtar/libarchive extensions | Different flags/formats/extraction |
| `ls` | GNU `--color` vs. BSD `-G` | Option error or missing colors |
| `sha256sum` | Different command name on GNU vs. BSD/macOS | `command not found` |

These are **common difference patterns**, not a promise that every BSD release shares identical features. **Verify the exact target implementation and version** before relying on an extension in shared scripts.

## 7. Choosing a design strategy: portable subset or explicit dependency?

Both approaches are valid:

1. **Portable subset**: use common standard syntax, e.g., replacing `find -printf` with `find -exec ...` when it fits the need.
2. **Explicit dependency**: deliberately require GNU `sed` or GNU `date` in the environment and check for them at startup.

Neither is universally superior. For small scripts running on unmanaged macOS/Linux machines, the portable subset usually fits best. For fully controlled CI/container images, using GNU extensions **with pinned dependencies** can be clearer and simpler.

Avoid the third approach: **guessing the OS and swapping flags by intuition** without testing output or capabilities. That is a common reason scripts work on a laptop and break in CI.

## 8. `sed -i`: the most prominent difference

A common GNU sed example:

```bash
# Use only on test files, never run on critical configs:
sed -i 's/old/new/g' ./example.txt
```

In GNU sed, `-i` takes an **optional backup suffix** attached directly to the option. BSD sed on macOS normally **requires a suffix argument** after `-i`, even when the suffix is an empty string.

| Syntax | Common GNU sed | Common macOS BSD sed |
| --- | --- | --- |
| `sed -i 's/a/b/' file` | Edits in place without backup | Usually fails to work as intended |
| `sed -i '' 's/a/b/' file` | May treat `''` as another filename and error | Edits without backup |
| `sed -i.bak 's/a/b/' file` | Edits and creates `.bak` file | Usually also supported |
| `sed 's/a/b/' file > output` | Reads input, writes stdout | Reads input, writes stdout |

**Check the real version and test on dummy files** before relying on any cell. `-i` is not part of classic portable POSIX sed, and behavior with symlinks, hard links, file metadata, or write errors can vary.

## 9. `sed -i.bak`: a useful intersection, not exempt from testing

A pattern supported by many GNU and BSD sed builds attaches the backup suffix **directly** to `-i`:

```bash
# Prepare a demo file you own; file writes will occur:
printf 'mode=old\n' > ./demo-sed.txt
sed -i.bak 's/mode=old/mode=new/' ./demo-sed.txt
```

Afterward, you may see:

```text
demo-sed.txt       -> mode=new
demo-sed.txt.bak   -> mode=old
```

However, verify both files and **never automatically delete backups** until the new content is validated. This is a **widely supported convention**, not a guarantee for every BSD variant/version. A backup suffix avoids certain syntax differences, yet **does not solve** write permissions, symlinks, race conditions, encoding, or metadata preservation.

For critical data, create managed backups, test on copies, and maintain a clear rollback path.

## 10. When extreme portability is needed: `sed` to stdout

An alternative data flow avoiding `-i`:

```bash
#!/bin/sh
set -eu

input=./demo-settings.conf
tmp=$(mktemp "./demo-settings.conf.XXXXXX") || exit 1
trap 'rm -f "$tmp"' EXIT HUP INT TERM

sed 's/^debug=false$/debug=true/' "$input" > "$tmp"
mv "$tmp" "$input"
trap - EXIT HUP INT TERM
```

This pattern **illustrates handling a test file**: `mktemp` is absent from very old POSIX environments yet present on most modern GNU/BSD systems. Placing the temp file in the **same directory** reduces cross-filesystem rename risks. Leading `./` on filenames reduces the chance of being interpreted as an option.

**Limitations:** replacing via rename can alter owner, mode, ACLs, xattrs, and hard-link relationships; under signals, `trap` does not replace filesystem transactions. When metadata or write durability matters, use APIs supporting atomic replacement, metadata preservation, and `fsync` per policy. Do not treat this example as a complete production utility.

## 11. `sed -E` and `-r`: choose regex syntax deliberately

GNU sed supports both `-r` and `-E` for extended regular expressions; BSD sed normally supports `-E` but not necessarily `-r`.

```bash
printf '%s\n' 'item-123' |
    sed -E 's/^item-([0-9]+)$/number=\1/'
```

Across modern GNU/BSD systems, `-E` is a practical choice with broad compatibility. Older sed versions and differing POSIX compliance levels may still vary. For scripts targeting very old POSIX sh/utilities, use **basic regular expressions (BRE)** when sufficient, or explicitly declare `sed -E`.

In sed replacements, `\1` references a capture group (when supported by the regex/group syntax), not Bash's `$1`. Those are two separate syntax layers.

## 12. `sed` and newlines, escapes, and pattern space

Even when flags match, regexes and escapes must be tested:

```bash
printf '%s\n' 'a b' |
    sed 's/ /_/g'
```

This simple substitution is generally stable. However, extensions handling `\n` in replacements, `\t`, GNU address `0,/regex/`, or `-z` may lack exact equivalents in BSD sed.

**Never carry a complex sed script across two environments, tweak only `-i`, and declare it portable.** Build fixtures containing:

- Leading lines and a final line lacking a trailing newline.
- UTF-8 with Vietnamese characters.
- Multiple lines, backslashes, and ampersands `&` in replacements.
- Empty files, single-line files, and large inputs.

In sed replacements, `&` normally expands to the entire matched text; literal ampersands must be escaped properly. Shell quoting of regexes and sed's parsing of replacements are **two separate layers**.

## 13. `grep`: basic, extended, and PCRE

`grep` modes to distinguish:

| Form | General meaning | Portability |
| --- | --- | --- |
| `grep 'regex'` | Basic regular expressions | Widespread |
| `grep -E 'regex'` | Extended regular expressions | Well supported on GNU/BSD |
| `grep -F 'literal'` | Fixed-string search | Well supported |
| `grep -P 'regex'` | Perl-compatible regular expression (if built) | **Not universal**, must verify |

Simple example:

```bash
printf '%s\n' 'alpha-10' 'beta-20' |
    grep -E '^[[:alpha:]]+-[[:digit:]]+$'
```

Character classes `[[:alpha:]]` and `[[:digit:]]` depend on locale/implementation; for predictable ASCII matching, set `LC_ALL=C` per your data contract.

On some BSD/macOS builds, `grep -P` is unavailable. If a pattern needs lookbehind/lookahead or PCRE, **require and verify a supporting tool/library**, or write a parser in an appropriate language rather than assuming every `grep` understands it.

## 14. `grep` exit codes: 0, 1, and actual errors

`grep` normally uses:

- `0`: at least one match found.
- `1`: no match found (not necessarily an error).
- Greater than `1`: error per implementation, commonly `2`.

Example:

```bash
if printf '%s\n' alpha beta | grep -Fq 'gamma'; then
    printf '%s\n' 'Found'
else
    rc=$?
    if [ "$rc" -eq 1 ]; then
        printf '%s\n' 'No match'
    else
        printf 'grep failed with status %s\n' "$rc" >&2
        exit "$rc"
    fi
fi
```

In a script with `set -e`, `grep` finding no match can halt the script if placed outside an exempted context. **Never turn every exit code 1 into a fatal error**, nor swallow all errors with `|| true` when the script must distinguish a missing file from no match.

## 15. `grep -r`, `-R`, `--include`, and special filenames

Recursive grep and symlink traversal differ across versions/options. GNU grep offers extensions like `--include`/`--exclude`/`--exclude-dir`; similar features may exist in some BSD grep builds, yet **not enough to treat as a POSIX subset**.

When processing a known file set, **passing the file list explicitly** is safer than recursing across every directory. When tree traversal requires policy control, use `find` with `-exec` or a higher-level script to control paths, symlinks, errors, and sizes.

Never parse `grep -r` output simply by splitting on `:` if filenames can contain `:`, newlines, or delimiter characters. For data pipelines, use a reliable **record protocol** (NUL-delimited if tools support it, or filesystem APIs).

## 16. `find -printf` is a GNU extension that often breaks on BSD

In GNU find, this prints paths and sizes:

```bash
# GNU findutils; not a portable command:
find ./demo-tree -type f -printf '%p %s bytes\n'
```

Common BSD `find` builds lack `-printf`, so scripts abort with a predicate error. When you only need to **list paths**:

```bash
find ./demo-tree -type f -print
```

`-print` has broad compatibility. Yet newline-delimited output **cannot unambiguously represent filenames containing newlines**. For real file processing, prefer `-exec` or NUL delimiters when both utilities support them.

When collecting multi-field metadata per file, consider a filesystem API in Python/Perl/your application instead of chaining external commands and parsing filenames from text.

## 17. `find -maxdepth` is not a traditional POSIX predicate

GNU find supports `-maxdepth N` and `-mindepth N`. Modern BSD builds may offer similar capabilities, though not every BSD variant matches identically; older POSIX find standards did not mandate them.

An example that is not universally portable:

```bash
find ./project -maxdepth 1 -type f -print
```

To inspect only direct entries in a directory, you can use shell globs when filenames/dotfiles/empty directories are handled explicitly, or use:

```bash
find ./project ! -path './project' -prune -type f -print
```

**Important:** `-prune` affects traversal and evaluation order; the snippet shows one depth-limiting pattern, yet real expressions and behavior with symlinks, hidden files, and subdirectories must be tested. For complex logic, test against fixture trees on GNU/BSD rather than replacing `-maxdepth` by guesswork.

## 18. `find -exec ... {} +`: passing files via argv instead of text parsing

A broadly POSIX-compatible approach:

```bash
find ./demo-tree -type f -exec wc -c {} +
```

`find` passes pathnames directly as arguments to `wc`, handling spaces, tabs, and newlines without `IFS` splitting. The `+` terminator batches multiple paths per invocation to reduce process overhead.

Notes:

- `{}` is a `find` placeholder, not a shell variable.
- `-exec ... {} +` has strict placement rules; never assemble it carelessly via shell strings.
- `wc -c` prints both filename and byte count, which is not ideal machine-readable formatting if filenames contain newlines.
- If a tool treats paths starting with `-` as options, start roots with `./` and verify whether the tool supports `--` or use a suitable API.

When arbitrary filenames truly matter, a Python script using `os.walk`/`pathlib` preserves paths as strings instead of parsing `ls` output.

## 19. `-print0` and `xargs -0`: widespread in practice, still verify dependencies

Valid Unix filenames can contain spaces, tabs, and newlines, but **never a NUL byte**. Thus many GNU/BSD `find` and `xargs` builds support NUL-delimited records:

```bash
# Widely supported on modern GNU/BSD; do not assume classic POSIX:
find ./demo-tree -type f -print0 |
    xargs -0 -n 1 printf 'file=%s\n'
```

In this pipeline, `-0` instructs `xargs` to split on NUL rather than whitespace/newlines. However, `printf` output can still be **hard to parse** if filenames contain newlines—only **argument passing** became safer.

Where possible, `find ... -exec tool {} +` eliminates the `xargs -0` dependency. When using `xargs` for commands with side effects, test **empty-input behavior**, argument counts, and nonzero child statuses.

## 20. `xargs -r`: inconsistent empty-input defaults across implementations

GNU xargs provides `-r` / `--no-run-if-empty` to **avoid running the command when stdin has no items**, and some defaults differ from BSD. BSD builds may lack `-r` or handle empty input differently; verify empty-input behavior explicitly.

Dangerous code:

```bash
# DO NOT run on real deletion lists:
# generate_paths | xargs rm -f
```

If input is empty and the command runs with zero operands, it may error—or for other CLIs, **running with no arguments can trigger unintended default actions**.

A clearer pattern when pairing with `find`:

```bash
find ./demo-tree -type f -exec wc -c {} +
```

Or use a language that spawns processes with an **explicit argument list** and only spawns when non-empty. Never treat `xargs -r` as proof of portability without verifying the target tool.

## 21. `xargs` can mis-split input without proper framing

Example input:

```text
first file.txt
second file.txt
```

With default `xargs`, whitespace and quotes in stdin follow special parsing rules. Two pathnames containing spaces can turn into multiple arguments—a severe hazard for delete/move commands.

Avoid:

```bash
# Discouraged for arbitrary files:
# find . -type f | xargs some_tool
```

Replace with `-print0 | xargs -0` when **both tools are verified** to support it, or `find ... -exec ... {} +`. Never split filenames via `for f in $(find ...)` because command substitution and word splitting also destroy pathname boundaries.

## 22. `stat`: GNU `-c` differs from BSD `-f`

To print a file's byte count:

```bash
# GNU coreutils:
stat -c '%s' ./demo.txt

# Common BSD stat:
stat -f '%z' ./demo.txt
```

The two options use **different format directives** for the same goal. On GNU stat, `-f` reports **filesystem status**, not a BSD-style file format.

A simpler option just to count bytes in a file's contents:

```bash
wc -c < ./demo.txt
```

`wc -c` counts bytes read from the file; it cannot replace `stat` metadata like owner, permissions, inode, or timestamps. **Never replace `stat -c ...` with `wc -c` when real file or filesystem metadata is needed.**

## 23. `stat` metadata formats share no universal placeholder table

Common needs:

| Metadata | Common GNU stat | Common BSD stat |
| --- | --- | --- |
| Size bytes | `stat -c '%s'` | `stat -f '%z'` |
| Octal mode | GNU `%a` | BSD `%Lp` (depends on stat variant) |
| Modification time | GNU `%Y` (epoch) | BSD `%m` (epoch) |

The formats in this table reflect **common usage on Linux coreutils/macOS/BSD** and must be verified against the real binary. Never embed a mixed format string combining `%s`, `%z`, and `%a` assuming a parser will sort it out.

When automation needs stable metadata, use the **runtime's filesystem API** (such as Python `pathlib.Path.stat()`) with type/unit checks, or build an adapter branching on verified capabilities.

When files are actively changing, size and mtime can change between commands. A single `stat` call does not provide an **atomic snapshot across an entire workflow**.

## 24. GNU `date -d` differs from BSD options

GNU date parses date/time strings via `-d`:

```bash
# GNU date:
date -d 'tomorrow' '+%Y-%m-%d'
date -d '2024-05-20 12:00:00 UTC' '+%s'
```

Common BSD date (e.g., on macOS) uses `-j`, `-f`, or `-v` for related tasks:

```bash
# BSD date on macOS (common examples):
date -v+1d '+%Y-%m-%d'
date -j -f '%Y-%m-%d' '2024-05-20' '+%Y-%m-%d'
```

**Never treat `-d`, `-j -f`, and `-v` as exact synonyms.** Handling of timezones, daylight saving time (DST), invalid dates, separators, and natural-language parsing varies. `tomorrow` and "add exactly 24 hours" are not always identical across a DST transition.

For complex business date/time logic, use a **timezone-aware datetime library**, test leap years and DST, and exchange timestamps in ISO 8601 rather than parsing non-standard `date` text.

## 25. `date -u` and simple timestamp formats are more portable

If only the current UTC timestamp is needed:

```bash
date -u '+%Y-%m-%dT%H:%M:%SZ'
```

`-u` and basic `strftime` conversions are broadly compatible across GNU and BSD. Output looks like:

```text
2026-12-04T03:25:10Z
```

Here `Z` is valid because **UTC was selected**. Never append `Z` to local timestamps or assume CI shares your laptop's locale/timezone.

Avoid default `date` output for machine-readable parsing:

```bash
# For human viewing only, not a stable machine format:
date
```

Output varies by locale, timezone, and implementation. If milliseconds/nanoseconds are needed, check format directive support (`%N` in GNU is not uniform across BSD) or use a runtime API.

## 26. `readlink -f` and canonical paths

GNU `readlink -f` resolves symlinks and canonicalizes path components. On some BSD/macOS builds, `readlink` lacks `-f` or behaves differently depending on version.

```bash
# Not portable across all BSD/macOS:
readlink -f ./relative/path
```

`readlink path` without `-f` primarily **reads a single symlink's target**, without making the full path absolute/canonical.

When canonicalization is needed, consider:

- Checking whether `realpath` is available and behaves as required.
- Using a known language's filesystem API (e.g., Python `Path.resolve`).
- Using `pwd -P` only for suitable **existing directories**, never as a drop-in for `realpath` on arbitrary files.

**Security caveat:** canonicalizing a path before using it does not eliminate TOCTOU races between check and use. Never treat `readlink -f` output as automatic proof bypassing sandboxes or authorization checks.

## 27. `pwd -P` and `cd -P` do not resolve every kind of path

`pwd -P` normally prints the physical working directory after resolving symlinks in the path:

```bash
pwd -P
```

However, it does not answer:

- How should a path to a nonexistent file be canonicalized?
- Is the symlink pointing to a file or directory? Does the target still exist?
- Did the filesystem change while checking?
- What does a Windows drive path mean in a Unix namespace?

Never build a "portable" `realpath` function by splitting on `/` and calling `cd` per component without checking symlinks, missing files, permissions, and whitespace. When accuracy matters, **choose a platform-aware path library and test with fixtures**, not raw shell string manipulation.

## 28. `sort -V` and `sort -h` are extensions to verify

GNU sort provides:

```bash
# GNU sort: version-aware sorting:
printf '%s\n' 'v2' 'v10' 'v3' | sort -V

# GNU sort: human-readable numeric values:
printf '%s\n' '1K' '10M' '2K' | sort -h
```

These flags **are not guaranteed on every BSD sort** and are not equivalent to basic numeric sorting.

For plain integers in a dedicated field:

```bash
printf '%s\n' '10' '2' '30' | LC_ALL=C sort -n
```

`-n` is widely compatible. If input contains semantic versions like `1.10.2` vs. `1.9.9`, single-number sorting with `-n` **does not replace a semver algorithm**; use a specification-compliant version parser/comparator.

## 29. `sort` and locale: results are not guaranteed identical

String sorting can depend on locale and collation:

```bash
printf '%s\n' 'Z' 'a' 'ä' 'A' | sort
```

Machines with different locales can emit different orders. If the data consists of ASCII machine identifiers and reproducible ordering is desired:

```bash
printf '%s\n' 'Z' 'a' 'A' | LC_ALL=C sort
```

`LC_ALL=C` selects C-locale byte ordering suited for ASCII, yet **does not sort Vietnamese text in the alphabetical order users expect**.

For multilingual data, choose locale/collators matching business requirements and test on the real runtime; never unconditionally force `C` for all user-facing displays.

## 30. `ls --color` and `ls -G` do not share syntax

GNU ls normally supports:

```bash
ls --color=auto
```

BSD ls on macOS normally uses:

```bash
ls -G
```

Some versions offer other flags. `ls` is a **human-display tool**, not a uniform API for reading filenames/permissions in scripts.

Never parse `ls -l` with `awk '{print $9}'`: filenames with spaces, symlink targets, locales, timestamp formats, or file types can shift columns. Use `find`/filesystem APIs, the right `stat` implementation, or a language API.

When listing a directory strictly for human reading, running `ls` without non-standard color flags is simpler; never inject ANSI color escapes into JSONL logs.

## 31. `cp`, `mv`, and `rm`: same names do not mean identical policies

Basic operations like `cp`, `mv`, and `rm` share common options across GNU/BSD, yet extensions and behaviors around **symlinks, metadata, overwrites, hard links, sparse files, and filesystem boundaries** can differ.

Example:

```bash
# Widely supported form; run only on test directories:
cp -R ./source-dir ./backup-dir
```

`-R` is broadly supported for copying a directory tree; however, preserving ownership/timestamps/modes/ACLs/xattrs requires a **clearer contract**. GNU `cp -a` selects GNU archive mode; BSD `cp` has corresponding flags, yet not every system supports `-a` with the same metadata set.

**Never assume `cp -R` is a full backup tool.** For backups intended for restoration, define which symlinks, hard links, ACLs, extended attributes, and ownership must be preserved, then test restoring on the target filesystem.

## 32. `install -D` is an easily overlooked extension

On many Linux systems using GNU coreutils, scripts write:

```bash
# GNU install: creates parent directories if needed.
# Do not run against system paths:
# install -D -m 755 ./tool ./target/bin/tool
```

BSD `install` may have a different option set or interpret `-D` differently. **Never rely on an option solely because it works inside Linux Docker.**

To be more portable, separate directory creation from installing the file:

```bash
# Use only inside test directories:
mkdir -p ./target/bin
install -m 755 ./tool ./target/bin/tool
```

Even `install` itself has minor differences in mode/ownership. If `install` is unavailable or preserving ACLs/symlinks is required, choose a runtime/OS copy tool and verify final metadata.

## 33. GNU tar and bsdtar/libarchive

macOS/FreeBSD systems often use `bsdtar` based on libarchive, whereas Linux typically uses GNU tar. Basic create/list/extract flags overlap:

```bash
# Illustration only on existing test folders:
tar -cf ./demo.tar -C ./demo-folder .
tar -tf ./demo.tar
```

However, flags for:

- Path transformations during pack/extract.
- Filtering/wildcards.
- Preserving ownership, ACLs, xattrs, and sparse files.
- Compression algorithms.
- Archive formats and path rewriting.

can differ. GNU `--transform` cannot be copied verbatim to every BSD tar; `bsdtar` uses `-s` in supporting builds.

**Never extract untrusted archives into sensitive directories** assuming identical flag protections. Inspect entries for absolute paths, `..`, unusual symlinks/hardlinks, and verify the target tool's sandbox/extraction policy.

## 34. `sha256sum`, `shasum`, and hashing utilities

GNU coreutils normally provides:

```bash
sha256sum ./demo.txt
```

On macOS you often find:

```bash
shasum -a 256 ./demo.txt
```

and some BSD systems provide `sha256`. Do not assume one command name exists everywhere, and **output formats** can also differ (hash + filename, algorithm label, delimiters).

When hashes verify artifacts, ensure:

1. The algorithm is genuinely **SHA-256**.
2. Byte content/encoding/newlines match.
3. Output is parsed per the exact utility's contract.
4. Checksum comparison does not break on printed filename format.
5. Never treat SHA-256 as an **authenticity signature**: a public checksum only verifies integrity against a trusted expected digest.

When managed Python 3 is available, `hashlib.sha256` can yield more uniform output, though it adds Python as an **explicit dependency** of the script.

## 35. `base64` and output line wrapping

GNU base64 commonly supports:

```bash
# GNU coreutils:
printf 'hello' | base64 -w 0
```

Depending on BSD/macOS version, `-w` may be unsupported or mean something else; some builds use different wrapping flags. If input is simple ASCII and a single-line string is needed, a broadly compatible approach is:

```bash
printf 'hello' | base64 | tr -d '\n'
printf '\n'
```

Yet for binary/multiline payloads and strict machine-readable data, check **line endings, encoding, padding, and decoders** of the real tool. Blindly stripping `\r`/`\n` may not suit all protocols.

**Base64 is encoding, not encryption**; a base64-encoded API key is still a secret and must never be logged publicly.

## 36. `du`, `df`, and "human-readable" sizes are not APIs

Commands:

```bash
du -sh ./demo-folder
df -h .
```

are widely supported on modern GNU/BSD systems and helpful for human operators. However:

- `-h` prints human-readable units, whose rounding and unit labels can vary.
- `du` measures disk usage, not necessarily the sum of logical file sizes.
- `df` reflects filesystem metrics, not an individual file's size.
- Sparse files, compression, snapshots, and shared blocks complicate comparisons.

**Never parse strings like `1K`, `1KiB`, `1.0M` as exact machine numbers** for strict threshold alerts. Use guaranteed integer-byte flags/APIs or the runtime's filesystem API.

When enforcing disk quotas, check units, potential overflow, and filesystem-specific behavior on the target system.

## 37. `ps` and process utilities also differ

On Linux, many distros use `procps-ng ps` or BusyBox `ps`; on macOS/FreeBSD you encounter BSD-style `ps`. Some BSD-style `aux` and POSIX-style `-ef` options overlap, yet **output columns, widths, and available fields differ**.

For inspection:

```bash
ps -ef
```

Never parse `ps aux` columns by fixed position and kill processes by matching name. Output can be truncated, command lines can contain whitespace, and PIDs get reused.

For processes spawned by your application, retain the **process handle/PID and lifecycle** rather than searching `ps` by name. For system monitoring, use an OS-appropriate API/agent or verify `ps -o ...` with supported fields.

## 38. `mktemp` and temporary directories: more than just differing flags

GNU/BSD `mktemp` usually accepts templates ending in `X`s:

```bash
# Safely create a temporary file from a template in the temp dir:
tmp=$(mktemp "${TMPDIR:-/tmp}/lesson.XXXXXX") || exit 1
printf 'Temporary file: %s\n' "$tmp"
rm -f "$tmp"
```

Creating temp files **atomically** via a purpose-built utility beats concatenating `/tmp/file-$$` and opening an unprotected path. Still, `-t`, `-d`, prefix/suffix templates, and default permissions vary across implementations.

For portability, use a pattern tested on target GNU/BSD builds, set an appropriate `umask` if needed, and **store the exact returned path**. Never clean up temp files via wildcards like `rm -rf /tmp/lesson.*`.

When cleanup on error is required, configure an appropriate `trap`, recognizing that signals/abrupt exits can skip cleanup; never treat `trap` as a guaranteed transaction under force kill.

## 39. Do not confuse shell differences with utility differences

Three failures that must be kept distinct:

| Command | Likely source of incompatibility |
| --- | --- |
| `[[ -f file ]]` in `/bin/sh` | **Shell syntax**: `[[ ... ]]` is not required by POSIX sh |
| `sed -i 's/a/b/' file` on macOS | **Utility implementation**: GNU vs. BSD sed |
| `date -d tomorrow` on macOS | **Utility implementation**: GNU vs. BSD date |

A `#!/bin/sh` script should use POSIX sh syntax if intended for dash, ash, or other sh shells. Installing GNU coreutils **does not add Bash arrays/`[[ ]]` to `/bin/sh`**.

Conversely, a `#!/usr/bin/env bash` script parsed by Bash can still invoke **BSD sed** because `sed` is an external executable resolved via `PATH`. Never conflate these two layers when documenting platform support.

## 40. Shebang: pick the right shell instead of patching utility flags

POSIX sh script example:

```sh
#!/bin/sh
set -eu

file=./demo.txt
if [ -f "$file" ]; then
    wc -c < "$file"
fi
```

Bash-specific example:

```bash
#!/usr/bin/env bash
set -u

files=(./alpha.txt ./beta.txt)
printf '%s\n' "${files[@]}"
```

**POSIX sh lacks Bash-style arrays.** Whether the script invokes GNU `wc` or BSD `wc` is an independent layer.

On macOS, the OS-bundled default Bash can be much older than a separately installed Bash; never use newer Bash features while writing only "Bash" generically. When `mapfile`/`wait -n` or versioned features are required, declare the **minimum Bash version** and check it.

## 41. GNU `make`, BSD `make`, and Makefile syntax

GNU make supports many extensions such as `$(shell ...)` and specialized functions/assignments/conditionals. BSD make (often called `bmake`) uses different syntax in several areas, such as conditional directives or special variables.

Dependency example **limited to GNU Make**:

```make
# GNU Make example; does not claim bmake compatibility:
FILES := $(wildcard src/*.c)
all:
	@echo $(FILES)
```

To support BSD make, stick to a tested common subset or maintain **two explicit build descriptions**; large C/C++ projects often use build generators like CMake/Meson where appropriate.

**Warning:** macOS may ship **GNU make** under the name `make` depending on OS/developer-tools installation—macOS does not automatically mean BSD make. Inspect the actual binary via help/version/docs rather than assuming from OS name.

## 42. `awk`: POSIX awk vs. gawk extensions

`awk` is a concise language for line-oriented record processing. GNU awk (`gawk`), mawk, BSD awk, and other implementations do not support identical extension sets.

Basic pattern:

```bash
printf '%s\n' 'alice 10' 'bob 20' |
    awk '{ sum += $2 } END { print sum }'
```

has wide compatibility. However, functions like GNU `gensub()`, `asorti()`, or the `PROCINFO` variable are not present in every `awk`.

If a script depends on `gawk`, invoke that executable explicitly and verify the dependency. If parsing CSV with quoted fields or embedded newlines, **never use simple `awk -F,`** as a general CSV parser; use a specification-compliant CSV library.

## 43. Prefer `printf` over `echo` when formatting matters

`echo` can differ across shells/utilities regarding `-n` and escape sequences. A command:

```bash
echo -e 'hello\nworld'
```

may be interpreted differently depending on the shell/builtin/implementation. For controlled output, choose:

```bash
printf '%s\n' 'hello\nworld'
printf '%s\n' "text with spaces"
```

In the first line, `printf '%s\n' 'hello\nworld'` prints backslash-n **as part of the argument**, while `%s\n` supplies the trailing newline. For multi-line content, use a suitable format or intentionally quoted heredoc.

**Safety:** never pass untrusted data as the format string:

```bash
# Avoid:
# printf "$user_input"

# Prefer:
printf '%s\n' "$user_input"
```

Input to `printf` is data, not a format string allowed to control syntax.

## 44. Option parsing: `--` is useful but not universal across utilities

In many GNU/BSD tools, `--` signals **end of options**:

```bash
grep -F -- '-needle' ./demo.txt
```

However, `--` is not uniformly supported across **every utility or every version**. For paths, prepending `./` to relative names prevents `-data` from being parsed as an option:

```bash
wc -c < ./-data
```

This only reads `./-data` if it exists. When filenames come from input, the script must construct safe pathnames and **avoid uncontrolled string concatenation**. For specialized tools lacking `--`, consult that tool's option parser and consider an alternative API.

## 45. Regexes, locale, and encoding create differences beyond flags

A regex like `[A-Z]` or `[[:alpha:]]` can match different character sets depending on locale/collation/implementation. Unicode normalization, case folding, and invalid input widen those differences.

Example:

```bash
printf '%s\n' 'abc' 'ÁBC' |
    LC_ALL=C grep -E '^[A-Z]+$'
```

Under the C locale, ASCII byte-oriented logic is more predictable, yet it is not a complete solution for Vietnamese text. When business logic requires Unicode case-insensitivity, normalization, and language-aware collation, use a **proper Unicode/text library** rather than expecting a one-line regex to match identically on GNU and BSD.

For machine-readable data, explicitly specify **UTF-8, newlines, normalization, field formats, locale, and exit statuses**; avoid parsing CLI text UIs when structured APIs exist.

## 46. stdout, stderr, and exit statuses are part of portability

When moving scripts between GNU and BSD, not only syntax but **output formats and status codes** matter:

- `grep` no-match normally returns `1`; scripts should not confuse this with a system failure.
- `find` may print partial results and still exit nonzero if an unreadable directory is encountered.
- `du`, `ls`, `stat`, and `ps` have varying human-readable formats.
- A utility may emit warnings to stderr while returning 0 per its policy.

A reliable wrapper **captures exit status immediately after the command**, distinguishing no-match, permission denied, timeout, and unsupported option:

```bash
if grep -Fq 'needle' ./demo.txt; then
    printf '%s\n' 'found'
else
    rc=$?
    case $rc in
        1) printf '%s\n' 'not_found' ;;
        *) printf 'grep_failed exit=%s\n' "$rc" >&2; exit "$rc" ;;
    esac
fi
```

If stdout is JSONL/CSV, **never merge stderr into stdout** with `2>&1` and parse it as data. Logs, errors, and user output must follow an explicit contract regardless of GNU vs. BSD.

## 47. Probe capabilities instead of inferring from `uname`

A script might start with:

```bash
uname -s
```

`Darwin`, `Linux`, or `FreeBSD` identifies kernel/OS per `uname`, yet **does not reveal where `sed` actually comes from**. If the user installed GNU sed on macOS, a "Darwin → BSD sed" branch can be wrong.

A feature-check pattern **using test data**:

```bash
#!/bin/sh
set -eu

tmp=$(mktemp "${TMPDIR:-/tmp}/sed-probe.XXXXXX") || exit 1
trap 'rm -f "$tmp" "$tmp.bak"' EXIT HUP INT TERM
printf '%s\n' 'before' > "$tmp"

if sed -i.bak 's/before/after/' "$tmp" 2>/dev/null &&
   [ "$(cat "$tmp")" = 'after' ]; then
    printf '%s\n' 'sed_i_with_backup_supported'
else
    printf '%s\n' 'sed_i_with_backup_not_supported' >&2
    exit 1
fi
```

This example creates **a single script-managed temporary file**, leaving project configs untouched. Portability still depends on `mktemp`, the shell, and the tested utilities; test on target environments. In real jobs, distinguish option errors from permission/disk errors. **Never probe features by running destructive commands on real files.**

When multiple features are required, declare **requirements at startup** rather than building dozens of silent fallbacks that only reveal discrepancies after mutating data.

## 48. A wrapper using the standard subset where feasible

Suppose a script needs a file's byte size and whether it contains a keyword:

```sh
#!/bin/sh
set -eu

file=./demo.txt

if [ ! -f "$file" ]; then
    printf 'Missing file: %s\n' "$file" >&2
    exit 2
fi

bytes=$(wc -c < "$file")
printf 'bytes=%s\n' "$bytes"

if grep -Fq 'READY' "$file"; then
    printf '%s\n' 'status=ready'
else
    rc=$?
    case "$rc" in
        1) printf '%s\n' 'status=not_ready' ;;
        *) printf 'grep_error=%s\n' "$rc" >&2; exit "$rc" ;;
    esac
fi
```

It avoids `stat -c`/`stat -f` since only byte count is needed, and avoids PCRE when searching a literal. The script still must be tested on `/bin/sh`, the target toolchain, and real inputs; the example intentionally assumes `demo.txt` is a readable regular file.

**Key point:** the goal is reducing dependencies when a simple alternative exists, not forcing every task into pure shell script. If CSV, Unicode, JSON parsing, or complex filesystem metadata is needed, a versioned library can be **more testable and reliable**.

## 49. Containers and WSL can also hold different implementations

A minimal container using BusyBox may provide many commands as **a single multicall binary**, rather than GNU coreutils. A Debian/Ubuntu container typically ships GNU utilities, whereas Alpine usually ships BusyBox applets unless extra packages are added.

In WSL, an Ubuntu distro may have GNU utilities, yet when WSL Bash invokes a Windows executable or a directory added to `PATH`, semantics can shift across the Windows–Linux boundary.

Example:

```bash
type -a sed
type -a awk
type -a date
```

These are **Bash** commands, not PowerShell syntax. For containerized scripts, run these checks **inside the actual image/container**, rather than treating the host's results as representative.

**Pin base images and tool versions** so image upgrades or `PATH` changes do not silently alter `sed`/`find`/`date` behavior in production.

## 50. PowerShell and Windows: identical names do not mean identical commands

In PowerShell, a command name can resolve to an alias, function, cmdlet, or executable:

```powershell
Get-Command sort, find, where, cat -All -ErrorAction SilentlyContinue |
    Select-Object Name, CommandType, Source
```

PowerShell aliases such as `sort` or `where` may point to **object-processing** cmdlets, not GNU/BSD text utilities. Windows also has `find.exe` and `where.exe` with their own contracts.

Example:

```powershell
# PowerShell object-based sorting:
3, 11, 2 | Sort-Object
```

differs from:

```bash
# GNU/BSD text sorting:
printf '%s\n' 3 11 2 | sort -n
```

To call a native Windows executable, specify `tool.exe` or a verified path; to call GNU tools inside WSL, invoke `wsl.exe --exec ...` explicitly in the chosen distro. **Never substitute a same-named alias when the data contract differs.**

## 51. Classify three failure sources before fixing

Suppose a script fails:

```text
illegal option -- i
```

Do not immediately conclude "macOS bug." Check in order:

1. Which **shell** parsed the command: `sh`, Bash, zsh, PowerShell, or CMD?
2. Which **executable** resolved via `PATH`: GNU sed, BSD sed, BusyBox applet, or a function/alias?
3. Which **option** is unsupported by that implementation?
4. Were **inputs** quoted and passed via argv properly?
5. Did **CWD/file permissions/locale** trigger a separate error?

A tool may support an option yet **still fail due to permissions or missing files**. Looking only at stderr text or `uname` leads to fixing the wrong thing.

When debugging, log non-sensitive tool names/versions, option names, exit codes, and test-case identifiers; never print the full environment or script secrets.

## 52. Case study: config-editing script runs on Ubuntu but fails on macOS

**Context:** a script:

```bash
# Illustrative only, do not run on real config files:
# sed -i 's/^MODE=dev$/MODE=test/' ./settings.conf
```

works with GNU sed, yet macOS BSD sed requires a backup suffix argument for `-i`.

**Analysis:** Bash probably parsed the arguments correctly; the **sed implementation** rejected the syntax. Switching to `sed -i ''` can break on GNU sed due to empty-argument parsing.

**Fix:**

1. Check executable and version: `type -a sed` and help/manual docs.
2. Create a `settings.conf` fixture **in a test directory**.
3. When both target GNU/BSD builds are tested, consider `-i.bak` with verified backup handling.
4. To avoid `-i`, use sed → temporary file → validate → replace, handling metadata carefully.
5. Check UTF-8/LF, symlinks, permissions, and behavior on script cancellation.

**Never edit production data while testing compatibility.**

## 53. Case study: `find -printf` works in Linux CI but fails on macOS

**Context:** a project lists paths and sizes:

```bash
# GNU find, not portable:
# find ./assets -type f -printf '%p %s\n'
```

macOS reports `unknown primary or operator: -printf` or similar. The issue is not spaces in `./assets`, but that **BSD find lacks the same formatter**.

Options:

- If only paths are needed, use `find ./assets -type f -print` for display.
- To run a command per file, use `find ... -exec ... {} +` to avoid parsing filenames.
- If structured metadata and arbitrary filenames are required, use a filesystem API (Python/Perl/Rust/Go…) with a JSONL serializer and explicit dependency.
- If GNU-only is acceptable, state `GNU findutils required` and fail fast.

**Note:** piping `find -print | while read path` still breaks on backslashes/newlines in filenames; changing implementations isn't enough if **record framing** is flawed.

## 54. Case study: schedule shifts by one day after porting from GNU date

**Context:** a job uses:

```bash
# GNU date example:
# date -d 'tomorrow 00:00' '+%Y-%m-%dT%H:%M:%S'
```

When porting to BSD date, someone replaced it by adding `86400` seconds and formatting local time. Across a DST transition, "next calendar day at 00:00" and "exactly 24 hours later" **are not the same problem**.

To fix properly:

1. Clarify whether the requirement is **calendar day** or **elapsed duration**.
2. Choose an explicit timezone; do not assume UTC/local from runtime defaults.
3. Use a datetime library with an up-to-date timezone database.
4. Test across DST transitions, leap days, and month/year boundaries.
5. Log timestamps in ISO 8601 with offsets.

Here, merely swapping utility flags **does not guarantee business-logic equivalence**.

## 55. Case study: `stat` file size confused with disk usage

**Context:** a GNU script:

```bash
stat -c '%s' ./payload.bin
```

fails on BSD stat, so someone replaces it with `du -h`. Output shows `4K` for a small logical file, or diverges due to sparse/compressed storage.

**Cause:** `stat` size and `du` disk usage are **two different metrics**. To count file content bytes, use:

```bash
wc -c < ./payload.bin
```

For rich file metadata, use the proper BSD stat format or a filesystem API. For allocated blocks, use the right API/units for the requirement; **never swap tools just because both outputs look numeric**.

## 56. Case study: `xargs` runs a command unexpectedly on empty input

**Context:** a script runs:

```bash
# Do not run on real data without checking:
# find ./out -name '*.tmp' -print | xargs some_cleanup_tool
```

Risks:

- With zero filenames, an `xargs` implementation may still **invoke the command** with 0 arguments.
- Filenames containing spaces/newlines split incorrectly.
- Filenames starting with `-` can be treated as options.
- Long or numerous filenames can split across multiple batches, affecting exit status and side effects.

For real file trees, consider `find ... -exec some_tool {} +` or NUL-delimited `xargs -0` once verified. Especially for deletion, **enforce root directory bounds, ownership, dry-run/preview, and file boundaries**.

Never try to fix it by quoting `$(find ...)`: command substitution still fails to preserve pathname lists cleanly.

## 57. Case study: `grep -P` breaks even though Bash is identical

**Context:** a script filters logs using PCRE lookbehind:

```bash
# GNU grep has PCRE when built with support:
# grep -P '(?<=id=)[0-9]+' ./events.log
```

On macOS/BSD grep, `-P` may not exist. Changing `-P` to `-E` while keeping `(?<=...)` makes the regex fail to match or error out.

**Solution:** decide if PCRE is truly needed. For structured data, use a **format-aware parser** (e.g., JSON parser) instead of lookbehind regexes. For simpler regexes, rewrite in POSIX ERE and extract fields with `awk` or application code, **verifying against fixtures**.

Never use `grep -P` to parse secrets and dump full matches into CI logs; portability and data minimization are separate requirements.

## 58. Case study: `tar` and `cp` alter metadata across systems

**Context:** a build artifact created with GNU tar on Linux is extracted with bsdtar on macOS. Files may end up with different owner/mode, symlinks, xattrs, or permissions depending on policy and flags.

**Verify:**

1. Archive format and which metadata fields are actually recorded.
2. Creation/extraction flags and GNU tar/bsdtar support.
3. Extracting user's privileges, target filesystem, and security controls.
4. Whether untrusted archives contain symlinks, absolute paths, or `..`.
5. Whether executables preserve execute bits and valid line endings.
6. Whether build/package metadata requires deterministic archives and checksums.

**Never assume `cp -a`, `tar --same-owner`, or tool-specific flags behave identically when unprivileged, on Windows-mounted filesystems, or inside containers.** Always test actual restoration rather than only packaging.

## 59. Case study: switching container to BusyBox breaks scripts in bulk

**Context:** an application switches its base image from Ubuntu to a minimal image. Previously, scripts used:

```bash
# Options that may be missing in BusyBox applets:
# find . -printf '%p\n'
# date -d yesterday
# sort -V
```

Even though the container is still **Linux**, utility implementations and available options changed. Adding `#!/usr/bin/env bash` won't help if Bash isn't installed—or even if Bash is installed while GNU tools are absent.

**Approach:** audit dependencies at image build time, pin image/tool versions, use the portable subset where feasible, or install the required toolset compliant with licensing/policy. Test scripts **inside the final runtime image**, not only on the host or a full GNU builder stage.

A passing test on an Ubuntu laptop **does not represent** a BusyBox container, even though both share a Linux kernel.

## 60. Checklist for making scripts work across GNU/BSD

Before marking a script portable, check these areas:

1. **Support scope:** which Linux distros, macOS versions, FreeBSD versions, BusyBox/WSL/containers?
2. **Shell interpreter:** `/bin/sh` or Bash shebang, and what is the minimum version?
3. **Utility implementations:** what executables do `sed`, `find`, `date`, `stat`, etc. resolve to?
4. **Dependencies:** does the script commit to the POSIX subset or require GNU extensions?
5. **Capability probes:** were options tested on dummy data checking both output and exit code?
6. **`PATH`:** are there aliases/functions, extra GNU tools, `g`-prefixed binaries (`gsed`, `gdate`), or BusyBox applets?
7. **`sed`:** are `-i`, `-r`, `-z`, or non-standard regex/replacement syntax used?
8. **`grep`:** are `-P` or non-standard recursive/long options needed, and is exit 1 (no match) handled properly?
9. **`find`:** are `-printf`, `-maxdepth`, `-print0` used and dependencies verified?
10. **Filenames:** can names contain spaces, tabs, newlines, leading `-`, or Unicode?
11. **`xargs`:** does empty input run the command, and are delimiters and error propagation handled?
12. **`stat`:** are GNU `-c` and BSD `-f` separated, with explicit metadata units?
13. **`date`:** does logic rely on GNU `-d`, BSD `-v`, locale, DST, or non-standard nanoseconds?
14. **`readlink`:** does it assume `-f` always exists or symlinks cannot change between check and use?
15. **`sort`:** are `-V`/`-h`, locale, and collation defined?
16. **`ls/ps/du/df`:** is human-readable output being parsed as machine data?
17. **`cp/mv/tar/install`:** are mode, ownership, ACLs, symlinks, hard links, and overwrites defined?
18. **Hashing/encoding:** are SHA-256 tool names, Base64 line wrapping, input bytes, and newlines contracted?
19. **Shell expansions:** are inputs properly quoted; no `eval` or untrusted command-string concatenation?
20. **Standard streams:** stdout for data, stderr for diagnostics; are exit codes preserved?
21. **Locale/encoding:** have UTF-8, `LC_ALL`, newlines, normalization, and output parsers been tested?
22. **Side effects:** do test commands run on temporary files with proper cleanup/rollback?
23. **Permissions:** does the script unnecessarily demand elevated privileges or alter ACLs/umask?
24. **CI matrix:** tested with **real target toolchains** on GNU Linux, macOS/BSD, and BusyBox containers as needed?
25. **Reporting:** when a dependency/option is missing, does the script fail early with a clear reason rather than running a wrong fallback?

**Judge script portability by test matrix results**, not by "most of these flags exist on my laptop." If scope is restricted to one managed environment, documenting **intentionally non-portable** is a valid, maintainable engineering choice—far better than an unverified compatibility claim.

## 61. Practice exercises

Use only **dummy files/directories that you own**. Exercises involving editing files, archiving/extracting, or cleanup must never target system directories or other users' data. Without separate GNU/BSD hosts to compare, write expected behavior, test cases, and explanations rather than installing unauthorized tools.

**Exercise 1 — Platform classification.** Distinguish Linux kernel, GNU coreutils, BSD utilities, BusyBox applets, and Bash. Why isn't a Linux machine guaranteed to have GNU `sed`?

**Exercise 2 — POSIX.** Name three features usually in the portable subset and three GNU/BSD extensions. Why shouldn't a flag be called POSIX just because it works on both Linux and macOS?

**Exercise 3 — PATH.** Run `type -a sed` and `command -v date` in Bash inside a test environment. Distinguish aliases, builtins/functions, and actual executables.

**Exercise 4 — Implementation detection.** Why is `uname -s` insufficient to choose GNU vs. BSD `sed`? Design a capability probe using dummy data.

**Exercise 5 — `--version`.** A BSD sed reports illegal option for `--version`. Does this prove the utility isn't installed? What should you inspect?

**Exercise 6 — `sed -i`.** Compare `sed -i 's/a/b/' file`, `sed -i '' 's/a/b/' file`, and `sed -i.bak 's/a/b/' file` across common GNU/BSD sed builds.

**Exercise 7 — Backups.** Create a two-line test file, run `sed -i.bak` when the implementation is verified, and inspect both the updated file and `.bak`. What must be verified before deleting the backup?

**Exercise 8 — Avoiding `-i`.** Design a `sed input > temp` pipeline with validation and replacement. Describe the risk of losing mode/owner/ACLs when replacing via rename.

**Exercise 9 — Regex modes.** Compare `sed -E`, `sed -r`, and basic regexes. Why shouldn't `-r` be treated as portable across all BSD sed builds?

**Exercise 10 — sed replacements.** Given strings containing `&` and backslashes, explain why `sed 's/.../.../'` can produce unexpected output when replacements aren't escaped properly.

**Exercise 11 — grep modes.** Compare `grep -F`, `grep -E`, and `grep -P`. When should you require PCRE explicitly rather than trying to force `-E`?

**Exercise 12 — grep status.** Using dummy input, verify `grep` returns `0` on match and `1` on no match. Write a separate branch for file-read errors.

**Exercise 13 — find printf.** Rewrite a path-listing `find -printf` command to `find -print`, then explain its limitation when filenames contain newlines.

**Exercise 14 — find depth.** Build a fixture with root/file/subdir/file. Compare `find -maxdepth 1` against a tested `-prune` pattern.

**Exercise 15 — find exec.** Run `find ./demo-tree -type f -exec wc -c {} +` in a test directory. Explain why you don't need to parse filenames from `find` output to pass them to `wc`.

**Exercise 16 — xargs null.** Create dummy files with spaces in their names; compare `find -print | xargs` with `-print0 | xargs -0` when both utilities support them.

**Exercise 17 — Empty input.** Show how `xargs` empty-input behavior can vary across implementations. Why shouldn't side-effect commands run by default when there are zero files?

**Exercise 18 — GNU/BSD stat.** Write the two commands for reading file size with `stat -c '%s'` and `stat -f '%z'`; when is `wc -c < file` better?

**Exercise 19 — Metadata.** Compare logical bytes, disk usage, owner, mode, and modification time. Why can't `du -h` replace all `stat` use cases?

**Exercise 20 — GNU/BSD date.** Compare `date -d 'tomorrow'`, BSD `date -v+1d`, and UTC timestamp `date -u '+%Y-%m-%dT%H:%M:%SZ'`. What happens across a DST transition?

**Exercise 21 — Canonical paths.** State the differences between `readlink symlink`, `readlink -f path`, `realpath`, and `pwd -P`. When is a filesystem library API needed?

**Exercise 22 — Sorting.** Sort `2, 10, 3` with `sort -n`; compare with lexical sort. Why isn't `sort -V` guaranteed on every BSD?

**Exercise 23 — Locale.** Test `LC_ALL=C sort` on dummy ASCII inputs, then analyze why Vietnamese collation cannot rely solely on the C locale.

**Exercise 24 — LS output.** Compare `ls --color=auto` and `ls -G`. Why shouldn't filenames be parsed from column 9 of `ls -l`?

**Exercise 25 — Backup metadata.** Using a test directory, compare `cp -R` and GNU `cp -a`. Which metadata types must be tested to confirm a backup is restorable?

**Exercise 26 — GNU/BSD tar.** Write examples to create/list an archive with `tar -cf` and `tar -tf`. Explain why `--transform`/`-s` and ownership-preserving flags aren't automatically portable.

**Exercise 27 — SHA-256.** Verify a dummy ASCII file using `sha256sum` or `shasum -a 256` where available. Why must you compare digests/bytes rather than parsing raw human output?

**Exercise 28 — Base64.** Compare GNU `base64 -w 0` with encoding and stripping newlines per available tool. Why does base64 not protect secrets?

**Exercise 29 — Temporary files.** Use `mktemp` with a `.XXXXXX` template in a test directory; explain why it is safer than concatenating a PID-based filename. Clean up the exact returned path and consider races.

**Exercise 30 — POSIX sh and Bash.** A script has `#!/bin/sh` yet uses Bash array `arr=(a b)`. Is this a shell issue or a GNU/BSD utility issue? Propose two fixes.

**Exercise 31 — awk/make.** Given an `awk` script using `gensub()` and a Makefile using GNU `$(wildcard ...)`, identify the implementation dependencies and how to document preflight checks.

**Exercise 32 — PowerShell aliases.** In PowerShell, run `Get-Command sort, where, find -All`. Why doesn't a matching command name imply identical output and syntax to GNU `sort`/`find`?

**Exercise 33 — Containers.** A script uses GNU `find -printf`, `date -d`, and `sort -V`. Predict what fails when switching the base image to BusyBox. Propose pipeline checks inside the **final image**.

**Exercise 34 — Diagnostics.** A script fails with `illegal option -- i` on macOS, yet GNU `gsed` might be installed. Outline the steps to inspect shell, executable, argv, file, and capabilities before fixing.

**Exercise 35 — Comprehensive design.** Specify a file-tree checker running on Ubuntu, macOS/FreeBSD, and a BusyBox container: define OS/toolchain matrix, shell parser, handling of filenames with spaces/newlines/leading dashes, file-search commands, byte measurement, text filtering, UTC timestamps, SHA-256, JSONL output, exit-code contract, temp files/permissions, no secret logging, capability checks, and negative tests. Distinguish portable features from explicitly declared dependencies; do not modify real data.

## 62. Takeaways

- **GNU and BSD are utility implementations, not two versions of Bash.** A Bash script can invoke BSD tools, and a Linux container can contain only BusyBox.
- **POSIX defines a shared behavioral subset**, whereas `sed -i`, `find -printf`, `grep -P`, `sort -V`, GNU `date -d`, and many options are extensions.
- **Actual tools are determined by `PATH`/aliases/functions and runtime environment**, not just the kernel name from `uname`.
- **GNU/BSD sed differ on `-i` handling.** `-i.bak` works across many builds of both, yet still requires backups, testing, and metadata checks; output-to-temp is an alternative with its own trade-offs.
- **`grep -E` and `grep -F` are generally more portable than `-P`.** Exit `1` usually means no match, not a utility error.
- **`find -printf` is not a universal BSD predicate**; use `find -exec ... {} +` to pass pathnames intact instead of parsing text where feasible.
- **Filenames with newlines and spaces need proper framing.** `find -print0 | xargs -0` is common on GNU/BSD yet not guaranteed everywhere; verify empty-input behavior and commands with side effects.
- **`stat -c` vs. `stat -f` use different formats**, while `wc -c` only counts bytes and does not replace full metadata.
- **GNU `date -d` and BSD date options differ**; calendar/timezone/DST logic must be tested rather than unconditionally equating adding days with adding seconds.
- **`readlink -f`, `sort -V`, `ls --color`, `install -D`, and tar-specific flags are not present in every BSD build.**
- **`cp`/`tar` do not automatically guarantee preserving owner/mode/ACLs/symlinks/xattrs across all filesystems.** Test real artifacts and restoration.
- **`sha256sum` and `shasum -a 256` are different interfaces**, and Base64 is encoding, not encryption.
- **Shell syntax has constraints independent of utility syntax:** Bash arrays/`[[ ]]` are not POSIX `sh`, even when GNU coreutils are installed.
- **Locale, encoding, UTF-8, timezone, and output formatting affect portability** even when flags match.
- **PowerShell object-processing aliases/cmdlets are not GNU/BSD text tools**, and running through WSL/containers can resolve different processes/toolchains.
- **Choose an explicit strategy:** portable subset or managed GNU/BSD dependencies. Probe capabilities with dummy files, pin tool versions, and test inside the **actual CI runtime**.
- **Any script with side effects needs test fixtures, least privilege, clear exit codes, and controlled rollback** before production deployment.

Understanding **differences between GNU and BSD tools** keeps you from misdiagnosing "command failed on macOS" and trying to fix it by changing shells, switching OSes, or granting excessive privileges. Before any critical command, check **which shell parses it**, **which executable resolves**, **which options are supported**, and **whether output/exit status fulfills the contract**. That way, Bash/PowerShell scripts and CI workflows run predictably across environments while keeping user paths, data, and resources safe.
