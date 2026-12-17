# Conditional Checks in POSIX-Style Shells

## 1. Conditions in the Shell Are Based on Execution Status

In many programming languages, `if` checks a Boolean expression. In a POSIX-style shell, `if` checks the **exit status of a command list**: **0** means success, and **non-zero** means failure or a special case defined by the program. A condition can be a comparison, a function, or an actual command.

```sh
if true; then
    printf 'The then branch runs\n'
fi

if false; then
    printf 'Not printed\n'
else
    printf 'The else branch runs\n'
fi
```

The `true` and `false` commands return a success/failure status without needing to print a Boolean value to stdout.

This lesson belongs to the **Conditions and Loops** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. This topic helps you master the command line, paths, quoting, environment variables, streams, pipelines, and exit codes when writing safe, testable scripts. The lesson emphasizes **POSIX sh** syntax while contrasting it with Bash and PowerShell to avoid copying code into the wrong environment.

```mermaid
flowchart TD
    A["Execute conditional command"] --> B{"Exit code is 0?"}
    B -->|"Yes"| C["then branch"]
    B -->|"No"| D["elif / else branch"]
    C --> E["Continue execution"]
    D --> E
```

### 1.1. POSIX sh Is Not Synonymous with Bash

A script often uses the `#!/bin/sh` shebang to run in a POSIX-compatible shell environment. Depending on the machine, `/bin/sh` may point to `dash`, Bash in a compatibility configuration, or another shell. Therefore:

- Prefer `if`, `test`, `[ ]`, `case`, `&&`, `||`, `while`, and `until`.
- **Do not use `[[ ... ]]`, `(( ... ))`, or `=~`** as default POSIX sh conditional syntax; these are common extensions in Bash and other shells.
- Do not assume that a script running with `bash script.sh` will necessarily run with `sh script.sh`.

## 2. The `if / elif / else / fi` Structure

```sh
mode='preview'

if [ "$mode" = 'preview' ]; then
    printf 'Preview only\n'
elif [ "$mode" = 'apply' ]; then
    printf 'Apply branch (no files modified yet)\n'
else
    printf 'Unsupported mode\n' >&2
fi
```

- `if` starts a conditional command list.

- `then` contains the branch that runs if the condition has an exit status of **0**.

- `elif` tries a new condition if the preceding branches were not selected.

- `else` is the fallback branch; it may be omitted.

- `fi` closes the conditional block.

The semicolon in `if [ ... ]; then` separates syntactic parts on the same line. You can write across multiple lines without needing `;` right before `then`:

```sh
if [ "$mode" = 'preview' ]
then
    printf 'OK\n'
fi
```

### 2.1. Checking an **Actual Command** Directly

```sh
# Only run when sample.log already exists:
if grep -q -e 'ERROR' < 'sample.log'; then
    printf 'Found string ERROR\n'
fi
```

`grep` returns an exit status itself. Do not write `if [ grep ... ]`: the `[` bracket is not syntax for wrapping any arbitrary command, but rather **a separate test command**. Some commands like `grep` may return 1 when there is no match and another code on error. If you need to distinguish between them, inspect the status in the `else` branch.

## 3. `test` and `[ ]` Are Test Commands

In POSIX sh, the following two forms have equivalent meaning:

```sh
name='Lan'

if test "$name" = 'Lan'; then
    printf 'test: match\n'
fi

if [ "$name" = 'Lan' ]; then
    printf 'bracket: match\n'
fi
```

The `[` command has a **mandatory closing argument `]`**, so spaces are required:

```sh
# Correct:
[ "$name" = 'Lan' ]

# Wrong: missing space before ]
# [ "$name" = 'Lan']

# Wrong: missing space after [
# ["$name" = 'Lan' ]
```

In the shell, every space or quote boundary affects the **argument list**. The `test` command parses those arguments to perform the check; it does not read a Boolean expression using syntax like JavaScript or PowerShell.

| Syntax | Checked Result |
| --- | --- |
| `[ -n "$value" ]` | Non-empty string |
| `[ -z "$value" ]` | Empty string |
| `[ "$a" = "$b" ]` | Two strings are equal |
| `[ "$a" != "$b" ]` | Two strings are different |
| `[ "$n" -eq 5 ]` | Integer equals 5 |
| `[ "$n" -gt 5 ]` | Integer is greater than 5 |
| `[ -f "$path" ]` | Regular file |
| `[ -d "$path" ]` | Directory |

When the check evaluates to true, the command usually returns **0**; when false, it usually returns **1**. A syntactically invalid expression may return another error code. Therefore, do not confuse "condition not met" with "broken condition syntax".

## 4. String Checks: Quoting Variables and Distinguishing Empty vs. Unset

```sh
actual='not ready'
expected='not ready'
empty_text=''

if [ "$actual" = "$expected" ]; then
    printf 'Strings match\n'
fi

if [ -z "$empty_text" ]; then
    printf 'Empty string\n'
fi

if [ "$actual" != 'failed' ]; then
    printf 'Not failed\n'
fi
```

