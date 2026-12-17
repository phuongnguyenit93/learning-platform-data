# Distinguishing the test Command, Square Bracket Syntax, and Bash Extensions

In shell scripts, the statement `if [ "$file" -f ]; then ...` looks like a conditional expression, yet it has the **wrong operand order**; `[ -f "$file" ]` is the correct form. In another case, `if [[ $name == *.txt ]]; then ...` works fine in Bash, whereas a script declared with `#!/bin/sh` may report a syntax error when encountering `[[`. The issue is not merely about brackets: **`test`, `[ ... ]`, and `[[ ... ]]` differ in nature, parsing, quoting, and compatibility**.

Within the **Conditions and Loops** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson explains how the shell decides whether to take an `if` branch or loop with `while` via **command exit status**, and compares POSIX `test` and `[ ... ]` with Bash's `[[ ... ]]` and arithmetic expression `(( ... ))`. You will also encounter common failure cases: empty variables, paths with spaces, wildcards, file tests, integers, combining conditions, pipelines, and differences from PowerShell.

Objectives after this lesson:

- Understand why the shell branches on **exit codes** rather than requiring a Boolean value printed to stdout.
- Use `test` and `[ ... ]` with correct syntax in POSIX `sh` and Bash.
- Explain that `[[ ... ]]` is a Bash/ksh extension and why it should not be brought into `#!/bin/sh` by default.
- Compare strings, integers, and file attributes, and handle empty variables with the right operators.
- Distinguish pattern matching, regex, and **literal** string comparison in Bash.
- Combine conditions with `&&`, `||`, `!`, and `if`/`while` constructs without ambiguous syntax.
- Write safe scripts with proper quoting, paths, `PATH`, CWD, stdout/stderr streams, and exit codes.
- Choose the appropriate equivalent in PowerShell instead of copying Bash syntax verbatim.

## 1. Shell Conditions Are Primarily the Status of a Command

In Bash and POSIX shells, `if` executes a **command list** and acts on the exit status of that list:

```sh
if true; then
    printf 'Success branch\n'
fi

if false; then
    printf 'This branch does not run\n'
else
    printf 'Failure branch\n'
fi
```

By common convention, **`0` indicates success**, while a non-zero value indicates failure or a special condition. Therefore:

- `if true` executes the `then` branch;
- `if false` executes the `else` branch if present;
- `if test ...` and `if [ ... ]` execute the `then` branch when the check returns `0`.

Example:

```sh
value='hello'

if test -n "$value"; then
    printf 'Non-empty string\n'
fi
```

`test -n "$value"` does not need to print `True` to the screen. It communicates **via exit status**, not stdout.

```mermaid
flowchart TD
    A["if CONDITION; then ..."] --> B["Execute CONDITION command/expression"]
    B --> C{"Exit code = 0?"}
    C -->|Yes| D["Execute then branch"]
    C -->|No| E["Execute else branch, if any"]
    D --> F["Continue script"]
    E --> F
```

Distinguish **"condition is false"** from **"the check itself errored"**. Some uses of `test` return different statuses when the condition is false versus when syntax/arguments are invalid; when reliability matters, verify syntax and handle errors appropriately.

## 2. `test` Is a Checking Command, Not Language Brackets

POSIX defines the `test` utility to evaluate expressions involving **strings**, **integers**, and **files**.

```sh
name='Linh'

test -n "$name"
printf 'Exit status: %s\n' "$?"

test "$name" = 'Linh'
printf 'Exit status: %s\n' "$?"
```

Both checks succeed and therefore typically print `0`. In an actual script, you rarely need to print `$?` after every call; use `if` directly:

```sh
if test "$name" = 'Linh'; then
    printf 'Name matches\n'
fi
```

`test` can be a **shell builtin** and also exist as an external executable on some systems. The shell typically prefers the builtin if available. You can observe this in Bash:

```bash
type -a test
command -v test
```

Do not assume `test` necessarily spawns an external process. Also do not rely on `echo`/`printf` output from another program to decide a condition if that program's contract already uses exit codes.

## 3. `[ ... ]` Is Another Way to Write `test`, but `]` Is Mandatory

The syntax:

```sh
[ -n "$name" ]
```

usually has the same effect as:

```sh
test -n "$name"
```

**The `[` character in POSIX shell is the name of a command/utility** (typically a builtin). It accepts expression arguments, and **`]` must be a separate closing argument**.

Valid example:

```sh
if [ "$name" = 'Linh' ]; then
    printf 'Correct name\n'
fi
```

Invalid examples:

```sh
# Wrong: missing space after [
# if ["$name" = 'Linh' ]; then ...

# Wrong: missing space before ]
# if [ "$name" = 'Linh']; then ...

# Wrong: missing closing argument ]
# if [ "$name" = 'Linh'; then ...
```

For `test`, **do not** add the `]` argument:

```sh
test "$name" = 'Linh'
```

Remember: spaces in `[ "$x" = y ]` are **argument separators for the command**, not merely formatting style.

## 4. How Does POSIX `[` Differ from Bash's `[[`?

`[[ ... ]]` in Bash is a **special conditional construct parsed by the shell** (compound command/keyword), not a duplicate of the `[` utility with an extra character.

