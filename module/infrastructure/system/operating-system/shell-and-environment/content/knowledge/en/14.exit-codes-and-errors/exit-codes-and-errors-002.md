# Distinguishing Data on stderr from Failure Status

## 1. Does a Program Writing to stderr Necessarily Fail?

No. This is one of the most common misconceptions when writing shell scripts and automation pipelines.

Try these two commands in **Bash**:

~~~bash
bash -c 'printf "Canh bao: dung cau hinh mac dinh\n" >&2; exit 0'
printf 'Ma thoat cua lenh tren: %s\n' "$?"

bash -c 'exit 7'
printf 'Ma thoat cua lenh tren: %s\n' "$?"
~~~

The first command **writes a message to stderr yet returns exit code 0**; the second command **prints nothing yet returns exit code 7**. Thus:

- **Stderr** is a data/diagnostic channel.
- **Exit code** is the termination status value.
- The two signals are related in many tools, but **you cannot infer one solely from the other**.

This lesson belongs to the **Exit Codes and Errors** chapter of module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, where you learn to master shells, paths, quoting, environment variables, I/O streams, pipelines, exit codes, and the differences between Bash and PowerShell. Understanding these two signals helps scripts classify warnings vs. business errors, log cleanly, return accurate statuses to CI, and avoid falsely concluding that "red lines mean broken" or "no visible errors mean success."

After this lesson, you can:

1. Distinguish stdout, stderr, and exit status at the process level.
2. Explain why a program may write to stderr when succeeding or stay silent when failing.
3. Redirect, capture, and inspect all three signals without breaking data boundaries.
4. Understand special Bash pipeline cases, <code>PIPESTATUS</code>, and <code>pipefail</code>.
5. Distinguish <code>$?</code>/<code>$LASTEXITCODE</code>, native stderr, and the PowerShell error stream.
6. Write Bash/PowerShell wrappers that return reliable results and self-test with targeted test cases.

## 2. Three Distinct Signals of a Command

On common operating systems, processes work with standard file descriptors/streams:

| Signal | Common Unix Identifier | Role | Is It a "Failure"? |
| --- | --- | --- | --- |
| **stdin** | File descriptor 0 | Input data source | No |
| **stdout** | File descriptor 1 | Standard output | No |
| **stderr** | File descriptor 2 | Diagnostic, error, warning, or progress output | **Not necessarily** |
| **Exit status** | Process termination value | Reports outcome per program contract | **Must be read and interpreted separately** |

~~~mermaid
flowchart LR
    I["stdin / fd 0"] --> P["Running program"]
    P --> O["stdout / fd 1: data"]
    P --> E["stderr / fd 2: diagnostics"]
    P --> S["Exit status: code on exit"]
    O --> D["File / pipeline / terminal"]
    E --> L["Terminal / error log"]
    S --> C["Shell / caller / CI"]
~~~

**Do not confuse** a byte stream written while a program runs with a status value received when the program terminates.

A process can emit many kilobytes to stderr while still exiting with status 0. Conversely, a program can finish with code 1, 2, or 7 without writing a single byte to stderr.

### 2.1. Stderr Is "Diagnostics," Not an Absolute Classifier

Valid reasons a program writes to stderr yet succeeds:

- **Warning** messages about deprecated features.
- Progress messages while downloading data, extracting, building, or converting formats.
- Version, debug, or verbose log info per the program's own conventions.
- A failure in an optional item from which the program can recover, while the result policy remains success.
- The tool chooses stderr to keep **stdout clean for machine parsing**.

Conversely, a non-zero exit code with empty stderr can occur because the program:

- Follows a contract where "code 1 = no results found."
- Reports status via exit code without a message.
- Failed before printing a message.
- Redirected stderr to another file or <code>/dev/null</code>.
- Was stopped by an OS signal or externally terminated, depending on the platform and program.

### 2.2. A Truth Table to Avoid Jumping to Conclusions

| Data on stderr? | Exit code | Reasonable Interpretation |
| --- | --- | --- |
| No | 0 | Usually success per the program's contract |
| Yes | 0 | Success **with diagnostic/warning messages**, or tool uses a different convention |
| No | Non-zero | Failure or special contract status, even without visible messages |
| Yes | Non-zero | Diagnostics plus non-zero status; check the **meaning of the code** |

This table does not decide whether the **business task** succeeded. For example, a search command returning 1 when no results are found may be a valid answer to a query, yet a failure if the pipeline requires at least one result.

## 3. Exit Code Is a Contract, Not a Measurement of stderr

By common convention in Unix and many CLI applications:

- Code **0** indicates success.
- A **non-zero** code indicates lack of success or a state requiring handling.
- The **specific meaning** of codes 1, 2, 3… is defined by each program.

For example, an application might classify:

| Hypothetical Code | Application-Defined Meaning |
| --- | --- |
| 0 | Task succeeded |
| 1 | Data not found |
| 2 | Invalid input data |
| 3 | Unable to connect to service |

This is only a **contract example**, not a universal code table for all programs.

In Bash, process exit codes are typically observed in the 0–255 range; the shell has conversion rules when a program terminates via a signal. For signals on Unix, Bash typically reports values greater than 128, though you should not assume a fixed value without knowing the platform and shell representation.

In PowerShell, a native process can return its own exit code, typically checked via <code>$LASTEXITCODE</code>. When an exit code protocol exists for CI, follow the application contract instead of grepping text for "ERROR."

