# Command Substitution and Its Effect on Trailing Newlines

A Bash command can print three lines to the terminal, yet when you capture its output with `$(command)` and store it in a variable, you discover that the trailing newline has disappeared. This is not a bug in `printf` or a file encoding error: it is a rule of **command substitution** in Bash and compatible shells. Without knowing this rule, a script can corrupt file formats, alter API payloads, or accidentally strip meaningful blank lines.

Within the **Expression Expansion** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson clarifies how to capture a command's output into an argument or variable—especially **the removal of trailing LF newline characters from the result**. We also examine quoting, argument splitting, pipelines, stdout/stderr streams, exit codes, and differences with PowerShell. The goal is not just memorizing syntax, but writing scripts whose outcomes are **predictable and testable**.

After studying this lesson, you will be able to:

- Explain the meaning of `$(command)` and the legacy backtick syntax in Bash.
- Accurately predict which LF characters are stripped from command substitution output.
- Distinguish **embedded newlines in the middle of a string** from **trailing newlines at the end of a string**.
- Use quoting to prevent word splitting and pathname expansion when receiving command output.
- Recognize when command substitution should not be used to read files or binary data.
- Preserve trailing newlines using an appropriate technique while still checking exit codes.
- Distinguish Bash `$(command)` from PowerShell's `$(...)` subexpression.

## 1. What Is Command Substitution?

**Command substitution** is the shell mechanism that executes a command (or command list), captures its **standard output (stdout)**, and replaces the expression with that output content.

Example in Bash:

```bash
today=$(date +%F)
printf 'Ngày hôm nay: %s\n' "$today"
```

If the date at runtime is 2026-12-04, the output might be:

```text
Ngày hôm nay: 2026-12-04
```

Conceptually, what happens:

1. Bash encounters `$(date +%F)` in the assignment.
2. Bash executes `date +%F` in a command substitution environment.
3. Bash captures the stdout of `date`.
4. Bash **removes all consecutive trailing LF characters** at the end of the captured content.
5. The remaining value becomes the value of the `today` variable.

Point 4 is especially important: `date` normally prints a trailing newline after the date, yet the `today` variable does not contain that newline.

```mermaid
flowchart TD
    A["Bash encounters $(command) expression"] --> B["Execute command"]
    B --> C["Capture stdout bytes"]
    C --> D["Strip all consecutive trailing LFs"]
    D --> E["Replace expression with remaining data"]
    E --> F["Continue quoting, splitting, or argument passing by context"]
```

This diagram focuses on the result you need to understand; the exact expansion order in Bash also depends on the syntactic context of the expression.

## 2. The Core Rule: Strip **All** Trailing LFs, Not Just One

In Bash, the result of `$(command)` has **every trailing LF newline character** removed. An LF is typically hexadecimal byte `0A` in Unix-style text data.

Try these three commands:

```bash
one=$(printf 'A\n')
two=$(printf 'A\n\n')
three=$(printf 'A\n\n\n')

printf '<%s>\n' "$one"
printf '<%s>\n' "$two"
printf '<%s>\n' "$three"
```

Output:

```text
<A>
<A>
<A>
```

Even though `printf` emitted one, two, and three trailing newlines respectively, all three variables contain only the letter `A`. The `<` and `>` delimiters in the example are added when printing so value boundaries are easy to see.

A prediction table:

| Stdout Produced by Command | Content After `$(...)` in Bash |
| --- | --- |
| `A` | `A` |
| `A\n` | `A` |
| `A\n\n\n` | `A` |
| `A\nB\n` | `A\nB` |
| `\n\n` | Empty string |
| No stdout | Empty string |

In the table, `\n` denotes **an actual LF character**, not the two characters backslash and `n`. This separates raw output data from source-code notation.

## 3. Newlines in the Middle of the String Are Preserved

Command substitution **does not delete all newlines**. It only strips consecutive LFs at the **end of the output**.

Example:

```bash
text=$(printf 'dòng một\ndòng hai\n\n')
printf '<%s>\n' "$text"
```

Displayed output:

```text
<dòng một
dòng hai>
```

The LF between `dòng một` and `dòng hai` remains because `dòng hai` follows it. The two LFs appearing after `dòng hai` are both stripped.