**Always quote variable expansions as a single argument** inside `[ ... ]` in POSIX style. If unquoted, a value containing spaces can be split into multiple arguments, and wildcards like `*` can be expanded against filenames.

```sh
# Avoid:
# [ $actual = 'not ready' ]
# [ -n $empty_text ]
```

For string comparison, use the **`=`** operator instead of relying on `==` (an extension in some shells). POSIX `test` also has no portable lexicographical ordering `<`/`>` operator: outside quotes, those two characters are also shell redirection syntax.

### 4.1. Unset Variables and `set -u`

If a script enables `set -u` (*nounset*), reading an unassigned variable via `"$value"` can cause an error. The POSIX expansion `${value-}` yields an empty string if the variable is unset:

```sh
unset optional
value=${optional-}

if [ -z "$value" ]; then
    printf 'No content\n'
fi
```

When you need to know whether a variable has been set **even if its value is the empty string**, use the `${optional+x}` expansion:

```sh
if [ "${optional+x}" = 'x' ]; then
    printf 'Variable is set\n'
else
    printf 'Variable is unset\n'
fi
```

| Syntax | If unset | If set to empty |
| --- | --- | --- |
| `${var-default}` | `default` | Empty string |
| `${var:-default}` | `default` | `default` |
| `${var+x}` | Empty string | `x` |
| `${var:+x}` | Empty string | Empty string |

Note that `-z` only checks **string length**; it does not automatically determine whether the user actually passed an argument or whether the variable is still unset.

## 5. Integer Comparisons: Do Not Confuse with String Comparisons

POSIX `test` integer operators:

| Operator | Meaning |
| --- | --- |
| `-eq` | Equal |
| `-ne` | Not equal |
| `-gt` | Greater than |
| `-ge` | Greater than or equal |
| `-lt` | Less than |
| `-le` | Less than or equal |

Example:

```sh
retry_count=3

if [ "$retry_count" -ge 3 ]; then
    printf 'Retry threshold reached\n'
fi

if [ "$retry_count" -ne 0 ]; then
    printf 'Retries have occurred\n'
fi
```

`=` checks whether **two strings have the same characters**; `-eq` checks whether **two integers are numerically equal**. For example, `'08'` and `'8'` differ as strings, yet may represent the same numeric value in the numeric comparison context of a `test` implementation.

### 5.1. Validating Format Before Comparing

If `count` comes from a command-line argument, validate for emptiness, invalid characters, and value range instead of letting `test` accept `abc` or `12x` as numbers:

```sh
#!/bin/sh

count=${1-}
case $count in
    ''|*[!0-9]*)
        printf 'ERROR: count must be a non-negative integer\n' >&2
        exit 2
        ;;
esac

if [ "$count" -gt 10 ]; then
    printf 'Count exceeds 10\n'
else
    printf 'Count is in range 0..10\n'
fi
```

The pattern `*[!0-9]*` in `case` checks whether the string contains **at least one character that is not a digit 0–9**. This is a **non-negative integer** validation policy, so it intentionally rejects `+` or `-` signs. To accept negative numbers, a different policy is required.

An all-digit string can still be **too large** for the integer range handled by `test`, so real applications may need length and range bounds. Do not use a complex arithmetic expression on unvalidated data as an "input filter".

Because the example uses `exit`, save it to a script file and invoke `sh ./script.sh ...`; do not paste it directly into your terminal if you do not want to terminate your interactive shell.

### 5.2. POSIX Arithmetic with `$((...))`

The POSIX shell supports **arithmetic expansion**:

```sh
attempt=2
attempt=$((attempt + 1))
printf 'Attempt=%s\n' "$attempt"
```

This is a way to compute a value inside a script, **different** from Bash's `(( attempt++ ))` syntax when used as a conditional command. For external numeric data, you must still validate format and range; some representations with leading zeros or large values can have environment-dependent semantics and cause arithmetic errors.

## 6. File and Directory Checks

The shell often needs to decide whether to read or skip a path. Common POSIX operators:

| Check | Purpose |
| --- | --- |
| `[ -f "$path" ]` | Path refers to a regular file |
| `[ -d "$path" ]` | Path refers to a directory |
| `[ -r "$path" ]` | Checks read permission in the execution context |
| `[ -w "$path" ]` | Checks write permission in the execution context |
| `[ -x "$path" ]` | Checks execute/search permission depending on object type |
| `[ -s "$path" ]` | File exists and has size greater than 0 per check semantics |

Path check example:

```sh
input='records.txt'

if [ -f "$input" ] && [ -r "$input" ]; then
    printf 'Can attempt to read file: %s\n' "$input"
else
    printf 'Readable regular file not found: %s\n' "$input" >&2
fi
```

Quote `"$input"` so that a path containing spaces, wildcards, or special characters remains **a single argument**. Combine multiple checks with shell `&&` instead of chaining ambiguous `test` operators.

### 6.1. A Path Check Does Not Guarantee the Subsequent Operation Will Succeed

