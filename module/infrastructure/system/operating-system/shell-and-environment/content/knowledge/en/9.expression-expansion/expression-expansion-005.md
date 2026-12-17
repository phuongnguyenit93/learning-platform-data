# Arithmetic Expansion

> **Chapter:** Expression Expansion
>
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Master the command-line environment through shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practice scripting, process control, `PATH` configuration, and distinguishing Bash from PowerShell for safe, testable automation.

A script needs to increment a connection retry counter, sum processed file counts, or determine how many steps remain before completion. In POSIX-style shells, you can use **arithmetic expansion** with the syntax `$(( expression ))`:

```sh
count=4
next=$((count + 1))
printf 'Lan tiep theo: %s\n' "$next"
```

The output is `Lan tiep theo: 5`. Here, the shell **evaluates an integer expression** and replaces the entire `$((count + 1))` with its result for the assignment or command to use. There is no need to spawn a separate calculator process just to add two numbers.

However, this concise syntax has easy-to-hit pitfalls: integers are not floating-point numbers, leading `0`s can alter the numeric base, division by `0` triggers an error, uninitialized variables are not reliable input, and Bash's `((...))` command **is not** POSIX `$((...))` syntax. This lesson clarifies each point with safe, verifiable examples.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain how `$((...))` works as a shell **expansion**, distinct from command substitution `$(...)`.
2. Write addition, subtraction, multiplication, integer division, modulo, and parenthesized grouping expressions.
3. Predict results based on **operator precedence**, number sign, and integer division rules.
4. Reference variables inside expressions, initialize variables properly, and validate values before computing.
5. Recognize differences between POSIX arithmetic syntax and Bash-specific extensions, especially `((...))`, `**`, `++`, and `base#number`.
6. Safely handle leading `0`s, non-numeric inputs, overflow, and division by `0`.
7. Distinguish arithmetic in Bash/POSIX `sh` from PowerShell arithmetic expressions, particularly the `/` operator.
8. Apply arithmetic to loops, limit checks, integer percentages, and script exit codes.

## 2. What Does `$((...))` Do?

In POSIX-style shells, **arithmetic expansion** evaluates an integer expression according to the shell's arithmetic rules and replaces it with the text representation of the result.

```sh
printf 'Sum: %s\n' "$((2 + 3))"
printf 'Product: %s\n' "$((2 * 3))"
```

Output:

```text
Sum: 5
Product: 6
```

How to read the first statement:

- The shell recognizes the arithmetic expansion delimiters `$(( ... ))`.
- It evaluates the expression `2 + 3`.
- The result `5` becomes one argument to `printf`.
- `printf` formats and prints that argument.

`$((...))` itself **is not an external program**, does not read stdin, and does not spawn a child command just because it uses parentheses. It is part of how the shell constructs arguments before running a command.

### Arithmetic Expansion Is Not Command Substitution

| Syntax | Function | Example |
| --- | --- | --- |
| `$((2 + 3))` | Shell evaluates an **arithmetic expression**. | Result `5`. |
| `$(printf '5')` | Runs a **command** and captures its stdout. | String result `5`. |
| `'$((2 + 3))'` | Single quotes keep content literal. | Prints literally `$((2 + 3))`. |
| `"$((2 + 3))"` | Double quotes allow arithmetic expansion. | One argument containing `5`. |

Example:

```sh
printf '<%s>\n' '$((2 + 3))'
printf '<%s>\n' "$((2 + 3))"
printf '<%s>\n' "$(printf '5')"
```

Output:

```text
<$((2 + 3))>
<5>
<5>
```

The last two lines **may produce identical output**, yet the mechanisms differ. `$(...)` runs a command, captures stdout, and strips trailing newlines per command substitution rules; `$((...))` directly computes an integer inside the shell.

## 3. Common Arithmetic Operators

Start with basic operations and grouping parentheses in POSIX shell expressions.

