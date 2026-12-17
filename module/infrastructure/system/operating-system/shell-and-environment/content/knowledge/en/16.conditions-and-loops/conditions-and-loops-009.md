# Variable Scope When a Loop Is Inside a Pipeline

A Bash loop can count lines accurately while running, yet **the counter variable remains unchanged after the loop**:

~~~bash
count=0

printf '%s\n' alpha beta gamma |
  while IFS= read -r line; do
    count=$((count + 1))
    printf 'Processed: %s, count=%s\n' "$line" "$count"
  done

printf 'After pipeline: count=%s\n' "$count"
~~~

In Bash under typical settings, the first three lines report `count=1`, `count=2`, `count=3`, yet the last line still prints:

~~~text
After pipeline: count=0
~~~

The bug is not in addition or `read`. **Pipeline elements normally execute inside a *subshell environment***: the `while` loop on the right side of `|` has its own copy of shell state. Changes to `count` exist in the loop's execution environment, yet **do not automatically propagate back to the parent shell**.

This is a vital detail of the **Conditions and Loops** chapter in the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. When automating with the shell, you must understand the relationship among pipelines, stdin/stdout, variable scope, processes, exit codes, and the active shell. Otherwise, scripts can miscount, lose file lists, fail to record check states, or assume work succeeded even when a producer failed.

This lesson focuses on **Bash**, while highlighting differences in POSIX `sh`, PowerShell, and Windows Command Prompt. Examples can be tested on dummy data without deleting files or modifying system configuration.

> **Guiding principle:** *Seeing a variable's value inside a loop* does not mean *you can mutate that variable in the parent shell*. Always identify **which environment the loop executes in** and **through which channel results return**.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain how `producer | while read ...; do ...; done` works and why inner assignments usually vanish in the parent shell.
- Distinguish the **current shell**, a **subshell environment**, and an **external child process launched with exported environment variables**.
- Understand why an ordinary `for` or `while` loop can modify caller variables, whereas inside a pipeline its behavior differs.
- Observe execution context accurately with `BASHPID` and `BASH_SUBSHELL`, and understand the limitation of `$$`.
- Choose ways to read data while still updating variables: **file redirection**, **here-documents**, **here-strings**, **process substitution**, or returning results via stdout.
- Know when `shopt -s lastpipe` takes effect, its dependence on Bash version/job control, and why it is not portable by default.
- Distinguish **preserving variable scope** from **preserving producer exit status**; recognize the `<(...)` trap.
- Inspect pipeline stages using `PIPESTATUS` and `pipefail` so producer errors are never masked.
- Read filenames containing spaces, tabs, or newlines safely with NUL bytes where supported.
- Understand differences from PowerShell `ForEach-Object` and why subshell conclusions do not transfer verbatim to other languages.
- Design scripts that read data, count/filter, and return reliable statuses.

## 2. Pipelines Build Data Streams, Not Simple Statement Chaining

Consider two tools:

~~~bash
printf '%s\n' one two three | wc -l
~~~

Bash connects **stdout (file descriptor 1)** of `printf` to **stdin (file descriptor 0)** of `wc`. `wc -l` reads the data and prints the newline count.

~~~mermaid
flowchart LR
    P["Producer: printf"] -->|"stdout fd 1"| Q["Buffered pipe"]
    Q -->|"stdin fd 0"| C["Consumer: wc -l"]
    C --> O["stdout: 3"]
    P -->|"separate stderr fd 2"| E["Terminal or error target"]
~~~

With a loop:

~~~bash
printf '%s\n' one two three |
  while IFS= read -r line; do
    printf 'line=<%s>\n' "$line"
  done
~~~

the `while` loop acts as the pipe's **consumer**. Each time `read` fetches data from the loop's stdin, commands in `do ... done` run.

However, Bash does not just swap stdin: in typical configurations, pipeline components also execute in a **subshell environment**. That determines which variables can be updated in the caller.

### Three Channels Do Not Automatically Mix

| Channel | Common Unix-like FD | Role |
| --- | --- | --- |
| `stdin` | `0` | Input data, where `read` receives lines |
| `stdout` | `1` | Results sent through `\|` or to the terminal |
| `stderr` | `2` | Diagnostic messages, not sent into pipes by default |

Passing data from stdout to stdin is **not** passing producer variables directly to consumer variables. Data crossing a pipe is a **byte stream**; each shell or program must parse it into values.

## 3. Why Does `count` Stay Unchanged After a `while` Loop?

Observe a minimal example:

~~~bash
count=0

printf '%s\n' A B |
  while IFS= read -r value; do
    count=$((count + 1))
    printf 'Inside loop: %s\n' "$count"
  done

printf 'After loop: %s\n' "$count"
~~~

In standard Bash usage:

~~~text
Inside loop: 1
Inside loop: 2
After loop: 0
~~~

Sequence of events:

1. Parent shell initializes `count=0`.
2. Pipeline is set up. The `while` loop runs in a **subshell environment** for the right-hand pipe element.
3. The loop sees the initial value `count=0`, then updates **its own state copy**.
4. The pipeline finishes, and the loop's execution environment goes away.
5. Parent shell resumes after `done`, and its `count` is still 0.

~~~mermaid
flowchart TB
    A["Parent shell: count=0"] --> B["Pipeline"]
    B --> C["printf: producer"]
    B --> D["Subshell for while: count starts at 0"]
    C -->|"pipe"| D
    D --> E["while increments count to 2"]
    E --> F["Subshell exits"]
    A --> G["Parent shell continues: count still 0"]
    F -. "No variable write-back mechanism" .-> G
~~~

Key takeaway: **a subshell does not share mutable variables like two threads sharing memory**. The parent shell is not notified when an assignment happens inside a subshell.

## 4. When Can a Loop Modify Current-Shell Variables?

A `while` loop outside a pipeline runs in the **current shell environment**:

~~~bash
count=0

while (( count < 3 )); do
  count=$((count + 1))
done

printf 'count=%s\n' "$count"
~~~

Output:

~~~text
count=3
~~~

Likewise, an ordinary `for`:

~~~bash
sum=0

for n in 1 2 3; do
  sum=$((sum + n))
done

printf 'sum=%s\n' "$sum"
~~~

Output:

~~~text
sum=6
~~~

Reason: these are **compound commands** executed directly in the current shell, not pipeline components requiring separate execution environments.

Yet once the **entire loop** is placed in a pipeline, behavior changes:

~~~bash
sum=0

for n in 1 2 3; do
  sum=$((sum + n))
  printf '%s\n' "$sum"
done | cat

printf 'sum outside pipeline=%s\n' "$sum"
~~~

In standard Bash, `cat` receives three lines `1`, `3`, `6`, yet `sum` outside the pipeline remains `0`. A `for` loop on the **left side of a pipe** also normally executes in a subshell.

**Conclusion:** The issue is not "`while` is a special kind of loop." The issue is **where the loop sits in a pipeline**.

## 5. How Do Parent Shell, Subshell, and Child Processes Differ?

These concepts are often lumped together as "child processes", yet they must be distinguished clearly.

| Concept | Meaning | Do variable assignments return to parent shell? |
| --- | --- | --- |
| Loop running directly in current shell | Executes commands in current scope | **Yes** |
| `( ... )` | Requests execution in a **subshell environment** | **No** |
| Typical Bash pipeline element | Usually has its own **subshell environment** | **No**, barring conditional exceptions like `lastpipe` on the last element |
| `bash -c '...'` | Starts a fresh Bash process receiving environment via process mechanics | **No** |
| External executable such as `awk`, `grep`, or `python` | Separate program process | **No** |
| Normal Bash function call | Executes in caller's shell context | **Yes**, unless wrapped in a subshell by outer context |

