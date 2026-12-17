# Limitations of Using Shell Loops for Large Data Processing

## 1. Why Can a Correct Loop Still Become a Bottleneck?

A Bash script reading a log file line by line and filtering lines containing <code>ERROR</code> can be written as follows:

~~~bash
while IFS= read -r line; do
    if printf '%s\n' "$line" | grep -qF 'ERROR'; then
        printf '%s\n' "$line"
    fi
done < './app.log'
~~~

On a few dozen lines, this seems fine. Yet with **millions of lines**, it can become unusually slow: each iteration not only executes Bash operations but also creates a pipeline and typically launches a separate <code>grep</code> process. The cost of spawning processes, transferring data, context switching, and checking exit status repeats millions of times.

The same task can be expressed much more concisely:

~~~bash
grep -F 'ERROR' './app.log'
~~~

In the second approach, a single <code>grep</code> process reads and filters the entire stream. It does not re-initialize per line. The issue is not that Bash cannot process data, but rather **using a shell loop at too fine a granularity**.

This lesson belongs to the **Conditions and Loops** chapter in the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The module aims at mastering shells, paths, quoting, environment variables, stdin/stdout, pipelines, and exit codes; writing Bash and PowerShell scripts, managing processes, `PATH`, and safe automation. For large data, you must decide **which parts use the shell for orchestration**, **which parts use specialized data-processing tools**, and **when structure/format must be preserved rather than processing line by line**.

After this lesson, you will be able to:

- Explain limitations around per-iteration overhead, process spawning, and algorithmic complexity.
- Distinguish streaming data reads from loading entire files into memory.
- Recognize risks in <code>read</code>, <code>for</code>, <code>mapfile</code>, subshells, pipelines, and command substitution.
- Choose <code>grep</code>, <code>awk</code>, <code>sed</code>, <code>sort</code>, or appropriate CSV/JSON parsers instead of manual loops when beneficial.
- Know when <code>xargs</code>, batching, or parallel processing helps and when it can be dangerous.
- Understand PowerShell object pipelines, <code>Get-Content</code>, <code>ForEach-Object</code>, and limits of <code>-Parallel</code>.
- Measure performance, handle errors/exit codes, and verify correctness before optimizing.

## 2. A Loop Has Three Categories of Cost

Do not look only at the number of lines in a script. Total time depends on per-item cost, data volume, and work outside the shell.

An approximate model:

\[
T_{\text{total}} \approx T_{\text{read}} + N \times (T_{\text{shell}} + T_{\text{process}} + T_{\text{I/O}}) + T_{\text{finalize}}
\]

Where:

- **N**: number of records or files to process.
- **T_shell**: cost of Bash/PowerShell evaluating conditions, expanding variables, calling functions, creating objects, etc.
- **T_process**: cost of spawning a child program if each iteration invokes another executable.
- **T_I/O**: file, network, database, or terminal reads/writes.
- **T_finalize**: flushing data, syncing, closing files, and aggregating status.

This formula is a **mental model**, not a benchmark or exact measurement for every application.

| Workload type | Example | Common bottleneck |
| --- | --- | --- |
| Simple match inside Bash | <code>[[ $line == *ERROR* ]]</code> | Loop and string handling inside the interpreter |
| New executable per line | <code>echo "$line" &#124; grep ERROR</code> | Process/pipeline creation overhead |
| Network request per line | Calling an HTTP CLI per record | Network latency, rate limits, retries |
| Console output per record | <code>printf</code> per line to terminal | Terminal rendering, stdout buffering |
| Loading entire file into array | <code>mapfile -t lines</code> | RAM usage proportional to data size |
| Sorting entire dataset | <code>sort</code>, <code>Sort-Object</code> | Memory, temporary disk, or full buffering |
| Parsing arbitrary JSON/CSV by split | <code>cut -d,</code> | **Corrupted data**, not just slow |

**Important:** speed is not the only criterion. A fast command that drops records, alters Unicode, breaks ordering, or masks exit-code errors **is not a successful optimization**.

## 3. Why Spawning a New Program on Every Iteration Is Expensive

On Unix, launching an executable involves creating/setting up a process, loading the program, passing arguments/environment, and synchronizing termination. Every invocation incurs overhead, even if the program only checks one short string.

### 3.1. Anti-Pattern: `grep` Inside a Loop

~~~bash
count=0

while IFS= read -r line; do
    if printf '%s\n' "$line" | grep -qF 'ERROR'; then
        count=$((count + 1))
    fi
done < './app.log'

printf 'Matched lines: %s\n' "$count"
~~~

Suppose the file has one million lines. The condition statement creates a pipeline to <code>grep</code> for every line. If you only need to count matching lines, you can simply use:

~~~bash
grep -cF 'ERROR' './app.log'
~~~

<code>grep -c</code> counts **matching lines** (not substring occurrences). If <code>ERROR</code> appears three times on one line, `grep` still counts one line.

**Exit code note:** many `grep` implementations return **1 when no lines match**, even though <code>-c</code> may print `0`. Under CI or <code>set -e</code>, decide whether "no errors in log" is a valid result or a failure.

### 3.2. Bash-Level Optimization Still Runs per Line If External Calls Persist or Logic Remains Fine-Grained

Compare:

~~~bash
while IFS= read -r line; do
    if [[ $line == *ERROR* ]]; then
        printf '%s\n' "$line"
    fi
done < './app.log'
~~~

This uses Bash's **builtin** pattern matching instead of spawning <code>grep</code> on every line, which can reduce overhead noticeably. Still, Bash runs loop iteration and string operations **once per line**.

For simple filtering on large datasets, a specialized native program like <code>grep</code> is still usually a better fit. **There is no absolute rule**: if each line requires complex state logic or Bash builtins, a loop can remain reasonable.

### 3.3. Preferred Pattern: Orchestrate Outside, Process Inside

~~~bash
grep -F 'ERROR' './app.log' |
    sort |
    uniq -c
~~~

The shell builds the pipeline once; <code>grep</code>, <code>sort</code>, and <code>uniq</code> process the stream. Stages can overlap in execution time, though <code>sort</code> may need to hold substantial data/buffers before emitting output.

Do not add <code>sort</code> merely to "optimize": here it is required if you want <code>uniq -c</code> to count **all identical lines**, not just adjacent identical lines.

## 4. Shell Loop Speed Differs from Algorithmic Complexity

Interpreter overhead is only part of the story. **Algorithmic organization** becomes decisive as data grows very large.

Example checking whether each line of file A appears in file B by scanning B on every iteration:

~~~bash
while IFS= read -r line; do
    if grep -qxF -- "$line" './B.txt'; then
        printf '%s\n' "$line"
    fi
done < './A.txt'
~~~

If A has N lines and B has M lines, this can scan up to **N × M elements** and launch `grep` N times.

