# Files Opened or Truncated Before Command Execution

## 1. Lesson Objectives and Opening Scenario

Suppose you have a file `report.txt` holding important data. You want to read the file and write the result back into itself:

```sh
cat report.txt > report.txt
```

The command looks like "read `report.txt`, then write the contents back". In reality, in typical Unix shells, **the shell opens the file on the right of `>` and truncates it to length 0 before `cat` even begins reading**. Consequently, `cat` usually receives an already-empty file; the original data can be lost immediately.

This is a core topic of the **Streams and Redirection** chapter in the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module: mastering shells, paths, quoting, environment variables, stdin/stdout/stderr, pipelines, exit codes, and safe scripting. Once you understand **when files are opened** and the **order in which redirections are processed**, you can prevent data loss—even when the target program never gets to run.

After this lesson, you will be able to:

1. Distinguish **creating/opening a file**, **truncating**, **overwriting**, and **appending**.
2. Explain why `> file` can empty a file **before** the program executes and even when the program is not found.
3. Read `0<`, `1>`, `2>`, `2>&1`, `>>`, and left-to-right redirection order accurately.
4. Spot the hazard of reading from and writing output to the **same file**, including with pipelines.
5. Use a temporary file in the same directory, verify the exit code, and replace the target file only after success.
6. Distinguish POSIX sh/Bash redirection from PowerShell and CMD on Windows.

**Practice warning:** Never test self-overwriting commands on real files holding data you need to keep. Examples with destructive effects are explained and should only be run in a separate test directory.

## 2. The Three Standard Streams Model

When a process starts, it normally has three streams attached to standard **file descriptors**:

| Descriptor on Unix | Name | Default in Terminal | Purpose |
|---|---|---|---|
| `0` | stdin (standard input) | Keyboard/terminal | Receive data |
| `1` | stdout (standard output) | Terminal | Emit normal output |
| `2` | stderr (standard error) | Terminal | Emit error/diagnostic messages |

In POSIX sh/Bash, redirection symbols are interpreted by the shell **while preparing to execute a command**, rather than being passed verbatim to the program as arguments.

```sh
# stdout to file; creates file if absent, truncates file if present
printf '%s\n' 'Hello' > output.txt

# stdin from file; < itself does not truncate the file
wc -l < output.txt

# stderr separately
ls /nonexistent-path 2> errors.txt

# stdout appended to end of file
printf '%s\n' 'Added line' >> output.txt
```

`>` is shorthand for `1>`. `2>` explicitly selects the stderr descriptor. Whether a command prints anything to stdout or stderr **does not determine when the target file is opened**: the file is opened when the shell sets up redirection.

```mermaid
flowchart TD
    A["Shell receives command and parses syntax"] --> B["Expands redirection paths/expressions"]
    B --> C["Opens target file and sets up descriptors"]
    C --> D{"Open/redirection succeeded?"}
    D -->|"Yes"| E["Builtin runs or external process executes"]
    D -->|"No"| F["Reports redirection error; command does not run normally"]
    E --> G["Program reads stdin, writes stdout/stderr"]
```

The diagram depicts **one simple command** in POSIX sh/Bash. Shell expansions, command substitution, subshells, and pipelines add their own rules. The key point never changes: **do not assume a program finishes reading all input before the shell opens the output file**.

## 3. `>` Opens Files with Truncation Semantics

For regular files not blocked by `noclobber`, the redirection:

```sh
tool > result.txt
```

typically corresponds in system intent to opening the file for writing with `O_CREAT` and `O_TRUNC`, then attaching the command's stdout to that open file.

- If `result.txt` **does not exist**, the shell normally creates it. The new file's permissions are affected by default permissions and `umask`.
- If `result.txt` **already exists** and is a regular file, its length is normally reset to **0 upon successful open**, before the tool writes its first byte.
- If permissions are missing, the path is invalid, or the target is a directory, the open step can fail and the target program **does not run successfully**.
- If the path is a **symbolic link**, normal opening follows the link and can truncate the **target file**. Do not mistake "a path name that looks new" for "a guaranteed safe target".
- Special devices, named pipes, and other file types have their own open behaviors; do not mechanically apply "truncate to 0 bytes" to every object type.

Thus, `>` does not "wait until the program produces data to replace content". It is **an immediate OS operation** during execution environment setup.