A Bash subshell normally **inherits enough parent shell state** to run code, including unexported shell variables. Conversely, spawning a new Bash via `bash -c` passes variables normally via the **exported environment**.

Example:

~~~bash
name='parent'

(
  printf 'Subshell sees: %s\n' "$name"
  name='child'
)

printf 'Parent still sees: %s\n' "$name"
~~~

Output:

~~~text
Subshell sees: parent
Parent still sees: parent
~~~

### `export` Does Not Let a Child Mutate Parent Variables

~~~bash
value='original'
export value

printf '%s\n' change |
  while IFS= read -r line; do
    value=$line
    export value
  done

printf 'value=%s\n' "$value"
~~~

Typical output:

~~~text
value=original
~~~

`export` lets **new processes launched inside that environment** receive the value. It **does not** create a reverse data channel from child back to parent.

## 6. Curly Braces `{ ...; }` Do Not Cure Pipeline Subshells

You may have learned:

- `{ list; }` does not itself force creating a subshell just to group commands.
- `( list )` runs a command list in a subshell environment.

So it is tempting to think wrapping `while` in curly braces preserves variables:

~~~bash
count=0

printf '%s\n' one two | {
  while IFS= read -r line; do
    count=$((count + 1))
  done
}

printf 'count=%s\n' "$count"
~~~

In standard Bash, the result **is still 0**.

Reason: the `{ ...; }` group sits on the **right side of a pipeline**. The pipeline context itself causes it to execute in a subshell environment, even though curly braces do not create a subshell on their own.

Compare with:

~~~bash
count=0

{
  count=5
  printf 'Inside group: %s\n' "$count"
}

printf 'Outside group: %s\n' "$count"
~~~

That curly-brace group is **not** in a pipeline, so `count` outside equals 5.

**Do not guess scope solely from brackets.** Inspect the full statement, especially `|`, `&`, `$(...)`, and `( ... )`.

## 7. Observing Execution Context with `$$`, `BASHPID`, and `BASH_SUBSHELL`

Bash provides variables that expose the execution context:

~~~bash
printf 'Parent: $$=%s BASHPID=%s BASH_SUBSHELL=%s\n' \
  "$$" "$BASHPID" "$BASH_SUBSHELL"

printf '%s\n' sample |
  while IFS= read -r line; do
    printf 'While:  $$=%s BASHPID=%s BASH_SUBSHELL=%s\n' \
      "$$" "$BASHPID" "$BASH_SUBSHELL"
  done
~~~

Typically, you observe:

- `$$` holds the **same value** in parent shell and subshell.
- `BASHPID` reports the PID of the currently executing Bash process and **can differ**.
- `BASH_SUBSHELL` tracks subshell nesting depth as Bash sees it and is usually **higher** inside a pipeline loop.

Do not use **identical `$$`** as proof that code runs in the same scope. In Bash, `$$` does not change merely because a subshell environment was created.

Likewise, never build business logic assuming statements always spawn a fixed number of PIDs: the shell can optimize execution, and `lastpipe` can alter the last element's environment. **Whether variables persist or vanish is what matters to scripts**.

## 8. Commands Inside a Loop Still Have Real Side Effects

"Variables do not return to parent" **does not mean** actions inside a subshell are undone.

Example:

~~~bash
output=''

printf '%s\n' alpha beta |
  while IFS= read -r line; do
    printf '%s\n' "$line" >> './lines.log'
    output=$line
  done

printf 'output=<%s>\n' "$output"
~~~

In the practice directory, `lines.log` is created or appended with two lines. Yet `output` in the parent stays empty.

| Action performed inside subshell | After pipeline |
| --- | --- |
| `count=123` | Does not update parent shell variable of the same name |
| `cd /tmp` | Does not change parent shell working directory |
| `export MODE=test` | Does not alter variable attribute/value in parent shell |
| `umask 077` | Does not change parent shell umask |
| Writing to a file opened by path | **Persists on disk** |
| Sending network requests or database calls | **Takes real effect** |
| Launching a process with side effects | Completed work does not automatically roll back |

A subshell is **not a sandbox**. If you delete files or alter configuration inside it, those changes are not reverted just because the loop ended.

**Note:** `>> './lines.log'` creates or appends to a file in the current directory. Test only inside a controlled learning directory; do not collide with important log filenames.

## 9. Solution 1: Use Input Redirection from a File

When data is already in a file, you **do not need `cat file | while`**. Attach stdin directly to the loop:

~~~bash
count=0

while IFS= read -r line; do
  count=$((count + 1))
  printf 'line=<%s>\n' "$line"
done < './data.txt'

printf 'count=%s\n' "$count"
~~~

In Bash, the `while` loop runs in the **current shell**; `< './data.txt'` only swaps the loop's stdin. `count` persists after the loop.

### Diagram

~~~mermaid
flowchart LR
    F["data.txt"] -->|"redirected stdin"| W["while in current shell"]
    W --> M["Updates current shell count"]
    M --> O["After while: count retains new value"]
~~~

### Creating Safe Test Data

In a dedicated practice directory:

~~~bash
printf '%s\n' alpha beta gamma > './data.txt'
~~~

Then run the loop above. Expected `count` is 3.

### When to Choose This Approach?

- Input data **is already a file**.
- You want to mutate caller variables.
- You want more portable code than Bash process substitution.
- You want to inspect file permissions/path and review input on error.

**Warning:** Reading from a file does not guarantee it will not change between checking and using. Still handle open/read errors and consider large files, Unicode, and actual delimiters.

## 10. Read Spaces and Backslashes Accurately Too

When iterating arbitrary data lines, use:

~~~bash
while IFS= read -r line; do
  printf 'Preserved line: <%s>\n' "$line"
done < './data.txt'
~~~

Explanation of components:

| Component | Effect |
| --- | --- |
| `IFS=` | Sets empty `IFS` **for the `read` call**; avoids trimming leading/trailing spaces by default rules |
| `read` | Reads one record, newline-delimited by default |
| `-r` | Does not treat backslashes in input as `read` escapes |
| `line` | Receiving variable; updated in the shell running the loop |
| `"$line"` | Keeps value as one argument when printing or passing to another command |

Omitting `-r` can interpret backslashes differently from raw data. Omitting `IFS=` can alter leading/trailing whitespace via field-reading rules.

### Final Line Without a Newline

A text file can end with content lacking a **trailing newline character**. A bare `while read ...` loop can drop that trailing content if `read` returns non-zero at EOF.

In Bash:

~~~bash
count=0
line=''

while IFS= read -r line || [[ -n "$line" ]]; do
  count=$((count + 1))
  printf 'line=<%s>\n' "$line"
done < './data.txt'

printf 'count=%s\n' "$count"
~~~

The second condition handles the case where `read` captured characters yet hit EOF before a newline. Initializing `line=''` also keeps the example clear when `set -u` is active.

**Limitation:** Using newlines as record boundaries is only valid when the data format guarantees *one record per line*. Unix filenames can contain newlines; quoted CSV fields can contain newlines too. For structured data, use an appropriate parser or format delimiter.

## 11. Solution 2: Use a Here-Document When Data Is Built Into the Script

To read a fixed set of lines, feed stdin via a **here-document**:

~~~bash
count=0

while IFS= read -r line; do
  count=$((count + 1))
  printf '<%s>\n' "$line"
done <<'DATA'
alpha
beta gamma
delta\path
DATA

printf 'count=%s\n' "$count"
~~~

