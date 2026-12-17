# Setting Up Standard Input, Output, and Error Channels

## 1. Why Does a Program Need Standard I/O Channels?

A program often needs to receive input data, send results outward, and report when issues occur. To avoid hardcoding these operations to a specific file, device, or interface, many execution environments provide a default set of I/O channels for each process:

- **Standard input (`stdin`):** data source that the program reads from.
- **Standard output (`stdout`):** where the program sends normal results.
- **Standard error (`stderr`):** where the program sends error and diagnostic messages.

These three channels form a simple interface between the program and its runtime environment. When run in a terminal, they are commonly connected to the keyboard and screen. When run automatically, they can be connected to files, pipes between processes, log collectors, or an I/O mechanism provided by the platform.

In the **RUNTIME_FUNDAMENTALS** module, runtime refers to mechanisms supporting the execution of programs and software in general, **not belonging to any single programming language**. Therefore, this lesson focuses on process concepts, I/O channels, and responsibilities among the program, runtime, operating system, and operational environment. Specific names or APIs may vary across platforms.

### Learning Objectives

After this lesson, learners can:

1. Explain the roles of `stdin`, `stdout`, and `stderr`.
2. Describe how channels are provided or inherited when a program starts running.
3. Distinguish terminals, redirected files, and pipes as I/O destinations/sources.
4. Explain EOF, buffering, encoding, and common read/write errors.
5. Design output suitable for both interactive users and automated programs.

## 2. The Three Standard Channels and Their Usage Contract

| Channel | Data direction | Typical purpose | Examples |
| --- | --- | --- | --- |
| **`stdin`** | Into the program | Receive commands, data, or content to process | User typing, redirected input file, data from upstream process in a pipe. |
| **`stdout`** | Out of the program | Return primary results or data another component can consume | Computation results, exported records, report contents. |
| **`stderr`** | Out of the program | Report errors, warnings, progress, and diagnostic info | Unreadable file, misconfiguration, processing progress info. |

A useful convention is to reserve `stdout` for **primary results** and `stderr` for **auxiliary or diagnostic information**. That way, if `stdout` is piped into another program for processing, error messages do not corrupt the data format.

For example, a tool exporting a list of product codes might write each code to `stdout`. If a data line is invalid, the tool writes the line location and reason to `stderr`. The caller can save the valid list to a file while separately collecting errors for inspection.

**"Standard" does not mean always existing in every kind of system.** Many operating systems' process models support three default channels, whereas firmware, embedded environments, or specialized execution engines may not have `stdin`/`stdout`/`stderr` in the conventional sense. In those cases, the program may use UART, a device console, callbacks, platform APIs, or another I/O interface.

## 3. How Are Standard Channels Created and Attached to a Process?

In a system with a process concept, a program typically starts with a set of **handles**, **streams**, or **descriptors** representing I/O sources/destinations. The operating system, parent process, launcher, or host runtime can prepare these channels before application code performs work.

Conceptual model:

~~~text
Parent process / terminal / launcher
                 |
          configure channels
                 |
                 v
          Create child process
                 |
        +--------+--------+
        |        |        |
        v        v        v
      stdin    stdout   stderr
        |        |        |
        v        v        v
       data    result   diag
      source   target   target
                 |
                 v
              Program
~~~

An application can receive pre-wired channels from its parent process. In some environments, the runtime or initialization library also creates convenient stream objects for the program to read and write. That does not mean the runtime necessarily creates a physical keyboard or screen; the actual targets may be decided by the OS or launcher.

### 3.1. Descriptor, Handle, and Stream

These terms describe related abstraction layers rather than absolute synonyms:

- **File descriptor:** a small identifier used by some operating systems to reference an open I/O resource.
- **Handle:** a resource reference managed by the operating system or platform; its form and usage rules depend on the system.
- **Stream:** an interface for reading/writing data as byte or character streams, often adding buffering and formatting handling.

On systems following POSIX conventions, the three descriptors commonly used for `stdin`, `stdout`, and `stderr` are **0, 1, and 2**, respectively. This is a common platform convention, not a law applying to every operating system or runtime. Other platforms may represent them as handles or stream objects.

What matters is that the program uses the **role of each channel** per the environment contract, rather than inferring every implementation detail from descriptor numbers or API names.

### 3.2. Inheriting Channels from a Parent Process

When a parent process launches a child program, it can:

- Keep the current channels so the child program interacts with the same terminal.
- Connect the child program's `stdin` to the output of another process.
- Redirect `stdout` or `stderr` into a file.
- Create dedicated channels to read results and messages from the child program.