### 3.1. Experimental Example in a Synthetic File

Run only in a new test directory:

```sh
mkdir -p ./demo-redirection
cd ./demo-redirection
printf '%s\n' 'INITIAL CONTENT' > report.txt

# DANGEROUS with real data: demonstrates truncating the input file itself
cat report.txt > report.txt

# Expected: 0 bytes if cat produces no new data
wc -c < report.txt
```

When the shell processes `> report.txt`, the file is truncated before `cat` opens that path for reading. The result is usually `0`, not `INITIAL CONTENT`. There is no built-in "self-write protection" in the `>` symbol.

### 3.2. Even a Non-Existent Command Can Truncate a File

```sh
printf '%s\n' 'IMPORTANT' > demo.txt

# Intentionally non-existent command name; DO NOT run on real files!
nonexistent_command_12345 > demo.txt

wc -c < demo.txt
```

In standard shells, `demo.txt` is already opened/truncated during the redirection phase, and only afterward does the shell report that the program was not found. **A non-zero exit code does not undo file truncation**. That is why a failing script can still destroy data.

For instance, `: > log.txt` intentionally empties a file using the `:` builtin (a no-op command). A statement containing only a redirection like `> log.txt` can likewise create/truncate a file without any external application. This clearly illustrates that redirection is **the shell's job**.

## 4. How Does `>>` Differ from `>`?

```sh
printf 'A\n' > events.log
printf 'B\n' >> events.log
cat events.log
```

Output:

```text
A
B
```

| Operator | Intent | If File Exists | If File Does Not Exist |
|---|---|---|---|
| `> file` | Open stdout for fresh write | **Truncates old content** upon successful open | Creates file |
| `>> file` | Open stdout for appending | Does not truncate; each write targets end of file | Creates file |
| `2> file` | Redirect stderr to file | **Truncates old content** upon successful open | Creates file |
| `2>> file` | Append stderr | Does not truncate | Creates file |
| `< file` | Open file for stdin | Reads; does not truncate | Typically reports not found |

Do not treat `>>` as a completely safe logging mechanism in all situations. Multiple processes appending together can produce **indeterminate line ordering**, and one logical line may span multiple write calls. Size limits, permissions, disk space, and program errors still require handling.

## 5. Redirections Are Applied from Left to Right

One command can contain multiple redirections, each of which can **open/truncate a new file** before the program runs.

```sh
printf 'data\n' > first.txt > second.txt
```

Step-by-step explanation:

1. The shell opens `first.txt` for stdout and truncates old content.
2. The shell then opens `second.txt` for stdout and truncates old content.
3. `printf` runs with stdout pointing to **`second.txt`**.
4. `first.txt` is normally **empty**, while `second.txt` contains `data`.

Order also matters when merging stdout and stderr. Try both independent commands:

```sh
# Both stdout and stderr point to combined.log
sh -c 'printf "STDOUT\n"; printf "STDERR\n" >&2' > combined.log 2>&1

# stderr keeps ORIGINAL stdout target; stdout switches to stdout.log
sh -c 'printf "STDOUT\n"; printf "STDERR\n" >&2' 2>&1 > stdout.log
```

`2>&1` **copies descriptor 1's current destination onto descriptor 2**, rather than creating a live link that follows stdout if stdout changes later.

| Order | stdout When Program Runs | stderr When Program Runs |
|---|---|---|
| `> combined.log 2>&1` | `combined.log` | `combined.log` |
| `2>&1 > stdout.log` | `stdout.log` | Stdout's destination **before** opening `stdout.log` |

If initial stdout is the terminal, stderr in the second example usually appears on the terminal; if initial stdout is a pipe or another file, stderr follows that target instead—**not always the terminal by default**.

In Bash, `&> both.log` is Bash-specific syntax to merge stdout/stderr (essentially similar to `> both.log 2>&1`). Do not treat `&>` as POSIX sh syntax. Use `> both.log 2>&1` when you need portable POSIX scripts.

## 6. Why Should You Not Read and Write to the Same File?

Several common commands easily lead to truncating away data:

```sh
# WARNING: these commands can destroy input contents
grep 'ERROR' app.log > app.log
sort records.txt > records.txt
sed 's/old/new/g' config.txt > config.txt
head -n 50 data.txt > data.txt
```