Between the moment `[ -r "$input" ]` runs and the moment an actual tool opens the file, the file may be modified, have its permissions changed, or be deleted. This is the *time-of-check to time-of-use* (**TOCTOU**) risk. A passing check only helps select a branch; it is not a guarantee.

Therefore, you must **check the exit status of the read/write operation itself**:

```sh
if cat < "$input"; then
    printf 'File read succeeded\n' >&2
else
    read_status=$?
    printf 'File read failed, status=%s\n' "$read_status" >&2
fi
```

Notice that the `else` branch captures `$?` **right before logging**, so it is not overwritten by `printf`. Writing `cat < "$input"` also makes the shell open the file as stdin itself; if the redirection cannot be set up, the command may not run at all.

### 6.2. Symlinks, Directories, and Effective Permissions

Many file checks operate on the target object a path points to, including after following symbolic links; a broken link may fail `-f` or `-d`. Access permissions also depend on the executing account, groups, ACLs, mount options, and other security mechanisms. Do not rely solely on `-r`/`-w` to conclude that a user or process can definitely perform every desired operation.

For scripts running with elevated privileges, add checks on the **trustworthiness of the directory/path and operation type**, not merely whether the path exists.

## 7. `case`: Checking Multiple Values and Portable Character Patterns

When matching a variable against multiple values or a simple pattern, `case` is often easier to read and safer than multiple `[ ... ]` calls.

```sh
mode=${1-preview}

case $mode in
    preview)
        printf 'Preview only\n'
        ;;
    verify|check)
        printf 'Verify only\n'
        ;;
    apply)
        printf 'Apply mode (example does not modify data)\n'
        ;;
    *)
        printf 'Unsupported mode: %s\n' "$mode" >&2
        exit 2
        ;;
esac
```

In the `verify|check)` pattern, the `|` symbol separates **two pattern alternatives** of the same `case` condition, not a pipeline. The `*` pattern matches all remaining values. `;;` ends the branch, and `esac` closes the structure.

`case` patterns use the **shell pattern** language, not regex. For example:

```sh
filename='worker.log'

case $filename in
    *.log) printf 'Log file\n' ;;
    *.csv) printf 'CSV file\n' ;;
    *)     printf 'Other format\n' ;;
esac
```

In `*.log`, the `*` is part of the `case` pattern, not a command listing files on disk. Similarly, `case $value in ...` matches a **string value** and does not check whether a file exists.

### 7.1. Using `case` to Validate a Fixed Set of Values

```sh
environment=${APP_ENV-development}

case $environment in
    development|staging|production)
        printf 'Valid environment: %s\n' "$environment"
        ;;
    *)
        printf 'Invalid environment\n' >&2
        exit 2
        ;;
esac
```

This is a useful **allowlist check** before a script selects a configuration, directory, or service. Do not replace a `case` block by interpolating environment values directly into a command string and calling `eval`.

## 8. Combining Conditions with `&&`, `||`, and `!`

In POSIX shell, `&&` and `||` are **command list control operators** based on execution status:

- `A && B`: runs `B` only if `A` succeeds.
- `A || B`: runs `B` only if `A` fails.
- `! A`: negates the success/failure status of the corresponding pipeline or list according to context.

Example:

```sh
value='ready'

[ "$value" = 'ready' ] && printf 'Ready\n'
[ "$value" = 'failed' ] || printf 'Not failed\n'
```

When multiple conditions are needed in `if`, write:

```sh
path='records.txt'

if [ -f "$path" ] && [ -r "$path" ]; then
    printf 'Can attempt to read records.txt\n'
else
    printf 'File does not meet conditions\n' >&2
fi
```

### 8.1. Why Should You Avoid `-a`/`-o` Inside `test`?

`test` in different environments has ambiguous edge cases when combining `-a` (*AND*) and `-o` (*OR*) with varying argument counts and contents. To avoid portability bugs, **do not write**:

```sh
# Avoid:
# [ -f "$path" -a -r "$path" ]
# [ "$a" = x -o "$a" = y ]
```

Replace them with `[ -f "$path" ] && [ -r "$path" ]` or `case`. This uses **shell AND/OR semantics** instead of relying on the precedence and argument-parsing rules of the `test` command.

### 8.2. `&&` and `||` Have Equal Precedence in POSIX Shell

In a POSIX command list, `&&` and `||` are evaluated strictly **left to right**, rather than `&&` always having higher precedence than `||` as in many programming languages.

```sh
true || false && printf 'This line is still printed\n'
```

Here, `true || false` succeeds, so the `&& printf ...` part still runs. If you intend a compound condition, use **nested `if` blocks** or command grouping with verified semantics instead of relying on intuition from another language.

### 8.3. Negating Status Can Lose the Original Error Code

```sh
if ! grep -q -e 'ERROR' < 'sample.log'; then
    printf 'No match or encountered an error\n' >&2
fi
```

Here, the `then` branch runs when `grep`'s status is non-zero. However, that could mean **no match** or a **read error**, and the `!` operator already inverted the exit code. If you need to distinguish accurately, write:

```sh
if grep -q -e 'ERROR' < 'sample.log'; then
    printf 'Match found\n'
else
    grep_status=$?
    if [ "$grep_status" -eq 1 ]; then
        printf 'Not found\n'
    else
        printf 'Grep error: %s\n' "$grep_status" >&2
    fi
fi
```

The condition above aligns with the common `grep` exit code convention. When automating across multiple systems, verify the documentation of the `grep` version in use.

## 9. Checking Command Status, Functions, and `return`

In POSIX sh, a shell function can return an **exit status** via `return`. This is how you let `if` check a multi-step operation:

```sh
check_mode() {
    case $1 in
        preview|verify) return 0 ;;
        *)              return 2 ;;
    esac
}

if check_mode 'preview'; then
    printf 'Mode is allowed\n'
else
    status=$?
    printf 'Invalid, code=%s\n' "$status" >&2
fi
```

- The function definition form `check_mode() { ...; }` is POSIX syntax. Do not use the `function` keyword as a POSIX requirement.

- `return N` ends the function and gives the caller status `N`; `exit N` terminates the current script/shell. Do not place an unconditional `exit` inside a library function that may be reused by another shell.

- Variables set inside a POSIX function do not have local scope by default as in many languages. `local` is very common in Bash, but it is not a required portable utility of POSIX sh; avoid overwriting the caller's variables if possible.

### 9.1. The Final Status of an `if` Block Can Be Surprising

An `if` block is a **compound command with its own status**. When no condition is true and there is no `else` branch, the status of the entire construct is **0** according to POSIX:

```sh
if false; then
    printf 'Does not run\n'
fi

printf 'Status of if: %s\n' "$?"
```

This does not mean the `false` command succeeded. It means **the `if` construct completed without taking a branch**. If you write a check function and leave an `if` without an `else` branch as the last command, you may accidentally return 0.

Therefore, for functions with a "true/false check" contract, use explicit `return 0`/`return N` statements at the required points instead of inferring an error code from a sequence of statements.

### 9.2. Save `$?` Before Logging

```sh
if grep -q -e 'ERROR' < 'sample.log'; then
    printf 'Found\n'
else
    original_status=$?
    printf 'Grep returned %s\n' "$original_status" >&2
fi
```

Every subsequent command can alter the status reflected by `$?`. Save `original_status=$?` at the **start of the else branch**; do not print logs first and then query `grep`'s status.

## 10. Loop Conditions for `while` and `until`

In POSIX shell, `while` repeats **as long as the condition command list returns 0**. `until` repeats **as long as the condition command list does not return 0**:

```sh
counter=0

while [ "$counter" -lt 3 ]; do
    counter=$((counter + 1))
    printf 'While: %s\n' "$counter"
done
```

The output is `While: 1`, `While: 2`, `While: 3` in sequence. When `counter` reaches 3, `[ "$counter" -lt 3 ]` becomes false and the loop ends.

Similarly with `until`:

```sh
attempt=0

until [ "$attempt" -ge 3 ]; do
    attempt=$((attempt + 1))
    printf 'Until: %s\n' "$attempt"
done
```

This loop runs while `attempt < 3` and stops when `[ "$attempt" -ge 3 ]` is true. Both examples have **clear stopping conditions**; do not create infinite retries in automation scripts without a time or attempt limit policy.

### 10.1. Reading Line by Line: `read` as the Condition

```sh
while IFS= read -r line || [ -n "$line" ]; do
    printf 'Line=<%s>\n' "$line"
done < 'input.txt'
```

- `read -r` preserves backslashes in the data instead of treating them as `read` escapes.

- `IFS=` preserves leading and trailing whitespace in the line.

- The `|| [ -n "$line" ]` part handles a final line that has content **but no trailing newline**.

- The redirection `< 'input.txt'` attaches the file to stdin for the entire loop; the file must exist and have read permission.

For data that must preserve NUL bytes or binary data, line-by-line reading is unsuitable; use a different format/protocol and appropriate tools.

### 10.2. Avoiding Variable Loss from a Loop Inside a Pipeline

```sh
count=0

printf 'one\ntwo\n' |
while IFS= read -r line; do
    count=$((count + 1))
done

printf 'Count in caller may remain: %s\n' "$count"
```

In many POSIX shells, the `while` loop on the right side of a pipe runs in a subshell environment; the `count` variable inside **does not automatically update** the parent shell's variable. Environment semantics of pipeline components can vary as allowed by the standard or implementation, so do not write portable scripts that depend on variable updates persisting after a pipeline in a specific way.

If the data is already in a file, use `done < 'input.txt'` as in the previous example to avoid creating a pipeline just to read a file. When counting from a stream source is necessary, choose a clearly designed processing/result-exchange structure.

### 10.3. `for` Iterates Arguments, `if` Checks Each Value

```sh
for item in "$@"; do
    if [ -n "$item" ]; then
        printf 'Non-empty arg=<%s>\n' "$item"
    else
        printf 'Found empty arg\n' >&2
    fi
done
```