## 4. Bash: Demonstrating All Four Independent Cases

The self-contained example below needs no extra files or tools outside Bash. Run in Bash; single quotes keep the child Bash snippet from being interpolated by the parent Bash.

~~~bash
printf 'Case A: khong stderr, exit=0\n'
bash -c 'exit 0'
printf 'status=%s\n\n' "$?"

printf 'Case B: co stderr, exit=0\n'
bash -c 'printf "warning only\n" >&2; exit 0'
printf 'status=%s\n\n' "$?"

printf 'Case C: khong stderr, exit=9\n'
bash -c 'exit 9'
printf 'status=%s\n\n' "$?"

printf 'Case D: co stderr, exit=9\n'
bash -c 'printf "fatal problem\n" >&2; exit 9'
printf 'status=%s\n' "$?"
~~~

The status results are **0, 0, 9, 9** in order; stderr output appears only in cases B and D. Regardless of how the terminal colors the lines, color does not define exit status.

### 4.1. Why Shouldn't You "grep ERROR in stderr" to Decide Success?

A script like the following can be wrong:

~~~bash
# Pattern to avoid:
# some_tool 2> errors.log
# if [[ -s errors.log ]]; then
#   printf 'Failed\n'
# fi
~~~

Because a non-empty stderr file might only contain progress or warning messages. Conversely, an error that occurs without printing a message would slip right past.

A better approach is to **capture the status separately**, keep stderr as diagnostic context, and apply the specific business policy:

~~~bash
if some_tool --input './data.txt' 2> './tool.stderr.log'; then
    printf 'Tool returned success\n'
else
    rc=$?
    printf 'Tool exited with code %s\n' "$rc" >&2
fi
~~~

<code>some_tool</code> is an illustrative program name. Actual execution requires the program and file to exist and the log directory to be writable.

## 5. Redirection in Bash: Separating Channels Before Evaluating

Redirection operators in Bash operate on file descriptors. They **do not change the meaning of the exit code** just because you changed where data is written.

| Syntax | Typical Effect |
| --- | --- |
| <code>cmd > output.txt</code> | Write stdout to file (create/overwrite) |
| <code>cmd 2> error.txt</code> | Write stderr to file |
| <code>cmd >> output.txt</code> | Append stdout |
| <code>cmd 2>> error.txt</code> | Append stderr |
| <code>cmd > output.txt 2> error.txt</code> | Write the two channels to two files |
| <code>cmd > combined.txt 2>&1</code> | Write stdout to file, then point stderr to the same current target |
| <code>cmd 2>/dev/null</code> | Discard stderr data on Unix; does **not** clear error status |
| <code>cmd 2>&1 | consumer</code> | Merge cmd's stderr into stdout and pass both into the pipe |

Experimental example with log files in the current directory:

~~~bash
bash -c '
    printf "RESULT=42\n"
    printf "warning: fallback used\n" >&2
    exit 0
' > './stdout.log' 2> './stderr.log'

rc=$?
printf 'Exit code=%s\n' "$rc"
printf 'Stdout:\n'
cat -- './stdout.log'
printf 'Stderr:\n'
cat -- './stderr.log'
~~~

Result: <code>stdout.log</code> contains <code>RESULT=42</code>, <code>stderr.log</code> contains the warning line, and <code>rc</code> is 0. This example overwrites both files; run it in a scratch directory to avoid colliding with files you need to keep.

### 5.1. Redirection Order Matters

These two Bash commands are **not equivalent**:

~~~bash
bash -c 'printf "OUT\n"; printf "ERR\n" >&2' > './all.log' 2>&1
bash -c 'printf "OUT\n"; printf "ERR\n" >&2' 2>&1 > './only-stdout.log'
~~~

In the first command, Bash points stdout to <code>all.log</code>, then points stderr to the **current target** of stdout: both channels go into the file.

In the second command, Bash points stderr to the **original stdout** (usually the terminal), and only then redirects stdout to the file. Thus stderr can still appear on the terminal while the file receives only stdout.

This ordering relates to how Bash **duplicates file descriptors**, not to which exit code the program returns.

### 5.2. Redirection Can Fail Before the Command Runs

A notable detail: if the shell cannot open the redirection target—for instance, the output path does not exist or lacks write permission—the command may never be launched. The shell itself may print an error to stderr and return a non-zero status.

Therefore, when diagnosing, also distinguish **program errors** from **shell errors while setting up streams**. Quoting paths and checking permissions/target directories are part of the workflow.

### 5.3. Do Not Mask Errors by Discarding stderr

~~~bash
bash -c 'exit 7' 2>/dev/null
rc=$?
printf 'Still failed: %s\n' "$rc"
~~~

On Unix, this command prints no diagnostics, yet <code>rc</code> is still 7. Cutting off stderr only changes **observability**, not the task result.

Discarding stderr altogether may be suitable in well-defined cases, but in production consider keeping diagnostics in logs with clear security and retention policies.

## 6. Pipelines: stdout Travels Through the Pipe, stderr Usually Travels Separately

In Bash:

~~~bash
producer | consumer
~~~

Fundamentally, the shell connects **producer's stdout** to **consumer's stdin**. Producer's stderr usually **does not enter the pipe automatically**, continuing instead to the shell's stderr target unless redirected.

Example:

~~~bash
bash -c '
    printf "DATA\n"
    printf "WARNING\n" >&2
