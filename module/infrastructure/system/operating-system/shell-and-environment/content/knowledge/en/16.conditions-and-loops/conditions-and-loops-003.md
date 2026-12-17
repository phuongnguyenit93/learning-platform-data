# Comparing Strings, Numbers, and File Attributes

> **Chapter:** Conditions and Loops  
> **Scope:** Writing shell conditions to distinguish two strings, compare numeric values, and inspect path attributes before performing an operation. This lesson progresses from POSIX sh to Bash and PowerShell, emphasizing quoting, data types, locales, symbolic links, permissions, and pitfalls that make a condition look right while yielding wrong results.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Use `test` / `[ ... ]` properly in POSIX sh and understand why spaces around square brackets are mandatory.
2. Distinguish **string comparison** using `=`, `!=`, `-z`, `-n` from **integer comparison** using `-eq`, `-ne`, `-lt`, `-le`, `-gt`, `-ge`.
3. Know when to use Bash's `[[ ... ]]` for lexicographical string comparison, patterns, or regular expressions; do not confuse Bash syntax with POSIX `/bin/sh`.
4. Validate numeric values before feeding them into comparisons or calculations; understand integer limits and the difference between numeric strings and floating-point numbers.
5. Check files, directories, read/write/execute permissions, size, and symbolic links using file test operators.
6. Understand the difference between **path exists**, **target object exists**, **object is a symlink**, and **the process can actually perform the operation**.
7. Write `if` branches, `case` blocks, and `while` loops based on properly quoted conditions and explicit error handling.
8. Compare with PowerShell: `-eq` is case-insensitive by default, `-ceq` is case-sensitive, numeric type casting, and `Test-Path`.
9. Avoid common bugs: empty variables breaking expressions, unintended glob expansion, comparing numbers as strings, ambiguous `-a/-o`, broken symlinks, and TOCTOU permission checks.

**Prerequisites:** Familiarity with shell variables, quoting, paths, exit codes, `if`, and basic loops. Examples use dummy data; no administrative privileges are needed, no personal data is read, and no system files are modified.

## 2. A Condition Is a Command Returning a Status

In POSIX sh/Bash, conditional expressions are typically placed in a test command:

~~~sh
if [ "$mode" = "safe" ]; then
    printf '%s\n' 'continue'
else
    printf '%s\n' 'choose another path'
fi
~~~

`[ ... ]` is actually a form of the `test` command with the closing square bracket as a separate argument. The command returns an exit status:

- `0`: the condition is true.
- Non-zero: the condition is false or a check error occurred.

Therefore, `if` does not evaluate "true/false" strings by reading text; it checks the **status of the command** following `if`.

### 2.1. Spaces Around `[ ... ]` Are Mandatory Syntax

~~~sh
value='ready'

if [ "$value" = "ready" ]; then
    printf '%s\n' 'matched'
fi
~~~

The following parts are separate arguments:

1. `[`: the `test` command/builtin name.
2. `"$value"`: the value to check.
3. `=`: the string comparison operator.
4. `"ready"`: the expected value.
5. `]`: the syntax-closing argument.

Writing `["$value" = "ready"]` does not create the same construct; the shell looks for a command whose name starts with a bracket. Always keep spaces after `[` and before `]`.

### 2.2. POSIX `test` and Bash `[[ ... ]]` Are Not the Same

| Syntax | Scope | Characteristics |
|---|---|---|
| `test EXPRESSION` | POSIX sh | Standard test command, without square brackets. |
| `[ EXPRESSION ]` | POSIX sh | Familiar form of `test`; `]` is a separate argument. |
| `[[ EXPRESSION ]]` | Bash and some other shells | Shell-specific conditional construct, not POSIX sh. |

If a script has a `#!/bin/sh` shebang, use POSIX syntax such as `[ ... ]`. On some systems, `/bin/sh` is `dash` or another shell that does not support `[[ ... ]]`.

### 2.3. No Need to Write `true` or `false` as Strings

~~~sh
if true; then
    printf '%s\n' 'the command succeeded'
fi

if false; then
    printf '%s\n' 'not reached'
else
    printf '%s\n' 'the command returned nonzero'
fi
~~~

The two commands `true` and `false` demonstrate status. In real scripts, the condition is usually a variable check, file check, or program exit status.

### 2.4. The `if / elif / else` Structure

~~~sh
if [ "$mode" = "check" ]; then
    printf '%s\n' 'run validation'
elif [ "$mode" = "report" ]; then
    printf '%s\n' 'generate report'
else
    printf '%s\n' 'unsupported mode' >&2
    exit 2
fi
~~~

Branches are checked in order. When one condition is true, the corresponding branch executes and the remaining branches are skipped. `mode` is quoted so that empty strings, spaces, or wildcard characters do not break the command structure.

## 3. String Comparison in POSIX sh

Strings are text data. When comparing, determine whether you are checking for **equality**, **inequality**, **emptiness**, or **lexicographical order**.

### 3.1. Equality and Inequality

~~~sh
left='production'
right='production'

if [ "$left" = "$right" ]; then
    printf '%s\n' 'same value'
fi

if [ "$left" != 'development' ]; then
    printf '%s\n' 'not development'
fi
~~~

Output:

~~~text
same value
not development
~~~

In POSIX `test`:

- `=`: two strings are equal.
- `!=`: two strings are different.

Using `=` is the portable choice. Some shells also accept `==`, but there is no need to rely on this extension when writing POSIX scripts.

### 3.2. Empty and Non-Empty Strings

~~~sh
value=''

if [ -z "$value" ]; then
    printf '%s\n' 'value is empty'
fi

if [ -n "$value" ]; then
    printf '%s\n' 'value is nonempty'
else
    printf '%s\n' 'value is not set to a nonempty string'
fi
~~~

Output:

~~~text
value is empty
value is not set to a nonempty string
~~~

| Operator | True when |
|---|---|
| `-z STRING` | String length is 0. |
| `-n STRING` | String length is greater than 0. |

**Unset variables and empty variables** may be two distinct business states, yet under ordinary expansion both yield an empty string. If you must distinguish them, apply an unset-variable check policy compatible with your shell, or use explicit initialization/defaults.

### 3.3. Always Quote Variables Inside `[ ... ]`

~~~sh
value='two words'
expected='two words'

if [ "$value" = "$expected" ]; then
    printf '%s\n' 'exact match'
fi
~~~

If quotes are omitted:

~~~sh
# Do not use:
# [ $value = $expected ]
~~~

the shell can split `two words` into two arguments. If a variable contains `*` or `?`, pathname expansion can replace them with matching filenames in the current directory. If a variable is empty, the argument structure of `[ ... ]` can become incomplete and cause a syntax error.

**Practical rule:** In POSIX sh, quote both sides of a string comparison: `[ "$actual" = "$expected" ]`. For path variables, quote as well: `[ -f "$path" ]`.

### 3.4. Do Not Use `=` to Check Alphabetical Order

Standard POSIX `test` provides string equality/inequality, but does not offer a portable operator for lexicographical ordering like `<` / `>`. Writing:

~~~sh
# Not portable, and > can be interpreted by the shell as redirection:
# [ "$a" > "$b" ]
~~~

If you are using Bash, you can use `[[ $a < $b ]]` as in Section 4. For POSIX scripts, use an appropriate string-processing/sorting tool or define the comparison at the application layer; do not place `<` / `>` inside `[ ... ]` as if it were a standard operator.

### 3.5. Exact Comparison Differs from Substring Search

~~~sh
value='release-candidate'

if [ "$value" = 'release' ]; then
    printf '%s\n' 'exact release'
else
    printf '%s\n' 'not an exact match'
fi
~~~

The output is `not an exact match`. The `=` operator compares **the entire string**; it does not check whether a substring appears inside it.

If you need to recognize prefixes/suffixes or complex patterns, you can use `case` in POSIX shell:

~~~sh
case $value in
    release-*)
        printf '%s\n' 'release family'
        ;;
    hotfix-*)
        printf '%s\n' 'hotfix family'
        ;;
    *)
        printf '%s\n' 'other value'
        ;;
esac
~~~

In `case`, patterns use wildcards according to shell pattern-matching rules. The value is written unquoted in the word position after `case`; the shell does not perform word splitting or pathname expansion on this word the way it does for ordinary command arguments.

## 4. Bash `[[ ... ]]`: String, Pattern, and Regex Comparisons

`[[ ... ]]` is a Bash compound command. It reduces many bugs from word splitting and pathname expansion compared to `[ ... ]`, but it is **not POSIX syntax**.

### 4.1. Literal String Comparison

~~~bash
actual='two words'
expected='two words'

if [[ $actual == "$expected" ]]; then
    printf '%s\n' 'exact match'
fi
~~~

Inside `[[ ... ]]`, variables do not undergo ordinary word splitting or pathname expansion, yet **the right-hand side of `==` can be interpreted as a pattern** if unquoted. Quote `"$expected"` when you want an exact literal comparison.

### 4.2. Lexicographical Comparison

~~~bash
a='apple'
b='pear'

if [[ $a < $b ]]; then
    printf '%s comes before %s\n' "$a" "$b"
fi
~~~

`<` and `>` inside `[[ ... ]]` compare strings according to the current locale's collation order. Thus results for accented letters or Unicode characters can vary by environment. If the goal is deterministic byte order for machine data, set the process locale intentionally; if the goal is linguistic order, choose the appropriate locale.

### 4.3. Pattern Matching

~~~bash
branch='feature/login'