- `"$@"` keeps each command-line argument separate, including empty arguments and names with spaces.

- Do not use `for item in $@` if you want to preserve boundaries; omitting quotes can trigger word splitting and filename expansion.

- The `[ -n "$item" ]` checks run on each value independently, unaffected by whether filenames contain spaces or glob characters.

## 11. Pipelines, `!`, and Limitations of POSIX sh

In POSIX shell, an ordinary pipeline returns the **status of the last stage**. Failures in earlier stages can be masked:

```sh
false | true
status=$?
printf 'Pipeline status=%s\n' "$status"
```

The status is typically **0**, even though `false` returned 1. Bash has features like `set -o pipefail` and the `PIPESTATUS` array to inspect multiple stages, but **these are not POSIX sh syntax guaranteed across all systems**.

### 11.1. Do Not Assume "Pipeline Has Data" Means Success

A producer can emit partial data and then fail; the consumer still reads what was already produced and succeeds. When accurate error reporting to the caller is required:

1. Check the producer's status **separately** if it is a mandatory step.
2. Check the consumer's status according to its own contract.
3. Only use output data once completeness/format validity has been confirmed.
4. If intermediate data must be stored, use a staging area with secure permissions and an explicit overwrite policy.

Redirecting stderr separately keeps stdout clean for machine reading, but **does not automatically change the pipeline exit code**. Likewise, appending `tee` to the end of a pipeline can cause the final status to reflect `tee` itself rather than the producer.

### 11.2. Do Not Treat Every Non-Zero Code as the Same Kind of Error

`grep` typically has three outcomes:

- **0**: matching line(s) found.
- **1**: no matching lines.
- **Other codes**: an error per the tool implementation contract.

A "not found" outcome can be completely valid in a search task, yet be a business error if at least one matching line is required. Condition design must follow **task semantics**, not merely have a single "all errors are the same" branch.

## 12. Using Conditions for Error Handling Without Masking Status

A POSIX script pattern that needs to return an exit code to its caller should use an explicit structure:

```sh
#!/bin/sh

if some_required_command; then
    printf 'Required step succeeded\n' >&2
else
    child_status=$?
    printf 'Required step failed: %s\n' "$child_status" >&2
    exit "$child_status"
fi
```

In this example, `some_required_command` is a **placeholder** name; replace it with a real, trusted command before running. The key point is to **save `$?` before logging** and `exit "$child_status"` if the contract requires propagating the child command's exact exit code.

### 12.1. Why `set -e` Cannot Replace Every `if`

`set -e` can cause the shell to exit when certain commands fail, but exceptions and rules depend on the context of `if`, `while`, `until`, `&&`/`||`, pipelines, and some sub-constructs. Relying on `set -e` instead of explicitly defining **which errors must be handled, which are acceptable, and which code must be returned** is a fragile strategy.

When using `grep` where "no match" is a normal case, put it in an `if` or handle the specific exit codes. Do not indiscriminately add `|| true` to erase failures of a mandatory step.

### 12.2. Multi-Command Conditions

```sh
if
    [ -n "$HOME" ] &&
    [ -d "$HOME" ]
then
    printf 'HOME is a non-empty directory path\n'
else
    printf 'HOME does not meet conditions\n' >&2
fi
```

Here, the condition result is the status of the list `[ -n "$HOME" ] && [ -d "$HOME" ]`. If there is a risk that `HOME` is unset and the script enables `set -u`, use a safe intermediate value like `home_path=${HOME-}` and then test `"$home_path"`.

Splitting a condition across multiple lines can make code easier to read, but the **success/failure semantics remain the exit status of the executed commands**, not a new Boolean operation.

## 13. Comparing POSIX sh with Bash and PowerShell

In a cross-platform command-line environment, a conditional check syntax might work in Bash but fail when run with `sh` or PowerShell.

| Purpose | POSIX `sh` | Bash (with extensions) | PowerShell |
| --- | --- | --- | --- |
| Compare two strings | `[ "$a" = "$b" ]` | `[ ... ]` or `[[ $a == $b ]]` | `$a -eq $b` |
| Empty string | `[ -z "$a" ]` | `[ -z "$a" ]` or `[[ -z $a ]]` | `[string]::IsNullOrEmpty($a)` |
| Number greater than 5 | `[ "$n" -gt 5 ]` | `[ "$n" -gt 5 ]` or `(( n > 5 ))` | `$n -gt 5` |
| Regular file exists | `[ -f "$path" ]` | `[ -f "$path" ]` / `[[ -f $path ]]` | `Test-Path -LiteralPath $path -PathType Leaf` |
| Combine conditions | `[ ... ] && [ ... ]` | Can use `[[ A && B ]]` | `(A) -and (B)` |
| Check a command | `if command; then` | Same as POSIX | Check `$?`, cmdlet output, or contextual error |
| Multiple predefined values | `case ... in ... esac` | `case` or other syntax | `switch` |

