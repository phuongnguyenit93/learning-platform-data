# Command options, output formats, and platform-dependent defaults

A script runs fine on Ubuntu yet fails on macOS because `sed -i` requires a different argument; `date -d` works on GNU/Linux yet is missing from BSD `date`; a report relying on `ls -l` shifts columns under different usernames or locales; in PowerShell, `ls` may be an alias for `Get-ChildItem` rather than a Unix binary. These failures are **command-line interface portability** issues: sharing a command name does not guarantee sharing the same options, argument parsing, output structure, or default values.

This lesson belongs to the **Portability** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The module's goal is mastering shells, paths, quoting, environment variables, stdin/stdout/stderr, pipelines, exit codes, and safe automation across both Bash and PowerShell. The focus here is **command options, output formats, and platform-dependent defaults**: recognizing whether a command is standard or an extension, choosing compatible syntax, treating output as data, and verifying scripts inside the real target environment.

> **Principle:** Sharing a command name does not create a shared behavioral contract. To make scripts work across platforms, specify **which shell parses the syntax**, **which implementation runs the utility**, **which options are supported**, **whether output is designed for humans or machines**, and **which defaults can change**. If a single interface cannot be shared, build separate per-platform adapters.

## 1. "Portable" within what scope?

Portability is not an absolute label. State the target environment set and guaranteed behaviors.

| Target | Example scope | What to verify |
| --- | --- | --- |
| POSIX shell script | Systems with POSIX-compatible `/bin/sh` and required utilities | Shell syntax, utility options, locale |
| GNU/Linux | Linux with GNU coreutils, GNU sed, GNU grep | Versions, distro, GNU flags/formats |
| macOS/BSD | macOS using BSD-flavored utilities | `date`, `sed`, `stat`, `readlink` differ from GNU |
| BusyBox/Alpine | Minimal images using multi-call utility applets | Which applets and options are compiled in |
| Git Bash/MSYS2/Cygwin | POSIX-like tools on Windows | Path conversion, executable precedence, encoding |
| WSL | Linux userspace running under WSL | Linux toolchain, Windows mounts, CRLF/paths |
| Windows CMD | `cmd.exe` and Windows programs | `%VAR%`, `PATHEXT`, code page, `ERRORLEVEL` |
| Windows PowerShell 5.1 | Object pipeline and native Windows tools | Cmdlets/aliases, default encoding, parameters |
| PowerShell 7+ | Cross-platform PowerShell | Edition/version, native argv, filesystem |
| CI/container | Chosen job image/runner | Default shell, executables, locale, mounts, PATH |

A promise like "the script runs on Linux" is incomplete: a Linux container may only have BusyBox `sh`, while a developer's laptop has full Bash and GNU utilities. Likewise, "PowerShell script" does not specify Windows PowerShell 5.1 vs. PowerShell 7 on Linux.

### 1.1. Standards do not mean every tool is present

POSIX defines many utilities and shared behaviors, yet does not standardize every GNU/BSD option. A "Unix-like" system may also lack optional utilities, lack specific locales, or use a different PATH. **Document the script's dependencies** rather than inferring them from the OS name.

### 1.2. Running without error and producing the right result are two criteria

A command can exit `0` on two machines while emitting data with **different sort order, different encoding, different timezone, or different line delimiters**. Portability testing must compare business-meaningful output, not just "no error reported."

## 2. Layers determining a command's behavior

```text
Command written by user
          |
          v
Shell parser: quotes, expansions, redirection, pipeline
          |
          v
Command resolution: aliases/functions/builtins/PATH/shims
          |
          v
Actual executable / cmdlet selected
          |
          v
Option parser + defaults + config/environment
          |
          v
Filesystem, locale, timezone, OS APIs
          |
          v
stdout/stderr + exit status + side effects
```

A mismatch at any layer can produce "same command, different result."

### 2.1. Shell and utility are two different programs

Bash expands `*.txt` into a filename list **before** the utility runs. PowerShell normally passes wildcards to cmdlets or expands via its own provider rules, while CMD behaves differently. Even an identical `grep` binary may receive **different argv** across environments.

### 2.2. Aliases are not executables

In PowerShell, `ls` is commonly an alias for `Get-ChildItem`; in Bash, `ls` usually resolves to the external `ls` program unless shadowed by an alias/function. A script invoking `ls -la` works in Bash yet has no equivalent contract with the PowerShell `ls` alias.

### 2.3. PATH changes which implementation runs

`/usr/bin/sed`, `/opt/homebrew/bin/gsed`, and `/bin/busybox sed` support different options. Never run `sed` in a developer terminal to guess which implementation cron, a container, or a CI runner will resolve.

## 3. Short options, long options, and `--`

Some utilities follow common conventions:

```text
program -a -b value operand
program --long-option=value operand
program -- operand-starting-with-dash
```

However, this is not a universal grammar across all programs.

### 3.1. Long options are extensions, not POSIX guarantees

```sh
# Example GNU-style option:
# ls --color=auto
```

Many GNU utilities use `--long-option`. A BSD utility or BusyBox applet may lack an equivalent option. POSIX generally standardizes specific short options and option syntax guidelines without forcing every utility to accept GNU long flags.

### 3.2. `--` usually ends option parsing, but check the utility

```sh
# On a utility supporting --:
# rm -- '-strange-file'
```

`--` commonly signals that subsequent arguments are operands, though not every command/custom tool supports it. For POSIX or more portable tools in specific scenarios, **prefixing relative paths with `./`** also keeps filenames starting with a hyphen from looking like options:

```sh
# Path illustration; DO NOT execute unless permitted to delete real files:
# rm ./-strange-file
```

**Safety:** Never turn an `rm` example into real deletion; always verify path, owner, input data, and business requirements before destructive actions.

### 3.3. Option and operand order differs across programs

Some GNU utilities permute options and operands; some BSD/POSIX utilities enforce strict ordering or stop parsing options at the first operand. Place options **before** operands per the tool's documentation rather than relying on GNU parser permutation when portability matters.

### 3.4. Bundled options and option arguments

```text
tool -abc
tool -o output.txt
tool -ooutput.txt
```

Do not assume `-abc` equals `-a -b -c` if an option takes an argument. Do not assume `-ooutput.txt` works in every utility. Read the real command's contract instead of extrapolating from another tool.

## 4. Human-readable output vs. machine-readable protocols

Commands like `ls`, `df`, `ps`, `ipconfig`, or `Get-Process | Format-Table` are designed for **human readability**, not necessarily to provide a stable data schema.

### 4.1. Factors that change output

- Locale changes text, number/date formatting, and sort order.
- Terminal width can wrap or truncate columns.
- TTY detection can toggle colors, progress bars, or multi-column layouts.
- Default options change across implementations/versions.
- Filenames contain spaces, tabs, newlines, and control characters.
- Usernames/groupnames vary in length.
- Timezones and daylight saving time.
- Splits between stdout and stderr.
- Newer versions add/remove fields or print warnings.

### 4.2. Never parse human display output by fixed column numbers

```sh
# Fragile: do not infer file size from a column of ls -l
# ls -l data.txt | awk '{print $5}'
```

Implementations, locales, file types, or formatting flags can shift output. To read file size, use a filesystem API or a platform-specific command (`stat` differs between GNU and BSD), accounting for symlinks and units.

### 4.3. Prefer structured output and explicit contracts

If a tool offers stable JSON with a documented schema, use a JSON parser rather than splitting text on whitespace. In PowerShell, prefer **cmdlet object properties** before calling `Format-Table`; in POSIX shells, use explicitly specified format options or an appropriate language/API.

### 4.4. Exit codes do not replace output validation

Exit code `0` means the command completed per the tool's contract, yet data may still be empty or unexpected. A machine-readable report must verify **status, schema, encoding, ranges, and postconditions**.

## 5. Inspecting the running tool and reading version-accurate docs

To investigate portability, verify where a command name resolves and which implementation owns it.

### 5.1. In Bash/POSIX shells

```sh
command -v sed
command -v date
command -v grep
```

`command -v` is a shell facility that may return a path or a builtin/function name depending on the command. In Bash, `type -a` usually shows all matching aliases/functions/executables:

```bash
type -a sed date grep
```

### 5.2. In PowerShell

```powershell
Get-Command ls -All
Get-Command grep -All -ErrorAction SilentlyContinue
Get-Command Get-ChildItem -Syntax
```

`Get-Command` distinguishes aliases, functions, cmdlets, and applications; do not run `where` in PowerShell assuming it is Windows `where.exe`, because `where` may be an alias for `Where-Object`.

### 5.3. In CMD

```bat
where.exe python
where.exe find
```

`where.exe` searches files using Windows semantics and does not list shell builtins/aliases. `find` in CMD may resolve to Windows' string-searching `find.exe`, **not** POSIX `find` for filesystem traversal.

### 5.4. `--version` and `--help` are not universal

```sh
# May work with GNU utilities, not guaranteed on BSD:
# sed --version
# stat --help
```

Many BSD tools rely on `man sed`, `man stat`, or printing usage on an invalid option; Windows CMD commonly uses `/?` for help, and PowerShell has `Get-Help`. Never write production logic relying on `tool --version` and **assuming** it works on every OS.

### 5.5. Version alone is not sole proof of a feature

Tools can be repackaged, compiled with different feature flags, or shadowed by aliases/wrappers. Running a capability test for the **exact option needed** is usually better than merely checking `uname -s` or version numbers, provided the test is safe and touches no user data.

## 6. GNU, BSD/macOS, and BusyBox: same name, different options

The following table shows **common differences**, not an immutable rule set for every version/build.

