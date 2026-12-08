# Standard Input/Output Streams, Redirection, and Connecting Commands via Pipes

## 1. Why can command-line programs be composed together?

In the **Tools and Environments** chapter of computer science fundamentals, an important idea is **separating data processing from where the data comes from and where the results go**. A program can read information from a keyboard, from a file, or from another program without needing three different processing algorithms. Similarly, a program can print results to the screen, save them to a file, or pass them to the next program.

On Unix-like operating systems, this mechanism relies primarily on the **three standard streams** and the shell's **redirection** and **pipe** operations. For instance, a command that finds lines containing a keyword can become one step in a chain that filters, counts, and sorts data without modifying that command's source code.

Three concepts to distinguish:

- **Standard streams:** channels a program uses to receive data, output results, and report errors.
- **Redirection:** specifies where a stream will read data from or write data to.
- **Pipe:** connects the output of one command to the input of another command to form a processing pipeline.

This lesson focuses on **Bash and POSIX shells** in Linux/macOS; at the end there is a comparison with **PowerShell on Windows**. The syntax of these two shell families has differences, so you need to identify the environment in use before copying commands.

## 2. The three standard streams: stdin, stdout, and stderr

When a typical command-line process is created, it has standard input/output channels:

| Stream | Full name | Common file descriptor number | Role | Default when run in a terminal |
| --- | --- | ---: | --- | --- |
| **stdin** | Standard input | **0** | Receives input data | Keyboard/terminal |
| **stdout** | Standard output | **1** | Outputs normal results | Screen/terminal |
| **stderr** | Standard error | **2** | Outputs error or diagnostic messages | Screen/terminal |

A **file descriptor (FD)** is an integer that a process uses to reference an I/O endpoint managed by the operating system. By POSIX convention, the first three descriptors usually carry the numbers **0, 1, 2**. They do not have to remain attached to a terminal: the shell can replace them with files, pipes, or other endpoints **before running the command**.

```text
                          PROCESS
  Keyboard/file/pipe --> [ stdin  (FD 0) ]
                          | processing |
  Terminal/file/pipe <-- [ stdout (FD 1) ]
  Terminal/file/pipe <-- [ stderr (FD 2) ]
```

The key point: **stdout and stderr are two separate channels**, even though by default both may appear on the screen together. This allows saving results for further processing while still seeing error messages.

### 2.1. Python example: one program, many ways to wire streams

Create the file `phan_tich.py`:

```python
import sys

for dong in sys.stdin:
    gia_tri = dong.strip()
    if not gia_tri:
        continue
    try:
        so = int(gia_tri)
    except ValueError:
        print(f"Bo qua gia tri khong hop le: {gia_tri}", file=sys.stderr)
        continue
    print(so * so)
```

The program reads each line from `sys.stdin`. When a line converts to an integer, its square is written to `sys.stdout` (the default for `print`); invalid lines are reported via `sys.stderr`.

In Bash, run:

```bash
printf '2\nabc\n4\n' | python3 phan_tich.py
```

Typical output on **stdout** consists of:

```text
4
16
```

Separate message on **stderr**:

```text
Bo qua gia tri khong hop le: abc
```

Both kinds of information can appear together on the terminal, and the order seen on screen **does not necessarily reflect an absolute order** when output buffering mechanisms differ. The example shows that a program can continue processing valid data after encountering an invalid input line; that is a design choice of the program, not a mandatory property of all tools.

### 2.2. Must a program use all three streams?

No. Some programs do not read stdin, some only output to files they open themselves, and some print nothing at all. The three standard streams are the **default I/O interface**, not a limit restricting a program to only three file descriptors. A server can open sockets, files, pipes, and many other I/O resources.

This concept connects to the operating system: the shell spawns a process, prepares its descriptors, and then the program runs with those input/output channels already established. Because of this, a tool that only knows how to read stdin and write stdout can cooperate with a vast range of other tools.

## 3. Output redirection: `>` and `>>`

In Bash/POSIX shells, the `>` symbol changes the destination of **stdout**:

```bash
printf 'Xin chao\n' > ket_qua.txt
```

