# Concurrency Between Pipeline Stages

## 1. Must a Pipeline Finish One Command Before Starting the Next?

Look at the Bash command:

~~~bash
printf 'alpha\nbeta\ngamma\n' | grep 'a' | sort
~~~

The <code>|</code> symbol connects the **stdout of the left stage** to the **stdin of the right stage**. Bash does not have to wait for <code>printf</code> to finish before starting <code>grep</code>, nor wait for <code>grep</code> to end before launching <code>sort</code>. Stages of a pipeline can **coexist and perform overlapping work over time**, within the limits of the shell and operating system mechanisms.

This differs from a command sequence separated by semicolons or newlines:

~~~bash
first_command
second_command
third_command
~~~

Commands in that sequence execute sequentially along the shell's control flow, whereas a pipeline connects stages through data streams.

This lesson belongs to the **Pipelines and Command Chaining** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. Understanding concurrency between stages helps you write Bash and PowerShell scripts that read/write streams properly, save memory when processing data, control processes, exit codes, `PATH`, and quoting, and diagnose pipelines that are slow, hung, or report false success.

After this lesson, you will be able to:

- Explain the meaning of **concurrency**, **parallelism**, **streaming**, and **backpressure** in a pipeline.
- Describe how Bash stages are launched and exchange data via OS pipes.
- Prove experimentally that producer and consumer can work at the same time.
- Distinguish a **running stage** from a **stage that has produced output**; recognize commands that buffer.
- Understand what happens when a downstream stage reads slowly or exits early.
- Check per-stage errors using <code>PIPESTATUS</code> and <code>pipefail</code>.
- Distinguish pipelines from <code>;</code>, <code>&amp;&amp;</code>, <code>||</code>, and background execution via <code>&amp;</code>.
- Compare Bash process pipelines with PowerShell object pipelines, avoiding equating streaming with multi-threaded parallel execution.

## 2. Three Concepts to Keep Separate

### 2.1. Concurrent: tasks can make interleaved progress

**Concurrency** means two or more tasks have overlapping active lifetimes. The operating system may schedule each process turn-by-turn on a single CPU; stages do not strictly have to execute on the CPU at the exact same instant.

In Bash, when stages are external programs, the shell typically creates and connects multiple processes. They can alternate reading, processing, and writing data rather than strictly following "wait for previous stage to complete before starting".

### 2.2. Parallel: genuinely executing simultaneously on compute resources

**Parallelism** occurs when multiple tasks truly execute at the exact same instant, such as across different CPU cores. A multi-process pipeline **has the potential** to utilize multiple cores if stages are compute-heavy and the machine has sufficient resources, yet the <code>|</code> syntax does not guarantee speedup or guarantee all stages consume CPU simultaneously.

A stage might be waiting for input, waiting for space in the pipe, waiting for disk I/O, or paused by the scheduler. Thus, concurrent does not mean all stages are actively busy every millisecond.

### 2.3. Streaming: downstream can process data incrementally

**Streaming** is transferring data gradually rather than always buffering the entire dataset before passing it on. A line-reading command can process the first line as soon as it arrives.

However, **not every stage emits output immediately**. For example, <code>sort</code> normally needs to read the entire input to determine final ordering, so it may only emit results upon receiving EOF.

| Concept | Core question | What not to infer |
| --- | --- | --- |
| Concurrency | Can stages have overlapping execution lifetimes? | Does not guarantee every stage uses CPU simultaneously |
| Parallelism | Are tasks actually executing in parallel on compute resources? | Cannot be inferred from a pipe symbol alone |
| Streaming | Can downstream consume data before upstream terminates? | Does not guarantee every command outputs line-by-line |
| Buffering | Is data temporarily held in a pipe/library/program? | Not all written data is forwarded immediately |
| Backpressure | Can a slow stage make an earlier stage wait? | Cannot assume producer speed dictates total pipeline speed |

## 3. Data and Timing Model of a Pipeline

Consider the Bash pipeline:

~~~bash
generate_data | transform_data | save_data
~~~

These are illustrative command names, not built-in utilities. Model:

~~~mermaid
flowchart LR
    A["Stage 1: generate data"] -->|"stdout → pipe A"| B["Stage 2: transform"]
    B -->|"stdout → pipe B"| C["Stage 3: consume"]
    X["external stdin"] -.-> A
    C --> Y["final pipeline stdout"]
~~~

Each stage receives its stream from a different source:

- The first stage receives stdin provided by the shell or via redirection.
- Middle stages typically receive stdin from the previous stage's stdout.
- The final stage emits stdout per invocation rules, usually to the terminal or a redirected file.
- Stderr of stages is **not automatically put into the stdout pipe**; it usually goes to the parent process's stderr unless explicitly redirected.

A timeline might look like:

~~~text
Time ---->

Producer:  [make A][wait][make B][make C][exit]
Pipe:           A         B      C   EOF
Consumer:       [proc A][proc B][proc C][exit]
               ^ Activity of two stages overlaps