| Utility / task | Common on GNU/Linux | Common on BSD/macOS | BusyBox / minimal env |
| --- | --- | --- | --- |
| In-place edit with `sed` | `sed -i 's/a/b/' file` | Often `sed -i '' 's/a/b/' file` for no backup | Depends on applet/build; do not assume GNU |
| Parse time with `date` | `date -d '...'` | May use `date -j -f FORMAT INPUT` or `-v` | Has own option set, often limited |
| Metadata with `stat` | `stat -c '%s' file` | `stat -f '%z' file` | May support another set or be absent |
| Canonical path via `readlink` | `readlink -f` usually present | `-f` not always present on older macOS | Depends on version/build |
| `find` formatting | `-printf` usually in GNU find | Usually lacks GNU `-printf` | Depends on applet |
| `find` depth | GNU `-maxdepth` | BSD variants may support it, though non-POSIX | Depends on implementation |
| `xargs` on empty input | GNU `-r`/`--no-run-if-empty` | Some BSDs differ in behavior/flags | Depends on build |
| `grep -P` | GNU grep may have PCRE depending on build | Not present by default in BSD grep | Do not expect it |
| Version sort | GNU `sort -V` | Not POSIX; depends on utility | Support uncertain |
| File colors | GNU `ls --color=...` | macOS/BSD commonly use `ls -G` | Depends on applet |
| Disk usage | GNU `du -b`/`--bytes` | `-b` differs in meaning or is absent | Depends on build |
| Extract text as objects | Not a standard Unix pipeline | Not a standard Unix pipeline | PowerShell cmdlets are a separate system |

**Never** read this table and code: "If Linux use `-c`, if macOS use `-f`, done." Layers like `PATH`, extra GNU tools on macOS, Homebrew `g*`-prefixed coreutils, or BusyBox applets can make actual tools diverge from OS names.

### 6.1. GNU tools on macOS and BSD tools on Linux

On macOS, `gsed`/`gdate`/`gstat` may be present if installed by users, though not by default. Linux can also run BusyBox or BSD utilities. **Detect actual executables/features** instead of guessing from system names.

### 6.2. Note that `coreutils` does not cover every command

GNU coreutils includes `date`, `stat`, `ls`, `sort`, `du`, etc., while `sed`, `grep`, and `find` belong to separate GNU projects. "Installed coreutils" does not prove GNU `sed`/`grep`/`find` are present.

### 6.3. Pinning a dependency is sometimes better than faking portability

If a task genuinely needs GNU `date -d` and GNU `find -printf`, **requiring GNU tools as a dependency** in the container/CI image can be cleaner than writing complex wrappers for every UNIX. Portability then comes from building a consistent environment, not writing a "universal" command string.

## 7. Practical example: `sed -i` differences

`sed` is a stream editor for transforming text. While core operations are quite portable, the **in-place edit** option `-i` is an extension with diverging syntax.

### 7.1. GNU sed

```sh
# Illustrates an operation THAT CAN MODIFY files; DO NOT run on critical files:
# sed -i 's/old/new/g' sample.txt
```

GNU `sed -i` takes an optional backup suffix depending on syntax; when no suffix is specified, it normally creates no backup. Check suffix syntax and option bundling in the target GNU sed docs.

### 7.2. BSD/macOS sed

```sh
# Illustrates an operation THAT CAN MODIFY files:
# sed -i '' 's/old/new/g' sample.txt
```

In many macOS/BSD sed versions, `-i` requires a suffix argument; an empty string means no backup. Never look only at a GNU exit `0` and assume both syntaxes are interchangeable.

### 7.3. More portable solution: stdout first, publish later

For critical operations, avoid requiring `-i` by having `sed` **only read input and write output**:

```sh
sed 's/old/new/g' source.txt
```

When a file must be updated, write output to a **safely created temporary file**, check errors, preserve metadata when required, and replace according to application lifecycle. Conceptual flow:

```text
source.txt
   |
   v
sed / transform -> isolated, safely created temp file
   |
   v
validate output + ownership/ACL/mode
   |
   v
publish / replace once contract is met
```

Never write `sed ... > source.txt` onto the same file because the shell can truncate the source before `sed` reads it. Never use a fixed temp name like `/tmp/file.$$` in a shared directory without atomic creation.

### 7.4. Regexes and escapes in `sed`

Even without `-i`, regular expressions and replacement syntax differ. Baseline POSIX `sed` uses BRE; `-E` for ERE exists on many modern systems, yet standard/implementation scope must be checked when targeting very old runtimes. Do not assume GNU `\t` works everywhere; literal tab characters may be needed when required by design.

### 7.5. Line endings and binary data

`sed` is a text-processing tool under a text contract. On CRLF files, `\r` can remain before newline, altering `$` matching and replacements. Never treat `sed -i` as a safe API for JSON, binary files, or encoding-mismatched data.

## 8. `date`: completely different option pairs

GNU `date` supports convenient parsing/formatting such as:

```sh
# GNU-style:
# date -d '2027-01-03 12:00 UTC' '+%Y-%m-%dT%H:%M:%S%z'
```

BSD/macOS `date` uses a different grammar, such as:

```sh
# BSD/macOS-style (illustrating format-based parsing):
# date -j -f '%Y-%m-%d' '2027-01-03' '+%Y%m%d'
```

**Never** mechanically translate `-d` into `-j`; each option has distinct semantics and depends on timezone, format, and parsing rules.

### 8.1. Distinguish formatting from parsing

```sh
date '+%Y-%m-%d'
```

Several `strftime` specifiers are shared across GNU/BSD, though support and behavior still depend on libc/locale. Formatting the **current time** is usually much easier to keep portable than parsing natural-language strings like "next Friday."

### 8.2. Use UTC for cross-system data exchange

```sh
# Widely supported on Unix-like systems whose date accepts -u:
date -u '+%Y-%m-%dT%H:%M:%SZ'
```

This only formats current time—it does not guarantee the system clock is accurate, change scheduler timezones, or prove data files use UTC. When timestamps carry business meaning, specify timezone and handle DST/leap seconds per contract.

### 8.3. Date parsing belongs in a timezone-aware runtime

If a workflow must add 30 days, parse timezone offsets, do calendar math, or find "last day of the month," a versioned datetime library in Python/JavaScript/.NET with a timezone database is far more reliable than chaining `date` variants through shell.

### 8.4. `%` can also be interpreted by schedulers

In some cron implementations, an unescaped `%` in a crontab command field has special meaning. That is **separate from** `date`'s format parser: when a command travels through cron, then shell, then `date`, evaluate all three parsers. Moving formatting into a script with an explicit shebang reduces errors.

## 9. `stat`: same metadata, different format options

To obtain a file's byte size:

```sh
# GNU stat:
# stat -c '%s' data.bin

# BSD/macOS stat:
# stat -f '%z' data.bin
```

Both target size, yet GNU uses `-c` for the format string while BSD/macOS commonly uses `-f`. In GNU `stat`, `-f` means **filesystem status**, not BSD `-f FORMAT`.

### 9.1. Metadata depends on object type and dereference options

Symlinks, directories, and regular files interpret size differently. Flags like `-L`/`-h`/`-F`/`-f` (where present) have varying semantics across implementations. Before building a parser, clarify whether you need **link or target** metadata, byte size or block usage.

### 9.2. Default `stat` output is for humans

```sh
stat data.bin
```

The default output includes filenames, timestamps, modes, ownership, etc., and is unstable across GNU/BSD. Prefer **specific format specifiers** supported by the verified tool or your language's filesystem API.

### 9.3. Never extract file size from `ls -l`

Fields in `ls -l` shift layout due to ACL indicators, user/group names, file types, or versions. Using `stat` or a runtime file metadata API is far clearer once the right implementation is chosen.

## 10. `grep`: basic, extended, and PCRE cannot be mixed arbitrarily

`grep` normally supports POSIX BRE by default and `-E` for extended regular expressions; GNU `grep -P` is an extension dependent on PCRE support.

| Syntax / goal | Meaning | Portability |
| --- | --- | --- |
| `grep 'abc' file` | Basic regular expression | Broad on Unix-like systems |
| `grep -F 'a.b' file` | Fixed-string search | POSIX; avoids regex metacharacters |
| `grep -E 'a|b' file` | Extended regex | POSIX ERE |
| `grep -P '\d+' file` | PCRE-like regex | Non-portable; depends on GNU build |
| `grep -r pattern dir` | Recursive search | Common, though outside baseline POSIX grep |
| `grep -o pattern file` | Print only matching portion | Common, though not in all POSIX grep editions |
| `grep --color=auto` | Highlight matches | GNU-style, non-portable |

### 10.1. When searching literal text, use `-F`

```sh
printf '%s\n' 'a.b' 'acb' | grep -F 'a.b'
```

There is no need to regex-escape `.` when searching literal strings. This reduces discrepancies across regex engines.

### 10.2. Patterns starting with `-`

```sh
printf '%s\n' '-warning' 'ok' | grep -F -e '-warning'
```

`-e` specifies a pattern—even one starting with `-`—under POSIX grep. This is safe and avoids relying on GNU `--`.

### 10.3. Input data may not be "line-oriented text"

NUL bytes, invalid UTF-8, CRLF, very long lines, or binary files can make GNU and BSD grep behave differently (e.g., reporting "binary file matches"). When machine data requires exact parsing, define encoding/framing and use a proper parser instead of relying on grep heuristics.

## 11. `find`: portable expressions vs. GNU extensions

`find` traverses directory trees and evaluates expressions on discovered paths. Many core predicates and `-exec` are in POSIX, yet not all GNU find options are universal.

### 11.1. `-maxdepth` is not a POSIX option

```sh
# Extension in GNU and some implementations:
# find . -maxdepth 1 -type f
```

Some BSD variants support it, though it is not required; on BusyBox it depends on build options. To limit traversal depth reliably across platforms, use a filesystem API or dedicated verified per-implementation adapters.

### 11.2. GNU `find -printf` is not shell `printf`

```sh
# GNU find extension:
# find . -type f -printf '%p\t%s\n'
```

Many BSD `find` implementations lack `-printf` even though the shell has `printf`. These are **two separate programs with two grammars**. When schema-structured metadata is needed, use an application API or a tool-selected adapter.

### 11.3. `-exec` avoids parsing filenames from text lists

```sh
# Read-only, prints paths:
find . -type f -exec printf 'file=%s\n' '{}' ';'
```

POSIX `find -exec command '{}' ';'` passes each pathname as an argument, avoiding whitespace splitting like naive `find | xargs`. For tools with side effects, still account for operands starting with `-` and how the command handles paths.

