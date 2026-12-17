# Connecting the Output of One Command to the Input of the Next

In the terminal, you can take the output of one program as the input for another program without creating intermediate files:

~~~bash
printf '%s\n' banana apple banana | sort | uniq -c
~~~

On a typical Unix-like system, the result is:

~~~text
      1 apple
      2 banana
~~~

The **`|` (pipe)** symbol tells the shell to connect the **standard output (`stdout`)** of the preceding command to the **standard input (`stdin`)** of the following command. As a result, many small tools such as `grep`, `sort`, `uniq`, and `wc` can work together as a data-processing **pipeline**.

However, `|` does not simply mean "run the next command": it creates a **data transmission channel**. It does not forward `stderr` by default, does not guarantee every program reads `stdin`, and the exit status of the pipeline can mask an error in the first command. In PowerShell, a pipeline also has a fundamental difference: between many cmdlets, it passes **objects** rather than just a text stream.

This lesson belongs to the **Pipelines and Command Chaining** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. It helps you connect commands properly, understand quoting, I/O streams, exit codes, process control, and choose suitable Bash/PowerShell syntax for safe, testable automation.

> **Scope:** The primary examples use Bash and Unix-like tools. Features such as `PIPESTATUS`, `pipefail`, `|&`, and process substitution belong to Bash or certain supporting shells; not all of them are part of the POSIX `sh` standard. PowerShell examples are noted separately—do not copy syntax directly between the two shells.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the **stdout → pipe → stdin** mechanism and the difference between a pipeline and running two independent commands.
- Build multi-stage pipelines to filter, sort, count, and transform data.
- Distinguish `stdout`, `stderr`, redirection `>`, and the pipe operator `|`.
- Know when `2>&1` or `|&` sends stderr into the pipeline, and when the two streams should not be merged.
- Read the **exit status** of a pipeline accurately; use `$?`, `PIPESTATUS`, and `set -o pipefail` in Bash.
- Understand how a stage that **reads early and exits**, **buffering**, and **SIGPIPE** can affect earlier stages.
- Recognize why a variable modified inside a `while read` loop after a pipe may remain unchanged in the parent shell.
- Preserve argument boundaries with quoting, handle filenames containing spaces/newlines, and avoid turning data into shell code.
- Distinguish **Unix byte/text tool pipelines** from **PowerShell object pipelines**, and choose portable options when running scripts.

## 2. Which Streams Does a Pipeline Connect?

Every typical CLI program has three standard channels:

| Channel | Common Unix file descriptor | Role |
| --- | --- | --- |
| Standard input | `0` | Receives input data |
| Standard output | `1` | Outputs normal results |
| Standard error | `2` | Outputs diagnostics or error messages |

When running:

~~~bash
producer | consumer
~~~

the shell arranges for the **stdout of `producer`** to go into the **stdin of `consumer`**. The stderr of `producer` does **not** pass through that pipe by default.

~~~mermaid
flowchart LR
    A["producer"] -->|"stdout / fd 1"| B["Pipe"]
    B -->|"stdin / fd 0"| C["consumer"]
    A -->|"stderr / fd 2"| D["Terminal or another stderr destination"]
    C -->|"stdout"| E["Terminal or next stage"]
    C -->|"stderr"| F["Terminal or another stderr destination"]
~~~

A small example:

~~~bash
printf '%s\n' one two three | wc -l
~~~

`printf` writes three lines. `wc -l` reads bytes from stdin, counts newline characters, and prints the result:

~~~text
3
~~~

Bash **does not treat the output of `printf` as a new command name**. It creates a data transfer path between the two programs.

### Checking whether a command reads stdin

Many Unix utilities read stdin if they do **not** receive a filename:

~~~bash
printf '%s\n' alpha beta | sort
printf '%s\n' alpha beta | grep -F 'beta'
printf '%s\n' alpha beta | wc -l
~~~

However, not every program reads stdin by default. For example, `git status` typically reads data from the repository and its own arguments rather than automatically processing lines piped to stdin as a list of files. The **contract of the receiving command** determines whether the data is consumed.

## 3. Reading Each Part of a Pipeline

Consider:

~~~bash
printf '%s\n' warn error info error |
  grep -F 'error' |
  sort |
  uniq -c
~~~

The data stream flows through the stages:

1. `printf` generates four lines: `warn`, `error`, `info`, `error`.
2. `grep -F 'error'` keeps only the two lines containing the literal string `error`.
3. `sort` sorts the kept lines.
4. `uniq -c` merges **adjacent identical** lines and prints the occurrence count.

Result:

~~~text
      2 error
~~~