' | wc -l
~~~

<code>wc -l</code> counts lines in stdout, so it typically prints **1**. The <code>WARNING</code> line appears separately on the terminal because it is on stderr.

When you genuinely want to merge both channels as input data:

~~~bash
bash -c '
    printf "DATA\n"
    printf "WARNING\n" >&2
' 2>&1 | wc -l
~~~

Now <code>wc -l</code> typically counts **2** lines.

**Data warning:** after merging stdout/stderr, the consumer can no longer distinguish which bytes are business data and which are diagnostics unless the protocol carries labels. With CSV, JSON, or binary streams, this can corrupt the output.

### 6.1. Bash's `|&` Operator

In Bash, the syntax:

~~~bash
producer |& consumer
~~~

is shorthand equivalent to connecting both **stdout and stderr** of the producer to the pipe using an appropriate <code>2>&1</code> mechanism. However, watch the order of individual redirections, which can alter which channel reaches the consumer.

Do not use <code>|&</code> merely to detect failure. It alters the **data stream**, not the policy for checking exit statuses.

### 6.2. Mixing Two Channels Does Not Guarantee Message Ordering

If stdout is buffered while stderr is flushed early, merging both into a single file/pipe can cause stderr to appear before stdout even if the source code wrote to stdout first.

Do not treat **appearance order on a terminal or log** as definitive proof of event order when the two channels are written and buffered independently. When accurate auditing is needed, attach timestamps, sequence IDs, or use a centralized logger with a clear contract.

## 7. Bash: Capture Exit Status Immediately After the Command

The special variable <code>$?</code> holds the status of the **most recently completed** command or pipeline in Bash. It is updated as the shell executes subsequent commands.

~~~bash
bash -c 'exit 17'
rc=$?
printf 'Ma thoat: %s\n' "$rc"
~~~

The result is 17.

**Common mistake:**

~~~bash
bash -c 'exit 17'
printf 'Dang kiem tra...\n'
printf 'Status muon: %s\n' "$?"
~~~

The last line usually prints 0 because it reads the status of the preceding <code>printf</code>, no longer the status of the child Bash that returned 17.

### 7.1. Using `if` to Check Success and Keep the Error Code

~~~bash
if bash -c 'exit 8'; then
    printf 'Success\n'
else
    rc=$?
    printf 'Failed with %s\n' "$rc" >&2
fi
~~~

In the <code>else</code> branch, <code>$?</code> reflects the status of the failed condition as long as no other command has modified it.

### 7.2. Avoid Capturing Error Codes After the `!` Operator

The <code>!</code> syntax inverts the logical status of a pipeline. Thus:

~~~bash
if ! bash -c 'exit 8'; then
    printf 'Not successful\n'
    # $? here is the inverted status, not 8.
fi
~~~

When you want the program's **original code**, use <code>if command; then ... else rc=$?; ... fi</code> or save <code>rc</code> directly before performing the logical negation.

### 7.3. `exit` and `return`

- <code>exit N</code> instructs the shell/script or applicable process to terminate with status N.
- <code>return N</code> is used inside functions or certain sourced-code contexts to return a status to the caller.
- A Bash function typically returns the status of its last command if there is no explicit <code>return</code>.

~~~bash
check_item() {
    if [[ -z $1 ]]; then
        printf 'Missing item\n' >&2
        return 2
    fi

    printf 'Accepted: %s\n' "$1"
    return 0
}

if check_item 'demo'; then
    printf 'OK\n'
else
    rc=$?
    printf 'Reject: %s\n' "$rc" >&2
fi
~~~

A function can write to stderr and return 0, or write to stderr and return an error code, depending on the contract. In the example, the <code>Missing item</code> message accompanies status 2 because the author **deliberately chose it**, not because writing to stderr caused Bash to change the status automatically.

## 8. Code 1 Does Not Always Mean "System Broken"

Many tools distinguish **no results** from **technical errors**.

Common Unix <code>grep</code> example:

| Exit status | Common Meaning |
| --- | --- |
| 0 | At least one matching line |
| 1 | No matching lines |
| 2 or higher depending on implementation | Read, syntax, or processing error |

~~~bash
if grep -qF -- 'ERROR' './app.log'; then
    printf 'Tim thay ERROR\n'
else
    rc=$?
    if [[ $rc -eq 1 ]]; then
        printf 'Khong co dong ERROR\n'
    else
        printf 'grep loi: %s\n' "$rc" >&2
        exit "$rc"
    fi
fi
~~~

This command assumes <code>app.log</code> exists and the grep utility supports <code>-q</code>, <code>-F</code>, and <code>--</code>. For other programs, consult their own exit code contracts.

**Key takeaway:** if your task is "check whether there are errors in the log," `grep` returning 1 can mean "no errors were logged," a **desirable** outcome. If your task is "must find at least one result," code 1 may mean the job failed to meet the requirement.

Another tool like <code>diff</code> typically has conventions for "files identical," "files differ," and "error encountered" using distinct codes. Do not interpret every non-zero code with the same blanket phrase.

## 9. Bash Pipelines Can Mask Upstream Stage Errors

In default Bash, the exit status of a pipeline is usually the **exit code of the last stage** when <code>pipefail</code> is not enabled.

~~~bash
false | true
printf 'Pipeline status mac dinh: %s\n' "$?"
~~~