### 11.4. `-exec ... {} +` batches arguments

```sh
find . -type f -exec printf '%s\n' '{}' +
```

In modern POSIX, the `+` form groups multiple pathnames into one invocation; the command must support **multiple operands**. Never use it with a tool expecting a single file while assuming `;` semantics.

### 11.5. Filenames can contain newlines

POSIX filenames can contain tabs/newlines, leaving only NUL and `/` as special separators. `find -print` uses newlines, so its output **lacks safe framing** for arbitrary pathnames. When piping file lists, use NUL-delimited format when both tools support it, or pass argument lists/iterators directly via an API.

## 12. `xargs`: differences on empty input and complex filenames

`xargs` assembles input into command arguments. When stdin contains no operands, default GNU `xargs` may still invoke the command, whereas some BSD implementations behave differently.

### 12.1. `xargs -r` is not a baseline POSIX option

```sh
# GNU-style; do not run dangerous commands:
# printf '' | xargs -r printf 'example\n'
```

`-r`/`--no-run-if-empty` in GNU prevents running the command on empty input. BSD/macOS may differ in flags or defaults. For delete, publish, or request-sending commands, **never rely on `xargs` defaults**.

### 12.2. `-print0`/`-0` use NUL-delimited records

```sh
# Illustration only; requires both utilities to support the options:
# find . -type f -print0 | xargs -0 tool
```

NUL framing handles whitespace/newlines in pathnames better than line-per-entry text, though these flags are not guaranteed on very old utilities. `-0` on the consumer helps nothing if the producer still emits newlines.

### 12.3. Batching changes invocation counts

`xargs` can split large path lists across multiple batches per argv limits. If the application requires one process **per file**, use `find -exec tool '{}' ';'` or an API iterator. If the tool accepts multiple paths, `-exec ... {} +` can be cleaner than text piping.

### 12.4. You cannot "re-quote" data that already lost framing

```sh
# Fragile: spaces/newlines in pathnames break the list:
# find . -type f | xargs tool
```

Once the producer loses record boundaries, adding quotes in downstream commands cannot recover the original list.

## 13. `ls`: layout, colors, timestamps, and case sensitivity

`ls` targets human terminal reading; default output changes with TTY state, locale, OS, and options.

### 13.1. `--color` and `-G`

```sh
# GNU ls:
# ls --color=auto

# Common on BSD/macOS ls:
# ls -G
```

Both target color output with different grammars. GNU uses `LS_COLORS`, while BSD/macOS typically use `CLICOLOR`/`LSCOLORS` depending on implementation. Never parse escape sequences as data.

### 13.2. `ls -1` is still not a safe filename protocol

```sh
ls -1
```

One entry per line looks tidy, yet filenames containing newlines make record boundaries ambiguous. Use filesystem APIs or NUL-delimited formats in verified tools.

### 13.3. `ls -l` does not produce a fixed column schema

Timestamps switch between year and time; ACL/xattr indicators and user/group names vary. Scripts like `ls -l | awk '{print $5}'` easily break. For file size, use a metadata API or `stat` matching the verified GNU/BSD variant.

### 13.4. Case sensitivity depends on filesystem and directory

Linux filesystems are typically case-sensitive; macOS volumes and Windows configurations can vary. Never assume `Config.toml` and `config.toml` are always two distinct files or always the same file.

## 14. `readlink`, `realpath`, and canonical paths

GNU `readlink -f` resolves symlinks and normalizes pathnames per specific rules; on older macOS/BSD versions `-f` may be absent. `realpath` also varies in options and availability across Unix/Windows.

### 14.1. Path normalization is not string manipulation

`.`/`..`, symlinks, permissions, nonexistent path components, and working directories all influence results. Simply removing `..` via string replacement does not match OS path resolution.

### 14.2. Canonicalized paths can still change

If a directory is attacker-controlled, a symlink or pathname can change between `realpath` and the subsequent open call. For sensitive operations, use file descriptors/handles and proper policies rather than treating an absolute path string as proof of safety.

### 14.3. Choose APIs for portable paths

In cross-OS applications, a path/filesystem API in Python/.NET/JavaScript is easier to test than varied `readlink`/`realpath` binaries. Still, those APIs have specific semantics for symlink following, nonexistent paths, and permissions, so document the contract explicitly.

## 15. `du`, `df`, and sizes: different units, different metrics

### 15.1. Human-readable output should not be used for exact byte counts

```sh
du -h .
df -h .
```

K/M/G suffixes, rounding, block sizes, and locales vary across implementations. Never use `du -h | awk ...` for exact byte quotas or billing.

### 15.2. `BLOCKSIZE` and block counts can differ

`BLOCKSIZE`, `BLOCK_SIZE`, `DU_BLOCK_SIZE`, or flags like `-k` alter units on GNU/BSD under different rules. Seeing `1042` from `du` alone does not clarify whether it means KiB, filesystem blocks, or another unit.

### 15.3. Apparent size differs from disk usage

A sparse file has a large apparent length while occupying few allocated blocks. `stat` file size, `du` allocated blocks, and `df` free space **do not measure the same quantity**. In cross-platform reporting, define exact units and metrics in the output schema.

### 15.4. When exact bytes are needed, use metadata APIs

An application can query the runtime's filesystem API instead of parsing default `du` or `ls` output; still specify symlink following, concurrent file changes, and permission error handling.

## 16. `cp`, `mv`, `rm`, and `tar`: metadata is also correctness

These commands have **side effects**, so portability involves ownership, ACLs, symlinks, timestamps, and atomicity—not just option spelling.

### 16.1. `cp -a` is not a POSIX-portable mode

GNU `cp -a` means archive/preserve. BSD/macOS offer `-p` and `-R`, yet `cp -a` and `cp -pR` cannot be treated as equivalent across all metadata, resource forks, xattrs, or ACLs.

### 16.2. `mv` is not an atomic publish across every filesystem

Renaming within the same filesystem is normally atomic at the directory-entry level under OS conditions. Moving across filesystem boundaries can become copy-then-delete, losing atomicity and some metadata. Never promise atomic deployment transitions from `mv` without knowing the storage layout.

### 16.3. `rm -rf` is a dangerous way to "test compatibility"

`rm -r`/`rm -f` exist widely, yet behavior with symlinks, directory permissions, mount points, `--preserve-root`, and protected files varies. **Never test flags by deleting real data.** For destructive operations, use isolated sandbox fixtures and verify targets, scope, and rollback.

### 16.4. `tar`: GNU tar, bsdtar, and BusyBox tar

```sh
# Illustration only; do not pack/extract unreviewed archives:
# tar -cf backup.tar file1 file2
# tar -xf backup.tar
```

Compatibility also depends on archive format (ustar/pax/GNU extensions), symlink traversal, xattrs, ACLs, ownership, compression options, and path security. Untrusted archives can contain `..` or absolute path entries; enforce extraction policies preventing path traversal and overwrites.

### 16.5. Preserving data isn't enough if file permissions change

Copying scripts from Unix to Windows can strip the executable bit or alter line endings; copying sensitive configs can drop ACLs. Verify required metadata on the **target platform**, not just file existence.

## 17. `echo` and `printf`: deceptively simple output differences

`echo` commonly exists as a shell builtin or external executable. Behavior with `-n` and backslash escapes has historical differences across shells and implementations.

### 17.1. Never use `echo` to print arbitrary data

```sh
# Output may differ if DATA starts with -n or contains backslashes:
# echo "$DATA"
```

Under POSIX, `echo` behavior becomes implementation-defined in cases like a leading `-n` operand or strings containing backslashes. For dynamic data, use `printf` with an explicit format.

### 17.2. Use `printf '%s\n'`

```sh
value='-n \t literal'
printf '%s\n' "$value"
```

`%s` prints the string, while `\n` inside the **format string** emits a newline. `value` is not interpreted as a format string. This is far safer than `printf "$value"` for user-supplied input.

### 17.3. `printf` formats are not completely uniform

`%q` (shell escaping) is a feature of Bash and some implementations, **not a portable POSIX printf format**. `%b` is in POSIX printf with specific backslash-escape semantics, yet unsuitable for printing raw untrusted data when exact bytes must stay intact.

### 17.4. NUL bytes cannot live inside normal POSIX shell variables

A shell variable cannot store NUL bytes as normal string data. To transfer binary records or NUL-delimited filename protocols, use pipes/file descriptors and `-0`-capable tools/APIs rather than reading NUL into a shell variable hoping it stays intact.

## 18. `awk` and text processing: rely only on the needed subset

POSIX `awk` offers useful record/field processing, yet GNU awk (`gawk`), `mawk`, nawk, and BusyBox awk have varying extensions.

### 18.1. Record/field separators need a contract

```sh
printf 'alpha,beta\n' | awk -F ',' '{ print $1 }'
```

This illustrates a simple input format. For CSV with quoted values, embedded commas, and multiline records, `awk -F ','` is not a complete CSV parser. Use a spec-compliant CSV parser for real data.

### 18.2. GNU awk extensions

`gensub()`, `asorti()`, `FPAT`, `PROCINFO`, or certain regex modes may be missing in minimal awk builds. Writing `#!/usr/bin/awk -f` does not automatically select gawk. If specific extensions are needed, declare `gawk` and its executable path as dependencies.

### 18.3. Locale can affect numbers and sorting

In some awk versions, locale influences collation, numeric conversion, or output formatting. Never parse decimal numbers heuristically in multi-region pipelines; enforce machine formats and controlled locales.

### 18.4. Sed/awk are text tools, not universal format parsers

YAML, JSON, XML, CSV, and logs with escaped delimiters or nested structures should not be "parsed" solely by regex splitting without respecting grammar. A script can run identically on every OS and **produce wrong data everywhere**, so portable syntax never replaces schema validation.

## 19. Shell syntax: POSIX `sh` is not Bash, PowerShell, or CMD

Even when external utilities match, **different shell parsers** yield different outcomes.