| Operator | Meaning | Example | Result |
| --- | --- | --- | --- |
| `+` | Addition | `$((7 + 3))` | `10` |
| `-` | Subtraction | `$((7 - 3))` | `4` |
| `*` | Multiplication | `$((7 * 3))` | `21` |
| `/` | Integer division | `$((7 / 3))` | `2` |
| `%` | Remainder (modulo) | `$((7 % 3))` | `1` |
| Unary `-` | Negation | `$((-5))` | `-5` |
| Unary `+` | Unary plus | `$((+5))` | `5` |
| `( ... )` | Grouping | `$(((7 + 3) * 2))` | `20` |

POSIX `sh` example:

```sh
a=17
b=5

printf 'Cong : %s\n' "$((a + b))"
printf 'Tru  : %s\n' "$((a - b))"
printf 'Nhan : %s\n' "$((a * b))"
printf 'Chia : %s\n' "$((a / b))"
printf 'Du   : %s\n' "$((a % b))"
```

Output:

```text
Cong : 22
Tru  : 12
Nhan : 85
Chia : 3
Du   : 2
```

Here, `a` and `b` are shell variables already assigned valid digit strings. In common arithmetic syntax, you can write `a + b` instead of `$a + $b`; the shell resolves the numeric values of variables inside the expression. How to write this safely also ties into validating external inputs, covered in detail later.

## 4. Operator Precedence

Shell arithmetic follows C-like precedence rules for its supported operators:

1. Grouping parentheses `( ... )` make evaluation order explicit.
2. Unary operators such as `-` apply to their operand.
3. Multiplication, division, and modulo (`*`, `/`, `%`) take precedence over addition/subtraction.
4. Addition and subtraction (`+`, `-`) execute after multiplication/division at the same level.
5. Comparison and logical operators have their own precedence levels, covered in a later section.

```sh
printf '%s\n' "$((2 + 3 * 4))"
printf '%s\n' "$(((2 + 3) * 4))"
printf '%s\n' "$((20 / 2 + 3))"
printf '%s\n' "$((20 / (2 + 3)))"
```

Output:

```text
14
20
13
4
```

`20 / 2 + 3` is evaluated as `(20 / 2) + 3`, not `20 / (2 + 3)`. For readability and to avoid mistakes in multi-operator expressions, **add grouping parentheses wherever business intent calls for clarity**, even if default precedence already matches.

### Why Are There Three or Four Consecutive Parentheses?

The syntax `$(( ... ))` already has the double-parenthesis delimiters of **arithmetic expansion**. When the inner expression also contains a parenthesized group `(2 + 3)`, it produces forms like:

```sh
result=$(((2 + 3) * 4))
```

Meaning-wise, everything inside `$((` and `))` is `(2 + 3) * 4`. The inner parentheses are not a second special shell syntax; they are simply arithmetic grouping parentheses.

## 5. Standard Shell Arithmetic Is Integer-Only

POSIX shell arithmetic uses signed integers of at least a standard-mandated minimum width. Exact range and overflow behavior depend on the implementation; do not assume every machine shares the same bounds.

The most noticeable consequence: **division `/` is integer division**, not floating-point division.

```sh
printf '7 / 2 = %s\n' "$((7 / 2))"
printf '8 / 3 = %s\n' "$((8 / 3))"
printf '%s\n' "$((-7 / 2))"
```

On typical POSIX shells, output:

```text
7 / 2 = 3
8 / 3 = 2
-3
```

The fractional part is discarded under integer division semantics; for negative numbers, division on common shells truncates toward `0` rather than performing mathematical floor. If an application needs floating-point numbers, use an appropriate tool such as `awk`, `bc` (when installed and properly invoked), or a programming language with floating-point types. Never expect `$((7 / 2))` to return `3.5`.

### Using `%` to Check Remainders

A common use case is checking even/odd parity:

```sh
number=18

if [ "$((number % 2))" -eq 0 ]; then
    printf 'So chan\n'
else
    printf 'So le\n'
fi
```