Through this mechanism, the same program can be used manually, in scripts, in build systems, or as part of a pipeline without changing business logic.

## 4. Standard Input: Data Source and End-of-Input Signal

`stdin` is the data source the program reads according to its contract. That source may be a terminal, file, pipe, device, or another I/O object attached by the environment.

### 4.1. Interactive Input vs. Automated Input

When `stdin` is connected to a terminal, the program can prompt the user to enter data. When `stdin` is connected to a file or pipe, data can arrive automatically without an interactive user.

~~~text
function processInput(input):
    while true:
        item = readNextRecord(input)

        if item is END_OF_INPUT:
            break

        validate(item)
        process(item)
~~~

This is pseudocode. It illustrates that the program reads until encountering the end-of-input state rather than assuming a person is always typing data.

### 4.2. EOF Is Not an Ordinary Data Character

**EOF (end of file)** is a signal indicating that the current source has no more data to read under the read method being used. It is not necessarily a special character stored at the end of every file.

EOF can occur when:

- The program reads to the end of a file.
- The write end of a pipe is closed and all sent data has been consumed.
- The user terminates the input stream per the system's terminal convention.
- A device or data source signals completion according to its interface.

Reading `stdin` in a loop without handling EOF can cause the program to wait forever or mishandle termination state. Also distinguish **EOF** from a **read error**: a source can end normally or report an I/O error; the program should classify the two cases.

### 4.3. Text Lines vs. Binary Data

Not all `stdin` is text. A program may read:

- Line-oriented text, such as one line per record.
- Structured data like JSON, CSV, or a custom format.
- Binary bytes such as images, audio, compressed data, or transmission packets.

If a program expects text while the source sends binary bytes, decoding can fail or produce invalid content. The input contract should specify **format, encoding, record delimiters, size limits, and how invalid data is handled**.

## 5. Standard Output: Results for Users or Other Processes

`stdout` is the channel for sending primary results. The destination of `stdout` may be a terminal screen, file, pipe, or collector provided by the parent process.

### 5.1. Output Needs a Clear Contract

A program outputting data should specify:

- Output format: plain text, CSV, JSON, binary data, or another protocol.
- Encoding and line-ending rules if textual.
- How missing values, per-record errors, and empty results are represented.
- Whether progress messages are included or only result data.
- Whether data is written incrementally or only upon completion.

If `stdout` is used as input to another tool, lines like "Processing..." or welcome banners can break the data contract. Those messages should go to `stderr` or a dedicated log channel.

### 5.2. Streaming Partial Output and Completion

For large datasets, a program can write records incrementally to `stdout` instead of buffering the entire result in memory. This reduces memory usage and allows downstream processes to work in parallel. However, if the program fails mid-way, the output may contain only **a partial result**.

Therefore, consumers need to know whether the data is complete. A common approach is using the **process exit code** to indicate success or failure, while specifying an output format capable of detecting truncation. If atomicity is required, write to a temporary file and publish the result only after completion, rather than writing directly to an unrecoverable stream.

## 6. Standard Error: Separating Diagnostics from Results

`stderr` is intended for error and diagnostic information. This channel is usually kept separate from `stdout` so the calling program can process results without filtering out messages.

Example output:

~~~text
stdout:
SKU-001,12
SKU-002,0
SKU-003,8

stderr:
warning: record 4 has an invalid quantity; skipped
error: output file could not be finalized
~~~

In this example, `stdout` holds data in a format the downstream process can parse; `stderr` records processing status. The program must still clearly define whether to continue after a single-record error or abort entirely.

### 6.1. Not Everything "Non-Result" Is a Fatal Error

`stderr` can be used for:

- Warnings about non-standard data.
- Progress or processing-time information.
- Configuration and dependency diagnostics.
- Recoverable error messages or errors causing the program to terminate.

If severity levels must be distinguished, messages should carry clear log levels or error codes. A line written to `stderr` **does not automatically prove the process failed**. The exit code and application contract determine the overall outcome.

### 6.2. Protecting Sensitive Information

Do not write passwords, tokens, private keys, connection strings with credentials, or unnecessary personal data to `stderr`. This channel is often captured by terminals, scripts, CI systems, or logging platforms; sensitive info can be retained long-term and shared more broadly than intended.

A good message states the **error category, affected component, and corrective action**, while masking or omitting secret values.

## 7. Redirection and Connecting Channels

An important advantage of the three standard channels is that sources or destinations can be changed without modifying the program.

### 7.1. File Input/Output Redirection

In many shells, common operations can be expressed as follows:

~~~sh
program < input.txt
program > result.txt
program 2> errors.txt
program < input.txt > result.txt 2> errors.txt
~~~

These examples use syntax common in POSIX-like shells; exact syntax and redirection handling may differ in other shells or environments. Conceptual meaning:

- **`< input.txt`**: use file contents as `stdin`.
- **`> result.txt`**: redirect `stdout` to the result file.
- **`2> errors.txt`**: redirect `stderr` to the error file on systems using descriptor convention 2.
- Combine redirections to separate data and diagnostics.

If `stdout` is redirected, the program does not necessarily know the user no longer sees output on the terminal. It simply writes to the provided channel.

### 7.2. Pipe: Previous Process Output as Next Process Input

~~~text
Data source
     |
     v
 [producer]
  stdout
     |
     v
   PIPE
     |
     v
  stdin
 [consumer]
     |
     v
Final result
~~~

Example:

~~~sh
producer | consumer
~~~

Pipes allow composing small programs into a processing pipeline. The producer writes data to `stdout`; the consumer reads data via `stdin`. In many shells, the producer's `stderr` still goes to a separate `stderr` destination unless the user explicitly redirects or merges it.

### 7.3. Why Should `stderr` Not Be Merged into `stdout` Arbitrarily?

If the consumer expects CSV data but the producer merges error messages into the same stream, the consumer might parse an error line as a record. Merging the two streams can be useful when saving all output for diagnostics, but should be done intentionally without breaking the data contract.

The order in which redirection operators are applied can affect the result. For example, in POSIX-like shells, merging `stderr` into where `stdout` currently points differs from redirecting `stdout` elsewhere first and then merging. When writing scripts, understand the syntax of the shell in use rather than treating all orderings as equivalent.

## 8. Terminals and Automated Programs Are Not the Same

A standard channel may connect to a terminal or to a non-interactive source/destination. This difference affects how a program should communicate.

| Scenario | Characteristics | Appropriate behavior |
| --- | --- | --- |
| **Interactive terminal** | A human may read messages and enter data | Can display prompts, instructions, and progress. |
| **`stdin` from file/pipe** | Data supplied automatically; no human answering prompts | Do not wait for interactive input outside contract; read until EOF or per protocol. |
| **`stdout` redirected to file/pipe** | Contents may be parsed by another machine | Keep output strictly formatted; avoid banners or extra messages. |
| **`stderr` collected into log system** | Contents may be stored and queried later | Messages with context, severity level, and no exposed secrets. |

A program can check whether a channel is attached to a terminal if the platform provides an appropriate API. When `stdin` is not a terminal, the program should consider not asking questions requiring user input; instead, it can require explicit arguments or report missing input data.

Not every terminal has the same capabilities: some support colors, cursor control, or rich interaction; some provide only plain text. Programs should have a basic output mode when terminal capabilities cannot be determined.

## 9. Buffering, Flushing, and When Data Is Actually Sent

When writing to `stdout` or `stderr`, data is not necessarily transferred immediately to the destination on every write operation. The runtime, I/O library, or operating system may use **buffering** to batch multiple writes and reduce overhead.

### 9.1. Common Buffering Modes

- **Unbuffered:** data is forwarded almost immediately after the write operation, though it may still experience buffering at lower layers.
- **Line-buffered:** data is typically flushed when encountering a newline character or another flush condition.
- **Fully-buffered:** data is held in the buffer until full, explicitly flushed, or the stream closes.

These are common modes explaining behavior, not identical rules across every runtime. Some environments choose buffering modes based on whether the destination is a terminal or a file; some allow configuration.

### 9.2. Why Is Flushing Needed?

Imagine a program writing "Enter choice: " without a newline character, then waiting for user input. If the output is buffered and not yet flushed, the prompt may not appear. The user sees a blank screen and thinks the program has hung.

A suitable sequence:

~~~text
write(stdout, "Enter choice: ")
flush(stdout)
choice = readLine(stdin)
~~~

When logging before a long operation or before a program might terminate abnormally, flushing can help diagnostic data get sent sooner. However, flushing does not mean the data is durably persisted to disk; it usually only pushes data from the stream layer's buffer to the next layer. Durability guarantees require dedicated storage system mechanisms.

### 9.3. Closing Channels

When a program exits normally, closing streams usually allows the I/O layer to process remaining buffered data and release associated resources. If the program is halted abruptly or terminated by the system, application-level flush/close operations may not execute.

Therefore:

- Do not hold critical data in buffers for too long.
- Check write and close errors if the API provides results.
- Do not rely on "the process will exit normally" to guarantee data has been sent.