The normal result is 0 because the final stage <code>true</code> succeeded. The first stage <code>false</code> failed, yet the pipeline still reports 0.

### 9.1. Inspecting Each Stage with `PIPESTATUS`

Bash has a special array <code>PIPESTATUS</code> holding the stage statuses of the most recent foreground pipeline:

~~~bash
false | true
codes=("${PIPESTATUS[@]}")

printf 'Stage 1: %s\n' "${codes[0]}"
printf 'Stage 2: %s\n' "${codes[1]}"
~~~

The typical results are 1 and 0.

**Copy <code>PIPESTATUS</code> immediately** after the pipeline; if you run <code>echo</code>, <code>printf</code>, or another assignment before saving, the status array will change.

### 9.2. Enabling `pipefail` to Pick Up Failing Stages

~~~bash
(
    set -o pipefail

    false | true
    rc=$?

    printf 'Pipefail status: %s\n' "$rc"
)
~~~

With <code>pipefail</code>, the pipeline returns the **non-zero code of the rightmost failing stage**; if all stages return 0, the pipeline returns 0. In the example above, the status is 1.

With multiple errors:

~~~bash
(
    set -o pipefail
    bash -c 'exit 3' | bash -c 'exit 5' | true
    rc=$?
    printf 'Pipefail status: %s\n' "$rc"
)
~~~

The typical result is 5, **not** the sum 8 and not by default the first error.

### 9.3. `SIGPIPE`: Non-Zero Exit Codes Can Stem from Early Consumer Termination

~~~bash
(
    set -o pipefail
    yes | head -n 3
    rc=$?
    printf 'Pipeline status: %s\n' "$rc"
)
~~~

On Unix systems with <code>yes</code> and <code>head</code>, <code>head</code> only needs three lines and then stops reading. The producer <code>yes</code> may receive SIGPIPE when writing to a pipe with no remaining reader. Bash typically represents SIGPIPE as status 141 in appropriate situations, and <code>pipefail</code> can make the whole pipeline return non-zero even though all three lines were printed properly.

Do not run <code>yes</code> alone to test because it continuously generates output. The **business conclusion** is up to you: early termination may be acceptable, but a producer's non-zero code still needs to be recognized rather than blindly ignored.

## 10. `set -e` Does Not Replace Checking Individual Statuses

In Bash, <code>set -e</code> (*errexit*) can cause the shell to exit upon encountering an error status in certain contexts. However, there are **many syntactic exceptions**, especially with <code>if</code> conditions, loops, <code>&amp;&amp;</code>/<code>||</code> lists, and pipeline stages.

~~~bash
(
    set -e

    false | true
    printf 'Dong nay thuong van duoc chay\n'
)
~~~

When <code>pipefail</code> is not enabled, the pipeline here has an overall status of 0, so <code>set -e</code> does not treat it as a failure.

~~~bash
(
    set -e
    set -o pipefail

    false | true
    printf 'Dong nay thuong khong duoc chay\n'
)
~~~

When <code>pipefail</code> is enabled, the pipeline returns a non-zero status and the subshell usually exits before printing the next line.

**Limitation:** even when using both <code>set -e</code> and <code>pipefail</code>, an expression inside an <code>if</code> condition or conditional list can be handled differently by Bash than a standalone command. Therefore, use **explicit status checks** for critical operations.

~~~bash
(
    set -o pipefail

    if false | true; then
        printf 'Pipeline success\n'
    else
        rc=$?
        printf 'Pipeline failure: %s\n' "$rc" >&2
    fi
)
~~~

Here the script intentionally handles both branches rather than relying on the shell terminating on its own.

### 10.1. `&&`, `||`, and `;` Determine When Commands Run

~~~bash
false && printf 'Khong duoc in\n'
false || printf 'Nhanh du phong\n'
false; printf 'Van chay sau dau cham phay\n'
~~~

- <code>A && B</code>: B runs only if A returns 0.
- <code>A || B</code>: B runs only if A returns non-zero.
- <code>A ; B</code>: B runs after A regardless of A's status, unless the shell has exited.

These operators depend on **exit status**, not on whether A wrote to stderr.

If a command writes a warning to stderr yet returns 0, the branch after <code>&amp;&amp;</code> still runs. If a command is silent and returns 1, the branch after <code>||</code> can run.

## 11. Command Substitution Can Mask Inner Command Errors

In Bash, <code>$(...)</code> replaces the construct with the **stdout** of the inner command (and strips trailing newlines). However, the status of the command substitution and the status of the **enclosing command** do not always match.

Example:

~~~bash
result=$(bash -c 'exit 6')
rc=$?
printf 'Assignment status: %s\n' "$rc"
~~~

When a simple assignment contains only a command substitution like this, the status is typically that substitution's status: 6.

Compare:

~~~bash
printf 'Value=<%s>\n' "$(bash -c 'exit 6')"
rc=$?
printf 'Printf status: %s\n' "$rc"
~~~

Here <code>printf</code> typically returns 0 even though the child Bash inside the substitution returned 6. The status of the **enclosing command** can mask the inner failure.

### 11.1. Check Directly at the Right Level

~~~bash
if result=$(some_tool --version); then
    printf 'Received: %s\n' "$result"
else
    rc=$?
    printf 'some_tool failed: %s\n' "$rc" >&2
fi
~~~

<code>some_tool</code> is only an illustrative name. The goal is to check the **call producing the data**, not accidentally check only the <code>printf</code> statement used to display it.