For non-negative integers, `number % 2` equals `0` when even and `1` when odd. Cases involving negative numbers require checking the specific shell implementation's remainder rules; do not assume `%` always returns a non-negative number in every scenario.

## 6. Variables, Assignment Values, and Arithmetic Expansion

You can store results via assignment:

```sh
processed=8
failed=2

total=$((processed + failed))
remaining=$((total - processed))

printf 'Total=%s; Remaining=%s\n' "$total" "$remaining"
```

The output is `Total=10; Remaining=2`. In a simple shell variable assignment, the arithmetic expansion result is assigned as the text representation of the integer. When passing the variable to another command, keep quoting `"$total"` as good scripting discipline.

### Do You Need `$` Before Variable Names Inside Expressions?

On common shells, both forms are valid once `count` is initialized to an integer:

```sh
count=6
a=$((count + 1))
b=$(($count + 1))

printf 'a=%s; b=%s\n' "$a" "$b"
```

The result is `a=7; b=7`.

For examples using validated integers, writing `count + 1` is usually shorter and easier to read. Do not use this flexibility as an excuse to skip **validating externally supplied variable values**: a non-numeric string or an injected expression inside a variable can cause errors or unintended evaluation, especially in Bash.

### Initialize Before Computing

Do not rely on the shell to decide what numeric value an unset variable should take. Depending on the shell and `set -u`, referencing it may raise an error; in standard Bash, an unset variable may evaluate to `0` in certain expressions, **masking configuration bugs**.

```sh
count=0
count=$((count + 1))
printf 'Count=%s\n' "$count"
```

Explicitly initializing to `0` communicates intent clearly and avoids depending on unset-variable behavior.

## 7. Comparisons and Logic Inside Arithmetic Expressions

C-style arithmetic expressions provide comparison and logical operators, typically yielding **`1` for true and `0` for false**:

| Operator | Meaning | Example | Result |
| --- | --- | --- | --- |
| `>` | Greater than | `$((5 > 3))` | `1` |
| `<` | Less than | `$((5 < 3))` | `0` |
| `>=` | Greater than or equal | `$((5 >= 5))` | `1` |
| `<=` | Less than or equal | `$((3 <= 5))` | `1` |
| `==` | Equal in arithmetic expression | `$((3 == 3))` | `1` |
| `!=` | Not equal | `$((3 != 3))` | `0` |
| `&&` | Logical AND | `$((1 && 0))` | `0` |
| `||` | Logical OR | `$((1 || 0))` | `1` |
| `!` | Logical NOT | `$((!0))` | `1` |

Example:

```sh
current=7
limit=10
within_limit=$((current < limit))

printf 'Within limit (1=yes, 0=no): %s\n' "$within_limit"
```

The output is `1`. To write readable **shell conditions**, `test`/`[` is generally more idiomatic:

```sh
if [ "$current" -lt "$limit" ]; then
    printf 'Con trong gioi han\n'
fi
```

**Distinguish two conventions:** Inside arithmetic expressions, `0` means *false* and nonzero means *true*. In **process exit codes**, `0` normally means **success**. There is no contradiction: one is a **numeric value inside an expression**, and the other is a **command termination status**.

## 8. Arithmetic Expansion Differs from Test Commands and Bash Arithmetic Commands

In shell scripts, these three forms are easy to confuse:

```sh
# POSIX: arithmetic expansion, produces a numeric value.
result=$((2 + 3))
```

```sh
# POSIX: test is a conditional checking command.
if [ "$result" -gt 4 ]; then
    printf 'Lon hon 4\n'
fi
```

```bash
# Bash: standalone arithmetic command, not POSIX sh syntax.
result=5
(( result += 1 ))
```

In **Bash**, the `(( expression ))` command evaluates the expression and sets its **exit status** to `0` if the expression value is nonzero, and `1` otherwise. It is convenient in Bash conditionals, but should not be placed in `#!/bin/sh` scripts when POSIX portability is required.

### Pitfall When Combining `set -e` with `((...))`