In standard Bash, `count` afterward is 3. The loop is not in any pipeline stage.

The `'DATA'` delimiter is quoted so here-document contents **do not undergo Bash variable expansion, command substitution, or arithmetic expansion**. This is ideal for fixed literal data:

~~~bash
while IFS= read -r line; do
  printf 'Literal: <%s>\n' "$line"
done <<'TEXT'
$HOME
$(date)
TEXT
~~~

Both lines are treated as literal data, without executing `date`.

### How Does a Here-Document Differ from a Pipe?

- A here-document **supplies stdin** to the loop without creating a pipeline just for multi-line input.
- Variables assigned by the loop in the current shell **persist after the loop**.
- If you put the **loop itself** into a pipeline, variable scope still follows pipeline rules.
- Here-documents are a shell construct; large data or API payloads belong in files/streams rather than embedding thousands of lines in a script.

## 12. Solution 3: Here-String for Small Strings in Bash

Bash supports **here-strings** `<<<`:

~~~bash
line_count=0
text=$'first\nsecond\nthird'

while IFS= read -r line; do
  line_count=$((line_count + 1))
done <<< "$text"

printf 'line_count=%s\n' "$line_count"
~~~

Expected result: `3`.

Here:

- `$'first\nsecond\nthird'` is **Bash ANSI-C quoting**, creating a string with newlines.
- `<<< "$text"` passes that string to the loop's stdin.
- In Bash, a here-string normally appends one newline to the supplied data; keep that in mind when exact byte boundaries matter.

**Here-strings are not portable POSIX `sh` syntax.** When targeting Dash or `/bin/sh`, use a here-document or file redirection.

### Do Not Confuse `<<<` with `<` and `<<`

| Syntax | stdin source |
| --- | --- |
| `< file` | Reads from a file |
| `<<'TAG' ... TAG` | Reads here-document content |
| `<<< "$text"` | Reads a Bash-supplied here-string |
| `producer \| consumer` | Connects producer stdout to consumer stdin, forming a pipeline |

All can supply data, yet they **do not share the same execution and error-handling semantics**.

## 13. Solution 4: Process Substitution `< <(producer)`

When data **is not already in a file** and comes from another command, Bash supports a common option:

~~~bash
count=0

while IFS= read -r line; do
  count=$((count + 1))
done < <(printf '%s\n' alpha beta gamma)

printf 'count=%s\n' "$count"
~~~

Expected result: `3`.

The two parts have distinct roles:

1. `<(printf ...)` is **process substitution**: Bash provides a data access path so the consumer can read the producer's output.
2. `< ...` is **input redirection**: the `while` loop takes that path as stdin rather than becoming the right-hand side of `|`.

~~~mermaid
flowchart LR
    P["Producer in process substitution"] -->|"Platform FIFO / fd"| S["Redirection input"]
    S --> W["while in current shell"]
    W --> V["count updates in current shell"]
~~~

### Strengths

- Loop runs in the current shell environment.
- Can update counters, arrays, or state used after the loop.
- Data is still generated dynamically by a producer.
- No manual intermediate file creation needed.

### Caveats to Remember

- `<(...)` is **Bash-specific** and requires runtime support for process substitution.
- The producer still runs in a separate context.
- **The producer's exit status does not automatically become the `while` loop's exit status.**
- A failing producer can cause the loop to process **0 lines** and exit cleanly if no separate error observation exists.

This is the single most important trade-off when choosing process substitution over a pipeline: **solving variable scope does not automatically solve error checking**.

## 14. Trap: Producer Fails Yet the Loop Still Reports Success

Consider:

~~~bash
count=0

while IFS= read -r line; do
  count=$((count + 1))
done < <(bash -c 'printf "Producer error\n" >&2; exit 7')

status=$?
printf 'count=%s; while status=%s\n' "$count" "$status"
~~~

The producer deliberately exits `7`, yet `while` **receives zero lines** and returns status `0`. Thus you can see:

~~~text
count=0; while status=0
~~~

The error message still appears on the producer's stderr, yet exit code `7` **is not aggregated into the loop**.

### Why Doesn't `set -o pipefail` Fix This?

`pipefail` changes the exit status of a **Bash pipeline**. In the example, `while` receives input via **process substitution**, not inside a pipeline whose stages are aggregated by `pipefail`.

~~~bash
set -o pipefail

# Producer inside <(...) still does not propagate exit code into while.
while IFS= read -r line; do
  :
done < <(some-producer)
~~~

If the producer must succeed, you need a **separate status-checking channel or strategy**, not just inspecting `$?` after `done`.

### When Is Process Substitution Still Appropriate?

- The producer is controlled and errors rarely affect business decisions.
- You only read available data, or the loop detects missing data by an **explicit quantitative contract**.
- You have another mechanism monitoring the producer.
- Or you accept "no data" as a valid outcome and intentionally designed for it.

For financial, deployment, backup, or CI data, **never silently treat zero lines as producer success**.

## 15. Solution 5: Write a Temp File Then Read — Preserves Both Scope and Status

When **parent variables must update** and **producer exit status must be checked**, a temporary file is a simple, observable choice.

Self-contained example:

~~~bash
#!/usr/bin/env bash
set -u

tmp=$(mktemp) || exit 1

cleanup() {
  rm -f -- "$tmp"
}
trap cleanup EXIT

# Illustrates a producer that may fail.
if printf '%s\n' alpha beta gamma > "$tmp"; then
  :
else
  rc=$?
  printf 'Failed to generate data: %s\n' "$rc" >&2
  exit "$rc"
fi

count=0
line=''

while IFS= read -r line || [[ -n "$line" ]]; do
  count=$((count + 1))
done < "$tmp"

printf 'Record count: %s\n' "$count"
~~~

Walkthrough:

1. `mktemp` creates a unique temp file per utility mechanics.
2. The producer command runs **separately**, so `if ...; then ... else ...` inspects its exact exit code.
3. Only after the producer succeeds does the `while` loop run.
4. `while ... done < "$tmp"` runs in the **current shell**, so `count` persists afterward.
5. `trap ... EXIT` cleans up the temp file on normal exit paths.

**Limitations:** Writing a temp file adds disk I/O and may not suit huge data or low-latency streaming. For sensitive data, watch directory permissions, contents, lifetime, and deletion policy. An `EXIT` trap is not guaranteed to run on `SIGKILL` or power loss. Delete **only the exact temp file created by the script**—never use wildcards or untrusted user paths.

### Why Not One Pipe Doing Everything?

Pipelines give streaming yet change scope semantics. Process substitution gives scope yet **does not automatically reflect producer status**. A temp file is an **explicit step separation**: produce → verify → consume.

## 16. `lastpipe`: Bash's Conditional Exception

Bash has the `lastpipe` shell option. When **enabled** and **job control is inactive**, Bash can execute the **last component** of a pipeline in the **current shell environment**.

This is an exception to Bash's usual rule that "every pipeline component runs in a subshell environment."

In a Bash version supporting `lastpipe` (introduced in Bash 4.2), isolated example:

~~~bash
bash -c '
  set +m                 # Disable job control in child Bash.
  shopt -s lastpipe      # Allow last element to run in current shell.

  count=0

  printf "%s\n" alpha beta gamma |
    while IFS= read -r line; do
      count=$((count + 1))
    done

  printf "count=%s\n" "$count"
'
~~~

Where conditions are met, final output is:

~~~text
count=3
~~~

### Conditions to Remember