If the data consists of **valid text lines**, you can sort and use set-processing tools when appropriate:

~~~bash
LC_ALL=C comm -12 \
    <(LC_ALL=C sort -u './A.txt') \
    <(LC_ALL=C sort -u './B.txt')
~~~

Idea:

- <code>sort -u</code> creates a sorted list of unique lines for each file.
- <code>comm -12</code> extracts lines appearing in both sorted lists.
- <code>LC_ALL=C</code> enforces consistent byte-order rules across stages.

**Limitations:** this uses a **one-line-per-record** protocol, unsafe for records containing newlines; output does not preserve original order and deduplicates items. <code>comm</code> and process substitution require system support. Never pick an algorithm by command name without checking ordering, duplicate, and format requirements.

### 4.1. Quantify Instead of Guessing

A script doing N reads and N matches roughly scales linearly with N if each step has fixed cost. Yet when each iteration rescans all M lines of another file, total work scales with both N and M.

Beyond CPU, consider:

- I/O repeatedly re-reading file B from the start, causing disk/cache contention.
- Overhead of spawning an executable per iteration.
- Latency of transmitting data and synchronizing each request.
- Memory holding intermediate data.
- Buffering and terminal/log rendering load.

The optimization order should be **right algorithm** → **right tool** → **measure** → **micro-tune syntax**.

## 5. Streaming vs. Holding the Entire Dataset in RAM

A shell loop can **stream**: holding only the current line without loading the whole file.

~~~bash
matched=0

while IFS= read -r line || [[ -n $line ]]; do
    if [[ $line == *ERROR* ]]; then
        matched=$((matched + 1))
    fi
done < './app.log'

printf 'Matched=%s\n' "$matched"
~~~

Here, if individual lines are not huge, the data kept in <code>line</code> each iteration stays small compared to the full file. The expression <code>|| [[ -n $line ]]</code> handles a final record **not ending with a newline**.

However, streaming does not guarantee memory always stays small:

- An **extremely long line** can still consume large amounts of RAM.
- Result arrays or hash tables accumulated by the script grow with element count.
- A downstream command such as <code>sort</code> may still buffer all data.
- Functions holding references or intermediate strings can also grow memory.

### 5.1. `mapfile`/`readarray`: Shorter Does Not Mean Fit for Large Files

~~~bash
mapfile -t lines < './app.log'
printf 'Element count: %s\n' "${#lines[@]}"
~~~

<code>mapfile</code> (or <code>readarray</code>) loads lines into a Bash array. <code>-t</code> strips each line's trailing newline. This is reasonable when **files are small/medium and random/repeated access is needed**, yet with millions of lines it can consume huge memory because every element is a string with array overhead.

For very large files, do not use <code>mapfile</code> just to avoid writing a loop. Process via streaming or let specialized tools manage memory/disk.

### 5.2. Command Substitution Is Not a Container for Large Data or Raw Bytes

~~~bash
all_text=$(cat './app.log')
~~~

This is usually a poor choice for large logs:

- Loads all of stdout into **a single Bash variable**.
- Command substitution strips trailing newlines from output.
- Bash variables **cannot hold embedded NUL bytes** to preserve binary files.
- Easily leads to accidental splitting if expanded unquoted later.

If the goal is filtering/counting, use pipelines and streaming; if the goal is byte operations, use file descriptors/byte tools rather than Bash string variables.

## 6. Read Lines Properly in Bash Before Optimizing

The following loop is a reliable template for **text files where newlines are record boundaries**:

~~~bash
while IFS= read -r line || [[ -n $line ]]; do
    printf 'Record=<%s>\n' "$line"
done < './records.txt'
~~~

| Component | Purpose | If omitted |
| --- | --- | --- |
| <code>IFS=</code> | Preserves leading/trailing spaces on read | Meaningful whitespace easily stripped |
| <code>read -r</code> | Does not interpret backslashes as escapes during read | Data containing <code>\</code> can be altered |
| <code>|| [[ -n $line ]]</code> | Keeps final record lacking LF | Final line may be dropped |
| <code>...</code> <code>&lt; file</code> | Avoids putting the `while` loop itself in a pipeline | Avoids typical subshell scope pitfalls |
| <code>"$line"</code> | Preserves argument boundary on use | Word splitting/globbing can corrupt data |

**Condition:** this pattern applies when newlines **genuinely** separate records and data does not need to preserve NUL bytes. For binary files, arbitrary Unix filenames, CSV with multi-line fields, or other packed formats, use appropriate framing and parsers.

### 6.1. `cat | while` Loops Can Lose Variable Updates

~~~bash
count=0

cat './records.txt' | while IFS= read -r line; do
    count=$((count + 1))
done

printf 'Count in parent shell: %s\n' "$count"
~~~

In standard Bash, the <code>while</code> loop is a pipeline stage running in a subshell environment. Thus `count` outside can remain 0. Exceptions exist under <code>lastpipe</code> and job control settings, yet you should not rely on them for portable multi-environment scripts.

Use redirection:

~~~bash
count=0

while IFS= read -r line || [[ -n $line ]]; do
    count=$((count + 1))
done < './records.txt'

printf 'Count=%s\n' "$count"
~~~

This is a **scope** difference, not that one reads individual lines faster. It removes an unnecessary <code>cat</code> process while keeping variable updates in the shell needing the result.

### 6.2. Blank Lines and Special Data Need Clear Policies

A file with blank lines is valid data. Do not drop them via <code>[[ -n $line ]]</code> inside the body if business logic forbids losing blank records.

If individual lines can contain massive amounts of text, enforce record size bounds or pick a block-reading parser rather than assuming <code>read</code> uses constant memory.

## 7. Unix Filenames and NUL/Newline Data: Line Loops Can Be Wrong

On Unix, filenames can contain spaces, tabs, and **newlines**. Therefore:

~~~bash
find ./data -type f |
    while IFS= read -r filename; do
        printf 'Found: %s\n' "$filename"
    done
~~~

can split **one filename containing a newline into multiple records**, processing the wrong paths. Quoting <code>"$filename"</code> cannot fix this because data boundaries were already misparsed during reading.

When both producer and consumer support NUL-delimited records:

~~~bash
find ./data -type f -print0 |
    while IFS= read -r -d '' filename; do
        printf 'Found: %q\n' "$filename"
    done
~~~

<code>find -print0</code> separates names using NUL bytes; <code>read -d ''</code> in Bash takes NUL as the delimiter. <code>%q</code> prints names in Bash-escaped form for inspection (not an interchange format for other systems).

Note that filenames cannot contain NUL bytes, making NUL a proper delimiter for Unix path lists. Still, Bash variables **cannot store embedded NULs**; here NUL serves **as a terminator**, not stored inside the variable.