```bash
#!/usr/bin/env bash
set -e

count=0
(( count++ ))  # The expression value is the old value: 0
printf 'Dong nay co the khong duoc thuc thi\n'
```

If Bash encounters that statement as a **simple command** outside `set -e` exemptions, `((count++))` returns exit status `1` because the post-increment expression evaluates to `0`; the shell may abort before the `printf` line even though `count` was incremented. `set -e` behavior also depends on command context, so do not treat it as a simplistic universal error handler.

A clearer, POSIX-portable way to increment a counter:

```sh
count=0
count=$((count + 1))
printf 'Count=%s\n' "$count"
```

A successful assignment normally exits with status `0`, while arithmetic evaluation errors must still be handled appropriately for the shell.

## 9. Bases: Numbers Starting with `0` May Not Be Decimal

A frequent pitfall in Bash is **numbers with a leading `0`**. Inside Bash arithmetic expressions:

| Bash Expression | Meaning | Result |
| --- | --- | --- |
| `$((10))` | Decimal ten. | `10` |
| `$((010))` | Octal number, equal to decimal eight. | `8` |
| `$((0x10))` | Hexadecimal number. | `16` |
| `$((2#1010))` | Bash-specific syntax: binary `1010`. | `10` |
| `$((10#08))` | Bash-specific syntax: forces positive `08` in base 10. | `8` |
| `$((08))` | Not a valid octal digit. | Triggers an arithmetic error in Bash. |

**Do not assume `10#...` is POSIX syntax.** The `base#number` syntax, the exponentiation operator `**`, and several other arithmetic features are Bash/ksh extensions and are not guaranteed to work under `/bin/sh` on every host.

### Why Can Form or Date Data Cause Errors?

An application might input `08` to represent August or a quantity of eight. If passed straight into Bash arithmetic expansion with automatic base detection, that value can make the calculation fail:

```bash
raw='08'
# Do not perform arithmetic directly on raw without validation and normalization.
```

Even `010` can silently be interpreted as `8` instead of `10`. When business logic specifies **decimal**, verify digits only and normalize the input properly; never assume a digit string is always parsed as decimal.

## 10. Safe Practice: Normalizing Positive Decimal Input

The following example uses POSIX `sh` syntax: it accepts only a **non-empty** string of digits `0` through `9`, at most 9 characters long, and strips leading `0`s before computing. The length cap prevents the example from overflowing 32-bit signed integers when adding `1`.

Save as `decimal-demo.sh` and test with `sh decimal-demo.sh 0008`:

```sh
#!/bin/sh

if [ "$#" -ne 1 ]; then
    printf 'Usage: sh decimal-demo.sh NUMBER\n' >&2
    exit 2
fi

raw=$1

# Verify string consists of decimal digits, non-negative, non-empty.
case "$raw" in
    ''|*[!0123456789]*)
        printf 'NUMBER phai gom cac chu so 0..9\n' >&2
        exit 2
        ;;
esac

# Enforce length bound before arithmetic.
if [ "${#raw}" -gt 9 ]; then
    printf 'NUMBER qua dai cho vi du nay\n' >&2
    exit 2
fi

# Strip all leading 0 digits.
number=$raw
while [ "${number#0}" != "$number" ]; do
    number=${number#0}
done

# Handle input consisting solely of zeros.
[ -n "$number" ] || number=0

result=$((number + 1))
printf 'Input=%s; Decimal=%s; Next=%s\n' "$raw" "$number" "$result"
```

Example output:

```text
Input=0008; Decimal=8; Next=9
```

Each safeguard has a clear purpose:

1. `case` rejects non-digit inputs: minus signs, spaces, `+` signs, shell characters, or embedded expressions.
2. The length limit prevents overflow cases in this exercise.
3. `${number#0}` removes only **one** leading `0`; the loop strips them one by one so forms like `08` never reach arithmetic evaluation.
4. When input is all zeros, the variable becomes empty after the loop and is explicitly set to `0`.
5. Only **after normalization** does `$((number + 1))` execute.