Their common flaw is that **the source path is also the target of `>`**. The shell truncates the target while preparing the call, so the external program reads an already-emptied (or altered) file and the outcome fails expectations. Another pathname pointing to the **same inode** (a hard link) or the same file via relative/absolute paths triggers the same hazard.

**Never "fix" this by reordering filenames in the same command** while still having the shell redirect stdout onto the input file. Change where output is written—normally writing to a separate file and replacing only after verifying success.

### Exceptions Exist When Programs Are Designed for Same-Path Input and Output

Some utilities offer **dedicated flags** to avoid premature truncation. For example, GNU `sort` supports:

```sh
# GNU sort is designed to handle same-file operation via -o
sort -o records.txt records.txt
```

This is **not** a universal trick across all utilities. Rely on it only when the tool's documentation explicitly guarantees safe same-path reading and writing. Similarly, many versions of `sed -i` or file formatters use internal replacement mechanisms, yet behavior regarding symlinks, file permissions, metadata, encoding, or mid-run failures can differ by platform.

## 7. Pipelines: Races Can Occur Between Reading and Truncation

You might think adding a pipe makes the left-hand command finish reading first:

```sh
# UNSAFE, especially with identical input/output
cat data.txt | grep 'ERROR' > data.txt
```

In a pipeline, the shell normally launches all stages **nearly simultaneously**, with no guarantee `cat` finishes reading the file before the shell sets up `grep`'s stdout redirection. The file can be truncated before `cat` reads it, or mid-read, depending on scheduling and buffering.

Do not rely on "it worked sometimes when I ran it" to declare a pipeline safe. The same hazard occurs with:

```sh
# UNSAFE: tee can open/truncate the same source
cat data.txt | tee data.txt
```

`tee` normally opens the target file for fresh writing (unless appending), and likewise cannot guarantee `cat` finished reading the source. Writing to a different file is clearer and safer:

```sh
cat data.txt | grep 'ERROR' > filtered.txt
```

Here `filtered.txt` is a **different file**. However, if the data is critical and you want to replace `data.txt`, do not switch straight back to direct overwrite; use the temporary-file and exit-code check pattern below.

## 8. Safe Pattern: Write to a Temporary File, Verify, Then Replace

A reliable workflow for updating a data file is:

1. Leave the original file untouched at the start.
2. Create a **separate temporary file**, ideally in the **same directory** as the target file.
3. Write the complete output to the temporary file.
4. Verify whether the generating program succeeded, and if needed, validate the output's content/format as well.
5. **Only after checks pass**, replace the target file with the temporary file.
6. Clean up the temporary file if an error occurs.

Pattern for **Bash on GNU/Linux** (with `mktemp`, `sed`, `mv`):

```bash
#!/usr/bin/env bash
set -euo pipefail

target='./config.txt'
directory=$(dirname -- "$target")

# Temporary file created in the same directory as the target file.
tmp=$(mktemp "$directory/.rewrite.XXXXXXXX")
trap 'rm -f -- "$tmp"' EXIT

# Write output to a different file: DO NOT truncate the original.
sed 's/old_value/new_value/g' "$target" > "$tmp"

# Here you can validate the format and contents of "$tmp".
# Illustrative check: output file must be non-empty.
test -s "$tmp"

# Replace target file only after all checks above succeed.
mv -f -- "$tmp" "$target"
trap - EXIT
```

This example assumes `config.txt` already exists and valid output **must be non-empty**, so it checks `test -s`. If a business case allows empty files, **do not use** that check; substitute suitable criteria such as JSON/YAML syntax validation, record counts, checksums, or content rules.

**Why is this safer?** During `sed ... > "$tmp"`, the shell truncates only the **temporary file**, never `config.txt`. If `sed` cannot run or fails, `set -e` stops the script in this context and `trap` cleans up the temp file. After success, `mv` renames/replaces the target.

Keep these limitations in mind:

- When **source and destination reside on the same filesystem**, rename replacement is typically **atomic at the filename layer** on supporting filesystems; that does not mean data is durably synced to disk against power loss.
- The new file may have different **permissions, owner, ACLs, metadata, hard links, and symlinks** from the original file. `mktemp` usually creates files with restricted permissions. If metadata must be preserved, add explicit steps before replacing.
- If **multiple processes edit the same file concurrently**, single-shot replacement does not solve logical lost updates (*lost update*). Locking, version checks, or application transactions may be required.
- If `target` is a **symbolic link**, `mv` can replace the link itself rather than the content of the file the link points to. Decide explicitly how symlinks should be handled.
- Utilities, flags, and `rename` details vary across GNU/Linux, BSD/macOS, Windows, and network filesystems. Do not treat this Bash pattern as verbatim cross-platform code.