| Requirement | POSIX sh/Bash | PowerShell | CMD |
| --- | --- | --- | --- |
| Environment value | `$HOME` | `$env:USERPROFILE` / `$env:HOME` depending on platform | `%USERPROFILE%` |
| Pass env to child | `NAME=value command` | `$env:NAME = 'value'` then invoke command | `set "NAME=value"` |
| Print text | `printf '%s\n' "$x"` | `Write-Output $x` | `echo %X%` |
| Chaining commands | `;`, `&&`/`||` per shell | `;`, `&&`/`||` only in certain versions | `&`, `&&`, `||` |
| Redirect stderr | `2>` | `2>` with different stream semantics | `2>` |
| Wildcards | Shell pathname expansion | Provider/cmdlet/native command behavior | Tool/Windows API per command |
| Exit status | `$?` | `$LASTEXITCODE` and `$?` | `%ERRORLEVEL%` |
| Path separator | `/` | `\` or `/` depending on provider/OS | `\` typically |

This is an **orientation table**, not 1:1 drop-in syntax. For instance, PowerShell 5.1 lacks `&&`/`||` pipeline chain operators introduced in PowerShell 7; `Write-Output` sends **objects** into the pipeline, not raw bytes like `printf`.

### 19.1. Bash `[[...]]`, arrays, and `pipefail` are not POSIX sh

```bash
#!/usr/bin/env bash
set -o pipefail

if [[ -n "${HOME-}" ]]; then
  printf 'HOME is set\n'
fi
```

This script requires Bash and must not be run via `sh script.sh` on machines where `/bin/sh` is dash or ash expecting identical semantics. For POSIX sh, use `[ ... ]` or `test` and avoid Bash-only constructs.

### 19.2. `source` and `.`

```sh
# POSIX shell dot command:
. ./settings.sh
```

`source` is a common Bash builtin, whereas `.` is the POSIX spelling to execute a file in the current shell. **Both execute code**, not passive data parsing; never dot-source untrusted files.

### 19.3. Quoting differs, especially across nested parsers

In POSIX shells, single quotes preserve most characters literally; in PowerShell, single-quoted strings are also literal strings under PowerShell syntax yet pass native command argv differently; CMD uses complex `"`, `%`, and delayed expansion `!` rules.

Never copy a nested-quote command across Bash, PowerShell, and CMD by changing only path separators.

### 19.4. `#!/usr/bin/env bash` needs the executable in the right place

Shebangs depend on OS and invocation method; `/usr/bin/env` or `bash` may be missing in BusyBox images. Windows CMD does not process Unix shebangs like a Unix kernel. Document the exact interpreter and test with the real target shell.

## 20. PowerShell pipelines: objects vs. text lines

PowerShell cmdlets normally pass **objects** down the pipeline, whereas Unix native tools normally pass **byte streams**. This is a fundamental difference in output.

### 20.1. `Get-ChildItem` is not GNU `ls`

```powershell
Get-ChildItem -LiteralPath .
Get-ChildItem -LiteralPath . -File |
    Select-Object Name, Length
```

`Get-ChildItem` emits file/directory objects with properties (per provider), which the formatter renders as screen columns. The displayed columns **are not** the full object. `Select-Object` picks properties for the pipeline.

### 20.2. The `ls` alias does not guarantee Unix flags

```powershell
Get-Command ls -All
Get-Alias ls -ErrorAction SilentlyContinue
```

If `ls` aliases `Get-ChildItem`, GNU options like `--color=auto` and `-la` lack their Unix contract. In PowerShell, use **full cmdlet names** in shared scripts to avoid alias/external conflicts.

### 20.3. `Format-Table` is for display, not schema export

```powershell
# For humans:
Get-Process | Format-Table ProcessName, Id

# Select object properties for further processing:
Get-Process | Select-Object ProcessName, Id
```

Once `Format-Table` emits formatting records, downstream commands no longer see the original business objects. Never put `Format-Table` mid-pipeline and then try to read properties like `Length` or `Id`.

### 20.4. JSON export needs property selection and single-item handling

```powershell
Get-ChildItem -LiteralPath . -File |
    Select-Object Name, Length |
    ConvertTo-Json -Depth 4
```

JSON output depends on pipeline input shape, version, and options; a single-item result can take a different shape depending on version/input. If downstream requires an array even for one item, design an explicit output contract and test zero, one, and multiple items.

### 20.5. Native command output reverts to string/byte handling

```powershell
& 'C:\Windows\System32\where.exe' 'python'
```

When PowerShell invokes a native executable, argument passing, stdout/stderr decoding, encoding, and exit status differ from cmdlet pipelines. In PowerShell 7, native argument passing evolved across releases; never apply one quoting workaround blindly to all PowerShell versions.

### 20.6. PowerShell errors differ from Unix exit statuses

A cmdlet can emit a **non-terminating error** while the pipeline continues; native executables set `$LASTEXITCODE`. Distinguish `$?` (PowerShell Boolean success indicator), `$LASTEXITCODE`, and exception handling. Never rely solely on red console messages to judge automation success.

## 21. Windows CMD and confusingly named commands

CMD has builtins and Windows executables that share names with Unix utilities.

| Name / idea | CMD/Windows | Unix/POSIX-like |
| --- | --- | --- |
| `dir` | CMD builtin listing directory | Not a standard POSIX utility |
| `find` | Windows `find.exe` searches lines for strings | Unix `find` traverses filesystems |
| `sort` | Windows `sort.exe` with its own option conventions | POSIX/GNU/BSD `sort` |
| `where` | Windows `where.exe` finds matching executables/paths | Common Unix `which`, different contract |
| `type` | CMD builtin printing file contents | Bash `type` for command lookup |
| `copy` | CMD builtin copying files | Unix `cp` |
| `del` | CMD builtin deleting | Unix `rm` |
| `set` | CMD environment command | POSIX shell `set` modifies variables/options |
| `for` | CMD loop grammar | Different POSIX shell `for` grammar |

### 21.1. Never translate CMD and Bash scripts by search-and-replace

```bat
@echo off
set "APP_ENV=dev"
echo %APP_ENV%
```

```sh
APP_ENV=dev
export APP_ENV
printf '%s\n' "$APP_ENV"
```

Same intent, different parser, quoting, expansion, and scope. In CMD batch, block-time `%VAR%` expansion and delayed `!VAR!` expansion evaluate variables at different times; you cannot just swap `%` for `$`.

### 21.2. Windows `find.exe` does not traverse filesystems

```bat
rem Windows find.exe searches for strings inside text:
echo hello | find.exe "ell"
```

Never translate Unix `find . -type f` into `find.exe . -type f`: Windows `find.exe` serves a different purpose. In PowerShell, `Get-ChildItem -Recurse -File` is closer to file traversal, still with provider/permission differences.

### 21.3. `where.exe` does not prove command resolution in PowerShell

```powershell
Get-Command python -All -ErrorAction SilentlyContinue
where.exe python
```

`Get-Command` checks aliases/functions/cmdlets/applications; `where.exe` searches filesystem executables under Windows rules. Both results can differ and must be interpreted at their respective layers.

### 21.4. `PATHEXT` and command lookup

CMD/Windows resolves executable extensions such as `.EXE`, `.CMD`, `.BAT` via environment and APIs. `tool` may resolve `tool.cmd` while a POSIX shell resolves extensionless `tool`. Inspect the real executable and protect PATH directories from untrusted writes.

### 21.5. Windows paths differ from Unix shell conventions

`C:\Work\Report.txt`, `\\server\share\folder`, and `D:relative\file` have distinct semantics. `D:relative\file` is not necessarily an absolute path to the root of drive D. For portable path handling, use a path library instead of ad-hoc `\` or `/` string concatenation.

## 22. Locale: same command, different order and formatting

Locale affects character classification, collation, dates/times, message language, and number representation. A script that fails to configure locale explicitly may inherit defaults from interactive sessions, SSH, cron, or containers.

### 22.1. A `sort` example

```sh
printf '%s\n' 'a' 'B' 'á' | sort
```

Sort order can differ between the `C` locale and natural-language locales. Never build a cross-platform contract on intuition about "which letter comes first."

### 22.2. Choosing locale for stable ordering

```sh
printf '%s\n' 'a' 'B' 'á' | LC_ALL=C sort
```

In POSIX-like shells, prefixing `LC_ALL=C` sets locale for that command's process. This helps when byte-oriented collation is desired on supporting POSIX systems; however, **it does not sort UTF-8 text in natural human language order** and does not fix file encoding.

### 22.3. Understand locale precedence

Across POSIX locale categories, a non-empty `LC_ALL` normally overrides `LC_*` variables and `LANG`. Setting `LC_COLLATE=C` while the process already has a different `LC_ALL` may not produce the expected sort order.

### 22.4. `C` is more universally available than `C.UTF-8`

`C`/`POSIX` has broad standards backing. `C.UTF-8` is common, though not guaranteed in every OS/container. If an app needs UTF-8 and specific collation, verify both locale availability and encoding contracts.

### 22.5. Error message text is not an API

Tools like `grep`, `date`, or `ls` can print localized messages. Never parse `"No such file"` or `"Permission denied"` with fixed substrings across locales. Use exit statuses/error codes and structured APIs whenever possible.

### 22.6. Decimal punctuation and date formatting

A utility may format numbers with locale-specific decimal separators, or `date` may emit localized month names. For machine-to-machine formats, use invariant-culture numbers or standard JSON encoders, and timestamps with explicit timezone/offset.

## 23. Timezone and system clock: format is not the event

### 23.1. Local time and UTC

```sh
date '+%Y-%m-%d %H:%M:%S %z'
date -u '+%Y-%m-%dT%H:%M:%SZ'
```

These formats are common across Unix `date` implementations, yet output still reflects system clock and utility parsing. `-u` selects UTC for `date` without altering other processes or schedulers.

### 23.2. `TZ` may not affect every tool identically

Runtimes, libc, and platform APIs consult timezone configurations differently. `TZ=UTC0` is a POSIX-like convention, not a guarantee that Windows PowerShell and all .NET apps follow identical rules. Verify the runtime's timezone API.

### 23.3. DST breaks local-timestamp string comparisons

A local hour can be skipped or repeated during seasonal clock changes. For logs and data joins, store UTC/offsets and define the business timezone; avoid treating `2027-11-07 01:30` as an unambiguous instant in a DST-observing zone.

### 23.4. `date` output differs from cron scheduling

Some cron implementations interpret `%` in command fields before passing strings to the shell and `date`. Never treat `date` output in a terminal as proof that a cron expression fires at the expected time across DST rules.

## 24. Encoding, BOM, and line endings change across environments

Differences affect not only displayed text, but raw byte representation as well.

### 24.1. Unix LF and Windows CRLF

```text
LF:    0A
CRLF:  0D 0A
```

A CRLF file run under Linux Bash can put `\r` into a shebang interpreter path or break string comparisons. A CMD batch file authored with Windows conventions can also misbehave if line endings or encoding are incompatible.

### 24.2. UTF-8 BOM can break shebangs

A file starting with a UTF-8 BOM (`EF BB BF`) does not start with `#` of `#!`; on Unix, the kernel will fail to recognize the shebang at byte 0. Some shells/interpreters handle BOMs specially, yet **never rely** on automatic BOM stripping for executable scripts.