This is an illustrative pattern for **non-negative** numbers. If you must support negative numbers, large numbers, or floating-point values, expand the validation policy and choose an appropriate tool or numeric type. Do not use this sample pattern as-is for financial data or arbitrary-precision integers.

### Bash Can Use `10#`, Yet Validation Is Still Necessary

In Bash, once `raw` is verified to contain only non-empty digits, `$((10#$raw))` forces base-10 interpretation. However, that prefix **does not handle** negative, empty, out-of-range, or expression-injected values, and it is not POSIX. For scripts that must run under `sh`, stripping leading `0`s as shown above is more portable.

## 11. Division by `0`, Value Ranges, and Evaluation Errors

Before using `/` or `%`, check the divisor:

```sh
total=42
divisor=6

if [ "$divisor" -eq 0 ]; then
    printf 'Khong the chia cho 0\n' >&2
    exit 2
fi

quotient=$((total / divisor))
remainder=$((total % divisor))
printf 'Thuong=%s; Du=%s\n' "$quotient" "$remainder"
```

Output:

```text
Thuong=7; Du=0
```

This example assumes `total` and `divisor` are already initialized with valid integers. If the divisor comes from user input, **validate numeric syntax first** before using `-eq`, `/`, or `%`. Dividing by `0` in arithmetic expansion is a shell error and can terminate the script depending on context and interpreter; never rely on an invalid arithmetic evaluation to fail softly and continue.

### Overflow and Overly Large Values

POSIX does not promise 64-bit integers on every implementation, nor does it define one universal rule you can depend on for all overflow cases. Bash typically uses fixed-width integers and does not automatically promote to arbitrary-precision integers.

If computed quantities can exceed those bounds, choose a tool with an appropriate numeric range. For currency or ratios needing decimal precision, define units, rounding rules, and numeric types rather than applying `$((...))` indiscriminately.

## 12. Combining Arithmetic Expansion with Loops

A practical use of arithmetic is counting iterations of work.

```sh
#!/bin/sh

attempt=0
max_attempts=3

while [ "$attempt" -lt "$max_attempts" ]; do
    attempt=$((attempt + 1))
    printf 'Lan thu %s tren %s\n' "$attempt" "$max_attempts"

    # This exercise only prints attempt numbers;
    # it does not make network calls or perform actual retry tasks.
done
```

Output:

```text
Lan thu 1 tren 3
Lan thu 2 tren 3
Lan thu 3 tren 3
```

Flow:

- Both variables are initialized before calculation.
- `[ "$attempt" -lt "$max_attempts" ]` uses `test` with an integer comparison operator.
- `attempt=$((attempt + 1))` increments the counter using POSIX syntax.
- `printf` prints the quoted values.

**Do not confuse:** `$((...))` evaluates a value; it is not a `while` conditional syntax and does not loop by itself. The `while` construct runs a test command whose exit code determines whether iteration continues.

## 13. Using Arithmetic for Percentages and Integer Budgets

Suppose a program processes `18` out of `24` tasks. An integer percentage can be calculated as:

```sh
completed=18
total=24

if [ "$total" -le 0 ]; then
    printf 'Tong phai lon hon 0\n' >&2
    exit 2
fi

percent=$((completed * 100 / total))
printf 'Progress=%s%%\n' "$percent"
```

The output is `Progress=75%`.

**Note on rounding:** Integer arithmetic discards fractional parts. If `1` out of `3` tasks completes, `1 * 100 / 3` gives `33`, not `33.333...`. This calculation is suitable only when the application accepts **truncated integer** percentages.

To round positive numbers to the nearest integer by adding half the divisor before dividing:

```sh
completed=1
total=3

# Only applies when total > 0, completed >= 0, and product does not overflow.
rounded=$(((completed * 100 + total / 2) / total))
printf 'Rounded=%s%%\n' "$rounded"
```

This example produces `33`. That trick applies conditionally to **non-negative numbers**; for negative numbers, rounding rules differ and must be specified clearly before writing expressions.

