# `if` Branches and Pattern-Based Selection with `case`

In Bash, to decide which command to run, you commonly encounter two constructs:

~~~bash
if test -f './config.json'; then
  printf 'Configuration found\n'
else
  printf 'Configuration missing\n' >&2
fi
~~~

and:

~~~bash
case 'report.json' in
  *.json) printf 'JSON file\n' ;;
  *.csv)  printf 'CSV file\n' ;;
  *)      printf 'Other format\n' ;;
esac
~~~

Both are used for **branching**, yet they answer two different questions. **`if` decides based on the success or failure status of a command or command list**. **`case` matches a string against shell patterns**, then executes the corresponding command list.

This distinction becomes critical when writing automation shell scripts: checking whether a file exists, confirming a command succeeded, selecting an operating mode, recognizing file extensions, parsing arguments, or deciding whether to run subsequent pipeline stages. Confusing `0` with false, mistaking `case` for regex, or forgetting to quote inputs can cause a script to take the wrong branch without reporting any syntax error.

This lesson belongs to the **Conditions and Loops** chapter in the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. We focus on Bash while contrasting it with POSIX `sh`, PowerShell, and Windows Command Prompt to write safe, readable scripts that inspect exit codes cleanly and preserve arguments.

> **Scope:** Main examples use Bash and common utilities on Unix-like systems. Basic `if`/`case` belong to POSIX shell, whereas `[[ ... ]]`, `(( ... ))`, `=~`, `;&`, `;;&`, arrays, and certain options are Bash extensions. PowerShell/CMD examples compare semantics, not character-for-character syntax translations.

## 1. Learning Objectives

After this lesson, you will be able to:

- Read and write `if ...; then ... elif ...; then ... else ... fi` constructs in Bash.
- Explain why **exit status 0 means success/true** for shell conditions, while non-zero status usually means false.
- Distinguish `test`/`[ ... ]`, `[[ ... ]]`, and `(( ... ))`, choosing syntax appropriate for portability.
- Check strings, integers, file/directory states, and command success with proper quoting.
- Use `case WORD in PATTERN) ... ;; ... esac` with `*`, `?`, `[...]`, and multiple patterns separated by `|`.
- Recognize that **globs/shell patterns differ from regex**, avoiding patterns that accidentally match too broadly.
- Understand `;;` compared to the two Bash-specific branch terminators `;&` and `;;&`.
- Combine branches with `&&`, `||`, pipelines, `pipefail`, functions, and exit code inspection.
- Design a CLI argument parser using `case`, safely utilizing `shift` and `--`.
- Compare with PowerShell `if`/`switch` and CMD `if`, particularly regarding data types, comparisons, and exit codes.
- Write configuration-checking and error-handling examples, and test branches with small sample data without performing destructive actions.

## 2. Two Branching Mechanisms in Bash

| Construct | Question the shell answers | Input data |
| --- | --- | --- |
| `if COMMAND; then ... fi` | **Did COMMAND return exit status 0?** | A command, pipeline, compound command, or command list |
| `case WORD in PATTERN) ... esac` | **Which pattern does WORD match first?** | A string after appropriate shell expansions |
| `if [[ condition ]]; then ... fi` | **Is the Bash conditional expression true?** | Condition evaluated by `[[ ... ]]` returning a status |
| `if (( expression )); then ... fi` | **Is the arithmetic expression value non-zero?** | Arithmetic expression evaluated by Bash returning a status |

Both constructs can work together:

~~~bash
mode='staging'
input='./config.json'

if [[ -f "$input" ]]; then
  case "$mode" in
    staging) printf 'Using staging config\n' ;;
    prod)    printf 'Using production config\n' ;;
    *)       printf 'Invalid mode\n' >&2 ;;
  esac
else
  printf 'Configuration not found: %s\n' "$input" >&2
fi
~~~

Here `if` asks **whether the file is a regular file**, while `case` selects **the mode**.

~~~mermaid
flowchart TD
    A["Start"] --> B{"if: did the check return status 0?"}
    B -->|No| C["else: report missing file"]
    B -->|Yes| D["case: match mode"]
    D -->|staging| E["staging branch"]
    D -->|prod| F["production branch"]
    D -->|other| G["default branch"]
~~~

**Key distinction:** `case` does not inspect the exit status of a command like `if`. It matches an **expanded value** against one or more patterns.

## 3. The Shell Condition Model: 0 Is True

In many languages, you are used to treating `0` as false and non-zero as true. For **command status in the shell**, the convention is:

- **Exit status `0`:** command succeeded; the `if` condition is treated as **true**.
- **Non-zero exit status:** command did not succeed per its contract; the condition is treated as **false**.

~~~bash
if true; then
  printf 'Run then branch\n'
fi

if false; then
  printf 'Never reaches here\n'
else
  printf 'Run else branch\n'
fi
~~~

Here `true` and `false` are utilities/builtins designed to return stable statuses: `true` returns 0, `false` returns non-zero.

### `if` Checks Exit Status, Not stdout Text as a Boolean

~~~bash
if printf '%s\n' false; then
  printf 'The then branch still runs\n'
fi
~~~

The `printf` command may print the word `false`, yet it normally **returns exit status 0**. Therefore `if` runs the `then` branch. The shell does not parse the text `false` from stdout into a logical value.

Conversely:

~~~bash
if bash -c 'exit 5'; then
  printf 'Does not run this branch\n'
else
  printf 'Received failure status\n'
fi
~~~

A command does not need to print a message: the **exit status** alone decides.

### Error Codes Have No Universal Meaning Across All Programs

`0` usually means success, yet **the meaning of each non-zero code** is defined by the program. For instance, `grep` normally uses 1 for **string not found**, and `diff` normally uses 1 when **two files differ**. Such outcomes can be normal business branches rather than system errors.

## 4. Complete Syntax of `if`

Basic Bash structure:

~~~bash
if command_or_condition; then
  commands_when_true
elif another_command_or_condition; then
  commands_when_second_true
else
  commands_when_all_false
fi
~~~

The keywords:

| Keyword | Role |
| --- | --- |
| `if` | Starts selection and runs the first condition |
| `then` | Starts the command list for the true branch |
| `elif` | Checks the next condition if prior conditions were false |
| `else` | Final branch if no condition was true |
| `fi` | Ends the `if` construct |

`elif` and `else` may be omitted. You can have multiple `elif` branches, but at most one `else` at the end.

### What Is the `;` Before `then` For?

Two structurally equivalent ways to write it:

~~~bash
if test -f './config.json'; then
  printf 'OK\n'
fi
~~~

and:

~~~bash
if test -f './config.json'
then
  printf 'OK\n'
fi
~~~

The `;` separates the conditional command from the `then` keyword when written **on the same line**. If there is a newline at a valid position, `;` is unnecessary.

**Common syntax error:**

~~~bash
# Missing ; or newline before then:
# if test -f './config.json' then
#   echo OK
# fi
~~~

### The `else` Branch Is Optional

~~~bash
if command -v git > /dev/null 2>&1; then
  printf 'Git is already in PATH\n'
fi
~~~

This is useful when you only want to run an action **if** a condition holds. However, if missing Git prevents automation from continuing, include an error branch and a clear exit status.

## 5. `if` Accepts Any Command; Square Brackets Are Not Required

A common misconception is that an `if` condition "must have `[ ... ]`". In fact, `if` checks the **exit status of a command list**:

~~~bash
if command -v git > /dev/null 2>&1; then
  printf 'Git available\n'
else
  printf 'Git missing\n' >&2
fi
~~~

There is no `[` because `command -v git` already returns a status indicating whether the command was found.

Similarly:

~~~bash
if grep -Fq -- 'READY' './status.txt'; then
  printf 'Has READY\n'
fi
~~~

`grep -Fq` has distinct statuses for "found", "not found", and "error". In real scripts, distinguish those statuses when the difference matters.

### `if` with a Command Group