- `lastpipe` is a **Bash** feature, not POSIX `sh`.
- Requires a supporting Bash version; for instance, default Bash on some older macOS versions is **3.2**, lacking `lastpipe`.
- **Job control must be disabled.** In interactive Bash terminals, job control is usually active; enabling `lastpipe` without meeting that condition will not give the expected result.
- The exception applies only to the **last element** of the pipeline, not all elements.
- Does not apply trivially to a background pipeline using `&`.
- If `lastpipe` is enabled while code relies on variables **not** being mutated, actual behavior can change by configuration.

### Why Not Treat `lastpipe` as a Universal Fix?

A script run in CI, an interactive shell, macOS/BSD, or under `sh` may differ in version or configuration. For portability, **restructuring how input is read** is usually clearer than depending on hidden shell options.

**Recommendation:** Rely on `lastpipe` only when you control the interpreter, version, job control, and have verification tests. Otherwise, use redirection, process substitution, or an explicit result-returning design.

## 17. The Loop Is Not Always the Last Pipeline Element

Another trap: placing the loop on the **left side** of a pipeline to send output to `tee`:

~~~bash
count=0

while IFS= read -r line; do
  count=$((count + 1))
  printf 'Record %s\n' "$count"
done < './data.txt' | tee './records.log'

printf 'After pipeline: count=%s\n' "$count"
~~~

In standard Bash, `count` outside the pipeline is still `0` because **the loop is the left element**, while `tee` is on the right.

Even when `lastpipe` is enabled, the **last component is `tee`**, not `while`, so `lastpipe` does not pull the left-hand loop into the parent shell.

### How to Keep Variables While Still Logging

Use file redirection for the loop or a dedicated logging design:

~~~bash
count=0

while IFS= read -r line; do
  count=$((count + 1))
  printf 'Record %s\n' "$count"
done < './data.txt' > './records.log'

printf 'After loop: count=%s\n' "$count"
~~~

Here the loop is not a pipeline component; `count` persists and stdout goes to the file.

If you need **both terminal display and logging**, consider process substitution with `tee`:

~~~bash
count=0

while IFS= read -r line; do
  count=$((count + 1))
  printf 'Record %s\n' "$count"
done < './data.txt' > >(tee './records.log')
~~~

However, `>(tee ...)` is also **process substitution**: waiting for `tee` to finish and checking log write errors are not automatically guaranteed by the loop's status. For strict jobs, prefer explicit status and synchronization rather than treating this as identical to direct file redirection.

## 18. `PIPESTATUS`: Exit Status of Each Pipeline Component

Bash has the special array `PIPESTATUS` to inspect statuses of components in the most recently executed **foreground pipeline**.

~~~bash
bash -c 'exit 7' |
  while IFS= read -r line; do
    printf '%s\n' "$line"
  done

statuses=("${PIPESTATUS[@]}")

printf 'producer rc=%s\n' "${statuses[0]}"
printf 'while rc=%s\n' "${statuses[1]}"
~~~

Expected output:

~~~text
producer rc=7
while rc=0
~~~

The producer deliberately exits `7`, while the loop hits EOF with zero lines and typically finishes `0`.

**Why must you copy it immediately?**

Bash updates `PIPESTATUS` after subsequent commands. For example:

~~~bash
producer | consumer
statuses=("${PIPESTATUS[@]}")  # Save immediately.
~~~

If you call `printf`, assign another variable, or run a new command before copying, the pipeline status information you wanted is already overwritten.

### Loops Do Not Automatically Aggregate Body Errors

A `while` loop's status normally reflects the last executed command in its body, or 0 if the body never ran, per shell semantics. Example:

~~~bash
printf '%s\n' one |
  while IFS= read -r line; do
    false
    printf 'Continuing\n'
  done
~~~

Because the final command in the body succeeded, the loop status can be 0 even though `false` failed. Neither `PIPESTATUS` nor `pipefail` **fixes missing error checks inside the loop body**. For critical steps, use `if ...; then ... else ... fi` or explicit `return`/`exit`.

## 19. `pipefail`: Fixes Status Aggregation, Not Variable Scope

By default in Bash, a pipeline's status is the status of the **last command**. If the producer fails while the loop exits 0, the whole pipeline can return 0.

Enable `pipefail`:

~~~bash
set -o pipefail
~~~

Then the pipeline's status is the status of the **rightmost failing component**, or 0 if all succeeded.

Isolated example:

~~~bash
(
  set -o pipefail

  bash -c 'exit 7' |
    while IFS= read -r line; do
      :
    done

  rc=$?
  printf 'pipeline rc=%s\n' "$rc"
)
~~~

Expected output: `pipeline rc=7`.

However:

~~~bash
count=0

(
  set -o pipefail

  printf '%s\n' one two |
    while IFS= read -r line; do
      count=$((count + 1))
    done
)

printf 'count outside subshell=%s\n' "$count"
~~~

`count` **is still 0** outside the parentheses. `pipefail` does not bring variables back from a subshell to the parent shell.

| Tool | What problem does it solve? | What it does NOT solve |
| --- | --- | --- |
| `PIPESTATUS` | Shows exit status of each Bash pipeline stage | Updating parent variables |
| `set -o pipefail` | Makes combined status reflect a failing stage | Variable scope or process substitution errors |
| `< file` | Reads input without putting the loop in a pipeline | Success of the producer that wrote the file |
| `< <(producer)` | Keeps the loop in the current shell | Producer exit status inside process substitution |
| `lastpipe` | Can keep the last stage in the current shell | Portability and non-last stages |
| Returning results on stdout | Passes data out of an execution environment | Validating data or ensuring every stage succeeded |

## 20. `set -e` Neither Saves Variables Nor Catches Every Error

A script may enable:

~~~bash
set -euo pipefail
~~~

These options catch certain failures, yet you must know their limits:

- `-e` (`errexit`) has **context-based exceptions**, such as `if`/`while` conditions, `&&`/`||` lists, and pipelines.
- `-u` (`nounset`) errors when expanding many unassigned variables; it does not forbid empty variables.
- `pipefail` alters pipeline status aggregation; it does not pass variables back across subshells.

### Pitfall Incrementing with `((count++))`

~~~bash
count=0

((count++))
~~~

Even though `count` increments to 1, the **post-increment** expression evaluates to the old value 0. Bash `(( ... ))` uses the arithmetic result to decide exit status: **result 0 → status 1**. In a script with `set -e`, this increment can trigger an unexpected exit in `errexit`-checked contexts.

Safer and clearer for incrementing:

~~~bash
count=$((count + 1))
~~~

or use an operation whose return status was accounted for.

### Another Pitfall: Masked Errors Inside a Loop

~~~bash
while IFS= read -r item; do
  process_one "$item"
  printf 'Processed %s\n' "$item"
done < './data.txt'
~~~

If `process_one` fails and the script does not handle the error code explicitly, the following `printf` can leave the loop's final status as 0. When a function is called inside an `if` condition, `errexit` also has exceptions affecting commands inside it.

Explicit pattern:

~~~bash
while IFS= read -r item; do
  if process_one "$item"; then
    printf 'Processed %s\n' "$item"
  else
    rc=$?
    printf 'Failed to process %s (rc=%s)\n' "$item" "$rc" >&2
    exit "$rc"
  fi
done < './data.txt'
~~~

`process_one` is an illustrative function/CLI that must be defined before use. For critical tasks, checking the outcome of **each action** is more reliable than implicitly leaning on `-e`.

## 21. Returning Values via stdout Instead of Mutating Parent Variables

Many loops actually want to **compute a result** rather than necessarily assign an outer variable from inside a subshell. A clean design is **printing the result to stdout**, then capturing it in the parent shell via command substitution.

Line-counting example:

~~~bash
line_count=$(
  printf '%s\n' alpha beta gamma |
    wc -l
)