Also, command substitution is not an interface for passing **binary data containing NUL** or a lossless way to preserve every trailing newline. If handling raw bytes or needing exact logs, use files or pipes with a clear protocol.

## 12. Log Design: Data and Diagnostics Should Have Separate Contracts

A useful pattern in automation is keeping:

- **stdout:** data that other programs or parsers need to consume.
- **stderr:** messages intended for operators/logs.
- **exit code:** outcome that the caller/CI uses to choose the next step.

Example of a hypothetical CLI:

~~~text
stdout: {"records": 124, "status": "ok"}
stderr: warning: cache was stale; refreshed successfully
exit:   0
~~~

A job that only needs to know whether the operation succeeded should rely on the **exit code**. A job requiring stricter quality guarantees (such as "no warnings allowed") can apply an additional policy **on defined warning categories**, rather than a crude rule that "any byte on stderr is an error."

### 12.1. Saving Both Streams and the Exit Code Together

~~~bash
bash -c '
    printf "RESULT=ok\n"
    printf "warning: cache refreshed\n" >&2
    exit 0
' > './result.txt' 2> './diagnostics.txt'

rc=$?
printf 'Status=%s\n' "$rc"
~~~

The files are overwritten; run in a test directory. For real programs, also record timestamps, tool versions, and log paths for traceability.

If you need to keep output files stable, account for the case where a program writes **partial output** and then returns non-zero. Redirecting stdout to a file does not automatically guarantee complete output. A reliable design writes to a job-managed temporary file, validates the data, and publishes the output only when both the status and content checks pass.

### 12.2. Using `tee` to Observe Data Without Losing Status

~~~bash
(
    set -o pipefail
    bash -c 'printf "DATA\n"; exit 4' | tee './data.log'
    rc=$?
    printf 'Pipeline exit=%s\n' "$rc"
)
~~~

In regular Bash, <code>tee</code> can write data to both the terminal and a file, yet it may return 0 even though the upstream stage returned 4. <code>pipefail</code> helps avoid masking the producer's error.

If you want **each individual code**:

~~~bash
bash -c 'exit 4' | tee './data.log'
codes=("${PIPESTATUS[@]}")

printf 'Producer=%s; tee=%s\n' "${codes[0]}" "${codes[1]}"
~~~

Do not insert print/log commands between the pipeline and the operation saving <code>PIPESTATUS</code>.

### 12.3. Prevent Sensitive Data from Being Copied into Logs

Stderr can contain internal paths, command arguments, tokens in URLs, or sensitive diagnostics emitted by the program. When storing or forwarding logs to centralized systems, apply sensitive-data redaction, access controls, and appropriate retention periods.

Wanting to keep messages for diagnostics does not mean it is always acceptable to print all inputs or credentials verbatim.

## 13. PowerShell: How Native Command stderr Differs from Error Stream and Exit Code

PowerShell has **multiple information streams** and a cmdlet error model while still being able to call **native programs**. This is where it is easy to confuse a red message, an **error record**, and the exit code of an external process.

### 13.1. Native Executables: Read `$LASTEXITCODE`

If PowerShell 7 (<code>pwsh</code>) is installed on the machine, run:

~~~powershell
pwsh -NoProfile -Command '[Console]::Error.WriteLine("warning only"); exit 0'
$exitCode = $LASTEXITCODE
Write-Output "Exit code with stderr: $exitCode"

pwsh -NoProfile -Command 'exit 9'
$exitCode = $LASTEXITCODE
Write-Output "Exit code without stderr: $exitCode"
~~~

The first command produces **stderr yet returns 0**. The second returns **9 without requesting any message**.

On Windows systems that only have Windows PowerShell 5.1, the appropriate <code>powershell.exe</code> binary can be used as a child shell, though you must verify the version and quoting rules of the host in use. Do not assume every environment has <code>pwsh</code> installed or that executable paths are always identical.

<code>$LASTEXITCODE</code> is primarily used to check the exit code of a **native process or PowerShell script invoked via applicable forms**. After calling a native command, **save this value immediately** before another native command changes it.

### 13.2. `$?` Is a Boolean, Not a Native Code

PowerShell also has the automatic variable <code>$?</code>. It indicates the success status of the most recent PowerShell operation per shell semantics and typically holds only **True/False**.

Example:

~~~powershell
pwsh -NoProfile -Command 'exit 7'

$lastSucceeded = $?
$numericCode = $LASTEXITCODE

Write-Output "Numeric exit code: $numericCode"
Write-Output "PowerShell success indicator: $lastSucceeded"
~~~

A code of 7 cannot be fully represented by a Boolean alone; use <code>$LASTEXITCODE</code> if the job needs to distinguish different error codes.

**Version/context note:** interactions among <code>$?</code>, subexpressions, the error stream, and native processes have changed across PowerShell versions. Do not rely on Windows PowerShell 5.1 assumptions for every PowerShell 7 release; test in the exact host being run.

### 13.3. Cmdlet `Write-Warning` Is Not the Same as Native stderr

PowerShell has commands that produce messages on distinct logical streams:

~~~powershell
Write-Warning 'Canh bao: su dung cache cu'
Write-Output 'RESULT=ok'
~~~

<code>Write-Warning</code> uses PowerShell's **warning stream**, not a native command writing to file descriptor 2. A cmdlet can emit a warning without being considered failed.

With <code>Write-Error</code>:

~~~powershell
Write-Error 'Khong xu ly duoc mot item'
$success = $?
Write-Output "Recent command succeeded: $success"
~~~

Under typical configuration, <code>Write-Error</code> emits a **non-terminating error**: writing an error record without forcing the entire script to stop immediately. The operation's <code>$?</code> status can reflect the error, but **<code>$LASTEXITCODE</code> is not a cmdlet's error code**.

When you want a PowerShell error handled by <code>try/catch</code>, understand the difference between **terminating** and **non-terminating errors**:

~~~powershell
try {
    Get-Content -LiteralPath './missing-file.txt' -ErrorAction Stop
}
catch {
    Write-Output "Bat duoc loi: $($_.Exception.Message)"
}
~~~

This example assumes the file truly does not exist. The <code>-ErrorAction Stop</code> parameter tells the cmdlet to turn applicable errors into terminating errors so <code>catch</code> can handle them.

Do not assume that <code>-ErrorAction Stop</code> always converts **every non-zero exit code of every native program** into an exception across all PowerShell versions. Distinguish the PowerShell cmdlet error model from native process outcomes.

## 14. PowerShell Streams and Where Native stderr Sits

Modern PowerShell has common logical streams:

| PowerShell Stream | Stream Number | Example Sources |
| --- | --- | --- |
| Success/output | 1 | <code>Write-Output</code>, objects from cmdlets |
| Error | 2 | <code>Write-Error</code>, error records |
| Warning | 3 | <code>Write-Warning</code> |
| Verbose | 4 | <code>Write-Verbose</code> when enabled |
| Debug | 5 | <code>Write-Debug</code> when enabled |
| Information | 6 | <code>Write-Information</code> |

These streams are **not six POSIX file descriptors** and are not identical to a native program's stdout/stderr. PowerShell manages logical streams, objects, and its own error policies.

Stream redirection example in PowerShell:

~~~powershell
Write-Warning 'Warning stream' 3> './warning.log'
Write-Error 'Error stream' 2> './error.log'
~~~

This snippet overwrites files in the test directory. Unlike pure Bash, data on the PowerShell error stream can be **error records** formatted as text when redirected; do not treat it as always being raw original stderr bytes from a native process.

### 14.1. Native stderr Passing Through PowerShell

When PowerShell invokes a native process, it can capture and process data from that process's stderr. Representation, formatting, and redirection behavior have changed across PowerShell versions, especially when redirecting or piping.

Therefore:

- **Bytes on native stderr** do not prove a non-zero exit code.
- **A PowerShell error record** does not prove a script-terminating error.
- **Red text in the terminal** does not tell you which code the program returned.
- For scripts requiring exact byte/log behavior, verify redirection behavior on the **target PowerShell version**.

When checking native commands, keep the **specific exit code** and stderr separate. If exact byte preservation is required, avoid assuming every version of PowerShell redirection preserves every byte verbatim.

### 14.2. Native Error Handling Option in Newer Versions

Some modern PowerShell versions support the <code>$PSNativeCommandUseErrorActionPreference</code> variable to allow native commands with non-zero exit codes to participate in PowerShell's error handling according to configured policy.

Support check example:

~~~powershell
$variable = Get-Variable PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue

if ($null -ne $variable) {
    Write-Output "Native error preference supported: $($variable.Value)"
}
else {
    Write-Output 'Khong gia dinh co tuy chon native error preference.'
}
~~~

When the appropriate option is enabled, PowerShell can generate an error record for a **non-zero native exit code**; whether execution continues or stops still depends on the error preference. This is an **addition to exit status handling**, not a rule that "non-empty stderr = failure."

Do not change global preferences in a shared script without knowing the impact on callers and other commands. If you must change configuration within a scope, document the version requirement and restore state upon exit.

## 15. A Bash Wrapper That Checks Results Instead of Guessing from stderr

The following function runs a program passed via arguments, preserves boundaries with <code>"$@"</code>, and checks the exit code. It does not discard stderr, yet **does not treat all stderr output as an error**:

~~~bash
run_checked() {
    local label=$1
    shift

    if "$@"; then
        printf 'OK: %s\n' "$label" >&2
        return 0
    else
        local rc=$?
        printf 'FAILED: %s (exit %s)\n' "$label" "$rc" >&2
        return "$rc"
    fi
}

run_checked 'example success with warning' \
    bash -c 'printf "warning: fallback\n" >&2; exit 0'

run_checked 'example silent failure' \
    bash -c 'exit 7'
~~~

Behavior:

- The first call writes a warning, yet the function returns 0.
- The second call prints no diagnostics from the child program itself, yet the function writes <code>FAILED</code> and returns 7.
- The program's arguments are forwarded intact via <code>"$@"</code>.

The example function requires at least a label and a program after <code>shift</code>; in a shared library, add argument-count validation and an error-code contract. When used under <code>set -e</code>, calling the function inside a condition or at top level can affect when the script exits; the wrapper should have its status handled explicitly by the caller.

### 15.1. When a Tool Has a Valid "No Data" Code

A specialized wrapper can accept **code 1 from grep** as a normal business state, while still reporting an error when grep returns a code indicating a technical failure:

~~~bash
check_for_marker() {
    local file=$1

    if grep -qF -- 'READY' "$file"; then
        printf 'READY found\n'
        return 0
    else
        local rc=$?
        if [[ $rc -eq 1 ]]; then
            printf 'READY not found\n'
            return 0
        fi

        printf 'grep failed with exit %s\n' "$rc" >&2
        return "$rc"
    fi
}
~~~