~~~bash
if {
  test -r './config.json' &&
  test -s './config.json'
}; then
  printf 'File is readable and non-empty\n'
else
  printf 'File failed checks\n' >&2
fi
~~~

`{ ...; }` groups commands in the current shell context. The condition is the **status of the command list** inside the group, using `&&` here so both checks must succeed.

**Note:** The effect of `set -e` has exceptions when commands appear inside `if`. Therefore, do not assume the group above will automatically abort on every internal failure if you add steps without checking them.

## 6. `test` and `[ ... ]`: Portable Conditional Tools

`test` is a utility/builtin that evaluates an expression and returns a status. `[` is a corresponding form with a **mandatory closing `]`**:

~~~bash
if test -f './config.json'; then
  printf 'File exists\n'
fi

if [ -f './config.json' ]; then
  printf 'File exists\n'
fi
~~~

In many shells, `[` is a command (usually a builtin), **not free-form syntactic punctuation**. Thus whitespace is required:

~~~bash
# Correct:
[ "$mode" = 'prod' ]

# Wrong because it does not form separate [, expression, ] tokens:
# ["$mode"='prod']
~~~

### Basic String Checks

~~~bash
mode='staging'

[ "$mode" = 'staging' ]    # Equality comparison
[ "$mode" != 'prod' ]      # Inequality comparison
[ -z "$mode" ]             # Empty string?
[ -n "$mode" ]             # Non-empty string?
~~~

When using `[ ... ]` or `test`, quote variables:

~~~bash
if [ "$mode" = 'staging' ]; then
  printf 'Staging\n'
fi
~~~

This protects values containing spaces, wildcard characters, and empty strings. Do not write `[ $mode = staging ]` and rely on inputs always being "clean".

### Are `=` and `==` the Same?

In POSIX `test`/`[`, the portable string equality operator is **`=`**. Bash supports `==` in many contexts, yet when writing POSIX `sh` scripts, use `=` to avoid shell extension dependencies.

## 7. Checking Integers with `[ ... ]`

With `test`/`[`, the integer operators are:

| Operator | Meaning |
| --- | --- |
| `-eq` | Equal |
| `-ne` | Not equal |
| `-lt` | Less than |
| `-le` | Less than or equal |
| `-gt` | Greater than |
| `-ge` | Greater than or equal |

Example:

~~~bash
retry=3

if [ "$retry" -ge 1 ] && [ "$retry" -le 5 ]; then
  printf 'Retry count in range\n'
else
  printf 'Out of range\n' >&2
fi
~~~

**Data must be a valid integer** according to the tool's rules. If `retry='three'`, the check may report a syntax/integer error and return a non-zero status. Falling into the `else` branch is not enough to conclude "number out of range", since it may be **malformed data**.

### Do Not Use `<` and `>` for Numbers Inside `[ ... ]`

~~~bash
# Do not write:
# [ "$retry" > 2 ]
~~~

Outside the proper context, `>` can be parsed by the shell as a **redirection operator**, not a numeric comparison. Use `-gt` for `test`/`[`, or use Bash arithmetic evaluation.

### Validate Input Before Comparing

~~~bash
retry='3'

case "$retry" in
  ''|*[!0-9]*)
    printf 'retry must contain only digits 0-9\n' >&2
    exit 2
    ;;
esac

if [ "$retry" -ge 1 ] && [ "$retry" -le 5 ]; then
  printf 'Valid retry\n'
else
  printf 'retry outside 1..5\n' >&2
fi
~~~

The `case` filter blocks non-digit characters in the example. For large numbers, plus/minus signs, leading zeros, or integer bounds, scripts still need business-specific validation rules.

## 8. Checking Files, Directories, and Permissions

Common operators in `test`/`[`:

| Operator | Condition |
| --- | --- |
| `-e PATH` | Path exists per appropriate test mechanism |
| `-f PATH` | Path points to a regular file |
| `-d PATH` | Path points to a directory |
| `-r PATH` | Readable per process permission check |
| `-w PATH` | Writable per permission check |
| `-x PATH` | Executable/traversable per system semantics |
| `-s PATH` | File exists and has size greater than 0 |
| `-L PATH` / `-h PATH` | Path is a symbolic link per supporting implementation |
| `-z STRING` | Empty string; not a file check |

Example:

~~~bash
input='./logs/app.log'

if [ -f "$input" ] && [ -r "$input" ]; then
  printf 'Regular file exists and read permission check passed\n'
else
  printf 'Readable file not found: %s\n' "$input" >&2
fi
~~~

### Pre-Checking Is Not a Guarantee

Between the moment `[ -f "$input" ]` runs and the moment `cat "$input"` executes, the file could be modified, deleted, or replaced with a symlink. This is the **time-of-check to time-of-use (TOCTOU)** risk.

Therefore you must still check the **actual result** of the operation:

~~~bash
if content=$(cat -- "$input"); then
  printf 'Read succeeded, string character/byte length: %s\n' "${#content}"
else
  rc=$?
  printf 'Could not read input, code %s\n' "$rc" >&2
fi
~~~

This example uses command substitution, which strips trailing newlines and does not preserve binary/NUL data; it merely illustrates **checking the error code of a text read**. If you need to preserve the file intact, process it with suitable read/write tools instead of loading the entire file into a shell variable.

## 9. `[[ ... ]]`: Bash's Extended Conditional Expression

Bash has the `[[ ... ]]` conditional keyword:

~~~bash
filename='report final.json'

if [[ -f "$filename" ]]; then
  printf 'File exists\n'
fi
~~~

`[[ ... ]]` has different parsing rules than `[ ... ]`, useful for:

- String comparison `==`, `!=`.
- **Shell pattern** matching with `== PATTERN`.
- **Extended regular expression** matching with `=~ REGEX`.
- Combining conditions with `&&` and `||` **inside** the expression.
- Avoiding many word-splitting and pathname-expansion errors of `[ ... ]` when referencing variables.

### Comparison with `[ ... ]`

| Case | `[ ... ]` | `[[ ... ]]` |
| --- | --- | --- |
| POSIX `sh` | Yes | Not guaranteed |
| Text equality operator | `=` | `==` or `=` |
| Pattern matching on strings | Not like `[[ x == pattern ]]` | Yes |
| Regex matching `=~` | No | Yes in Bash |
| `&&` / `||` inside expression | Should combine with separate commands | Can be used directly |
| Quoting RHS of `==` | Literal comparison per `test` | **Affects whether RHS is treated as literal or pattern** |

**Note:** `[[ ... ]]` is not an "absolute replacement" for `[ ... ]`. It is **Bash-specific** syntax with its own rules when the RHS contains wildcards or regex.

## 10. Patterns in `[[ STRING == PATTERN ]]`

Example:

~~~bash
file='backup-2026.json'

if [[ "$file" == *.json ]]; then
  printf 'Name ends with .json\n'
fi
~~~

Here `*.json` is a **shell pattern** of the `==` operator inside `[[ ... ]]`. The `*` can match any character sequence.

### Quoting a Pattern Can Change Its Meaning

~~~bash
file='backup-2026.json'

[[ "$file" == *.json ]]     # Pattern matching
[[ "$file" == "*.json" ]]   # Comparison against literal string "*.json"
~~~

The second form does not match `backup-2026.json` because `*` is quoted and no longer acts as a wildcard.

### Variable Holding a Pattern

~~~bash
file='report.json'
pattern='*.json'

if [[ "$file" == $pattern ]]; then
  printf 'Matched dynamic pattern\n'
fi
~~~

If you write `[[ "$file" == "$pattern" ]]`, the pattern is treated literally rather than as a wildcard depending on quoting. **Do not unquote untrusted data mindlessly**: decide whether the input is a **pattern** or a **literal string**.

Lesson on quoting:

- Quote variables holding **data** to preserve values verbatim.
- In positions defined as **shell patterns**, quoting or not quoting **can alter the matching contract**.
- Do not use `eval` to "activate" wildcards or regex from user input.