When the original must be preserved prior to replacement, create a **separate backup** per project policy. Relying on `mv` alone without backups is not a complete data-recovery strategy.

## 9. `noclobber` Reduces Accidental Overwrites, Yet Does Not Replace Checks

POSIX sh and Bash support `noclobber` mode to restrict overwriting via the `>` operator:

```sh
# Run in a test environment
printf '%s\n' 'original data' > protected.txt

set -C
# The line below is typically rejected if protected.txt already exists as a regular file:
printf '%s\n' 'new data' > protected.txt

# Return to default mode
set +C
```

In Bash, `set -o noclobber` turns this mode on; `set +o noclobber` turns it off. In POSIX shells, `>|` can be used to **intentionally bypass noclobber**:

```sh
set -C
# WARNING: >| allows overwriting even when noclobber is enabled.
printf '%s\n' 'REPLACED' >| protected.txt
set +C
```

Important caveats:

- `noclobber` mainly guards against **`>` onto an existing regular file**; it is not a filesystem "read-only" lock.
- `>>` can still append, and programs can **open/write paths directly** without going through shell redirection.
- `>|` is designed for intentional overwrites, so it bypasses the guard.
- Never rely on `noclobber` as your sole defense against wrong writes, concurrent updates, or user-chosen inputs.

When scripts run in unfamiliar environments, **never assume noclobber is enabled**. If a new output must never overwrite, create the file using a "create new, fail if exists" mode supported by appropriate APIs or tools rather than checking `[ ! -e file ]` and then redirecting—checking and opening can suffer a **race condition**.

## 10. Redirection Errors Occur Before or Independently of Program Errors

Example:

```sh
cat < missing-input.txt > created-output.txt
```

Redirections are processed by the shell in **left-to-right order**. In this command, `< missing-input.txt` precedes `> created-output.txt`. If opening input fails, the shell can stop before creating output.

Reverse the order:

```sh
cat > created-output.txt < missing-input.txt
```

This time, the shell can **create/truncate `created-output.txt` first** and only then discover `missing-input.txt` is missing. Even though `cat` fails to run, the output file may already have been altered.

Redirection order therefore affects **not only where data flows**, but also **which side effects have already occurred at the moment an error happens**.

### Exit Codes Are Not a Rollback Mechanism

```sh
if cat < missing.txt > report.txt; then
    printf '%s\n' 'Succeeded'
else
    printf '%s\n' 'Failed or could not read input' >&2
fi
```

The snippet handles the error branch, yet if `report.txt` was already truncated during redirection, the `else` branch does not restore its data. For scripts updating critical files, **preventing side effects until success** is better than trying to "recover after failure".

In Bash:

```bash
set -euo pipefail
```

can make a script stop when certain commands or pipelines fail, yet **`set -e` has contextual exceptions in shell conditionals/logic**, and **cannot undo file truncation that already happened earlier**. Never use `set -e` as a substitute for temporary files, result validation, and safe replacement workflows.

## 11. PowerShell: `>` Can Also Overwrite Files Before Processing Completes

PowerShell has its own **stream** model (Success, Error, Warning, Verbose, Debug, Information) alongside native program stdin/stdout/stderr. `>` in PowerShell redirects the **Success stream** to a file, using a mechanism akin to `Out-File` for PowerShell objects.

```powershell
# PowerShell: write fresh then append to file
'First line' > output.txt
'Next line' >> output.txt

# Use explicit cmdlet when customization is needed
'New content' | Out-File -FilePath output.txt
'Additional line' | Out-File -FilePath output.txt -Append
```

When using `>` or `Out-File` without `-Append`, the target file can be **created or overwritten** when the output mechanism initializes, not only after all input data has been read and validated.

**Unsafe commands if source and target are the same file:**