if [[ $branch == feature/* ]]; then
    printf '%s\n' 'feature branch'
fi
~~~

The right-hand side `feature/*` is a shell pattern; `*` matches any string, including empty. If you write `[[ $branch == "$pattern" ]]`, the pattern is quoted and treated as a literal string.

### 4.4. Regex with `=~`

~~~bash
version='v12'

if [[ $version =~ ^v[0-9]+$ ]]; then
    printf '%s\n' 'version syntax is valid'
else
    printf '%s\n' 'invalid version syntax'
fi
~~~

`=~` is a Bash feature; the right-hand side is an Extended Regular Expression (ERE). In Bash, do not quote the entire regex if you want special characters such as `+`, `^`, and `$` to retain their regex meaning. Regex only checks **shape**; it does not prove that a version exists or is compatible with the application.

### 4.5. Do Not Confuse `[[ ... ]]` with `[ ... ]`

| Intent | POSIX sh | Bash |
|---|---|---|
| Strings equal | `[ "$a" = "$b" ]` | `[[ $a == "$b" ]]` |
| Strings different | `[ "$a" != "$b" ]` | `[[ $a != "$b" ]]` |
| Empty string | `[ -z "$a" ]` | `[[ -z $a ]]` |
| Integer less than | `[ "$a" -lt "$b" ]` | `(( a < b ))` after validation |
| Pattern | `case $a in pattern) ...;; esac` | `[[ $a == pattern ]]` |
| Regex | Use an appropriate tool like `grep` / `awk` | `[[ $a =~ regex ]]` |
| String order | No portable operator in `test` | `[[ $a < $b ]]` per locale |

If a script might run on `dash`, BusyBox `ash`, or another POSIX shell, do not let a `[[ ... ]]` line slip into `#!/bin/sh` source code.

## 5. Integer Comparison in POSIX sh

To compare **integers**, use the arithmetic operators of `test`:

| Operator | Meaning |
|---|---|
| `-eq` | Equal to. |
| `-ne` | Not equal to. |
| `-lt` | Less than. |
| `-le` | Less than or equal to. |
| `-gt` | Greater than. |
| `-ge` | Greater than or equal to. |

### 5.1. Number Comparison Example

~~~sh
current=8
minimum=5

if [ "$current" -ge "$minimum" ]; then
    printf '%s\n' 'threshold reached'
fi
~~~

Output:

~~~text
threshold reached
~~~

Do not use `=` to compare numbers. For the strings `"10"` and `"2"`, equality/inequality only inspects text, whereas `-lt` evaluates integer values.

### 5.2. Numbers Must Be Validated Before Comparing

`[ "$value" -gt 5 ]` assumes `value` is a valid integer. If the user passes `five`, an empty string, or other data, `test` may report an operand error. Validate syntax first:

~~~sh
value='12'

case $value in
    ''|*[!0-9]*)
        printf '%s\n' 'ERROR: expected a non-negative integer' >&2
        exit 2
        ;;
esac

if [ "$value" -gt 5 ]; then
    printf '%s\n' 'value is above five'
fi
~~~

This pattern accepts **non-negative integers consisting solely of ASCII digits**. It intentionally rejects plus signs, minus signs, decimal points, whitespace, and scientific notation. If business logic allows negative numbers, define and validate the negative form separately.

### 5.3. Why Pre-Validation Prevents Errors

~~~sh
value='not-a-number'

case $value in
    ''|*[!0-9]*)
        printf '%s\n' 'invalid numeric input'
        ;;
    *)
        if [ "$value" -gt 5 ]; then
            printf '%s\n' 'greater than five'
        fi
        ;;
esac
~~~

Here the numeric comparison runs only in the branch that already confirmed the string is a non-negative integer. This check is **syntax validation**; you may still need range bounds such as `0..100000` before performing calculations or using it as an iteration count.

### 5.4. Comparing Numeric Strings Is Not Like Comparing Numbers

~~~sh
a='10'
b='2'

if [ "$a" = "$b" ]; then
    printf '%s\n' 'same text'
else
    printf '%s\n' 'different text'
fi

if [ "$a" -lt "$b" ]; then
    printf '%s\n' 'a is numerically smaller'
else
    printf '%s\n' 'a is not numerically smaller'
fi
~~~

Output:

~~~text
different text
a is not numerically smaller
~~~

Textually `"10" = "2"` is false (different text); numerically `10 -lt 2` is also false. Under default string sorting, `10` may precede `2`, but that is a string-sorting rule, not a mathematical conclusion.

### 5.5. Do Not Assume Integers Have Infinite Range

The integer limits supported by shells and utilities depend on the platform/implementation. An excessively large value can cause errors or unexpected results. If data can exceed the shell's integer range, use a tool with a defined numeric type and representation range (such as `awk`, a programming language, or an arbitrary-precision math library), while validating input.

### 5.6. Floating-Point and Decimal Numbers Do Not Belong in `test -lt`

`test` operators like `-lt`, `-ge`, etc. are for **integers**, not general floating-point comparison. Do not write:

~~~sh
# Not a portable way to compare floating-point numbers:
# [ "$temperature" -lt "20.5" ]
~~~

If you need to compare decimal numbers, choose a suitable floating-point tool and specify the decimal separator/locale and precision. For example, with `awk` on validated input:

~~~sh
temperature='19.75'
LC_ALL=C awk -v value="$temperature" 'BEGIN {
    if (value + 0 < 20.5) print "below threshold"
    else print "at or above threshold"
}'
~~~

Output:

~~~text
below threshold
~~~

The `awk` pattern above only illustrates comparison after the **input has already been validated** as a dot-separated decimal number. `awk` uses floating-point numbers and does not replace exact decimal arithmetic for currency.

## 6. Arithmetic Operations in Bash and POSIX sh

### 6.1. Arithmetic Expansion Produces a Value

~~~sh
count=4
next=$((count + 1))
printf 'next=%s\n' "$next"
~~~

Output:

~~~text
next=5
~~~

`$((...))` is arithmetic expansion; the result expands to a string for assignment or passing as an argument. POSIX sh supports this form, whereas the standalone `(( expression ))` command syntax is a Bash/Ksh feature and should not be used in POSIX scripts.

### 6.2. Bash Arithmetic Command

~~~bash
count=4
if (( count >= 4 )); then
    printf '%s\n' 'enough'
fi
~~~

`(( ... ))` in Bash evaluates an arithmetic operation and returns status according to the expression result: a non-zero value is true/status `0`; a value of 0 is false/non-zero status. This differs from reading the exit status of a normal program.

### 6.3. Be Careful with Leading Zeros in Bash

Bash arithmetic can interpret numbers with a leading `0` as octal. For example, a value like `08` is not a valid octal number. If input is a decimal string from a user:

1. Validate digits only first.
2. Check range/length before performing arithmetic.
3. If you need to force base 10 in Bash, use explicit base syntax such as `10#08` after validation.

Do not feed arbitrary data into an arithmetic context; it is shell arithmetic syntax, not a safe parser for arbitrary strings.

### 6.4. Distinguish Numeric Expressions from Command Status

~~~bash
count=0

if (( count )); then
    printf '%s\n' 'nonzero'
else
    printf '%s\n' 'zero'
fi
~~~

Output:

~~~text
zero
~~~

In `(( count ))`, the number 0 is a false condition. Yet when calling the `false` command, status `1` indicates failure per command convention. Do not confuse numeric values inside arithmetic with process exit codes.

## 7. Checking File Attributes in POSIX sh

The shell has **file test operators** to check object type, access permissions, and certain path attributes. The result is the true/false status of the check.

### 7.1. Common Checks

| Expression | True when |
|---|---|
| `[ -e "$path" ]` | Path exists and resolves to an object. |
| `[ -f "$path" ]` | Path resolves to a regular file. |
| `[ -d "$path" ]` | Path resolves to a directory. |
| `[ -L "$path" ]` | Path is a symbolic link. |
| `[ -r "$path" ]` | Current process can read per system permission check. |
| `[ -w "$path" ]` | Current process can write per system permission check. |
| `[ -x "$path" ]` | Current process can execute file or search/traverse directory per context. |
| `[ -s "$path" ]` | Object is a file with size greater than 0. |
| `[ -p "$path" ]` | Path is a FIFO/named pipe. |

`-e`, `-f`, and `-d` are common checks, yet they do not mean the same thing: an existing directory typically makes `-e` and `-d` true, while `-f` is false.

### 7.2. Example Checking an Input File

~~~sh
path='./sales.psv'

if [ -f "$path" ] && [ -r "$path" ]; then
    printf '%s\n' 'regular input file is readable'
else
    printf '%s\n' 'input is missing, not regular, or not readable' >&2
fi
~~~

The condition above requires **both checks** to succeed. The `&&` operator sits **between two separate test commands**, which is clearer than stuffing `-a` into one complex `[ ... ]` expression.

### 7.3. Distinguishing Files, Directories, and Symlinks

~~~sh
path='./input'

if [ -L "$path" ]; then
    printf '%s\n' 'path itself is a symbolic link'
elif [ -d "$path" ]; then
    printf '%s\n' 'path resolves to a directory'
elif [ -f "$path" ]; then
    printf '%s\n' 'path resolves to a regular file'
elif [ -e "$path" ]; then
    printf '%s\n' 'path exists but is another object type'
else
    printf '%s\n' 'path does not resolve to an existing object'
fi
~~~

The branch order is intentional: symlinks are checked first because `-f` and `-d` can **follow symlinks to their target**. A symlink pointing to a regular file can make `-f` true; a symlink pointing to a directory can make `-d` true.

### 7.4. Broken Symlinks (*Dangling Symbolic Links*)

A symbolic link can exist as an object while pointing to a nonexistent target:

~~~text
./shortcut  ----symbolic link---->  ./missing-target
     |                                      |
     | exists                               | does not exist
     v                                      v
   -L true                                -e false
~~~

Therefore:

- `[ -L "$path" ]` can be true.
- `[ -e "$path" ]` can be false because the target does not exist.
- `[ -f "$path" ]` is also false because it cannot resolve to a regular file.

If business logic needs to know whether the **symlink path exists** or **its target exists**, you must pick the corresponding check.

### 7.5. Read, Write, and Execute Permissions

~~~sh
if [ -r "$path" ]; then
    printf '%s\n' 'read check passed'
fi

if [ -w "$path" ]; then
    printf '%s\n' 'write check passed'
fi

if [ -x "$path" ]; then
    printf '%s\n' 'execute/search check passed'
fi
~~~

For regular files, `-x` relates to executability. For directories, `-x` means **search/traverse permission**: ability to traverse the directory to access entries inside if other permissions also allow it.

To create/delete an entry in a directory, **write and search** permissions on that directory are typically required; write permission on the file inside alone is not necessarily sufficient.

**Important:** `-r`/`-w`/`-x` are point-in-time checks based on permission information provided by the system. They do not guarantee that a subsequent read/write/execute command will definitely succeed; ACLs, mounts, races, file state, quotas, and security policies can affect it.

### 7.6. Empty Files vs. Files with Data

~~~sh
if [ -s "$path" ]; then
    printf '%s\n' 'file has nonzero size'
else
    printf '%s\n' 'file is empty, missing, or not a nonempty regular file'
fi
~~~

`-s` is useful to check whether a file has size greater than 0, but it does not validate content correctness. A file with a single arbitrary byte still might not be valid JSON, CSV, or schema-compliant data.

### 7.7. Other Checks

Unix systems also support checks such as:

- `-b`: block special file.
- `-c`: character special file.
- `-p`: FIFO.
- `-S`: socket in many shells/implementations.
- `-t FD`: whether a file descriptor is attached to a terminal.

Not every extended check is portable across all shells. For cross-platform scripts, restrict yourself to the POSIX set required by the environment or check the target shell's documentation.

## 8. Checking Multiple Attributes and Avoiding Ambiguous Expressions

### 8.1. Use `&&` and `||` Between Test Commands

~~~sh
if [ -f "$path" ] && [ -r "$path" ]; then
    printf '%s\n' 'regular and readable'
fi

if [ -d "$path" ] || [ -L "$path" ]; then
    printf '%s\n' 'directory or symbolic link'
fi
~~~

Separate expressions make each condition clear and avoid `test` parsing traps when combining multiple checks.

### 8.2. Avoid `-a` and `-o` Inside `test` Expressions

Some older examples use:

~~~sh
# Avoid writing complex conditions like this:
# [ -f "$path" -a -r "$path" ]
~~~

`-a` and `-o` have a history of differences and ambiguity when parsing `test` expressions, especially when operands contain strings that look like operators. Replace with:

~~~sh
if [ -f "$path" ] && [ -r "$path" ]; then
    printf '%s\n' 'valid input candidate'
fi
~~~

When multi-level logic grouping is needed, use nested `if` blocks or small, descriptively named functions instead of crafting a hard-to-read `test` line.

### 8.3. Do Not Put `>` Inside `[ ... ]` as a String Comparison

~~~sh
# Wrong or non-portable; > can be redirection:
# [ "$a" > "$b" ]
~~~

If the shell sees `>` in ordinary command syntax, it can treat it as **stdout redirection**, not a greater-than comparison. POSIX `test` has no portable lexicographical comparison; Bash can use `[[ $a > $b ]]`.

### 8.4. Use Braces/Grouping to Express Intent, of the Right Kind

In POSIX sh, the clearest way is:

~~~sh
if [ "$mode" = 'safe' ] && { [ -f "$path" ] || [ -L "$path" ]; }; then
    printf '%s\n' 'condition satisfied'
fi
~~~

`{ ...; }` groups shell commands; the `;` before `}` is required. This example states: `mode` must be `safe` and `path` must be either a regular file or a symlink. Carefully verify order and logical grouping before using it for write/delete actions.

## 9. Safe Path Checks and Limitations of Checks

### 9.1. Quote Paths, Even When They Contain Spaces

~~~sh
path='./input data/sales final.psv'

if [ -f "$path" ]; then
    printf '%s\n' 'input file found'
fi
~~~

Quoting preserves the path as **a single argument**, even if the name contains spaces, wildcards, or special shell characters.

### 9.2. Check for Empty Variables Before File Checks

~~~sh
path=''

if [ -z "$path" ]; then
    printf '%s\n' 'ERROR: path is required' >&2
else
    if [ -f "$path" ]; then
        printf '%s\n' 'regular file'
    fi
fi
~~~

These are two distinct questions: **did the caller provide a path?** and **does the path point to a regular file?** Do not merge both into one long condition if you need distinct error messages.

### 9.3. Avoid Letting Existence Checks Replace Actual Error Handling

~~~sh
if [ -r "$path" ]; then
    if cat "$path" >/dev/null; then
        printf '%s\n' 'read operation succeeded'
    else
        printf '%s\n' 'read operation failed' >&2
        exit 1
    fi
else
    printf '%s\n' 'path is not currently readable' >&2
    exit 1
fi
~~~

The `-r` check helps give an early diagnostic; the `cat` operation tells you whether the actual read succeeded. This avoids treating a prior check result as an absolute guarantee.

### 9.4. TOCTOU: State Can Change Between Check and Operation

**TOCTOU** (*time of check to time of use*) occurs when an object changes between checking it and using it:

1. The script checks `[ -f "$path" ]`.
2. Another process replaces the file with a symlink or alters its contents.
3. The script opens/writes `path` and operates on a different object than the one checked.

For valuable files or multi-user environments, prefer safe file-opening APIs, proper directory permissions, already-opened file descriptors, and platform-appropriate atomic operations. A shell test is a **preliminary condition**, not a locking or sandboxing mechanism.

### 9.5. Relative Paths Depend on CWD

`./config/settings.conf` is interpreted relative to the process's **current working directory** at runtime. If the script is invoked from another directory, the same string can point to a different file.

In real scripts, decide whether relative paths are relative to the caller's CWD or the directory containing the script. Normalize paths in a shell/platform-appropriate way before checking; do not guess CWD solely from the script file's location.

## 10. Combining Conditions with Loops in POSIX sh

Comparisons and file tests often decide **when to loop**, **when to stop**, and **when to branch**.

### 10.1. `while` Loop with a Numeric Condition

~~~sh
attempt=1
maximum=3

while [ "$attempt" -le "$maximum" ]; do
    printf 'attempt=%s\n' "$attempt"
    attempt=$((attempt + 1))
done
~~~

Output:

~~~text
attempt=1
attempt=2
attempt=3
~~~

The `-le` condition is evaluated before each iteration. When `attempt` becomes 4, the condition is false and the loop stops. Numeric inputs must be validated before the loop to prevent the integer comparison from receiving an invalid string.

### 10.2. `until` Loop: Repeat Until a Condition Is True

~~~sh
ready=no
checks=0

until [ "$ready" = yes ]; do
    checks=$((checks + 1))
    printf 'check=%s\n' "$checks"

    if [ "$checks" -ge 2 ]; then
        ready=yes
    fi
done
~~~

Output:

~~~text
check=1
check=2
~~~

`until` continues while the condition is **false** and stops when the condition is **true**. If a loop depends on an external event, it must have a time/iteration limit and an error branch; otherwise, the script could wait forever.

### 10.3. Using `break` and `continue` Intentionally

~~~sh
for value in alpha skip beta stop gamma; do
    case $value in
        skip)
            continue
            ;;
        stop)
            break
            ;;
    esac

    printf '%s\n' "$value"
done
~~~

Output:

~~~text
alpha
beta
~~~

- `continue`: skips the remainder of the current iteration and moves to the next iteration.
- `break`: exits the current loop.

Do not use `break` to mask a mandatory error condition; record why the loop stopped and return an appropriate status.

### 10.4. Reading Line by Line While Preserving Whitespace

~~~sh
while IFS= read -r line; do
    if [ -z "$line" ]; then
        printf '%s\n' 'blank record'
    else
        printf 'record=<%s>\n' "$line"
    fi
done <<'DATA'
first line

third line
DATA
~~~

Output:

~~~text
record=<first line>
blank record
record=<third line>
~~~

`IFS= read -r` preserves leading/trailing whitespace and backslashes appropriately when reading text data. If you need to preserve a final line **without a trailing newline**, the read loop typically needs an additional condition pattern such as `while IFS= read -r line || [ -n "$line" ]; do ...; done`; choose the pattern based on input format.

### 10.5. Checking a File Before a Loop While Still Catching Read Errors

~~~sh
path='./records.txt'

if [ -f "$path" ] && [ -r "$path" ]; then
    while IFS= read -r line; do
        printf 'line=<%s>\n' "$line"
    done < "$path"
else
    printf '%s\n' 'ERROR: input file is unavailable' >&2
    exit 1
fi
~~~

This is an illustrative pattern for text files. In real pipelines, also check the exit status of the read/processing step; some `while read` patterns can terminate normally when input errors or gets truncated midway. If data completeness is critical, validate record counts, checksums, or appropriate metadata.

## 11. Some Bash-Specific File Tests

Bash provides a few useful conditions beyond the basic portable set:

| Bash expression | Meaning |
|---|---|
| `[[ file1 -nt file2 ]]` | `file1` is newer than `file2` by modification time. |
| `[[ file1 -ot file2 ]]` | `file1` is older than `file2`. |
| `[[ file1 -ef file2 ]]` | Both paths refer to the same file per filesystem identity. |

Example:

~~~bash
if [[ './output.dat' -nt './input.dat' ]]; then
    printf '%s\n' 'output is newer than input'
else
    printf '%s\n' 'output is not newer'
fi
~~~

These conditions are appropriate when the script is **confirmed to run under Bash**. Do not put them into a `#!/bin/sh` script if portability is required. File time comparisons also depend on timestamp resolution and the filesystem; a newer timestamp does not prove valid content or that a write operation finished.

## 12. PowerShell: Comparing Strings and Numbers

PowerShell has keyword-style comparison operators starting with `-`. They do not share the exact same semantics as POSIX `test`.

### 12.1. Case-Insensitive String Comparison by Default

~~~powershell
$left = 'Production'
$right = 'production'

if ($left -eq $right) {
    Write-Output 'equal by default comparison'
}

if ($left -ceq $right) {
    Write-Output 'case-sensitive exact match'
}
else {
    Write-Output 'case-sensitive comparison differs'
}
~~~

Output:

~~~text
equal by default comparison
case-sensitive comparison differs
~~~

| Operator | Meaning |
|---|---|
| `-eq` | Equal, case-insensitive by default. |
| `-ne` | Not equal, case-insensitive by default. |
| `-ceq` / `-cne` | Case-sensitive equal / not equal. |
| `-ieq` / `-ine` | Explicitly case-insensitive equal / not equal. |

If the system requires case-sensitive identifiers, choose `-ceq` instead of the default `-eq`.

### 12.2. Patterns and Regex in PowerShell

~~~powershell
$branch = 'feature/login'

if ($branch -like 'feature/*') {
    Write-Output 'feature branch'
}

if ($branch -match '^feature/[a-z]+$') {
    Write-Output 'branch format matches'
}
~~~

- `-like` uses wildcard patterns such as `*` and `?`.
- `-match` uses .NET regex.
- These comparisons are case-insensitive by default; case-sensitive variants exist such as `-clike` and `-cmatch`.

Regex checks string structure; it does not verify that the branch name exists in the repository or is allowed for deployment.

### 12.3. Numeric Comparison: The Type of the Left Operand Matters

~~~powershell
'10' -lt '2'
[int]'10' -lt [int]'2'
~~~

Results in order:

~~~text
True
False
~~~

In the first expression, both operands are strings, so they are compared in string order. In the second, both are converted to integers, so `10` is not less than `2`.

**Rule:** Do not rely on implicit casting. When data comes from `Import-Csv`, user input, or environment variables, validate and convert types explicitly:

~~~powershell
$raw = '12'
$number = 0

if ([int]::TryParse($raw, [ref]$number)) {
    if ($number -ge 5) {
        Write-Output 'threshold reached'
    }
}
else {
    Write-Warning 'Expected a valid integer'
}
~~~

`[int]::TryParse` checks conversion from string to integer without throwing an exception on invalid data. For numbers larger than the `Int32` range, use an appropriate type such as `[long]` or `[decimal]` as required.

### 12.4. Decimals and Currency in PowerShell

~~~powershell
$culture = [System.Globalization.CultureInfo]::InvariantCulture
$temperature = [decimal]::Parse('19.75', $culture)
$threshold = [decimal]::Parse('20.5', $culture)

if ($temperature -lt $threshold) {
    Write-Output 'below threshold'
}
~~~

Casting to `[decimal]` can be more suitable for exact decimal calculations than `[double]` in certain problems. However, input strings must still be parsed according to an agreed culture/numeric convention; do not mix decimal commas with row/column delimiters.

### 12.5. Collection Comparison Differs from Scalar Comparison

~~~powershell
$regions = @('north', 'south', 'east')
$regions -eq 'south'
$regions -contains 'south'
~~~

Both expressions might display `south` (or evaluate as truthy), yet their meanings differ:

- `-eq` with a collection on the left filters/returns matching elements.
- `-contains` checks whether the collection contains the value, returning a Boolean.

When checking membership in `if`, write explicitly:

~~~powershell
if ($regions -contains 'south') {
    Write-Output 'region is allowed'
}
~~~

### 12.6. Comparing Against `$null`

PowerShell recommends placing `$null` on the **left-hand side** when checking:

~~~powershell
if ($null -eq $value) {
    Write-Output 'value is null'
}
~~~

This avoids special behavior when the comparison operator is applied to a collection on the left-hand side. Distinguish `$null`, the empty string `''`, and whitespace-only strings.

## 13. PowerShell: Checking Files and Directories with `Test-Path`

### 13.1. Checking Whether a Path Exists

~~~powershell
$path = './sales.psv'

if (Test-Path -LiteralPath $path) {
    Write-Output 'path exists'
}
else {
    Write-Output 'path does not exist'
}
~~~

`Test-Path` returns a Boolean. Use `-LiteralPath` when the value is a **literal path** and may contain wildcard characters such as `[` or `*`. `-Path` can interpret wildcards.

### 13.2. Distinguishing Files and Directories

~~~powershell
if (Test-Path -LiteralPath $path -PathType Leaf) {
    Write-Output 'file-like leaf path'
}
elseif (Test-Path -LiteralPath $path -PathType Container) {
    Write-Output 'directory/container path'
}
else {
    Write-Output 'not an existing leaf or container'
}
~~~

`-PathType Leaf` is commonly used to check for a non-container object; `Container` is used for a directory/container. Results depend on the filesystem and active PowerShell provider.

### 13.3. Checking Path Syntax Does Not Mean the Path Exists

~~~powershell
Test-Path -IsValid -Path './some/path'
~~~

`-IsValid` checks whether the path is syntactically valid according to the provider; the example uses `-Path` for this parameter set. It does **not** prove the file exists, is readable, or is writable.

### 13.4. Reading Attributes with `Get-Item`

~~~powershell
$item = Get-Item -LiteralPath './sales.psv' -ErrorAction Stop

if (-not $item.PSIsContainer) {
    Write-Output 'item is not a directory'
}
~~~

`Get-Item` retrieves a filesystem object to inspect additional metadata such as attributes, size, or modification time. With real data, handle exceptions because a file could be deleted or changed between checking and retrieving the item.

### 13.5. `Test-Path` Does Not Guarantee Write Permission or Operation Success

`Test-Path` mainly checks the path according to the provider; it is not a surefire test that a subsequent write will succeed. If writing is required, perform the operation inside `try/catch` with `-ErrorAction Stop` on supporting cmdlets, and preserve file state on error.

Example checking an actual read:

~~~powershell
try {
    Get-Content -LiteralPath $path -ErrorAction Stop | Out-Null
    Write-Output 'read succeeded'
}
catch {
    Write-Warning 'The input could not be read'
}
~~~

For write permissions, only test on a **test file in an isolated directory**; do not create temporary files arbitrarily in sensitive locations just to "test permissions".

## 14. Combining Conditions with Loops in PowerShell

### 14.1. `while` with a Numeric Condition

~~~powershell
$attempt = 1
$maximum = 3

while ($attempt -le $maximum) {
    Write-Output "attempt=$attempt"
    $attempt++
}
~~~

Output:

~~~text
attempt=1
attempt=2
attempt=3
~~~

### 14.2. `foreach` and `continue` / `break` Branches

~~~powershell
foreach ($value in @('alpha', 'skip', 'beta', 'stop', 'gamma')) {
    if ($value -eq 'skip') {
        continue
    }

    if ($value -eq 'stop') {
        break
    }

    Write-Output $value
}
~~~

Output:

~~~text
alpha
beta
~~~

### 14.3. Checking Paths Before Processing a List

~~~powershell
$paths = @('./input-a.txt', './input-b.txt')

foreach ($path in $paths) {
    if (Test-Path -LiteralPath $path -PathType Leaf) {
        Write-Output 'file candidate found'
    }
    else {
        Write-Warning 'one input is unavailable'
    }
}
~~~

This pattern illustrates branching per path. If all files are mandatory, accumulate an error state or throw an exception to stop before the next processing step; printing a warning alone does not fail the script.

## 15. Common Errors and How to Diagnose Them

### 15.1. "Variable with spaces causes syntax error in condition"

**Cause:** Unquoted variable, so the shell splits one value into multiple arguments. **Fix:** In POSIX sh, write `[ "$value" = "$expected" ]` and `[ -n "$value" ]`.

### 15.2. "File check is true for a directory even though I need a regular file"

**Cause:** Using `-e` only checks whether a path exists. **Fix:** Use `-f` for regular files, `-d` for directories; clarify whether symlinks are acceptable.

### 15.3. "Symlink seems to exist, yet `-e` returns false"

**Cause:** The symlink exists, but its target no longer exists. **Fix:** Use `-L` to check the symbolic link itself and `-e` to check that the resolved target exists.

### 15.4. "Number 10 is less than 2"

**Cause:** Comparing strings or sorting lexicographically. **Fix:** Validate numeric type then use `-lt`/`-gt` in POSIX, or `[int]` / an appropriate numeric type in PowerShell.

### 15.5. "`test` reports `integer expression expected`"

**Cause:** Value is empty, contains letters, decimals, or lies outside the integer format supported by `test`. **Fix:** Validate syntax and range before comparing; use decimal tools when needed.

### 15.6. "`>` creates a file instead of comparing strings"

**Cause:** Using `>` inside `[ ... ]`, where the shell parses it as redirection. **Fix:** POSIX `test` uses `=` / `!=` for equality; Bash uses `[[ $a > $b ]]` when lexical ordering is needed.

### 15.7. "Script works in Bash but fails with `/bin/sh`"

**Cause:** Using Bash-only syntax such as `[[ ... ]]` or the `(( ... ))` command. **Fix:** Use POSIX `[ ... ]` and `$((...))` or change the shebang/interpreter intentionally.

### 15.8. "Condition with `-a` / `-o` gives confusing results"

**Cause:** `test` expressions combining multiple operators can be ambiguous. **Fix:** Split into separate `[ ... ]` commands joined outside with `&&` / `||`.

### 15.9. "`-x` is true for a directory even though you cannot execute a directory"

**Cause:** On a directory, `-x` means search/traverse permission, not execute like a program file. **Fix:** Interpret according to object type and check permissions needed for the actual operation.

### 15.10. "`-w` check passes, yet writing the file still fails"

**Cause:** State/permissions changed after the check, ACLs/mounts/quotas, or I/O error. **Fix:** Attempt the actual operation within a safe scope and catch errors; do not treat the test as an absolute permission guarantee.

### 15.11. "PowerShell `-eq` considers two strings with different casing equal"

**Cause:** `-eq` is case-insensitive by default. **Fix:** Use `-ceq` if business logic requires case sensitivity.

### 15.12. "PowerShell sorting/arithmetic is wrong when importing from CSV"

**Cause:** `Import-Csv` creates string properties. **Fix:** Validate and cast explicitly before comparing/calculating.

### 15.13. "PowerShell `$items -eq 'x'` returns `'x'` instead of `True`/`False`"

**Cause:** Left operand is a collection; `-eq` filters matching elements. **Fix:** Use `-contains` when the goal is Boolean membership.

### 15.14. "`Test-Path` reports existence, yet read/write command fails"

**Cause:** `Test-Path` does not guarantee permissions or that state will not change. **Fix:** Call the operation inside `try/catch` and verify postconditions.

### 15.15. "Path containing `*` is interpreted as a wildcard"

**Cause:** Using `-Path` or wildcard matching instead of a literal path. **Fix:** Use `-LiteralPath` in PowerShell; in POSIX shell, quote path variables.

### 15.16. "Check succeeds initially, yet later operation touches the wrong file"

**Cause:** TOCTOU or relative path interpreted against a different CWD. **Fix:** Define CWD/path semantics, use a controlled directory, open files safely, and check errors right at the usage operation.

## 16. Comparison Table: POSIX sh, Bash, and PowerShell

| Intent | POSIX sh | Bash | PowerShell |
|---|---|---|---|
| Strings equal | `[ "$a" = "$b" ]` | `[[ $a == "$b" ]]` | `$a -eq $b` (case-insensitive by default) |
| Strings equal, case-sensitive | `[ "$a" = "$b" ]` per string comparison rules | `[[ $a == "$b" ]]` | `$a -ceq $b` |
| Empty string | `[ -z "$a" ]` | `[[ -z $a ]]` | `[string]::IsNullOrEmpty($a)` or `$a -eq ''` |
| Integer less than | `[ "$a" -lt "$b" ]` | `(( a < b ))` after validation | `[int]$a -lt [int]$b` after validation |
| Pattern | `case $a in pattern) ...;; esac` | `[[ $a == pattern ]]` | `$a -like 'pattern'` |
| Regex | Appropriate tool like `grep` / `awk` | `[[ $a =~ regex ]]` | `$a -match 'regex'` |
| Path exists | `[ -e "$path" ]` | `[[ -e $path ]]` | `Test-Path -LiteralPath $path` |
| Regular file | `[ -f "$path" ]` | `[[ -f $path ]]` | `Test-Path -LiteralPath $path -PathType Leaf` |
| Directory | `[ -d "$path" ]` | `[[ -d $path ]]` | `Test-Path -LiteralPath $path -PathType Container` |
| Symlink | `[ -L "$path" ]` on POSIX-supporting shells | `[[ -L $path ]]` | Check filesystem item/metadata per version/provider |
| Read permission | `[ -r "$path" ]` | `[[ -r $path ]]` | Attempt read operation and catch error; `Test-Path` is not equivalent |
| Combine conditions | `if [ ... ] && [ ... ]; then` | `[[ ... && ... ]]` | `if ($a -and $b) { ... }` |
| Conditional loop | `while [ ... ]; do ...; done` | `while [[ ... ]]; do ...; done` | `while (...) { ... }` |

### 16.1. Differences to Remember

- **POSIX sh** prioritizes portability: use `[ ... ]`, quote variables, and avoid Bash-only syntax.
- **Bash** adds `[[ ... ]]`, `(( ... ))`, patterns/regex, and extended file tests; more convenient, but you must ensure the interpreter is Bash.
- **PowerShell** compares according to operand data types and has its own case-sensitivity rules; `Test-Path` works via providers and is not identical to Unix file tests.
- In all three environments, permission/existence checks are only a **condition evaluation step**, not a replacement for error handling on the actual operation.

## 17. POSIX sh/Bash Lab: Comparing Strings, Numbers, and File Attributes

**Objective:** check empty strings, compare numbers after validation, and distinguish regular files, empty files, and directories. The lab creates dummy data inside a new directory only.

**Preparation:** run in a writable workspace and ensure the `condition-lab` directory does not already exist. If it exists, choose another workspace; do not delete an existing directory just to rerun.

### 17.1. Run as a Block

~~~sh
(
    if [ -e './condition-lab' ]; then
        printf '%s\n' 'ERROR: condition-lab already exists' >&2
        exit 1
    fi

    mkdir './condition-lab' || exit 1
    cd './condition-lab' || exit 1
    mkdir './reports' || exit 1

    cat > './sample.txt' <<'DATA'
first record
second record
DATA
    : > './empty.txt'

    printf '%s\n' '--- string comparison ---'
    actual='two words'
    expected='two words'
    if [ "$actual" = "$expected" ]; then
        printf '%s\n' 'exact match'
    fi

    if [ -z '' ]; then
        printf '%s\n' 'empty string'
    fi

    printf '%s\n' '--- integer validation and comparison ---'
    value='12'
    case $value in
        ''|*[!0-9]*)
            printf '%s\n' 'invalid integer' >&2
            exit 2
            ;;
    esac

    if [ "$value" -ge 5 ]; then
        printf '%s\n' 'threshold reached'
    fi

    printf '%s\n' '--- file attributes ---'
    if [ -f './sample.txt' ] && [ -s './sample.txt' ]; then
        printf '%s\n' 'sample.txt is a nonempty regular file'
    fi

    if [ -f './empty.txt' ] && [ ! -s './empty.txt' ]; then
        printf '%s\n' 'empty.txt is an empty regular file'
    fi

    if [ -d './reports' ]; then
        printf '%s\n' 'reports is a directory'
    fi
)
~~~

### 17.2. Expected Output

~~~text
--- string comparison ---
exact match
empty string
--- integer validation and comparison ---
threshold reached
--- file attributes ---
sample.txt is a nonempty regular file
empty.txt is an empty regular file
reports is a directory
~~~

### 17.3. Explanation

1. `[ "$actual" = "$expected" ]` compares the entire strings; spaces remain inside one argument thanks to quoting.
2. `[ -z '' ]` checks an empty string.
3. `case` validates that `value` contains only digits before using `-ge`.
4. `-f` checks for a regular file; `-s` checks for size greater than 0.
5. `! -s` negates the size check; `-d` checks for a directory.

### 17.4. Extension Exercises

1. Change `actual` to `two words` while omitting quotes in the comparison. Explain why the argument structure changes.
2. Change `value` to `12x`. Which validation branch runs? Does the numeric comparison execute?
3. Change `value` to `2`. Is the `-ge 5` condition still true?
4. Replace `sample.txt` with `empty.txt` in the `-s` check. Which branch is taken?
5. Create a symlink in an appropriate Unix environment and compare `-L`, `-e`, and `-f` when the target exists and when the target does not exist. Do this only inside the lab directory and do not modify external symlinks/files.

**Pass criteria:** correctly explain each operator, validate numbers before comparing, and distinguish regular files, directories, and empty files. You do not need to delete the lab directory to finish; keep it to inspect the created files.

## 18. PowerShell Lab: Comparing and Checking Paths

**Objective:** compare strings under both case-sensitivity modes, convert numbers with `TryParse`, check files/directories, and catch errors when reading. The lab only creates dummy files inside a new directory.

**Preparation:** open PowerShell in a writable workspace and ensure `condition-pwsh-lab` does not exist yet. Do not change execution policy and do not run with administrative privileges just for the lab.

### 18.1. Run the Script Block

~~~powershell
& {
    $lab = Join-Path -Path (Get-Location).Path -ChildPath 'condition-pwsh-lab'
    if (Test-Path -LiteralPath $lab) {
        throw 'condition-pwsh-lab already exists; choose another workspace'
    }

    New-Item -ItemType Directory -Path $lab -ErrorAction Stop | Out-Null
    $reports = Join-Path -Path $lab -ChildPath 'reports'
    New-Item -ItemType Directory -Path $reports -ErrorAction Stop | Out-Null

    $sample = Join-Path -Path $lab -ChildPath 'sample.txt'
    $empty = Join-Path -Path $lab -ChildPath 'empty.txt'
    Set-Content -LiteralPath $sample -Value @('first record', 'second record')
    New-Item -ItemType File -Path $empty -ErrorAction Stop | Out-Null

    Write-Output '--- string comparison ---'
    if ('Production' -eq 'production') {
        Write-Output 'equal by default'
    }
    if ('Production' -ceq 'production') {
        Write-Output 'case-sensitive match'
    }
    else {
        Write-Output 'case-sensitive difference'
    }

    Write-Output '--- numeric comparison ---'
    $raw = '12'
    $number = 0
    if ([int]::TryParse($raw, [ref]$number) -and $number -ge 5) {
        Write-Output 'threshold reached'
    }

    Write-Output '--- path comparison ---'
    if (Test-Path -LiteralPath $sample -PathType Leaf) {
        Write-Output 'sample is a leaf'
    }
    if ((Get-Item -LiteralPath $sample).Length -gt 0) {
        Write-Output 'sample is nonempty'
    }
    if (Test-Path -LiteralPath $empty -PathType Leaf) {
        if ((Get-Item -LiteralPath $empty).Length -eq 0) {
            Write-Output 'empty file has zero length'
        }
    }
    if (Test-Path -LiteralPath $reports -PathType Container) {
        Write-Output 'reports is a directory'
    }

    Write-Output '--- actual read ---'
    try {
        Get-Content -LiteralPath $sample -ErrorAction Stop | Out-Null
        Write-Output 'read succeeded'
    }
    catch {
        Write-Warning 'read failed'
    }
}
~~~

### 18.2. Expected Output

~~~text
--- string comparison ---
equal by default
case-sensitive difference
--- numeric comparison ---
threshold reached
--- path comparison ---
sample is a leaf
sample is nonempty
empty file has zero length
reports is a directory
--- actual read ---
read succeeded
~~~

### 18.3. Extension Exercises

1. Replace `-eq` with `-ceq`. Why does the first branch stop running?
2. Change `$raw` to `twelve`. What does `TryParse` return and does the `-ge` comparison run?
3. Add values `10` and `2` to compare string form vs. `[int]` form.
4. Replace `-LiteralPath` with `-Path` when a path has wildcard characters. How might the result differ?
5. If the file is deleted after `Test-Path` but before `Get-Content`, which branch handles the error? Why is `try/catch` still needed?

**Pass criteria:** distinguish `-eq` and `-ceq`, validate numeric type before comparing, read the file via an actual operation, and understand that `Test-Path` does not replace exception handling.

## 19. Self-Check Questions

1. Why does `[ "$a" = "$b" ]` in POSIX sh require spaces in specific positions?
2. How does `[ "$value" = "$expected" ]` differ from `[ "$value" != "$expected" ]`?
3. What do `-z` and `-n` check?
4. Why should variables be quoted when using `[ ... ]`?
5. Does POSIX `test` have a portable `<` / `>` string-ordering operator?
6. When should you use `case` instead of an equality test?
7. Does `[[ ... ]]` belong to POSIX sh?
8. In Bash, how is the right-hand side of `[[ $value == $pattern ]]` processed if unquoted?
9. Which data type are `-eq`, `-lt`, and `-ge` meant for?
10. Why must `value` be validated before using `[ "$value" -gt 5 ]`?
11. How does numeric comparison between `10` and `2` differ from string comparison?
12. Why is `test -lt` not a decimal/floating-point comparison?
13. In Bash, when does `(( count ))` evaluate to false?
14. How do `-e`, `-f`, and `-d` differ?
15. Why can a broken symlink make `-L` true while `-e` is false?
16. What does `-x` mean on a directory?
17. Why does a passing `-r` check not guarantee that the next read will succeed?
18. How do PowerShell `-eq` and `-ceq` differ?
19. Why do `'10' -lt '2'` and `[int]'10' -lt [int]'2'` produce different results?
20. How does `Test-Path -LiteralPath` differ from `Test-Path -Path` when a path name has wildcards?
21. Why is `$null` usually placed on the left-hand side in PowerShell comparisons?
22. When comparing a collection with `-eq`, is the result always a Boolean?
23. Why should multiple tests not be combined with `-a` / `-o`?
24. What is TOCTOU and how does it affect file checks?
25. Why must errors from actual read/write operations still be caught after checking the path?

### 19.1. Suggested Answers

1. Because `[` is the `test` command and `]` is a separate closing argument; the shell must separate arguments properly.
2. `=` is true when two strings are identical; `!=` is true when they differ.
3. `-z` checks for an empty string; `-n` checks for a non-empty string.
4. To keep the value as a single argument and prevent word splitting/pathname expansion.
5. No; POSIX `test` has no portable string-ordering comparison.
6. When branching on multiple values/patterns, especially prefixes or suffixes.
7. No; it is a compound command of Bash and some other shells.
8. It can be interpreted as a shell pattern; quote the right-hand side if you want literal equality.
9. Integers.
10. Empty strings, letters, or invalid formats can cause `test` to error or compare wrongly.
11. String comparison uses lexicographical order; numeric comparison uses mathematical value, so 10 is not less than 2.
12. Because `test` operators require integers; use an appropriate floating-point/decimal tool.
13. When the arithmetic expression evaluates to 0.
14. `-e` exists; `-f` regular file; `-d` directory.
15. `-L` checks the link object itself; `-e` checks whether the path resolves to an existing target.
16. Search/traverse permission through the directory, not "executing a directory".
17. Permissions/state can change, filesystem/ACLs/quotas/I/O can fail, and races exist.
18. `-eq` is case-insensitive by default; `-ceq` is case-sensitive.
19. String operands are compared textually; cast numeric types are compared by integer value.
20. `-LiteralPath` treats wildcard characters as literal data; `-Path` can expand wildcards.
21. To avoid special filtering behavior when the left-hand side is a collection.
22. No; a collection on the left can return matching elements. Use `-contains` for a Boolean membership check.
23. Parsing can be ambiguous; joining separate `[ ... ]` commands with `&&` / `||` is clearer.
24. The object changes between check time and use time, causing the subsequent operation to act on a different object than checked.
25. Checks are only a preliminary snapshot; the actual operation confirms the outcome and can still fail.

## 20. Pre-Condition Checklist

| Question | Practical rule |
|---|---|
| **Which shell runs the script?** | POSIX sh uses `[ ... ]`; Bash adds `[[ ... ]]` and `(( ... ))`. |
| **Comparing strings or numbers?** | Strings use `=`/`!=`; integers use `-eq`/`-lt`... |
| **Are variables quoted?** | Quote values inside `[ ... ]` to prevent split/glob and empty-string errors. |
| **Can it be empty or unset?** | Define the meaning of empty; check `-z` / `-n` and handle unset variables properly. |
| **Need string ordering?** | POSIX `test` has no portable operator; Bash `[[ < ]]` depends on locale. |
| **Is numeric data valid?** | Validate format and range before comparison/calculation. |
| **Are numbers decimal?** | Do not use `test -lt`; choose an appropriate tool and decimal/culture rules. |
| **Checking file or directory?** | Use `-f` / `-d` instead of just `-e`. |
| **Are symlinks allowed?** | Distinguish `-L` from whether the resolved target exists. |
| **Are permissions enough for the action?** | `-r/-w/-x` are preliminary checks; actual operations must still catch errors. |
| **Does the path have wildcards or spaces?** | Quote paths in shell; PowerShell uses `-LiteralPath` when literal handling is needed. |
| **Multiple conditions?** | Use `&&` / `||` between separate tests; avoid ambiguous `-a/-o`. |
| **Is there a loop?** | Check condition before each iteration, validate counters, and set bounds when waiting. |
| **Multiple items in PowerShell?** | Distinguish `-eq` on collections from `-contains`. |
| **Read/write after checking?** | Catch real errors and consider TOCTOU, CWD, permissions, and atomicity. |

## 21. Summary

Shell conditions are reliable only when **the operator matches the data type and business intent**. In POSIX sh, use `=`/`!=`/`-z`/`-n` for strings, `-eq`/`-lt`/`-ge` for integers, and `-f`/`-d`/`-r`/`-w`/`-x` for path attributes. Bash adds `[[ ... ]]`, patterns/regex, arithmetic commands, and certain Bash-specific file tests; distinguish these from portable syntax.

In PowerShell, `-eq` is case-insensitive by default while `-ceq` is case-sensitive; operand types govern numeric comparison; `Test-Path` inspects paths via providers but does not guarantee subsequent reads/writes. Therefore, follow **validate → compare → check attributes → perform actual operation → handle errors** rather than trusting any single standalone check.

**Final takeaway:** Quote data, compare with matching types, distinguish files from directories/symlinks, and always treat a file test as a **point-in-time snapshot**. When conditions are written clearly, loops and recovery branches become easier to read, test, and keep safe in Bash/PowerShell automation.