Instead of appearing on the terminal, the content is written to `ket_qua.txt`. If the file does not yet exist, the shell usually creates it; **if the file already exists, `>` typically truncates the old content before the command runs**. That is why you must check file names and paths before running a command with `>`.

The `>>` symbol is used to **append to the end of a file**:

```bash
printf 'Lan 1\n' > nhat_ky.txt
printf 'Lan 2\n' >> nhat_ky.txt
```

The file `nhat_ky.txt` will contain:

```text
Lan 1
Lan 2
```

### 3.1. Choosing when to overwrite and when to append

| Syntax | Default target | Common behavior | When appropriate |
| --- | --- | --- | --- |
| `lenh > file` | stdout | Create new or overwrite file contents | New output should replace the old version |
| `lenh >> file` | stdout | Create file or append to end of file | Collecting results across multiple runs |
| `lenh 1> file` | stdout (FD 1) | Equivalent to `>` | When wanting to state the descriptor explicitly |
| `lenh 1>> file` | stdout (FD 1) | Equivalent to `>>` | When wanting to emphasize the output stream |

Redirection is set up by the shell and does not require the program to understand the `>` symbol. When writing `printf 'OK\n' > kq.txt`, `printf` receives the argument `OK`; the shell is responsible for connecting stdout to `kq.txt`.

### 3.2. Paths, spaces, and hard-to-spot mistakes

File names containing spaces should be placed in quotes:

```bash
printf 'du lieu\n' > "bao cao hom nay.txt"
```

In the shell, `>` is a **syntax operator**, not part of a quoted string. Therefore:

```bash
printf '%s\n' "gia tri > 10"
```

prints `gia tri > 10` literally without redirecting output.

When the shell lacks permission to write a file or the target directory does not exist, setting up redirection can fail **before the program starts running**. If a user sees a message like "Permission denied", check permissions, paths, and the execution environment before blaming the program's algorithm.

## 4. Input redirection: `<`

The `<` symbol feeds a file's content as **stdin** to a command:

```bash
cat > so.txt <<'EOF'
2
3
4
EOF

python3 phan_tich.py < so.txt
```

In this example, `<<'EOF'` is a **here-document**: the shell takes multiple lines of text up to the `EOF` marker as input for `cat`, and `cat` writes them to `so.txt`. This is a way to create an example file in Bash/POSIX shells; it differs from `<`, which reads from an existing file.

The command `python3 phan_tich.py < so.txt` does not need to know the file name `so.txt` in the Python code. It simply keeps reading from stdin until it receives the **end-of-file (EOF)** signal, at which point the `for dong in sys.stdin` loop stops.

You can replace that command by typing input from the keyboard when running `python3 phan_tich.py` directly. In a Unix terminal, pressing **Ctrl+D** on an empty line typically sends an EOF condition to terminal input; on a Windows console, how EOF is entered varies by environment.

### 4.1. When to choose a file argument vs. stdin?

The following two ways can be equivalent **for tools that support both forms**:

```bash
sort so.txt
sort < so.txt
```

The first passes the **file path as an argument**; the second feeds the file's content via **stdin**. The difference matters when a tool needs to open multiple files, know the file name, perform random seeks, or when input comes from a pipe with no path. Not every command accepts data from stdin; check the interface of that specific tool.

### 4.2. Redirecting both input and output

```bash
sort < so.txt > so_da_sap_xep.txt
```

Data flow:

```text
so.txt --(stdin)--> sort --(stdout)--> so_da_sap_xep.txt
```

Do not use the same file as both input and overwrite destination like this:

```bash
# Do not run this if you want to keep the original data:
sort < so.txt > so.txt
```

Because the shell can truncate `so.txt` while preparing redirection, the command will read deleted or empty data. Write to a **differently named temporary file**, verify the result, and then replace the old file using a controlled workflow.

## 5. Error redirection: `2>`, `2>>`, and `2>&1`

Because **stderr** has FD 2, we can redirect error messages to a file without touching stdout:

```bash
python3 phan_tich.py < du_lieu.txt > thanh_cong.txt 2> loi.txt
```