Turning code 1 into 0 here is an **explicitly documented business decision**. Do not convert every non-zero code into 0 generically, because doing so would hide file read errors or permission errors.

## 16. A PowerShell Wrapper for Native Executables

A simple PowerShell function can accept a program path and an argument array:

~~~powershell
function Invoke-NativeChecked {
    param(
        [Parameter(Mandatory = $true)]
        [string]$FilePath,

        [string[]]$ArgumentList = @()
    )

    & $FilePath @ArgumentList
    $exitCode = $LASTEXITCODE

    if ($exitCode -ne 0) {
        throw "Native command failed: exit code $exitCode"
    }
}
~~~

Illustrative call:

~~~powershell
Invoke-NativeChecked -FilePath 'git' -ArgumentList @('--version')
~~~

This only runs when Git is installed and on PATH. If you want to treat "no results" as success, write a dedicated policy or pass an allowed-codes list per the **target application's own contract**, rather than a blanket rule for all programs.

**Wrapper limitation:** if the program does not exist or cannot be launched, PowerShell may report an error right at the invocation step, and <code>$LASTEXITCODE</code> may not represent launch failures in the expected way. In production, verify executable lookup/existence, control the error behavior of the PowerShell version, and handle launch errors separately. Using an array also does not eliminate every difference in native argument passing between Windows PowerShell 5.1 and PowerShell 7.3+.

### 16.1. Native Succeeding While Emitting Warnings

If <code>pwsh</code> is available:

~~~powershell
pwsh -NoProfile -Command '[Console]::Error.WriteLine("warning: old cache"); exit 0'
$exitCode = $LASTEXITCODE

if ($exitCode -eq 0) {
    Write-Output 'Native command completed successfully.'
}
~~~

Here there is a **warning on stderr, yet the native code is 0**, so a wrapper following standard contracts still considers the command successful. If a project wants warnings to fail a build, explicitly define which warning types are disallowed and apply custom check logic.

## 17. Diagnostics: When Faced with "Command Printed Errors but Status Is 0"

Analyze the layers one by one:

1. **Source of stderr data:** from a native executable, from the shell, from a PowerShell cmdlet, or from a wrapper?
2. **Which exit code is being read?** Bash's <code>$?</code>, <code>PIPESTATUS</code>, PowerShell's <code>$LASTEXITCODE</code>, or the code of a subsequent print/log command?
3. **Is there a pipeline?** The status might be the final stage's code instead of an earlier failing stage.
4. **Is there command substitution?** A succeeding outer command can mask a substitution failure.
5. **Is there another shell layer?** <code>bash -c</code>, <code>pwsh -Command</code>, or a CMD wrapper may decide its own returned code.
6. **Is there redirection or `tee`?** You might be looking at another stage's log or merged stdout/stderr.
7. **Is the message just a warning?** Read the tool's contract instead of just grepping for "ERROR."
8. **Is there a special status code?** For example, grep returning 1 when no matches exist.
9. **Was there a redirection error or missing permission?** The error may originate from the shell before the program runs.
10. **Should warnings count as business errors?** If so, write a policy based on warning type or inspect specific output.

| Symptom | Common Possibility | Check Immediately |
| --- | --- | --- |
| Stderr has warning lines yet job returns 0 | Program succeeded and emitted diagnostics | Print/save exit code immediately after the command |
| No stderr visible yet job returns non-zero | Program failed silently, stderr was redirected, or special code | Check stderr in a separate file and exit code contract |
| Pipeline has early stage failure yet returns 0 | Bash defaults to the last stage's code | Save <code>PIPESTATUS</code>, enable <code>pipefail</code> if appropriate |
| <code>yes &#124; head</code> returns non-zero with pipefail | Producer got SIGPIPE due to consumer stopping early | Consider the early-stop intent and per-stage codes |
| Status after failing command suddenly becomes 0 | Another command overwrote <code>$?</code> | Save status immediately after the call |
| PowerShell error record appears, script keeps running | Non-terminating error | Check <code>-ErrorAction</code>, <code>$ErrorActionPreference</code> |
| PowerShell native command writes stderr yet code is 0 | Stderr does not automatically imply failure | Check <code>$LASTEXITCODE</code> |
| Log has output yet output file is corrupt | Program may have written partial output then failed | Check status, validate output, publish file only after completion |

## 18. Practice Exercises and Guided Answers

### Exercise 1. Four Combinations of stderr and Exit Code

Run in Bash:

~~~bash
for mode in A B C D; do
    case "$mode" in
        A) bash -c 'exit 0' ;;
        B) bash -c 'printf "warning\n" >&2; exit 0' ;;
        C) bash -c 'exit 5' ;;
        D) bash -c 'printf "fatal\n" >&2; exit 5' ;;
    esac
    rc=$?
    printf 'Mode=%s, exit=%s\n' "$mode" "$rc"
done
~~~

**Question:** Which mode has stderr yet succeeds? Which mode fails without stderr?

**Answer:** B has stderr and code 0; C has no stderr yet code 5. A and D are silent success and failure with diagnostics, respectively.

### Exercise 2. Reading the Two Streams Separately

~~~bash
bash -c 'printf "DATA\n"; printf "WARN\n" >&2; exit 0' \
    > './out.txt' 2> './err.txt'