```powershell
# DO NOT run on real data!
Get-Content -LiteralPath '.\data.txt' > '.\data.txt'

# Also DO NOT use to update the source file in place:
Get-Content -LiteralPath '.\data.txt' |
    Where-Object { $_ -match 'ERROR' } |
    Set-Content -LiteralPath '.\data.txt'
```

Do not assume `Get-Content` finishes reading everything before the destination file opens for writing: pipelines stream items through stages, and accessing the same file can cause emptied data, incomplete reads, or file-sharing errors depending on version and system. To **filter and replace** data, write to a separate temporary file first.

### PowerShell Pattern with a Temporary File

The example below runs only in a test directory, replacing content only if reading and transforming succeed:

```powershell
$ErrorActionPreference = 'Stop'
$dir = Join-Path $env:TEMP 'redirect-demo'
New-Item -ItemType Directory -Path $dir -Force | Out-Null
$target = Join-Path $dir 'data.txt'

@('ERROR: sample', 'OK: sample') |
    Set-Content -LiteralPath $target -Encoding utf8

$temp = Join-Path $dir ('.rewrite.' + [guid]::NewGuid().ToString('N'))
try {
    Get-Content -LiteralPath $target |
        ForEach-Object { $_ -replace 'ERROR', 'INFO' } |
        Set-Content -LiteralPath $temp -Encoding utf8 -ErrorAction Stop

    if (-not (Test-Path -LiteralPath $temp -PathType Leaf)) {
        throw 'Failed to create output file'
    }

    # On Windows, replaces an existing file with another file.
    # Both files must be on compatible locations/filesystems.
    [System.IO.File]::Replace($temp, $target, $null)
}
finally {
    if (Test-Path -LiteralPath $temp) {
        Remove-Item -LiteralPath $temp -Force
    }
}
```

The example uses .NET's `File.Replace` on Windows with **two existing files**. That API has filesystem/permission requirements and can throw on replacement; verify environment support, metadata preservation needs, and concurrent-write rules. If the environment does not support `File.Replace`, pick an appropriate replacement mechanism and **do not claim `Move-Item -Force` is atomic across all Windows setups/filesystems**.

**Encoding note:** Windows PowerShell 5.1 and PowerShell 7 have different default encodings for several cmdlets and redirections. Notably, PowerShell 7.4 changed stdout redirection for certain native programs to preserve byte streams. When writing text files, explicitly select an appropriate encoding; for binary data, avoid object-pipeline conversions that could alter bytes.

### PowerShell: Preventing Overwrites with `-NoClobber`

`Out-File` has a `-NoClobber` parameter to refuse writing to an existing file:

```powershell
'Create report once' | Out-File -FilePath '.\new-report.txt' -NoClobber
```

When the target exists, `Out-File` can report an error instead of overwriting. However, this **does not make all PowerShell commands non-overwriting**; `Set-Content`, `Add-Content`, and external programs each have their own behavior.

## 12. Windows CMD: `>` Is Also an Interpreter Operation

In Command Prompt, `>` redirects stdout to a file, `>>` appends, `2>` redirects stderr, and `<` reads stdin. The command below carries the same risk as POSIX sh:

```bat
rem ILLUSTRATION ONLY — DO NOT run on files to keep
type report.txt > report.txt
```

`cmd.exe` can open/truncate `report.txt` before `type` reads its contents. `type` is an internal CMD command, yet the principle does not depend on whether the program is an `.exe`.

For batch scripts needing to redirect both stdout and stderr:

```bat
someprogram.exe > output.log 2>&1
```

Just like POSIX, redirection order in CMD requires careful attention. However, CMD has **quoting rules, `%NAME%` expansion, delayed expansion**, and special-character parsing that differ from Bash.

A simple batch example writing to a separate file:

```bat
@echo off
rem Run in a test directory; source must exist.
sort < data.txt > sorted.tmp
if errorlevel 1 exit /b 1
move /y sorted.tmp data.txt >nul
if errorlevel 1 exit /b 1
```

If `sort` fails, the script stops before `move`; the source file is not truncated by redirection. Still, `move /y` **does not guarantee atomicity or metadata preservation** across all systems; a fixed name like `sorted.tmp` also risks collisions across concurrent runs. For important workflows, use unique temporary names, verification/backups, and an appropriate replacement mechanism. Avoid running multiple batch instances modifying the same path concurrently.

## 13. Three Advanced Scenarios Easy to Misunderstand