An accurate mental model:

```text
original stdout:  d ò n g _ m ộ t [LF] d ò n g _ h a i [LF] [LF]
                                   |                    \_____/
                                   |                    stripped
                               retained

variable value:   d ò n g _ m ộ t [LF] d ò n g _ h a i
```

If the data's meaning depends on whether there are one or more blank lines at the end, you cannot reconstruct the original number of trailing blank lines from the variable value after `$(...)` alone.

## 4. Using `printf` and `od` to Verify Byte by Byte

Terminals render newline characters by moving the cursor, making them hard to inspect visually. Use `printf` and a byte-inspection tool like `od`:

```bash
text=$(printf 'A\nB\n\n')

# Print variable value without adding an LF
printf '%s' "$text" | od -An -tx1
```

Expected output:

```text
 41 0a 42
```

In ASCII/UTF-8 encoding:

- `41` is the letter `A`.
- `0a` is one LF character in the middle.
- `42` is the letter `B`.

There is no `0a` after `42`. To compare against stdout **before command substitution**, run:

```bash
printf 'A\nB\n\n' | od -An -tx1
```

Output:

```text
 41 0a 42 0a 0a
```

**Why use `printf '%s'` instead of `echo`?** Because `echo` normally appends a newline, which can fool you into thinking the variable still contains a trailing LF. Moreover, `echo` behavior on strings starting with `-n` or containing backslashes varies across shells. When inspecting exact data, `printf` is far more reliable.

## 5. Quoting Decides One Argument vs. Splitting into Multiple Arguments

Two distinct mechanisms are often confused:

1. **Command substitution strips trailing LFs** when producing its result.
2. **Word splitting and globbing** can further process the result if the substitution is unquoted.

Example:

```bash
result=$(printf 'một hai\nba\n')

# One argument, preserving space and internal LF:
printf '<%s>\n' "$result"

# Unquoted: Bash can split on spaces and LF:
printf '<%s>\n' $result
```

First call:

```text
<một hai
ba>
```

Second call typically produces:

```text
<một>
<hai>
<ba>
```

Practical rule:

```bash
# Preserve as one argument:
command "$(some_command)"

# Pass variable-stored output as one argument:
command "$result"
```

Never leave command substitution results unquoted when you want to **preserve a single string**, especially for paths with spaces, `*` characters, or `[` brackets. When unquoted, pathname expansion after word splitting can also turn a pattern into **multiple filenames**.

Quoting **does not restore trailing LFs** already stripped by command substitution. It only prevents subsequent splitting/expansion stages.

## 6. Using `$(...)` Inside Double Quotes and Single Quotes

In Bash, command substitution is evaluated inside **double-quoted** strings, but **not** inside **single-quoted** strings:

```bash
printf 'Kết quả: <%s>\n' "$(printf 'hello\n')"
printf 'Kết quả: <%s>\n' '$(printf "hello\n")'
```

Output:

```text
Kết quả: <hello>
Kết quả: <$(printf "hello\n")>
```

Double quotes keep the command substitution result as part of a single argument; single quotes preserve the literal characters of the expression.

A concatenation example:

```bash
name=$(printf 'team A\n')
file="./reports/$name.txt"
printf '%s\n' "$file"
```

The result is `./reports/team A.txt`. The trailing LF from `printf` does not appear in the filename, while the space in `team A` is preserved because the assignment and variable expansion use proper quoting.

Do not assume that a quote mark **inside a command's output string** will be re-parsed by Bash as quoting syntax. The shell does not automatically re-parse data returned from command substitution.

## 7. Command Substitution Can Be Used Directly in Arguments

Command output does not have to be assigned to a variable first:

```bash
printf 'Thư mục hiện tại: %s\n' "$(pwd)"
printf 'Ngày: %s\n' "$(date +%F)"
```

Practical example generating a report filename:

```bash
report_name="report-$(date +%Y%m%d).txt"
printf 'Tên báo cáo: %s\n' "$report_name"
```

This works conveniently because `date` normally prints a trailing LF, and command substitution strips that LF.

With multi-line output, consider whether stuffing the data into **one argument** suits the receiving program. A tool might accept newlines in an argument yet not expect or handle that format properly.