Valid results go into `thanh_cong.txt`, while invalid-line notices go into `loi.txt`. With `2>> loi.txt`, new errors are **appended** to the error file, similar to `>>` for stdout.

### 5.1. When combining stdout and stderr is needed

```bash
python3 phan_tich.py < du_lieu.txt > toan_bo.log 2>&1
```

Read this syntax from left to right:

1. `> toan_bo.log`: sends **stdout (FD 1)** to `toan_bo.log`.
2. `2>&1`: sends **stderr (FD 2)** to the **same current target** that FD 1 references.

As a result, both outputs and error messages are written to `toan_bo.log`. In Bash, `&>` is a shorthand syntax to redirect both stdout and stderr, though `> file 2>&1` is more familiar and portable across POSIX shells.

**Redirection order matters:**

```bash
lenh > ket_qua.log 2>&1
lenh 2>&1 > ket_qua.log
```

In the first line, both streams go into the file. In the second line, stderr is connected to stdout **before** stdout is redirected to the file: if stdout was initially the terminal, stderr continues to appear on the terminal while stdout goes to the file. `2>&1` **copies the descriptor's target at the time it is applied**, not as a dynamic link to later changes of FD 1.

### 5.2. Distinguishing data results from diagnostic messages

A program might report progress such as "loading..." on stderr even when there is no error. Therefore **stderr does not mean every line on it is a critical error**; it is a channel that separates diagnostic messages from data output. Conversely, a poorly designed program might print errors to stdout. Rely on **the program's contract and exit code**, rather than inferring solely from the stream name.

In large applications, separating streams helps log-collection systems process errors, count messages, and keep stdout in a stable format for other machines to consume easily.

## 6. Pipe: turning multiple small commands into a workflow

The **`|`** symbol connects the **stdout** of the left-hand command to the **stdin** of the right-hand command:

```bash
printf 'cam\ntao\nchuoi\n' | sort
```

Result:

```text
cam
chuoi
tao
```

In a pipeline, `printf` produces text, and `sort` receives and sorts it. No intermediate file is needed, and `sort` does not need to know the data came from `printf`.

```mermaid
flowchart LR
    A["Command A<br/>stdout (FD 1)"] -->|"pipe"| B["stdin (FD 0)<br/>Command B"]
    B -->|"stdout"| C["Terminal or next command"]
    A -.->|"independent stderr"| D["Terminal or error file"]
```

**Important characteristic:** `|` normally connects only **stdout**, while **stderr of the left-hand command remains separate**. Error lines do not automatically pass through the filter on the right:

```bash
python3 phan_tich.py < du_lieu.txt | sort -n
```

If `du_lieu.txt` contains invalid data, valid squared numbers will be sorted by `sort -n`, while warnings from Python will still appear on the terminal unless stderr is redirected separately.

### 6.1. Chaining three or four processing steps

Suppose the file `truy_cap.txt` stores one simple status code per line: `OK` or `FAIL`. We want to **count the occurrences of each status line**:

```bash
cat > truy_cap.txt <<'EOF'
OK
FAIL
OK
OK
FAIL
EOF

sort truy_cap.txt | uniq -c | sort -nr
```

Typical output:

```text
      3 OK
      2 FAIL
```

Step-by-step explanation:

1. `sort truy_cap.txt` groups identical lines next to each other.
2. `uniq -c` counts **consecutive identical lines**; without sorting first, scattered `OK` lines would be counted as separate groups.
3. `sort -nr` sorts in descending numerical order based on the number at the start of each line.

This example illustrates **composition**: simple tools with a uniform text interface can be combined into a more complex operation. This is a foundational idea in software design and algorithmic thinking: each step has a small responsibility, with easy-to-check inputs/outputs, and then steps are combined into a pipeline.

### 6.2. Example of filtering, cutting columns, and aggregating

Given data in a fixed format:

```text
OK,lan
FAIL,mai
OK,linh
OK,lan
FAIL,lan
```

Save these lines to `ket_qua_giao_dich.txt`, then run:

```bash
grep '^OK,' ket_qua_giao_dich.txt |
  cut -d',' -f2 |
  sort |
  uniq -c |
  sort -nr
```

Typical output:

```text
      2 lan
      1 linh
```

The stages run in one pipeline: `grep` selects lines starting with `OK,`, `cut` extracts the name field, `sort` groups identical names, and `uniq -c` counts them. This is only **simple delimited data**: if a field contains a comma inside quotes or spans newlines, `cut -d','` is not a full CSV parser; use a CSV library when real data has complex quoting rules.

Placing `|` at the end of a line allows continuing the command on the next line in Bash. If moving the snippet above into a script-generating tool, keep the pipe symbols between steps; arbitrary newlines can make the shell interpret them as separate commands.

### 6.3. `tee`: saving while forwarding

```bash
sort truy_cap.txt | tee da_sap_xep.txt | uniq -c
```

`tee` **writes a copy of the data received from stdin to a file** and simultaneously writes that data to stdout for the next command. Thus we both keep the intermediate copy `da_sap_xep.txt` for inspection and continue counting with `uniq -c`. By default `tee` can overwrite the file; `tee -a` appends content.

If you need to see results on the screen while saving to a file:

```bash
sort truy_cap.txt | uniq -c | tee bao_cao.txt
```

The result is still displayed via stdout at the end of the pipeline and simultaneously saved in `bao_cao.txt`.

## 7. How do pipes work underneath in the operating system?

When executing `A | B` in a Unix shell, the shell typically creates a **kernel-managed pipe**, spawns the necessary processes, connects A's stdout to the write end and B's stdin to the read end of the pipe. The kernel transfers bytes written by A for B to read.

A pipe is a byte stream with a **finite buffer**:

- If A writes faster than B reads and the buffer fills up, A's write operation usually waits (with normal blocking I/O): this is **backpressure**.
- If B needs to read but no data is available yet, the read operation can wait until data arrives or the write end closes.
- When all write ends of the pipe are closed and all remaining buffered data has been read, B receives an **EOF** condition.
- If no read end remains and A keeps writing, on Unix systems A may receive a **SIGPIPE** signal or the write fails with a corresponding error; visible behavior depends on the language and process.

This concept relates to **operating systems, process scheduling, and synchronization**: A and B can often run concurrently, rather than A always having to finish all work before B begins. However, some programs like `sort` need to hold a lot of data in memory or temporary files before producing sorted output; thus *having a pipe* does not mean every step processes line-by-line immediately.

### 7.1. Data can be held in buffers

A program may buffer stdout itself; when stdout is connected to a pipe instead of a terminal, buffering modes may differ. As a result, B may not receive data immediately even though A has finished processing part of it. For example, a program using `print` without flushing can delay the next process from seeing output.

Solutions depend on the language and requirements:

- Python can use `print(..., flush=True)` or configure unbuffered stdout appropriately.
- Data-producing tools can explicitly flush after records that need immediate processing.
- For real-time streams, avoid steps that must wait for all data if early responsiveness is the goal.

**Do not assume a pipe is a record-oriented protocol.** A single write may be split across multiple reads; newlines are a line-delimiting convention of text-processing tools, not a mandatory boundary enforced by pipes. When transferring binary data or custom protocols, clearly define how message lengths and boundaries are determined.

### 7.2. Pipes usually avoid saving intermediate files

A pipeline such as:

```bash
cat du_lieu.txt | grep 'can_tim' | wc -l
```

uses one or more pipes to pass data between processes. If you only need to search one file, a shorter form is:

```bash
grep 'can_tim' du_lieu.txt | wc -l
```

The initial `cat` command is unnecessary in this example because `grep` can read files directly. Even so, `cat` remains useful when combining multiple sources or when data is generated in another step. Simplifying a pipeline reduces processes and improves readability, though there is no need to avoid pipes when they express a clear composition.

## 8. Pipelines, exit codes, and accurate error detection

Each command normally finishes with an **exit status**; in Unix shells, **0** by convention indicates success, while **non-zero** values usually indicate an error or a specific condition not met. Exit status is information **separate** from stdout and stderr:

```bash
grep 'khong_ton_tai' truy_cap.txt
printf 'Ma thoat: %s\n' "$?"
```

With `grep`, code **1** usually means no matching line was found, whereas code **2** typically indicates an access or syntax error (this may depend on version/tool). Read each command's documentation before interpreting every non-zero value as the same type of error.

### 8.1. Default exit code of a pipeline

In Bash/POSIX shells, the exit status of `A | B` **defaults to the exit status of the last command B** (unless another option is enabled):

```bash
false | cat
printf 'pipeline status: %s\n' "$?"
```

Typically the result is `0`: `false` returns code 1, but `cat` reads the empty input to completion and exits successfully. Thus, if you only inspect `$?` after a pipeline, you can miss errors in earlier stages.

In **Bash**, you can enable `pipefail`:

```bash
set -o pipefail
false | cat
printf 'pipeline status: %s\n' "$?"
```

Now the result is `1`. With `pipefail`, the pipeline status is the non-zero exit code of the **rightmost failing step**, or 0 if all succeeded. This is a feature of Bash and several other shells, **not a mandatory POSIX option in every `sh` shell**.

Bash also provides the `PIPESTATUS` array containing the exit status of each component in the **most recent** pipeline. Read or copy that array **immediately after the pipeline**, because running another command can overwrite the status information:

```bash
false | true
trang_thai=("${PIPESTATUS[@]}")
printf 'Buoc 1=%s, buoc 2=%s\n' "${trang_thai[0]}" "${trang_thai[1]}"
```

### 8.2. When `head` closes a pipe early

If B only needs the first few lines:

```bash
lenh_tao_nhieu_du_lieu | head -n 5
```

`head` may read 5 lines and close the read end; the program on the left still trying to write may hit **SIGPIPE**. With `pipefail`, the pipeline can sometimes be marked failed because the data-producing step encountered SIGPIPE even though the goal of *getting the first 5 lines* was achieved. In such cases, analyze in the context of the pipeline; do not disable all error checks just to report success.

Another issue is that **a pipeline may not fail the entire program if wrong results are simply printed to stdout**. Therefore, tests should inspect output contents, data boundaries, record counts, and exit codes, rather than relying only on a final status message.

## 9. How do command sequences, redirections, and pipes differ?

Similar-looking symbols carry different meanings:

| Bash/POSIX syntax | Meaning | Connects stdout to stdin? |
| --- | --- | --- |
| `A ; B` | Run A then B, regardless of whether A succeeds or fails | **No** |
| `A && B` | Run B only if A returns code 0 | **No** |
| `A || B` | Run B only if A returns non-zero | **No** |
| `A | B` | Connect A's stdout to B's stdin as a pipeline | **Yes** |
| `A > file` | Redirect A's stdout to a file | **No**, target is a file |
| `A < file` | Feed A's stdin from a file | **No**, source is a file |
| `A 2> loi.log` | Redirect A's stderr to a file | **No**, target is a file |

Example:

```bash
mkdir -p ket_qua && printf 'OK\n' > ket_qua/trang_thai.txt
```

This is **exit-code-based execution control**: if creating the directory succeeds, `printf` runs. No data is passed through a pipe between `mkdir` and `printf`.

If you are using **PowerShell 5.1**, the operators `&&` and `||` **do not have the same supported syntax as Bash**; do not copy Bash examples into every terminal blindly. PowerShell 7 and later add pipeline chain operators, though interpretation and native command behavior still need checking by version.

## 10. PowerShell and Unix shells: same idea, different data model

On Windows, **PowerShell** also has pipelines `|`, output redirection, and information streams, but PowerShell does not solely pass text like typical POSIX pipelines. **Between PowerShell cmdlets**, the pipeline primarily passes **.NET objects**. When interacting with native programs like `python.exe` or `sort.exe`, the shell must convert between objects/text/bytes according to its rules and version.

Here is a PowerShell example using cmdlets:

```powershell
'OK', 'FAIL', 'OK', 'OK', 'FAIL' |
    Group-Object |
    Sort-Object Count -Descending |
    Select-Object Name, Count
```