### 24.3. PowerShell 5.1 and 7 have different default encodings

Windows PowerShell 5.1 often defaults to UTF-16LE with BOM for `Out-File`/`>` and varies by cmdlet; PowerShell 7+ generally favors UTF-8 without BOM. Never assume a file created with `>` in both editions shares identical bytes.

### 24.4. Specify encoding explicitly when contracted

```powershell
# Example writing a test file; has side effects creating/overwriting file:
# 'example' | Set-Content -LiteralPath './output.txt' -Encoding UTF8
```

Note that `-Encoding UTF8` in Windows PowerShell 5.1 can emit a BOM, whereas PowerShell 7 treats it as UTF-8 without BOM. When **consistent UTF-8 without BOM** is required, use an API/option explicitly supported in the target version and verify exact bytes.

### 24.5. Native output and console encoding

A Windows native executable may emit bytes in an OEM/ANSI code page, UTF-8, or another encoding; PowerShell/terminals decode using their own settings. Changing terminal fonts does not alter file bytes; changing `LANG` does not convert non-UTF-8 data into UTF-8.

### 24.6. Never parse binary data as text lines

When files contain NULs, invalid text, truncated multi-byte sequences, or protobuf/zip payloads, `grep`/`sed`/`awk` may report binary data or behave inconsistently. Define file types and use binary-safe parsers.

## 25. Filenames, spaces, tabs, newlines, and NUL: designing record framing

A file path is not necessarily "a single word without spaces." On POSIX, filenames can include many tricky characters including newlines; on Windows, naming rules, reserved names, and path prefixes differ.

### 25.1. Quoting preserves a single argument

```sh
file='./Quarterly report 2027.txt'
printf 'name=%s\n' "$file"
```

`"$file"` ensures a POSIX shell passes the value as **one argument**. Yet quoting does not make a path trusted, guarantee existence or permissions, or prevent injection if interpolated into another language like SQL, regex, or remote shell code.

### 25.2. "One name per line" fails for arbitrary POSIX paths

```sh
# Do not treat this output as a completely safe filename list:
# find . -type f -print
```

A filename containing a newline spans multiple lines. If downstream needs an exhaustive path list, use a listdir/iterator API or NUL-delimited framing when both tools support it.

### 25.3. Avoid `for f in $(ls)`

```sh
# Anti-pattern (do not use):
# for file in $(ls); do
#   printf '%s\n' "$file"
# done
```

Command substitution strips trailing newlines and loses framing, followed by word splitting and pathname expansion. Quoting the command substitution cannot restore the original file list.

### 25.4. Globbing differs when nothing matches

In POSIX-like shells, an unmatched wildcard may stay literal; Bash `nullglob`/`failglob` alter behavior if enabled. PowerShell, CMD, and application argument expansion differ. Never assume `*.log` always expands to an empty list when no matching files exist.

### 25.5. Displayed ASCII text is not the whole path

Filenames with leading/trailing whitespace, control characters, or Unicode normalization differences can look identical in a terminal while differing in bytes/code points. Use proper APIs and escaped/quoted logging; never rely on colored/columnar `ls` output as a canonical identifier.

## 26. Path separators, drive roots, and working directory

### 26.1. Relative paths depend on cwd

```sh
pwd
printf 'target=%s\n' './config/settings.ini'
```

In CI, cron, SSH, and services, cwd can differ from an interactive shell. A script located in `/opt/app/bin` does not automatically have `/opt/app/bin` as cwd; use absolute paths or resolve explicitly relative to script/project root.

### 26.2. Windows drive-relative paths are not absolute paths

```text
C:\Reports\2027\out.txt    # absolute on drive C
C:Reports\out.txt          # drive-relative per Windows semantics
\\server\share\report.txt  # UNC path
```

Prepending `C:` to a relative path is not equivalent to prepending `C:\`. In PowerShell, provider paths also include `HKLM:\` and `Env:\`, which are not filesystem paths at all.

### 26.3. Case folding and Unicode normalization

Case sensitivity and Unicode normalization depend on filesystem/configuration. Never rely on Windows typically being case-insensitive by lowercasing all paths; on Linux that can point to a different file.

### 26.4. `:` and `;` separators in PATH

On most POSIX systems, PATH entries are separated by `:`; Windows uses `;`. Sending a PATH from Windows to Linux over SSH does not yield an equivalent toolchain. PATH may contain untrusted directories; verify lookups against the target runtime.

### 26.5. Tilde and environment expansion differ

`~` is expanded by POSIX-like shells in certain contexts, not by every tool's path API. PowerShell has its own provider/path tilde semantics; CMD does not use `~` for home in the same way. When an API takes a path string, do not assume shell expansion runs automatically.

## 27. Exit statuses, stderr, and pipeline semantics are part of portability

### 27.1. `$?` in sh/Bash is the last exit status

```sh
# Read-only, illustrating status:
printf 'ok\n'
status=$?
printf 'status=%s\n' "$status"
```

In POSIX shells, `0` usually indicates success, while nonzero depends on the utility. Never hard-code that `grep` code 1 is always a "system error": for grep, 1 usually means **no match**, while errors use other codes per implementation.

### 27.2. `pipefail` is absent from traditional POSIX sh

```bash
#!/usr/bin/env bash
set -o pipefail

# Illustrative pattern:
false | cat
printf 'pipeline status=%s\n' "$?"
```

In Bash, `pipefail` changes pipeline status computation to expose failing earlier stages. POSIX sh does not guarantee `pipefail` across all systems; never run a Bash script under `/bin/sh` expecting that option to exist.

### 27.3. Redirections are order-sensitive

```sh
# Illustration only:
# command > output.log 2>&1
# command 2>&1 > output.log
```

These two redirection sequences are not equivalent because file descriptors are duplicated in order. POSIX-like shells share this ordering rule, whereas PowerShell has its own stream model and encoding; never assume Bash redirections translate byte-for-byte into PowerShell.

### 27.4. PowerShell `$?` vs. `$LASTEXITCODE`

```powershell
# Pattern for a real native executable in a test environment:
# & 'C:\Tools\report.exe'
# $code = $LASTEXITCODE
```

`$?` is PowerShell's Boolean success indicator; `$LASTEXITCODE` records the numeric native exit code under applicable conditions. PowerShell cmdlets also have terminating and non-terminating errors; use `try/catch`/`-ErrorAction Stop` as needed.

### 27.5. CMD has expansion-time pitfalls

```bat
@echo off
echo hello
echo %ERRORLEVEL%
```

Inside batch parenthesized blocks, `%ERRORLEVEL%` may expand when the parser reads the whole block before commands execute; delayed expansion has its own rules and can strip `!` from data. For robust exit logic, avoid assuming CMD and Bash share evaluation timing.

### 27.6. Tool exit status does not replace schema validation

A native executable can exit `0` while emitting warnings or empty fields; a command like `grep` can exit `1` as a valid business outcome. Explicitly define **success/failure/empty result** per tool and validate output before downstream consumption.

## 28. Feature detection instead of guessing from OS names

A script might branch on `uname -s`, yet OS name alone does not identify which utility PATH actually resolves.

### 28.1. Checking presence

```sh
if command -v sed >/dev/null 2>&1; then
    printf 'sed is available\n'
else
    printf 'sed missing\n' >&2