### 7.1. When No Separate Loop Is Needed, `find -exec` Can Be Better

~~~bash
find ./data -type f -name '*.log' -exec wc -c -- {} +
~~~

This lets <code>find</code> batch multiple paths per <code>wc</code> invocation, avoiding launching an executable per file as with <code>-exec ... {} \;</code>. It also **does not parse filenames as text lines**, preserving whitespace and newlines.

However:

- <code>wc</code> can emit an extra total line when given multiple files.
- Names starting with `-` must be passed to tools with option protection (using <code>--</code> here).
- Verify whether the invoked tool accepts **multiple files at once** and produces the expected business output.
- Argument batch counts depend on OS argument limits.

Do not blindly switch <code>-exec ... {} \;</code> to <code>+</code> if the command has per-file side effects requiring strict order or isolation.

## 8. Push Filtering and Aggregation into the Right Tool

You do not have to eliminate every loop. The goal is **reducing how often the shell decides per record** when the task is purely filtering, transforming, or aggregating data.

### 8.1. Filtering: `grep` Usually Beats a Shell Loop for Patterns

~~~bash
grep -F 'ERROR' './app.log'
~~~

- <code>-F</code> searches fixed strings without interpreting regex metacharacters.
- <code>grep -iF</code> adds case-insensitive matching, with environment-dependent locale semantics.
- <code>grep -cF</code> counts **matching lines**, not string occurrences.
- <code>grep -qF</code> uses **exit status** only, useful for existence checks.

For large input files, invoking <code>grep</code> **once** normally makes far more sense than spawning <code>grep</code> from a million Bash iterations.

### 8.2. Line Transformations: `sed` or `awk`

Example printing only the first field of each line:

~~~bash
printf 'alpha 10\nbeta 20\n' |
    awk '{ print $1 }'
~~~

Output:

~~~text
alpha
beta
~~~

Here <code>awk</code> treats input as lines/fields separated by **whitespace** convention. To extract fields accurately from structured records, define the exact field separator or use an appropriate parser.

With multiple conditions and aggregations, <code>awk</code> avoids running millions of Bash string-manipulation iterations:

~~~bash
awk '
    $1 == "ERROR" { total++; if ($2 == "disk") disk++ }
    END {
        printf "ERROR=%d\n", total
        printf "Disk=%d\n", disk
    }
' './app.log'
~~~

This assumes whitespace-separated level and error-type fields, e.g., <code>ERROR disk full</code>. If messages contain spaces, later fields still split; design parsing rules around the real log format.

### 8.3. Use `sed` Only When the Task Is Truly Text Transformation

Example stripping a leading <code>DEBUG:</code> prefix from lines:

~~~bash
printf 'DEBUG:start\nINFO:ready\n' |
    sed 's/^DEBUG://'
~~~

<code>sed</code> excels at line/stream text edits, yet it is not a JSON or CSV parser. Simply having commas, braces, or quotes in data does not mean a parser can be replaced by a simple regex substitution.

### 8.4. Which Stages Must Accumulate Data?

| Tool / task | Usually streams? | Notes |
| --- | --- | --- |
| <code>grep</code> | Yes, line/block-based | Subject to buffering when stdout feeds a pipe |
| <code>sed</code> filter/replace text | Yes in many cases | Some `sed` scripts store data in pattern/hold space |
| <code>awk</code> filter/accumulate scalars | Usually yes | Large associative arrays/maps grow RAM with key count |
| <code>sort</code> | Usually must read all data to sort | May use temporary disk / external sort |
| <code>uniq -c</code> | Yes if matching lines are already grouped | Only counts adjacent duplicates |
| <code>head -n N</code> | Yes and can stop early | Upstream stage may receive `SIGPIPE` |
| Full-document JSON parser | Not necessarily | Some parsers offer streaming modes; verify |

A **native** tool does not automatically use minimal RAM; its advantage comes from its specific algorithm and implementation.

## 9. Batch Work Instead of One Process per Record

When you genuinely must call an external program across **many files**, check whether the target program accepts multiple paths in a single invocation.

### 9.1. Problem: Checking Byte Counts of Many Files

Spawning many processes:

~~~bash
find ./data -type f -print0 |
    while IFS= read -r -d '' file; do
        wc -c -- "$file"
    done
~~~

This preserves filenames via NUL, yet still invokes <code>wc</code> **once per file**.

If the utility accepts multiple files:

~~~bash
find ./data -type f -exec wc -c -- {} +
~~~

<code>find</code> groups multiple paths per execution, reducing process creation. **Output format can change** compared to one-file-at-a-time calls—for instance, `wc` may print a `total` line. Use batching only if the program understands multiple arguments properly and output remains compliant.

### 9.2. `xargs` and NUL-Delimited Input

With GNU/Unix `xargs` supporting <code>-0</code>:

~~~bash
find ./data -type f -name '*.log' -print0 |
    xargs -0 -n 100 wc -c --
~~~

Meaning:

- <code>-0</code>: reads NUL-delimited filenames rather than splitting on whitespace/newlines.
- <code>-n 100</code>: up to 100 input arguments per batch.
- `xargs` must also respect OS total argv/environment size limits, so an actual batch can be smaller.
- `xargs` calls <code>wc</code> in batches, not necessarily once total.

**Check the zero-file case:** behavior when input is empty varies across `xargs` implementations. GNU `xargs` offers <code>-r</code> to skip invoking the command on empty input; this option is not portable across all Unix systems. If consistent behavior is required, configure and test explicitly.

### 9.3. Target Command Must Be Batch-Safe

Do not batch automatically if the command:

- Expects strictly **one argument** per call.
- Has order-dependent side effects.
- Uses a fixed output filename where multiple inputs would overwrite each other.
- Aborts on the first bad record and skips the rest.
- Has an API limit on files/records per request.

Batching alters the **execution contract**; a dataset may finish faster yet yield wrong results if the tool does not support multiple inputs.

## 10. Parallel Processing Is Not Free

Suppose you must run an independent task across many files. When each task genuinely consumes substantial CPU or waits on independent I/O, concurrent workers may be worth considering.

In Bash, some environments have GNU `xargs` supporting <code>-P</code>:

~~~bash
find ./data -type f -name '*.log' -print0 |
    xargs -0 -n 1 -P 4 wc -c --
~~~

This runs up to **four concurrent invocations** per `xargs` mechanics. For byte counting, <code>-P</code> is **not guaranteed to be faster**; multiple processes reading disk concurrently can cause I/O contention and raise total overhead.

Points to control:

- **Concurrency limit:** <code>-P 4</code> is only an example, not optimal for every host.
- **Output ordering:** results can arrive in completion order, not input order.
- **File/log writes:** multiple workers writing the same target can interleave output; synchronize or separate outputs.
- **Resources:** CPU, RAM, file descriptors, disk throughput, network rate limits.
- **Errors:** a failed worker must be aggregated and reported to the caller; do not inspect only the final line.
- **Cancellation:** when stopping a job, plan how spawned child processes are terminated.