| Feature | `test ...` | `[ ... ]` | Bash `[[ ... ]]` |
| --- | --- | --- | --- |
| Part of POSIX `sh` | Yes | Yes | **No** |
| Closing token | None | `]` | `]]` |
| Nature | Command/utility | Command/utility | Shell conditional construct |
| Can unquoted variables undergo word splitting/globbing? | **Yes**, when shell expands arguments outside the expression | **Yes** | **Not under standard rules inside `[[`** |
| Pattern matching on right side of `==` | Not with the same semantics | Not with the same portable semantics | Yes |
| Regex `=~` | No | No | Yes in Bash |
| Use `&&`/`||` *inside* the expression | No | No | Yes |
| Usable in portable `#!/bin/sh` scripts | Yes | Yes | No |

In Bash:

```bash
name='report.txt'

if [[ $name == *.txt ]]; then
    printf 'Name ends with .txt\n'
fi
```

This example uses the **pattern matching feature of `[[ ... ]]`**. Do not switch the shebang to `#!/bin/sh` while keeping this syntax.

Some other shells such as ksh and zsh also support `[[ ... ]]`, though details may differ; do not treat `[[` as a universal standard across all shells.

## 5. Why Does Quoting Matter More with `[ ... ]`?

Consider a variable containing spaces:

```sh
file='Báo cáo cuối kỳ.txt'

if [ -n "$file" ]; then
    printf 'Filename is present\n'
fi
```

Inside `[ ... ]`, the shell processes `"$file"` **before** invoking the `[` utility. Quoting keeps the content as **a single argument**.

Conversely:

```sh
file='Báo cáo cuối kỳ.txt'

# Avoid writing:
# [ -n $file ]
```

An unquoted `$file` can undergo **word splitting**, causing `[` to receive more arguments than intended and report an error or evaluate incorrectly. If the variable contains `*`, unquoted expansion can also trigger **pathname expansion**, depending on files currently in the CWD.

In Bash, `[[ -n $file ]]` avoids that kind of word splitting/globbing inside the expression:

```bash
if [[ -n $file ]]; then
    printf 'Filename is present\n'
fi
```

However, do not conclude that **quoting is unnecessary everywhere in Bash**. When passing `"$file"` as an argument to another program or using `[ ... ]`, quoting remains critical.

## 6. Checking Empty and Non-Empty Strings

Three common POSIX ways:

```sh
value=''

test -z "$value"     # True if string length is 0
[ -z "$value" ]      # Same purpose
[ -n "$value" ]      # True if string length is non-zero
```

In Bash:

```bash
[[ -z $value ]]
[[ -n $value ]]
```

Suppose a script accepts exactly one argument:

```sh
#!/bin/sh

if [ "$#" -ne 1 ]; then
    printf 'Usage: %s NAME\n' "$0" >&2
    exit 2
fi

name=$1
if [ -z "$name" ]; then
    printf 'Name must not be empty\n' >&2
    exit 2
fi

printf 'Hello, %s\n' "$name"
```

**Having no argument** differs from **having one empty argument**. The condition `[ "$#" -ne 1 ]` catches the wrong argument count; `[ -z "$name" ]` catches an empty value.

In Bash with `set -u`, referencing an **unassigned** variable can raise an error before `test` runs. When you need to allow an unset variable, use an expansion with a default value, such as `"${OPTIONAL_NAME-}"`, and then check the value. Distinguishing an "unset" variable from a set-but-empty variable may be necessary depending on the application contract.

## 7. Literal String Comparison in `test` or `[`

POSIX uses `=` and `!=` to compare strings:

```sh
expected='release'
mode='release'

if [ "$mode" = "$expected" ]; then
    printf 'Matching mode\n'
fi

if [ "$mode" != 'debug' ]; then
    printf 'Not debug\n'
fi
```

Inside `[ ... ]`, `=` is a **string** comparison; it does not mean the values must be numbers. For portability, use `=` instead of `==`: some shells accept `==` as an extension, but POSIX does not require it.

Example with a variable containing `*`:

```sh
left='*.txt'
right='*.txt'

if [ "$left" = "$right" ]; then
    printf 'Both strings are identical\n'
fi
```

Quoting preserves the `*` character literally in both values. `[ ... ]` does not automatically turn the right-hand argument into a glob expression the way Bash's `[[ ... ]]` does.

## 8. `[[ ... == pattern ]]`: Pattern Matching in Bash

In Bash, `==` inside `[[ ... ]]` enables **pattern matching** on the right-hand side when the pattern is unquoted:

```bash
file='Báo cáo cuối kỳ.txt'

if [[ $file == *.txt ]]; then
    printf 'Has .txt suffix\n'
fi
```

Unlike glob expansion into a list of filenames in the CWD, here `*.txt` is a **pattern matched against the value of `file`**.

Compare three cases:

```bash
value='report.txt'

[[ $value == *.txt ]]        # true: *.txt is a pattern
[[ $value == '*.txt' ]]      # false: compared against literal string "*.txt"
[[ $value == "report.txt" ]] # true: literal string
```

When the **pattern is stored in a variable**:

```bash
pattern='*.txt'
value='report.txt'

[[ $value == $pattern ]]     # Right side is interpreted as a pattern
[[ $value == "$pattern" ]]   # Right side is interpreted literally
```

This is a very important point: **quote the right-hand side of `==` inside `[[ ... ]]` if you want an exact character-by-character string comparison**, and leave it unquoted only when you actually want a pattern.

## 9. The Portable Way to Match Patterns: `case`

POSIX `sh` scripts do not have standard `[[ ... == pattern ]]`, but they do have `case`:

```sh
file='Báo cáo cuối kỳ.txt'

case "$file" in
    *.txt)
        printf 'Text file by name\n'
        ;;
    *.csv)
        printf 'CSV file by name\n'
        ;;
    *)
        printf 'Other suffix\n'
        ;;
esac
```