## 11. Regex in `[[ STRING =~ REGEX ]]` Is Not Glob

Bash supports regex conditional expressions:

~~~bash
port='8080'

if [[ "$port" =~ ^[0-9]+$ ]]; then
  printf 'String contains digits only\n'
else
  printf 'Input has non-digit characters\n' >&2
fi
~~~

`=~` uses **extended regular expression** syntax per Bash and the system's regex library. `^` and `$` anchor start and end; `+` repeats at least once.

Comparison:

| Target | Glob/shell pattern | Regex |
| --- | --- | --- |
| Any character sequence | `*` | `.*` |
| One character | `?` | `.` |
| One ASCII digit | `[0-9]` | `[0-9]` |
| One or more digits | No `[0-9]+` form in basic glob | `[0-9]+` |
| Start/end anchors | `case`/`==` patterns match full string by positional semantics | `^...$` when anchoring is needed |

**Easy-to-make mistake:**

~~~bash
text='abc123xyz'

# Unanchored regex can find a partial match:
if [[ "$text" =~ [0-9]+ ]]; then
  printf 'Contains digits somewhere\n'
fi
~~~

If you want the **entire string** to be positive digits, use `^[0-9]+$` and continue validating range bounds.

### Regex in a Variable

~~~bash
regex='^[a-z][a-z0-9_-]{2,15}$'
name='api_01'

if [[ "$name" =~ $regex ]]; then
  printf 'Name matches format\n'
fi
~~~

Putting the regex in a variable avoids some character-quoting confusion. Quoting the entire regex on the RHS can cause the quoted part to be matched literally under Bash rules; verify the exact contract you want.

In Bash, `BASH_REMATCH` stores the matched substrings when matching succeeds. If using capturing groups, do not accidentally overwrite the match array with another `=~` match before reading it.

## 12. `(( ... ))`: Bash Arithmetic Conditions

In Bash, the arithmetic evaluation construct:

~~~bash
count=3

if (( count > 0 )); then
  printf 'Data present\n'
fi
~~~

evaluates an arithmetic expression. It returns **exit status 0 when the expression value is non-zero**, and **exit status 1 when the expression value is 0**.

~~~bash
if (( 2 - 2 )); then
  printf 'Never reaches here\n'
else
  printf 'Arithmetic expression equals 0\n'
fi
~~~

Here the expression evaluates to 0, so `if` chooses `else`.

### Pitfall with `((count++))`

~~~bash
count=0

((count++))
status=$?

printf 'count=%s; status=%s\n' "$count" "$status"
~~~

`count` increments to 1, yet the value of the **post-increment** expression is the **old value 0**, so `((count++))` returns status 1. In a script with `set -e`, this can unexpectedly terminate the script if used in the wrong context.

If you only want to increment:

~~~bash
count=$((count + 1))
~~~

or consider `((++count))` when you truly understand its return status. Explicit assignment is usually easier to maintain.

### Do Not Pass Untrusted Data Directly into Arithmetic Expressions

Bash arithmetic evaluation has its own expression syntax that can behave unexpectedly when input contains unusual characters or is too large. Before using values as indices, network ports, or retry counts:

1. Validate format per requirements.
2. Check value bounds.
3. Account for how Bash treats numbers with leading zeros.
4. Avoid `eval` or arithmetic expansion on unvalidated data.

## 13. Multiple `elif` Branches: Order of Checks Matters

Timeout classification example:

~~~bash
seconds=12

if (( seconds < 0 )); then
  printf 'Invalid value\n'
elif (( seconds == 0 )); then
  printf 'No wait\n'
elif (( seconds <= 10 )); then
  printf 'Short wait\n'
else
  printf 'Long wait\n'
fi
~~~

Bash evaluates conditions **in order**; the first condition that succeeds selects its branch, and later `elif` conditions are not evaluated.

### Order Conditions from Specific to General

~~~bash
level=95

if (( level >= 90 )); then
  printf 'Excellent\n'
elif (( level >= 70 )); then
  printf 'Good\n'
elif (( level >= 50 )); then
  printf 'Pass\n'
else
  printf 'Not yet passing\n'
fi
~~~

If `level >= 50` were placed before `level >= 90`, the general branch would **intercept** cases you intended to classify as "Excellent".

### Should `elif` Be Replaced by `case`?

- Use `elif` when testing **independent conditions** such as files, network checks, numeric comparisons, and exit codes.
- Use `case` when **classifying one string by pattern** such as extension, mode, prefix, or option set.
- For conditions needing both numeric comparisons and command statuses, `if/elif` is usually more natural.

## 14. `case ... in ... esac`: Pattern-Based Selection

Basic POSIX shell syntax:

~~~bash
case "$word" in
  pattern1)
    commands_for_first
    ;;
  pattern2|pattern3)
    commands_for_second_or_third
    ;;
  *)
    commands_for_default
    ;;
esac
~~~

Components:

| Component | Meaning |
| --- | --- |
| `case` | Begins pattern-based selection |
| `"$word"` | Value to be matched |
| `in` | Begins the pattern list |
| `pattern)` | A pattern and its command branch |
| `pattern1\|pattern2)` | A branch matching **any of multiple patterns** |
| `;;` | Standard branch terminator |
| `*` | Wildcard pattern matching **any string**, usually the default branch |
| `esac` | Ends `case` |

Example:

~~~bash
mode='staging'

case "$mode" in
  dev|development)
    printf 'Development environment\n'
    ;;
  staging|test)
    printf 'Testing environment\n'
    ;;
  prod|production)
    printf 'Production environment\n'
    ;;
  *)
    printf 'Invalid environment: %s\n' "$mode" >&2
    ;;
esac
~~~

### `case` Matches Top-to-Bottom

When using `;;`, Bash chooses the **branch with the first matching pattern**, runs that branch, and does not automatically execute subsequent branches.

~~~bash
name='config.json'

case "$name" in
  *)
    printf 'Matches every name\n'
    ;;
  *.json)
    printf 'This branch is never reached\n'
    ;;
esac
~~~

Placing `*` first shadows all later branches. Put **specific** patterns first and the default `*` branch last.

## 15. `case` Patterns Are Glob/Shell Patterns, Not Regex

Common symbols:

| Shell pattern | Meaning |
| --- | --- |
| `*` | Any sequence of characters, possibly empty |
| `?` | Any single character |
| `[abc]` | One character that is `a`, `b`, or `c` |
| `[0-9]` | One character in the range `0` to `9` per pattern/locale interpretation |
| `[!0-9]` | One character **not** in `0` to `9` |
| `*.json` | Name ending with `.json` |
| `log-*` | Name starting with `log-` |

Classification example:

~~~bash
name='backup-2026.tar.gz'

case "$name" in
  *.tar.gz)
    printf 'Gzip-compressed tar archive\n'
    ;;
  *.gz)
    printf 'Data ending with .gz\n'
    ;;
  *.json)
    printf 'JSON\n'
    ;;
  *)
    printf 'Other format\n'
    ;;
esac
~~~

Although both `*.tar.gz` and `*.gz` match the sample name, the **first branch** is chosen when terminated with `;;`.

### Avoid Projecting Regex Syntax into `case`

In regex, `[0-9]+` means "one or more digits". In basic shell patterns, `+` **does not mean repetition** as in regex.

~~~bash
word='123'

case "$word" in
  [0-9]+)
    printf 'Not how to check all digits with basic glob\n'
    ;;
  *)
    printf 'Did not match the pattern above\n'
    ;;
esac
~~~

Use **Bash regex `=~`** or an appropriate negated pattern when you need to validate an all-digit string.

## 16. Checking All-Digit Strings with `case`

A relatively portable way to check that a string is **non-empty and contains only digits 0–9**:

~~~bash
value='12345'

case "$value" in
  ''|*[!0-9]*)
    printf 'Data is not an all-digit string\n' >&2
    ;;
  *)
    printf 'Data contains digits only\n'
    ;;