For tiny files and trivial tasks, sequential processing or calling a specialized tool **once** usually beats spawning thousands of background jobs.

### 10.1. Avoid Compound Command Strings and `eval` When Data Contains Filenames

Do not construct command strings from input data and pass them to <code>eval</code>:

~~~bash
# Avoid:
# eval "my_tool $untrusted_filename"
~~~

This invites **command injection** and breaks argument boundaries. Use <code>"$file"</code>, Bash arrays, or <code>find -exec ... {} +</code>/<code>xargs -0</code> to pass values as data.

If complex shell work is needed inside <code>xargs</code>, understand how argv passes to <code>sh -c</code> or <code>bash -c</code>, and avoid embedding data directly into the command code string.

## 11. Command-Line Size Limits and Argument Lists

A seemingly simple approach:

~~~bash
my_tool $(cat './file-list.txt')
~~~

is one of the riskiest choices when lists grow large:

- Command substitution turns data into a string, stripping trailing newlines.
- Unquoted, the shell performs **word splitting** and **globbing**.
- Paths with spaces/newlines split wrongly.
- When the list gets too long, the call exceeds OS argv/environment limits and fails with **Argument list too long**.
- Quoting the whole substitution creates **one giant single argument**, not the intended file list.

Instead:

- When the tool supports **stdin**, feed records over stdin via a clear protocol.
- When the tool supports **multiple files**, use <code>find -exec ... {} +</code> or <code>xargs -0</code>.
- When the tool supports **manifest files** or <code>@response-file</code>, use that format.
- When a small controlled list is needed, use an **array** and quote fully.

### 11.1. Arrays Do Not Remove the `argv` Limit

~~~bash
files=('./data/a.txt' './data/b.txt')
my_tool "${files[@]}"
~~~

Arrays preserve argument boundaries, yet loading **millions of filenames** and passing them in a single call still hits OS argv/environment limits. Proper quoting guarantees data safety; batching addresses **scale**.

## 12. CSV, JSON, NDJSON: Line Loops Work Only When the Format Allows

### 12.1. CSV with Commas and Newlines Inside Fields

Valid CSV example:

~~~csv
id,note
1,"first line
second line"
2,"hello, world"
~~~

These are **three CSV records** including header, yet more physical lines because record 1's <code>note</code> contains a newline.

This loop:

~~~bash
while IFS= read -r line; do
    # Never assume every physical line is a complete CSV record.
    printf 'Physical line: %s\n' "$line"
done < './input.csv'
~~~

does not provide a full CSV parser. Nor can general CSV be parsed with <code>cut -d,</code> or <code>IFS=, read</code> because quotes, embedded delimiters, and embedded newlines must be handled.