~~~

This diagram shows one possible schedule, not a strict guarantee of exact message ordering across all machines.

### 3.1. Data ordering in a pipe

A pipe is an ordered byte stream. If **one producer** writes A then B sequentially to the same pipe without error, the consumer reads bytes in the order written. However:

- One <code>write()</code> boundary does not necessarily match one <code>read()</code> boundary.
- Output may be split into blocks rather than always arriving line by line.
- If multiple processes write to the same pipe simultaneously, interleaving between producers depends on scheduling and atomic write limits.

Therefore, scripts using line-based <code>read</code> must ensure proper newlines or handle a final line without a trailing newline.

## 4. How Does Bash Launch Stages?

For typical Bash pipelines on Unix systems, the shell sets up the pipes, launches the stages, and waits for the pipeline to complete when running in the foreground.

Example:

~~~bash
printf 'one\ntwo\n' | grep 'o' | wc -l
~~~

While the pipeline is active, <code>grep</code> may be waiting for data or processing while <code>printf</code> is still active. <code>wc</code> can read data from <code>grep</code> before all processes finish, though it generally needs EOF to print the total count.

Bash runs each pipeline stage in an appropriate execution environment, usually a **child process or subshell**. Even with builtins or functions, a pipeline stage typically runs in an isolated environment, so internal variable changes do not propagate back to the parent shell. The <code>lastpipe</code> exception is covered separately in Section 11.

### 4.1. Observing stage PIDs with BASHPID

In Bash, the special variable <code>BASHPID</code> reports the PID of the Bash instance executing the current context:

~~~bash
producer() {
  printf 'Producer BASHPID=%s\n' "$BASHPID" >&2
  printf 'alpha\nbeta\n'
}

consumer() {
  printf 'Consumer BASHPID=%s\n' "$BASHPID" >&2
  while IFS= read -r line; do
    printf 'Got: %s\n' "$line"
  done
}

producer | consumer
~~~

The PID messages are written to stderr so they do not become input data for the consumer. In typical Bash, you will see different PIDs for the two stages. **Message order on stderr is not guaranteed** because the two stages are scheduled independently.

Do not use <code>$$</code> to infer the PID of every Bash subshell: in Bash, <code>$$</code> usually keeps the root shell's PID inside subshell contexts, whereas <code>BASHPID</code> reflects the current Bash process ID. This distinction is useful when investigating concurrency.

### 4.2. The shell waits when the pipeline is in the foreground

~~~bash
printf 'done\n' | cat
printf 'Pipeline finished\n'
~~~

Under normal Bash control flow, the second statement begins after the foreground pipeline finishes. Inside a pipeline, stages can run with overlapping lifetimes; **between two separate foreground pipelines**, the shell still executes sequentially unless told to run in the background.

Do not infer that simply using a pipe makes the entire script asynchronous.

## 5. Experiment: Proving Two Stages Overlap

The following example uses only Bash, <code>printf</code>, <code>sleep</code>, and <code>read</code>; it neither creates nor deletes files. Each stage both works and sleeps for one second.

~~~bash
(
  SECONDS=0

  producer() {
    printf 'A\n'
    sleep 1
    printf 'B\n'
    sleep 1
  }

  consumer() {
    while IFS= read -r line; do
      printf 'Received %s at ~%s sec\n' "$line" "$SECONDS"
      sleep 1
    done
  }

  producer | consumer
  printf 'Total time ~%s sec\n' "$SECONDS"
)
~~~

When run in an uncrowded environment, the output may look like:

~~~text
Received A at ~0 sec
Received B at ~1 sec
Total time ~2 sec
~~~

Why? The producer sends A then sleeps one second, while the consumer can process A and also sleep one second. Around the first second, the producer sends B, and the consumer begins processing B. Total time is roughly **two seconds** instead of summing all four waits to four seconds.

These numbers are illustrative. <code>SECONDS</code> has one-second resolution, and startup overhead plus scheduling may shift the result. If you ran the producer completely first (around two seconds), then ran the consumer on the collected data (around two seconds), total time would be near four seconds.

### 5.1. What proves concurrency?

- Line A is received by the consumer **before** the producer finishes all its work.
- Stage waiting/processing periods overlap.
- Total time is typically less than the sum of two strictly sequential jobs.

The experiment does not prove the two stages used **two CPU cores**; the <code>sleep</code> commands mostly make processes wait. It proves that the data stream flows before the producer terminates.

## 6. Pipes Are Finite Buffers: Concurrent Does Not Mean Wait-Free

An OS pipe has a finite buffer capacity, not infinite storage. The producer writes data into the pipe; the consumer reads that data.

~~~mermaid
flowchart LR
    P["Fast producer writes"] --> K["Finite pipe buffer"]
    K --> C["Slow consumer reads"]
    C -.->|"Slow reading fills buffer"| K
    K -.->|"Buffer full → producer may block on write"| P