`case` is the portable way to match strings against shell patterns. It does not automatically check whether the file exists, nor does it open the file contents to determine the true format.

If you need to avoid confusing filename suffixes with actual contents or file types, combine this with an actual file check `[ -f "$file" ]` or an appropriate format-identification mechanism.

## 10. Regex `=~` Is a Bash Extension, Different from Glob

Bash supports matching **Extended Regular Expressions (ERE)** via `=~` inside `[[ ... ]]`:

```bash
input='4821'

if [[ $input =~ ^[0-9]+$ ]]; then
    printf 'Contains ASCII digits only\n'
fi
```

Here `^` and `$` anchor the start and end; `[0-9]+` requires one or more digits. This expression cannot be used as a regex operator of POSIX `test` or `[`.

Example of capturing groups in Bash:

```bash
label='build-42'
regex='^([[:alpha:]]+)-([0-9]+)$'

if [[ $label =~ $regex ]]; then
    printf 'Group name: %s\n' "${BASH_REMATCH[1]}"
    printf 'Version number: %s\n' "${BASH_REMATCH[2]}"
fi
```

`BASH_REMATCH` is a Bash array holding the matched text and captured groups; it is not part of POSIX `sh`. When you want to use a **regular expression**, store the regex in a variable and use `[[ $value =~ $regex ]]` to avoid hard-to-read interactions between quoting and the parser.

**Do not confuse glob with regex:** `*.txt` is a shell glob, whereas a regex for names ending in `.txt` might be `.*[.]txt$`. The two pattern languages have their own syntax and semantics.

## 11. Integer Comparison with `-eq`, `-ne`, `-lt`, `-le`, `-gt`, `-ge`

`test`/`[` does not use `<` or `>` in a portable arithmetic sense. Instead:

| Operator | Meaning | Example |
| --- | --- | --- |
| `-eq` | Equal | `[ "$count" -eq 5 ]` |
| `-ne` | Not equal | `[ "$count" -ne 0 ]` |
| `-lt` | Less than | `[ "$count" -lt 10 ]` |
| `-le` | Less than or equal | `[ "$count" -le 10 ]` |
| `-gt` | Greater than | `[ "$count" -gt 0 ]` |
| `-ge` | Greater than or equal | `[ "$count" -ge 1 ]` |

POSIX shell example:

```sh
count=7

if [ "$count" -ge 1 ] && [ "$count" -le 10 ]; then
    printf 'In range 1..10\n'
fi
```

**`-eq` differs from `=`**: `-eq` compares integers, whereas `=` compares strings. `[ '07' = '7' ]` is typically false because the two strings differ; numeric comparison treats them differently depending on integer syntax validity in the running utility.

Do not use `-eq` on unvalidated strings:

```sh
value='not-a-number'

# Can raise an error because the argument is not a valid integer:
# [ "$value" -eq 10 ]
```

A failing numeric check does not mean "less than or greater than". When an application requires input validation, **validate the format before comparing values**.

## 12. Do Not Mix Up Operand Order in File Tests

Common file checks:

| Expression | Typical meaning |
| --- | --- |
| `[ -e "$path" ]` | Path exists per file check |
| `[ -f "$path" ]` | Is a regular file |
| `[ -d "$path" ]` | Is a directory |
| `[ -L "$path" ]` | Is a symbolic link |
| `[ -s "$path" ]` | File has size greater than 0 |
| `[ -r "$path" ]` | Readable per permission check |
| `[ -w "$path" ]` | Writable per permission check |
| `[ -x "$path" ]` | Executable/searchable per permission check |

Example:

```sh
file='./Báo cáo cuối kỳ.txt'

if [ -f "$file" ]; then
    printf 'Regular file exists: %s\n' "$file"
else
    printf 'Regular file not found\n' >&2
fi
```

Incorrect:

```sh
# Wrong order: -f is a unary operator placed BEFORE the filename
# [ "$file" -f ]
```

In particular, `-e` checks whether a path resolves to an existing object, while a broken symbolic link can cause `-e` to return false even as `-L` still detects the link itself. Do not use a single check for every notion of "existence".

**Important limitation:** `-r`, `-w`, and `-x` do not guarantee that a subsequent read/write/execute operation will succeed. Actual permissions, ACLs, parent directories, mount options, and file changes between check and open (**TOCTOU**) can all interfere. When performing an operation, still check the **result of the actual operation**.

## 13. File and Directory Checks in Bash `[[ ... ]]`

In Bash, similar unary operators are commonly used inside `[[ ... ]]`:

```bash
directory='./reports'
file='./reports/final.txt'

if [[ -d $directory && -f $file ]]; then
    printf 'Expected directory and file exist\n'
fi
```

`[[ ... ]]` does not perform ordinary word splitting and pathname expansion on `$directory` and `$file`, so spaces do not split them into multiple arguments inside this construct.

However, when **opening or passing a file to an external program**, you must still quote:

```bash
if [[ -f $file ]]; then
    wc -l -- "$file"
fi
```

Not every version of `wc` accepts the exact same options, though `--` is supported by many GNU utilities to mark the end of options. For programs that do not support `--`, prefixing relative paths with `./` when appropriate can prevent filenames starting with `-` from being parsed as options.

If a path comes from untrusted data, checking `-f` alone before `rm` or `cp` is not enough to eliminate risks from permissions, symlinks, or changes between check and action. Constrain scope, validate the path, and catch real errors.