printf 'line_count=%s\n' "$line_count"
~~~

Result is `3`. The parent shell assigns the printed output directly to `line_count`; no consumer variable needs to escape to the parent.

### Watch Command Substitution Status

An assignment containing only command substitution reflects the status of the last command inside it:

~~~bash
if result=$(some-producer | wc -l); then
  printf 'Count succeeded: %s\n' "$result"
else
  rc=$?
  printf 'Count failed: %s\n' "$rc" >&2
fi
~~~

However, **without `pipefail`**, the producer can fail while `wc` exits `0`. Moreover, command substitution strips trailing newlines from stdout; never use `$(...)` to preserve arbitrary byte streams.

### Pitfall Where `local` Masks Status

~~~bash
my_function() {
  local result=$(some-producer)
}
~~~

In Bash, the `local` command's exit status can mask the command substitution's status. When you need to check status:

~~~bash
my_function() {
  local result

  if result=$(some-producer); then
    printf '%s\n' "$result"
  else
    rc=$?
    printf 'Producer failed: %s\n' "$rc" >&2
    return "$rc"
  fi
}
~~~

Do not treat command substitution as "two-way variable passing". It is **stdout-encoded data transfer** subject to shell rules.

## 22. Use the Right Tool to Sum or Count Directly in a Pipeline

If the goal is merely a count or sum, sometimes **you do not need a Bash loop**.

### Counting Lines

~~~bash
printf '%s\n' alpha beta gamma | wc -l
~~~

### Computing a Sum

~~~bash
printf '%s\n' 10 20 30 |
  awk '{ total += $1 } END { print total + 0 }'
~~~

Output:

~~~text
60
~~~

This computes inside `awk` and **returns the result via stdout**. It works well when the data follows a clear convention: one number per line and a validated dataset.

### When Should You Still Use a Bash Loop?

- Each record requires conditional decisions, function calls, or external commands.
- Multiple variables/arrays must be updated for subsequent steps in the same script.
- Per-record error control is required.
- Special filenames and data boundaries must be handled.
- Dedicated processing tools do not cleanly express the business logic.

**Choose according to the data contract.** `awk` does not turn malformed input into "valid numbers". Complex JSON/CSV/XML needs an appropriate parser, not just `awk` or `read`.

## 23. Bash Arrays: Appending Elements Inside a Pipeline Can Be Lost

Common example:

~~~bash
items=()

printf '%s\n' apple banana |
  while IFS= read -r item; do
    items+=("$item")
  done

printf 'Element count: %s\n' "${#items[@]}"
~~~

In standard Bash, the parent shell's `items` array stays empty because the loop appended elements to the **subshell's array**.

### Use Input Redirection or Process Substitution

~~~bash
items=()

while IFS= read -r item; do
  items+=("$item")
done < <(printf '%s\n' apple banana)

printf 'Element count: %s\n' "${#items[@]}"
printf 'item: <%s>\n' "${items[@]}"
~~~

Typical output:

~~~text
Element count: 2
item: <apple>
item: <banana>
~~~

This works nicely with `<(...)` when the producer is controlled like `printf`. Yet with producers that can fail, **check producer success separately** or choose a temp-file approach.

### `mapfile` / `readarray`

Bash supports the `mapfile` builtin (aliased as `readarray`) to load lines into an array:

~~~bash
mapfile -t items < './data.txt'

printf 'items=%s\n' "${#items[@]}"
~~~

`-t` removes trailing newline delimiters on load. For data containing embedded newlines inside values, line delimiting is wrong; for huge files, loading everything into an array consumes substantial memory.

When writing:

~~~bash
mapfile -t items < <(some-producer)
~~~

`mapfile` can report success even if the producer inside process substitution failed. That is the same **producer status trap** as in a `while` loop.

## 24. Filenames with Spaces, Tabs, or Newlines: Use NUL Bytes

Do not read lists of Unix filenames by newline if **every valid filename** must be supported. Example:

~~~bash
# Error-prone if filenames contain newlines:
find . -type f |
  while IFS= read -r path; do
    printf '%s\n' "$path"
  done
~~~

Unix filenames can contain spaces, tabs, and newlines. If a name contains a newline, one filename can be split into **multiple records**.

### Using NUL-Delimited Data

In Bash, with `find` supporting `-print0`:

~~~bash
count=0

while IFS= read -r -d '' path; do
  count=$((count + 1))
  printf 'File: %q\n' "$path"
done < <(find . -type f -print0)

printf 'Files read: %s\n' "$count"
~~~

- `find -print0` emits a NUL byte after each filename.
- `read -d ''` in Bash uses NUL as the delimiter.
- `IFS=` and `-r` preserve whitespace and backslashes.
- `printf '%q'` prints filenames conveniently for inspecting special characters.
- Because the loop is not after a pipe, `count` updates in the current shell.

**However**, `find`'s exit status inside `<(...)` **is not automatically checked**. On permission errors, the count may be lower than reality.

### When Both Filename Safety and Producer Verification Are Required

One option is writing the NUL-delimited list to a **secure temp file**, checking `find`'s exit status, and then reading from the file:

~~~bash
tmp=$(mktemp) || exit 1
trap 'rm -f -- "$tmp"' EXIT

if find . -type f -print0 > "$tmp"; then
  count=0

  while IFS= read -r -d '' path; do
    count=$((count + 1))
  done < "$tmp"

  printf 'File count: %s\n' "$count"
else
  rc=$?
  printf 'find failed (rc=%s)\n' "$rc" >&2
  exit "$rc"
fi
~~~

This pattern is far better when **undercounting due to producer failure is unacceptable**. Avoid fixed-name temp files prone to collisions/symlinks and delete only the exact file created by the script.

## 25. `read` and Shared stdin: A Command in the Body Can "Eat" Input

Sometimes a loop stops short of processing all lines with no scope bug at all. Another cause: **a command inside the body also reads from the loop's stdin**.

Example:

~~~bash
printf '%s\n' first second third |
  while IFS= read -r line; do
    printf 'Current: %s\n' "$line"
    cat > /dev/null
  done
~~~

`cat` **reads onward from stdin**, i.e., from the same pipe as `read`, so it can drain all remaining lines on the very first iteration. The loop receives no more data.

### How to Control stdin of Commands Inside the Body

If an auxiliary command must not read from the loop's input source:

~~~bash
while IFS= read -r line; do
  printf 'Current: %s\n' "$line"
  some-command < /dev/null
done < './data.txt'
~~~

Here `some-command` is illustrative. `< /dev/null` supplies immediate EOF to the child command's stdin on Unix-like systems. For specific CLIs, a **non-interactive flag** or mechanism disabling user prompts may be needed; some programs read directly from the controlling terminal rather than stdin.

A classic example is remote commands like `ssh` consuming stdin; `ssh -n` is an option for `ssh` when you do not want it consuming stdin. Always consult the application's contract first.

**Two easily confused bugs:**

- **Variable unchanged in parent:** caused by subshell environment.
- **Loop stops early or drops records:** can be caused by a child command consuming shared stdin, producer stopping, missing trailing newline, or read error.

## 26. Loops Inside Functions: Scope Is Still Affected by Pipelines

An ordinary Bash function can update the calling shell's variables, depending on declarations:

~~~bash
count=0

count_lines() {
  while IFS= read -r line; do
    count=$((count + 1))
  done < './data.txt'
}

count_lines
printf 'count=%s\n' "$count"
~~~

Normally, `count` outside the function updates because the function and loop execute in the **current shell**.

Yet:

~~~bash
count=0