~~~

Three main cases:

1. **No data yet:** a consumer waiting to read may block until the producer writes more or all writers close.
2. **Space available in pipe:** the producer can write and continue without waiting for the consumer to process every byte.
3. **Pipe full:** a producer doing blocking writes normally waits until the consumer reads some data.

The mechanism where a slow reader slows down the writer is called **backpressure**.

### 6.1. Why is backpressure useful?

If a producer generates 1 GB of data per second while a consumer only processes 10 MB per second, the program cannot treat the pipe as unbounded memory. The finite buffer forces the producer to wait when needed, thereby **bounding the backlog** without storing the whole input.

That is one reason streaming pipelines can process large datasets without loading everything into one program's RAM. Still, individual stages **may accumulate data in their own memory**; a finite pipe does not guarantee every program uses little RAM.

### 6.2. Backpressure can slow a pipeline or make it look hung

If the consumer is slow due to CPU, disk I/O, or another resource, the producer may have to wait to write. That pipeline behavior is not a shell bug.

A riskier case is processes waiting on each other due to a flawed data protocol design. For example, a consumer waits for a newline-terminated line while the producer waits for a reply on another channel without flushing data. To diagnose, check where stages are blocked, whether data was flushed, and when EOF is sent.

## 7. EOF, Closing Pipes, and Early Consumer Termination

A stage reading stdin usually exits when it receives **EOF**: no data remains and all associated write ends are closed. In a simple pipeline, the producer finishing and closing its write end tells the consumer no more bytes will arrive.

Example:

~~~bash
printf 'first\nsecond\n' | cat
~~~

<code>cat</code> reads until EOF and exits. If the producer keeps its write end open indefinitely without sending data, the consumer may keep waiting even after reading some lines earlier.

### 7.1. Consumer stops early: `head` and `SIGPIPE`

~~~bash
yes | head -n 3
~~~

This example runs on Unix systems with <code>yes</code> and <code>head</code>. <code>head</code> needs only three lines and may then close its read end. Producer <code>yes</code> may still try to write more; with no reader left, it typically receives a **SIGPIPE** signal or corresponding write error.

Key distinctions:

- <code>head</code> finishing as intended **does not mean** the producer also exited with code 0.
- On Unix systems, a process killed by SIGPIPE (signal 13) is commonly represented in Bash as status **141 = 128 + 13**, though results can vary by program, platform, and signal handling.
- This can be normal behavior when intentionally limiting data, yet matters if the script enables <code>pipefail</code> and expects the entire pipeline to report success.

Do not run <code>yes</code> standalone for testing as it generates unbounded output; only pair it with a bounding consumer or controlled process cancellation.

### 7.2. Multiple readers/writers or leaked open file descriptors

If another child process accidentally keeps a pipe's write end open, the consumer may not receive EOF when expected. This is a file-descriptor or process-lifecycle design bug, common in systems manually creating pipes or coordinating multiple processes.

With simple shell pipelines, Bash handles most FD wiring and closing. When writing native programs, wrappers, or managing background processes, verify which descriptors are inherited and when they are closed.

## 8. A Running Stage Does Not Mean a Stage Is Emitting Output

### 8.1. Streaming programs

Some programs process data line-by-line or block-by-block and can emit output as soon as partial input arrives. Filters like <code>cat</code> naturally fit simple streaming.

~~~bash
printf 'A\nB\nC\n' | cat
~~~

However, even when program logic processes lines, output seen at the next stage still depends on **stdout library buffering**.

### 8.2. Programs that need the entire input

~~~bash
printf 'C\nA\nB\n' | sort
~~~

<code>sort</code> typically must read the entire dataset or large batches before producing final sorted order. The <code>sort</code> stage may have **launched early**, yet no output appears until it has enough data.

Stages like <code>sort</code>, certain aggregators, compressors, or report generators create "choke points" in a streaming flow. Therefore, check each stage's algorithm rather than just the pipeline syntax.

### 8.3. Library stdout buffering

When stdout goes to a terminal, some programs use **line buffering**; when stdout goes to a pipe or file, they may use **block buffering**. This depends on the runtime and library.

Consequence: the producer has processed many lines, yet the consumer sees nothing because data still sits in the user-space buffer, not yet flushed to the pipe.

Common approaches:

- Use **unbuffered** or **line-buffered** mode when supported by the program.
- Explicitly call flush functions in self-written programs.
- Use runtime flags such as <code>python -u</code> when appropriate.
- On GNU systems, <code>grep --line-buffered</code> is useful in certain pipelines; do not assume every `grep` build has it.
- On systems with GNU <code>stdbuf</code>, buffering can be adjusted for compatible programs; it does not solve all internal buffering schemes.

Do not assume <code>sleep</code> or inserting another pipe fixes buffering. Identify **which stage is holding the data**.

## 9. Pipeline Exit Status: The Final Result May Not Reflect All Errors

