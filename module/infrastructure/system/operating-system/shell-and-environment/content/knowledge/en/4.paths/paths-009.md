# Filenames Starting with a Hyphen

## 1. The Problem: A Filename Can Look Like a Command Option

In a shell, filenames such as `-report.txt`, `--config`, or `-n` are **valid names** on many filesystems. Yet when passed to a command-line program, a leading `-` is typically interpreted by **the program's argument parser** as the start of an *option* or *flag*.

For example, suppose a file in the current directory is literally named `-notes.txt`. The following command may fail:

```bash
cat -notes.txt
```

The reason is not necessarily that the file does not exist. `cat` may read `-notes.txt` as a bundle of options rather than a filename. To open that exact file, we can write:

```bash
cat -- -notes.txt
cat ./-notes.txt
```

In the first example, `--` tells `cat` to stop parsing options (when the program supports this convention). In the second example, `./-notes.txt` is a **relative path** starting with `.`, not with `-`; the file's actual name remains `-notes.txt`.

This lesson belongs to the **Paths** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. When mastering shells, quoting, `PATH`, I/O streams, pipelines, and scripts, you must separate how **the shell** processes arguments from how **the target program** interprets filenames. This skill enables safe automation and clear diagnostics in both Bash and PowerShell.

After this lesson, you will be able to:

- Explain why names starting with `-` are easily mistaken for options even when the shell passed the string intact.
- Use `--` and prefixed paths like `./` or `.\` in the proper context.
- Distinguish quoting, globbing, PowerShell cmdlet parameters, and native program option parsers.
- Handle special names like `-`, `--`, and names with spaces or wildcards.
- Write scripts and process invocations resilient to filenames supplied by users or other programs.
- Identify the limits of `--`, especially when a utility does not support that convention.

## 2. Separating Three Layers: Shell, Arguments, and Target Program

When you enter:

```bash
cat "-notes.txt"
```

Bash parses the syntax and **strips the quotes** while building arguments. `cat` receives a single argument containing the string `-notes.txt`; this argument still starts with a hyphen. The shell finished its job of keeping one argument intact, yet **does not decide** whether that string is a file or a `cat` option.

```mermaid
flowchart TD
    A["User enters cat '-notes.txt'"] --> B["Bash parses syntax and removes quotes"]
    B --> C["Argument sent to program: -notes.txt"]
    C --> D{"cat's argument parser"}
    D -->|"Sees leading -"| E["May treat as an option"]
    D -->|"Preceded by --"| F["Treats as filename operand"]
    G["cat ./-notes.txt"] --> H["Argument starts with ./"]
    H --> I["No leading - in argument"]
    I --> F