count_lines_from_stdin() {
  while IFS= read -r line; do
    count=$((count + 1))
  done
}

printf '%s\n' A B C | count_lines_from_stdin

printf 'count=%s\n' "$count"
~~~

`count_lines_from_stdin` is the **last pipeline element**; in standard Bash it runs in a subshell environment, so the caller's `count` stays 0.

### `local` Does Not Cross Process Boundaries

~~~bash
count_lines() {
  local local_count=0

  printf '%s\n' alpha beta |
    while IFS= read -r line; do
      local_count=$((local_count + 1))
    done

  printf 'local_count=%s\n' "$local_count"
}
~~~

`local` creates a function-local variable, yet **does not force a pipeline loop to update the parent function's variable**. In standard Bash, it still prints 0.

To fix, feed the loop's stdin via file/here-doc/process substitution or return results intentionally, rather than adding `local` expecting scope to bridge across.

## 27. Environment Variables, Working Directory, and Shell Options Inside Loops

All shell state changes inside a pipeline loop face the same boundary:

~~~bash
mode='normal'
start_dir=$PWD

printf '%s\n' test |
  while IFS= read -r line; do
    mode='test'
    export mode
    cd /tmp || exit 1
    umask 077
  done

printf 'mode=%s\n' "$mode"
printf 'PWD is still %s\n' "$PWD"
~~~

In standard Bash:

- `mode` in the parent shell remains `normal`.
- `PWD` in the parent shell remains the original directory.
- Changing `umask` inside the loop environment does not change the parent's umask.
- However, if the loop **creates a file** while the new umask is active, that file's permissions reflect it.

### Do Not Use `exit` as a "Normal Return"

If `exit 1` executes inside a loop in a subshell, it may only terminate **that pipeline element**, not the whole parent script. If the parent shell has `set -e` or `pipefail`, subsequent behavior depends on placement and context.

A script wanting to stop all work must **check the pipeline status from the caller**, rather than assuming `exit` in a child always kills the parent.

Example:

~~~bash
if printf '%s\n' bad |
   while IFS= read -r line; do
     if [[ "$line" == bad ]]; then
       printf 'Bad record\n' >&2
       exit 7
     fi
   done
then
  printf 'All good\n'
else
  rc=$?
  printf 'Loop failed with %s\n' "$rc" >&2
fi
~~~

The parent Bash shell observes the pipeline status because the last component exited `7`. This pattern avoids trying to set `error_seen=true` in a child and reading it in the parent.

## 28. Background Pipelines and `wait`

A pipeline run in the background:

~~~bash
printf '%s\n' alpha beta |
  while IFS= read -r line; do
    printf 'Background item: %s\n' "$line"
  done &
pid=$!

wait "$pid"
status=$?

printf 'Background pipeline status=%s\n' "$status"
~~~

Several state aspects must be considered:

- The pipeline runs **asynchronously**; the parent shell can keep executing before the loop ends.
- `$!` holds a PID associated with the most recent background job per Bash rules.
- `wait` waits for the job/process and collects the shell-provided exit status.
- Variable assignments in the background do not automatically update parent shell variables.
- Depending on structure and job control, verify whether the collected status **actually reflects all components** required by business logic.

**`lastpipe` does not turn an async pipeline into a parent-variable-mutating sequence.** To return results from background jobs to the caller, design **stdout/files/IPC or explicit result collection**.

## 29. POSIX `sh` and Other Unix Shells Do Not Always Match Bash

In POSIX shell, pipeline rules allow **implementation-defined differences** regarding which commands execute in a subshell environment. Many shells run every stage in a subshell; some shells can run the **last stage in the current shell** as an allowed extension.

Therefore, the following statement is not true for all shells:

> "Every `while` on the right side of a pipe always loses parent variables."

A more accurate and portable rule is:

> **Do not rely on variable changes inside a pipeline stage persisting in the parent shell** without knowing the exact shell/version and execution contract.

For instance, shells such as `ksh` or `zsh` differ from default Bash in certain pipeline scenarios. Even Bash itself has `lastpipe`.

| Aspect | Typical default Bash | Bash with `lastpipe` and matching conditions | POSIX `sh` in general |
| --- | --- | --- | --- |
| Left pipeline element | Subshell environment | Still usually separate | Do not rely on updating parent |
| Last pipeline element | Usually subshell | Can run in current shell | Implementation-dependent |
| `BASH_SUBSHELL`, `BASHPID` | Yes | Yes | Not portable |
| `shopt -s lastpipe` | Present in supporting Bash versions | Enabled | Not POSIX |
| `< <(...)` | Supported by Bash | Supported by Bash | Not POSIX |
| `while ... done < file` | Usually in current shell | Same | Portable shell syntax |
| `IFS= read -r` | Yes | Yes | Yes with appropriate format limits |

### More POSIX-Portable Design

When input comes from a file:

~~~sh
count=0

while IFS= read -r line; do
  count=$((count + 1))
done < input.txt

printf 'count=%s\n' "$count"
~~~

This uses `read -r`, redirection, and arithmetic expansion standard in POSIX shell—no Bash arrays or process substitution.

If input can only come from a producer and error checking is mandatory, **separate data generation from processing** under a clean contract instead of relying on variables from the last pipeline component.

## 30. Differences from PowerShell `ForEach-Object`

PowerShell has **object pipelines** between cmdlets, not solely text byte streams between Unix CLIs. Example:

~~~powershell
$total = 0

1, 2, 3 | ForEach-Object {
    $total += $_
}

Write-Output "Total: $total"
~~~

In normal PowerShell cmdlet pipeline execution, the `ForEach-Object` script block updates `$total` in the calling context, yielding `6`. **Do not mechanically transfer Bash's "while after a pipe loses variables" rule to PowerShell**.

### `foreach` Language Loop

~~~powershell
$total = 0

foreach ($n in 1, 2, 3) {
    $total += $n
}

Write-Output "Total: $total"
~~~

`foreach` is a PowerShell language construct, not Bash `while read`. It iterates over an existing **object collection** and follows PowerShell scope rules.

### `ForEach-Object -Parallel` Differs Again

PowerShell 7+ supports:

~~~powershell
1..3 | ForEach-Object -Parallel {
    "Item $_"
}
~~~

Parallel script blocks run in **separate runspaces**, with different data access/copy rules from regular `ForEach-Object`. Modifying a caller's ordinary variable inside a parallel script block **does not propagate back to the caller**.

To gather results from parallel work, prefer **emitting objects/results through the pipeline** or using synchronization mechanisms supported by PowerShell documentation, rather than mutating a scalar variable across multiple runspaces.

### Jobs and Processes Also Have Separate Environments

`Start-Job` in PowerShell normally executes work in a separate job environment; data returns to the caller via `Receive-Job`. A native executable likewise cannot directly mutate caller PowerShell variables. Distinguish **cmdlet pipelines**, **runspaces**, **jobs**, and **processes**.

## 31. Windows Command Prompt: Do Not Reason Using Bash Scope

In CMD, `|` also connects output and input, yet the parser, environment variables, and execution of each pipeline side differ from Bash.

~~~bat
@echo off
set "COUNT=0"

echo alpha | findstr /i "alpha"
echo COUNT=%COUNT%
~~~

The command above merely shows stdout→stdin piping in CMD; **it does not create a loop updating COUNT**.

In batch files, `(...)` blocks exhibit **parse-time percent expansion**:

~~~bat
@echo off
set "COUNT=0"

(
    set /a COUNT+=1
    echo COUNT=%COUNT%
)
~~~

`echo` can display the old value because `%COUNT%` was already expanded when the block was parsed, even though `set /a` updated the variable in the CMD process.