fi
```

This checks command lookup in the **current shell**, without proving `sed -i` or `sed -E` is supported.

### 28.2. Separate utility lookup from option checking

A feature probe should:

- Use **small fixtures containing no real data**.
- Avoid running `rm`/`mv`/`sed -i` against user files.
- Check both exit code **and** output/postconditions.
- Enforce a timeout if the tool might hang.
- Avoid relying on localized error message strings.
- Only run reviewed probes when the environment allows execution.

### 28.3. Example read-only probe for a format option

On POSIX environments with `stat`:

```sh
# Illustration: the two variants lack a shared contract.
# GNU: stat -c '%s' ./sample.txt
# BSD: stat -f '%z' ./sample.txt
```

Test against a **dedicated fixture file** and compare output against the known byte count. Never test only whether the command exits 0: a flag can mean something completely different and still succeed.

### 28.4. When probing isn't feasible, declare dependencies explicitly

If a tool requires `GNU sed >= version X` or PowerShell 7+, the cleanest approach is **checking upfront and failing clearly**. Avoid patching every platform with fallbacks that produce different side effects while silently exiting 0.

### 28.5. Do not treat version banners as stable APIs

`date --version` often identifies GNU date, whereas BSD date may reject it. Version output can also be altered by wrappers/custom builds. Good feature detection checks the **required behavior**, not merely whether `"GNU"` appears in stdout.

## 29. Defaults also depend on environment and startup configuration

A command may receive settings from:

- `PATH` and lookup precedence.
- `HOME`/`XDG_CONFIG_HOME`/`APPDATA` or tool-specific config paths.
- Locale `LANG`/`LC_*`.
- Timezone `TZ` and OS time settings.
- `PAGER`/`EDITOR`/`VISUAL` for interactive programs.
- `TERM`/TTY detection for colors, progress bars, and layout.
- `BLOCKSIZE`/`BLOCK_SIZE` for certain disk utilities.
- Aliases/functions/shell options and profiles.
- User/system config files and wrapper script flags.
- Project-specific environments, version managers, and package installations.

### 29.1. Cron and remote SSH do not automatically inherit developer profiles

Non-interactive automation can have different PATH, HOME, locale, and cwd than a login terminal. `python` in an interactive shell may point to a venv, while cron calls system Python. `date` can format differently over SSH if the server locale differs from local.

### 29.2. TTY detection is a noisy default

Many tools enable colors, progress spinners, or multi-column tables when stdout is a terminal. The same command piped to a file emits different output. For machine-readable output, pass explicit no-color/no-progress flags when supported and never parse ANSI escapes.

### 29.3. "No output" does not prove it didn't run

A command may write to stderr, syslog/journal, files, or a logging service; programs also buffer stdout until exit. Inspect exit status, I/O policies, and postconditions to distinguish execution failure from output routing.

### 29.4. An undocumented default is an implicit dependency

If a script depends on "`sort` uses my machine's locale," "`find` supports `-printf`," "PowerShell redirect writes UTF-8," or "`ls` outputs one column," it relies on **an undeclared default**. Turn assumptions into explicit options, contracts, and tests.

## 30. Designing a reproducible CLI contract

A cross-platform project should document **its exact compatibility scope** and the properties kept stable.

### 30.1. Sample "environment contract"

```text
Project: example-report
Targets:
  - Ubuntu container (pinned image/digest)
  - macOS runner (documented version and utility set)
  - Windows PowerShell 7 on managed runner

Command contract:
  - Input: UTF-8 without BOM, LF line endings
  - Data format: JSON with documented schema
  - Timestamp: UTC ISO 8601 with explicit Z/offset
  - Paths: caller supplies absolute input/output paths
  - Exit: 0 success, nonzero documented failure
  - Output: stdout JSON only; diagnostics on stderr
  - No interactive prompts or ANSI color in machine output

Utilities:
  - Do not rely on GNU-only sed/date/find options
  - If a GNU-only feature is essential, pin the tool
  - Do not parse ls/df/ps human-readable column output
```

This is an **example contract**, not a mandatory standard. Real projects must specify runtime versions, dependency sources, permissions, test fixtures, and deployment steps.

### 30.2. Separate OS command wrappers when semantics aren't equivalent

If retrieving file size must run on GNU, BSD, and Windows, you can build three adapters:

```text
common interface: get_size_bytes(path) -> integer or typed error

GNU adapter     -> GNU stat -c '%s' / file API
BSD adapter     -> BSD stat -f '%z' / file API
Windows adapter -> .NET FileInfo.Length / file API
```

The shared interface specifies symlink following, missing files, integer overflow, and access denied. Adapters can be tested independently rather than "guessing flags" in production.

### 30.3. Use compatible utilities only when they fit the requirement

To print a text line, POSIX `printf '%s\n'` is simple. For timezone arithmetic, JSON parsing, or ACL migration, never glue together `grep`/`sed` just to keep a script "pure POSIX"; use a library with a clear contract and pinned version.

### 30.4. Tool version managers do not lock everything down

A Python venv or Node version file does not standardize GNU/BSD `date`, locale, `tar`, or filesystem semantics. A pinned container image helps more, yet package sources, host mounts, kernel, and runtime settings still require verification.

### 30.5. Never measure success solely by shell exit 0

Test scenarios should check output bytes/schema, ordering, timestamps, permissions, status, stderr, and side effects. A command can exit `0` while writing UTF-16LE instead of UTF-8 or sorting under the wrong locale.

## 31. Cross-platform test matrix for CI

No single `shellcheck` run or single runner proves a program works across all platforms.

### 31.1. Dimensions to include in the test matrix

| Dimension | Suggested values | Reason |
| --- | --- | --- |
| OS | Linux, macOS, Windows | Differing runtimes/paths/permissions |
| Shell | POSIX sh, Bash, PowerShell | Differing parsers and exit handling |
| Utility suite | GNU, BSD, BusyBox | Differing option/format availability |
| Encoding | UTF-8 no BOM, BOM, CRLF/LF | Parser/file bytes |
| Locale | C, available UTF-8 locale | Sorting/numeric/date |
| Timezone | UTC and a DST-observing zone when relevant | Calendar logic |
| Input names | Spaces, leading `-`, Unicode, newline if POSIX | Quoting/framing |
| Input cardinality | 0, 1, multiple records | Empty behavior/JSON shape |
| Streams | TTY, redirected, piped | Color/format/buffering |
| Identity | Normal user, service account | File permissions |
| Working directory | Project root and another directory | Relative path bugs |
| Environment | Minimal PATH and developer-like PATH | Hidden dependencies |

### 31.2. Test matrix must follow the use case

You do not need the full Cartesian product if cost is prohibitive. Pick combinations that **have broken before, carry high risk, or represent implementation differences**. For instance, if an app runs only in pinned Linux containers, macOS tests may be unneeded; yet BusyBox vs. GNU could be crucial.

### 31.3. "Fresh environment" tests catch hidden dependencies

A clean runner with minimal PATH and no aliases/profiles exposes scripts relying on local developer configuration. A job passing on a Mac with `gsed` installed can fail on a fresh Mac without `gsed`.

### 31.4. Never use actual production data to test destructive commands

For `sed -i`, `rm`, `tar -xf`, `cp`, or `mv`, create isolated fixtures inside a test workspace with clear ownership/permissions. Never test features by mutating/deleting user files, HOME, `/etc`, or remote data.

### 31.5. Golden files must specify bytes and schema

An expected-output text file with differing CRLF/BOM can fail tests on Windows even when logical records match. Specify which tests compare **exact bytes**, which parse JSON and compare **logical values**, and which check permissions or timestamps. Never normalize everything blindly and mask real bugs.

### 31.6. Test zero, one, and many outputs

A program processing one filename might return an object, while multiple filenames return an array. In PowerShell, serialization can change shape based on item count; in `xargs`, empty input can still run a command. Test all three cardinalities plus error paths.

## 32. Playbook when the same command yields different output

### Step 1 — Determine where the job actually executes

Record OS, architecture, shell/process, interactive vs. non-interactive, cwd, runtime, and container/CI context. Never treat a local terminal as proof if the failure happens in a service.

### Step 2 — Locate the exact program

In POSIX/Bash:

```sh
command -v date
command -v stat
command -v sed
```

In PowerShell:

```powershell
Get-Command date,stat,sed -All -ErrorAction SilentlyContinue
```

In CMD:

```bat
where.exe date
where.exe stat
```

These commands only observe command lookup. Some names may be builtins/aliases not listed identically; interpreter and PATH must be checked separately.

### Step 3 — Read help/version for that specific implementation

Just because GNU `sed --version` prints useful output does not mean BSD `sed` understands it. Use `man`, `Get-Help`, `/?`, or platform-specific docs rather than copying examples from a different tool.

### Step 4 — Run a read-only probe with known data

Create a sentinel input in a sandbox or use a `printf` pipeline writing no files to verify options/formats. Inspect both exit status and **output contents**, not just error text.

### Step 5 — Compare locale, timezone, encoding, and TTY

If output differs in decimal separators, sort order, timestamps, or colors, inspect `LC_ALL`/`LANG`/`TZ`, encoding, console/PTY, and tool defaults. Avoid changing machine-wide locale; prefer **command/job-scoped** configuration.

### Step 6 — Compare file/path semantics

Check cwd, path separators, filename casing, symlinks, mounts, permissions, and CRLF. Distinguish a missing file from inability to traverse a directory.

### Step 7 — Verify exit codes and streams

Check which status the program returns, where stdout/stderr go, whether pipelines mask errors, and whether PowerShell native commands inspect `$LASTEXITCODE` properly.

### Step 8 — Fix using one of three strategies

1. Use the **commonly supported subset** of the utility if sufficient.
2. Build a dedicated adapter for the detected implementation.
3. Pin the tool/runtime (container/runner) and declare the dependency if specialized features are required.

### Step 9 — Re-verify in the exact failing environment

Run tests on the target OS/shell/utility, checking output contracts and failure modes. Document the minimal fix addressing the root cause rather than pushing untested flags into production.

## 33. Applied scenarios

### 33.1. macOS CI fails on `sed -i`

**Observation:** Script on Ubuntu:

```sh
# sed -i 's/debug=false/debug=true/' config.ini
```

fails with an option error on macOS.

**Likely cause:** GNU/BSD `sed -i` grammar differences.

**Fix:** Use a utility-specific adapter, or stream-to-temp then validate/publish per lifecycle. Test strictly on fixtures, verify backups/ACLs, and never truncate input.

### 33.2. Timestamp report shifts across timezones

**Observation:** Developer runs `date` and sees today's date; a UTC cron runner creates filenames labeled "yesterday" relative to the business timezone.

**Cause:** Scheduler timezone, process `TZ`, DST timing, or output formatting differences.

**Fix:** Choose an explicit business timezone/UTC contract and compute business dates with an appropriate library. Never force `date -u` assuming business day equals UTC day.

### 33.3. Sort differs between Alpine and macOS

**Observation:** A list containing uppercase/lowercase letters and Vietnamese diacritics sorts differently across jobs.

**Cause:** Locale/collation and implementation differences.

**Fix:** If byte-like ordering is wanted, set `LC_ALL=C` for that step. If natural Vietnamese linguistic sorting is needed, use a collation library with an explicit version/locale instead of claiming byte sort is equivalent.

### 33.4. Windows job produces a log file unreadable by a UTF-8 parser

**Observation:** Windows PowerShell 5.1 script redirects output with `>`; Linux parser assumes UTF-8 without BOM.

**Cause:** Output file may be UTF-16LE/BOM depending on cmdlet/PowerShell version.

**Fix:** Specify encoding via supporting APIs/tools, test exact bytes on both PowerShell 5.1 and 7 when both are targeted, rather than judging by "looks right on screen."

### 33.5. Minimal container lacks GNU `find -printf`

**Observation:** Docker image uses BusyBox, and `find ... -printf` fails.

**Cause:** Different tool suite, not because Linux "lacks `find`."

**Fix:** Use POSIX `-exec` + a proper metadata API, or pin/install GNU findutils in a managed image if `-printf` is required. Never install packages ad-hoc at runtime inside production jobs.

### 33.6. `Get-ChildItem` emits objects while a pipeline expects `awk` text

**Observation:** A PowerShell user pipes `ls` to a Unix tool and tries to parse columns like GNU `ls -l`.

**Cause:** `ls` is a cmdlet alias, and the pipeline carries objects/formatting with different semantics.

**Fix:** Select properties and serialize with an explicit schema before calling native tools, or keep processing in PowerShell with objects. Never treat the `ls` alias as the GNU CLI.

## 34. Scenario exercises with answers

**Instructions:** Exercises primarily require **predicting, classifying, and explaining**. You do not need to change machine-wide PATH, run `rm -rf`, overwrite configs, or install real packages. If verifying practically, use only dummy data inside an authorized sandbox workspace.

### Exercise A — Is the same command name enough?

Machine A and B both run `date` yet emit different output.

**Answer:** No; you need the utility implementation/version, option grammar, locale, timezone, and process environment. Sharing a command name does not guarantee format or semantic equivalence.

### Exercise B — Will a POSIX script from Ubuntu surely run on macOS?

The script uses `sed -i`, `date -d`, and `find -printf`.

**Answer:** No. Those are GNU extensions or options differing from BSD/macOS; a script is not portable to the common POSIX subset merely because it uses `#!/bin/sh`.