### 13.1. `[[ ... ]]` Is Not Mandatory POSIX Syntax

In Bash, you may encounter:

```bash
name='report.log'
if [[ $name == *.log ]]; then
    printf 'Bash: log file\n'
fi
```

In a POSIX script, use `case` for pattern matching:

```sh
name='report.log'
case $name in
    *.log) printf 'POSIX: log file\n' ;;
    *)     printf 'Other format\n' ;;
esac
```

Do not copy `[[ $name == *.log ]]` verbatim into a file executed by `/bin/sh` and assume it will be understood properly.

### 13.2. PowerShell Uses Different Operators and Has Its Own String Rules

```powershell
$name = 'ready'
$count = 3

if ($name -eq 'ready' -and $count -ge 2) {
    Write-Output 'PowerShell: condition is true'
}
```

PowerShell does not use `[ ... ]` as a POSIX test command; square brackets in PowerShell typically relate to types or other syntax. The `-eq`/`-gt` operators are PowerShell **expression operators**, whereas in POSIX `sh` they are arguments to the `test` command.

In particular, `-eq` string comparison in PowerShell is usually **case-insensitive** by default; use `-ceq` when case sensitivity is required. String comparison with `[ "$a" = "$b" ]` in POSIX sh compares characters according to shell rules, not identically to PowerShell by default.

### 13.3. File Conditions Require Understanding the Target Object

```powershell
$path = './records.txt'

if (Test-Path -LiteralPath $path -PathType Leaf) {
    Write-Output 'Leaf path exists'
}
```

- `-LiteralPath` prevents PowerShell from interpreting wildcards in the path at this parameter position.

- `-PathType Leaf` checks whether the path refers to a leaf-type object according to the provider; it does not equate to every attribute and permission semantics of `-f` across all POSIX systems.

- Even if the check succeeds, subsequent read/write operations can still fail due to permissions, file state changes, or other system conditions.

## 14. Complete POSIX Script Example: Checking a Record in a File

Requirement: accept exactly **two arguments**, `INPUT_FILE` and `TEXT`. The script must check that the input file is a readable regular file, reject an empty search string, and then search for the **literal string** using `grep -F`. The result must have **clear exit codes** for the calling program to handle:

| Script exit code | Meaning |
| --- | --- |
| `0` | Literal string found in file |
| `1` | String not found |
| `2` | Incorrect script invocation or empty search string |
| `3` | Unable to read input or search error |

Save the following code as `check-record.sh`:

```sh
#!/bin/sh

usage() {
    printf 'Usage: %s INPUT_FILE TEXT\n' "$0" >&2
}

if [ "$#" -ne 2 ]; then
    usage
    exit 2
fi

input_file=$1
needle=$2

if [ -z "$needle" ]; then
    printf 'ERROR: TEXT must not be empty\n' >&2
    usage
    exit 2
fi

if [ ! -f "$input_file" ] || [ ! -r "$input_file" ]; then
    printf 'ERROR: cannot read regular file: %s\n' "$input_file" >&2
    exit 3
fi

if grep -F -q -e "$needle" < "$input_file"; then
    printf 'MATCH: %s\n' "$needle"
    exit 0
else
    grep_status=$?
    if [ "$grep_status" -eq 1 ]; then
        printf 'NO MATCH: %s\n' "$needle"
        exit 1
    fi

    printf 'ERROR: grep status=%s\n' "$grep_status" >&2
    exit 3
fi
```

**Step-by-step explanation:**

1. `[ "$#" -ne 2 ]` checks the argument count upfront, avoiding reading missing parameters.
2. `[ -z "$needle" ]` checks for an empty search string according to the task policy.
3. `[ ! -f "$input_file" ] || [ ! -r "$input_file" ]` checks file type and read permission. Here `!` is an **argument to the `[` command** in valid POSIX usage with a test expression, distinct from `! command` which negates a pipeline's status.
4. `grep -F` treats `TEXT` as a literal string, not a regex. `-e "$needle"` specifies the pattern explicitly, even if the string begins with `-`.
5. `< "$input_file"` feeds the file to `grep` via stdin, preventing a path starting with `-` from being interpreted as a command-line option.
6. The `else` branch saves `grep_status=$?` **immediately when grep returns**, before logging.
7. The script explicitly calls `exit 0/1/2/3`, establishing a status contract for the caller.

The preceding file checks do not completely eliminate the case where the file changes between the check and the read. `grep -q` may stop as soon as a match is found; it is **not** a mechanism to verify that the entire file was read completely. If the contract requires reading/checking every line, a different process must be designed.

### 14.1. Testing with Non-Critical Data

In a test directory, create a sample file:

```sh
printf 'INFO boot\nERROR retry\nINFO done\n' > 'sample.log'
```

**The command above creates or overwrites `sample.log`.** Only run it when that file does not contain data you need to keep.

Then test:

```sh
sh ./check-record.sh 'sample.log' 'ERROR'
status=$?
printf 'Caller received status=%s\n' "$status"

sh ./check-record.sh 'sample.log' 'MISSING'
status=$?
printf 'Caller received status=%s\n' "$status"
```