Bash defaults to using the **status of the last stage** as the pipeline exit status, unless <code>pipefail</code> or syntax modifiers are in effect.

~~~bash
false | true
printf 'Default pipeline status: %s\n' "$?"
~~~

The result is normally <code>0</code> because <code>true</code> (last stage) succeeds, even though <code>false</code> (first stage) returned non-zero.

**Never equate pipeline status = 0 with every stage succeeding.** In automation, this can let an error during data reading, format conversion, or decompression be hidden by a final stage that writes an empty file and exits 0.

### 9.1. Viewing per-stage status with PIPESTATUS

Bash provides the special array <code>PIPESTATUS</code> holding the exit statuses of the commands in the just-completed foreground pipeline:

~~~bash
false | true
codes=("${PIPESTATUS[@]}")

printf 'Stage 1: %s\n' "${codes[0]}"
printf 'Stage 2: %s\n' "${codes[1]}"
~~~

Expected output:

~~~text
Stage 1: 1
Stage 2: 0
~~~

**Copy <code>PIPESTATUS</code> immediately**, before running another command such as <code>printf</code>, <code>echo</code>, or a separate assignment. Those commands can update the special status array.

<code>PIPESTATUS</code> is a Bash feature, not a standard variable in all POSIX <code>sh</code> shells, nor does it share the same semantics in PowerShell.

### 9.2. Enabling pipefail so upstream failures are not ignored

~~~bash
(
  set -o pipefail

  false | true
  rc=$?

  printf 'Pipeline status with pipefail: %s\n' "$rc"
)
~~~

With <code>pipefail</code> enabled, the pipeline status is the **non-zero code of the rightmost failing stage**, or 0 if all stages return 0.

In the example above, the result is 1. Running inside a subshell isolates the <code>pipefail</code> option so it does not affect the parent Bash session.

With three stages:

~~~bash
(
  set -o pipefail
  bash -c 'exit 3' | bash -c 'exit 4' | true
  rc=$?
  printf 'Exit code: %s\n' "$rc"
)
~~~

The result is typically **4** because that is the non-zero status of the rightmost failing stage. <code>pipefail</code> does not sum error codes or always return the first stage's error code.

### 9.3. SIGPIPE is a situation to interpret by business rules

If intentionally reading only the first few lines of a very long stream:

~~~bash
(
  set -o pipefail
  yes | head -n 3
  rc=$?
  printf 'Pipeline exit: %s\n' "$rc"
)
~~~

The result can be non-zero because the producer hit SIGPIPE once the consumer had enough data. Hence, **enabling `pipefail` exposes errors but requires understanding what each error means**. Do not simply discard every non-zero code; if early termination is intentional, design appropriate status handling and checks.

## 10. `set -e` Is No Substitute for Pipeline Status Checks

In Bash, <code>set -e</code> (*errexit*) has many syntactic exceptions. Its effect is also influenced by <code>if</code>, <code>while</code>, <code>&amp;&amp;</code>/<code>||</code> lists, pipelines, and <code>pipefail</code>.

Example:

~~~bash
(
  set -e
  false | true
  printf 'Still runs if pipeline is considered successful\n'
)
~~~

With default Bash and <code>pipefail</code> off, the pipeline returns 0 from the last stage, so <code>set -e</code> does not treat this pipeline as failed.

Compare:

~~~bash
(
  set -e
  set -o pipefail
  false | true
  printf 'This line usually does not run\n'
)
~~~

Bash in the subshell typically exits when the pipeline is treated as failed. Even so, **do not rely blindly on <code>set -e</code> to implement error handling**, as context-dependent exceptions can surprise you.

If you need to catch and report errors:

~~~bash
(
  set -o pipefail

  if false | true; then
    printf 'Pipeline succeeded\n'
  else
    rc=$?
    printf 'Pipeline failed: %s\n' "$rc" >&2
  fi
)
~~~

Placing the pipeline in an <code>if</code> condition lets you manage both branches clearly. In real pipelines, remember that exit code 1 can mean "no matches found" in utilities like <code>grep</code>, not necessarily a system error.

## 11. Bash Stages Usually Run in Separate Environments: Variables Do Not Propagate Back

A common trap is modifying a variable in the final stage and expecting the parent shell to receive that value:

~~~bash
count=0

printf 'a\nb\n' | while IFS= read -r line; do
  count=$((count + 1))
done

printf 'Count in parent shell: %s\n' "$count"
~~~

In typical Bash, the result is **0**, because the <code>while</code> loop in the pipeline stage runs in a subshell and modifies a copy of the variable.

This is not proof that the last stage ran afterward; it is the result of an **isolated execution environment**.

### 11.1. The `lastpipe` exception

Bash has a <code>lastpipe</code> option. Under suitable conditions, especially when **job control** is disabled, Bash can execute the **last stage** of a pipeline in the current shell environment. Therefore, the counter example can yield a different result if this option is enabled.