```

Therefore, there are **two distinct classes of problems**:

1. **The shell splits words improperly or expands special characters unexpectedly.** Proper quoting, passing arguments as arrays, or shell escaping can address this.
2. **The program interprets a valid argument as an option.** You need the program's own option-terminator or a path representation that does not begin with `-`.

Quoting solves the first layer; it **does not automatically solve** the second layer.

## 3. Common Convention: `--` Ends Option Parsing

Many Unix/POSIX tools and other CLI tools accept `--` as the marker ending options. Arguments placed **after `--`** are treated as operands/data, even if their first character is `-`.

For example, suppose `-notes.txt` exists in the current directory:

```bash
ls -l -- -notes.txt
cat -- -notes.txt
wc -l -- -notes.txt
mv -- -notes.txt notes.txt
```

How to read `ls -l -- -notes.txt`:

| Component | Role |
|---|---|
| `ls` | Command name |
| `-l` | Valid option of `ls` |
| `--` | Ends option parsing for `ls` |
| `-notes.txt` | Filename supplied as an operand |

`--` **is not an OS "filename-fixing" operation**, nor a shield automatically applied by Bash to every program. It is an **argument-parsing convention that each tool must implement**. Some programs do not support it, some handle it differently, or have subcommands with their own option syntax.

### Where Does `--` Go?

Place it after intentional options, **before path values or data strings** that might begin with `-`:

```bash
grep -n -F -- '-TODO' ./-notes.txt
```

In this example, `-n` and `-F` are intentional options; `--` protects the pattern string `-TODO` from being read as an option. The path `./-notes.txt` itself also does not start with `-`.

Some tools provide a dedicated option to specify a **hyphen-prefixed value** right after that option. For instance, `grep` supports `-e` to accept a pattern even when it begins with `-`:

```bash
grep -F -e '-TODO' -- ./-notes.txt
```

`-e` handles the *pattern* position, while `--` or `./` handles the *filename* position. When an application takes multiple argument types, check which rules govern each position.

### Do Not Assume Every Utility Supports `--`

`--` is a very common convention, but **not syntax accepted by every executable**. Some small utilities, custom programs, Windows programs, or subcommands may treat `--` as data or throw an error. When unsure, check the help/documentation of that exact program, e.g., `tool --help` if available.

Commands in `cmd.exe` also do not inherently understand `--` by POSIX convention. PowerShell has its own parameter syntax and rules; do not apply `--` to every cmdlet as a universal solution.

## 4. Second Approach: Express the Name as a Path Not Starting with `-`

Another approach is ensuring **the path string passed to the program** begins with a character other than `-`.

On Unix-like systems:

```bash
cat ./-notes.txt
ls -l ./-notes.txt
mv ./-notes.txt ./notes.txt
```

These representations can point to the same file when the working directory matches:

| Argument | Meaning | Leading character of argument |
|---|---|---|
| `-notes.txt` | Relative filename in current directory | `-` |
| `./-notes.txt` | Same file, explicitly referencing current directory | `.` |
| `../archive/-notes.txt` | File inside `archive` subdirectory of parent directory | `.` |
| `/home/user/work/-notes.txt` | Illustrative absolute path on Unix | `/` |

**Note:** `./-notes.txt` only points to the file in the **current working directory**. If a script runs in another directory, it will access a different location. To be certain, derive the path from a defined root directory independent of where the script is invoked.

In PowerShell on Windows, the equivalent representation is:

```powershell
Get-Content -LiteralPath '.\-notes.txt'
```

On Linux/macOS using PowerShell, relative paths typically use `./-notes.txt`. For PowerShell cmdlets with a `-LiteralPath` parameter, use it when exact filename handling is needed; details are explained later.

### Why Is Adding `./` Useful When a Tool Lacks `--` Support?

The program only sees an argument string starting with `.`, so ordinary option parsers do not recognize it as a `-`-prefixed option. This works even when a program lacks an option-terminator convention. It still depends on how the program handles paths: a tool with custom syntax may impose additional rules.

With an absolute path built from a trusted root directory, the path string also normally does not start with `-`. This is commonly used when launching executables via APIs without a shell.

## 5. Bash Lab: Creating, Reading, and Renaming a `-`-Prefixed File

You can practice safely inside an **isolated temporary directory**. This snippet uses `mktemp` and does not delete data in other working directories.

```bash
# Create a temporary directory with a random name.
practice_dir="$(mktemp -d)" || exit 1
printf 'Practice directory: %s\n' "$practice_dir"

(
  cd "$practice_dir" || exit 1

  # Create a filename starting with -.
  printf 'Line one\nLine two\n' > ./-notes.txt

  # Same file, two safe ways to read it.
  ls -l -- -notes.txt
  cat -- -notes.txt
  cat ./-notes.txt

  # Rename using the option separator.
  mv -- -notes.txt notes.txt
  cat ./notes.txt
)

