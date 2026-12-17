# Process Substitution and Compatibility Limits

Suppose you want to compare **two sorted lists**, yet `diff` expects **filenames or paths** rather than two independent stdin streams. In Bash, you can write:

~~~bash
diff -u <(sort first.txt) <(sort second.txt)
~~~

The two `<(...)` expressions make Bash run both `sort` commands and supply **paths representing their outputs** so `diff` can read them like two file inputs. This mechanism is called **process substitution**.

It is very useful when working with I/O streams, CLI tools, pipelines, and automation. However, process substitution **is not part of POSIX `sh`**, relies on OS support for file descriptors or named pipes, does not guarantee that the provided object is a **regular file**, and **does not automatically propagate a child process's exit code** to the main command's exit status.

This lesson belongs to the **Expression Expansion** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. The focus is understanding how Bash creates temporary stream paths, using `<(...)` and `>(...)` properly, handling errors, and choosing compatible alternatives across other shells, including PowerShell.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain what process substitution is and how it differs from **command substitution** `$(...)` and pipelines `|`.
- Use `<(list)` to feed a command's **output** into a program expecting a file path to read.
- Use `>(list)` to feed **input** to a process consuming data written by the main program.
- Describe paths like `/dev/fd/63` or temporary FIFOs and why they are not regular files.
- Combine it with `diff`, `comm`, `tee`, and Bash `while read` loops.
- Identify limits around **stream consumption rate, process lifetime, permissions, exit codes, and error detection**.
- Distinguish Bash, POSIX `sh`, Zsh/Ksh, PowerShell, WSL, and native Windows programs.
- Choose alternatives such as **pipelines, stdin, temporary files, or data APIs** when process substitution is unsuitable.

## 2. Definition and Mental Model

**Process substitution** is a **shell expansion**. Bash launches a command list in an asynchronous execution context and replaces the **process substitution syntax** with **a pathname** that another program can open to connect to that command list's stream.

Two forms:

~~~bash
<(list)
>(list)
~~~

where `list` can be any valid shell command or command group.

| Form | Which Way Does Data Flow? | Purpose |
| --- | --- | --- |
| `<(producer)` | `producer` → pseudo-path → **reading program** | Supplies a command's output as a readable file input |
| `>(consumer)` | **writing program** → pseudo-path → `consumer` | Sends written data to a command reading stdin |

First example:

~~~bash
cat <(printf '%s\n' alpha beta)
~~~

`printf` emits two lines; Bash creates a pathname representing that stream; `cat` opens the pathname for **reading**. Output:

~~~text
alpha
beta
~~~

Second example:

~~~bash
printf '%s\n' alpha beta > >(cat)
~~~

`>(cat)` serves as the **redirection target**. `cat` reads from stdin, while `printf`'s stdout is redirected to the path feeding `cat`. Notice `> >(cat)` contains two distinct tokens: the leading `>` is the **stdout redirection operator**, and `>(cat)` is **process substitution** creating a writable target.

### Data-Flow Diagram

~~~mermaid
flowchart LR
    subgraph R["Input via <(...)"]
      P["sort input.txt"] -->|stdout| K["pipe / fd / FIFO"]
      K -->|read| D["diff or cat"]
    end
    subgraph W["Output via >(...)"]
      T["tee or writer program"] -->|write| F["pipe / fd / FIFO"]
      F -->|stdin| C["gzip / wc / cat"]
    end
~~~

**The key insight:** Bash provides **a path used to open a stream**, not necessarily a disk file holding all buffered data.

## 3. What Happens When Bash Processes `<(...)`?

Consider:

~~~bash
diff -u <(printf '%s\n' apple banana) <(printf '%s\n' apple cherry)
~~~

You can trace the steps as:

1. Bash recognizes both process substitution expressions in eligible syntactic positions.
2. Bash sets up IPC via pipes/file descriptors or named pipes, depending on OS and Bash build.
3. Both `printf` commands run in their respective independent execution contexts.
4. Each `<(...)` expression is replaced with a pathname that `diff` can open to read.
5. `diff` is invoked with **two pathname arguments**, not with inline data stuffed into the command line.
6. As `diff` reads each pathname, data produced by the two `printf` processes streams through.

For example, on some Linux systems, Bash might pass pathnames like:

~~~text
/dev/fd/63
/dev/fd/62
~~~

**Do not depend on numbers like 63/62**: they are not fixed and vary by run, environment, Bash version, and implementation. Other platforms may use FIFOs in a temporary directory.

### Low-Level Mechanisms

- **Pipe**: a unidirectional byte channel between a writer end and a reader end.
- **File descriptor (FD)**: a handle number a process uses to reference an open resource.
- **`/dev/fd/N`**: on supporting systems, allows opening or referencing an FD via a filesystem path.
- **Named pipe (FIFO)**: a special filesystem entry that can be opened by pathname while transferring data like a pipe.

Bash can use **FIFOs or FD paths** to implement process substitution. The implementation details differ slightly, yet the goal is identical: providing a pathname wired to a stream.

**Never assume the pathname is a regular file.** The opened target may not support random access, `seek`, `mmap`, or reopening multiple times like a disk file.

## 4. `<(...)`: Supplying Two Input Streams to Commands Expecting Filenames

Classic use case:

~~~bash
diff -u <(sort left.txt) <(sort right.txt)
~~~

`sort` sorts each file independently. Bash supplies the results via two dynamically created paths; `diff` opens both paths and compares them.

Benefits:

- No need to invent intermediate filenames manually.
- No need to materialize full results in two ordinary temporary files.
- Expresses a **single-pass read** transformation cleanly.
- Works with programs designed to accept input pathnames.

### Example with Generated Data

~~~bash
diff -u \
  <(printf '%s\n' alpha beta) \
  <(printf '%s\n' alpha gamma)
~~~

Because `beta` differs from `gamma`, `diff` prints the diff and normally returns **exit status 1**. That signifies **differences found**, not a system failure in `diff`.

Typical GNU/BSD `diff` exit codes:

| Code | Meaning |
| --- | --- |
| `0` | Both inputs are identical |
| `1` | Inputs differ |
| `2` or higher depending on implementation | An error occurred during comparison |

Some `diff` implementations have specific exit-code details; for scripts branching on exit codes, check the documentation for your installed version.

### Syntax: No Space Between `<` and `(`

Correct:

~~~bash
cat <(printf '%s\n' hello)
~~~

Different syntax:

~~~bash
# Wrong intent:
# cat < (printf '%s\n' hello)
~~~

With a space after `<`, Bash parses `<` as a **redirection operator** and `(` as starting another construct, causing a parse error. Process substitution is a **single contiguous token**: `<(list)` or `>(list)`.

## 5. `>(...)`: Providing a Writable Target to Feed a Consuming Process

Just as `<(...)` turns a command's output into a readable source, `>(...)` turns a command's stdin into a **writable target**.

Example:

~~~bash
printf '%s\n' alpha beta > >(wc -l)
~~~

`printf` writes two lines to `>(wc -l)`; `wc -l` counts lines and prints the result. A writable pathname is created, and `wc` connects to its reading side awaiting data.

### Why Is There an Extra `>` Outside?

In:

~~~bash
printf '%s\n' hello > >(cat)
~~~

the first `>` is **stdout redirection** for `printf`. `>(cat)` **creates the destination name** and the process reading it. If you instead pass `>(cat)` as an argument to `printf`:

~~~bash
printf '%s\n' >(cat)
~~~

`printf` will simply **print the substituted pathname**, rather than writing data into that pathname. The two forms mean completely different things.

### Fanning One Stream Out to Multiple Branches

`tee` reads one stdin stream and writes to stdout plus any pathname arguments. Paired with process substitution:

~~~bash
printf '%s\n' one two three |
  tee >(wc -l > count.txt) >(grep 'two' > matched.txt) > /dev/null
~~~

Concept:

- First branch `wc -l` counts lines.
- Second branch `grep` filters lines matching `two`.
- `tee` distributes the same data stream to both branches.
- `tee`'s primary stdout is redirected to `/dev/null` in this example.

**Synchronization warning:** Both processes inside `>(...)` can keep running after the main `tee` command finishes. Never assume immediately after that line that `count.txt` and `matched.txt` are completely flushed. If downstream files are mandatory outputs whose completion and success must be verified, use explicit process synchronization, intermediate files, or an architecture with deterministic status tracking.

## 6. Process Substitution Is Not Command Substitution