## 8. Legacy Backtick Syntax and Why `$(...)` Is Preferred

Bash also supports the legacy command substitution syntax using **backticks**:

```bash
today=`date +%F`
printf '%s\n' "$today"
```

It likewise captures stdout and strips trailing LFs. However, backticks quickly become hard to read with multiple quotes or nested substitutions:

```bash
# Modern syntax, easy to nest and read:
value=$(printf 'Giá trị: %s\n' "$(date +%F)")
printf '%s\n' "$value"
```

For Bash and POSIX-compatible shells, prefer `$(command)` in new scripts. Still, **do not confuse** this syntax with PowerShell's `$(...)`: the notation looks alike, but the data model and semantics differ, as explained later.

## 9. Command Substitution Captures stdout; stderr Does Not Automatically Enter the Variable

A process normally has at least three standard streams:

- **stdin**: standard input stream.
- **stdout**: standard output stream, captured by command substitution.
- **stderr**: standard error stream, normally still printed to the terminal or routed via separate redirection.

Example:

```bash
message=$(
  printf 'thành công\n'
  printf 'cảnh báo\n' >&2
)

printf 'Giá trị biến: <%s>\n' "$message"
```

Typical output:

```text
cảnh báo
Giá trị biến: <thành công>
```

Because `cảnh báo` was written to stderr, it is not in `message`. If you genuinely want to capture both stdout and stderr, redirect stderr to stdout for the command group:

```bash
combined=$(
  {
    printf 'thành công\n'
    printf 'cảnh báo\n' >&2
  } 2>&1
)

printf '<%s>\n' "$combined"
```

In this case, both lines can appear in `combined`, and **any trailing LFs of the merged stdout stream** are still stripped. However, do not merge stderr by default: error messages and output data serve different purposes; mixing them can corrupt formats or leak sensitive diagnostic details.

## 10. Exit Code Is Not stdout Content

Command substitution captures **stdout data**, not the **exit code** as string content. A program can print text and still return a nonzero exit code:

```bash
if output=$(sh -c 'printf "partial\n"; exit 7'); then
  printf 'Thành công: %s\n' "$output"
else
  status=$?
  printf 'Lỗi mã %s; stdout thu được: <%s>\n' "$status" "$output" >&2
fi
```

In this example, `output` holds `partial` (trailing LF stripped), while the `if` condition receives exit code `7`. Data emitted **before the failure** can still be captured.

With a simple assignment:

```bash
output=$(some_command)
status=$?
```

`status` is normally the exit status of the last command substitution in that assignment. However, there is a pitfall when combined with builtins like `local`:

```bash
example() {
  local output
  if output=$(some_command); then
    printf 'OK: %s\n' "$output"
  else
    printf 'Không thể lấy dữ liệu\n' >&2
    return 1
  fi
}
```

You should **declare `local` and assign the result in two separate steps** so the exit code of the `local` builtin does not mask a failure of the inner command. The exit code must be checked immediately after the call, before another command overwrites `$?`.

## 11. Command Substitution Normally Runs in a Subshell Environment

In Bash, the body of a command substitution normally executes inside a **subshell environment**. Shell variable mutations inside it do not automatically propagate back to the calling shell:

```bash
state=before

captured=$(
  state=inside
  printf '%s\n' "$state"
)

printf 'Biến cha: %s\n' "$state"
printf 'Đã thu: %s\n' "$captured"
```

Output:

```text
Biến cha: before
Đã thu: inside
```

**External side effects can still happen**: commands inside can write files, make network calls, or alter resources outside the shell. The subshell rule only explains why changes to internal shell variables and state do not propagate directly back.

Additionally, `set -e` (*errexit*) behavior inside command substitution has exceptions and varies across Bash versions or modes. Do not rely on `set -e` to automatically catch every failure inside `$(...)`; when reliability matters, check exit codes explicitly.

## 12. Why Shouldn't Command Substitution Be Used to Copy Files Verbatim?

Consider:

```bash
content=$(cat -- "./report.txt")
```

If `report.txt` ends with one or more LFs, `content` **no longer contains** those LFs. If you later write it back with:

```bash
printf '%s' "$content" > "./copy.txt"
```