Also watch for overflow in `completed * 100` if counts are very large: reordering operations may reduce one risk while altering precision. For critical reporting, use an appropriate arithmetic language/library and test boundary cases.

## 14. Arithmetic Expansion and Quoting

The result of `$((...))` is an integer value substituted into the command. Wrapping it in double quotes is a consistent habit when passing data to commands:

```sh
count=4
printf 'Count=%s\n' "$((count + 1))"
```

For simple integer values, arithmetic expansion results do not produce glob filenames or strings with spaces like arbitrary text variables. Still, double quotes clarify intent: **this is a single argument**.

Single quotes block arithmetic expansion:

```sh
printf '%s\n' '$((2 + 3))'
printf '%s\n' "$((2 + 3))"
```

Output:

```text
$((2 + 3))
5
```

Likewise, arithmetic expansion can appear in an assignment or in a tool argument:

```sh
a=3
b=5
sum=$((a + b))
printf '%s\n' "$sum"
```

Never assemble expressions from untrusted data and ask the shell to evaluate them as code. Quoting protects argument boundaries **at the command invocation layer**; it does not turn an unvalidated arithmetic expression into safe input.

## 15. Relationship to `expr`, `test`, and Other Tools

Before `$((...))` became widespread, shell scripts often used the `expr` utility:

```sh
expr 2 + 3
expr 2 \* 3
```

`expr` is a separate tool with its own operator syntax and argument rules, distinct from arithmetic expansion. The `*` is escaped in the example to prevent the shell from globbing it. **`expr` can return exit code `1` when the expression evaluates to `0` or an empty string**, which does not mean a syntax error. Therefore, do not convert `$((...))` examples into `expr` blindly without accounting for stdout and exit-status differences.

| Need | Approach |
| --- | --- |
| Integer add/subtract/multiply/divide inside POSIX `sh` | `$((...))` |
| Integer conditional check in `if` | `[ "$a" -lt "$b" ]` or `test` |
| Bash script needing Bash-specific arithmetic syntax | `((...))`, `[[ ... ]]`, or Bash extensions, clearly marked as Bash |
| Floating-point / decimal precision | `awk`, `bc`, or an appropriate language/numeric library |
| Integers exceeding shell integer width | Tool/numeric type with explicit range bounds, per task |

### Exit Code Is Not the Arithmetic Result

Example:

```sh
value=$((1 - 1))
printf 'Value=%s\n' "$value"
```

`value` equals `0`; that does not mean the assignment failed. In Bash, the **arithmetic command** `((1 - 1))` returns exit status `1` per its own rules; POSIX arithmetic expansion `$((1 - 1))` simply produces the value `0` for an assignment or argument. Distinguishing the **computed value** from the **command's exit code** is essential when writing scripts with `set -e` or pipelines.

## 16. What Does Bash Add Beyond POSIX Arithmetic?

Bash supports several convenient extensions and syntaxes:

| Feature | Bash Syntax | Should It Be Used in `#!/bin/sh` Scripts? |
| --- | --- | --- |
| Exponentiation | `$((2 ** 5))` | No; `**` is not universal POSIX arithmetic. |
| C-style increment/decrement | `((count++))`, `((--count))` | No; `((...))` and increment/decrement forms are not portable across all `sh`. |
| Arithmetic test command | `if ((count > 0)); then ...` | No; use `test` when POSIX portability is needed. |
| Arbitrary base | `$((2#1010))`, `$((10#08))` | No; Bash extension. |
| Arithmetic comparisons as expression | `$((a > b))` | Comparison/logical operators exist in POSIX-style arithmetic, yet input validation is still required. |

Bash-only example:

```bash
#!/usr/bin/env bash

count=3
power=$((2 ** count))
printf '2^%s=%s\n' "$count" "$power"
```

The output is `2^3=8`. If the script must run under `/bin/sh`, rewrite using POSIX-supported operations; never simply change the shebang to `#!/bin/sh` and assume Bash-specific syntax still works.