The two syntaxes look alike, yet **their mechanisms are completely different**:

~~~bash
result=$(printf '%s\n' alpha beta)
cat <(printf '%s\n' alpha beta)
~~~

### Command Substitution: `$(command)`

`$(...)` runs a command and replaces the expression with the **command's stdout text** (per Bash rules). In Bash:

- **Trailing** newlines at the end of command substitution output are stripped.
- If expanded without double quotes, contents can undergo **word splitting** and globbing.
- Data enters a text value inside a command/variable context, not a pathname to a stream.
- Huge output incurs memory and string-handling overhead.

Example:

~~~bash
value=$(printf 'alpha\nbeta\n\n')
printf '<%s>\n' "$value"
~~~

`value` holds `alpha`, newline, `beta`; trailing newlines were stripped.

### Process Substitution: `<(command)`

`<(...)` yields a **pathname to a data stream**, not the inline contents:

~~~bash
cat <(printf 'alpha\nbeta\n\n')
~~~

`cat` reads three lines, including the trailing newlines emitted by the producer. Data flows over a pipe/FD/FIFO rather than being turned into a command-result string by `$(...)`.

| Question | `$(command)` | `<(command)` |
| --- | --- | --- |
| What is the expansion result? | Stdout text | Pathname representing a readable stream |
| Trailing output newlines | Stripped in Bash command substitution | Read normally as stream data |
| Suitable for `diff file1 file2`? | Not the right way to supply pathnames | Fits when commands read from pathnames |
| Must all output be buffered as a string? | Yes at command-substitution semantics level | No, data can stream |
| Producer exit code | Checkable in certain contexts, e.g., standalone assignment | Does not automatically become consumer's exit code |

**Do not confuse** `<(...)` with numeric "less than," nor `>(...)` with `> file` redirection, even though they often work together.

## 7. Comparison with Pipelines `|` and Redirection

A pipeline:

~~~bash
printf '%s\n' alpha beta | sort
~~~

connects one command's stdout to the next command's stdin. That works cleanly when **the consumer needs only one stdin**.

However, commands like `diff` need **two independent sources**:

~~~bash
diff -u <(sort a.txt) <(sort b.txt)
~~~

Process substitution solves cases where a command expects **multiple pathname arguments** instead of a single stdin.

| Need | Technique to Consider |
| --- | --- |
| One source passed to stdin | `producer \| consumer` |
| Capture short command stdout into a string | `value=$(producer)` |
| Two dynamic sources for a program needing readable paths | `consumer <(producer1) <(producer2)` |
| Program needs a writable pathname feeding another process | `program >(consumer)` if the program actually opens the pathname for writing |
| Data needs persistence, multiple reads, or seeking | Regular files |
| Need exact exit status of **every** stage | Pipeline with `pipefail` if suitable, or separate steps/files/processes with explicit checks |

### Watch Out for `< <(...)`

Bash can combine input redirection `<` with process substitution `<(...)`:

~~~bash
while IFS= read -r line; do
  printf 'Line: <%s>\n' "$line"
done < <(printf '%s\n' alpha beta)
~~~

These are two separate tokens:

- First `<`: **redirects stdin** of the loop.
- Second `<(...)`: creates a **readable pathname**.

The space between them is intentional. `done < <(...)` is completely different from `done <<(...)` (here-document/here-string).

## 8. Process Substitution and `while read` Loops

A common task is reading a list generated by another program while updating a counter variable in the **current shell**.

With an ordinary pipeline:

~~~bash
count=0

printf '%s\n' alpha beta |
  while IFS= read -r line; do
    ((count += 1))
  done

printf 'count=%s\n' "$count"
~~~

In many Bash configurations, the `while` loop after a pipe runs in a **subshell**, so `count` in the parent Bash remains `0`. Exceptions exist involving `lastpipe` and job control, so never claim "pipelines always spawn subshells everywhere."

Using process substitution:

~~~bash
count=0

while IFS= read -r line; do
  ((count += 1))
done < <(printf '%s\n' alpha beta)

printf 'count=%s\n' "$count"
~~~

Typically `count=2` because the `while` loop executes in the current shell context while `printf` feeds data via process substitution.

Subtle catch: **the loop and producer remain separate components**. If the producer fails, the `while` loop's status does not automatically surface that failure completely.