rc=$?

printf 'Exit: %s\n' "$rc"
cat -- './out.txt'
cat -- './err.txt'
~~~

**Question:** Which file contains <code>DATA</code>, and which contains <code>WARN</code>? Does non-empty <code>err.txt</code> mean <code>rc</code> is non-zero?

**Answer:** <code>out.txt</code> contains DATA and <code>err.txt</code> contains WARN, yet <code>rc</code> is still 0. Use a practice directory because both files are overwritten.

### Exercise 3. Redirection Order

Predict the difference between the two lines:

~~~bash
bash -c 'printf "OUT\n"; printf "ERR\n" >&2' > './combined.txt' 2>&1
bash -c 'printf "OUT\n"; printf "ERR\n" >&2' 2>&1 > './only-out.txt'
~~~

**Answer:** The first line sends both channels to <code>combined.txt</code>; the second usually sends stderr to the original stdout (terminal), while stdout goes to <code>only-out.txt</code>.

### Exercise 4. Pipeline and `pipefail`

~~~bash
(
    false | true
    printf 'Default: %s\n' "$?"

    set -o pipefail
    false | true
    printf 'Pipefail: %s\n' "$?"
)
~~~

**Expected:** 0 then 1 in regular Bash. Explain why there is a difference even though <code>false</code> fails in both runs.

### Exercise 5. Reading `PIPESTATUS` at the Right Time

~~~bash
false | true
codes=("${PIPESTATUS[@]}")

printf 'First=%s Last=%s\n' "${codes[0]}" "${codes[1]}"
~~~

**Expected:** <code>First=1 Last=0</code>. Try intentionally adding <code>printf 'log\n'</code> between the pipeline and the assignment to see why you cannot read the status too late.

### Exercise 6. `grep` No Results vs. File Read Error

On a Unix system with grep:

~~~bash
printf 'INFO\n' | grep -qF 'ERROR'
rc=$?
printf 'No match: exit=%s\n' "$rc"
~~~

**Expected:** <code>rc</code> is typically 1 even without any device error. Explain when this code should be treated as business success and when it should stop the job.

### Exercise 7. PowerShell Native and `$LASTEXITCODE`

If <code>pwsh</code> is available:

~~~powershell
pwsh -NoProfile -Command '[Console]::Error.WriteLine("warning"); exit 0'
$firstCode = $LASTEXITCODE

pwsh -NoProfile -Command 'exit 3'
$secondCode = $LASTEXITCODE

Write-Output "First=$firstCode Second=$secondCode"
~~~

**Expected:** <code>First=0 Second=3</code>. State why inspecting stderr or Boolean <code>$?</code> does not replace saving the specific numeric code.

### Exercise 8. Designing a CI Policy

A tool returns the following results:

| Case | Stderr | Exit |
| --- | --- | --- |
| Document generated with font warning | <code>warning: fallback font</code> | 0 |
| Document could not be generated | Empty | 5 |
| Data check found no records | Empty | 1 |
| Document generated completely | Empty | 0 |

**Task:** Determine how CI should evaluate each case when the requirement is "generate document successfully, font warnings are allowed; failing to generate file must fail." For the "no records found" case, what needs to be asked/defined?

**Guided Answer:** Font warning with exit 0 is allowed; exit 5 must report failure; exit 0 with no stderr is success. Code 1 must be interpreted per the **data check step's contract**: is finding no records allowed, or does it violate an output condition?

## 19. Practical Checklist Before Concluding "The Command Failed"

1. **Are you looking at stdout or stderr data?** Do not infer from terminal colors.
2. **Did you read the exit code right after the command?** In Bash save <code>$?</code>; in PowerShell native calls save <code>$LASTEXITCODE</code>.
3. **What does a non-zero code mean for that specific tool?** Check the contract; do not apply one generic code table to all tools.
4. **Is it running through a pipeline?** Check the code of the necessary stage, not just the last stage.
5. **Is `pipefail` enabled appropriately?** Also consider `SIGPIPE` or early-stopping consumers.
6. **Is `set -e` in use?** Remember the syntactic exceptions; critical logic should be checked explicitly.
7. **Is there command substitution?** Check whether the status is masked by an enclosing command.
8. **Is there redirection or `tee`?** Check which stream is being saved and whether data is being mixed.
9. **Are warnings permitted?** Define a separate policy if the business requires escalating warnings to errors.
10. **Could an output file be partially written?** Validate results and avoid publishing incomplete data.
11. **Are you in Bash or PowerShell?** PowerShell's error stream, warning stream, <code>$?</code>, and <code>$LASTEXITCODE</code> do not have the same semantics as Bash.
12. **Have you tested boundary cases?** Non-empty stderr + exit 0; empty stderr + non-zero exit; no results; early pipeline stage failure; redirection failure; pipe reader stopping early.

---

**Remember:** **Stderr shows what the program wrote to its diagnostic channel; exit status shows what code the program exited with. The two signals are mechanically independent.** When Bash combines commands or pipelines, you must also understand <code>$?</code>, <code>PIPESTATUS</code>, and <code>pipefail</code> to avoid masking errors. In PowerShell, distinguish native stderr from PowerShell error/warning streams, and use <code>$LASTEXITCODE</code> when you need a specific native code. Reliable automation requires **capturing the data stream, diagnostic stream, and status separately**, then applying a clearly defined business policy.