esac
~~~

Breakdown:

1. `''` matches an empty string.
2. `*[!0-9]*` matches a string **containing at least one non-digit character**.
3. The remaining `*` branch means the string is non-empty and has no characters outside `0-9`.

### Why Is `[0-9]*` Insufficient?

~~~bash
value='1abc'

case "$value" in
  [0-9]*)
    printf 'Pattern can still match 1abc\n'
    ;;
esac
~~~

`[0-9]*` means **one leading character is a digit, followed by anything**. It does not enforce that every character is a digit. This is a common logic bug.

**Limitation:** Checking digits only does not validate value range. `00008`, `999999999999999999999`, and `0` may need distinct handling depending on the arithmetic contract. When converting to integers, check length/range and leading-zero rules.

## 17. Multiple Patterns in One Branch: `|` Is Not a Pipeline

Inside `case`:

~~~bash
case "$action" in
  start|run|launch)
    printf 'Starting\n'
    ;;
  stop|halt)
    printf 'Stopping\n'
    ;;
  *)
    printf 'Unknown action\n' >&2
    ;;
esac
~~~

The `|` symbol inside a pattern list means **"either this pattern or that pattern"** in `case` syntax. It **does not create a pipe connecting stdout to stdin** like:

~~~bash
printf '%s\n' data | wc -l
~~~

The same character has different meanings because the **grammatical context** differs.

### Literal Strings Containing Spaces Can Be Used

~~~bash
case "$state" in
  'not ready')
    printf 'Not ready\n'
    ;;
  'ready')
    printf 'Ready\n'
    ;;
esac
~~~

Quotes allow patterns containing spaces to be interpreted as **a single literal pattern**. Do not concatenate or split user input into multiple patterns using `eval`.

### Patterns Are Case-Sensitive

In normal Bash, `case` pattern matching is case-sensitive. Thus `READY` does not match `ready` by default. Bash has `shopt -s nocasematch`, which alters matching behavior in relevant contexts, yet this option is non-portable and can have broad side effects.

If the application wants to accept both forms, list them explicitly:

~~~bash
case "$state" in
  ready|READY)
    printf 'Ready\n'
    ;;
esac
~~~

Or normalize inputs intentionally while paying attention to locale/Unicode.

## 18. `;;`, `;&`, and `;;&`: Three Branch Terminators in Bash

Bash supports multiple `case` branch terminators. Not all of them belong to POSIX `sh`.

| Terminator | Behavior | Portable POSIX `sh`? |
| --- | --- | --- |
| `;;` | Stop branch; do not execute later branches | **Yes** |
| `;&` | Continue executing the **command list of the next branch** without matching its pattern | No |
| `;;&` | Continue **testing subsequent patterns** and run the next matching branch | No |

### `;;`: Standard Behavior

~~~bash
value='alpha'

case "$value" in
  a*)
    printf 'A\n'
    ;;
  *)
    printf 'DEFAULT\n'
    ;;
esac
~~~

Output:

~~~text
A
~~~

### `;&`: Fall Through to the Next Branch's Body

~~~bash
value='alpha'

case "$value" in
  a*)
    printf 'A\n'
    ;&
  z*)
    printf 'Z-BODY\n'
    ;;
esac
~~~

Output:

~~~text
A
Z-BODY
~~~

Even though `alpha` **does not match `z*`**, `;&` tells Bash to execute the next branch's body without testing that branch's pattern. This is **command** fall-through.

### `;;&`: Continue Testing Subsequent Patterns

~~~bash
value='alpha'

case "$value" in
  a*)
    printf 'Starts with a\n'
    ;;&
  *a)
    printf 'Ends with a\n'
    ;;
  *)
    printf 'Does not run if stopped at prior branch\n'
    ;;
esac
~~~

Typical output:

~~~text
Starts with a
Ends with a
~~~

The second branch matches and runs. Because it ends with `;;`, Bash does not test `*` afterward.

**Note:** `;&` and `;;&` are Bash extensions (present in modern versions, not usable in POSIX `sh`). They are helpful yet can make control flow harder to read. When multiple independent checks are needed, several `if` blocks are sometimes clearer than a `case` with multiple fall-throughs.

## 19. Quoting in `case` and Dynamic Patterns

Value position:

~~~bash
case "$filename" in
  *.json) printf 'JSON\n' ;;
  *)      printf 'Other\n' ;;
esac
~~~

Use `"$filename"` to make it clear this is a single value. Inside `case`, Bash has specific expansion rules; quoting still helps readers identify which part is **data**.

### Literal vs. Wildcard Patterns

~~~bash
filename='*.json'

case "$filename" in
  '*.json')
    printf 'Literal name containing asterisk and .json\n'
    ;;
esac
~~~

The quoted pattern `'*.json'` treats `*` **literally**, matching only that exact string; unquoted `*.json` matches any name ending in `.json`.

### Pattern Stored in a Variable

~~~bash
filename='report.json'
suffix_pattern='*.json'

case "$filename" in
  $suffix_pattern)
    printf 'Matched variable pattern\n'
    ;;
  *)
    printf 'No match\n'
    ;;
esac
~~~

In this Bash example, an unquoted variable in the pattern position acts as a shell pattern. If you want a **literal** name entered by a user, design a literal comparison (such as `[ "$filename" = "$expected" ]`) instead of accidentally using data as a wildcard pattern.

**Do not use `eval`** to build dynamic `case` statements. When choices come from users, prefer a set of **declared branches** or a validated data/parser mechanism.

## 20. `case` for Extension Selection: Name Classification Only, Not Content Validation

Example:

~~~bash
input='backup.tar.gz'

case "$input" in
  *.tar.gz|*.tgz)
    format='tar-gzip'
    ;;
  *.json)
    format='json'
    ;;
  *.csv)
    format='csv'
    ;;
  *)
    format='unknown'
    ;;
esac

printf 'Guessed format: %s\n' "$format"
~~~

This is **recognition by filename**, not byte-level content verification. A file named `report.json` can easily contain invalid text or binary data.

When working with important files:

1. Use `case` to select the **intended parser**.
2. Check that the file exists and is readable.
3. Have the parser validate **actual syntax/format**.
4. Have the application check **schema** and business rules.
5. Handle the **exit status** of every checking command.

Never treat a matching extension as proof that the data is safe.

## 21. Using `case` for a CLI Argument Parser

One of the most common uses of `case` is **option dispatch**:

~~~bash
#!/usr/bin/env bash
set -u

mode='staging'
dry_run=false

while (( $# > 0 )); do
  case "$1" in
    --mode)
      if (( $# < 2 )); then
        printf 'Missing value for --mode\n' >&2
        exit 2
      fi
      mode=$2
      shift 2
      ;;
    --mode=*)
      mode=${1#--mode=}
      shift
      ;;
    --dry-run)
      dry_run=true
      shift
      ;;
    -h|--help)
      printf 'Usage: %s [--mode staging|prod] [--dry-run]\n' "$0"
      exit 0
      ;;
    --)
      shift
      break
      ;;
    -*)
      printf 'Invalid option: %s\n' "$1" >&2
      exit 2
      ;;
    *)
      printf 'Positional argument: <%s>\n' "$1"
      shift
      ;;
  esac
done

case "$mode" in
  staging|prod)
    printf 'mode=%s, dry_run=%s\n' "$mode" "$dry_run"
    ;;
  *)
    printf 'Invalid mode: %s\n' "$mode" >&2
    exit 2
    ;;
esac
~~~

### Steps in the Parser

- `while (( $# > 0 ))` loops while arguments remain.
- `case "$1"` selects an action based on the current token.
- `shift` drops the first argument; `shift 2` drops `--mode` and its accompanying value.
- `--mode=*` supports the `--mode=prod` form.
- `--` is commonly used as the **end-of-options marker**; subsequent items should be processed as positional data per contract.
- The `-*` branch reports errors for unsupported options.
- The final `case "$mode"` checks that the chosen option actually belongs to the allowed set.