### Reading Filenames Safely with Spaces or Newlines

On Bash builds supporting `read -d ''` and GNU/BSD `find` with `-print0`, pass filenames delimited by NUL bytes:

~~~bash
count=0

while IFS= read -r -d '' path; do
  ((count += 1))
  printf 'File %d: %q\n' "$count" "$path"
done < <(find . -type f -print0)
~~~

Because Unix filenames can contain spaces and newlines, `-print0` is far safer than line-by-line reading for **arbitrary filenames**. `printf '%q'` is a Bash-specific format handy for displaying special characters unambiguously.

Still, this pattern **does not propagate `find`'s failure** to the parent shell automatically. If `find` succeeding is mandatory, structure the workflow to capture its exit status separately.

## 9. Comparing Lists with `comm` and Watching Sort Order

`comm` compares **two already-sorted lists**. Combined with process substitution:

~~~bash
comm -12 \
  <(LC_ALL=C sort users-a.txt) \
  <(LC_ALL=C sort users-b.txt)
~~~

`comm -12` suppresses lines unique to file 1 and unique to file 2, outputting lines **present in both**.

**Why set `LC_ALL=C` on both commands?** `sort` and `comm` must agree on collation order. If the two sides use different locales/collation rules, results may violate the "sorted input" assumption.

Notes:

- `comm` expects inputs sorted under the exact same comparison order.
- Duplicate lines affect output; if you need **unique sets**, consider `sort -u`.
- Newline-delimited data cannot faithfully represent arbitrary filenames containing newlines.
- Process substitution does not verify that `sort` succeeded. When checks are required, run steps separately with explicit status tracking.

## 10. Major Limitation: Child Process Exit Codes

This is one of the easiest places to introduce silent failures.

~~~bash
diff -u <(sort left.txt) <(sort right.txt)
status=$?
printf 'diff status=%s\n' "$status"
~~~

Here `status` reflects **`diff`**, not a reliable exit status of the **two `sort` processes**.

Suppose `left.txt` does not exist. `sort` prints an error to stderr and exits nonzero, while `diff` can still read an empty stream or partial output and produce a comparison result. Checking `diff`'s exit code alone **is insufficient** to prove the whole operation succeeded.

### `set -e` and `pipefail` Do Not Solve Everything

~~~bash
set -euo pipefail
diff -u <(sort left.txt) <(sort right.txt)
~~~

`pipefail` applies to **shell pipelines** such as `a | b | c`; process substitutions are not pipeline members under that same status-aggregation mechanism. Nor does `set -e` reliably turn a failing process substitution into a failure of the consuming command.

Therefore, **never declare a pipeline or comparison completely successful merely because the consumer returned 0**.

### More Testable Pattern When Reliability Matters

If the requirement is "compare only after both preparation steps succeed," use intermediate files:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

left=left.txt
right=right.txt

tmpdir=$(mktemp -d) || exit 1
trap 'rm -rf -- "$tmpdir"' EXIT

if ! LC_ALL=C sort "$left" > "$tmpdir/left.sorted"; then
  printf 'Không sắp xếp được %s\n' "$left" >&2
  exit 2
fi

if ! LC_ALL=C sort "$right" > "$tmpdir/right.sorted"; then
  printf 'Không sắp xếp được %s\n' "$right" >&2
  exit 2
fi

if diff -u "$tmpdir/left.sorted" "$tmpdir/right.sorted"; then
  printf 'Hai danh sách giống nhau\n'
else
  diff_status=$?
  if (( diff_status == 1 )); then
    printf 'Hai danh sách khác nhau\n'
    exit 1
  fi
  printf 'Lỗi khi so sánh: %s\n' "$diff_status" >&2
  exit "$diff_status"
fi
~~~

This version is longer, yet **every step's exit code is explicitly checked**. It assumes `mktemp -d`, `sort`, and `diff` exist on the Unix-like host and runs on trusted inputs. `trap` cleans up the temporary directory created for the current process; do not reassign `tmpdir` afterward.

### What If Data Is Large?

Temporary files incur disk I/O and space overhead, yet are often appropriate when you need to:

- Verify preparation succeeded before consuming results.
- Support re-reading or random access.
- Inspect intermediate data to reproduce bugs.
- Guarantee explicit file lifetimes and cleanup.