Here, the newline after `|` is understood by Bash as continuing the pipeline: the shell is waiting for the command on the right side of the pipe. Therefore, it is not necessary to add `\` at the end of lines that already end with `|`.

### Why must `sort` precede `uniq -c`?

`uniq` only merges **adjacent** lines. For example:

~~~bash
printf '%s\n' apple banana apple | uniq -c
~~~

may print:

~~~text
      1 apple
      1 banana
      1 apple
~~~

Whereas:

~~~bash
printf '%s\n' apple banana apple | sort | uniq -c
~~~

merges the two `apple` lines into one group:

~~~text
      2 apple
      1 banana
~~~

**The meaning of a pipeline depends on the order of transformations.** Swapping `sort | uniq -c` to `uniq -c | sort` is a different problem.

## 4. How a Pipeline Differs from `;`, `&&`, and `||` Command Lists

Bash has several command-chaining operators. They are not interchangeable.

| Syntax | Relationship between two commands | Is stdout automatically connected to the next command's stdin? |
| --- | --- | --- |
| `A \| B` | Connects data streams; components may run concurrently | **Yes**, stdout of A into stdin of B |
| `A ; B` | Executes A, then executes B | **No** |
| `A && B` | Runs B only if A succeeds according to shell status | **No** |
| `A \|\| B` | Runs B if A fails according to shell status | **No** |
| `A &` | Runs A in the background according to shell rules | **No** |

Example:

~~~bash
printf 'alpha\n' ; wc -l
~~~

The `wc -l` command **does not automatically receive** the string `alpha`: without an input file, it may wait for terminal stdin. This is an example of **sequential execution**, not data transfer.

By contrast:

~~~bash
printf 'alpha\n' | wc -l
~~~

is a true pipeline: `wc` receives the `alpha` line via stdin.

**Avoid confusion:** `&&` and `||` decide **whether to invoke the next command based on status**; `|` decides **stream connection**. A script can combine them intentionally, but you must first understand how Bash computes the status of the entire pipeline.

## 5. It Is Not "First Command Finishes Before the Next Starts"

A pipeline does not necessarily operate like two sequential steps creating files. The shell typically launches the components so that they **can run concurrently**:

~~~bash
producer | filter | consumer
~~~

When `producer` writes bytes into the pipe:

- `filter` can read and process data as it arrives.
- `consumer` can start receiving output from `filter` before `producer` finishes.
- If a stage processes slowly, the pipe has a bounded buffer and can cause the writing stage to **wait**.
- If a stage **accumulates data** before returning results, downstream may not see anything immediately.

~~~mermaid
flowchart LR
    P["Producer: writes data incrementally"] --> Q["Pipe with finite buffer"]
    Q --> F["Filter: reads / transforms"]
    F --> R["Pipe with finite buffer"]
    R --> C["Consumer: reads results"]
~~~

This is a **streaming** mechanism, not a promise that every stage always produces output line by line immediately.

### `sort` may wait for a large amount of data

~~~bash
printf '%s\n' z a q | sort
~~~

`sort` needs to know the ordering of the data; it may read most or all of the input before printing. Therefore, a pipeline containing `sort` often **does not display lines one by one as the producer emits them**.

Some programs also change **buffering** depending on whether stdout goes to a terminal or a pipe. For example, a program using the C library may line-buffer stdout when writing to a terminal, but block-buffer when writing through a pipe. If results appear slowly, the cause may be **buffering or program logic**, not a broken `|`.

## 6. Only Stdout Enters the Pipe; Where Does Stderr Go by Default?

Try a program that intentionally writes to both streams:

~~~bash
bash -c '
  printf "DATA\n"
  printf "WARNING\n" >&2
' | wc -l
~~~

By default, `wc -l` counts only **DATA** and prints `1`. The `WARNING` line is still written to the first command's stderr, typically appearing on the terminal.

Path:

~~~text
stdout: DATA\n     → pipe → wc -l → 1
stderr: WARNING\n  → terminal
~~~

To send **both stdout and stderr** of the first command into the pipe, Bash allows:

~~~bash
bash -c '
  printf "DATA\n"
  printf "WARNING\n" >&2
' 2>&1 | wc -l
~~~

In a typical context, `wc -l` receives two lines and prints `2`. The `2>&1` syntax redirects stderr to the **current stdout destination** of the first command, which at this point is the pipe.

Bash also has a shorthand form:

~~~bash
bash -c 'printf "DATA\n"; printf "WARNING\n" >&2' |& wc -l
~~~

`|&` connects both stdout **and** stderr of the command on the left to the pipe under Bash semantics.

### When should you avoid mixing stderr and stdout?

Suppose a script wants to filter JSON data only from stdout:

~~~bash
generate-json | jq -r '.items[]'
~~~

If `generate-json` also prints warnings to stderr, merging stderr into the pipe can cause `jq` to receive **non-JSON text** and fail. When data is machine-readable, it is **usually best to keep stderr separate** so downstream input is not corrupted.

`jq` in this example is an optional utility and `generate-json` is just an illustrative program name. Use commands corresponding to your actual environment.

## 7. How Do Redirection and Pipelines Interact?

The shell does not only have `|`; it also has `>`, `<`, `2>`, and other ways of opening files or changing file descriptors. A redirection on a pipeline component can **alter the path the pipe intended to use**.

Compare:

~~~bash
producer | consumer
~~~

with:

~~~bash
producer > output.txt | consumer
~~~

In the second statement, stdout of `producer` is redirected **into `output.txt` instead of the pipe**. `consumer` typically receives no stdout data from the producer and may read EOF.

To both save data in a file and pass it along the pipeline, use `tee`:

~~~bash
producer | tee output.txt | consumer
~~~

`tee` reads stdin, writes a copy to `output.txt`, and continues writing the data through stdout to `consumer`.

### Redirecting only the producer's stderr

~~~bash
producer 2> errors.log | consumer
~~~

The stdout path still goes into the pipe. Stderr is written to the file `errors.log`. This is useful when you need to **keep error logs without corrupting the data**.

Notes:

- `> output.txt` normally **creates or overwrites** an existing file according to shell rules and settings such as `noclobber`.
- `>> output.txt` **appends** content rather than truncating/recreating a file from scratch.
- `2> errors.log` may overwrite the old log; `2>> errors.log` appends.
- If the producer or consumer fails while opening a redirection, the pipeline may not execute as intended.

Do not use the same path as both the **input file** and a **truncated destination** of a pipeline without explicitly controlling ordering: you may wipe out the input data before the program gets to read it.

## 8. `tee`: Keeping a Copy Without Breaking the Stream

`tee` is designed to take one stdin stream and write it to **stdout** and **one or more files**.

~~~bash
printf '%s\n' alpha beta gamma |
  tee captured.txt |
  grep -F 'beta'
~~~

Typically:

- `captured.txt` contains all three lines.
- `grep` prints only `beta` to the terminal.
- If `tee` encounters no write errors, the data reaching downstream is the data it received on stdin.

~~~mermaid
flowchart LR
    A["Producer"] --> T["tee captured.txt"]
    T --> F["captured.txt"]
    T --> P["Pipe to grep"]
    P --> U["Terminal"]
~~~

### When you need to log content passing through a pipeline

~~~bash
mytool --list |
  tee run-output.log |
  wc -l
~~~

The goal is both to **save stdout data for inspection** and to let `wc` count lines. If sensitive data is present, do not log it indiscriminately. Choose appropriate paths, permissions, and file retention lifecycles.

`tee` does not automatically guarantee that every downstream branch succeeds. If a consumer closes the pipe early, `tee` may encounter a write error or related signal; how the utility handles these errors depends on its implementation and `tee` options.

## 9. Counting Lines, Counting Bytes, and Filtering Data Properly

A pipeline can carry **text or byte data**. Choose the appropriate counting command:

~~~bash
printf 'abc\nxyz\n' | wc -l
printf 'abc\nxyz\n' | wc -c
~~~

On systems using ASCII characters for the example data, the results are respectively:

~~~text
2
8
~~~

- `wc -l` counts **the number of newline characters** in the data, not directly "the number of valid records".
- `wc -c` counts **bytes**.
- `wc -m` on supporting implementations counts **characters** according to locale, which can differ from bytes for UTF-8.

If the final line lacks a newline character:

~~~bash
printf 'alpha' | wc -l
~~~

the result is typically `0`, even though the data contains `alpha`. So when saying "line count", clarify whether a line definition requires a trailing newline.

### `grep` filters without altering the diagnostic stream

~~~bash
printf '%s\n' error warning error |
  grep -F 'error' |
  wc -l
~~~

`grep -F` searches for a **literal string** instead of interpreting the pattern as a regular expression. In this case, two lines match.

To avoid patterns starting with `-` being treated as options, common `grep` implementations support `--`:

~~~bash
pattern='-ERROR'
printf '%s\n' 'a-ERROR' 'OK' |
  grep -F -- "$pattern"
~~~

Quotes `"$pattern"` keep the pattern as a single argument. `--` is a convention supported by many CLIs, though not every CLI on every system accepts this option.

## 10. Quoting in a Pipeline Still Follows Shell Rules

A pipe **does not fix** argument-splitting bugs caused by missing quoting:

~~~bash
file='/tmp/my reports/input.log'

# Correct if the file exists:
cat -- "$file" | grep -F 'ERROR'
~~~

`"$file"` ensures the path containing spaces is passed as **one argument** to `cat`. If you write `cat -- $file`, Bash may split it into multiple arguments.

### Keep data as data

A string produced by a pipeline **does not automatically become a shell command**:

~~~bash
printf '%s\n' 'echo hello; whoami' | cat
~~~

`cat` only prints the received content. It does not execute `echo hello` or `whoami`. However, if you write logic such as:

~~~bash
# Do not do this with untrusted input:
# eval "$(untrusted-producer)"
~~~

you are asking Bash to **re-parse the content as shell code**, creating a command injection risk. Define clear input contracts and use data parsers or separate arguments instead.

### Do not wrap the pipe operator in quotes

~~~bash
printf '%s\n' alpha | wc -l
~~~

The `|` symbol is a **syntax operator**. If you write:

~~~bash
printf '%s\n' 'alpha | wc -l'
~~~

then `| wc -l` is merely **literal data**, not a pipeline.

## 11. Default Exit Status of a Bash Pipeline

This is essential to understand before writing reliable scripts.

In Bash, **when `pipefail` is not enabled**, the exit status of a normal pipeline is the **exit status of the last command**.

Example:

~~~bash
bash -c 'exit 7' | cat
pipeline_status=$?
printf 'pipeline_status=%s\n' "$pipeline_status"
~~~

`bash -c 'exit 7'` returns `7`; `cat` simply reads EOF and typically exits `0`. Therefore, the entire pipeline may be considered successful:

~~~text
pipeline_status=0
~~~

This does **not** mean all components succeeded.

### Why is this dangerous in automation?

~~~bash
generate-report | gzip > report.gz
~~~

If `generate-report` fails but `gzip` produces an empty or incomplete compressed file and exits `0`, a script that checks only the default exit status may falsely conclude the entire pipeline succeeded.

**Note:** In pipeline examples, files or applications may also be affected by failures to open redirections, filesystem issues, or resource limits; therefore, thorough error checking requires inspecting both individual stages and output files.

## 12. `PIPESTATUS`: Inspecting Each Component's Status in Bash

Bash provides the special array `PIPESTATUS`. Immediately after a foreground pipeline, it holds the exit status of each component **from left to right**.

Example:

~~~bash
bash -c 'exit 7' | cat
statuses=("${PIPESTATUS[@]}")

printf 'Number of stages: %s\n' "${#statuses[@]}"
printf 'Exit codes: %s\n' "${statuses[*]}"
~~~

Expected output:

~~~text
Number of stages: 2
Exit codes: 7 0
~~~

**Why save it immediately?** `PIPESTATUS` is updated when Bash executes the next command. Even an assignment or `printf` after the pipeline can overwrite the information you wanted to inspect. Thus:

~~~bash
producer | consumer
statuses=("${PIPESTATUS[@]}")
~~~

is a convenient pattern when you want to preserve stage statuses for later analysis.

**Do not use the following order if you need the entire status array:**

~~~bash
producer | consumer
# status=$?          # A new command, which can change PIPESTATUS.
# echo "${PIPESTATUS[*]}"  # May no longer hold the pipeline's statuses.
~~~

`PIPESTATUS` is a **Bash** feature, not a shared array in POSIX `sh` or PowerShell.

## 13. `pipefail`: Detecting Failures in Earlier Components

In Bash:

~~~bash
set -o pipefail
~~~

when enabled, the exit status of a normal pipeline becomes the **exit status of the rightmost command that exited non-zero**; if **all** succeed, the pipeline returns `0`.

~~~bash
set -o pipefail

bash -c 'exit 7' | cat
status=$?

printf 'pipefail_status=%s\n' "$status"
~~~

Expected output:

~~~text
pipefail_status=7
~~~

Comparison with `PIPESTATUS`:

| Inspection method | What do you get? |
| --- | --- |
| Default `$?` | Exit status of the **last command** in the pipeline |
| `$?` with `pipefail` enabled | Exit status of the rightmost failing component, or `0` if all succeed |
| `PIPESTATUS` (Bash) | **List of exit statuses of every component** immediately after the pipeline |

### What does `set -euo pipefail` mean?

A common configuration in Bash scripts:

~~~bash
set -euo pipefail
~~~

- `-e` (`errexit`): in certain contexts, exits when a command returns a failure status; has many exceptions.
- `-u` (`nounset`): reports an error in many cases when reading an unset variable.
- `-o pipefail`: changes how the pipeline exit status is aggregated.

Do not interpret `set -e` as "every error is always caught". Conditions in `if`, `while`, `&&`/`||` lists, command substitutions, and other contexts follow special rules. For critical actions, check results explicitly.

### When no match is also a non-zero code

`grep` normally returns:

- `0`: at least one matching line found;
- `1`: **no matching lines**;
- a value greater than 1: an error per the utility/implementation rules.

Therefore:

~~~bash
set -o pipefail
printf '%s\n' alpha beta | grep -F gamma | wc -l
status=$?
~~~

`wc` may print `0`, yet the pipeline returns a non-zero status because `grep` **found no matches**. That is not necessarily a system error; your application must decide whether "no match" is a valid condition or a failure.

Do not blindly append `|| true` to every pipeline: it can **mask real errors**. If no match is normal, handle each status explicitly or use a filter with an appropriate status contract.

## 14. Early Exit, `head`, and `SIGPIPE`

A consumer may stop reading **before the producer finishes writing all data**. For example:

~~~bash
seq 1 100000 | head -n 3
~~~

`head` reads three lines and may close the read end. A producer still writing to the closed pipe may receive **SIGPIPE** or a **broken pipe** error. The shell can represent signal termination with a non-zero exit status, commonly `128 + signal number`; for SIGPIPE on many Unix systems, the commonly seen number is `141`. **Do not hardcode `141` across all platforms.**

This has consequences:

- When only the first few lines are needed, `head` exiting early is **intentional** behavior.
- With `pipefail` enabled, the pipeline may have a non-zero status due to the producer receiving SIGPIPE even though the consumer got all the data it wanted.
- If the producer must complete side-effecting work, **do not** pair it with an early-closing consumer while expecting the producer to finish everything.

### Distinguishing data errors from intentional stream closure

Not every SIGPIPE is an incident. Yet you should not ignore every SIGPIPE either, because it can occur due to an error or unexpected downstream exit. When implementing, determine:

1. Is the consumer allowed to stop reading early?
2. Does the producer need to finish all data/side effects?
3. Which exit statuses count as success under the contract?
4. Should the design be changed to avoid early-reading commands?

`pipefail` helps **observe** status; it does not make business decisions for you.

## 15. Pipelines and `while read` Loops: The Subshell Trap

Bash has a confusing trait: many pipeline components run in a **subshell environment**.

~~~bash
count=0

printf '%s\n' alpha beta |
  while IFS= read -r line; do
    ((count += 1))
  done

printf 'count=%s\n' "$count"
~~~

In standard Bash configurations, `while` on the right side of a pipe runs in a subshell; the `count` variable in the **parent shell** may therefore remain `0`.

### One way to avoid subshell dependency

Bash supports process substitution:

~~~bash
count=0

while IFS= read -r line; do
  ((count += 1))
done < <(printf '%s\n' alpha beta)

printf 'count=%s\n' "$count"
~~~

In normal configurations, `count=2` because **the loop runs in the current shell**, while `printf` generates data for the loop's input.

Remember, however: **the exit status of the producer inside `<(...)` is not automatically folded into the exit status of the `while` loop**. If you need to verify the producer succeeded, design separate process/input checks.

### The `lastpipe` exception

Bash has a `lastpipe` option; under suitable conditions when job control is disabled, the last element of a pipeline can run in the current shell. Thus, the claim "every loop after a pipe always runs in a subshell" is **not entirely accurate**.

For scripts requiring cross-environment compatibility, do not implicitly rely on `lastpipe`. Choose an explicit pattern, such as passing results via stdout, using redirection, or using process substitution if the interpreter supports it.

## 16. Filenames Cannot Always Be Separated by Newlines

A real-world bug is processing filenames line by line:

~~~bash
# Not safe for all Unix filenames:
find . -type f | while read file; do
  printf 'Found: %s\n' "$file"
done
~~~

Unix filenames can contain **spaces**, **tabs**, and even **newline characters**. Treating each line as a filename breaks when a filename contains a newline; `read` without `-r` can also process backslashes unexpectedly.

### Use NUL bytes as the delimiter when appropriate

In Bash with a `find` utility that supports `-print0`:

~~~bash
find . -type f -print0 |
  while IFS= read -r -d '' path; do
    printf 'File: %q\n' "$path"
  done
~~~

- `-print0` emits each filename followed by a **NUL** byte terminator.
- `IFS=` avoids whitespace trimming under IFS rules when reading.
- `read -r` preserves literal backslashes.
- `-d ''` in Bash reads up to NUL.
- `printf '%q'` prints filenames in a format where special characters are easy to inspect.

**Not every program accepts NUL-delimited data.** Some utilities support `-0` or `-z`, depending on the program and platform. When using `xargs -0`, `sort -z`, or similar options, verify your utility build supports them.

Because Bash string variables do not normally hold NUL bytes, do not use command substitution `$(find ... -print0)` to "collect NUL data" and then re-parse it as a string.

## 17. A Pipeline Is a Byte Stream, Not a Bash Object List

A typical Unix tool pipeline transfers **bytes** across the pipe. It does not automatically store "each line as an object", nor does it preserve numeric types or language data tables.

Example:

~~~bash
printf '%s\n' 12 3 | sort
~~~

`sort` sorts according to string/collation rules by default, so with an appropriate locale it may output:

~~~text
12
3
~~~

If you want numeric sorting:

~~~bash
printf '%s\n' 12 3 | sort -n
~~~

typically outputs:

~~~text
3
12
~~~

It is the same byte stream, but **the receiving program's logic** determines the result. Do not assume text `12` turns into an integer automatically when passed through a pipe.

### Locale and encoding also matter

~~~bash
LC_ALL=C sort input.txt
~~~

`LC_ALL=C` makes `sort` use C locale rules for that specific invocation. If sorting/comparison stages use different locales, ordering can differ. This is especially important when `sort` feeds `uniq` or `comm`.

With UTF-8 or binary data, determine whether the downstream program expects **bytes**, **text in a specific encoding**, or **records split by a specific delimiter**. The pipeline does not automatically convert formats for you.

## 18. PowerShell: Pipelines Between Cmdlets Usually Pass Objects

In PowerShell, the expression:

~~~powershell
Get-Process |
    Sort-Object CPU -Descending |
    Select-Object -First 5 Name, CPU
~~~

typically passes **process objects** between cmdlets. `Sort-Object` can read the `CPU` property; `Select-Object` creates result objects with the selected properties. This is not simply slicing text printed on the terminal.

~~~mermaid
flowchart LR
    G["Get-Process: Process objects"] --> S["Sort-Object by CPU property"]
    S --> P["Select-Object: Name, CPU"]
    P --> O["Result objects / formatter"]
~~~

### Filtering by property example

~~~powershell
Get-ChildItem -LiteralPath '.' -File |
    Where-Object { $_.Length -gt 1024 } |
    Select-Object Name, Length
~~~

PowerShell filters by the `Length` property (file size in bytes) of each object, rather than splitting whitespace columns from `ls` output.

### Only the success stream enters the pipeline

PowerShell cmdlets use multiple logical streams: success, error, warning, verbose, debug, information. By default, `|` passes **success output** to the next step; errors/warnings may be displayed separately.

~~~powershell
Write-Output 'DATA' | ForEach-Object { $_.ToLowerInvariant() }
~~~

In this example, `ForEach-Object` receives the string `DATA` via the pipeline and produces `data`.

If you intentionally merge the error stream into the success stream using `2>&1`, downstream may receive **error record objects**, not just data strings. Therefore, do not automatically merge errors into a machine-readable data stream.

### Native executables in PowerShell

A program such as `git`, `python`, or `grep` (when installed) does not receive pipeline objects with cmdlet metadata. PowerShell must **convert data between the PowerShell pipeline and the native process's stdin/stdout**.

Different PowerShell versions differ in encoding, native argument passing, and byte-stream preservation. In particular, PowerShell 7.4 improved byte preservation in certain cases when chaining **native commands to native commands**. Do not assume a PowerShell pipeline and a Bash pipeline are byte-equivalent across all versions.

**Rule of thumb:** When both stages are cmdlets, think in terms of **objects and properties**. When a native program is involved, check the **stdin/stdout format, encoding, argv, and exit code** of that executable itself.

## 19. Windows Command Prompt and Shell Compatibility

Windows Command Prompt also has a pipe operator:

~~~bat
type input.txt | findstr /i "error"
~~~

- `type` prints file contents in text mode per `cmd.exe` rules.
- `findstr /i` filters lines matching a case-insensitive pattern.
- The pipe connects the output of the left side to the input of the right side using Command Prompt's mechanism.

However, that does not mean all Bash syntax works in `cmd.exe`:

- `grep`, `sort`, and `uniq` are not always preinstalled or do not share the same options.
- `PIPESTATUS` is a **Bash** array variable; it does not exist in the same way in batch.
- `set -o pipefail` is not a `cmd.exe` option.
- Quoting syntax, environment variables (`%NAME%`), and variable expansion differ from Bash.

### POSIX `sh` and Bash

Basic pipelines `A | B` are part of the POSIX shell and quite portable. However:

| Feature | Bash | POSIX `sh` |
| --- | --- | --- |
| `A \| B` | Yes | Yes |
| Redirection `2>&1` | Yes | Yes |
| Default exit status from last command | Yes | Yes, per standard pipeline rules |
| `set -o pipefail` | Yes | **Not guaranteed by POSIX `sh`** |
| `PIPESTATUS` array | Yes | No |
| `\|&` for stdout + stderr | Yes | Not guaranteed |
| `< <(...)` process substitution | Yes | Not part of POSIX `sh` |
| `read -d ''` | Yes in Bash | Not guaranteed |

If you use Bash-specific features, declare the appropriate interpreter and run with Bash:

~~~bash
#!/usr/bin/env bash
set -o pipefail
~~~

Do not invoke `sh script.sh` expecting the shell to switch to Bash solely because of the shebang.

## 20. Writing Pipelines with Error Control in CI Scripts

A self-contained example: read a log file, select lines containing the string `[ERROR]`, and write unique lines to an output file.

Illustrative Bash script:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

if (( $# != 2 )); then
  printf 'Usage: %s INPUT_LOG OUTPUT_FILE\n' "$0" >&2
  exit 2
fi

input=$1
output=$2

if [[ ! -f "$input" ]]; then
  printf 'Input is not a regular file: %s\n' "$input" >&2
  exit 2
fi

if [[ "$input" == "$output" ]]; then
  printf 'Must not overwrite the input file\n' >&2
  exit 2
fi

# awk returns 0 when no lines match, fitting the contract where
# "no errors recorded in the log" is a valid empty result.
if cat -- "$input" |
   awk 'index($0, "[ERROR]") > 0 { print }' |
   LC_ALL=C sort -u > "$output"; then
  printf 'Report created: %s\n' "$output"
else
  status=$?
  printf 'Report creation pipeline failed: %s\n' "$status" >&2
  exit "$status"
fi
~~~

The example requires `cat`, `awk`, `sort`, and Bash on a Unix-like system. Details:

1. `set -o pipefail` ensures the pipeline returns non-zero if `cat`, `awk`, or `sort` fails under Bash rules.
2. `"$input"` and `"$output"` protect spaces in paths.
3. `awk` uses `index` to filter for the **literal string `[ERROR]`**, not regex. If no lines match, it can exit `0` per the common `awk` contract.
4. `sort -u` sorts and deduplicates identical lines. The output order may differ from first appearance in the log.
5. `> "$output"` creates/overwrites the output file. **Do not use an output pointing to the same file/inode as the input**, including via symlink or hard link. The path string comparison in the example catches only **identical** names, not all path aliases.
6. `if ...; then ... else ...` handles failure status explicitly; it does not hide errors with `|| true`.

If the output is critical data, create a temporary file on the same filesystem, verify the whole pipeline succeeded, and **rename atomically when appropriate** rather than overwriting the destination up front. That is a higher reliability requirement, not behavior provided automatically by the pipe operator.

### If stderr needs to be saved to a log

You can replace the report step with separate routing logic to write stderr to a file, but do not mix stderr into the data output file. Control log file permissions and avoid logging sensitive information.

## 21. Workflow for Diagnosing a Misbehaving Pipeline

When a pipeline produces strange results, check in the following order:

1. **Isolate each stage:** run the producer alone to verify exact output.
2. **Check stderr:** are producer errors hidden or mixed into downstream stdin?
3. **Check the stdin contract:** does the consumer actually read from stdin, or does it require a filename or specific option?
4. **Check data boundaries:** newlines, NUL bytes, encoding, CSV columns, or JSON?
5. **Check filtering/sorting order:** are `sort`, `uniq`, and `grep` ordered logically?
6. **Check buffering:** which stage waits for EOF or holds data before printing?
7. **Check status:** do you need the last command's exit code, the whole pipeline via `pipefail`, or per-stage codes via `PIPESTATUS`?
8. **Check side effects:** was any file truncated or overwritten, or was any path argument split?
9. **Check the shell:** is Bash, Dash, PowerShell, or `cmd.exe` interpreting the syntax?
10. **Test with a small sample:** use `printf` to generate a few sample lines with expected results before using real data.

### Useful debugging tools in Bash

~~~bash
# Print framed data to inspect each line:
printf '%s\n' 'alpha beta' 'gamma' |
  while IFS= read -r line; do
    printf 'line=<%s>\n' "$line"
  done
~~~

Output:

~~~text
line=<alpha beta>
line=<gamma>
~~~

With trusted scripts:

~~~bash
bash -n ./script.sh   # Check syntax only
bash -x ./script.sh   # Trace shell execution steps
~~~

`bash -x` can print variable values and sensitive arguments to stderr. Do not enable tracing indiscriminately on jobs with secrets; with pipelines, note that trace output is also a **separate stream** and does not necessarily enter the data pipe.

## 22. Common Pitfalls

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `wc -l` prints 0 despite text | Input lacks trailing newline | Understand `wc -l` counts newlines; check data |
| `uniq -c` fails to merge all duplicates | Duplicate lines are not adjacent | `sort \| uniq -c` if the goal is global deduplication |
| Warnings not filtered by `grep` | Warnings are on stderr, not in pipe | Keep separate or merge intentionally with `2>&1` |
| JSON parser fails after using `2>&1 \|` | Stderr mixed into stdout | Keep stderr out of structured data channel |
| Consumer gets EOF, no lines | Producer stdout redirected `> file` instead of pipe | Use `tee` if you want both file and pipeline |
| Pipeline returns 0 but producer failed | Bash defaults to last command's status | `pipefail` or `PIPESTATUS` |
| Pipeline reports non-zero when only first few lines needed | Consumer closed early, producer got SIGPIPE | Define early-exit contract; don't discard errors blindly |
| Counter after `while read` remains 0 | Loop ran in pipeline subshell | Compute via stdout, process substitution, or another design |
| Path with spaces gets split | Unquoted variable reference | Use `"$file"` |
| Filename with newline parsed wrongly | Using newline as delimiter | `find -print0` + `read -d ''` when supported |
| PowerShell loses properties when filtering as text | Processing formatted display output instead of objects | Use cmdlets and `Where-Object` on properties |
| `sh` reports unknown option `pipefail` | Using Bash feature in another POSIX shell | Run explicitly with Bash or pick a portable approach |

## 23. Practice Exercises with Answers

### Exercise 1 — Counting lines

Predict:

~~~bash
printf '%s\n' one two three | wc -l
~~~

**Answer:** `3` because the data contains three newline characters.

### Exercise 2 — Why isn't `uniq` enough?

~~~bash
printf '%s\n' a b a | uniq -c
~~~

**Question:** Why are the two `a` lines not merged?

**Answer:** `uniq` only compares adjacent lines. To merge identical content globally, use `sort | uniq -c` when input order does not need to be preserved.

### Exercise 3 — Testing stderr

~~~bash
bash -c 'printf "OK\n"; printf "ERROR\n" >&2' | wc -l
~~~

**Question:** How many lines does `wc` count?

**Answer:** Typically `1`, because only stdout `OK` enters the pipe; `ERROR` goes to stderr. To count both, use `2>&1 | wc -l` or `|& wc -l` in Bash.

### Exercise 4 — Difference between pipe and `&&`

**Question:** How do `A | B` and `A && B` differ?

**Answer:** `A | B` sends **A's stdout** to **B's stdin**; `A && B` only runs B when A succeeds, **without automatically passing data**. In a pipeline, the shell may run A and B concurrently, whereas `&&` expresses conditional execution.

### Exercise 5 — Pipeline exit status

~~~bash
bash -c 'exit 9' | cat
status=$?
~~~

**Question:** With `pipefail` off, what is `status`? With `pipefail` on?

**Answer:** Typically `0` with `pipefail` off because `cat` succeeds; `9` with `pipefail` on. Inspect `PIPESTATUS` **immediately after the pipeline** if you want every component's code.

### Exercise 6 — Sending data to a file and a pipe

Given:

~~~bash
producer > result.txt | consumer
~~~

**Question:** Why might `consumer` receive no data?

**Answer:** Redirection `> result.txt` on `producer` redirects stdout away from the pipe. To both save to a file and pass to the consumer, use `producer | tee result.txt | consumer`.

### Exercise 7 — Loop losing counter updates

Why might the outer `count` variable remain unchanged?

~~~bash
count=0
printf '%s\n' a b | while read -r line; do
  ((count += 1))
done
~~~

**Answer:** In typical Bash, this `while` loop can run in a **subshell**. Use process substitution `while ...; done < <(printf ...)` if you are using Bash and need to update a parent shell variable, or redesign around an explicit stdout result.

### Exercise 8 — How does a PowerShell pipeline differ?

~~~powershell
Get-ChildItem -File |
    Where-Object { $_.Length -gt 1024 }
~~~

**Question:** Is `Where-Object` inspecting screen text or an object's property?

**Answer:** In a PowerShell cmdlet pipeline, it typically receives **file objects** and checks the numeric `Length` property. Do not parse display text columns as if handling output from a Unix command.

### Exercise 9 — Distinguishing no match from an error

~~~bash
set -o pipefail
printf '%s\n' apple banana | grep -F mango | wc -l
status=$?
~~~

**Question:** Why can `wc` print `0` while `status` is non-zero?

**Answer:** `grep` finds no match for `mango` so it normally returns `1`, while `wc` counts 0 lines successfully. `pipefail` causes `grep`'s no-match status to be reflected by the pipeline. The application must decide whether "no match" is a business failure.

### Exercise 10 — Mixed output

A command prints JSON on stdout and warnings on stderr. You want stdout to go into a JSON reader program.

**Question:** Should you use `producer | json-parser` or `producer 2>&1 | json-parser`?

**Answer:** Normally use `producer | json-parser` so only **stdout JSON** is sent. Merging stderr can feed non-JSON warnings into the parser and cause an error. You can redirect stderr to a separate log if needed for investigation.

## 24. Key Takeaways

**The pipe symbol `|` connects stdout of the preceding command to stdin of the following command.** It creates a **data transmission channel**, not merely sequential execution, and does not automatically forward stderr. You can build multi-stage pipelines with `grep`, `sort`, `uniq`, and `wc`; use `tee` when you need to **both save data and pass it onward**.

In Bash, a pipeline defaults to returning the **last command's exit status**, easily hiding producer failures. Use `PIPESTATUS` or `set -o pipefail` when you need component errors, while separately handling **grep no-match**, early-closing consumers, and `SIGPIPE`. Remember that pipelines can use subshells, programs can buffer data, and text output does not guarantee delimiters or encoding.

In **PowerShell**, pipelines between cmdlets usually pass **objects with properties**, while native programs use their own I/O streams and argv rules. When automating, always identify the **shell**, **data shape**, **stdout/stderr streams**, **error handling**, and **paths/arguments** before chaining commands. A short pipeline is only truly good when data flows in the right direction and completion status is explicitly verified.