**Limitation of the example:** This is a simple parser for learning purposes. After `--`, the loop breaks and remaining arguments are not yet processed; if the script needs to support them, additional code is required. Also, accepting a value after `--mode` is a policy choice: here a value starting with `-` is still read as the value and later validated against `staging|prod`.

### Why Not Use `eval` to Parse Arguments?

Each argument is **separate data**. `eval "$*"` or `bash -c "$user_input"` tells the shell to parse data as new commands, easily leading to command injection. Keep arguments in `"$@"`/variables/arrays and branch against a defined set of choices.

## 22. `if` and `case` Inside a Configuration Validation Function

Example of a function requiring `MODE` to be one of three values and requiring `CONFIG_FILE`:

~~~bash
validate_config() {
  local mode=$1
  local config=$2

  if [[ ! -f "$config" ]]; then
    printf 'Missing config file: %s\n' "$config" >&2
    return 2
  fi

  case "$mode" in
    dev|staging|prod)
      ;;
    *)
      printf 'Invalid MODE: %s\n' "$mode" >&2
      return 2
      ;;
  esac

  if [[ ! -r "$config" ]]; then
    printf 'Cannot read config: %s\n' "$config" >&2
    return 3
  fi

  return 0
}
~~~

Calling the function:

~~~bash
mode='staging'
config='./config.json'

if validate_config "$mode" "$config"; then
  printf 'Configuration passed basic checks\n'
else
  rc=$?
  printf 'Invalid, code %s\n' "$rc" >&2
fi
~~~

The function uses:

- `if` to check **filesystem characteristics**.
- `case` to check **string choices**.
- `return N` to return status to the caller.
- Quotes around every path and value variable.

**Limitation:** The function does not verify JSON content or readability under all conditions after the check time. When using real configuration, parsing with `jq`/PowerShell/Python must still check for errors; do not treat `-r` as a lifetime guarantee.

## 23. Exit Status of `if` and `case` When No Branch Runs

Both constructs are **compound commands** with their own exit status.

### `if`

Normally the status of `if` is the status of the command list executed in the chosen branch; if **no condition is true and there is no `else` branch**, the status of the entire `if` is **0** according to Bash/POSIX shell rules.

~~~bash
if false; then
  printf 'Does not run\n'
fi

printf 'if status=%s\n' "$?"
~~~

This can print:

~~~text
if status=0
~~~

This differs from the status of the `false` condition, which was 1. Therefore **do not inspect the status after an empty `if` to infer that its condition was true**.

### `case`

For branches using standard `;;`, the status of `case` reflects the status of the command list in the executed branch; if no pattern matches, Bash usually returns **0**.

~~~bash
case 'unknown' in
  ready)
    false
    ;;
esac

printf 'case status=%s\n' "$?"
~~~

Typically prints 0 because **no branch matched**. If a non-match is a business failure, include a default branch that returns an error:

~~~bash
case "$mode" in
  dev|staging|prod)
    ;;
  *)
    printf 'Unknown mode\n' >&2
    exit 2
    ;;
esac
~~~

### When a Branch Contains Multiple Commands

~~~bash
case "$mode" in
  staging)
    false
    printf 'Continuing\n'
    ;;
esac
~~~

If `printf` succeeds, the branch's status can be 0 even though `false` failed. **Grouping and branching do not automatically aggregate all errors**; you must check critical steps explicitly.

## 24. `if`, `&&`, `||`, and `set -e`

A common Bash line:

~~~bash
set -e
~~~

The option name is `errexit`: it can cause a non-interactive script to exit upon encountering an error in **relevant contexts**. However, `if` conditions, commands in `&&`/`||` lists, and compound commands invoked in conditional contexts have exceptions.

Example:

~~~bash
bash -c '
  set -e

  if false; then
    printf "Never reaches here\n"
  else
    printf "False condition handled normally\n"
  fi

  printf "Script continues\n"
'
~~~

`false` in the `if` condition **does not force** the shell to exit. That is necessary so `if` can inspect the status.

### Functions Called Inside Conditions Have Deeper Exceptions

~~~bash
bash -c '
  set -e

  demo() {
    false
    printf "Function continues\n"
  }

  if demo; then
    printf "Function treated as succeeded\n"
  fi
'
~~~

In Bash, when calling a function in a context where `errexit` is suppressed, commands inside the function may also not cause Bash to exit as you might expect. The final `printf` succeeds, so the function can return 0.

**Better approach:** in important functions, check error codes explicitly and use `return N`.

~~~bash
run_required_task() {
  if some-command --check; then
    return 0
  else
    rc=$?
    printf 'Check failed: %s\n' "$rc" >&2
    return "$rc"
  fi
}
~~~

Do not treat `set -e` as a substitute for defining valid exit statuses of `grep`, `diff`, or business CLIs.

## 25. Testing Pipelines as Conditions

A pipeline also returns an exit status, yet in Bash **by default** the status of the whole pipeline is the status of the **last command**:

~~~bash
if bash -c 'exit 7' | cat; then
  printf 'Pipeline treated as succeeded because cat succeeded\n'
fi
~~~

Even though the producer returned 7, `cat` typically reads EOF and returns 0.

If the entire pipeline should succeed only when **every step succeeds**, Bash provides:

~~~bash
set -o pipefail
~~~

When enabled, a pipeline returns the status of the **rightmost command with a non-zero exit code**, or 0 if all succeed.

~~~bash
(
  set -o pipefail

  if bash -c 'exit 7' | cat; then
    printf 'Did not succeed\n'
  else
    rc=$?
    printf 'Pipeline error: %s\n' "$rc" >&2
  fi
)
~~~

Use a subshell so you do not alter the options of the parent Bash session.

### `PIPESTATUS` to Identify Which Component Failed

~~~bash
bash -c 'exit 7' | cat
statuses=("${PIPESTATUS[@]}")

printf 'Per-step codes: %s\n' "${statuses[*]}"
~~~

Expected output:

~~~text
Per-step codes: 7 0
~~~

**Save `PIPESTATUS` immediately** after the pipeline; a subsequent command updates the array. `pipefail` helps aggregate status, not replace distinguishing **producer errors** from **consumer errors** when an application needs detailed reporting.

## 26. Classifying `grep` and `diff` Statuses in `if`

Avoid using:

~~~bash
if grep -Fq 'READY' config.txt; then
  printf 'Ready\n'
else
  printf 'No READY\n'
fi
~~~

if you need to know whether the file was **readable**, because the `else` branch can occur due to either **no match or an error**.

### `grep` Classification Pattern

~~~bash
if grep -F -- 'READY' config.txt > /dev/null; then
  printf 'Has READY\n'
else
  rc=$?
  case "$rc" in
    1)
      printf 'READY not found\n'
      ;;
    *)
      printf 'grep failed, code %s\n' "$rc" >&2
      exit "$rc"
      ;;
  esac
fi
~~~

In common `grep` versions, status 0 means matching lines found, 1 means no match, and codes greater than 1 indicate errors. If using the `-q` flag, there can be subtleties when a match is found and a read error also occurs; consult the `grep` contract of your target system.

### `diff` Classification Pattern

~~~bash
if diff -q -- left.txt right.txt > /dev/null; then
  printf 'Both files are identical\n'
else
  rc=$?
  case "$rc" in
    1)
      printf 'Files differ\n'
      ;;
    *)
      printf 'diff encountered error, code %s\n' "$rc" >&2
      exit "$rc"
      ;;
  esac
fi
~~~

In many implementations, `diff` uses 0 when identical, 1 when different, and greater than 1 on error. Do not merely write `if diff; then ... else "files differ"` if you need to distinguish **differing files** from **missing file / permission denied**.

## 27. Bash, POSIX `sh`, and Portability

Both basic `if` and `case` belong to POSIX shell, so they can appear in `#!/bin/sh` scripts:

~~~sh
#!/bin/sh

mode=staging

if [ "$mode" = staging ]; then
  printf 'Staging\n'
fi

case "$mode" in
  dev|staging|prod)
    printf 'Allowed\n'
    ;;
  *)
    printf 'Invalid mode\n' >&2
    exit 2
    ;;
esac
~~~

Features **not guaranteed by POSIX `sh`**:

| Feature | Bash | POSIX `sh` |
| --- | --- | --- |
| `if ... then ... elif ... fi` | Yes | Yes |
| `case ... in ... esac` with `;;` | Yes | Yes |
| `test` / `[ ... ]` | Yes | Yes |
| `[[ ... ]]` | Yes | No |
| `[[ STRING =~ REGEX ]]` | Yes | No |
| `(( expression ))` as a command | Yes | Not guaranteed |
| Arithmetic expansion `$((...))` | Yes | Yes |
| Case terminators `;&`, `;;&` | Yes in modern Bash | No |
| `PIPESTATUS` array | Yes | No |
| `set -o pipefail` | Yes | Not guaranteed by POSIX `sh` |
| Indexed arrays `items=(...)` | Yes | No |

If Bash-specific features are needed:

~~~bash
#!/usr/bin/env bash
~~~

and run with Bash. Do not invoke `sh script.sh` expecting the shebang to force `sh` to switch to Bash. When a script must run on Dash or `/bin/sh` of another environment, avoid `[[ ]]` and Bash-only extensions.

## 28. PowerShell `if`: Conditions Are Expressions, Not Automatically CLI Exit Statuses Like Bash

In PowerShell:

~~~powershell
$mode = 'staging'

if ($mode -eq 'staging') {
    Write-Output 'Staging'
}
elseif ($mode -eq 'prod') {
    Write-Output 'Production'
}
else {
    Write-Output 'Unknown mode'
}
~~~

PowerShell uses:

- `if (...) { ... }`
- `elseif (...) { ... }`
- `else { ... }`

Comparisons `-eq`, `-ne`, `-lt`, `-le`, `-gt`, `-ge` are PowerShell operators. In Bash `test`, the integer operators look similar, yet parsing structure and data types **are not the same**.

### Truthiness Differences

~~~powershell
if (0) {
    'True'
}
else {
    'False'
}
~~~

In PowerShell, the number `0` normally converts to Boolean false. In Bash, `if` evaluates **command exit status**, where status 0 means true.

Do not mechanically translate:

~~~bash
if some-command; then
  ...
fi
~~~

into a stdout value check in PowerShell. For **native executables** in PowerShell, to determine success by exit code, check `$LASTEXITCODE` where appropriate.

### Native CLI Example

~~~powershell
& git --version *> $null
$rc = $LASTEXITCODE

if ($rc -eq 0) {
    Write-Output 'Git command succeeded'
}
else {
    Write-Error "Git command failed: $rc"
}
~~~

`$?` in PowerShell is a **Boolean success status**, not a numeric exit status like `$?` in Bash.

## 29. PowerShell `switch`: Multiple Matching Modes Unlike `case`

PowerShell has the `switch` construct:

~~~powershell
$mode = 'staging'

switch ($mode) {
    'dev'     { 'Development' }
    'staging' { 'Staging' }
    'prod'    { 'Production' }
    default   { 'Unknown mode' }
}
~~~

By default, `switch` in PowerShell normally performs **case-insensitive** comparisons for string data per PowerShell's mechanism, unlike standard Bash `case`.

### `switch -Wildcard`

~~~powershell
$file = 'report.json'

switch -Wildcard ($file) {
    '*.json' { 'JSON'; break }
    '*.csv'  { 'CSV'; break }
    default  { 'Other' }
}
~~~

`-Wildcard` requests PowerShell wildcard patterns. Depending on context, patterns may look conceptually similar with `*`/`?`, yet **you should not assume all syntax details or escape edge cases match Bash globs**.

### `switch -Regex`

~~~powershell
$value = '12345'

switch -Regex ($value) {
    '^[0-9]+$' { 'Digits'; break }
    default    { 'Not digits' }
}
~~~

`-Regex` uses PowerShell's .NET regex engine, not Bash shell globs.

### `-CaseSensitive`

When the contract requires case sensitivity, use PowerShell's corresponding option and test with real samples:

~~~powershell
switch -CaseSensitive ('READY') {
    'ready' { 'lowercase' }
    'READY' { 'uppercase' }
}
~~~

### A Control-Flow Difference

PowerShell `switch` can execute **multiple matching branches**, not defaulting to "run only the first matching branch like Bash `case` with `;;`". If you want only one selection, use `break` appropriately, or design mutually exclusive patterns.

**Choose according to the contract:** Bash `case` uses shell patterns; PowerShell `switch` has its own literal/wildcard/regex modes, case-sensitivity mechanics, and iteration/matching rules.

## 30. CMD `if`: Completely Different Syntax and Mechanism

In Windows Command Prompt:

~~~bat
@echo off

set "MODE=staging"

if /I "%MODE%"=="staging" (
    echo Staging
) else (
    echo Other mode
)
~~~

`/I` in CMD enables case-insensitive comparison in appropriate check forms. Parentheses group batch commands; they **do not create a Bash-style subshell**.

### File Check

~~~bat
@echo off

if exist "C:\Work\config.ini" (
    echo Config exists.
) else (
    >&2 echo Config missing.
)
~~~

### Exit Status Check

~~~bat
@echo off

where.exe git >NUL 2>&1

if errorlevel 1 (
    >&2 echo Git was not found or lookup failed.
) else (
    echo Git was found.
)
~~~

`if errorlevel N` in `cmd.exe` checks whether the status is **greater than or equal to N**, not strict equality.

### Percent-Expansion Pitfall Inside Parenthesized Blocks

~~~bat
@echo off

set "NAME=before"

(
    set "NAME=after"
    echo %NAME%
)
~~~

In batch files, `%NAME%` can be expanded **when the entire `(...)` block is parsed**, so `echo` still prints the old value. If you need the updated value, understand delayed expansion `!NAME!` and its interaction with data containing `!`.

**Do not copy verbatim** Bash `case ... esac` or `[[ ... ]]` into CMD. CMD has its own conditional commands and operator set.

## 31. Do Not Use `case` as a Security Mechanism or General Parser

Example:

~~~bash
case "$filename" in
  *.json)
    printf 'Will attempt to parse as JSON\n'
    ;;
esac
~~~

This only checks the filename. It **does not prevent**:

- Malformed JSON or invalid schemas.
- Symlinks pointing outside the expected directory.
- A file being replaced after the check.
- Input containing sensitive information.
- Permission errors when opening the file.
- Crashes in the parser program.
- Inputs large enough to exhaust memory.

Similarly, `case "$mode" in prod|staging) ...` ensures `mode` belongs to the allowed set, yet by itself it **does not guarantee the script is running on the right host, account, or resource**.

For critical automation, combine:

1. **Type/format validation** of variables and arguments.
2. **Environment and execution permission checks**.
3. **Proper quoting** for paths and argv.
4. **Execution with least privilege**.
5. **Exit code checks on every critical operation**.
6. **Controlled logging**, without leaking secrets.
7. **Rollback / temporary-file mechanisms** when side effects must be protected.

## 32. Comprehensive Practice Lab: Configuration Filter by File Type

Objective: accept **one file path** and a `--mode` option, performing only **basic read/check operations** without modifying the input file.

Illustrative Bash script:

~~~bash
#!/usr/bin/env bash
set -u

usage() {
  printf 'Usage: %s --mode dev|staging|prod FILE\n' "$0" >&2
}

fail() {
  printf 'ERROR: %s\n' "$1" >&2
  exit 2
}

mode=''
file=''