If you must stream concurrently and monitor producer status, design explicit process management, using `wait` on exact PIDs when you actually control them, or build an IPC/API layer. **Never assume `$!` reliably captures every process substitution PID in complex commands**; behavior has edge cases and is not a general status-aggregation API across multiple producers.

## 11. Stream Limits: Data Is Not Guaranteed to Be Ready Simultaneously

Process substitution operates over **streams**. When a producer has not written yet, a reading consumer blocks waiting. When a consumer stops reading, a writing producer can block on a full pipe. If one end exits early, the other can hit EOF or `SIGPIPE` depending on context.

Consequences to remember:

- Process substitution **does not guarantee completion order** across independent child processes.
- Never assume `>(consumer)` has finished processing all data the moment the main producer returns.
- A program might open the supplied pathname multiple times; FIFOs/FDs do not promise the same semantics as reopening a regular file.
- Consumers requiring `seek`, pre-known file size, `mmap`, or regular-file type checks may **fail on** process substitution pathnames.
- Commands can hang if reader/writer ends are not opened properly or a consumer ignores the expected stream protocol.

### When Should Real Files Be Used Instead?

Consider a CLI expecting an input path that re-reads the file, computes a separate checksum, seeks randomly, or saves the filename for later:

~~~bash
# May fail if mytool requires a regular file:
mytool --input <(generate-data)
~~~

If `mytool` requires a regular file, create a **managed temporary file**, wait for the producer to finish, and then pass the file path to `mytool`. Process substitution only provides a **pathname openable for stream communication**; it does not promise disk-file properties.

## 12. Lifetime of Pathnames and File Descriptors

Never save a `/dev/fd/63` produced by process substitution as a stable path for future reuse.

Example:

~~~bash
cat <(printf '%s\n' hello)
~~~

The substituted path is scoped to that **specific execution context**; associated FDs can close right afterward. Printing `/dev/fd/63` and trying to open it in a later command will fail or point to the wrong stream.

Likewise, never pass a process substitution pathname to a daemon running in another process **later on**, to a program in another container/namespace, or to a native Windows executable unable to access descriptors/FIFOs created by Bash.

When passing data across independent steps with longer lifetimes, use files or an explicit transport protocol designed for that purpose.

### Asynchronous Does Not Mean Guaranteed Parallel Execution

Bash arranges process substitution so producer and consumer can run asynchronously, yet:

- The OS scheduler determines actual execution timing.
- Consumers can block waiting on producers and vice versa.
- Throughput and blocking depend on pipe buffer sizes.
- There is no guarantee that two child processes finish at the same time.

What matters in automation is not just speed, but **complete data, full processing, error reporting, and resource cleanup**.

## 13. Quoting and Syntax Boundaries

Valid examples:

~~~bash
expected='hello world'
actual='hello  world'

diff -u \
  <(printf '%s\n' "$expected") \
  <(printf '%s\n' "$actual")
~~~

Quotes **inside** process substitution protect variable values, while `<(...)` itself must be recognized by Bash as its own syntax.

### Do Not Quote the Whole Syntax into a Literal String

~~~bash
# Prints a literal string; does not create process substitution:
printf '%s\n' '<(printf hello)'
~~~

Syntax-like text coming from a variable is not re-parsed by Bash into process substitution either:

~~~bash
literal='<(printf hello)'

printf '<%s>\n' "$literal"
# <(printf hello)
~~~

If you put shell-like syntax into a variable and pass it to `eval`, you are instructing Bash to **execute data as code**. That introduces command injection risk with untrusted data; never use `eval` to "revive" process substitution from a string.

### Distinguish from Redirection and Comparisons

~~~bash
# Process substitution supplies a readable pathname:
cat <(printf 'one\n')

# Redirection reads stdin from a file:
cat < input.txt

# String comparison inside Bash [[ ... ]]:
[[ apple < banana ]]
~~~

`<` and `>` serve different roles depending on parser context. Never separate `<` from `(` in `<(...)`.

## 14. Process Substitution in Scripts: Require the Right Shell

Process substitution is **not standardized by POSIX `sh`**. For example:

~~~bash
#!/usr/bin/env bash

diff -u <(sort first.txt) <(sort second.txt)
~~~