Do not rely on <code>lastpipe</code> when writing scripts that must run across multiple machines or shell types, unless you explicitly control and verify the configuration.

### 11.2. Avoiding variable mutation inside pipelines

If the data is already in a file and you want a loop to modify variables in the current shell, redirect stdin instead of putting the loop after a pipe:

~~~bash
count=0

while IFS= read -r line; do
  count=$((count + 1))
done < './input.txt'

printf 'Count: %s\n' "$count"
~~~

The example assumes <code>input.txt</code> exists. When the <code>while</code> loop runs in the current shell, variable changes persist after the loop finishes.

If you need the **final result** of a pipeline stage, it is usually better for the program to emit the result on stdout and assign/read it via a clean data interface rather than relying on global variable side effects.

## 12. How Pipelines Differ from Command Chaining and Backgrounding

Let's examine Bash control-flow syntax:

| Syntax | Primary meaning | Automatically passes previous stdout to next stdin? |
| --- | --- | --- |
| <code>A \| B</code> | Data pipeline; stages may overlap | **Yes** |
| <code>A ; B</code> | Execute A then B, regardless of whether A succeeds or fails | No |
| <code>A &amp;&amp; B</code> | Run B only if A returns success (0) | No |
| <code>A \|\| B</code> | Run B only if A returns failure (non-zero) | No |
| <code>A &amp; B</code> | Launch A in background; shell may proceed to B without waiting for A | No |
| <code>A \| B &amp;</code> | Launch the entire pipeline in background | **Yes**, between A and B |

### 12.1. Semicolons and conditionals are control-flow sequential

~~~bash
printf 'Step 1\n'; printf 'Step 2\n'
~~~

~~~bash
mkdir -p './out' && printf 'Output directory exists\n'
~~~

With <code>&amp;&amp;</code>, the right side runs only if the left side returns 0. This is **conditional command chaining**, distinct from streaming data transfer.

~~~bash
false || printf 'Run fallback branch\n'
~~~

The <code>||</code> form runs the right branch when the left branch fails. Both <code>&amp;&amp;</code> and <code>||</code> in Bash share the same precedence and associate left-to-right; for complex logic, use command grouping or <code>if</code> to express conditions clearly.

### 12.2. Background `&` is not `|`

~~~bash
sleep 2 &
job_pid=$!
printf 'Background job: %s\n' "$job_pid"
wait "$job_pid"
printf 'Background job finished\n'
~~~

With <code>&amp;</code>, Bash typically does not wait for the background task to complete before running the next command. <code>$!</code> holds the PID of the most recent background job per Bash semantics; <code>wait</code> synchronizes with the launched job.

This differs from a foreground pipeline: the downstream stage **reads data** from the upstream stage via a pipe, whereas two arbitrary background and foreground commands have **no automatic data channel** between them.

### 12.3. Combining pipelines with conditionals

~~~bash
(
  set -o pipefail
  printf 'a\nb\n' | grep 'a' && printf 'Continue after success\n'
)
~~~

The right side of <code>&amp;&amp;</code> starts **after the left pipeline finishes successfully under the active status policy**. Inside the pipeline, <code>printf</code> and <code>grep</code> may still run concurrently.

Do not interpret <code>&amp;&amp;</code> as a data pipe or <code>|</code> as a "run only if previous succeeds" conditional.

## 13. Concurrency and Performance: When Does a Pipeline Help?

For large data processing:

~~~bash
find ./logs -type f -name '*.log' | sort | wc -l
~~~

The stages can run concurrently and may avoid an intermediate file storing all filenames. However, this phrasing is **not necessarily optimal** for counting files: <code>sort</code> is unnecessary if only counting, and filenames containing newlines can corrupt the count for unusual names.

This example illustrates that **a pipeline is a data-transport structure**, not a guarantee of an optimal algorithm. For filenames containing newlines, use an appropriate record-delimiting protocol (such as NUL-delimited data when tools support it) rather than assuming one filename equals one line.

When evaluating performance, consider:

- **Throughput:** units of data completed per second.
- **Latency:** time from when the first record is produced to when its result appears.
- **Bottleneck:** the slowest stage can cap total throughput.
- **Buffering:** can cause high latency even when total throughput is acceptable.
- **Memory:** pipes have finite buffers, yet individual programs can still retain lots of data.
- **Scheduling:** multiple active processes do not guarantee linear speedup with stage count.
- **I/O and CPU:** stages may contend for the same disk, network, or CPU, preventing parallel gains.

If the job is running **multiple independent tasks** rather than transforming a single data stream, you may need jobs/background processes, a worker pool, or a parallel execution tool instead of piping unrelated commands together.

## 14. PowerShell: Object Pipelines Do Not Mean Parallel Execution

Bash and PowerShell both use the <code>|</code> symbol, yet they do not share the same data model or execution model.