### 13.1. `exec > file` Changes stdout of the Running Shell

In POSIX sh/Bash, `exec` used with redirections yet **without a program name** can alter file descriptors of the **current shell itself**:

```sh
# Example inside a standalone script; avoid running accidentally in an interactive shell
exec > run.log 2>&1
printf '%s\n' 'Starting job'
printf '%s\n' 'Test error' >&2
```

`run.log` is created/truncated **right at the `exec > run.log` line**. Subsequent commands use the redirected output; there is no need to repeat `> run.log` on every command.

If you want to **append logs** across runs:

```sh
exec >> run.log 2>&1
```

This avoids truncating old contents via `>`, yet does not solve concurrency if multiple scripts append to the same file. To restore original stdout/stderr in the current shell, save descriptors beforehand—e.g. in Bash `exec 3>&1` and `exec 1>&3 3>&-` when done; test inside a subshell or separate script so you do not lose terminal output.

### 13.2. `sudo command > file` Does Not Elevate Privileges for Redirection

In POSIX sh/Bash, with:

```sh
# Illustration: may fail due to insufficient write permission on destination
sudo some_tool > /root/protected-output.txt
```

the **current** shell handles `> /root/protected-output.txt`. Running `some_tool` with elevated privileges **does not grant the parent shell privilege to open the redirection target**. Therefore, the line above can fail with `Permission denied` and `some_tool` never runs.

To execute in an environment with proper permissions, choose a mechanism where writing the destination runs with valid privileges. A common pattern is:

```sh
# Technical illustration only; sudo tee directly overwrites the target file!
printf '%s\n' 'Controlled content' |
    sudo tee /root/protected-output.txt > /dev/null
```

Here `tee` runs elevated and opens the destination itself. **Never run directly against critical configs** when safe updates are needed; apply temporary files, validation, and administrative replacement mechanisms. Never splice untrusted data into `sudo sh -c '...'` strings that could be re-parsed as shell code.

### 13.3. "Before the Command Runs" Does Not Mean "Before Any Evaluation"

The shell can perform **variable expansion, command substitution, and target filename computation** while preparing a command. For example:

```sh
printf '%s\n' "$(date)" > today.txt
```

`date` inside `$(...)` runs during expression expansion. After required setup steps, the shell configures redirection for the main `printf` command.

Thus, the accurate statement is: **output redirection is established before primary execution of the simple command begins**, not a guarantee that the shell has executed zero expansions or subcommands beforehand. Evaluation timing and scope must be analyzed carefully in complex scripts.

### 13.4. Always Quote the Target Filename When It Comes from a Variable

```sh
output='./december report.txt'
printf '%s\n' 'Content' > "$output"
```

Quoting prevents the shell from interpreting spaces or wildcard patterns in the path unexpectedly (some shells report `ambiguous redirect` if expansion yields multiple words). Yet **quoting does not prevent truncation**: it only ensures redirection targets a single intended path. Verify the target path before writing and use a temporary-file design if existing contents matter.

## 14. Decision Table: Which Mechanism to Use?

| Goal | Common Approach | Warning |
|---|---|---|
| Create a fresh report, accepting replacement of old content | `tool > report.txt` | Can truncate file even if tool fails to run |
| Add new logs to end of file only | `tool >> run.log` | Does not truncate, yet can interleave when multiple processes write |
| Redirect only stderr to a file | `tool 2> errors.txt` | `errors.txt` itself is also truncated if it already exists |
| Merge stdout and stderr into the same file | `tool > all.log 2>&1` | Left-to-right order determines routing |
| Avoid overwriting when file exists | `set -C` / `Out-File -NoClobber` | Protection scope varies across shells and tools |
| Modify contents of the **source file itself** | Write temp file, verify, then replace | Account for metadata, symlinks, locks, backups |
| Filter files and save results | Use a destination **different** from source or temp workspace | Never use a pipeline writing straight onto input |
| Tool has its own `-o` or `--output` | Read docs on how the tool manages output | Never assume input=output is supported by default |
| Workflow requiring crash durability | System transactions/fsync/backups | Atomic rename does not mean data was synced to disk |
| Output is binary data in PowerShell | Use byte-preserving APIs/PowerShell version | Avoid accidental encoding conversion via text pipelines |

## 15. Practice Exercises with Solutions