then `copy.txt` is not necessarily byte-for-byte identical to `report.txt`. Even if someone writes:

```bash
printf '%s\n' "$content" > "./copy.txt"
```

that **adds exactly one new LF**—it cannot recover the original count of trailing LFs.

When you need an **exact file copy**, use direct file read/write tools instead of shell variables:

```bash
cp -- "./report.txt" "./copy.txt"
```

Or if passing raw data to a program, use redirection or a pipeline as needed:

```bash
some_program < "./report.txt"
cat -- "./report.txt" | some_program
```

Neither approach packs file contents into a shell variable, so neither is subject to command substitution's trailing-LF stripping rule. Choose based on how the program reads stdin, handles exit codes, and participates in pipelines.

## 13. How to Preserve Trailing LFs When You Must Store Text in a Bash Variable

In some scripts, you need to preserve the **exact number of trailing LFs** while still storing text in a variable. One technique is to **append a non-LF sentinel character to the end of stdout inside the same command substitution**, then strip exactly that sentinel afterward.

Example:

```bash
raw=$(
  printf 'A\nB\n\n'
  printf '.'
)

# Remove only the trailing '.' that we appended:
raw=${raw%.}

printf '%s' "$raw" | od -An -tx1
```

Output:

```text
 41 0a 42 0a 0a
```

**Why does it work?** When the command substitution finishes, stdout ends with `.` rather than LF. Bash therefore does not strip the two LFs right before `.`. Afterward, `${raw%.}` removes only the single trailing period added by the script, leaving the original LFs intact.

This technique has limitations you must know:

1. It only works for **text containing no NUL bytes**, since Bash variables cannot store NUL bytes.
2. The period must be emitted **after all data** inside the same command substitution output.
3. If you merely write `raw=$(some_command; printf '.')`, the exit status of `printf` can mask a failure of `some_command`. Track the source command's status separately if it can fail.
4. Use `${raw%.}` to strip **only the final sentinel character**, not a general trim operation that might delete valid data.

An example preserving error status while keeping trailing LFs:

```bash
raw=$(
  cat -- "./report.txt"
  source_status=$?
  printf '.'
  exit "$source_status"
)
status=$?
raw=${raw%.}

if (( status != 0 )); then
  printf 'Không đọc được dữ liệu đầy đủ (status=%s)\n' "$status" >&2
else
  printf '%s' "$raw" > "./output.txt"
fi
```

This example checks `cat`'s exit status and avoids writing the destination file if the source failed. It does not turn a shell variable into binary-safe storage; for strict byte-level preservation, still operate directly on files or streams.

## 14. NUL Bytes, Binary Data, and Shell Variable Limits

A Bash variable cannot store **NUL** bytes (`00`). If command substitution receives stdout containing NUL bytes, those bytes are not preserved in the variable; modern Bash versions may warn that NUL bytes were ignored in command substitution.

Example purely for observation:

```bash
binary_like=$(printf 'A\0B\n')
printf '%s' "$binary_like" | od -An -tx1
```

In typical Bash, only the bytes for `AB` remain (and the trailing LF is also stripped). Warning and handling behavior can differ across versions and shells; never use this pattern to manipulate binary data.

Safer alternatives:

- Keep binary data in **files** and use appropriate copy tools.
- Pass data between programs through **pipes** without storing it in shell variables.
- If an application genuinely requires representing data inside a string variable, use an **explicit text encoding contract** such as Base64 and decode it in the receiving program; remember command substitution still strips any trailing LF from the encoded output.

Never rely on `printf '%s' "$data"` looking visually similar to the original to conclude the content was preserved byte-for-byte.

## 15. The CRLF Case: Not All Line Endings Are the Same

On Unix, text lines typically end with LF (`0A`). Many Windows files use CRLF pairs (`0D 0A`). Bash command substitution strips **trailing LF**, not **CR** (`0D`).

Example:

```bash
value=$(printf 'A\r\n')
printf '%s' "$value" | od -An -tx1
```

Output:

```text
 41 0d
```

Byte `0A` was removed, while `0D` remains in the variable. As a result, the value can look like `A` in the terminal yet carry a hidden trailing carriage return. Using it as a filename, argument, or comparison string can cause confusing bugs.