In PowerShell, pipelines between **cmdlets** usually pass **objects**. Many cmdlets have <code>Begin</code>, <code>Process</code>, and <code>End</code> phases; some process objects incrementally through the pipeline. However, script blocks/cmdlets in a regular pipeline **do not automatically run in parallel across multiple threads or runspaces**.

Example:

~~~powershell
1..3 |
    ForEach-Object {
        Start-Sleep -Milliseconds 400
        "Number $_"
    } |
    ForEach-Object {
        "Received: $_"
    }
~~~

Here data can flow object-by-object across stages; yet having two <code>ForEach-Object</code> stages **does not automatically spawn two concurrent worker threads**. The <code>Process</code> operations of cmdlets in a typical PowerShell pipeline are coordinated by PowerShell's pipeline processor, not "one OS process per cmdlet stage" as imagined from Bash.

### 14.1. Experiment observing object streaming

~~~powershell
$clock = [System.Diagnostics.Stopwatch]::StartNew()

1..3 |
    ForEach-Object {
        Start-Sleep -Milliseconds 400
        $_
    } |
    ForEach-Object {
        "Received $_ at $($clock.ElapsedMilliseconds) ms"
    }

$clock.Stop()
~~~

You can observe timestamps advancing in roughly 400 ms steps under stable conditions. This demonstrates **object-by-object streaming**, not three parallel executions happening at once.

### 14.2. Cmdlets may have to buffer all data

~~~powershell
3, 1, 2 | Sort-Object | ForEach-Object {
    "Received $_"
}
~~~

<code>Sort-Object</code> normally must collect all items before emitting sorted results. Even though the next stage is already in the pipeline, it will not necessarily receive output until the prior stage finishes.

Aggregating, sorting, or formatting cmdlets can also buffer in their own ways. Thus, "data arriving incrementally" depends on the specific cmdlets and native commands placed in the pipeline.

### 14.3. PowerShell calling native programs

If a PowerShell pipeline includes native programs, the OS can run those native processes with overlapping lifetimes. However, how PowerShell passes data between native programs and cmdlets, handles encoding, stdout/stderr, and streams can differ from Bash.

Do not assume a PowerShell pipeline has the exact byte pipes, exit codes, and subprocess behavior for **every** stage like Bash. When exact byte transfer or flush timing is critical, test on the exact PowerShell version, platform, and target tools.

## 15. True Parallel Execution in PowerShell Requires an Explicit Mechanism

Starting in PowerShell 7, <code>ForEach-Object -Parallel</code> allows processing **input items** across parallel runspaces under a concurrency limit.

~~~powershell
1..4 | ForEach-Object -Parallel {
    Start-Sleep -Milliseconds 400
    "Completed $_"
} -ThrottleLimit 4
~~~

This differs from the regular object pipeline above:

- <code>ForEach-Object -Parallel</code> explicitly allows processing **multiple items** concurrently.
- Concurrency is bounded by <code>-ThrottleLimit</code>, resources, and scheduling.
- **Result order is not guaranteed** to match input order.
- Using parent runspace variables, shared state, and exceptions follows specific rules; design it as genuine concurrent code.
- Windows PowerShell 5.1 lacks the <code>-Parallel</code> parameter on <code>ForEach-Object</code> found in PowerShell 7.

Other mechanisms like PowerShell jobs, thread jobs, or background processes serve different purposes. Do not add <code>-Parallel</code> just to "make a pipeline faster": small tasks incur overhead and output order can change.

### 15.1. Bash vs. PowerShell comparison table

| Question | Typical Bash pipeline | Typical PowerShell pipeline |
| --- | --- | --- |
| Primary data transferred | Bytes from stdout to stdin | Objects between cmdlets; text/bytes at native boundaries depending on version |
| Are all stages OS processes? | Usually run in separate processes/subshells; exceptions exist | **No** for typical cmdlet stages |
| Can input be processed incrementally? | Yes, depending on program and buffering | Yes, depending on cmdlets and whether stages buffer |
| Multi-core parallel by default? | Not guaranteed | Not guaranteed |
| Individual stage status | <code>PIPESTATUS</code> in Bash | No direct equivalent array across all cmdlet/native stages |
| Explicit parallelism for independent tasks | Background jobs, processes, or orchestration tools | Jobs, thread jobs, <code>ForEach-Object -Parallel</code> in supported versions |

## 16. Designing Reliable Bash Pipelines in Automation

Suppose you have a log file and want to find lines containing a fixed string and tally them:

~~~bash
#!/usr/bin/env bash

input='./app.log'
needle='ERROR'
output='./error-summary.txt'

if [[ ! -r "$input" ]]; then
  printf 'Cannot read input: %s\n' "$input" >&2
  exit 2
fi

set -o pipefail

if grep -F -- "$needle" "$input" | sort | uniq -c > "$output"; then
  printf 'Wrote results: %s\n' "$output"
else
  rc=$?
  printf 'Pipeline failed with exit=%s\n' "$rc" >&2
  exit "$rc"