For real CSV, use a **compliant CSV parser** (e.g., <code>Import-Csv</code> in PowerShell or a data-processing language's CSV library). For very large files, choose a **streaming** parser or process in chunks instead of loading everything.

### 12.2. JSON Can Span Multiple Lines

~~~json
{
  "id": 1,
  "tags": ["a", "b"],
  "enabled": true
}
~~~

This is **one** JSON object spanning several lines. A <code>read</code> loop only sees physical lines and cannot infer object boundaries without a JSON parser.

If <code>jq</code> is available:

~~~bash
jq -r '.id' './input.json'
~~~

The shell orchestrates a JSON parser program; the Unix pipe itself still carries bytes. For huge JSON documents, certain modes of <code>jq</code> or other parsers support streaming, yet you must study the exact **streaming interface and data shape**—do not assume arbitrary JSON fits in constant memory.

### 12.3. NDJSON Is *Intentionally* One Record per Line

~~~json
{"id":1,"level":"INFO"}
{"id":2,"level":"ERROR"}
{"id":3,"level":"ERROR"}
~~~

In **newline-delimited JSON**, each line is a complete JSON value per format contract. With an appropriate tool:

~~~bash
jq -c 'select(.level == "ERROR")' './events.ndjson'
~~~

you can parse and filter on the <code>level</code> property. Still, consider encoding, malformed lines, record size, and error policy when invalid JSON appears.

**Rule:** use a line loop when **one line truly equals one record**; use a parser when data structure does not match newline boundaries.

## 13. Buffering and Backpressure: Slowness Is Not Always the Loop's Fault

A multi-stage pipeline:

~~~bash
producer | transform | consumer
~~~

is an illustrative diagram, not built-in commands. Stages can **overlap** in execution time, yet:

- **Pipe buffers** have finite capacity.
- A slow consumer can block the producer on writes: **backpressure**.
- Some programs use **block buffering** when stdout goes to a pipe rather than a terminal.
- <code>sort</code> or an aggregation step may have to consume all input before emitting output.
- A program making a remote API call per record is usually waiting on network latency, not Bash computation.

### 13.1. Distinguish Throughput from Latency

| Metric | Meaning | What can mislead interpretation |
| --- | --- | --- |
| Throughput | Records/bytes processed per second | Slowest consumer, disk/network |
| Latency | Time from input to corresponding output | Buffering, sorting, batch size |
| CPU usage | Percentage of CPU utilized | I/O waits can leave CPU low despite slow job |
| Peak memory | Maximum RAM used | Bash arrays, buffers/hashtables |
| Process count | Number of spawned processes | External calls per record, excessive parallelism |
| Error rate | Failed records/tasks | Retries, skipped errors, masked status |

Increasing batch size can **boost throughput** while **raising latency** for the first record if the program waits to fill a batch. Adding workers can speed up independent work yet hit rate limits or exhaust RAM when unchecked.

### 13.2. Terminal Output Can Be the Bottleneck

~~~bash
while IFS= read -r line; do
    printf '%s\n' "$line"
done < './huge.log'
~~~

Printing millions of lines to a terminal can spend most of its time in terminal/log rendering. Never compare a script printing to screen against a command redirecting stdout to <code>/dev/null</code>. When benchmarking, keep **the same stdout target** and desired output volume.

## 14. PowerShell: Object Loops and Text Loops Also Have Costs

PowerShell uses an **object** pipeline model, differing from Unix pipelines that mostly pass raw bytes between external tools. That lets you filter on properties without parsing text columns, yet it does not mean every <code>ForEach-Object</code> step is free.

### 14.1. Reading Line by Line with `Get-Content`

~~~powershell
Get-Content -LiteralPath './app.log' |
    ForEach-Object {
        if ($_ -like '*ERROR*') {
            $_
        }
    }
~~~

Here <code>Get-Content</code> emits line strings (per cmdlet semantics), while <code>ForEach-Object</code> runs a script block for each value.

This is easy to customize, yet across millions of lines, constructing and passing **PowerShell objects** and invoking script blocks incurs notable overhead.

For **fixed-string search**, use a suitable cmdlet:

~~~powershell
Select-String -LiteralPath './app.log' -Pattern 'ERROR' -SimpleMatch -CaseSensitive |
    ForEach-Object { $_.Line }
~~~

<code>Select-String</code> returns <code>MatchInfo</code> objects; <code>$_.Line</code> gets the matched line text. Verify case sensitivity, encoding, and newline conventions before claiming identical results to <code>grep</code>. Default encoding can also differ between Windows PowerShell 5.1 and PowerShell 7.

**Key point:** <code>Select-String</code> does not magically optimize every loop problem, yet in many cases it avoids writing a manual per-record matching script block. Measure on real data.

### 14.2. Structured Objects: Do Not Render as Text and Re-Parse

Suppose you are filtering processes by property:

~~~powershell
Get-Process |
    Where-Object { $_.CPU -gt 10 } |
    Select-Object ProcessName, Id, CPU
~~~

Here PowerShell operates on typed object properties (when `CPU` is populated). Avoid:

~~~powershell
# Avoid: creating a text table and re-parsing column offsets.
# Get-Process | Format-Table | Out-String | ...
~~~

Formatted tables are for **human display**, not a standard data protocol. For structured data, keep objects and properties intact until the final CSV/JSON export or logging step.

### 14.3. `Get-Content -Raw` Can Spike RAM Significantly

~~~powershell
$text = Get-Content -LiteralPath './huge.log' -Raw
~~~

<code>-Raw</code> loads all text into **one large string**. If you only filter a few lines from a huge file, this can inflate peak memory unnecessarily.

Comparison:

| Reading method | Behavior | When to consider |
| --- | --- | --- |
| <code>Get-Content file</code> | Usually emits line by line | Streaming logs/text |
| <code>Get-Content file -Raw</code> | One large string | Need whole document for suitable parser/regex |
| <code>Get-Content file -ReadCount N</code> | Batches lines into arrays | Reduce pipeline object overhead when logic supports batches |
| <code>[IO.File]::ReadLines(...)</code> | Lazy .NET line enumerator | When custom control/benchmarking is needed |
| <code>Import-Csv file</code> | Parses CSV into objects | Schema-defined CSV data |
| <code>ConvertFrom-Json</code> | Parses JSON text into objects | Suitable JSON; watch memory size |

Do not assume all reading methods return identical bytes: text cmdlets normally **decode encodings and process line endings**. For binary data, use byte streams/APIs.

## 15. PowerShell `-ReadCount` and Overhead-Reduction Strategies

In PowerShell, <code>Get-Content -ReadCount</code> can reduce per-line pipeline transitions by passing batches of lines at once.

~~~powershell
Get-Content -LiteralPath './app.log' -ReadCount 1000 |
    ForEach-Object {
        foreach ($line in $_) {
            if ($line.Contains('ERROR')) {
                $line
            }
        }
    }
~~~

- <code>-ReadCount 1000</code> requests grouping lines into batches of that size instead of passing one object per line across the pipeline boundary.
- Inside, <code>foreach</code> processes each element of the batch using PowerShell language semantics.
- Data still streams batch by batch without holding the entire file.
- Too large a batch size raises temporary memory usage and **latency** before a batch moves downstream.

Test on the exact **PowerShell version**. Some differences in pipeline array unrolling and <code>-ReadCount</code> depend on cmdlet implementation; verify record counts and returned values, not just elapsed time.

### 15.1. Use `foreach` Statement When a Collection Already Exists

~~~powershell
$items = 1..1000

foreach ($item in $items) {
    $square = $item * $item
}
~~~

When data is already in a small/medium collection, the `foreach` language statement can have lower overhead than pushing each item through a `ForEach-Object` script block. However, **loading an entire huge file into <code>$items</code>** just to use `foreach` causes memory pressure.

Optimization balances *workload*, *data ingestion*, and *data types*—not mechanically replacing every <code>ForEach-Object</code> with <code>foreach</code>.

### 15.2. .NET `ReadLines` When a Streaming Enumerable Is Needed

An option in PowerShell with suitable .NET support:

~~~powershell
$path = (Resolve-Path -LiteralPath './app.log').ProviderPath

foreach ($line in [System.IO.File]::ReadLines($path)) {
    if ($line.Contains('ERROR')) {
        Write-Output $line
    }
}
~~~

<code>ReadLines</code> reads incrementally line by line rather than returning an array of all lines like <code>ReadAllLines</code>. Still:

- Default encoding and decoding rules must match the file.
- Each <code>Write-Output</code> still traverses the PowerShell output pipeline.
- Very long lines or result-retaining logic can still use RAM.
- Calling .NET APIs directly trims cmdlet layers while raising testing/maintenance requirements.

When files require special encodings, use the runtime's matching overload or a dedicated parser. Never declare `ReadLines` fastest without measuring.

## 16. PowerShell `-Parallel`: Parallelization Can Increase Overhead

PowerShell 7 includes:

~~~powershell
1..8 | ForEach-Object -Parallel {
    Start-Sleep -Milliseconds 200
    "Processed $_"
} -ThrottleLimit 4
~~~

This processes multiple **items** in parallel runspaces within the throttle limit. However:

- Windows PowerShell 5.1 lacks <code>ForEach-Object -Parallel</code> as in PowerShell 7.
- Creating/managing runspaces has overhead; tiny per-item tasks can run **slower** than sequential loops.
- Output order is not guaranteed to match input order.
- Shared data, mutable state, and file writes must be synchronized.
- Too many concurrent jobs can spike RAM, disk contention, or hit service rate limits.
- Per-item exceptions/errors must be aggregated cleanly, not just inspecting the final item.

**Do not use <code>-Parallel</code> just to compare a short string on each log line**. That calls for a single-pass filter like <code>Select-String</code> or a specialized tool.

Parallelization pays off when each item is an **independent, sufficiently heavy task** such as inspecting large files, processing images, or calling a service able to handle the chosen concurrency.

### 16.1. Ordinary PowerShell Cmdlet Pipelines Are Not Automatically Multi-Threaded

~~~powershell
1..5 |
    ForEach-Object { $_ * 2 } |
    Where-Object { $_ -gt 5 }
~~~

This is an object pipeline. Although items can stream one by one between stages, it **does not automatically spawn parallel workers** across CPU cores. Do not apply Bash's "each pipe runs an independent external process" mental model directly to PowerShell cmdlets.

## 17. Fair and Reproducible Performance Measurement

Only change code with evidence. A good benchmark measures **identical output, identical input, and identical conditions**.

### 17.1. Creating Controlled Test Data

On Unix with <code>awk</code> and <code>mktemp</code>:

~~~bash
bench_dir=$(mktemp -d) || exit 1
bench_file="$bench_dir/sample.log"

awk 'BEGIN {
    for (i = 1; i <= 100000; i++) {
        if (i % 10 == 0)
            printf "ERROR item=%d\n", i
        else
            printf "INFO item=%d\n", i
    }
}' > "$bench_file"