If a script uses this syntax, run it with Bash:

~~~bash
bash ./compare.sh
~~~

Or, on supporting systems with executable permission set, run it directly so the shebang selects the interpreter:

~~~bash
./compare.sh
~~~

Avoid invoking:

~~~bash
# Can report syntax error: sh usually does not support <(...).
sh ./compare.sh
~~~

When calling `sh script.sh` explicitly, `sh` interprets the script and **does not switch to Bash based on the shebang**. On many Linux distributions, `/bin/sh` links to Dash or another minimal shell lacking process substitution.

### Directional Compatibility Table

| Environment | Use Bash Process Substitution As-Is? | Notes |
| --- | --- | --- |
| **Bash on Linux** | Usually yes | Requires pipe/FD/FIFO support; minimal containers may differ |
| **Bash on macOS** | Usually yes | Bundled Bash may be old, though process substitution is long-standing |
| **Bash in WSL** | Usually yes | Depends on Linux environment inside WSL and receiving program's FD access |
| **Bash in Git Bash/MSYS2 on Windows** | Verify per runtime and native app | FD/FIFO paths may not work with native Windows apps |
| **POSIX `sh` / Dash** | **Do not** use | Not POSIX `sh` syntax; causes parse errors |
| **Zsh, Ksh** | Similar mechanisms in many implementations | Syntax, support scope, and edge cases can differ |
| **PowerShell** | **Do not** use Bash `<(...)` / `>(...)` | Has object pipelines and its own data-passing idioms |
| **`cmd.exe`** | **Do not** use | Use Command Prompt syntax or temp files |

Do not conclude "if the shell is Bash, process substitution always works on every host." The feature requires OS support for **named pipes or FD paths** usable by Bash. In a new deployment environment, test a small sample before building critical scripts around it.

### Beyond Syntax: The Receiving Program Must Also Support It

Even when Bash supplies a valid pathname, the invoked **application** may:

- Accept regular files only.
- Close inherited file descriptors before opening the pathname.
- Cross into another process/container/namespace.
- Reject `/dev/fd/N` paths.
- Open the file multiple times or require `seek`.

In those cases, process substitution fails due to **the application's I/O contract**, not a Bash syntax limitation.

## 15. PowerShell: Achieving the Same Goal with Different Techniques

PowerShell uses **object pipelines**, distinct from Unix native tools' byte pipelines. Instead of writing `diff <(sort a) <(sort b)`, compare sorted lists directly in PowerShell:

~~~powershell
$left = Get-Content -LiteralPath './left.txt' | Sort-Object
$right = Get-Content -LiteralPath './right.txt' | Sort-Object

Compare-Object -ReferenceObject $left -DifferenceObject $right
~~~

`Compare-Object` compares objects/values and displays differences per PowerShell rules. It **is not a drop-in clone of GNU `diff -u`**: output formatting, line-order semantics, duplicate handling, and exit codes differ. When you need standard unified text diffs, use a dedicated diff tool or intermediate files.

When a native tool needs **one stdin**, pass via pipeline:

~~~powershell
Get-Content -LiteralPath './data.txt' | Select-String 'error'
~~~

That is a PowerShell pipeline; there is no need to invent `<(...)` syntax.

When a program requires **two pathnames**, the clearest and most portable approach is managed temporary files, or a streaming API if the program supports it.

### Note on FD Paths Across Windows Boundaries

In WSL, a Linux process can open `/dev/fd/N` inside its environment, yet that **does not guarantee** a native Windows executable launched from Bash through an interop layer can open that pathname. In Git Bash/MSYS2, path translation and FD support belong to the runtime layer. When integrating across OS boundaries, test **the actual receiving program**, not just whether Bash parses `<(...)`.

## 16. More Portable Alternatives

### A. Pipeline When Only One stdin Source Is Needed

~~~bash
sort data.txt | uniq -c
~~~

This is idiomatic and needs no `<(...)`. In Bash, enable `set -o pipefail` so pipeline exit codes reflect upstream component failures per Bash rules.

### B. Temporary Files When Two Sources and Error Checking Are Needed

~~~bash
#!/usr/bin/env bash
set -euo pipefail

tmpdir=$(mktemp -d) || exit 1
trap 'rm -rf -- "$tmpdir"' EXIT