When blocks appear in a **CMD pipeline**, spawning child command-interpreter processes can further alter variable assignment effects. Do not treat `cmd.exe` as having a direct equivalent of `lastpipe` or Bash `BASH_SUBSHELL`.

**Cross-platform rule:** On Windows, identify explicitly whether the script runs in **PowerShell or CMD** and use that language's data-handling model instead of copying a Bash `while read` loop to Windows verbatim.

## 32. Practical Script Pattern: Counting Logs by Status Without Losing Variables

Suppose you must read a log file **one event per line**, counting `ERROR` and `WARN` entries, and keep both counters to print a summary.

Bash script:

~~~bash
#!/usr/bin/env bash
set -u

if (( $# != 1 )); then
  printf 'Usage: %s LOG_FILE\n' "$0" >&2
  exit 2
fi

log_file=$1

if [[ ! -f "$log_file" ]]; then
  printf 'Not a regular file: %s\n' "$log_file" >&2
  exit 2
fi

errors=0
warnings=0
records=0
line=''

# File redirection: loop runs in the current shell.
while IFS= read -r line || [[ -n "$line" ]]; do
  records=$((records + 1))

  case "$line" in
    *ERROR*) errors=$((errors + 1)) ;;
    *WARN*)  warnings=$((warnings + 1)) ;;
  esac
done < "$log_file"

printf 'records=%s\n' "$records"
printf 'errors=%s\n' "$errors"
printf 'warnings=%s\n' "$warnings"
~~~

### Create Dummy Data to Test Yourself

In an isolated practice directory:

~~~bash
printf '%s\n' \
  'INFO startup' \
  'WARN high latency' \
  'ERROR cannot reach database' \
  'INFO recovered' \
  'ERROR retry failed' > './sample.log'
~~~

Run:

~~~bash
bash ./count-log.sh './sample.log'
~~~

Expected output:

~~~text
records=5
errors=2
warnings=1
~~~

### Why Does This Design Preserve Variables?

- The `while` loop receives stdin **via `< "$log_file"`**, not `cat "$log_file" | while`.
- Assignments to `errors`/`warnings`/`records` execute in the script's own shell environment.
- `case` classifies lines by shell pattern. This is an example for simple text logs, not a general JSON/CSV parser.
- Path variables are quoted to preserve spaces.
- `records=$((records + 1))` avoids the `((records++))` status trap if you later enable `set -e`.

### Limitations to Address When Upgrading to Production

- Checking `-f` does not replace checking real file-open/read errors and does not eliminate TOCTOU risks.
- If a file has binary content, embedded newlines in records, or incompatible encoding, a text loop can misread it.
- `*ERROR*` matches substring anywhere on the line; it would also match `NOERROR`. If the format has a dedicated severity field, parse that field accurately.
- The program should decide whether concurrently written files are acceptable.
- For large datasets, `awk` or dedicated log-processing tools may be more efficient.
- To report mid-read I/O errors in detail, use a reader/diagnostic mechanism beyond counting loop iterations; `read` uses non-zero status for normal EOF as well.

## 33. Streaming Patterns When the Caller Still Needs Results

When you must process streaming output from a producer rather than a file, there are three design approaches.

### Approach A — Accept Process Substitution Under a Controlled Contract

~~~bash
count=0

while IFS= read -r line; do
  count=$((count + 1))
done < <(printf '%s\n' alpha beta)
~~~

Advantage: streams into the loop and keeps `count`. Limitation: producer status is not captured automatically.

### Approach B — Return Computed Results via stdout

~~~bash
count=$(
  printf '%s\n' alpha beta |
    awk 'END { print NR }'
)
~~~

Advantage: caller variable is set from output; no dependence on `lastpipe`. Limitation: data passes via stdout, and command substitution/pipelines have their own exit status policies that need checking if the producer can fail.

### Approach C — Separate Steps and Check Status Using a Temp File

~~~bash
tmp=$(mktemp) || exit 1
trap 'rm -f -- "$tmp"' EXIT

if some-producer > "$tmp"; then
  count=0
  while IFS= read -r line; do
    count=$((count + 1))
  done < "$tmp"
else
  rc=$?
  printf 'Producer failed: %s\n' "$rc" >&2
  exit "$rc"
fi
~~~

Advantage: verifies producer before processing while preserving variables. Trade-off: requires disk, file permission protection, cleanup, and large-data handling.

### Selection Matrix

| Requirement | Appropriate approach |
| --- | --- |
| Data already in a file, need counter after loop | `while ... done < file` |
| Short data embedded in script | Here-document |
| Small string already in Bash variable | Here-string `<<<` |
| Streaming producer, need caller variables, separate error tracking acceptable | `while ... done < <(producer)` |
| Producer failure must fail workflow, moderate data size | Temp file, check status, then loop reading file |
| Only need count/sum | Dedicated tool like `wc`/`awk` and capture output |
| Control Bash version/job control and want last stage in caller | Consider `lastpipe` with tests |
| Need portable POSIX `sh` | Avoid assuming variables mutated in a pipeline stage persist in caller |

## 34. Common Errors and Fixes

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Counter increments in loop yet remains 0 outside | Loop is a pipeline stage in a subshell | Use input redirection/process substitution or return output |
| Wrapping loop in `{ ...; }` still loses variables | Pipeline context still creates a subshell | Change stdin source, not merely braces |
| `export count` still does not change outer value | `export` does not let children alter parent environment | Return data via stdout/IPC |
| `cd` in loop does not change parent directory | Subshell only changes its own CWD | Run loop in current shell if CWD really must change |
| `lastpipe` enabled yet variables still lost | Job control active, Bash too old, or loop is not last element | Check version, `set +m`, and stage position |
| `while ... \| tee` loses counter | Loop sits on the left side of pipe | Use log redirection or separate output/status design |
| Process substitution keeps variables yet producer failure ignored | Producer status is not part of loop status | Separate steps or monitor producer explicitly |
| `set -o pipefail` does not make outer variables change | `pipefail` only adjusts exit status | Distinguish status from scope |
| Loop stops after first record | Command inside body consumes loop stdin | Redirect child stdin or use non-interactive flag |
| Final line without newline dropped | `read` hits EOF before delimiter | Use `read ... \|\| [[ -n "$line" ]]` in Bash |
| Filename with newline split in two | Newline is not a safe delimiter for filenames | `find -print0` + `read -d ''` |
| `((count++))` causes `set -e` script to exit | Old post-increment value is 0 giving status 1 | `count=$((count + 1))` |
| `PIPESTATUS` no longer has pipeline codes | Another command ran before saving | Copy immediately: `statuses=("${PIPESTATUS[@]}")` |
| Producer error masked by consumer returning 0 | Default pipeline status takes last command | `pipefail` or save `PIPESTATUS` |
| PowerShell `ForEach-Object` preserves variable | PowerShell object pipeline differs from Bash | Follow PowerShell scope/runspace rules |
| CMD parenthesized block prints stale value | Parse-time percent expansion | Learn delayed expansion; do not confuse with subshells |

## 35. Exercises with Answers

### Exercise 1 — Predict the Counter

~~~bash
count=0

printf '%s\n' one two |
  while IFS= read -r line; do
    count=$((count + 1))
  done

printf '%s\n' "$count"
~~~

**Answer:** In standard Bash, prints `0`. The `while` loop runs in a pipeline subshell environment.

### Exercise 2 — Edit One Line So the Variable Persists

Given a two-line file `data.txt`. Change:

~~~bash
cat './data.txt' |
  while IFS= read -r line; do
    count=$((count + 1))
  done