fi
~~~

This example is for Unix systems with <code>grep</code>, <code>sort</code>, and <code>uniq</code>; it assumes appropriate input paths and output directories.

Key points to understand:

1. <code>grep</code> reads input and emits matching lines.
2. <code>sort</code> may need to collect data before outputting sorted order.
3. <code>uniq -c</code> counts consecutive identical lines in the sorted stream.
4. The shell connects stdout across stages and redirects the last stage's stdout to a file.
5. <code>pipefail</code> prevents earlier stage errors from being hidden by the final stage returning 0.
6. Paths and variable values are quoted to preserve argument boundaries.
7. The status is captured immediately in the <code>else</code> branch when the pipeline fails.

**Business logic caveat:** <code>grep</code> returns 1 when **no lines match**, and <code>pipefail</code> will mark this pipeline non-zero even without a system error. If "no ERROR found" is a **normal** outcome, the script must distinguish that case from file-read errors rather than blindly treating every non-zero code as broken or ignoring all errors.

For large jobs, handle partially written destination files if the pipeline fails: for instance, write to a managed temporary file and replace the target only after the entire pipeline succeeds. That belongs to data-consistency design, not something guaranteed automatically by the pipe operator.

## 17. Workflow for Diagnosing a Slow, Blocked, or Wrong Pipeline

1. **Identify shell and version:** Bash, PowerShell, or another shell?
2. **Separate control syntax:** which parts are pipelines, and which are <code>;</code>, <code>&amp;&amp;</code>, <code>||</code>, <code>&amp;</code>?
3. **Trace stdin/stdout/stderr per stage:** which stage produces, transforms, and consumes data?
4. **Observe start/end times:** log short timestamps to stderr so they do not mix into stdout data.
5. **Check buffering:** which stage needs all input or has not flushed data?
6. **Check backpressure:** a slow consumer or one not reading stdin can block the producer.
7. **Check EOF:** is any process holding the write end open, or hasn't the producer finished?
8. **Check SIGPIPE:** did a consumer intentionally stop early like <code>head</code>?
9. **Check status:** in Bash save <code>PIPESTATUS</code> immediately; consider <code>pipefail</code>.
10. **Check variables/scope:** is a Bash stage in a subshell, or is PowerShell using parallel runspaces?
11. **Measure with test data:** compare small inputs, large inputs, outputs with and without trailing newlines.
12. **Observe resources:** CPU, I/O, memory, and throughput, instead of assuming every "no output yet" situation is a hang.

| Symptom | Likely cause to check | Remedy |
| --- | --- | --- |
| Consumer prints results very late | Intermediate stage buffers or awaits EOF | Check algorithm, flush, line-buffered mode |
| Producer stalls when consumer is slow | Pipe buffer full, backpressure | Optimize consumer, bound data, check I/O |
| Pipeline returns 0 though first stage failed | Bash defaults to last stage status | Use <code>PIPESTATUS</code>, <code>pipefail</code> |
| `pipefail` reports error with `head` | Upstream got SIGPIPE when reader closed early | Verify if early termination is intentional |
| Variable updated in `while` lost after pipe | Pipeline stage ran in Bash subshell | Use input redirection or different structure |
| PowerShell pipe doesn't speed up in parallel | Cmdlet pipeline does not auto-spawn workers | Use explicit concurrency if actually needed |
| PowerShell output arrives out of order | May be using <code>-Parallel</code> or jobs | Handle ordering explicitly if required |
| Output appears on stderr yet doesn't reach consumer | Pipe connects only stdout by default | Use explicit redirection if stderr must be processed |

## 18. Practice with Guided Answers

### Exercise 1. Predicting pipeline vs. chained command timing

In Bash:

~~~bash
(
  SECONDS=0

  producer() {
    printf 'A\n'
    sleep 1
    printf 'B\n'
    sleep 1
  }

  consumer() {
    while IFS= read -r line; do
      printf 'Received: %s\n' "$line"
      sleep 1
    done
  }

  producer | consumer
  printf 'Pipeline took ~%s sec\n' "$SECONDS"
)
~~~

**Question:** why is the time typically near two seconds rather than four seconds? If the producer wrote all data to a file and only then ran the consumer from that file, how would the timing differ?

**Suggested answer:** when connected by a pipe, the waiting/processing intervals of the two stages overlap; if split into two sequential jobs, total time is roughly the sum of each job's duration.

### Exercise 2. Proving the downstream stage can receive data early

~~~bash
producer() {
  printf 'first\n'
  sleep 2
  printf 'second\n'
}

producer | while IFS= read -r line; do
  printf 'Received: %s\n' "$line"
done
~~~

**Question:** must the <code>first</code> line wait until the producer finishes before appearing?

**Answer:** no. If stages read and flush data appropriately, the consumer can receive the first line before the producer emits the second line. Exact timing depends on scheduling and buffering.