Do not blindly apply `tr -d '\r'` to all output: that deletes **every CR**, even CRs that might be meaningful inside data. When normalizing CRLF, do so based on the **data source's format contract** and test on real samples.

## 16. Command Substitution and Pipelines Have Two Layers of Exit Codes

A command substitution can contain a pipeline:

```bash
result=$(producer | filter)
```

In Bash, unless configured otherwise, a pipeline's exit code is normally the exit code of the **last command**. Thus `producer` could fail while `filter` returns 0, causing the script to miss the upstream error.

Consider Bash's `pipefail` option when a pipeline should fail if any component fails:

```bash
set -o pipefail

if result=$(producer | filter); then
  printf 'Kết quả: %s\n' "$result"
else
  printf 'Pipeline thất bại\n' >&2
fi
```

This snippet illustrates the **mechanism**; `producer` and `filter` are placeholder names that must be replaced with real programs before running. With `pipefail` enabled, the pipeline's exit code reflects the failing component appropriately rather than only the last command.

Keep two independent dimensions in mind: **stdout** may have been partially captured with trailing LFs stripped, while the **exit code** indicates whether execution succeeded. Never determine success solely by checking whether the variable is non-empty.

## 17. Comparing with PowerShell: `$(...)` Is Not Bash Command Substitution

PowerShell also has `$(...)` syntax, but there it is a **subexpression** that evaluates a PowerShell expression or pipeline. It does not follow Bash's rule of "capture stdout bytes and strip all trailing LFs."

Example in PowerShell:

```powershell
$name = 'Linh'
$message = "Xin chào, $($name.ToUpperInvariant())"
Write-Output $message
```

The output is `Xin chào, LINH`. Here `$(...)` evaluates a method call to build string content; it does not have to spawn an external program.

PowerShell can also capture command output into a variable:

```powershell
$items = Get-ChildItem -File
$names = $items | Select-Object -ExpandProperty Name
```

PowerShell passes **objects** through the pipeline and converts multi-object output into variables/arrays. Do not infer that its results match Bash's stdout capture and trailing-LF stripping.

If the goal is to read a **file's entire text**, including trailing LFs, PowerShell can use:

```powershell
$text = Get-Content -LiteralPath '.\report.txt' -Raw
```

The `-Raw` parameter reads the text content as a single multi-line string and typically preserves newline characters present in the file. By contrast, default `Get-Content` emits lines as string objects without preserving line boundaries as a single byte block.

When **binary data preservation** is required in PowerShell/.NET, use a byte-reading API such as `[System.IO.File]::ReadAllBytes(...)` instead of a string representation. When capturing native program output, PowerShell applies version-specific text/argument handling and does not necessarily store raw stdout bytes verbatim in a variable.

## 18. Distinguishing Command Substitution from Process Substitution

In Bash, these two syntaxes are easy to confuse:

```bash
# Command substitution: replaced with processed stdout text
captured=$(printf 'A\n\n')

# Process substitution: provides a path/stream source for a program to read
cat <(printf 'A\n\n')
```

`$(...)` produces **result text** during shell expansion; `<(...)` is **process substitution**, providing a special pathname (typically pointing to a stream) for a program to read.

In the second example, `cat` reads the stream source and prints both LFs as received, because the content is never stored in a variable via command substitution. `<(...)` is a feature of Bash and some other shells; it is not universal POSIX `sh` syntax and should not be copied directly to PowerShell.

If the goal is simply feeding one program's stdout into another program's stdin, a **pipeline** is usually the clearest form:

```bash
printf 'A\n\n' | cat
```

A pipeline does not apply `$(...)`'s trailing-LF stripping rule. Do not confuse "a program reading an input stream" with "the shell capturing all stdout and turning it into argument text."

## 19. Diagnostic Workflow When Losing Trailing Lines or Getting Wrong Content

When a script produces a file missing a trailing newline or splits arguments improperly, check in order:

1. **Identify the actual shell**: Bash, Zsh, PowerShell, or `cmd.exe`? Never apply one shell's rules to all.
2. **Locate command substitutions**: is `$(command)` or backtick syntax used in Bash?
3. **Inspect raw stdout in bytes**: use `command | od -An -tx1` on non-sensitive test data; do not use `echo` as proof.
4. **Inspect the post-substitution value**: `printf '%s' "$result" | od -An -tx1` to see which LFs remain.
5. **Check quoting**: do `"$(command)"` or `"$result"` keep spaces and internal LFs as a single argument?
6. **Separate stdout/stderr**: are error messages on stderr? Were streams accidentally merged with `2>&1`?
7. **Check exit codes**: did the source command or a pipeline stage fail? Was it masked by `local` or a sentinel `printf`?
8. **Clarify the data goal**: do you need a short value with trailing LFs stripped, a text block preserving LFs, or byte-for-byte fidelity?
9. **Pick the matching mechanism**: command substitution for short values; sentinel if text must retain LFs; files/pipes/byte APIs when raw data fidelity is required.

When troubleshooting real data, avoid printing tokens, passwords, access keys, or full sensitive payloads to logs. Reproduce the issue with harmless test strings like `A\nB\n\n` before touching critical data.

## 20. Practice Exercises

**Exercise 1 — Predict Trailing LFs.** Before running, predict the output of `text=$(printf 'hello\n\n\n')` followed by `printf '<%s>\n' "$text"`. How many LFs are inside the variable?

**Exercise 2 — Internal LFs.** With `text=$(printf 'a\nb\n\n')`, use `od -An -tx1` to verify that the middle LF is kept while the trailing LFs are stripped.

**Exercise 3 — Quoting.** Run `text=$(printf 'one two\nthree\n')`, then compare `printf '<%s>\n' "$text"` and `printf '<%s>\n' $text`. Explain why the argument counts differ.

**Exercise 4 — Empty String.** If stdout consists only of three LFs, what value does command substitution return? Distinguish that case from a command that prints no stdout and exits with a failure code.

**Exercise 5 — Recovering Trailing LFs.** Use the sentinel-character technique and `${value%.}` to preserve three trailing LFs at the end of a string. Verify with `od`, not visually.

**Exercise 6 — Exit Code.** Write a command that prints `partial` and exits with code `7`. Use `if output=$(...)` to capture stdout and check the exit code without confusing "has output" with "succeeded."

**Exercise 7 — CRLF.** Predict the bytes in the variable after `value=$(printf 'A\r\n')`. Why does `0D` remain when `0A` is stripped?

**Exercise 8 — Text File.** Create a test file with two trailing LFs. Compare the bytes of the original file with a file written from `content=$(cat file)` and `printf '%s' "$content"`. State how to copy if bytes must be preserved identically.

**Exercise 9 — Process Substitution and Pipeline.** Compare `cat <(printf 'A\n\n')`, `printf 'A\n\n' | cat`, and `text=$(printf 'A\n\n')`. Which case is subject to the trailing-LF stripping rule?

**Exercise 10 — Bash and PowerShell.** Explain why `$(...)` in PowerShell is called a subexpression rather than a mechanism that preserves or strips LFs by Bash rules. Use `Get-Content -Raw` to show how to read multi-line text in PowerShell.

## 21. Key Takeaways

- **Bash command substitution `$(command)` captures stdout and strips all consecutive trailing LFs**, not just one.
- **Internal LFs within the data are preserved** in command substitution output; subsequent word splitting is a separate mechanism.
- **Double quotes preserve argument boundaries** when using `"$(command)"` or `"$variable"`, but cannot restore trailing LFs already stripped.
- **Do not use `echo` to verify bytes**: use `printf '%s'` combined with `od` on test data.
- **Exit code and stdout are independent**: check program and pipeline failures before trusting captured data.
- **Do not use Bash variables to store binary data or copy files byte-for-byte**: NUL bytes are not preserved and trailing LFs are stripped.
- **Appending and then stripping a sentinel** can preserve trailing LFs in text, but requires explicit handling of source errors.
- **`$(...)` in PowerShell means subexpression** and should not be assumed to share Bash's stdout and trailing-LF rules.

Understanding command substitution helps you choose properly among variables, arguments, pipelines, and files—keeping automation data accurate and diagnosing subtle end-of-string differences across Bash and PowerShell.