## 14. Combining Conditions: Use `&&` and `||` Outside `[ ... ]`

For portable scripts, combine **independent test commands**:

```sh
name='report.txt'
count=3

if [ -n "$name" ] && [ "$count" -gt 0 ]; then
    printf 'Valid name and count > 0\n'
fi
```

In the shell:

- `A && B` runs `B` only when `A` succeeds;
- `A || B` runs `B` only when `A` fails;
- `! A` negates the status of command/condition `A` in valid syntactic contexts.

Example:

```sh
if [ ! -e "$file" ]; then
    printf 'Path not seen yet\n'
fi

if [ -f "$file" ] || [ -d "$file" ]; then
    printf 'Is a regular file or directory\n'
fi
```

`[ ! -e "$file" ]` places the `!` operator **inside** the `[` utility. Writing `if ! [ -e "$file" ]; then` uses the **shell's** `!` operator to negate the exit status of the entire command. Both are usable, but you must understand they operate at two different levels.

**Do not cram all logic into a single `[ ... ]` pair.** Splitting into clear checks is usually easier to read and safer.

## 15. Why Avoid `-a` and `-o` Inside `test`/`[`?

Some shells/utilities accept:

```sh
# Avoid in new POSIX code:
# [ -n "$name" -a -f "$file" ]
# [ -f "$file" -o -d "$file" ]
```

However, `test` parsing rules can become **ambiguous** when combining multiple operands, especially with strings whose values look like operators. `-a`/`-o` are not recommended portable choices for combining complex expressions; newer POSIX standards have narrowed or removed this usage.

Replace them with separate conditional commands:

```sh
if [ -n "$name" ] && [ -f "$file" ]; then
    printf 'Has name and file\n'
fi

if [ -f "$file" ] || [ -d "$file" ]; then
    printf 'Has regular file or directory\n'
fi
```

In Bash `[[ ... ]]`, `&&` and `||` are **operators of the conditional construct itself**:

```bash
if [[ -n $name && -f $file ]]; then
    printf 'Has name and file\n'
fi
```

Do not write `[ ... && ... ]` thinking `&&` among the arguments becomes an operator of `[`. The shell parses `&&` at the **shell syntax layer**, and that syntax does not form a valid `test` expression as you might expect.

## 16. Parentheses: Command Grouping Is Not `test` Expression Grouping

In Bash/POSIX shell, `( ... )` is **command grouping in a subshell**:

```sh
mode='parent'

(
    mode='child'
    printf 'Inside group: %s\n' "$mode"
)

printf 'Outside group: %s\n' "$mode"
```

Typical output:

```text
Inside group: child
Outside group: parent
```

Conversely, `[[ ( condition1 || condition2 ) && condition3 ]]` is how Bash groups **logic inside a conditional construct**:

```bash
file='./report.csv'

if [[ ( $file == *.csv || $file == *.txt ) && -n $file ]]; then
    printf 'Name has an accepted data suffix\n'
fi
```

Do not copy that parenthesis style into `[ ... ]` and expect it to work the same way. In POSIX `sh`, you can use `case` or multiple `[ ... ]` commands combined cleanly with `&&`/`||`.

If you use `( command1; command2 )` at the shell level, variable updates typically remain inside the subshell environment. Thus, distinguish **grouping conditions for readability** from **grouping commands to create a separate execution environment**.

## 17. `[[ ... ]]` Lexicographical Comparison and the `<`, `>` Operators

In Bash, `[[ $a < $b ]]` and `[[ $a > $b ]]` perform **lexicographical string comparison**, dependent on locale/collation rules:

```bash
left='apple'
right='banana'

if [[ $left < $right ]]; then
    printf 'apple precedes banana under the current comparison\n'
fi
```

**Do not use `<` to compare integers.** For example, the strings `'10'` and `'2'` may sort differently in lexicographical order than in numeric order; to compare numbers, use `-lt`/`-gt` or an arithmetic expression.

At the POSIX `sh` level, `<` and `>` are also **stream redirection operators** in shell syntax. Do not write `[ "$a" < "$b" ]` expecting portable string comparison: the shell may interpret it as stdin redirection.

For applications requiring consistent sort order across machines, choose an **explicit locale** or use a language/comparison function tailored to the schema. For Unicode filenames, locale collation order is not automatically equivalent to byte order.

## 18. Bash `(( ... ))`: Arithmetic Expressions Are a Different Construct

Bash has an arithmetic command:

```bash
count=3

if (( count > 0 && count < 10 )); then
    printf 'In range 1..9\n'
fi
```

Key differences:

- `(( ... ))` is a Bash arithmetic construct, **not general POSIX `sh` conditional syntax**.
- Inside, `>`, `<`, `==`, `!=` have arithmetic meaning.
- The status of `(( expression ))` is **`0` if the expression value is non-zero**; if the expression evaluates to `0`, the status is **non-zero**.

Example:

```bash
count=0

if (( count )); then
    printf 'Non-zero\n'
else
    printf 'Zero\n'
fi
```

Note the pitfall with `set -e`:

```bash
set -e
count=0

# Risk of exiting the script because the expression evaluates to old value 0:
# ((count++))

# Safer increment pattern when starting at 0:
((count += 1))
```

`((count += 1))` evaluates to 1 after assignment, so it succeeds in this case. Still, for computations that might evaluate to 0, consider the **exit status context**.

## 19. Untrusted Numeric Input: Validate Before Computing