### Exercise 3. Observing PIPESTATUS

~~~bash
false | true
codes=("${PIPESTATUS[@]}")

printf 'Stage count: %s\n' "${#codes[@]}"
printf 'Statuses: %s %s\n' "${codes[0]}" "${codes[1]}"
~~~

**Expected:** two stages with statuses 1 and 0. Explain why if you run <code>echo</code> before saving <code>PIPESTATUS</code>, the information can change.

### Exercise 4. Testing pipefail

~~~bash
(
  false | true
  printf 'Without pipefail: %s\n' "$?"

  set -o pipefail
  false | true
  printf 'With pipefail: %s\n' "$?"
)
~~~

**Expected:** in typical Bash, the results are 0 and 1 respectively. Explain the rule for choosing pipeline status by default and with <code>pipefail</code> enabled.

### Exercise 5. Explaining SIGPIPE when consumer terminates early

~~~bash
(
  set -o pipefail
  yes | head -n 3
  rc=$?
  printf 'Status: %s\n' "$rc"
)
~~~

**Question:** why were three lines printed properly yet the pipeline can still return a non-zero code? Can you conclude there was a data error?

**Answer:** the upstream stage may receive SIGPIPE when <code>head</code> stops reading. Distinguish invalid output errors from intentional early termination; do not conclude based solely on a non-zero code.

### Exercise 6. Are variables inside a pipeline updated in the parent shell?

~~~bash
count=0

printf 'a\nb\n' | while IFS= read -r line; do
  count=$((count + 1))
done

printf 'Count=%s\n' "$count"
~~~

**Question:** why can the result be 0? Under what Bash condition could the result differ? If you need to update a current-shell variable while reading a file, how should you change the structure?

**Hint:** the <code>while</code> stage normally runs in a subshell; <code>lastpipe</code> is a conditional exception. Reading from a file via input redirection avoids creating a pipeline for the loop itself.

### Exercise 7. Does PowerShell streaming equal parallelism?

~~~powershell
$clock = [System.Diagnostics.Stopwatch]::StartNew()

1..3 |
    ForEach-Object {
        Start-Sleep -Milliseconds 300
        $_
    } |
    ForEach-Object {
        "Received $_ at $($clock.ElapsedMilliseconds) ms"
    }

$clock.Stop()
~~~

**Question:** does incremental output prove three items ran concurrently on three threads?

**Answer:** no. Cmdlet pipelines can stream objects within a normal execution flow. To process multiple items in parallel, an explicit mechanism like <code>ForEach-Object -Parallel</code> in PowerShell 7 is needed, along with accepting its resource and output-ordering rules.

### Exercise 8. Designing an error-checked pipeline

Write a Bash script to read a log, filter matching lines, sort, and write results. The script must:

- Quote input/output paths and pattern strings.
- Detect input file read errors.
- Not mask earlier stage failures in the pipeline.
- Distinguish "no matching lines" from program errors when business logic requires.
- Not accidentally write stderr diagnostics into stdout data.
- Be able to explain when data appears downstream and why a <code>sort</code> stage may delay output.

**Hint:** start from the structure in Section 16; test empty files, missing files, non-matching lines, and paths containing spaces.

## 19. Checklist for Multi-Stage Pipelines in Scripts

1. **Is the goal a data stream or independent tasks?** Pipelines fit when the next stage consumes the previous stage's output.
2. **Are you in Bash or PowerShell?** Same pipe symbol, different data and execution models.
3. **Is output truly streaming?** Check for programs that must read all input or buffer stdout.
4. **Is the consumer reading fast enough?** Finite pipe buffers can cause backpressure.
5. **Is anything closing the read end early?** Recognize SIGPIPE and producer status.
6. **Is a process holding the write end open, preventing EOF?** Check file descriptor lifecycles if a pipeline hangs.
7. **Are stdout and stderr mixed?** Redirect only when you intentionally want to process both streams.
8. **Does exit status reflect the whole pipeline?** Use <code>PIPESTATUS</code> or <code>pipefail</code> as needed.
9. **Does anything depend on parent shell variables?** Bash pipeline stages usually run in separate environments.
10. **Must record order be preserved?** Watch out for multiple producers, jobs, or PowerShell parallel execution.
11. **Is it actually faster?** Measure throughput, latency, CPU, I/O, and memory.
12. **Have you tested errors with realistic data?** Try empty input, no matches, early exit, failing stages, and large data.

---

**Takeaway:** A multi-stage Bash pipeline can **execute with overlapping lifetimes** because stages are connected by pipes and typically exist as separate execution environments/processes. However, that does not guarantee each stage runs in parallel on its own CPU core or emits results immediately; buffering, EOF, and backpressure determine data pacing. When automating, distinguish pipelines from sequential chaining, track stage status with <code>PIPESTATUS</code>/<code>pipefail</code>, and remember that PowerShell cmdlet pipelines can stream objects **without automatically spawning parallel workers**.