~~~

so it updates `count` outside the loop.

**Answer:**

~~~bash
count=0

while IFS= read -r line; do
  count=$((count + 1))
done < './data.txt'
~~~

### Exercise 3 — Do Curly Braces Fix It?

~~~bash
flag=old
printf '%s\n' new | {
  while IFS= read -r line; do flag=$line; done
}
printf '%s\n' "$flag"
~~~

**Answer:** Normally prints `old`. Curly braces do not create a subshell themselves, yet the whole group sits in a pipeline and gets a subshell environment.

### Exercise 4 — Exporting a Variable in the Child

~~~bash
MODE=old
export MODE

printf '%s\n' new |
  while IFS= read -r line; do
    MODE=$line
    export MODE
  done

printf '%s\n' "$MODE"
~~~

**Answer:** Normally prints `old`. `export` only supplies environment variables to processes launched from that context.

### Exercise 5 — Inspecting with `BASHPID`

**Question:** Why can `$$` be identical in parent and subshell while `BASHPID` differs?

**Answer:** Bash defines `$$` as the root shell's PID across subshell contexts; `BASHPID` reflects the PID of the executing Bash process. Use these variables for **observation**, not business logic based on PIDs.

### Exercise 6 — Process Substitution

~~~bash
count=0

while IFS= read -r line; do
  count=$((count + 1))
done < <(printf '%s\n' A B C)
~~~

**Question:** What is the final `count` and what is the major limitation?

**Answer:** Typically `3`. The producer inside `<(...)` has its own status, which is not merged into the loop's status.

### Exercise 7 — What Does `lastpipe` Require?

**Question:** Enabled `shopt -s lastpipe` in Bash, yet the last loop still does not modify variables. Give two possible reasons.

**Answer:** Job control is active; or the Bash version does not support it or conditions are unmet. Also, the loop might not be the final element or the pipeline ran in the background. Do not treat `lastpipe` as a POSIX feature.

### Exercise 8 — Loop on the Left of `tee`

~~~bash
count=0

for n in 1 2 3; do
  count=$((count + 1))
  printf '%s\n' "$n"
done | tee './out.txt'
~~~

**Question:** Why can `count` in the caller stay 0?

**Answer:** The `for` loop is the **left** element of the pipeline. Even if `lastpipe` is enabled, it only applies to the last element, which here is `tee`.

### Exercise 9 — Detecting Input Errors

~~~bash
while IFS= read -r line; do
  :
done < <(bash -c 'exit 9')

printf '%s\n' "$?"
~~~

**Answer:** The loop can return 0 even though the producer returned 9. Do not rely on the loop's `$?` to confirm success of the command inside process substitution.

### Exercise 10 — `PIPESTATUS`

~~~bash
bash -c 'exit 5' | cat
codes=("${PIPESTATUS[@]}")
~~~

**Answer:** Typically `codes[0]=5`, `codes[1]=0`. Copying must happen immediately after the pipeline.

### Exercise 11 — Arrays Inside a Loop

**Requirement:** Given `items.txt` with one name per line; append all names to a Bash array and use the array after the loop.

**Answer:**

~~~bash
items=()

while IFS= read -r item; do
  items+=("$item")
done < './items.txt'

printf 'count=%s\n' "${#items[@]}"
~~~

Spaces remain intact thanks to `IFS= read -r` and `"$item"`. A different format is needed if names can contain newlines.

### Exercise 12 — Filenames Containing Newlines

**Question:** Why is `find . -type f | while read name` unsafe for arbitrary Unix filenames?

**Answer:** Filenames can contain newlines. Use `find -print0` and Bash `IFS= read -r -d '' name`, while designing error checks for `find`.

### Exercise 13 — Child Command Consuming stdin

~~~bash
while IFS= read -r line; do
  cat > /dev/null
done < './data.txt'
~~~

**Answer:** `cat` can read all remaining data from shared stdin, so the loop processes fewer records than expected. Use `cat < /dev/null` if you merely want it given empty stdin, or remove the unnecessary command.

### Exercise 14 — PowerShell

~~~powershell
$sum = 0
1..3 | ForEach-Object { $sum += $_ }
$sum
~~~

**Answer:** With a regular PowerShell cmdlet pipeline, `$sum` in the calling context is updated and the result is normally `6`. Do not reason using Bash subshells. With `-Parallel` or separate jobs, account for runspace/process boundaries and result-passing mechanisms.

### Exercise 15 — Most Robust Design

**Question:** A CI job gets a list from a producer that might fail, then a loop must update an array without ignoring errors. Which solution should you choose?

**Answer:** A simple, easily testable choice is having the producer write to a **secure temp file**, checking its exit status, and then reading the file via `< file` so the array updates in the current shell. Process substitution solves scope only unless paired with separate producer monitoring.

## 36. Pre-Scripting Checklist

- [ ] I know whether the `while`/`for` loop is **outside a pipeline, on the left side, or on the right side**.
- [ ] I do not assume variables modified inside a pipeline element return to the parent shell.
- [ ] I understand `{ ...; }` does not prevent a pipeline from creating a subshell environment.
- [ ] I do not treat `export` as a way for a child to mutate parent environment variables.
- [ ] I choose **`done < file`** when data is already in a file.
- [ ] I understand here-documents/here-strings supply stdin without necessarily creating a pipeline.
- [ ] I use `< <(producer)` only when accepting and handling the producer-status limitation.
- [ ] I do not treat `pipefail` as a mechanism for fixing variable scope.
- [ ] I copy `PIPESTATUS` immediately after a pipeline when per-stage codes are needed.
- [ ] I do not rely on `lastpipe` without controlling Bash version and job control.
- [ ] I do not use `((count++))` carelessly in code with `set -e`.
- [ ] I read text with `IFS= read -r` and handle a final line without a newline when needed.
- [ ] I use NUL delimiters when filenames may contain newlines.
- [ ] I do not let child commands inside a loop body unexpectedly consume loop stdin.
- [ ] I distinguish producer errors, read errors, record-processing errors, and empty input.
- [ ] I do not treat a subshell as a "rollback" for file or network side effects.
- [ ] I verify the exact shell running the script: Bash, POSIX `sh`, PowerShell, or CMD.
- [ ] I include tests for empty input, single line, multiple lines, spaces, trailing newline, producer failure, and early consumer close.
- [ ] I do not enable debug/tracing that exposes sensitive data.

## 37. Key Takeaways

In Bash, **`producer | while IFS= read -r line; do ...; done`** normally causes the `while` loop to run in a **subshell environment**. The loop sees initial values of parent shell variables, yet assignments like `count=$((count + 1))`, array appends, `cd`, or `export` **do not propagate back to the parent**. Wrapping the loop in `{ ...; }` does not eliminate the subshell effect when the entire group remains a pipeline element.

If input is already in a file, the clearest pattern is **`while ...; done < file`**. If data is generated by another command, `while ...; done < <(producer)` keeps variables in the current shell, yet **does not automatically check the producer's exit status**. For work requiring correctness and producer failure detection, separate writing temporary data, check status, and then process—or design an explicit result/status channel. `PIPESTATUS` and `pipefail` help inspect pipelines, yet **do not change scope rules**.

Bash has the **`lastpipe`** exception for the final stage when version and job-control requirements are met. Other Unix shells may behave differently; PowerShell object pipelines and CMD also follow different semantics from Bash. Therefore, when writing automation, always determine **the loop's execution environment, stdin source, data boundaries, exit status, and how results return to the caller**. Clarifying those five points prevents "vanishing variable" bugs and hard-to-trace script discrepancies.