### Exercise C — Is `sed -i` identical between GNU and BSD?

```sh
# GNU-style:
# sed -i 's/a/b/' sample.txt
```

**Answer:** No. Many macOS/BSD sed builds require a suffix argument for `-i` (typically `-i ''` for no backup). For important files, use staging/validation and preservation policies.

### Exercise D — Why never run `sed ... > same-file`?

**Answer:** The shell can open/truncate the output file before `sed` reads input, destroying data. Use a safely created separate temporary file, validate, and publish.

### Exercise E — Is `date -d` a mandatory POSIX date option?

**Answer:** No; GNU `date -d` is common, while BSD/macOS use other parsing flags such as `-j`/`-f` depending on version. For complex calendar math, use a contracted datetime library.

### Exercise F — GNU `stat -c` and BSD `stat -f`

GNU command:

```sh
# stat -c '%s' data.bin
```

**Answer:** Do not copy verbatim to BSD. macOS/BSD typically use `stat -f '%z'` for size; GNU `-f` has a completely different meaning. Build an adapter/test for the real utility.

### Exercise G — Filename starting with `-`

You need to process a file named `-report.txt`.

**Answer:** Do not pass the bare name after options if the parser might read it as a flag. Use `./-report.txt`, or `--` if the utility supports it; still validate path and permissions.

### Exercise H — Is `--` standard for every program?

**Answer:** No. It is a widespread convention, yet some tools/custom CLIs do not support it; check the target command's grammar.

### Exercise I — `ls --color=auto` on macOS

**Answer:** Not guaranteed valid. BSD/macOS `ls -G` is the usual color flag, though neither is a portable API for machine-readable output.

### Exercise J — Should you parse file size via `ls -l | awk '{print $5}'`?

**Answer:** Fragile with respect to format, locale, file types, and metadata. Use a file metadata API or a contracted `stat` adapter.

### Exercise K — Is `ls -1` an unconditionally safe path list?

**Answer:** No. POSIX filenames can contain newlines, making one-file-per-line formatting ambiguous.

### Exercise L — Is `find -maxdepth` a standard POSIX option?

**Answer:** No. GNU and some BSD/BusyBox builds may support it, yet baseline POSIX find does not guarantee it.

### Exercise M — Does `find -printf` work on BSD find?

**Answer:** Not by default. It is a GNU find extension; use an API or explicit adapter.

### Exercise N — Why is `find -print | xargs tool` fragile?

**Answer:** Spaces/tabs/newlines in names break argument boundaries. Use `-exec` or NUL framing when both utilities support it.

### Exercise O — What does `xargs -r` mean on GNU?

**Answer:** Typically prevents invoking the command on empty input; not portable across all `xargs`. For side effects, handle empty input explicitly.

### Exercise P — If a command takes one file, is `-exec ... {} +` safe?

**Answer:** Not necessarily. `+` can pass **multiple paths at once**; if the tool accepts only one path, use `;` per file or an API iterator.

### Exercise Q — `grep -P` on BusyBox

**Answer:** Not available by default. If ERE or fixed strings suffice, use `grep -E`/`grep -F` per requirement. If PCRE is mandatory, pin the dependency.

### Exercise R — Search pattern starting with `-`

```sh
printf '%s\n' '-warning' 'ok' | grep -F -e '-warning'
```

**Answer:** `-e` separates the pattern from options so `-warning` is not parsed as flags; `-F` searches literal text.

### Exercise S — Can `echo "$DATA"` print differently across two shells?

**Answer:** Yes, especially when `DATA` begins with `-n` or contains backslashes. Use `printf '%s\n' "$DATA"` to print literal values and an explicit newline.

### Exercise T — Is `printf "$DATA"` safe when `DATA` is user-supplied?

**Answer:** No; the value can be interpreted as a format string. Use fixed format `printf '%s\n' "$DATA"`.

### Exercise U — Is `printf %q` POSIX?

**Answer:** No; shell-escaping `%q` is a feature of Bash and some implementations, not a portable POSIX printf format.

### Exercise V — Does `awk -F ','` parse CSV accurately?

**Answer:** Only for simple inputs; CSV with quoted fields, embedded commas, and multiline records needs a proper CSV parser.

### Exercise W — Does GNU awk `gensub()` exist in every awk?

**Answer:** No. `gawk` extensions are not guaranteed in `mawk`/`nawk`/BusyBox awk. If `gawk` is needed, state the dependency clearly.

### Exercise X — Why does Linux `sort` differ from macOS?

The list `a, B, á` sorts differently.

**Answer:** Likely due to `LC_COLLATE`/`LC_ALL`, collation rules, or differing implementations. For machine byte-order sorting, consider `LC_ALL=C` on that command.

### Exercise Y — Does `LC_ALL=C sort` sort Vietnamese linguistically?

**Answer:** No. `C` gives byte-level ordering under POSIX, not Vietnamese linguistic collation.

### Exercise Z — Is `C.UTF-8` always installed in containers?

**Answer:** No. `C`/`POSIX` are more universally present; environments needing UTF-8 must check the actual locale/runtime.

### Exercise AA — `.sh` file works in Windows WSL yet fails on Linux

The file has CRLF and shebang `#!/bin/sh`.

**Answer:** The CR byte can corrupt the interpreter path or affect parsing. Normalize line endings per script contract and inspect encoding/BOM.

### Exercise AB — PowerShell 5.1 writes logs and PowerShell 7 reads differently

**Answer:** Default encodings differ across cmdlets/redirections, such as UTF-16LE/BOM vs. UTF-8 no BOM. Specify encoding explicitly and inspect bytes.

### Exercise AC — What problem does a UTF-8 BOM before `#!` cause?

**Answer:** Unix kernels expect the shebang at byte 0; a BOM shifts `#!` away from the start. Omit BOM from executable scripts needing shebangs.

### Exercise AD — What is `ls` in PowerShell?

**Answer:** Usually an alias for `Get-ChildItem`, not GNU/BSD `ls`; verify via `Get-Command ls -All`.

### Exercise AE — Why avoid piping `Format-Table` into object parsers?

**Answer:** `Format-Table` produces formatting records for display rather than preserving business object properties. Use `Select-Object` or property projection prior to serialization.

### Exercise AF — How does CMD `find.exe` differ from Unix `find`?

**Answer:** Windows `find.exe` searches text for strings; Unix `find` traverses filesystems. Matching names do not mean matching capabilities.

### Exercise AG — Is `where` in PowerShell definitely `where.exe`?

**Answer:** No; `where` may alias `Where-Object`. Use `where.exe` to target the Windows executable explicitly, and `Get-Command` to inspect resolution.

### Exercise AH — Does `set -o pipefail` run under POSIX sh?

**Answer:** Not guaranteed. It is a familiar Bash extension; identify the shell or handle per-stage status portably.

### Exercise AI — Do CMD `%VAR%` and PowerShell `$env:VAR` substitute purely like text?

**Answer:** No. Expansion timing, scope, quoting, and parsers differ. In particular, CMD batch blocks can expand variables early.

### Exercise AJ — Are `Get-ChildItem` output and native `ls` output identical?

**Answer:** No. The cmdlet emits objects; native `ls` emits text bytes. Use object properties/APIs or an explicit output schema.

### Exercise AK — Is `mv` across two filesystems still atomic?

**Answer:** You cannot promise same-filesystem rename atomicity; it can become copy-then-delete and affect metadata. Verify storage semantics.

### Exercise AL — A sparse file has large `stat` size yet small `du`

**Answer:** `stat` typically reports apparent length, while `du` measures disk allocation per utility/filesystem; they measure different metrics.

### Exercise AM — CI job exits 0 yet output contains BOM breaking the parser

**Answer:** The command succeeded under process exit rules, yet the **byte format contract** failed. Test encoding and schema, not just status.

### Exercise AN — How to decide between POSIX subset and pinning GNU tools?

**Answer:** If the subset meets requirements and is easy to test, use the subset. If specialized features bring clear value, pin implementation/version in a managed environment and verify portability at the runner/container layer.

## 35. Self-check questions