### Variable Data Inside Bash Arithmetic Must Be Treated as Evaluable Expressions

Bash evaluates variables in arithmetic contexts more broadly than a simple decimal string-to-integer parse. Consequently, unvalidated input can contain non-numeric strings or syntax causing unexpected evaluation. **Never treat `$((user_input))` as a safe integer parser**.

The proper flow is to define the allowed domain (such as non-negative integers with a length bound), validate characters, normalize the base, and only then compute, as shown in Section 10. Never use `eval` to compensate for malformed data.

## 17. PowerShell: Arithmetic Operators Do Not Use `$((...))`

PowerShell has its own expression language and does not use POSIX arithmetic expansion to add numbers. Example:

```powershell
$count = 4
$next = $count + 1
Write-Output "Next: $next"
```

The output is `Next: 5`. In PowerShell, variables keep the `$` prefix inside expressions, and data types affect operation results.

### Division Is an Easy-to-Miss Difference

```powershell
Write-Output (7 / 2)
Write-Output ([math]::Truncate(7 / 2))
Write-Output ([math]::Pow(2, 3))
```

Typical output:

```text
3.5
3
8
```

`7 / 2` in PowerShell yields the floating-point result `3.5`, unlike POSIX shell integer division `$((7 / 2))`. `[math]::Truncate(...)` illustrates truncating toward `0` when that matches requirements. With large numbers, numeric types and type-coercion rules matter; choose the approach suited to the application.

### Comparisons in PowerShell Also Differ

```powershell
$a = 3
$b = 5

if ($a -lt $b) {
    Write-Output 'a is smaller'
}
```

PowerShell uses `-lt`, `-gt`, `-eq`, and so on in standard conditionals. Never copy POSIX `sh`'s `[ "$a" -lt "$b" ]` or Bash's `(( ... ))` directly into PowerShell.

| Task | POSIX `sh` | PowerShell |
| --- | --- | --- |
| Add two numbers | `sum=$((a + b))` | `$sum = $a + $b` |
| Divide `7` by `2` | `$((7 / 2))` → `3` | `7 / 2` → `3.5` |
| Increment a variable | `count=$((count + 1))` | `$count += 1` |
| Compare inside `if` | `[ "$a" -lt "$b" ]` | `if ($a -lt $b) { ... }` |
| Exponentiation | Requires an external or custom solution outside basic POSIX operators | `[math]::Pow(2, 3)` |

When writing cross-OS scripts, first determine the **executing shell**. PowerShell on Linux still uses **PowerShell syntax**; it does not turn into Bash syntax just because it runs on a Unix-like system.

## 18. Common Errors and How to Diagnose Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `$((7 / 2))` gives `3`, not `3.5` | Integer arithmetic. | Use a floating-point tool/type when fractions are needed. |
| `08` causes an arithmetic error in Bash | Leading `0` triggers octal interpretation in Bash. | Validate input and normalize to decimal; use `10#` only when strictly running Bash. |
| `((count++))` halts Bash script under `set -e` | Arithmetic command returns status `1` when expression value is `0`. | Use `count=$((count + 1))` for explicit assignment. |
| Division or modulo with divisor `0` | Mathematical error in arithmetic expansion. | Validate the divisor before computing. |
| `#!/bin/sh` script errors on `(( ... ))` | Arithmetic command syntax is Bash/ksh, not POSIX. | Use `x=$((x + 1))` and `[ ... ]`. |
| Misspelled variable still produces confusing output | Unset variables and shell evaluation can hide errors. | Initialize and validate variables before use; consider `set -u` with proper awareness. |
| Large numbers yield wrong results | Overflow due to finite integer range. | Bound inputs and pick another arithmetic tool. |
| Input `'1 + 2'` gets evaluated as an expression | Unvalidated data placed in arithmetic context. | Accept only allowed numeric formats; never evaluate user expressions. |
| Output shows `0` but CI step fails | Likely `expr` or Bash `((...))` returning status `1`. | Distinguish stdout, arithmetic value, and command exit status. |