LC_ALL=C sort first.txt > "$tmpdir/first.sorted"
LC_ALL=C sort second.txt > "$tmpdir/second.sorted"

diff -u "$tmpdir/first.sorted" "$tmpdir/second.sorted"
~~~

This pattern avoids process substitution; a failing `sort` halts the sequential script under `set -e`. Still, `diff` exiting `1` can simply mean **differences exist**. If the script must separate "inputs differ" from "processing error," use `if diff ...; then ... else status=$?; ...` as in Section 10.

`mktemp -d` is common on Linux/macOS, yet **is not shell syntax** and may require adjustment on other platforms. For sensitive data, consider `umask 077` before creating resources and manage temp-directory permissions carefully.

### C. Pipe Directly Through stdin When the CLI Supports It

~~~bash
generate-report | consumer
~~~

This is a conceptual example; `generate-report` and `consumer` are placeholders. When a CLI offers a stdin mode, using it is usually simpler than supplying pseudo-pathnames.

### D. Protocols/APIs/IPC for Continuous Data

When programs need bidirectional channels, multiple message streams, or state tracking, use APIs, sockets, explicitly managed named pipes, or a lifecycle-controlled IPC mechanism. Process substitution is not a general-purpose acknowledged and synchronized messaging system.

## 17. Step-by-Step Safe Practice

These exercises use **Bash** with `printf`, `cat`, `diff`, and `sort`. No extra installs or `PATH` changes are required.

### Practice 1 — Observe Content Rather Than Pathname

~~~bash
cat <(printf '%s\n' red blue)
~~~

**Expected:**

~~~text
red
blue
~~~

Next:

~~~bash
printf 'pathname: <%s>\n' <(printf 'demo\n')
~~~

You may see a path like `/dev/fd/N` or a FIFO name; **do not try reopening that path in a subsequent command**, because the FD lifetime may already have ended.

### Practice 2 — Compare Two Streams

~~~bash
diff -u \
  <(printf '%s\n' alpha beta) \
  <(printf '%s\n' alpha gamma)

code=$?
printf 'diff exit=%s\n' "$code"
~~~

**Expected:** `diff` reports `beta` differs from `gamma` and exits with `1`. That code indicates **differing data**, not invalid process substitution syntax.

### Practice 3 — Count Lines in a Loop

~~~bash
count=0

while IFS= read -r line; do
  ((count += 1))
done < <(printf '%s\n' first second third)

printf 'count=%s\n' "$count"
~~~

**Expected:** `count=3`. This demonstrates that the `while` body updates a variable in the current shell when stdin comes from process substitution.

### Practice 4 — Feed Data into a Consuming Process

~~~bash
printf '%s\n' first second > >(wc -l)
~~~

**Expected:** `wc` prints `2`. In automated scripts or terminals, remember the background consumer may not be strictly synchronized with the main command's completion.

### Practice 5 — Check Compatibility

Save the following as a test Bash script:

~~~bash
#!/usr/bin/env bash

cat <(printf 'hello\n')
~~~

Run with Bash:

~~~bash
bash ./demo.sh
~~~

Observe the difference if run under POSIX `sh`:

~~~bash
# Do not run in production workflows; test only:
sh ./demo.sh
~~~

**Expected:** Many `sh` implementations like Dash report a syntax error because `<(...)` is unsupported. Do not use this test to conclude Bash is broken; different interpreters parse different languages.

### Practice 6 — Observe Producer Failure

~~~bash
diff -u \
  <(sort definitely-not-existing-a.txt) \
  <(sort definitely-not-existing-b.txt)

status=$?
printf 'consumer status=%s\n' "$status"
~~~

**Observation:** `sort` reports missing files, yet `status` is `diff`'s status. That can mislead you into thinking "the whole workflow succeeded or only differed." **Never use this form to verify producer success**; this exercise exists specifically to observe the limitation.

## 18. Common Mistakes and Fixes