while (( $# > 0 )); do
  case "$1" in
    --mode)
      (( $# >= 2 )) || fail 'Missing value after --mode'
      mode=$2
      shift 2
      ;;
    --mode=*)
      mode=${1#--mode=}
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    --)
      shift
      break
      ;;
    -*)
      fail "Unknown option: $1"
      ;;
    *)
      if [[ -n "$file" ]]; then
        fail 'Only one file path is accepted'
      fi
      file=$1
      shift
      ;;
  esac
done

# If arguments follow --, accept exactly one positional path.
if (( $# > 0 )); then
  if [[ -n "$file" || $# -ne 1 ]]; then
    fail 'Invalid number of paths'
  fi
  file=$1
fi

case "$mode" in
  dev|staging|prod)
    ;;
  *)
    usage
    fail "Invalid mode: $mode"
    ;;
esac

if [[ -z "$file" ]]; then
  usage
  fail 'Missing file path'
fi

if [[ ! -f "$file" ]]; then
  fail "Not a regular file: $file"
fi

if [[ ! -r "$file" ]]; then
  fail "Cannot read file: $file"
fi

case "$file" in
  *.json)
    file_type='json'
    ;;
  *.csv)
    file_type='csv'
    ;;
  *.txt)
    file_type='text'
    ;;
  *)
    fail "Unsupported extension: $file"
    ;;
esac

printf 'mode=%s\n' "$mode"
printf 'type=%s\n' "$file_type"
printf 'input=%s\n' "$file"

# This only checks name, existence, and permissions:
# when processing real data, invoke the appropriate parser and check exit status.
~~~

Example invocations after saving as `check-file.sh`:

~~~bash
bash ./check-file.sh --mode staging ./config.json
bash ./check-file.sh --mode=prod './my reports/report.csv'
bash ./check-file.sh --help
~~~

The file must exist for the check to succeed. Invalid cases print errors to stderr and return a non-zero exit code.

### Design Analysis

1. `while` iterates through arguments; `case` classifies each token.
2. The `--mode` branch ensures another argument exists before reading `$2`, which helps under `set -u`.
3. `case "$mode"` restricts the mode to the **allowed set**.
4. `if [[ -f ... ]]` and `[[ -r ... ]]` check file type and readability.
5. `case "$file"` classifies the **extension**, without parsing content itself.
6. All path variables are quoted when passed as single arguments.
7. `fail` has a simple contract: message to stderr and exit code `2`.
8. The parser does not use `eval` or build a command string from user input.
9. `--` ends option parsing; subsequent arguments are handled separately.
10. No writing, deleting, or modifying files; well suited for testing conditional structures before adding side effects.

**Limitation:** An empty path is treated as missing; thus the script does not explicitly distinguish a user intentionally passing an empty string as the file from omitting the file, though both are invalid under this contract. If the CLI needs to support multiple files or paths starting with a hyphen, the parser must be extended and tested separately.

## 33. Troubleshooting Process When `if` or `case` Picks the Wrong Branch

When Bash chooses the wrong branch, check:

1. **Which shell is running?** Bash, Dash/POSIX `sh`, PowerShell, or CMD?
2. **Is the condition a command or an expression?** `if` relies on exit status, not stdout text.
3. **What is the actual exit code?** Save `$?` immediately after the command if needed, or put the command directly inside `if` to branch on it.
4. **Is a pipeline masking errors?** Check `pipefail` or `PIPESTATUS` when using Bash.
5. **Is any data unset or empty?** Check `${VAR+x}`, `${VAR-}`, and argument count `$#`.
6. **Is quoting correct?** Especially inside `[ ... ]` and with paths containing spaces.
7. **Numeric or string comparison?** `[ "$x" -gt 3 ]` differs from `[ "$x" = 3 ]`.
8. **Pattern or regex?** `case` uses shell patterns; Bash `=~` uses regex.
9. **Was a `*` pattern placed too early?** An earlier matching branch can shadow later ones.
10. **Were `;&` / `;;&` used?** Those terminators can execute multiple branches unexpectedly.
11. **Which matching options are active in Bash?** `nocasematch` and locale can affect results.
12. **Did the actual command fail?** Check operation results rather than pre-testing only with `-f`/`-r`.
13. **Is the script using `if` under `set -e`?** Understand `errexit` exceptions inside functions and compound commands.
14. **Are secrets printed in traces?** Only debug with suitable test data.

### Syntax Checking and Tracing Commands

~~~bash
bash -n ./check-file.sh
~~~

`bash -n` checks syntax without running most commands in the script. It does not validate logic, data, or external programs.

~~~bash
bash -x ./check-file.sh --mode staging ./config.json
~~~

`bash -x` prints a trace of expanded commands, useful when diagnosing branches. However, it can expose variable values and sensitive arguments on stderr. Do not enable `xtrace` indiscriminately in CI containing tokens or passwords.

## 34. Common Errors and Fixes

| Symptom | Cause | Fix |
| --- | --- | --- |
| `if printf false` still runs `then` | `printf` returns 0 even when printing `false` | Check status or an appropriate expression |
| `[... ]` reports "command not found" | Missing spaces separating `[` and `]` | Write `[ "$x" = foo ]` |
| `[ "$n" > 2 ]` unexpectedly creates a file | `>` is interpreted by the shell as redirection | Use `-gt` or `(( ... ))` |
| `[ $name = foo ]` fails on names with spaces | Unquoted variable undergoes split/glob | Quote `"$name"` |
| `[[ "$file" == "*.json" ]]` fails to match `report.json` | Pattern was quoted into a literal | Use `[[ "$file" == *.json ]]` |
| `case` pattern `[0-9]*` accepts `1abc` | Only the first character is constrained to be a digit | Exclude `''|*[!0-9]*` first |
| `case` always enters the default branch | `*` was placed at the top | Place `*` at the end |
| `case` executes the body of a non-matching branch | Used `;&` | Use `;;` when you want to stop |
| `case` continues evaluating multiple patterns | Used `;;&` | Use `;;` or write explicit conditions |
| Script returns 0 even though an earlier branch failed | Compound command takes status of the last command | Check each step or `return N` |
| `if grep; then ... else ...` reports "no results" when file errored | Failed to classify `grep` exit code | Use `case "$rc"` in the `else` branch |
| `if ! cmd; then rc=$?` receives 0 | `!` inverts the status | Use `if cmd; then ... else rc=$? ... fi` |
| `set -e` does not stop inside a function called from `if` | `errexit` exception rules | Check status explicitly inside the function |
| Script run with `sh` errors on `[[` | `[[ ]]` is Bash-specific | Run with Bash or use POSIX `[ ]` |
| PowerShell `switch` runs multiple branches | `switch` semantics differ from Bash `case` | Use `break` / mutually exclusive patterns |
| CMD `if` prints old value inside a block | Percent expansion happens before running the block | Understand delayed expansion |
| File named `config.json` fails in parser | Extension does not guarantee JSON content | Use a real data parser and handle errors |

## 35. Practice Exercises with Answers

### Exercise 1 — Exit Status or Text?

~~~bash
if printf 'false\n'; then
  printf 'THEN\n'
else
  printf 'ELSE\n'
fi
~~~

**Question:** Which branch runs?

**Answer:** `THEN`, because `printf` succeeds and returns status 0. The word `false` it prints is not `if`'s Boolean condition.

### Exercise 2 — Checking an Empty String

Write a Bash/POSIX condition that only allows continuing when `NAME` is non-empty, even if it has not been assigned.

**Answer:**

~~~bash
if [ -n "${NAME-}" ]; then
  printf 'NAME has content\n'
else
  printf 'NAME is unset or empty\n'
fi
~~~

`${NAME-}` avoids directly reading an unset variable under `set -u`.

### Exercise 3 — Integer in Range

**Requirement:** Check that `attempt=3` is between 1 and 5 using `test`.

**Answer:**

~~~bash
attempt=3

if [ "$attempt" -ge 1 ] && [ "$attempt" -le 5 ]; then
  printf 'OK\n'
fi
~~~

Dynamic input data must have its numeric format validated before comparison.