The first call is expected to return **0**, and the second call to return **1**. To test usage errors, invoke `sh ./check-record.sh 'sample.log'` with a missing argument; the script returns **2**. For a path without a regular file, the script is expected to return **3**.

### 14.2. Redirecting stdout/stderr Does Not Change Condition Semantics

```sh
sh ./check-record.sh 'sample.log' 'MISSING' \
    > 'result.log' 2> 'diagnostic.log'
status=$?
printf 'Status: %s\n' "$status"
```

Redirecting stdout and stderr into separate files **does not turn a mismatch into success**. The caller still receives 1 per the script contract. Be careful: `>` and `2>` can create/truncate files. If redirection fails, the observed exit code may come from a **redirection setup error**, not the search logic.

## 15. Common Pitfalls in POSIX Conditional Checks

| Symptom | Cause | Fix |
| --- | --- | --- |
| `[: missing ]` or similar error | `]` does not stand as a separate argument | Write `[ "$x" = y ]`, with sufficient spaces |
| `[: too many arguments` | Unquoted variable underwent word splitting or glob expansion | Use `"$value"` inside `[ ... ]` |
| Shell reports `[[: not found` | Running Bash syntax with `/bin/sh` which does not support `[[` | Use POSIX `[ ]`/`case` or change the shebang appropriately if Bash is genuinely required |
| String condition does not work | Using `==` or Bash-style string ordering | Use `=`/`!=`; use `case` for patterns |
| `integer expression expected` | Variable is not a valid integer | Validate data with `case` before using `-gt`/`-eq` |
| Pathname with spaces gets split | Missing quotes around path variable | Write `[ -f "$path" ]`, quoting wherever a single argument is required |
| `if [ command ]` picks the wrong branch | `[` does not execute `command`; it tests argument strings | Write `if command; then` |
| `-a`/`-o` behaves differently across shells | Ambiguous `test` syntax/precedence | Split into `[ ... ] && [ ... ]` or `case` |
| `if ! command` loses original error code | `!` inverts the status | Use `if command; then ... else status=$?; ... fi` |
| `grep` non-match treated as I/O error | Exit code 1 means "not found" | Distinguish codes per utility documentation |
| Producer error does not fail pipeline | POSIX pipeline typically returns status of the last command | Design separate stage checks; do not assume `pipefail` exists |
| Counter variable outside `while` remains 0 | Loop receiving pipeline may run in a subshell | Use `done < file` or an explicit result-exchange structure |
| `-r` check passes yet read still fails | File/permissions changed between check and use | Check the exit code of the actual read operation |
| `set -u` fails script on unset variable | Directly expanding an unset variable | Use `${var-}` when a variable may be absent |
| PowerShell evaluates expressions differently than expected | Using POSIX syntax or different string comparison rules | Use `if (...)` and proper PowerShell operators |

### 15.1. How to Diagnose a Failing Condition

1. **Right shell?** `sh`, `dash`, Bash, or PowerShell? Check the shebang and how the caller actually invokes it.
2. **Actual command condition?** `if command` differs from `if [ command ]`.
3. **Enough spaces around `[`, operators, and `]`?**
4. **What is the actual variable value?** Empty, unset, containing spaces, wildcards, newlines, or a path starting with `-`?
5. **Checking string, number, or path?** Choose the appropriate operator and validation.
6. **Which status is being read?** Did any logging command run between the target stage and `$?`?
7. **Is there a pipeline or subshell?** Exit status and variable scope may differ from intuition.
8. **Syntax error, false condition, or application error?** Do not lump them all into a single "condition not met" message.

For information that may contain secrets, **do not print all environment variables or sensitive arguments** just to debug a condition. Log selectively and redact values that need protection.

## 16. Practice Exercises and Answers

### Exercise A — Which Code Represents a True Condition?

```sh
if false; then
    printf 'A\n'
else
    printf 'B\n'
fi
```

**Answer:** prints `B`. The `false` command returns a non-zero code, causing the `else` branch to run. `if` checks the status, not stdout from `false`.

### Exercise B — Why Are Spaces Required?

```sh
name='Lan'
# Incorrect line:
# [ "$name" = 'Lan']
```

**Answer:** inside `[ ... ]`, `]` must be a separate argument. Write `[ "$name" = 'Lan' ]`. The incorrect line can report a missing closing bracket error because the string `Lan]` is a single argument rather than `Lan` and `]`.

### Exercise C — Empty String and Unset Variable

```sh
unset key
if [ -z "${key-}" ]; then
    printf 'Empty or unset\n'
fi
```

**Answer:** prints `Empty or unset`. The form `${key-}` yields an empty string when the variable is unset. If you need to distinguish **unset** from **set to empty**, check `${key+x}`.

### Exercise D — Strings Differ from Numbers

```sh
value='08'

if [ "$value" = '8' ]; then
    printf 'Equal strings\n'
else
    printf 'Different strings\n'
fi
```