Here, `Group-Object` creates **group objects** with `Name` and `Count` properties; `Sort-Object` sorts by the `Count` property. The mental model differs from `sort | uniq -c | sort -nr` of Unix text tools.

### 10.1. Reading and writing files in PowerShell

```powershell
Get-Content -LiteralPath 'truy_cap.txt' |
    Group-Object |
    Sort-Object Count -Descending |
    Select-Object Name, Count
```

To save **text data**, you can use:

```powershell
'Dong thu nhat' | Set-Content -LiteralPath 'ghi_chu.txt'
'Dong thu hai' | Add-Content -LiteralPath 'ghi_chu.txt'
```

Depending on the PowerShell version, `>` generally relates to writing content to a file, but **encoding, newlines, binary handling, and native command streams** can differ from Bash. For data used across environments, explicitly choose an encoding and verify the result. In PowerShell, `Tee-Object -FilePath 'ban_sao.txt'` saves data and forwards objects down the pipeline.

### 10.2. Reading stderr in PowerShell

PowerShell has **multiple streams of its own**, in which the success stream and error stream are commonly referred to as **1** and **2** respectively in redirection syntax. You may see `2>` and `2>&1`, yet behavior with **cmdlets** versus **native processes** depends on the PowerShell version. Do not assume a native program's `stderr` is a .NET error object with the same semantics as an error emitted by a cmdlet.

If instructions are written for Bash, run them in **Linux/macOS Bash, WSL, or a compatible Bash environment**. If working in PowerShell, use PowerShell cmdlets and consult documentation for the version in use. The same `|` symbol does not guarantee two shells pass data of the same type.

## 11. Notes when processing real data

### 11.1. Encoding and record boundaries

Text in pipes often follows the convention **one line per record**, but real files may use UTF-8, BOM, CRLF, or various encodings. If Vietnamese characters display incorrectly or a filter fails to match lines, check the source and target encodings. Do not solve this by stripping accents or altering business data.

File names can contain spaces, newline characters, or leading dashes; therefore scripts processing lists of paths by splitting on lines and spaces can fail. Unix tools such as `find -print0` and `xargs -0` can use a **NUL delimiter** convention when safe file-name passing is needed, if supported by the system. This illustrates that **data formats must be agreed upon between pipeline steps**.

### 11.2. Commands in a pipeline can corrupt data

Redirecting `>` to an existing file can erase old contents. Commands that perform side effects—such as creating, deleting, or modifying files—must be checked carefully before connecting them to a list of paths. For important data, test on sample files first and write to a new file name before replacing original data.

Do not treat stdout as **unconditionally trusted** data. Output from another program may contain special characters, blank lines, invalid data, or user-controlled content. Scripts should parse data according to explicit formats and avoid concatenating untrusted data directly into shell commands for execution.

### 11.3. Sensitive data and logs

Redirection is convenient for collecting logs but also easily stores unwanted information. Do not pass passwords, access tokens, API keys, or private data into log-saving pipelines unnecessarily. Consider file read permissions, retention period, and how test data is deleted. Combining `2>&1` can cause logs to contain sensitive diagnostic messages as well.

### 11.4. Performance and memory

Pipes let processes transfer data without intermediate files and often allow incremental processing, yet **they do not guarantee constant memory consumption**: `sort` may need to store large amounts of data; a poorly written filter may read all of stdin into RAM. For large data, check whether tools support streaming lines, pagination, memory limits, or temporary file storage. This connects directly to **data structures, algorithms, and complexity**: a pipeline can be short syntactically while still consuming substantial time and resources.

## 12. Procedure for debugging a failing pipeline

When a chain of commands produces wrong or empty output, an effective debugging process is:

1. **Identify the shell and tool versions.** Bash, POSIX `sh`, zsh, PowerShell, and CMD differ in syntax and stream handling.
2. **Inspect the source data.** Does the file exist? Are there blank lines or different encodings? Are read permissions present?
3. **Run each step separately.** For instance, run `grep` alone, then `grep | cut`, then add `sort`. Compare outputs at each step.
4. **Use `tee` to capture intermediate output** if inspection is needed, while avoiding exposing sensitive data.
5. **Separate stderr from stdout.** Verify which step's error is appearing and whether it is accidentally mixed into data.
6. **Check exit codes.** With Bash, enable `pipefail` when intermediate failures must be detected.
7. **Verify data format alignment.** Does the right-hand command actually understand the output produced by the left-hand command?
8. **Re-test on representative data.** A pipeline working on 5 test lines may not correctly handle very large files or files containing special characters.

For example, if `uniq -c` prints two `OK` lines instead of one line with a combined count, first check whether `sort` ran properly. If a filter drops Vietnamese lines, check encoding and search patterns. If the output file is unexpectedly empty, check whether you redirected output **into the input file itself**.

## 13. Practice exercises

### Exercise 1 — Distinguishing the three streams

Given the Python program in section 2 and input data consisting of:

```text
3
xin_chao
-2
```

Predict which lines are written to stdout and which lines are written to stderr.

**Reference answer:** stdout contains `9` and `4` (in valid input order). stderr has the line `Bo qua gia tri khong hop le: xin_chao`. Using `print` on two separate streams does not guarantee their interleaved display order in the terminal.

### Exercise 2 — Redirection and appending

Given a file `a.txt` already containing `cu`, determine the effect of these two commands:

```bash
printf 'moi\n' > a.txt
printf 'them\n' >> a.txt
```

**Reference answer:** The first command replaces the old contents with `moi`. The second command appends `them`. The final result has two lines, `moi` and `them`, with `cu` no longer present.

### Exercise 3 — Counting data through a pipe

Given the lines `A`, `B`, `A`, `C`, `B`, `A`, construct a pipeline to count occurrences of each line and sort by count descending.

**Reference answer:**

```bash
sort file.txt | uniq -c | sort -nr
```

The counts are `A = 3`, `B = 2`, `C = 1`.

### Exercise 4 — Catching masked errors

Why can `false | cat` return code 0 even though one step failed? Which Bash feature helps detect errors in intermediate steps?

**Reference answer:** By default, the shell reports the exit status of the last command in the pipeline; `cat` can finish successfully. In Bash, `set -o pipefail` makes the pipeline reflect non-zero intermediate steps; `PIPESTATUS` allows inspecting each step's code.

### Exercise 5 — Choosing redirection

You have a program that produces valid reports on stdout but occasionally reports database connection errors on stderr. Write a command to save the report to `bao_cao.txt` and errors to `loi.txt` without mixing the two types of data.

**Reference answer (Bash):**

```bash
lenh_tao_bao_cao > bao_cao.txt 2> loi.txt
```

The name `lenh_tao_bao_cao` stands in for the actual program. If you need to append errors across multiple runs, replace `2>` with `2>>` and consider logging timestamps per run.

### Exercise 6 — Finding a design flaw

A team runs `sort < du_lieu.txt > du_lieu.txt` and discovers the source file is empty. Explain the cause and propose a workflow to avoid data loss.

**Reference answer:** The shell sets up overwrite redirection to the same file before `sort` reads it, truncating the file. Write output to a different file, verify the contents, and only then replace the original file using a safe workflow.

### Exercise 7 — Comparing Bash and PowerShell

What type of data does the pipeline `sort file.txt | uniq -c` process in Bash? Why can PowerShell use `Get-Content file.txt | Group-Object`?

**Reference answer:** Unix tools primarily accept and emit text/bytes via pipes; PowerShell cmdlets pass objects with properties, so `Group-Object` directly creates groups and counts their members.

## 14. Conclusion

**stdin, stdout, and stderr** are three standard communication channels that keep programs independent of keyboards, screens, files, or other data sources. The operators **`<`, `>`, `>>`, `2>`, `2>&1`** redirect the sources and destinations of each stream, while **`|`** connects one command's output to another command's input. To use them accurately, you must understand **redirection order, exit codes, buffering mechanisms, data boundaries, and differences across shells**. These principles form the foundation for automation, file processing, log analysis, and building toolchains by breaking problems down and composing simple steps into larger workflows.