wc -l < "$bench_file"
~~~

The data has **100,000 lines**, where every tenth line starts with `ERROR`. The file is created in an isolated temp directory without overwriting real logs.

**Note:** this is short ASCII data, not representative of every Unicode/CSV log or long record. The purpose is a reproducible test, not universal performance claims.

### 17.2. Comparing a Builtin Bash Loop Against `grep`

~~~bash
time (
    count=0
    while IFS= read -r line; do
        if [[ $line == *ERROR* ]]; then
            count=$((count + 1))
        fi
    done < "$bench_file"
    printf '%s\n' "$count"
)
~~~

~~~bash
time grep -cF 'ERROR' "$bench_file"
~~~

Both aim to count **lines containing ERROR**, expected to be 10,000. Differences to note:

- Bash case-sensitive patterns and <code>grep -F</code> are normally case-sensitive; use consistent locale and data for fair comparison.
- In the generated sample, the final line has a newline; if real files lack trailing newlines, update the loop to preserve the final record.
- Run both commands in the same environment on the same file, not one over network storage and the other on warm cache.
- Repeat several times and observe **variance**, rather than over-interpreting a single run.

### 17.3. Benchmarking the Anti-Pattern on a Small Subset to Illustrate Per-Process Overhead

With a **smaller subset**, e.g. a few hundred lines, you can compare spawning `grep` per iteration:

~~~bash
head -n 300 "$bench_file" |
    while IFS= read -r line; do
        printf '%s\n' "$line" | grep -qF 'ERROR'
    done
~~~

This example is **for observing cost**, not a recommended solution. It launches hundreds of tiny <code>grep</code> processes, and the final loop status does not tell you how many lines matched.

Do not run this pattern on millions of lines just to prove a design spawns too many processes.

### 17.4. PowerShell `Measure-Command`

~~~powershell
Measure-Command {
    $matches = @(
        Get-Content -LiteralPath './app.log' |
            Where-Object { $_ -like '*ERROR*' }
    )
    $count = $matches.Count
}
~~~

This statement **collects all matches into an array**, measuring retention cost too, not only streaming filter time. To compare alternatives fairly, ensure **identical effects**:

~~~powershell
Measure-Command {
    $matches = @(
        Select-String -LiteralPath './app.log' -SimpleMatch -CaseSensitive -Pattern 'ERROR'
    )
    $count = $matches.Count
}
~~~

Both examples count matching items, yet comparisons still depend on encoding, case rules, and format. To evaluate RAM, separately measure **peak working set** or inspect system monitors; <code>Measure-Command</code> reports elapsed time only.

### 17.5. Common Benchmarking Mistakes

- Comparing a command writing to a file against one discarding stdout.
- Comparing regex against fixed-string matching while ignoring semantic differences.
- Timing inside a terminal printing millions of lines and blaming the parser.
- Running once without accounting for I/O cache, antivirus, or OS scheduling.
- Ignoring data-generation, startup, or cleanup time when real workflows pay those costs.
- Comparing time alone while forgetting to verify record count, checksum, and order.
- Increasing workers without measuring memory, rate limits, and error rates.

**Right sequence:** create test data → define expected result → measure baseline → change one factor → re-measure → verify correctness and exit codes.

## 18. Do Not Let Optimization Mask Pipeline Errors

A Bash pipeline checking only the final stage's exit status by default can **ignore errors in earlier stages**.

~~~bash
false | true
printf 'Default pipeline status: %s\n' "$?"
~~~

Usually this prints 0. When processing millions of records, a producer failing midway can leave the consumer with **incomplete data** while still succeeding and writing a seemingly valid output file.

### 18.1. `pipefail` Exposes Earlier-Stage Errors

~~~bash
(
    set -o pipefail

    false | true
    rc=$?
    printf 'With pipefail: %s\n' "$rc"
)
~~~

With <code>pipefail</code>, status is the rightmost non-zero stage's exit code, or 0 if all stages succeed.

To inspect each stage's status:

~~~bash
false | true
codes=("${PIPESTATUS[@]}")

printf 'Producer=%s Consumer=%s\n' "${codes[0]}" "${codes[1]}"
~~~

**Copy <code>PIPESTATUS</code> immediately after the pipeline.** Any intervening <code>printf</code> or shell command overwrites it.

### 18.2. `set -e` Is Not a Complete Diagnostic Tool

<code>set -e</code> has exceptions in <code>if</code>, conditional lists, pipelines, and many other contexts. For explicit error handling:

~~~bash
(
    set -o pipefail

    if grep -F 'ERROR' './app.log' | sort > './errors.txt'; then
        printf 'Pipeline completed\n'
    else
        rc=$?
        printf 'Pipeline returned %s\n' "$rc" >&2
    fi
)
~~~

**Note:** <code>grep</code> normally returns 1 when no lines match; if your policy says "no ERROR lines is healthy", the script must distinguish that from a file read error. Also note <code>errors.txt</code> can be left partially written if the pipeline fails; for critical outputs, write to a controlled temp file and publish only after validation.

### 18.3. `SIGPIPE` When a Consumer Stops Early

~~~bash
(
    set -o pipefail
    yes | head -n 3
    rc=$?
    printf 'Status=%s\n' "$rc"
)
~~~

Once <code>head</code> reads enough data and closes the pipe, the producer can hit **SIGPIPE** and return a non-zero code. This can be intentional early termination; do not silence all error codes just to avoid it. Understand the pipeline's data-consumption protocol and business policy.

Do not run `yes` standalone, as it generates infinite output.

### 18.4. Batching and Parallelism Require Explicit Error Policies

When <code>xargs</code>, worker pools, or PowerShell <code>-Parallel</code> execute multiple tasks:

- One task may fail while others succeed.
- Outputs from workers can arrive out of order.
- Some programs stop on the first failing item; others continue.
- Results can be **partial success**.

Decide whether partial success is acceptable, how to retry idempotently, and how to aggregate exit codes. Never treat the mere existence of an output file as proof that every task succeeded.

## 19. Decision Workflow: Shell Loop, Native Tool, or Dedicated Program?

Answer these questions in order before optimizing:

~~~mermaid
flowchart TD
    A["Need to process large dataset"] --> B{"Is framing/schema clear?"}
    B -->|No| C["Define encoding, record boundaries, parser"]
    B -->|Yes| D{"Is operation simple filter/transform?"}
    C --> D
    D -->|Yes| E["Use grep, awk, sed, suitable parser/CLI"]
    D -->|No| F{"Is each item independent and heavy enough?"}
    F -->|Yes| G["Batch, xargs/worker pool, bounded concurrency"]
    F -->|No| H["Streaming loop or structured language"]
    E --> I["Benchmark + verify data/exit status"]
    G --> I
    H --> I
    I --> J{"Accurate, fast, and stable?"}
    J -->|Not yet| K["Analyze bottlenecks, algorithm, I/O, memory"]
    K --> D
    J -->|Yes| L["Deploy to CI with monitoring and error contracts"]
~~~

### 19.1. When Is a Shell Loop Still a Good Choice?

A Bash/PowerShell loop can be appropriate when:

- Orchestrating **dozens or hundreds of tasks** rather than millions of records.
- Each step runs a sequence of distinct operations needing status checks between steps.
- Logic centers on **conditional decisions, paths, environment, retries, and logging**, not byte-by-byte number crunching.
- Each record performs relatively heavy work so shell overhead is negligible compared to total work.
- Simple streaming logic is needed with no ready-made native tool/parser, and measurements show it is already fast enough.
- Clarity and maintainability matter more than an insignificant micro-optimization.

Good fit example:

~~~bash
for environment in dev staging production; do
    printf 'Checking config for %s\n' "$environment"
    # Perform an orchestration task with status verification.
done
~~~

There are three environments to orchestrate; "optimizing" by building a custom executable to loop three times adds little value.

### 19.2. When Should You Switch to a Specialized Tool?

If a script runs millions of iterations of:

- String or regex matching.
- Field splitting, grouped sums/stats, line transformations.
- Parsing structured JSON/CSV/XML.
- Finding intersections of two large datasets.
- Format conversion, compression, decompression, or sorting.

consider using a tool optimized for that task, a streaming parser, or a data-processing language with proper data types and structures.

**A native process is not always faster:** launching a new process per element can be slower than a Bash builtin loop; the win comes when one process handles **the entire stream or batch** efficiently.

### 19.3. When Do You Need Another Architecture Instead of a Single-Host Script?

When data outgrows one machine, you may need:

- **Partitioned/chunked** processing with result verification.
- Job queues with retries and idempotency.
- High-throughput streaming engines.
- Databases/SQL engines for joins, grouping, and indexing instead of rescanning text files.
- Distributed orchestration when one host's CPU, RAM, or disk no longer suffices.

Do not turn a shell script into a makeshift distributed orchestrator by adding piles of <code>&amp;</code> without timeouts, monitoring, cancellation, and error aggregation.

## 20. Practice Exercises with Guided Answers

### Exercise 1. Counting ERROR Lines Two Ways

Suppose <code>app.log</code> has many lines. Compare:

~~~bash
count=0
while IFS= read -r line || [[ -n $line ]]; do
    [[ $line == *ERROR* ]] && count=$((count + 1))
done < './app.log'
printf '%s\n' "$count"
~~~

with:

~~~bash
grep -cF 'ERROR' './app.log'
~~~

**Prompt:** which approach to counting matching lines is likely faster on large files? When can their results differ?

**Guided answer:** a single `grep` pass usually lowers interpreter overhead. Ensure matching case sensitivity/locale and byte handling, including binary data or long lines; `grep` also returns exit code 1 on zero matches even while printing `0`.

### Exercise 2. Why Is One Million `grep` Calls a Poor Design?

~~~bash
while IFS= read -r line; do
    printf '%s\n' "$line" | grep -qF 'ERROR'
done < './huge.log'
~~~

**Question:** if the file has one million lines, roughly how many `grep` calls can occur? Is a final line without LF processed?

**Answer:** roughly **one million `grep` invocations**; this bare <code>read</code> pattern can also drop a final line lacking LF. Using a single `grep` or an appropriate builtin loop is clearer and has far less overhead.

### Exercise 3. `mapfile` and Tens of Gigabytes

~~~bash
mapfile -t records < './huge.log'
~~~

**Question:** why can this spike RAM usage? Can every log line always fit in memory?

**Answer:** every line is stored as a Bash array element with per-element overhead; record count and line length both increase RAM. Streaming or native tools are better when random access to all records is unnecessary.

### Exercise 4. Distinguishing Subshells from File-Reading Loops

~~~bash
count=0
printf 'a\nb\n' | while IFS= read -r line; do
    count=$((count + 1))
done
printf '%s\n' "$count"
~~~

**Question:** why might <code>count</code> stay 0? How do you avoid relying on <code>lastpipe</code> settings?

**Answer:** the <code>while</code> stage in a normal Bash pipeline runs in a subshell; mutations inside do not propagate back to the parent shell. Read from a file with redirection or have the pipeline emit a result on stdout and capture it per contract.

### Exercise 5. Filenames Containing Newlines

A Unix filename contains a newline. Why can:

~~~bash
find ./data -type f | while IFS= read -r name; do
    printf '%s\n' "$name"
done
~~~

fail? Propose an approach that preserves record boundaries.

**Answer:** the newline inside the filename is mistaken for a record separator. Use <code>find -print0</code> paired with <code>read -r -d ''</code>, or <code>find -exec</code> so filenames are never parsed as text lines.

### Exercise 6. Batching Is Not Just Speed

~~~bash
find ./data -type f -name '*.txt' -exec my_tool {} +
~~~

**Question:** what conditions must be verified before changing <code>-exec my_tool {} \;</code> to the <code>+</code> form?

**Answer:** <code>my_tool</code> must accept multiple file arguments, produce equivalent output semantics, report per-file errors adequately, have no order dependency, and not overwrite shared outputs unexpectedly. If the program accepts only one file at a time, you cannot switch solely for speed.

### Exercise 7. PowerShell `-Raw` vs. `-ReadCount`

~~~powershell
$all = Get-Content -LiteralPath './huge.log' -Raw
~~~

and:

~~~powershell
Get-Content -LiteralPath './huge.log' -ReadCount 500 |
    ForEach-Object {
        foreach ($line in $_) {
            if ($line.Contains('ERROR')) { $line }
        }
    }
~~~

**Question:** which risks holding the whole file in RAM? Which emits data in batches? Is 500 automatically optimal for every workload?

**Answer:** <code>-Raw</code> creates one huge string. <code>-ReadCount 500</code> processes in batches and can reduce overhead when logic fits; batch size must be measured to balance latency vs. memory.

### Exercise 8. Is PowerShell `-Parallel` Always Better?

~~~powershell
1..10000 | ForEach-Object -Parallel {
    $_ * 2
} -ThrottleLimit 8
~~~

**Question:** why can this be slower than the sequential version? Does output preserve order?

**Answer:** each multiplication is tiny, so runspace/scheduling overhead can exceed processing work. Output order across workers is not guaranteed; use sequential loops or specialized/vectorized operations where fitting.