**Answer:** prints `Different strings` because the two strings have different characters. When you want to compare integers, use an operator like `-eq` after validating the value.

### Exercise E — Checking a Set of Modes

Write a POSIX sh snippet that only accepts `preview`, `verify`, or `apply`.

**Sample answer:**

```sh
case ${1-} in
    preview|verify|apply)
        printf 'Mode OK\n'
        ;;
    *)
        printf 'Mode invalid\n' >&2
        ;;
esac
```

- `case` matches one value against multiple patterns, avoiding repeated `if [ "$mode" = ... ]` branches.

- If the script needs to report an error to the caller, the invalid branch should `exit 2` (when in a standalone entrypoint); the sample above only prints a message for easy testing in the terminal.

### Exercise F — What Is the Precedence of `&&` and `||`?

```sh
true || false && printf 'RUN\n'
```

**Answer:** `RUN` is still printed. In a POSIX command list, `&&` and `||` have equal precedence and associate left to right: the successful result of `true || false` causes `printf` to execute.

### Exercise G — Is `-a` Inside `test` Necessary?

```sh
# Avoid:
# [ -f "$file" -a -r "$file" ]
```

**Answer:** not necessary. Instead use:

```sh
if [ -f "$file" ] && [ -r "$file" ]; then
    printf 'File satisfies both conditions\n'
fi
```

Two separate test commands with shell-controlled AND avoid the ambiguous parsing of the `-a` operator in `test`. Only run this when `file` has been assigned (or the unset case has been handled).

### Exercise H — Does `!` Preserve the Original Exit Code?

```sh
if ! false; then
    printf 'Inverted status=%s\n' "$?"
fi
```

**Answer:** in this branch `$?` reflects the **inverted** status; typically 0, no longer the 1 from `false`. If you need the original code, use the `else` branch of `if false; then ... else original_status=$?; fi`.

### Exercise I — `while` Condition

```sh
n=1
while [ "$n" -le 3 ]; do
    printf '%s\n' "$n"
    n=$((n + 1))
done
```

**Answer:** prints `1`, `2`, `3`. `while` runs as long as the `-le 3` check succeeds, then stops when `n` equals 4.

### Exercise J — Can a Pipeline Mask Errors?

```sh
false | true
printf 'Pipeline=%s\n' "$?"
```

**Answer:** typically prints `Pipeline=0` because the last stage `true` succeeds. POSIX `sh` does not require `pipefail`; when the producer is a mandatory stage, you must design a way to observe its status separately.

### Exercise K — Checking `grep` as a Condition

If `grep` returns 1 because there are no matching lines, does writing `if grep ...; then ... else ... fi` automatically mean a read error occurred?

**Answer:** no. The `else` branch only says the status was not 0. You must read the status at the very start of the branch and distinguish **1 = no match** from codes indicating tool errors when needed.

### Exercise L — Why Is Checking `-r` Alone Insufficient?

A script checks `[ -r "$path" ]` and it succeeds; is a subsequent `cat < "$path"` command guaranteed to be able to read it?

**Answer:** no. The file could have its permissions changed, be deleted, or have its symlink target changed between the two operations. You must check the **status of the actual read command** and handle errors per contract, not rely solely on a prior check.

## 17. Checklist for Designing Portable and Safe Conditions

- **Confirm target shell:** running POSIX `/bin/sh`, or Bash/PowerShell? Do not use extensions if it must run under `sh`.
- **Understand status:** `if` checks exit status, not Booleans from stdout.
- **Write `[ ]` properly:** leave full spaces and treat `[` as a separate command.
- **Quoting:** use `"$var"` when passing a value as an argument to `test` or external tools.
- **Optional variables:** distinguish unset, empty, and populated; consider `${var-}` under `set -u`.
- **Correct comparison type:** `=`/`!=` for strings, `-eq`/`-gt`/... for validated integers.
- **Paths:** use `-f`/`-d`/`-r` appropriately, but also check the actual operation due to TOCTOU risks.
- **AND/OR:** combine test calls using `&&`/`||`; avoid `-a`/`-o` inside `test`.
- **Original code:** after a failing command, save `$?` before logging; do not use `!` if the original code is still needed.
- **Loops:** have a stopping condition, and do not rely on variables inside a pipeline persisting in the parent shell.
- **Pipelines:** check the producer's status if that stage is mandatory; do not assume `pipefail` is always available.
- **Security:** do not turn input data into shell code via `eval`; do not log secrets.
- **Testing:** test true, false, empty strings, paths with spaces, nonexistent files, and child program errors.

**Conclusion:** conditional checks in POSIX-style shells center on the **exit status of executed commands**. `test`/`[ ]` provides string, integer, and file checks; `if`, `case`, `&&`, `||`, `while`, and `until` use that status to control execution flow. When you quote variables, distinguish empty from unset, capture error codes at the right moment, and avoid relying on Bash- or PowerShell-specific syntax, scripts become easier to read, portable, and more reliable in automation.