1. **What scope must portability define?** Shell, OS, utility implementations/versions, locale, encoding, filesystem, and runtime.
2. **Does sharing a command name guarantee the same executable?** No; PATH/aliases/functions may resolve something else.
3. **Does POSIX mandate every GNU long option?** No.
4. **What does `--` commonly signify?** End of option parsing on supporting tools.
5. **How should filenames starting with `-` be handled?** Use a `./` prefix or `--` if supported.
6. **Is `ls -l` a stable machine-readable schema?** No.
7. **What output changes can a TTY cause?** Colors, columns, progress output, buffering, and control sequences.
8. **Is `sed -i` portable between GNU and BSD?** No; backup suffix arguments can differ.
9. **Why avoid redirecting `sed` back into the same input file?** Risk of truncating before reading.
10. **Does `date -d` exist on default macOS BSD date?** Do not assume so.
11. **Is `stat -c '%s'` GNU or BSD style?** GNU.
12. **Is `stat -f '%z'` GNU or BSD style?** Common on BSD/macOS.
13. **What is `grep -F` suited for?** Literal fixed-string search.
14. **Is `grep -P` portable?** No, depends on implementation/build.
15. **Is `find -maxdepth` standard POSIX?** No.
16. **Is `find -printf` on default BSD?** No.
17. **What does `find -exec ... {} ';'` solve?** Passes each pathname as an argument, avoiding whitespace splitting.
18. **How does `find -exec ... {} +` differ from `;`?** It can batch multiple paths per invocation.
19. **Is `xargs -r` universally portable?** Not completely.
20. **What does `find -print0 | xargs -0` help with?** NUL-delimited filename framing when both tools support it.
21. **Does `ls -1` handle filenames containing newlines cleanly?** No.
22. **Does `readlink -f` exist on all BSD/macOS versions?** Not guaranteed.
23. **Does `realpath` followed by open eliminate TOCTOU completely?** No.
24. **Should `du -h` be parsed as exact bytes?** No.
25. **Are apparent size and disk allocation identical?** No.
26. **Is `cp -a` a portable POSIX option?** No.
27. **Is `mv` across two filesystems always atomic?** No.
28. **Does `echo` behave differently on `-n`/backslashes?** Yes.
29. **Why use `printf '%s\n' "$value"`?** Keeps format fixed and prints the value literally.
30. **Is `printf '%q'` portable in POSIX sh?** No.
31. **Does `awk -F ','` fully parse quoted CSV fields?** No.
32. **Do gawk extensions exist on BusyBox awk?** Never assume so.
33. **What is `ls` usually in PowerShell?** Alias for `Get-ChildItem`.
34. **What do PowerShell cmdlet pipelines pass?** Objects; native commands use text/byte streams.
35. **Should `Format-Table` be used before JSON serialization?** Not when original property data is needed.
36. **What does CMD `find.exe` do?** Searches text, does not traverse filesystems like Unix `find`.
37. **Do `where.exe` and `Get-Command` share the same scope?** No.
38. **What outputs do `LANG`/`LC_ALL` affect?** Collation, formatting, messages, and character classes.
39. **Does `LC_ALL=C` sort Vietnamese naturally?** No.
40. **Is `C.UTF-8` guaranteed installed everywhere?** No.
41. **What bytes distinguish Unix LF and Windows CRLF?** LF `0A`, CRLF `0D 0A`.
42. **How can a BOM break a shebang?** It shifts `#!` away from byte 0.
43. **Can PowerShell 5.1 and 7 write different default encodings?** Yes.
44. **What separates `PATH` in POSIX vs. Windows?** Typically `:` and `;`.
45. **Is `pipefail` a POSIX sh requirement?** No.
46. **Are `$LASTEXITCODE` and `$?` in PowerShell the same?** No.
47. **Does exit code 0 guarantee output data bytes are right?** No.
48. **Is OS name enough to deduce `sed` version?** No, PATH/build/packages also matter.
49. **Why test zero, one, and multiple records?** To catch empty-input, shape, and arity bugs.
50. **When should you pin an implementation/version?** When a specific extension is needed and you can manage/test the environment properly.

## 36. CLI portability checklist

### 36.1. Scope and command resolution

- [ ] Documented supported OSes, shells, and utility implementations?
- [ ] Identified whether environments use GNU, BSD/macOS, BusyBox, or PowerShell?
- [ ] Distinguished the shell parser from invoked external executables?
- [ ] Checked command resolution via `command -v`, `type -a`, or `Get-Command`?
- [ ] Checked `PATH` and ordering of shims/aliases/functions where needed?
- [ ] Checked colliding names like `find`, `sort`, `ls`, `type` on Windows?
- [ ] Documented required versions and features for external tools?
- [ ] Avoided guessing toolchain options purely from OS name?
- [ ] Avoided relying on user shell startup/profiles in CI?
- [ ] Provided a clear error message if the required implementation is missing?

### 36.2. Option syntax and data safety

- [ ] Verified every `-x`/`--long-option` is supported by the target tool?
- [ ] Verified whether `--` is supported by the utility before relying on it?
- [ ] Handled filenames starting with `-` via an appropriate path/option contract?
- [ ] Avoided relying on GNU argument permutation when portable parsing is required?
- [ ] Distinguished GNU/BSD `sed -i` and backup-suffix handling?
- [ ] Avoided redirecting output into the same source file in a truncating way?
- [ ] Distinguished GNU `date -d` from BSD/macOS date flags?
- [ ] Built metadata adapters if using `stat -c`/`stat -f`?
- [ ] Avoided GNU-only `find -printf`/`grep -P`/`sort -V` when unsupported by targets?
- [ ] Tested empty input before using `xargs` for side-effect commands?
- [ ] Preserved filename argument boundaries instead of `for f in $(ls)`?
- [ ] For delete/edit operations, tested on isolated fixtures with rollback?
- [ ] Accounted for copy/move changing ACLs, xattrs, modes, or atomicity?
- [ ] Never extracted untrusted archives into production paths without path policies?

### 36.3. Output formatting and input records

- [ ] Avoided parsing tabular output of `ls -l`/`df`/`ps` as a fixed column schema?
- [ ] When structured output exists, selected documented properties/schemas?
- [ ] Separated human-readable display from machine-readable output?
- [ ] Disabled color/progress/ANSI output when downstream needs raw data?
- [ ] Defined stdout and stderr per command contract?
- [ ] Distinguished NUL framing from newline framing for path lists?
- [ ] Tested filenames containing spaces, tabs, leading `-`, and Unicode?
- [ ] Tested zero, one, and many records, plus array vs. scalar output?
- [ ] Avoided `awk -F ','` as a CSV parser when fields can be quoted?
- [ ] Avoided `sed`/`grep` as parsers for nested JSON/YAML data?
- [ ] Defined units and metrics clearly when reporting file size/disk usage?
- [ ] Checked exit status **and** output schema/postconditions?

### 36.4. Locale, time, encoding, and filesystem

- [ ] Checked the actual process locale rather than inferring from a local terminal?
- [ ] Understood that `LC_ALL` overrides `LANG`/`LC_*`?
- [ ] Tested `LC_ALL=C` on proper data when byte-oriented sorting is needed?
- [ ] Avoided confusing C collation with Vietnamese linguistic ordering?
- [ ] Verified `C.UTF-8`/UTF-8 locales actually exist on target images?
- [ ] Defined business timezone, process timezone, and timestamp format?
- [ ] Accounted for DST in calendar date/time calculations?
- [ ] Standardized UTF-8, BOM, and LF/CRLF per file contract?
- [ ] Tested default encoding differences between Windows PowerShell 5.1 and PowerShell 7 if applicable?
- [ ] Avoided UTF-8 BOM before Unix shebangs?
- [ ] Checked code page/console encoding when invoking native Windows tools?
- [ ] Checked case sensitivity of target filesystems/volumes?
- [ ] Distinguished absolute paths, drive-relative paths, and UNC paths?
- [ ] Verified symlink behavior, working directory, and mount boundaries?
- [ ] Avoided treating path canonicalization as removing all TOCTOU races?

### 36.5. Shell and process behavior

- [ ] Used shebang/interpreter matching Bash vs. POSIX sh?
- [ ] Avoided Bash `[[...]]`/arrays/`pipefail` when running via unsupported `sh`?
- [ ] Recognized that `source` and `.` execute shell code, not passive data loading?
- [ ] Distinguished PowerShell cmdlets/objects from native text commands?
- [ ] Avoided `Format-Table` before data serialization when properties are needed?
- [ ] Distinguished `$LASTEXITCODE` from `$?` in PowerShell?
- [ ] Accounted for CMD `%VAR%`/delayed expansion evaluation timing?
- [ ] Handled pipeline and command-chaining exit statuses for the exact shell?
- [ ] Tested non-interactive stdin/TTY behavior separately from interactive terminals?
- [ ] Defined when failures represent business-empty results vs. system errors?

### 36.6. Testing, deployment, and change control

- [ ] Tested on the actual supported OS/shell/utility versions?
- [ ] Tested in a clean runner with minimal PATH and no user aliases?
- [ ] Used image/toolchain pinning when depending on specific extensions?
- [ ] Tested complex filenames across POSIX and Windows per OS capabilities?
- [ ] Tested exact bytes when encoding is a requirement, not just visual display?
- [ ] Compared expected stdout/stderr/exit codes across each environment?
- [ ] Built safe capability probes without writing/deleting user data?
- [ ] Tested side-effect commands strictly in scope-verified test workspaces?
- [ ] Provided explicit fallbacks or fail-fast errors when features are missing?
- [ ] Documented portability boundaries instead of claiming "works everywhere"?
- [ ] Reviewed package/source trust and runtime execution permissions?
- [ ] Verified command success **and** business outcomes/metadata per contract?

**Takeaway:** Differences across GNU, BSD/macOS, BusyBox, POSIX `sh`, Bash, PowerShell, and CMD go far beyond option names. They also differ in **how shells build arguments, how PATH resolves commands, whether output is text or objects, locale/timezone, encoding/BOM/CRLF, filename handling, and exit codes**. For reliable automation, use the **supported subset**, or pin implementations and write explicit adapters; never parse display-only output; never guess defaults from OS names; always test on target runtimes with safe fixtures and verify **data, metadata, streams, and statuses** against the contract.