### Exercise A — Predict the State of Two Files

Suppose `first.txt` and `second.txt` already contain data. In POSIX sh:

```sh
printf 'RESULT\n' > first.txt > second.txt
```

**Question:** After the command, which file holds the result?

**Answer:** The shell opens/truncates `first.txt` first, then opens/truncates `second.txt`. Final stdout points to `second.txt`, so it holds `RESULT`; `first.txt` was truncated and is normally empty.

### Exercise B — Is the File Safe If the Command Fails?

In a test directory:

```sh
printf 'DO NOT LOSE\n' > protected-demo.txt
nonexistent_command_12345 > protected-demo.txt
```

**Question:** The second command does not exist; is `protected-demo.txt` guaranteed to keep its data?

**Answer:** No. The shell can truncate the file while opening redirection before discovering the program is missing. A failed command or non-zero exit code **does not roll back**.

### Exercise C — Distinguish Two stderr Orderings

```sh
sh -c 'printf "O\n"; printf "E\n" >&2' > both.txt 2>&1
sh -c 'printf "O\n"; printf "E\n" >&2' 2>&1 > just-output.txt
```

**Question:** Do `both.txt` and `just-output.txt` have the same content?

**Answer:** No. `both.txt` receives both `O` and `E`. `just-output.txt` receives only stdout `O`; stderr `E` goes to the **original stdout target** (usually the terminal). Never assume redirection expression order is unimportant.

### Exercise D — Choose a Transformation Method Without Corrupting Source

You need to replace every `WARN` with `WARNING` in `alerts.txt` while preserving the original until processing succeeds. Which approach is suitable?

1. `sed 's/WARN/WARNING/g' alerts.txt > alerts.txt`.
2. `cat alerts.txt | sed 's/WARN/WARNING/g' > alerts.txt`.
3. `sed 's/WARN/WARNING/g' alerts.txt > tmp-file`; inspect results and then replace using an appropriate operation.

**Answer:** **Option 3**. Option 1 truncates the source before `sed` reads; option 2 creates a race between the reader process and output redirection. In real deployments, create the temporary file **in the same directory** with a unique name, clean up on failure, and account for backups/metadata.

### Exercise E — Understanding Limits of `noclobber`

```sh
(
    set -C
    printf 'OK\n' > example.txt
    printf 'APPENDED\n' >> example.txt
)
```

Suppose `example.txt` already exists and is a regular file. **Answer:** Redirection `> example.txt` typically reports an error due to noclobber; redirection `>> example.txt` can still append. `noclobber` does not lock a file against all types of writes.

## 16. Checklist and Takeaways

When you see a command containing `>`, `2>`, or `&>`, ask yourself:

1. Does the **target filename** already exist? Does it match or point to the same data as an input file?
2. **When** is the file opened, and in what order are redirections evaluated?
3. If the program errors, does not exist, or emits no output, **was the target file truncated beforehand**?
4. Are pipelines, `tee`, or parallel processes making read/write ordering non-deterministic?
5. Should this **append** instead of overwriting, or **prevent overwrites** with an appropriate mechanism?
6. When updating the source data itself, are **temp files, output checks, safe replacement, and backups** in place?
7. Is this running in **Bash/POSIX sh, PowerShell, or CMD**? Are streams, quoting, encoding, exit codes, and side effects equivalent?

**Conclusion:** Redirection is a **stream-setup step before the main command runs**, not a "write final results after the program succeeds" stage. With `>`, creating or truncating a file can occur **even if the program never runs or fails**. When transforming a file with existing data, the reliable approach is to **write to a separate file, verify it, and only then replace the original**, rather than aiming stdout at the source file itself.

### Technical References

- [GNU Bash Manual — Redirections](https://www.gnu.org/software/bash/manual/html_node/Redirections.html).
- [GNU Bash Manual — The Set Builtin (`noclobber`)](https://www.gnu.org/software/bash/manual/html_node/The-Set-Builtin.html).
- [POSIX Shell Command Language — Redirection](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html).
- [Microsoft Learn — about_Redirection (PowerShell)](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_redirection).
- [Microsoft Learn — Out-File (`-Append`, `-NoClobber`)](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/out-file).
- [Microsoft Learn — File.Replace Method (.NET)](https://learn.microsoft.com/en-us/dotnet/api/system.io.file.replace).