### Exercise 9. Masked Producer Errors

~~~bash
false | true
echo "$?"
~~~

**Question:** why is status typically 0? What is needed to observe the first stage's code?

**Answer:** by default pipeline status is the last stage; save <code>PIPESTATUS</code> immediately after the pipeline, or enable <code>set -o pipefail</code> in a controlled scope.

### Exercise 10. Choosing a Data-Processing Approach

Given four tasks:

| Task | Preferred direction |
| --- | --- |
| Filter a fixed string across millions of lines | <code>grep -F</code> or a single-pass dedicated filter |
| Read JSON with objects spanning multiple lines | JSON parser, not splitting on newlines |
| Run an independent check tool on 100 large files | Bounded batch/parallel if tool and resources suit |
| Load three small config files before starting a job | Sequential shell loop with clear status/logging |

**Explanation:** choices depend on data structure, per-record cost, independence, resources, and output contract—not merely line count in a file.

## 21. Practical Example: Processing Large Logs and Publishing Output Safely

Suppose the requirement is to **count log lines starting with <code>ERROR</code>**, emit a report, and never publish a half-written result on error.

Illustrative Bash script:

~~~bash
#!/usr/bin/env bash

input='./app.log'
out_dir='./reports'
final="$out_dir/error-count.txt"

if [[ ! -r $input ]]; then
    printf 'Cannot read input: %s\n' "$input" >&2
    exit 2
fi

mkdir -p -- "$out_dir" || exit 2

temp=$(mktemp "$out_dir/.error-count.XXXXXX") || exit 2
trap 'rm -f -- "$temp"' EXIT

if awk '
    /^ERROR([[:space:]]|$)/ { total++ }
    END { printf "ERROR_LINES=%d\n", total }
' "$input" > "$temp"; then
    if mv -- "$temp" "$final"; then
        trap - EXIT
        printf 'Report ready: %s\n' "$final"
        exit 0
    else
        rc=$?
        printf 'Cannot publish report: %s\n' "$rc" >&2
        exit "$rc"
    fi
else
    rc=$?
    printf 'Cannot analyze log: %s\n' "$rc" >&2
    exit "$rc"
fi
~~~

Notable details:

1. <code>awk</code> **processes the whole stream**; Bash does not spawn a process per line.
2. Input and paths are quoted, and <code>--</code> is used where supported so filenames cannot be treated as options.
3. The temp file is created inside the same output directory so the subsequent rename aligns with **same-filesystem rename** semantics.
4. The script publishes the report only after <code>awk</code> succeeds. If <code>awk</code> fails reading, the temp output is removed by the trap.
5. Files with zero ERROR lines still emit <code>ERROR_LINES=0</code>: a **valid business result**, not confused with `grep`'s "no match" exit code.
6. Exit codes for read, directory creation, or report publishing errors are propagated to the caller.
7. The script logs status to stdout/stderr per a simple contract; if stdout must carry only machine-readable output, route progress logs to stderr.

**Deployment conditions:** the example targets Bash and matching Unix utilities; it creates the <code>reports</code> directory and may **replace an existing report file**. Run only in a test directory or authorized environment. For high durability requirements (crash consistency, `fsync`, concurrent writers), add explicit locking and write synchronization; a single <code>mv</code> alone does not solve all of those.

### 21.1. When the Primary Input Is Structured Data

If logs are JSON/NDJSON, do not use regex <code>^ERROR</code>. Push filtering into a schema-aware JSON parser, or write a streaming program producing an exact report. **Data correctness first, optimization second.**

### 21.2. Compact PowerShell Version

When you only need to count lines containing a fixed string and the text file is straightforward:

~~~powershell
$inputPath = (Resolve-Path -LiteralPath './app.log').ProviderPath
$count = [long]0

foreach ($line in [System.IO.File]::ReadLines($inputPath)) {
    if ($line.Contains('ERROR')) {
        $count++
    }
}

[pscustomobject]@{
    Path = $inputPath
    MatchedLines = $count
}
~~~

This example **avoids spawning a process per line** and avoids retaining all lines in an array. The resulting object can be consumed further in PowerShell or serialized to CSV/JSON. Text decoding follows the runtime's applied encoding, and <code>Contains</code> is case-sensitive; if the file uses another format or encoding, choose an appropriate parser/encoding.

## 22. Checklist for Processing Large Data in the Shell

- **Identify exact record structure:** LF lines, NUL filenames, CSV, JSON/NDJSON, or binary?
- **Reduce per-record cost:** avoid launching separate executables and pipelines per iteration when a stream tool exists.
- **Pick the algorithm before micro-tuning:** avoid scanning file B per line of file A when set/join methods work.
- **Prefer streaming when full data is unneeded:** do not reach for <code>mapfile</code>, <code>Get-Content -Raw</code>, or giant arrays out of habit.
- **Keep memory bounds explicit:** account for huge single lines, large hash tables, `sort` buffers, and parsers.
- **Preserve data boundaries:** use <code>IFS= read -r</code>, handle final lines lacking LF, <code>find -print0</code>/<code>xargs -0</code>, quoting.
- **Never parse complex formats with ad-hoc splitting:** CSV/JSON require schema-aware parsers.
- **Batch when tools accept multiple inputs:** do not silently change a one-item-at-a-time contract if side effects differ.
- **Parallelize only when beneficial and controlled:** cap workers, watch CPU/I/O/RAM, output ordering, rate limits, and per-task errors.
- **Never turn data into code:** avoid <code>eval</code>, <code>Invoke-Expression</code>, and interpolated command strings from input.
- **Read exit statuses properly:** Bash <code>$?</code>, <code>PIPESTATUS</code>/<code>pipefail</code>; PowerShell native <code>$LASTEXITCODE</code>.
- **Separate stdout and stderr:** keep diagnostic logs from corrupting JSON/CSV or binary pipelines.
- **Compare identical outputs:** measure time, memory, throughput, latency, and **correctness** on the same input.
- **Test edge cases:** empty file, no matches, missing final newline, Unicode, paths with newlines, read errors, `SIGPIPE`.
- **Define output publishing:** never mistake a partially written file for a finished report.
- **Test on the exact target environment:** Bash and PowerShell have different pipeline models; PowerShell versions and encodings can also differ.

---

**Key takeaway:** Shell loops are great for **orchestrating tasks and applying conditional decisions**, yet for large datasets, per-record execution overhead—especially **spawning an external process per iteration**—can become a severe bottleneck. Do not solve it by loading everything into RAM or spawning unbounded parallel jobs. Start from **format and algorithm**, pick native stream filters/parsers or batching when appropriate, preserve streaming and data boundaries, and verify exit codes and output integrity. In PowerShell, object pipelines and parallel runspaces carry different costs from Bash, so always measure before optimizing.