### Exercise 4 — Arithmetic Comparison with 0

~~~bash
if (( 0 )); then
  printf 'A\n'
else
  printf 'B\n'
fi
~~~

**Answer:** `B`. The arithmetic expression evaluates to 0, so `(( ... ))` returns status 1 and the `else` branch runs.

### Exercise 5 — Selecting Format with `case`

**Requirement:** If the filename ends with `.json` or `.jsonl`, print `JSON family`; otherwise print `OTHER`.

**Answer:**

~~~bash
case "$file" in
  *.json|*.jsonl)
    printf 'JSON family\n'
    ;;
  *)
    printf 'OTHER\n'
    ;;
esac
~~~

The `|` between two patterns is not a pipeline.

### Exercise 6 — First Branch Wins

~~~bash
file='backup.tar.gz'

case "$file" in
  *.gz)     printf 'GZIP\n' ;;
  *.tar.gz) printf 'TAR-GZIP\n' ;;
  *)        printf 'OTHER\n' ;;
esac
~~~

**Answer:** `GZIP` because `*.gz` matches first. To classify `.tar.gz` specifically, place `*.tar.gz` before `*.gz`.

### Exercise 7 — Glob Is Not Regex

Why does `[0-9]*` match `1abc`? Write a pattern checking for all digits.

**Answer:** `[0-9]` only forces the first character to be a digit, while `*` matches any remainder. Use:

~~~bash
case "$value" in
  ''|*[!0-9]*) printf 'INVALID\n' ;;
  *)           printf 'DIGITS\n' ;;
esac
~~~

Afterward, still validate numeric bounds.

### Exercise 8 — `;&` vs. `;;&`

~~~bash
value='alpha'

case "$value" in
  a*) printf 'A\n' ;&
  z*) printf 'Z\n' ;;
esac
~~~

**Answer:** Prints both `A` and `Z` because `;&` falls through to execute the body of the next branch **without testing its pattern**. If replaced with `;;&`, Bash tests `z*`, does not match, and does not print `Z`.

### Exercise 9 — `if` Without `else`

~~~bash
if false; then
  printf 'NEVER\n'
fi
printf '%s\n' "$?"
~~~

**Answer:** Bash/POSIX shell normally prints `0`, because **no branch ran** and the status of the entire `if` is 0. Do not confuse it with the status 1 of `false` used as the condition.

### Exercise 10 — Classifying `grep` Status

A script needs to treat "no match" as normal, while a file read error must fail the script.

**Answer:**

~~~bash
if grep -F -- 'READY' input.txt > /dev/null; then
  printf 'FOUND\n'
else
  rc=$?
  case "$rc" in
    1) printf 'NOT FOUND\n' ;;
    *) printf 'grep ERROR: %s\n' "$rc" >&2; exit "$rc" ;;
  esac
fi
~~~

### Exercise 11 — Quoting Inside `[[ ]]`

~~~bash
filename='report.json'

if [[ "$filename" == "*.json" ]]; then
  printf 'MATCH\n'
fi
~~~

**Answer:** Does not print `MATCH` because `"*.json"` is a literal pattern containing an asterisk. Change the RHS to unquoted `*.json` if you want to match the extension.

### Exercise 12 — PowerShell `if`

Write the PowerShell equivalent of checking whether a path is a file and printing `Exists`.

**Answer:**

~~~powershell
$path = '.\config.json'

if (Test-Path -LiteralPath $path -PathType Leaf) {
    Write-Output 'Exists'
}
~~~

PowerShell uses expressions/cmdlets inside parentheses and `{ ... }` blocks, without `then`/`fi`.

### Exercise 13 — PowerShell Wildcard `switch`

**Requirement:** Select a branch for `file='report.csv'` using a wildcard in PowerShell.

**Answer:**

~~~powershell
$file = 'report.csv'

switch -Wildcard ($file) {
    '*.json' { 'JSON'; break }
    '*.csv'  { 'CSV'; break }
    default  { 'OTHER' }
}
~~~

`-Wildcard` selects wildcard mode, and `break` stops after the matching branch if you only want one result.

### Exercise 14 — CMD Exit Status Check

**Requirement:** If `where.exe git` cannot find the executable, report an error from batch.

**Answer:**

~~~bat
@echo off
where.exe git >NUL 2>&1

if errorlevel 1 (
    >&2 echo Git missing.
    exit /b 2
)

echo Git available.
exit /b 0
~~~

`if errorlevel 1` checks for exit code greater than or equal to 1 per CMD semantics.

### Exercise 15 — Two Independent Conditions

**Question:** You need the file to exist **and** the mode to be valid. How do you combine `if` and `case`?

**Answer:**

~~~bash
mode='staging'
file='./config.json'

if [[ ! -f "$file" ]]; then
  printf 'Missing file\n' >&2
  exit 2
fi

case "$mode" in
  dev|staging|prod) ;;
  *) printf 'Invalid mode\n' >&2; exit 2 ;;
esac

printf 'Basic validation passed\n'
~~~

`if` checks the filesystem and `case` validates the mode set. That is a clean division of labor between the two constructs.

## 36. Checklist Before Using in Automation

- [ ] I confirmed whether the condition checks **exit status**, **numeric value**, **string**, **file**, or **pattern**.
- [ ] I remember the shell convention: **status 0 is success**.
- [ ] I use proper `if / then / elif / else / fi` syntax and separators before `then`.
- [ ] I quote values inside `[ ... ]` and dynamic paths.
- [ ] I do not use `>` as numeric comparison inside `[ ... ]`.
- [ ] I distinguish POSIX `[ ... ]` from Bash `[[ ... ]]` and `(( ... ))`.
- [ ] I do not confuse glob `*` with regex `.*`, or `[0-9]*` with "digits only".
- [ ] I order `case` branches with specific patterns first and default `*` last.
- [ ] I checked whether I accidentally used `;&`/`;;&` causing multiple branches to run.
- [ ] I only use dynamic patterns when the contract allows **patterns** rather than literal strings.
- [ ] I tested empty data, unset variables, and out-of-set values.
- [ ] I preserve argument boundaries via `"$@"`, without constructing commands via `eval`.
- [ ] I handle "no match" separately from technical errors in `grep`/`diff` when needed.
- [ ] I understand `set -e` does not replace error checking inside `if`/functions.
- [ ] I enable and understand `pipefail` when a condition depends on multiple pipeline stages.
- [ ] I do not treat a file extension as proof of valid file content.
- [ ] I determined whether the script requires Bash or only POSIX `sh`.
- [ ] I do not copy Bash `case` semantics directly to PowerShell `switch` or CMD `if`.
- [ ] I use test data covering **true, false, empty, ambiguous, filesystem error, and command error** cases.
- [ ] I avoid printing sensitive data in logs or `xtrace` when debugging.

## 37. Key Takeaways

**`if` in Bash selects branches based on the exit status** of a conditional command/expression: **0 means true/success**, non-zero means false per the command's contract. `test`/`[ ... ]` suits many POSIX scripts; Bash adds `[[ ... ]]` for strings, globs/regex, and `(( ... ))` for arithmetic. Choose the right conditional tool, quote data, and inspect actual exit codes instead of inferring from stdout contents.

**`case` selects branches using shell patterns**, making it ideal for modes, actions, filenames, and argument parsers. `*`, `?`, and `[...]` are basic glob symbols, **not regex**. With `;;`, the first matching branch runs and stops; `;&` and `;;&` are Bash extensions that continue to other branches in two distinct ways. Put specific patterns first, the default pattern last, and validate content/types when the task requires it.

In **PowerShell**, `if (...) { ... }` and `switch` have their own data-type semantics, case-sensitivity rules, and wildcard/regex modes. In **CMD**, `if` and `errorlevel` use batch syntax different from Bash. For reliable automation, the most important habits are **knowing exactly what a condition evaluates, preserving input data, handling errors explicitly, and testing branches with small examples**.