In POSIX `sh`, you can check that a string consists of **non-negative ASCII digits** before passing it to numeric operators:

```sh
port=$1

case "$port" in
    ''|*[!0-9]*)
        printf 'Port must be a digit string\n' >&2
        exit 2
        ;;
esac

if [ "$port" -ge 1 ] && [ "$port" -le 65535 ]; then
    printf 'Port is within allowed range\n'
else
    printf 'Port outside range 1..65535\n' >&2
    exit 2
fi
```

The pattern `*[!0-9]*` in `case` means the string contains **at least one character that is not an ASCII digit under this pattern**. The empty case is caught separately.

In Bash you can combine regex with a range check:

```bash
port='8080'

if [[ $port =~ ^[0-9]+$ ]] && (( 10#$port >= 1 && 10#$port <= 65535 )); then
    printf 'Valid port\n'
fi
```

`10#` tells Bash to interpret those digits in base 10, avoiding the pitfall where numbers starting with `0` are treated as octal in shell arithmetic.

**Limitation of the example:** excessively long integers can exceed arithmetic/runtime bounds, causing overflow or errors. In real systems, limit **input string length**, define numeric types, and use a proper parser when handling untrusted data at scale.

## 20. In `if` and `while`, a False Condition Is Not a Script Error

POSIX shell:

```sh
count=0

while [ "$count" -lt 3 ]; do
    printf 'count=%s\n' "$count"
    count=$((count + 1))
done
```

Output:

```text
count=0
count=1
count=2
```

When `count` reaches 3, `[ "$count" -lt 3 ]` returns a **non-zero** status and the loop terminates. That is normal behavior.

In Bash:

```bash
count=0

while (( count < 3 )); do
    printf 'count=%s\n' "$count"
    ((count += 1))
done
```

Both loops produce equivalent results for a simple counter; the first uses portable syntax, while the second uses Bash syntax.

With `set -e`, the shell has exceptions for `if`/`while` conditions, so a test returning false **does not terminate the script merely because it is used as a condition**. However, a syntactically invalid test command or an error inside the loop body still requires proper handling; do not use `set -e` as a substitute for explicit error checking.

## 21. The String `false` Is Not a Failure Status

In `test`/`[`, a **non-empty** string standing alone is normally treated as true:

```sh
value='false'

if [ "$value" ]; then
    printf 'A non-empty string is still true\n'
fi
```

Output:

```text
A non-empty string is still true
```

This differs from executing the `false` **command**:

```sh
if false; then
    printf 'Do not print this line\n'
else
    printf 'The false command returned failure status\n'
fi
```

Similarly, `printf '%s\n' false` usually returns status `0` when printing succeeds, even though stdout is the text `false`. **The `if` statement checks exit status**, not "true/false" keywords in the output.

If a configuration contains a Boolean in text form, define an explicit conversion:

```sh
enabled='false'

case "$enabled" in
    true|yes|1) printf 'Enabled\n' ;;
    false|no|0) printf 'Disabled\n' ;;
    *) printf 'Invalid value\n' >&2; exit 2 ;;
esac
```

Do not use `if [ "$enabled" ]; then` to interpret the string `false` as Boolean false.

## 22. Distinguishing a False Condition from a `test` Syntax Error

In many implementations, `test` or `[` returns `0` for a true condition, `1` for a false condition, and another value (often `2`) for syntax/argument errors. The exact error code can vary by shell; do not assume all non-zero statuses have the same meaning.

With a valid comparison:

```sh
value='abc'

if [ "$value" = 'xyz' ]; then
    printf 'Strings match\n'
else
    printf 'Strings differ\n'
fi
```

The `else` branch here is normal behavior. Conversely, the check:

```sh
# Can cause an error because abc is not an integer:
# [ "$value" -gt 10 ]
```

should not be interpreted as "abc is less than or equal to 10".

When diagnosing exit codes in an environment without `errexit` enabled:

```sh
test "$value" = 'xyz'
status=$?

case "$status" in
    0) printf 'True\n' ;;
    1) printf 'False\n' ;;
    *) printf 'Check error, code %s\n' "$status" >&2 ;;
esac
```

If `set -e` is enabled, a standalone `test` returning false can cause the script to exit before you capture `$?`. In that case, place the test inside `if`/`else` or an explicit error-handling construct instead of relying on the standalone snippet above.

## 23. `A && B || C` Is Not Always `if/else`

For simple actions, writing:

```sh
[ -f "$file" ] && printf 'File exists\n'
```

can be concise. However, `A && B || C` **is not a ternary conditional operator** in all cases: when `A` is true but `B` fails, `C` still runs.

```sh
true && false || printf 'Final branch still runs\n'
```

Output:

```text
Final branch still runs
```

If two branches must be mutually exclusive, use an explicit `if/else`:

```sh
if [ -f "$file" ]; then
    printf 'File exists: %s\n' "$file"
else
    printf 'No regular file at this path\n'
fi
```

Separating branches also helps check and report errors from **the action after the test**, rather than compressing everything into a hard-to-read expression.

## 24. A Condition Can Be an External Command with an Exit Code Contract

Not only `test` can be used inside `if`:

```sh
if command -v git >/dev/null 2>&1; then
    printf 'Shell can resolve git command name\n'
else
    printf 'git not found\n' >&2
fi
```

`command -v` tells you how the shell resolves a command name (builtin, function, or executable); it **does not certify** its origin or version.

`grep` example:

```sh
if grep -q 'ERROR' './app.log'; then
    printf 'Matching line found\n'
else
    printf 'No match or grep errored\n'
fi
```

Many versions of `grep` return `0` on match, `1` on no match, and `2` on error; if an application needs to distinguish "not found" from "read error", **handle exit codes per the tool's documentation** instead of lumping them into one branch.

Do not mechanically replace this with `if [ "$(grep ...)" ]; then`. That approach captures stdout and tests string length, **losing exit status semantics** and potentially altering trailing newlines due to command substitution.

## 25. Proper Quoting Alone Does Not Guarantee File Operations Will Succeed

A filename containing spaces should be quoted:

```sh
file='./Báo cáo cuối kỳ.txt'

if [ -f "$file" ]; then
    printf 'Regular file existed at check time\n'
fi
```

Yet the `-f` condition does not guarantee you can read or delete the file **afterward**. Between check and operation, the file might be altered; permissions, mounts, symlinks, and parent directories can also affect the result.

In Bash, an example of calling a utility:

```bash
file='./-draft.txt'

if [[ -f $file ]]; then
    cat -- "$file"
fi
```

Here `cat` receives a quoted path argument. `--` is the end-of-options convention supported by many utilities; if another application does not support it, check its documentation and use an appropriate path form.

**Two layers to control:** does the shell preserve a single argument, and does the external program treat that argument as a path rather than an option? You cannot use `test` in place of checking the actual result of `cat`, `cp`, or `rm`.

## 26. PowerShell Uses `if (...)` and Its Own Operators

PowerShell does not use the POSIX `[ ... ]` utility as conditional check syntax. Instead:

```powershell
$name = 'Linh'
$count = 3

if ($name -eq 'Linh' -and $count -gt 0) {
    Write-Output 'Condition is true'
}
```

Comparison table:

| Purpose | POSIX shell/Bash | PowerShell |
| --- | --- | --- |
| String equality | `[ "$name" = 'Linh' ]` | `$name -eq 'Linh'` |
| Integer greater than 0 | `[ "$count" -gt 0 ]` | `$count -gt 0` |
| Path exists | `[ -e "$path" ]` | `Test-Path -LiteralPath $path` |
| Is a file | `[ -f "$path" ]` | `Test-Path -LiteralPath $path -PathType Leaf` |
| Wildcard suffix match | Bash `[[ $name == *.txt ]]` | `$name -like '*.txt'` |
| Regex match | Bash `[[ $name =~ $regex ]]` | `$name -match $regex` |
| Combine AND/OR | `&&`, `||`, or Bash `[[ ... ]]` | `-and`, `-or` |
| Negation | `! command` or `[ ! ... ]` | `-not expression` |

PowerShell has data type syntax `[string]` and array indexing `$arr[0]`; these are **not the `[ ... ]` command** of POSIX shell. `[[ ... ]]` is also not standard conditional syntax in PowerShell.

For filenames containing square brackets:

```powershell
$path = '.\Báo cáo [cuối kỳ].txt'

if (Test-Path -LiteralPath $path -PathType Leaf) {
    Write-Output 'File exists at literal path'
}
```

`-LiteralPath` prevents interpreting `[`/`]` as wildcards, unlike the `-Path` parameter of cmdlets that support wildcards.

## 27. PowerShell Matching Has Different Rules from Bash

In PowerShell:

```powershell
$name = 'REPORT.TXT'

$name -like '*.txt'        # PowerShell wildcard
$name -match '[.]txt$'     # .NET regex
$name -eq 'report.txt'     # Equality comparison
$name -ceq 'report.txt'    # Case-sensitive equality comparison
```

By default, common PowerShell string comparison operators such as `-eq`, `-like`, and `-match` are typically **case-insensitive**; variants prefixed with `-c` enforce case sensitivity when supported (`-ceq`, `-clike`, `-cmatch`).

In Bash/POSIX shell, string comparison `[ "$a" = "$b" ]` is normally case-sensitive. Bash pattern matching also has options such as `nocasematch` that affect matching when enabled; do not assume every Bash session has identical settings.

PowerShell's `$false` is Boolean false, different from the string `'false'`. Also pay attention to PowerShell truthy/falsy rules and .NET type comparisons. When writing cross-platform scripts, normalize inputs instead of copying comparisons based on superficial character shapes.

## 28. The Shebang Determines Syntax Scope When Running on Unix

If a script declares:

```sh
#!/bin/sh
```

then the code should conform to **POSIX shell** if you want it to run across many systems. The construct:

```bash
if [[ $name == *.txt ]]; then
    printf 'Name is .txt\n'
fi
```

is not portable to `sh`. There are two choices:

**Require Bash explicitly:**

```bash
#!/usr/bin/env bash

name='report.txt'
if [[ $name == *.txt ]]; then
    printf 'Name is .txt\n'
fi
```

**Stay POSIX `sh` using `case`:**

```sh
#!/bin/sh

name='report.txt'
case "$name" in
    *.txt) printf 'Name is .txt\n' ;;
esac
```

The shebang only plays its role in selecting the interpreter when the script is invoked via a mechanism that honors it. **`sh ./script.sh` still uses `sh` to parse the code**, even if the script has a Bash shebang. In IDEs/CI, verify which shell the runner uses and the actual invocation command.

Shells such as zsh/ksh may support `[[ ... ]]`, but do not use that support to conclude the code is POSIX portable. Options of `test` or external utilities can also vary on specific platforms.

## 29. Workflow for Debugging Failing Conditions

When results do not match expectations, check in order:

1. **Interpreter:** Bash, Dash, POSIX `sh`, zsh, or PowerShell? Is the shebang actually honored?
2. **Syntax:** Does `[` have spaces on both sides? Is there a closing `]` argument? Is `[[` being used inside `sh`?
3. **Variable values:** empty, unassigned, containing spaces, newlines, or `*` characters?
4. **Quoting:** how many actual arguments do `test`/`[` receive after word splitting and pathname expansion?
5. **Comparison type:** `=` for strings, `-eq` for numbers, glob `*.txt`, or regex `=~`?
6. **Logical combination:** are there ambiguous `-a`/`-o` operators or an `A && B || C` pattern prone to running an unintended branch?
7. **Files and CWD:** relative to which directory is the path being checked; are symlinks or permissions causing differences?
8. **Exit status:** normal false, data-type error, or external utility error?
9. **Loops:** right iteration count, yet Bash variables trapped in a pipeline subshell?
10. **Target environment:** do CI, IDE, WSL/container have the same interpreter, locale, `PATH`, and environment variables as your terminal?

In Bash, you can use `printf '%q\n' "$value"` to inspect the representation of a value containing special characters. `%q` is a Bash `printf` format extension, not a universal POSIX format specifier.

**Security note:** `set -x` can print all argument values and expanded variables to stderr/logs, including tokens and passwords. Only use tracing on test data or in controlled environments.

## 30. Practical Scenario: Filtering CSV Files Without Confusing Patterns with Real Files

**Requirement:** process a `.csv` file only when the exact number of arguments is passed, it has the `.csv` suffix, and it points to a regular file.

**Bash approach:**

```bash
#!/usr/bin/env bash

if (( $# != 1 )); then
    printf 'Usage: %s FILE.csv\n' "$0" >&2
    exit 2
fi

file=$1

if [[ $file != *.csv ]]; then
    printf 'ERROR: .csv suffix required\n' >&2
    exit 2
fi

if [[ ! -f $file ]]; then
    printf 'ERROR: no regular file: %s\n' "$file" >&2
    exit 1
fi

printf 'Ready to process: <%s>\n' "$file"
```

Key points:

- `(( $# != 1 ))` is a Bash arithmetic expression checking the **argument count**.
- `[[ $file != *.csv ]]` matches the **suffix pattern**, independent of whether a glob finds files in the CWD.
- `[[ ! -f $file ]]` checks whether the path points to a regular file at that moment.
- `"$file"` in `printf` preserves the string intact, especially when spaces are present.

**Corresponding POSIX `sh` approach:**

```sh
#!/bin/sh

if [ "$#" -ne 1 ]; then
    printf 'Usage: %s FILE.csv\n' "$0" >&2
    exit 2
fi

file=$1

case "$file" in
    *.csv) ;;
    *) printf 'ERROR: .csv suffix required\n' >&2; exit 2 ;;
esac

if [ ! -f "$file" ]; then
    printf 'ERROR: no regular file\n' >&2
    exit 1
fi

printf 'Ready to process: <%s>\n' "$file"
```

Both scripts demonstrate **input checking**; they do not read CSV contents or guarantee file safety. In real processing, use a proper CSV parser, verify permissions/encoding, and catch errors when opening the file rather than trusting `-f` alone.

## 31. Testing Edge-Case Inputs That Commonly Cause Bugs

A condition that works on "clean" input does not prove it handles edge cases. When testing, include at least these categories:

| Data group | Example | Bug easily exposed |
| --- | --- | --- |
| Empty string | `''` | Confusing "empty" with "no argument passed" |
| Whitespace | `'Báo cáo cuối kỳ.txt'` | Unquoted variable inside `[ ... ]` |
| Literal asterisk | `'*.txt'` | Unintended pattern/globbing |
| Name starting with `-` | `'-draft.txt'` | External program interprets name as an option |
| Boolean-looking value | `'false'` | `[ "$value" ]` is still true |
| Numbers written as strings | `'09'`, `'abc'`, `''` | Mixing string and arithmetic comparisons |
| Broken symlink | `broken-link` | `-L` and `-e` return different results |
| File lacking trailing LF | `last-line` | `read` loop may skip the last line |
| Script run by another shell | `sh script.sh` instead of `bash script.sh` | Non-portable `[[`, arrays, and `((...))` |

In Bash, you can write a small test to observe different conditions:

```bash
value='*.txt'

if [ "$value" = '*.txt' ]; then
    printf 'POSIX test: identical string\n'
fi

if [[ $value == *.txt ]]; then
    printf 'Bash: value matches glob\n'
fi

if [[ $value == '*.txt' ]]; then
    printf 'Bash: identical literal string\n'
fi
```

Here all three conditions can evaluate to true, **but for two different reasons**: the first and third checks test character-by-character equality, whereas the second is pattern matching. Changing `value='report.txt'` highlights the difference.

Before running scripts that write or delete files, test **with diagnostic output or sample data only**. Do not interpolate user-provided filenames into a command string passed to `eval`/`Invoke-Expression`.

## 32. Practice Exercises

**Exercise 1 — Status instead of stdout.** Run `if true; then ...; fi` and `if false; then ...; else ...; fi`. Explain why the condition does not need to print the word `true`/`false`.

**Exercise 2 — `test` and `[`.** Write two conditions checking `name='Linh'`, one using `test "$name" = Linh` and one using `[ "$name" = Linh ]`. Point out the role of `]`.