# To clean up only the practice data, do so intentionally:
# rm -- "$practice_dir/notes.txt"
# rmdir -- "$practice_dir"
```

The redirection target `> ./-notes.txt` is opened as a file by **Bash**; it is not an option argument to `printf`. Using `./` here makes the intent readable. The two `cat` lines show two distinct ways to keep the filename from being parsed as an option.

Cleanup commands are commented out so learners actively inspect the temporary directory first. If a step fails midway, avoid hastily running a recursive delete against an unverified path.

### Why Is Writing `"$filename"` Still Not Enough?

```bash
filename='-notes.txt'
cat "$filename"        # may be mistaken for an option
cat -- "$filename"     # safe when cat supports --
cat "./$filename"      # argument starts with ./, still preserves spaces
```

Quotes guarantee **a single argument**, even with spaces, yet do not change the leading `-` character. Prepending `./` *outside* the variable is only valid when the variable holds a **relative filename in the current directory**; never blindly prepend `./` to absolute paths or URLs.

## 6. Harder Cases: `-`, `--`, and Names Identical to Real Options

A filename can literally be a single hyphen `-`, two hyphens `--`, or a string identical to an option like `-n`.

| Real filename | Risk when passed verbatim | Safer path representation |
|---|---|---|
| `-` | Many programs treat `-` as **stdin/stdout**, not a file | `./-` |
| `--` | Many parsers treat `--` as end-of-options marker | `./--` |
| `-n` | May be parsed as short option `-n` | `./-n` |
| `--help` | May cause program to print help text | `./--help` |
| `-report 2026.txt` | Looks like an option and also contains spaces | `'./-report 2026.txt'` (Bash), `'.\-report 2026.txt'` (Windows PowerShell) |

Special example for a file literally named `-`:

```bash
printf 'Content\n' > ./-
# cat -           # many cat builds read stdin; do not run to open a file named -
cat -- ./-        # reads the file named - in the current directory
```

Even if you write `cat -- -`, some programs still treat the `-` operand as the **standard-stream marker**, because `--` only ends options; it **does not disable the special convention of a `-` operand**. The `./-` path prefix resolves this ambiguity in standard path-handling tools.

For a file named `--`, if using `cat -- --` on a program supporting `--`, the second `--` can serve as the filename after the separator. Still, `cat ./--` is usually clearer and avoids relying on how a parser handles multiple `--` tokens.

## 7. When Globs Generate Names Starting with `-`

Wildcards (*globs*) can cause filenames starting with `-` to appear **after shell expansion**. For example, if a directory contains `-a.txt`:

```bash
ls *.txt
```

After glob expansion, the program may receive `-a.txt` and `report.txt`. Quoting the whole pattern `"*.txt"` prevents Bash from **expanding the glob**—not what you want when selecting multiple files.

Two clearer ways in Bash:

```bash
ls -l -- *.txt
ls -l ./*.txt
```

- `ls -l -- *.txt` protects glob-expanded names from `ls`'s option parser, if `ls` supports `--`.
- `ls -l ./*.txt` makes every glob result begin with `./`, never `-`.

When no files match, Bash by default keeps the pattern `*.txt`; enabling `nullglob` or `failglob` alters this behavior. Scripts processing multiple files should therefore account for **the zero-match case**.

A Bash loop can safely enumerate names starting with `-`:

```bash
for path in ./-*; do
  # Skip unmatched pattern; -L still accounts for broken symbolic links.
  if [[ ! -e "$path" && ! -L "$path" ]]; then
    continue
  fi

  printf 'Path: <%s>\n' "$path"
done
```

Here `./-*` expands to paths starting with `./`; `"$path"` preserves spaces and special characters. There is no need to parse `ls` line by line, since valid filenames can even contain newlines.

## 8. A Leading `-` in a Pattern Is Not Necessarily a Filename

A similar mistake occurs when a **search string** starts with a hyphen.

Suppose you want to search literally for `-TODO` inside `-notes.txt`:

```bash
grep -F -e '-TODO' -- ./-notes.txt
```

Three details perform three jobs:

- `-F`: treat pattern as a fixed string rather than a regular expression.
- `-e '-TODO'`: explicitly mark `-TODO` as the **pattern**, not a `grep` option.
- `-- ./-notes.txt`: end options, then pass the file path.

With `grep`, you can also write:

```bash
grep -F -- '-TODO' ./-notes.txt
```

Because `grep` takes the pattern as the first operand after `--`. However, **pattern/path argument syntax belongs to each utility**; never assume another tool uses `grep`'s exact parameter order.

Commands operating on object lists, version control, archiving, or extraction often have their own subcommand and option syntax. For example, with `git` inside a valid repository, you can specify the path boundary:

```bash
git add -- ./-notes.txt
```

Here `git add` supports `--` to end options. Do not assume every subcommand of every program shares this exact syntax.

## 9. Bash: Variables, Scripts, and Paths Containing `-`

When a filename is stored in a variable, usage must preserve both **argument boundaries** and **option boundaries**.

```bash
filename='-report 2026.txt'

printf 'Report content\n' > "./$filename"

# Both ways pass one exact path:
cat -- "$filename"
cat "./$filename"

# Read file using program at an absolute path (if present).
# Example tool path is illustrative only:
# /usr/bin/cat -- "$filename"
```

If a shell script receives a filename via positional parameters:

```bash
# In script, file is passed via the first argument:
input_file=$1

# With a tool accepting --:
wc -c -- "$input_file"
```

If the filename might be `-` and the tool treats `-` as stdin, `--` may not suffice. In real programs, you can **resolve the path to an absolute path** from a defined root directory, or turn a simple relative name into `./<name>` after verifying the input is a filename rather than an arbitrary path. Never construct paths by arbitrarily stripping `-` characters; doing so changes the real filename.

Another approach is opening the file using shell redirection, if the utility supports reading from stdin:

```bash
wc -c < ./-report.txt
```

Here **Bash** opens `./-report.txt` and feeds its contents as stdin to `wc`; the filename never becomes a `-`-prefixed argument to `wc`. This is handy for tools that read from stdin, though inapplicable to programs that strictly require a **file path** to operate on.

## 10. PowerShell: Prefer `-LiteralPath` When Exact Filenames Matter

PowerShell differs from Bash in parsing and argument passing. For file-handling cmdlets, two common parameters are:

| PowerShell parameter | Meaning | Guidance |
|---|---|---|
| `-Path` | May support wildcards per cmdlet rules | Suitable when selecting multiple files by pattern |
| `-LiteralPath` | Uses path **literally**, without expanding wildcards | Suitable when filenames contain special characters like `[`, `]`, `*`, or `?` |

For a file named `-notes.txt` in the current directory:

```powershell
Set-Content -LiteralPath '.\-notes.txt' -Value 'Note line'
Get-Content -LiteralPath '.\-notes.txt'
Get-Item -LiteralPath '.\-notes.txt'
Rename-Item -LiteralPath '.\-notes.txt' -NewName 'notes.txt'
```

Here `-LiteralPath` is the cmdlet's **parameter name**, and `'.\-notes.txt'` is its **value**. Using named parameters clarifies which argument is the path, avoiding confusion between data strings and command flags. `-LiteralPath` primarily governs how **PowerShell providers/cmdlets** handle wildcards; it is not an exact equivalent of `--` on a POSIX executable.

`-LiteralPath` can be used with supporting cmdlets such as `Test-Path` and `Remove-Item`:

```powershell
Test-Path -LiteralPath '.\-notes.txt'
# Delete only after verifying the exact file to delete:
# Remove-Item -LiteralPath '.\-notes.txt'
```

**Not every cmdlet has `-LiteralPath`.** Check the syntax of the specific cmdlet:

```powershell
Get-Command Get-Content -Syntax
Get-Help Get-Content -Parameter LiteralPath
```

### PowerShell Also Invokes Native Programs

When PowerShell runs `git`, `python`, `ffmpeg`, or another executable, **the target program** still applies its own option parser rules. With a tool supporting `--`:

```powershell
git add -- '.\-notes.txt'
```

Assuming you are inside a repository and the file actually exists, this explicitly specifies a path not starting with `-`. On Linux/macOS with PowerShell 7+, relative paths can use `./-notes.txt`.

Avoid treating the `--%` token (PowerShell's stop-parsing token for certain Windows native invocation scenarios) as a universal solution for `-`-prefixed files. It has platform and interpolation limitations and cannot replace understanding the program's option parser. For file operations with cmdlets, `-LiteralPath` and well-defined paths are usually easier to control.

## 11. PowerShell Lab in a Temporary Directory

This example follows PowerShell conventions, creating **a new randomly named directory** in temp space so active work files are untouched. The final commands remove only the newly created practice file and directory; omit those two lines if you want to keep them.

```powershell
$practiceDir = Join-Path ([System.IO.Path]::GetTempPath()) (
    'dash-paths-' + [guid]::NewGuid().ToString('N')
)
New-Item -ItemType Directory -Path $practiceDir | Out-Null

$source = Join-Path $practiceDir '-notes 2026.txt'
$dest = Join-Path $practiceDir 'notes-renamed.txt'

Set-Content -LiteralPath $source -Value 'This file name starts with a hyphen'
Get-Content -LiteralPath $source
Test-Path -LiteralPath $source
Rename-Item -LiteralPath $source -NewName 'notes-renamed.txt'
Get-Content -LiteralPath $dest

# Clean up only the file and directory just created:
Remove-Item -LiteralPath $dest
Remove-Item -LiteralPath $practiceDir
```

In this example, `$source` is a full path starting from the temp directory, so it causes no option ambiguity. `-LiteralPath` instructs the cmdlets to preserve the filename literally even when it contains spaces or characters treated as wildcards in PowerShell.

If creation or renaming fails, do not run cleanup commands on an unverified path. In production scripts, add proper error handling and a `try/finally` block to clean up temp files safely.

## 12. Invoking Programs from Python: Even Without a Shell, Option Injection Exists

In Python, `subprocess.run([...], shell=False)` passes arguments to the process without invoking a shell to parse strings. This reduces **shell injection** risk, yet the target program **can still interpret an argument starting with `-` as an option**. This is *argument injection* or *option injection*.

Example to avoid when filenames come from external input:

```python
import subprocess

filename = "-notes.txt"  # suppose value comes from input
subprocess.run(["cat", filename], check=True)  # may be parsed as an option
```

When running on Unix with a `cat` utility supporting `--`:

```python
import subprocess

filename = "-notes.txt"
subprocess.run(["cat", "--", filename], check=True)
```

Or pass a **verified absolute path**:

```python
from pathlib import Path
import subprocess

filename = "-notes.txt"
path = Path.cwd() / filename
subprocess.run(["cat", str(path)], check=True)
```

An absolute path on Unix starts with `/`, so it is normally not treated as an option by POSIX-style programs. When handling user data, also verify **the allowed file location** to prevent traversal and out-of-scope paths.

An often overlooked detail: some path libraries **strip the `./` prefix during normalization**. For example, `str(Path("./-notes.txt"))` can become `-notes.txt` because `pathlib` removes redundant `.` components when constructing path objects. Therefore, if you rely on a `./` prefix to bypass an option parser, check the **final argument string** sent to the program. Using the program's `--` or a validated absolute path is usually clearer.

If the application can read the file without spawning an executable, using the language's file API is simpler:

```python
from pathlib import Path

path = Path.cwd() / "-notes.txt"
print(path.read_text(encoding="utf-8"))
```

This Python snippet reads the file directly, with no shell or external program option parser involved. Which technique fits depends on the goal: library file handling, running an executable, or executing a shell workflow.

## 13. `--` Does Not Solve Every Path Confusion

Several limitations must be clearly distinguished:

1. **Tool does not support `--`.** Then `--` may trigger an error or be treated as a filename. Prefer paths not starting with `-` and check the utility's docs.
2. **`-` has special meaning such as stdin/stdout.** A tool may still treat `-` as stdin after `--`. Use `./-` to refer to a file named `-` if the utility allows.
3. **`-`-prefixed value is not a file.** It may be a pattern, label, or value for another option; use explicit syntax specifying the data type, such as `grep -e`.
4. **Name contains shell-special characters.** Even with `--`, proper quoting/escaping or array argument passing is still required to preserve spaces, wildcards, and newlines.
5. **Path does not exist or lacks permissions.** `--` does not create files, fix working directories, or change access permissions.
6. **Application has custom option syntax.** `--` on one subcommand may not apply to another; some tools take filenames via named flags, config files, or stdin.
7. **Path was normalized by software.** A `./` prefix may have been stripped before reaching the executable; verify the final string.
8. **Shell and tool have separate parsing layers.** A command string passed to `bash -c` or `cmd.exe /c` still passes through shell quoting before reaching the target program's parser.

In particular, never solve this by **removing the leading `-` from the filename**. The new name is a different path. Changing **how the path is represented or passed as an argument** preserves the meaning.

## 14. Quick Decision Table and Diagnostics

| Scenario | Approach | Why |
|---|---|---|
| Unix command processing `-report.txt` and supporting `--` | `tool -- -report.txt` | Separates options from operands |
| Unix command without `--` support that accepts paths | `tool ./-report.txt` | Argument does not start with `-` |
| Program receiving multiple files from glob | `tool -- ./*` or glob with `./` prefix | Prevents filenames from expanding into options |
| File literally named `-` | `tool ./-` if tool reads paths | Avoids stdin/stdout sentinel |
| Search pattern starting with `-` | Use pattern flag like `grep -e` | Clarifies this is search content |
| PowerShell cmdlet reading exact file | `Get-Content -LiteralPath '.\-report.txt'` | Disables provider wildcard expansion |
| PowerShell calling native tool | Follow tool's parser: `--` if supported, or full path | Native tool parser still decides |
| Python calling executable with external file | Argument list + `--` or full path | Avoids both shell parser and option confusion |
| Script running across directories | Compute path from stable root directory | Avoids current working directory dependence |
| Automating delete/rename operations | Display/verify exact path and end options | Avoids acting on wrong target |

When encountering errors, diagnose in order:

- **Does the filename exist in the active working directory?** With Bash use `pwd`; with PowerShell use `Get-Location`.
- **Did the shell pass one argument or multiple?** Check quotes, globs, and variable expansion.
- **Does the final argument start with `-`?** A path normalized by code may have changed representation.
- **Does the program support `--`?** If not, try a path representation like `./-name` or an absolute path.
- **Is `-` reserved by the program for stdin?** If so, use `./-` for a file of that name.
- **Is this a filename or another input type like a pattern?** Apply syntax for the right argument position.
- **Are multiple shell layers involved?** If invoking `bash -c`, child PowerShell, or `cmd.exe /c`, identify which parser handles quotes and special characters.

## 15. Notes on Writing Safe, Testable Scripts

For scripts accepting externally supplied paths, the reliable approach is **separating data from options by design**. Aim to:

- Keep paths as **a single argument** via proper quoting in Bash or argument lists/APIs in programming languages.
- Use `--` **when the tool supports it**, or use a path representation that does not begin with `-`.
- In PowerShell, prefer `-LiteralPath` when supported by the cmdlet and literal filenames are needed.
- Establish an explicit root directory; avoid assuming every script run shares the same working directory.
- Before destructive operations (`rm`, `Remove-Item`, batch moves), inspect the final path and affected file set. Practice on copies or temporary directories.
- Never construct shell strings from user data and call `eval` or `Invoke-Expression` just to handle `-`-prefixed names. String concatenation adds another parsing layer and command-injection risk.
- Handle errors: a tool can return a non-zero exit code even when the file exists; distinguish "file not found", "invalid argument", and "permission denied".

Handling hyphen-prefixed names is part of mastering the shell and execution environment: you know who parses command names, who expands variables, who consumes options, and who actually accesses the file.

## 16. Self-Check Questions

1. Why can `cat "-notes.txt"` fail even though Bash preserved the filename as one argument?
2. Is `--` enforced automatically by Bash or interpreted by the target program? What happens if the program does not support it?
3. At which step do `cat -- -notes.txt` and `cat ./-notes.txt` differ for a file named `-notes.txt`?
4. If the real filename is `-`, why can `cat -- -` still read stdin? Which path representation is needed?
5. In Bash, why can `ls ./*.txt` be safer than `ls *.txt` when `-n.txt` exists?
6. Why does `"$filename"` still not guarantee that a `-`-prefixed argument is treated as a path?
7. In PowerShell, what problem does `-LiteralPath` solve? Should it be viewed as an option-terminator for all native executables?
8. When using `subprocess.run(["cat", filename], shell=False)`, is option injection still possible?
9. If a library turns `./-notes.txt` into `-notes.txt` before calling a program, what must change?
10. When both the filename and search pattern are `-TODO`, how should you organize `grep`'s arguments?

**Suggested answers:** (1) `cat`'s parser can still treat a `-`-prefixed string as an option; (2) the program interprets it, so support cannot be assumed; (3) `--` changes option parsing, while `./` changes path representation; (4) `-` can be a stdin sentinel, use `./-`; (5) a `./`-prefixed glob generates paths not starting with `-`; (6) quotes only preserve argument boundaries; (7) cmdlets treat paths literally, it does not replace native tool parsers; (8) yes; (9) use `--` if supported or pass an absolute path; (10) you can use `grep -F -e '-TODO' -- ./-TODO`.

**Takeaway:** a file named `-report.txt` is not "misnamed". Errors arise when how **arguments are passed** makes the filename look like an **option**. `--` protects the option boundary when supported; `./`, `.\`, or absolute paths keep names from beginning with `-`; quoting keeps names as one argument. Combining those three techniques cleanly lets Bash, PowerShell, and automation handle filenames consistently.