| Mistake / Symptom | Cause | Fix |
| --- | --- | --- |
| `sh script.sh` errors on `<(...)` | `sh` is not Bash and POSIX `sh` lacks this syntax | Run with Bash as interpreter or avoid process substitution |
| `cat < (cmd)` fails to parse | Space between `<` and `(` | Write `cat <(cmd)` |
| `printf '%s\n' >(cmd)` only prints a pathname | Passed pathname as an **argument** instead of redirecting stdout | Use `printf ... > >(cmd)` to write to the consumer |
| `diff` exits 0 while `sort` errored | Producer exit status does not propagate to consumer | Check each step separately or use temp files |
| `set -o pipefail` misses errors inside `<(cmd)` | Process substitution is not a pipeline member for status aggregation | Design explicit error handling |
| A tool fails to read `/dev/fd/N` | Does not support FD/FIFO, needs a regular file, or closes FDs | Use a real file; check runtime and receiving program |
| File written by `>(cmd)` is incomplete | Child process executes asynchronously | Synchronize or switch to sequential steps |
| Saved process substitution pathname fails later | FD/pathname has a limited lifetime | Do not persist; use files or dedicated IPC |
| Command hangs opening FIFO | Producer/consumer deadlock or stream unread | Check both ends, I/O contract, and FD closure |
| Native Windows app cannot open pathname | Path/FD cannot cross runtime boundary | Use temp files or a native-compatible channel |
| Using `eval` to construct `<(...)` from user strings | Turns data into shell code | Avoid `eval`; represent arguments and streams structurally |

## 19. Self-Check Questions with Answers

### Question 1 — Is the Result of `<(...)` Inline Data or a Pathname?

**Question:** Does `diff <(sort a) <(sort b)` receive `sort`'s full output strings as two arguments, or paths to streams?

**Answer:** It receives **two pathname arguments** created by Bash to represent two readable streams. `diff` opens those pathnames and reads the contents.

### Question 2 — Why Is `>(...)` Not the Same as `> file`?

**Answer:** `>(consumer)` is **process substitution**, creating a writable path wired to a process's stdin. `> file` is a **stdout redirection operator** targeting a pathname. Both can be combined as `> >(consumer)`; each token's position defines its role.

### Question 3 — Why Is `$?` After `diff` Not Enough?

**Answer:** `$?` reflects the status of the **`diff` command just executed**. Producers inside `<(...)` run independently; their failures are not rolled into the consumer's exit status. To validate every step, track exit codes explicitly.

### Question 4 — When Do You Use `< <(...)`?

**Answer:** When redirecting a producer's stdout into **stdin** of a loop or command in Bash:

~~~bash
while IFS= read -r line; do
  printf '<%s>\n' "$line"
done < <(printf '%s\n' one two)
~~~

The `<` is redirection, while `<(...)` produces the pathname.

### Question 5 — Does Process Substitution Run in Dash?

**Answer:** No; `<(...)` / `>(...)` are not POSIX `sh` syntax, and Dash does not support them. Invoke Bash explicitly or use an alternative.

### Question 6 — Why Can `mytool --input <(generate-data)` Fail?

**Answer:** `mytool` may accept regular files only, require random-access seeking, reopen the pathname, store it for later use, or run in a separate namespace. Those requirements exceed process substitution's contract. Use a managed temporary file when needed.

### Question 7 — When Is PowerShell's Object Pipeline a Better Fit?

**Answer:** When data consists of PowerShell objects/values and cmdlets consume pipeline input, use `Get-Content`, `Sort-Object`, and `Compare-Object` rather than mimicking Bash process substitution. When a **byte/line unified diff** is required, use an appropriate diff tool and input contract.

## 20. Key Takeaways

**Process substitution** in Bash uses `<(list)` to expose a **command's stdout** as a readable pathname, and `>(list)` to create a writable pathname connected to a **command's stdin**. It communicates via pipes/file descriptors or FIFOs; it **does not turn streams into regular files** and **is not command substitution** `$(...)`.

Use process substitution when a program requires **pathnames** for streams, such as `diff <(sort a) <(sort b)`, or when feeding a `while` loop from a producer via `< <(...)`. Still, never overlook its limits: **FD lifetime**, **synchronization**, **regular-file/seek requirements**, **producer exit codes**, and **interpreter/runtime support**.

In scripts needing POSIX `sh` portability, targeting native Windows programs, or requiring strict per-step error verification, prefer **simple pipelines, stdin, cleaned-up temporary files, or explicit APIs/IPC**. Pick the mechanism based on the I/O contract and error-checking requirements, not command brevity alone.