## 10. Encoding, Newline Characters, and Binary Data

`stdin`/`stdout`/`stderr` can be viewed as byte streams at a low level. When a program works with text, an encoding/decoding layer converts between bytes and characters.

### 10.1. Encoding Must Be Agreed Upon

For example, the same Vietnamese text can be represented by different byte sequences depending on encoding. If the writer and reader assume different encodings, the result may suffer garbled diacritics, replacement characters, or decoding failures.

The I/O contract should specify:

- The encoding used, such as UTF-8 when supported by the environment and participants.
- How invalid bytes are handled: error, replace, or ignore.
- Normalization rules if string comparison or identification requires them.
- How line endings are represented when data is exchanged across platforms.

### 10.2. Line Endings Are Not Always the Same Byte

Systems can use different newline conventions. Some files use LF, some use CRLF; terminals may perform conversions in text mode. If data requires exact byte-level formatting, the program should explicitly distinguish text mode vs. binary mode.

### 10.3. Do Not Arbitrarily Decode Binary Data as Text

If `stdin` receives images, compressed archives, or binary data, read it as bytes and apply the corresponding format. Treating arbitrary bytes as characters can alter data or cause decoders to fail. Conversely, if `stdout` is read as text by a consumer, preserve the committed encoding and structure.

## 11. Errors When Reading and Writing Standard Channels

An I/O channel is a resource outside the process or shared across processes. It can be closed, full, disconnected, or reject operations.

| Situation | Symptoms | Handling |
| --- | --- | --- |
| **`stdin` ends normally** | EOF received | Finish reading and finalize received data per contract. |
| **Read error** | Read API returns error | Write diagnostics to `stderr` if still usable; return appropriate failure status. |
| **`stdout` destination stops receiving** | Pipe closed or receiver exited | Handle write/`broken pipe` error; stop work if no receiver remains for results. |
| **`stderr` destination fails** | Cannot write diagnostics | Do not assume error message definitely reaches user; only exit code or platform logs may remain. |
| **Write blocked** | Slow destination or full buffer | Design bounded processing flows; avoid holding excessive data in memory. |
| **Incomplete output** | Program stops midway | Use exit codes, formats capable of detecting truncation, or publish results only upon completion. |

### 11.1. Broken Pipe and Backpressure

In a pipe, if the receiving process exits before the sending process finishes writing, the write operation may report a **broken pipe** error or platform equivalent. The sending program needs a clean way to exit, avoiding continuing to produce data no one consumes.

Conversely, if the consumer reads slowly, the pipe can fill up and block the producer. This is a form of **backpressure**: the receiver's speed affects the sender's speed. A pipeline may work fine on small data yet fail under heavy load if the producer buffers all results in memory or fails to handle blocked writes.

### 11.2. `stdout` and `stderr` May Not Preserve Overall Ordering

The two channels are two separate streams. If a program writes a message to `stderr` and then a result to `stdout`, a collector capturing both streams may receive or display them in a different order than intended, especially with buffering or multiple concurrent writers.

If ordering between diagnostic info and business events matters, use a logging system with timestamps/sequences or a unified event protocol rather than relying on interleaving two independent streams.

### 11.3. Multiple Tasks Writing Concurrently

When multiple threads or tasks write concurrently to the same stream, data chunks can interleave depending on synchronization mechanisms and write sizes. Do not assume every line is always written atomically as an indivisible unit. If messages must not mix, use locks, a log queue, or centralized writing.

## 12. Exit Codes and Output Meaning

`stdout` and `stderr` carry content; the **exit status/code** typically carries the process's overall outcome to the parent process or calling system.

A common convention:

- Code `0` indicates successful completion.
- Non-zero codes indicate a form of failure or special outcome.

The exact meaning of each code must be published by the program. Not all systems use the same code bit-width, transmission rules, or error representations.

A program may write warnings to `stderr` yet still return a success code if it processed valid records and the contract permits skipping bad records. Conversely, a program may print no messages at all yet return a failure code because `stdout` and `stderr` were closed.

**Do not infer success merely from having data on `stdout`, or failure merely from having content on `stderr`.** Evaluate content, exit code, and the program's contract together.

## 13. Designing Programs Usable in Both Interactive and Automated Modes

A well-designed program should have clear behavior in both modes:

| Aspect | Interactive mode | Automated mode |
| --- | --- | --- |
| Input | Can prompt user if `stdin` is a terminal | Accepts arguments, files, or pipes; does not wait for answers outside data stream |
| Output | Can format for readability, show progress | `stdout` in stable format suitable for consumers |
| Diagnostics | Understandable messages, remediation hints | Structured `stderr` or easily collected logs |
| Errors | Explain and possibly wait for user confirmation | Return clear exit code; do not unexpectedly wait for keystrokes |
| Progress | Can display progress bar if terminal supports it | Avoid writing progress to `stdout` if it corrupts data |

### 13.1. Example Design of a Data Filtering Tool

Requirement: read lines from `stdin`, emit only valid lines to `stdout`, and write invalid line counts/notices to `stderr`.

~~~text
function run():
    validCount = 0
    invalidCount = 0

    while true:
        line = readLine(stdin)

        if line is END_OF_INPUT:
            break

        if not isValidRecord(line):
            invalidCount = invalidCount + 1
            writeLine(stderr, "invalid record at input line ...")
            continue

        writeLine(stdout, normalize(line))
        validCount = validCount + 1

    flush(stdout)
    flush(stderr)

    if invalidCount > 0:
        return PARTIAL_RESULT
    return SUCCESS
~~~

The pseudocode assumes the system can represent a distinct exit status for partial results. If the platform only has a success/failure exit code convention, the program must map that state to a documented code.

Key points:

- Do not print prompts to `stdout` when `stdin` is a pipe.
- Only valid data goes to `stdout` in the defined format.
- Diagnostics go to `stderr`.
- Partial results are clearly indicated so the caller does not mistake them for full completion.

## 14. Testing Standard Channels

To test a program, do not run it only once in a terminal. Test different channel wiring patterns:

1. **`stdin` from keyboard/terminal:** test prompts, EOF, empty input, and invalid input.
2. **`stdin` from file:** test empty files, large files, unexpected encodings, and read errors.
3. **`stdin` from pipe:** test partial/chunked data, early consumer close, and source termination.
4. **`stdout` to terminal:** test formatting, messages, and buffering.
5. **`stdout` to file/pipe:** verify no banners or out-of-contract diagnostics appear.
6. **`stderr` separate:** verify errors do not mix into result data and contain no secrets.
7. **Slow or closed write destination:** test backpressure, broken pipe, and flush/close errors.
8. **Unicode and binary data:** verify encoding, line endings, and read/write modes.
9. **Multiple concurrent writers:** check whether messages interleave or lose required ordering.
10. **Exit codes:** verify the caller receives the right status for success, warnings, partial results, and failures.

A clear I/O contract should state: **which channel carries which data, which format/encoding is used, how input ends, how errors are indicated, and which exit code corresponds to each outcome**.

## 15. Common Confusions

**Confusion 1 — "`stdin` is always the keyboard, `stdout` is always the screen."**  
That is only a common setup for interactive runs. Channels can connect to files, pipes, devices, or collectors provided by the environment.

**Confusion 2 — "`stdout` and `stderr` differ only in name."**  
They serve different purposes to separate result data from diagnostic info, allowing the caller to redirect and process them independently.

**Confusion 3 — "Finishing a write means the data has arrived."**  
Buffering can retain data; a successful write at one layer does not necessarily mean data is durable. Understand flush, close, and storage contracts.

**Confusion 4 — "EOF is a character at the end of a file."**  
EOF is a read state/result indicating the source has no more data under the interface used, not necessarily a byte inside the content.

**Confusion 5 — "Content on `stderr` means the program failed."**  
`stderr` may contain warnings or progress info. Exit codes and the contract indicate overall outcome.

**Confusion 6 — "A pipe will always accept all data."**  
The consumer can close early or read slowly. Producers must handle broken pipe and backpressure.

**Confusion 7 — "Merging `stdout`/`stderr` preserves exact write order."**  
The two streams have separate buffering and collection mechanisms. Overall display order is not guaranteed without synchronization.

**Confusion 8 — "Every runtime has three standard channels."**  
This is a common model in general-purpose process environments, but embedded systems or specialized execution engines may use other I/O interfaces.

## 16. Core Takeaways

`stdin`, `stdout`, and `stderr` are three default I/O channels commonly used to connect a program with its environment:

- **`stdin`** receives data.
- **`stdout`** carries primary results.
- **`stderr`** carries errors and diagnostic info.

The launch environment may provide or inherit these channels; the program uses them per contract without needing to know whether the final endpoint is a terminal, file, or pipe. For reliable operation, define format, encoding, EOF, buffering, flushing, read/write errors, and exit codes. At the same time, keep `stdout` clean for automated consumers, separate diagnostics into `stderr`, and protect sensitive information.

These concepts describe how **programs and the execution environment communicate**, applying broadly to software in general and **independent of any programming language**.