A reliable diagnostic sequence is: **check the running shell → inspect input and numeric type → check division/parentheses/base → inspect exit code and stderr**. Do not jump straight to more complex commands when only input validation is missing.

## 19. Practice Exercises

### Exercise 1 — Precedence

Predict:

```sh
printf '%s\n' "$((4 + 2 * 3))"
printf '%s\n' "$(((4 + 2) * 3))"
```

**Answer:** `10` then `18`. Multiplication has higher precedence than addition; parentheses override the order.

### Exercise 2 — Integer Division

```sh
a=19
b=4
printf 'Q=%s R=%s\n' "$((a / b))" "$((a % b))"
```

**Answer:** `Q=4 R=3`. The identity `19 = 4 * 4 + 3` holds for these two positive integers.

### Exercise 3 — Arithmetic Expansion or Command Execution?

```sh
printf '<%s>\n' '$((3 + 2))'
printf '<%s>\n' "$((3 + 2))"
printf '<%s>\n' "$(printf 5)"
```

**Answer:** `<$((3 + 2))>`, `<5>`, and `<5>`, respectively. The second line is arithmetic expansion; the third is command substitution.

### Exercise 4 — Fix a Counter for POSIX `sh`

A script uses:

```bash
count=0
((count++))
```

**Question:** How do you rewrite this in a POSIX-compatible way without depending on the arithmetic command's special exit status?

**Answer:**

```sh
count=0
count=$((count + 1))
```

### Exercise 5 — Data with Leading `0`s

**Question:** In Bash, why does `$((010))` differ from `$((10))`? How should you handle input `0008` to compute decimal reliably in a POSIX script?

**Answer:** `010` is octal notation (evaluating to `8`) in Bash. For input `0008`, validate digits only, enforce a length limit, strip leading `0`s, and compute on `8`; the script in Section 10 can be used.

### Exercise 6 — Value vs. Exit Status

**Question:** Why does `x=$((1 - 1))` not carry the same exit-status meaning as the Bash statement `((1 - 1))`?

**Answer:** The first is an assignment of the arithmetic expansion value `0`. The second is a Bash arithmetic **command**, which returns exit status `1` because the expression evaluates to `0`.

### Exercise 7 — Division Rules Across Shells

**Question:** How is `7 / 2` handled differently between POSIX arithmetic expansion and PowerShell?

**Answer:** POSIX shells yield integer `3` via `$((7 / 2))`; PowerShell yields floating-point `3.5` via `7 / 2`.

### Exercise 8 — Safe Script Design

A script receives a `RETRIES` parameter from the user and wants to increment it by `1`. Someone proposes:

```sh
result=$((RETRIES + 1))
```

**Question:** Why is this not safe code if `RETRIES` has not been validated?

**Answer:** Input might be unset, empty, contain letters or another expression, be parsed in an unintended base, or overflow integer bounds. Define the allowed range, validate digits, normalize, and bound length before computing.

## 20. Summary

**Arithmetic expansion `$((...))`** is the shell mechanism for evaluating an **integer expression** and substituting it where data is expected. It differs from `$(...)` (executing a command to capture stdout), `[ ... ]`/`test` conditionals, and Bash's standalone arithmetic command `((...))`.

When using it in scripts, keep these principles in mind:

- **Initialize variables and validate inputs before computing.**
- **Use grouping parentheses** to express evaluation order explicitly; remember `/` is integer division.
- **Check for a nonzero divisor**, bound numeric magnitude, and strip/normalize leading `0`s to avoid base errors.
- **Distinguish computed values from command exit codes**, especially under `set -e`.
- **Match syntax to the shell**: POSIX `$((...))` for common integer math; Bash has its own extensions; PowerShell uses different expressions and numeric types.

Mastering arithmetic expansion lets you manage loop counters, limit checks, configuration handling, progress tracking, and pipeline calculations clearly, testably, and safely.