**Exercise 3 — Whitespace.** With `file='Báo cáo cuối kỳ.txt'`, compare `[ -n "$file" ]` and `[ -n $file ]`. Predict the actual argument count before testing in Bash.

**Exercise 4 — Empty variables.** Write conditions distinguishing no argument passed, one empty argument `""`, and a normal name. Use `$#` and `-z`.

**Exercise 5 — String `false`.** Explain why `[ 'false' ]` returns true under the non-empty string check. Write a `case` handling `true`/`false` with proper configuration Boolean semantics.

**Exercise 6 — Strings and numbers.** Compare the purpose of `[ "$a" = "$b" ]`, `[ "$a" -eq "$b" ]`, and Bash `(( a == b ))`. Which inputs must be validated first?

**Exercise 7 — File checks.** With a regular file, a directory, and a test symlink, predict the results of `-e`, `-f`, `-d`, and `-L`. Then test the symlink after deleting its target.

**Exercise 8 — Pattern rules.** With `value='report.txt'`, compare Bash `[[ $value == *.txt ]]` and `[[ $value == '*.txt' ]]`. Explain the effect of quoting on the right-hand side.

**Exercise 9 — POSIX `case`.** Replace a Bash condition `[[ $file == *.csv ]]` with a `case` runnable under `/bin/sh`. Do not use a glob to list files in a directory.

**Exercise 10 — Regex.** Use `[[ $value =~ ^[0-9]+$ ]]` to validate digit strings in Bash. Try `'008'`, `'abc'`, and an empty string. Why cannot the `=~` operator be used in POSIX `test`?

**Exercise 11 — AND/OR logic.** Write a condition requiring a non-empty name **and** an existing regular file using two `[ ... ]` commands joined by `&&`. Why should you not cram everything into `[ ... -a ... ]`?

**Exercise 12 — Ternary pitfall.** Run `true && false || printf 'fallback\n'` and explain why `fallback` appears. Rewrite it with `if/else` so the two branches do not bleed into each other.

**Exercise 13 — Loops.** Create a POSIX loop `while [ "$i" -lt 3 ]` with `i=$((i+1))` and a Bash loop `while (( i < 3 ))`. Compare portability and the exit status on termination.

**Exercise 14 — `set -e` and arithmetic.** In a test Bash script, explain why `((count++))` with `count=0` can cause `set -e` to exit the script. Propose `((count += 1))` and state its limitation when an expression evaluates to 0.

**Exercise 15 — Checking an external command.** Use `command -v git` inside `if`. Explain the difference between "a name `git` exists as resolved by the shell" and "using the exact trusted `git` version".

**Exercise 16 — Invalid port.** Write a condition rejecting `port=''`, `port='abc'`, `port='99999'`, while accepting `port='8080'`. Validate format before range comparison.

**Exercise 17 — PowerShell.** Write an expression equivalent to Bash `[[ $name == *.txt && -f $path ]]` in PowerShell, using `-like`, `-and`, and `Test-Path -LiteralPath ... -PathType Leaf`.

**Exercise 18 — Shell compatibility.** A script specifies `#!/bin/sh` yet uses `[[ ... ]]` and `(( ... ))`. Propose two options: change the runtime contract to Bash, or rewrite using `[ ... ]`, `case`, and `$(( ... ))`.

**Exercise 19 — Security.** A path contains spaces, a leading `-`, and `[`/`]` characters. Choose how to check it and how to pass the path intact to an external application. Why does `test -f` not guarantee a write/delete operation will succeed?

**Exercise 20 — Combined scenario.** Complete both scripts from Section 30: accept exactly one CSV file, print errors to stderr, return exit code `2` for invalid arguments, `1` if the file does not exist, and `0` when checks succeed. Test with filenames containing spaces on both Bash and POSIX `sh`.

## 33. Key Takeaways

- **`if` and `while` check command exit status**, not the text `true`/`false` on stdout.
- **`test ...` and `[ ... ]` belong to POSIX shell**; inside `[ ... ]`, `]` is a separate closing argument, requiring proper spaces.
- **`[[ ... ]]` is a construct of Bash and a few other shells**, not portable POSIX `sh` syntax usable everywhere.
- **Quote variables in `test`/`[`**, especially paths with spaces, empty variables, and wildcard characters.
- **`=` compares strings, `-eq` compares numbers**; validate data format before performing arithmetic.
- **Bash `[[ $x == pattern ]]` uses globs** on an unquoted right-hand side; **`[[ $x == "$y" ]]` compares literally** against the string in variable `y`.
- **`=~` in Bash uses extended regex**, distinct from globs. POSIX `sh` can use `case` for portable pattern matching.
- **Use `&&`/`||` between `[ ... ]` commands**, avoiding ambiguous `-a`/`-o` inside one long expression.
- **`(( expression ))` is a Bash arithmetic command**, whereas `$(( expression ))` is arithmetic expansion supported in POSIX shell.
- **File checks only describe state at check time**; actual read/write/delete operations can still fail.
- **PowerShell uses `if (...)`, `-eq`, `-like`, `-match`, `Test-Path`, and `-and`/`-or`**; do not copy Bash syntax directly.
- **Test on the target interpreter and environment**, especially when scripts move between Bash, `/bin/sh`, PowerShell, IDEs, CI, and containers.

Understanding the distinction between **the `test` command, `[ ... ]` syntax, and Bash's `[[ ... ]]` extension** enables you to write conditions with exact semantics, preserve argument integrity, reduce unpredictable errors when switching shells, and build safe, verifiable command-line scripts.
