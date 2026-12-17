# Distinguishing Unset Variables, Empty Values, and Default Values

> **Chapter:** Variables and Scope
>
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Master the command-line environment through shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practice scripting, process control, PATH configuration, and distinguishing Bash from PowerShell for safe, verifiable automation.

When a script reads an `APP_PORT` variable, there are at least three situations to distinguish: the variable is **unset**, the variable is **set to an empty string**, or the variable **contains a specific value**. A script may also specify a **default value** to use when no suitable configuration is supplied. Merging all these situations into "the variable has no value" causes programs to pick the wrong configuration, ignore values intentionally left blank by the user, or mask operational errors.

This lesson covers variable states, default-value rules, and checks per shell, focusing on **Bash** and **PowerShell**. The examples operate only on test variables in the current session or a child process.

## 1. Learning objectives

After this lesson, you can:

1. Distinguish an *unset* variable, an *empty string*, a non-empty string, and a *default/fallback* value.
2. Use Bash parameter expansion operators: `-`, `:-`, `=`, `:=`, `?`, `:?`, `+`, and `:+`.
3. Check for variable existence without conflating an empty variable with an unset one.
4. Understand how `set -u`, `export`, and process scope affect reading variables.
5. Distinguish a non-existent variable, `$null`, and an empty string in PowerShell; choose the appropriate default-value pattern.
6. Write clear script configuration steps with validation and compatibility for the target shell.

## 2. Three basic states and what "default" means

Consider a variable named `MODE` in a Bash session:

| Situation | Example command | Interpretation |
| --- | --- | --- |
| **Unset** | `unset MODE` | `MODE` has no value to expand in the shell under normal rules. |
| **Set but empty** | `MODE=''` | The variable exists with a 0-character string value. |
| **Set to a non-empty value** | `MODE='production'` | The variable holds the string `production`. |

**A default value is not an inherent state of a variable.** It is a **rule applied by the script or application** when the input satisfies a given condition. For example:

- "If `MODE` is unset, use `development`."
- "If `MODE` is unset **or** empty, use `development`."
- "If `MODE` is missing or empty, report an error because it is required configuration."

These three rules produce different outcomes. The script author must decide which reflects the requirement rather than picking a familiar syntax automatically.

### Values easily misunderstood

```text
MODE is unset           -> unset
MODE=''                 -> empty (0 characters)
MODE=' '                -> a single space, not empty
MODE='0'                -> a single character "0", not empty
MODE='false'            -> the string "false", not empty
MODE='development'      -> a specific string
```

A shell does not automatically infer that the string `false` means Boolean `false` for every program. When a value comes from an environment variable, it is usually a **string**, and the application must define how to interpret it.

## 3. Bash: checking unset and empty variables

In Bash, `unset NAME` removes the variable's value, whereas `NAME=''` assigns an empty string. To inspect them, do not simply print the variable to the screen: both situations can print a blank line.

```bash
# Safe example: uses only lesson practice variable names.
unset DEMO_VALUE
if [[ -v DEMO_VALUE ]]; then
    printf 'DEMO_VALUE has a value assigned\n'
else
    printf 'DEMO_VALUE is unset\n'
fi

DEMO_VALUE=''
if [[ -v DEMO_VALUE ]]; then
    printf 'DEMO_VALUE is set, possibly empty\n'
fi

if [[ -z "$DEMO_VALUE" ]]; then
    printf 'String length is 0\n'
fi

DEMO_VALUE='ready'
if [[ -n "$DEMO_VALUE" ]]; then
    printf 'Non-empty string: %s\n' "$DEMO_VALUE"
fi
```

Here:

- `[[ -v DEMO_VALUE ]]` checks whether the Bash variable has an assigned value; for regular scalar variables, this distinguishes `unset` from an empty string.
- `[[ -z "$DEMO_VALUE" ]]` checks whether **string length is 0**; if the variable is unset and missing-variable error mode is off, it also evaluates to true.
- `[[ -n "$DEMO_VALUE" ]]` checks whether **string length is greater than 0**.

Do not rely solely on `-z` when the business rule is "did the user supply this variable or not?". Under `set -u`, directly reading `"$DEMO_VALUE"` when the variable is unset can abort the script with an *unbound variable* error; the next section explains how to check safely.

### Detecting whether a variable is set via parameter expansion

Bash supports the `+` operator in parameter expansion syntax:

```bash
unset DEMO_VALUE
printf 'Unset marker: <%s>\n' "${DEMO_VALUE+x}"

DEMO_VALUE=''
printf 'Empty marker: <%s>\n' "${DEMO_VALUE+x}"

DEMO_VALUE='ready'
printf 'Nonempty marker: <%s>\n' "${DEMO_VALUE+x}"
```

The output is `<>`, `<x>`, and `<x>`, respectively. The `x` is just a **marker value chosen by the author**: it appears whenever the parameter is set, even if its actual string is empty.

```mermaid
flowchart TD
    A["Read MODE configuration"] --> B{"Is the variable set?"}
    B -->|No| C["State: unset"]
    B -->|Yes| D{"Is string length 0?"}
    D -->|Yes| E["State: empty"]
    D -->|No| F["State: nonempty"]
    C --> G["Apply configuration policy"]
    E --> G
    F --> G
```

## 4. Bash: the two most easily confused default operators

Bash lets you provide a fallback **only when the variable is unset**, or **when the variable is unset or empty**.

```bash
# Use fallback when MODE is unset.
printf '%s\n' "${MODE-development}"

# Use fallback when MODE is unset OR has an empty string.
printf '%s\n' "${MODE:-development}"
```

The difference lies in the colon `:`:

| State of `MODE` | `${MODE-development}` | `${MODE:-development}` |
| --- | --- | --- |
| Unset / `unset MODE` | `development` | `development` |
| `MODE=''` | Empty string | `development` |
| `MODE='production'` | `production` | `production` |

**Without colon**: checks whether the variable is **unset**. **With colon**: checks whether it is **unset or set to an empty string**.

Both expressions only return an expanded string; they **do not assign a new value to `MODE`**.

### Experiment testing all three states

```bash
#!/usr/bin/env bash

show() {
    printf 'No colon: <%s> | With colon: <%s>\n' \
        "${MODE-development}" "${MODE:-development}"
}

unset MODE
show

MODE=''
show

MODE='production'
show
```

Expected output:

```text
No colon: <development> | With colon: <development>
No colon: <> | With colon: <development>
No colon: <production> | With colon: <production>
```

> **Note:** `${MODE:-development}` is not PowerShell syntax; make sure you identify the right shell before using it.

## 5. Bash: the full family of related operators

For a scalar variable `X` and sample string `fallback` or `alternative`, Bash offers the following variants:

| Syntax | When does the part after the operator apply? | Reassigns `X`? |
| --- | --- | --- |
| `${X-fallback}` | Only when `X` is unset. | No. |
| `${X:-fallback}` | When `X` is unset **or** empty. | No. |
| `${X=fallback}` | Only when `X` is unset. | **Yes**, assigns `fallback` to `X`. |
| `${X:=fallback}` | When `X` is unset **or** empty. | **Yes**, assigns `fallback` to `X`. |
| `${X?message}` | Errors when `X` is unset. | No. |
| `${X:?message}` | Errors when `X` is unset **or** empty. | No. |
| `${X+alternative}` | Outputs `alternative` if `X` is set (even if empty). | No. |
| `${X:+alternative}` | Outputs `alternative` if `X` is set **and non-empty**. | No. |

For certain special parameters (such as positional parameters), the `=`/`:=` assignment forms cannot be used like ordinary variable assignments. The table focuses on **assignable scalar variables** in Bash.

### Output table with and without the colon

To remember the `+` and `:+` operators easily:

| State of `X` | `${X+yes}` | `${X:+yes}` |
| --- | --- | --- |
| Unset | Empty | Empty |
| `X=''` | `yes` | Empty |
| `X='abc'` | `yes` | `yes` |

And the `?`, `:?` operators for validating required inputs:

| State of `X` | `${X?required}` | `${X:?required}` |
| --- | --- | --- |
| Unset | Error | Error |
| `X=''` | Valid, returns empty string | Error |
| `X='abc'` | Returns `abc` | Returns `abc` |

When Bash runs a non-interactive script, parameter expansion errors like these usually abort the script. In an interactive session, the shell may continue accepting commands after printing the error message; do not infer from that that an automated script will continue running.

## 6. Use a default temporarily or store it in the variable?

Compare:

```bash
unset RETRIES

# Use the fallback value for this command only.
printf 'Displayed value: %s\n' "${RETRIES:-3}"
if [[ -v RETRIES ]]; then
    printf 'RETRIES has a value\n'
else
    printf 'RETRIES is still unset\n'
fi

# Assign into the variable if unset or empty.
: "${RETRIES:=3}"
printf 'RETRIES after default assignment: %s\n' "$RETRIES"
```

The leading colon command `:` is a **no-op builtin**, yet argument expansions are still processed by Bash before execution. Thus `: "${RETRIES:=3}"` is a common idiom to ensure a variable has been assigned a default value.

Distinguish two needs:

- **Use fallback for a single computation:** `${RETRIES:-3}` preserves the original value, useful if you do not want to mutate session state.
- **Normalize a variable for subsequent steps:** `${RETRIES:=3}` records the value so later commands use a defined value.

**Do not assign defaults to every variable.** Parameters such as a deployment path or production environment name should require explicit input, because picking a wrong default could make the script operate on the wrong target.

### Requiring user-supplied configuration

```bash
#!/usr/bin/env bash

# Do not print sensitive contents; only require the variable to exist and be non-empty.
: "${DEPLOY_TARGET:?DEPLOY_TARGET must be set and non-empty}"

printf 'Confirmed non-empty deployment target name\n'
```

When the variable is invalid, Bash displays the error message and a non-interactive script stops before reaching the next statement. The example only prints a confirmation and does not deploy anything. For parameters that should **allow empty values but must not be missing**, consider the `${DEPLOY_TARGET?message}` variant or an explicit check.

## 7. Unset variables and `set -u` in Bash

`set -u` (or `set -o nounset`) makes Bash raise an error when expanding many unset variables via direct lookup. This mode helps catch misspelled variable names in scripts, though it also requires handling optional variables carefully.

```bash
#!/usr/bin/env bash
set -u

unset OPTIONAL_LABEL

# Reading "$OPTIONAL_LABEL" directly fails when unset.
# Instead, provide an explicit fallback:
printf 'Label: <%s>\n' "${OPTIONAL_LABEL-}"

if [[ -v OPTIONAL_LABEL ]]; then
    printf 'Variable is set\n'
else
    printf 'Variable is unset\n'
fi

# Use a default only when unset or empty.
printf 'Display label: <%s>\n' "${OPTIONAL_LABEL:-none}"
```

Note that `set -u` is a mechanism of **Bash** and shells supporting the corresponding option, not general PowerShell syntax. Under `nounset`, use `${VAR-}` or `${VAR:-}` for optional variables instead of disabling error checking across the entire script just because one variable might be absent.

### Passing positional arguments encounters the same issue

In a Bash script, `$1` is the first positional parameter. If the script receives no arguments, reading `"$1"` under `set -u` can raise an error. You can write:

```bash
#!/usr/bin/env bash
set -u

# Missing argument or empty first argument both use guest.
name="${1:-guest}"

# '-' without ':' falls back only when the argument is missing.
first_arg="${1-guest}"

printf 'Name=%s | First=%s\n' "$name" "$first_arg"
```

If you run `bash demo.sh ""`, the first argument is **present but empty**: `name` is `guest`, whereas `first_arg` is the empty string.

## 8. Scope of shell variables and environment variables

A variable in Bash does not automatically become an environment variable of child processes. For a child program to receive a value, you generally need `export` or a per-command environment assignment.

```bash
#!/usr/bin/env bash

unset DEMO_FLAG

# The line below checks inside a child Bash: the variable has not been passed.
bash -c 'printf "Child before export: <%s>\n" "${DEMO_FLAG-unset}"'

DEMO_FLAG=''
export DEMO_FLAG

# The variable is in the environment with an empty string value.
bash -c '
    if [[ -v DEMO_FLAG ]]; then
        printf "Child after export: set, value=<%s>\n" "$DEMO_FLAG"
    else
        printf "Child after export: unset\n"
    fi
'

unset DEMO_FLAG

bash -c 'printf "Child after unset: <%s>\n" "${DEMO_FLAG-unset}"'
```

Expected output:

```text
Child before export: <unset>
Child after export: set, value=<>
Child after unset: <unset>
```

**Key difference:** `export DEMO_FLAG=''` provides an environment variable **with a name and an empty string value** to the child Bash, whereas `unset DEMO_FLAG` removes that variable from the inherited environment under normal conditions.

An application reading environment variables may handle these two cases differently. For instance, a rule like "if the variable does not exist, use the system value" differs from "the user intentionally set it empty to disable the feature". Always verify the application's configuration contract rather than assuming empty and missing are always equivalent.

### Process-level scope

```mermaid
flowchart TD
    P["Parent Bash: exported APP_MODE=''"] -->|Spawns child process| C["Child Bash receives APP_MODE=''"]
    C -->|Changes APP_MODE='debug'| M["Value in child process changes"]
    M -.-> N["Parent Bash still keeps APP_MODE=''"]
    P -->|unset APP_MODE afterward| U["Changes only parent Bash environment and future child processes"]
```

Each process has its own environment at creation time, which can be modified inside that process. A normal child process **does not modify** variables in the parent shell. In addition, Bash has `local` variables in functions and its own scope rules; this is separate from whether a variable is `export`ed to child processes.

### Do not test with system control variables unnecessarily

When practicing, use `DEMO_*` or custom names; **do not set variables like `PATH`, `HOME`, or secret-holding variables to empty**. For example, `PATH=''` can prevent the shell from finding external programs by name. Printing passwords or tokens directly via `printf` can also expose them in the terminal or CI logs.

## 9. PowerShell: non-existent, `$null`, and empty string

PowerShell differs from Bash in an important way: variables can hold objects and the special value **`$null`**. Separate three questions:

1. **Has the variable been created in the scope being checked?**
2. **If yes, is its value `$null`?**
3. **If it is a string, is its length 0?**

A PowerShell variable that **does not exist** normally yields `$null` when read in default mode, yet a variable that **exists and was assigned `$null`** also yields `$null`. Therefore, checking `$null -eq $value` alone is **insufficient** to prove a variable has not been declared.

### Observing with `Get-Variable`

```powershell
# Example in the same PowerShell scope, using test variables only.
Remove-Variable -Name DemoValue -Scope Local -ErrorAction SilentlyContinue

$found = Get-Variable -Name DemoValue -Scope Local -ErrorAction SilentlyContinue
Write-Output "Variable exists initially? $($null -ne $found)"

$DemoValue = ''
$found = Get-Variable -Name DemoValue -Scope Local -ErrorAction SilentlyContinue
Write-Output "After assigning empty, variable exists? $($null -ne $found)"
Write-Output "Is empty string? $($DemoValue -ceq '')"

$DemoValue = $null
$found = Get-Variable -Name DemoValue -Scope Local -ErrorAction SilentlyContinue
Write-Output "After assigning null, variable exists? $($null -ne $found)"
Write-Output "Value is null? $($null -eq $DemoValue)"
```

Logical results:

| PowerShell scenario | Found by `Get-Variable -Scope Local`? | Value compared to `$null` | Compared to `''` |
| --- | --- | --- | --- |
| `DemoValue` not created | No | Reading an absent variable usually yields `$null` in normal mode. | Do not use this comparison result to conclude the variable exists. |
| `$DemoValue = ''` | Yes | Not `$null`. | Equal to empty string. |
| `$DemoValue = $null` | Yes | Equal to `$null`. | Not synonymous with empty string. |
| `$DemoValue = 'ready'` | Yes | Not `$null`. | Not equal to empty string. |

In PowerShell, `Get-Variable` can search across scopes; `-Scope Local` in the example checks the **current scope**. If you intentionally want to pick up a variable inherited from a parent scope, design the lookup scope accordingly.

**Strict mode:** When `Set-StrictMode` is enabled, reading an uninitialized variable raises an error instead of returning `$null`. Use `Get-Variable ... -ErrorAction SilentlyContinue` to check existence when needed, rather than directly reading a variable that may not exist.

### Do not use Boolean truthiness to guess "no value"

```powershell
$value = 0

if (-not $value) {
    Write-Output 'False-like value'
}
```

This condition evaluates to true for the number `0`, even though `0` is a **valid value**. The same applies to `$false`. When designing configuration, "a value that coerces to Boolean false" differs from "variable was not supplied" and from "empty string".

## 10. PowerShell: using default values

### 10.1. The `??` operator: falls back only on `$null`

PowerShell 7 and later support the *null-coalescing* operator:

```powershell
$name = $null
$displayName = $name ?? 'guest'
Write-Output $displayName   # guest

$name = ''
$displayName = $name ?? 'guest'
Write-Output "[$displayName]"  # [] (empty string is preserved)

$name = 'An'
$displayName = $name ?? 'guest'
Write-Output $displayName   # An
```

`??` uses the right-hand value **when the left-hand value is `$null`**. It does not treat an empty string as `$null`. With an uncreated variable, reading the left-hand operand is also subject to StrictMode, so if you need to distinguish **declared vs. undeclared**, check existence first.

PowerShell 7 also provides `??=` to assign a default when the left-hand value is `$null`:

```powershell
$retries = $null
$retries ??= 3
Write-Output $retries  # 3

$retries = 0
$retries ??= 3
Write-Output $retries  # 0, because 0 is not null
```

**Compatibility:** Windows PowerShell 5.1 **does not support** `??` or `??=`. When a script must run on PowerShell 5.1, use a standard `if` statement.

### 10.2. When both `$null` and empty strings need a fallback

For configuration defined as a string, use .NET string methods:

```powershell
$name = ''

if ([string]::IsNullOrEmpty($name)) {
    $displayName = 'guest'
} else {
    $displayName = $name
}

Write-Output $displayName
```

`IsNullOrEmpty` returns true for `$null` or `''`. If the business rule treats whitespace-only strings as invalid, use `[string]::IsNullOrWhiteSpace($name)`.

Example:

| Value of `$name` | `$name ?? 'guest'` on PowerShell 7+ | `IsNullOrEmpty` |
| --- | --- | --- |
| `$null` | `guest` | `True` |
| `''` | Empty | `True` |
| `' '` | Single space | `False` |
| `'0'` | `0` | `False` |

Which check is correct depends on the **meaning of the configuration field**, not just syntax.

### 10.3. Parameter default values and whether the caller passed an argument

In PowerShell, a function can declare a default value for a parameter:

```powershell
function Show-Mode {
    param(
        [AllowEmptyString()]
        [string] $Mode = 'development'
    )

    if ($PSBoundParameters.ContainsKey('Mode')) {
        Write-Output "Caller passed Mode=[$Mode]"
    } else {
        Write-Output "Caller did not pass Mode; using [$Mode]"
    }
}

Show-Mode
Show-Mode -Mode ''
Show-Mode -Mode 'production'
```

Here `$PSBoundParameters.ContainsKey('Mode')` indicates whether the caller **explicitly supplied an argument for the parameter** in the function call. That is a different question from checking `$null` or an empty string. The `[AllowEmptyString()]` attribute in the example makes it explicit that an empty string is an intentional input.

## 11. Environment variables in PowerShell: version and OS impact

Regular PowerShell variables like `$DemoValue` are not the same as environment variables like `$env:DEMO_VALUE`:

```powershell
# Regular PowerShell variable
$DemoValue = 'local'

# Process environment variable
$env:DEMO_VALUE = 'environment'

Write-Output $DemoValue
Write-Output $env:DEMO_VALUE
```

The value in `$env:DEMO_VALUE` can be inherited by child processes when PowerShell spawns them, whereas regular `$DemoValue` is not passed through the environment variable mechanism.

To check whether an environment variable entry exists in the `Env:` provider, use:

```powershell
if (Test-Path -LiteralPath 'Env:DEMO_VALUE') {
    Write-Output 'DEMO_VALUE entry exists in Env: provider'
} else {
    Write-Output 'DEMO_VALUE entry not found in Env: provider'
}

# Inspect test info only; do not print secrets.
Get-Item -LiteralPath 'Env:DEMO_VALUE' -ErrorAction SilentlyContinue
```

**Note on empty strings:** Behavior around storing an environment variable with the value `''` versus **deleting the variable from the environment** differs across PowerShell versions and platforms; do not assume `$env:DEMO_VALUE = ''` always has identical semantics in Windows PowerShell 5.1 and modern PowerShell. If an application must distinguish "missing" from "empty" at the process level, check with `Test-Path Env:...` and test on the exact target version and platform.

On Windows, the process environment can differ from environment settings persisted at the user or machine scope. Modifying a variable in the current PowerShell session does not permanently update environment variables for other sessions.

## 12. Notes when using CMD and batch files on Windows

CMD has syntax different from both Bash and PowerShell:

```bat
@echo off
set "DEMO_MODE=production"
echo %DEMO_MODE%

set "DEMO_MODE="
if defined DEMO_MODE (
    echo DEMO_MODE defined
) else (
    echo DEMO_MODE not defined
)
```

In CMD, `set "DEMO_MODE="` generally **deletes the variable** rather than creating an empty-valued environment variable the way the Bash example does. `if defined` checks whether a variable is defined in the CMD environment. `%DEMO_MODE%` follows parse-time expansion rules; inside command blocks and loops, results can mislead newcomers if *delayed expansion* is not considered.

Therefore, do not copy Bash's `${X:-default}` table or PowerShell's `??` into batch scripts. When writing workflows for Windows, clearly determine whether a script is **CMD/batch** or **PowerShell**.

## 13. Practical configuration pattern: when to keep empty vs. when to default

Suppose a command-line application accepts three variables:

| Variable | Meaning | Desired rule |
| --- | --- | --- |
| `APP_LABEL` | Display label in reports. | If not supplied, use `service`; if supplied as empty, **keep empty** so no label is shown. |
| `APP_PORT` | Test port, numeric string. | If missing or empty, use `8080`; any provided value must be validated. |
| `DEPLOY_TARGET` | Deployment environment name. | **Must** be provided and non-empty; never choose a deployment target automatically. |

Bash script illustrating how to express all three policies:

```bash
#!/usr/bin/env bash
set -u

# APP_LABEL='' is a valid choice and is preserved.
app_label="${APP_LABEL-service}"

# Missing or empty both use the default value.
app_port="${APP_PORT:-8080}"

# A required parameter; clear error if missing or empty.
: "${DEPLOY_TARGET:?A non-empty DEPLOY_TARGET must be provided}"

# Validate APP_PORT contains digits only and is within a valid range.
if [[ ! "$app_port" =~ ^[0-9]+$ ]]; then
    printf 'APP_PORT must be a positive integer string\n' >&2
    exit 2
fi

# Parse in base 10 to check range, avoiding special interpretations.
if (( 10#$app_port < 1 || 10#$app_port > 65535 )); then
    printf 'APP_PORT must be in range 1..65535\n' >&2
    exit 2
fi

printf 'Label=<%s>, port=%s\n' "$app_label" "$app_port"
printf 'Confirmed non-empty deployment target name\n'
```

The illustrative commands **only validate and print non-sensitive configuration**—they do not open ports or deploy any application. To prevent input from being misinterpreted, digit validation occurs before arithmetic evaluation. For very long values, Bash arithmetic expressions have integer representation limits; in real systems, bound input length before numeric conversion.

**Note on whitespace:** `DEPLOY_TARGET='   '` is a **non-empty** string, so `:?` does not reject it. If the rule requires at least one non-whitespace character, add a dedicated check rather than assuming "non-empty" always equals "valid".

### Two classic mistakes when using fallbacks

**Mistake 1 — Overwriting an intentional empty value**

```bash
APP_LABEL=''
label="${APP_LABEL:-service}"
# label = 'service', even though the user intentionally passed an empty string.
```

If the specification allows an empty value to hide the label, use `${APP_LABEL-service}`.

**Mistake 2 — Masking missing required configuration**

```bash
unset DEPLOY_TARGET
target="${DEPLOY_TARGET:-production}"
# Script could silently pick production without user confirmation.
```

If the deployment target is required data, it is better to **fail with an error** using `${DEPLOY_TARGET:?message}` and require the workflow to provide the target explicitly.

## 14. Common mistakes when reading and comparing variables

| Mistake | Why is it risky/wrong? | How to handle it |
| --- | --- | --- |
| Running only `echo "$X"` and assuming the variable exists if no error occurs. | Both unset variables and empty strings can print blank lines. | Use `[[ -v X ]]` or `${X+x}` in Bash when checking whether set. |
| Using `${X:-default}` for every optional variable. | Also overwrites **intentional empty strings** in the result expression. | Pick `-` if fallback should apply only when missing. |
| Using `${X-default}` on a variable required to be non-empty. | `X=''` slips through without error. | Use `${X:?message}` if both missing and empty are invalid. |
| Reading `"$X"` under `set -u` before knowing the variable exists. | Bash can abort with *unbound variable*. | Use `${X-}`, `${X:-...}`, or check `[[ -v X ]]`. |
| Thinking `${X:-default}` assigned the new value to `X`. | The expression does not modify the variable. | Use `${X:=default}` when actual assignment is desired. |
| Thinking `$null -eq $X` in PowerShell proves undeclared. | An existing variable set to `$null` also evaluates true. | Check `Get-Variable` in the appropriate scope to verify existence. |
| Using `if (-not $X)` for numeric or Boolean configuration. | `0` and `$false` may be valid values. | Check `$null`, data type, or whether the parameter was bound. |
| Assigning an empty value to `PATH` to test fallback. | Can prevent the shell from finding programs and disrupt the current session. | Use test variable names that do not control the system. |
| Printing all environment variables to debug. | Logs may leak tokens, passwords, or private information. | Print only names/presence status and dummy learning values. |

## 15. Self-check exercises

### Exercise 1 — Fill in the Bash output

Given:

```bash
unset X
printf '<%s>|<%s>\n' "${X-default}" "${X:-default}"
X=''
printf '<%s>|<%s>\n' "${X-default}" "${X:-default}"
X='ok'
printf '<%s>|<%s>\n' "${X-default}" "${X:-default}"
```

**Question:** What are the three output lines?

**Suggested answer:** `<default>|<default>`, `<>|<default>`, and `<ok>|<ok>`, respectively.

### Exercise 2 — Distinguish assigning vs. not assigning

Given `unset COUNT` and two expressions:

```bash
printf '%s\n' "${COUNT:-5}"
: "${COUNT:=5}"
```

**Question:** Which expression makes `COUNT` exist for subsequent commands to read? If `COUNT=''` before running, what happens?

**Suggested answer:** `${COUNT:-5}` only outputs the fallback value; `${COUNT:=5}` assigns `5` to the variable when unset or empty. If `COUNT=''`, both expressions yield `5`, but only `:=` writes `5` into the variable.

### Exercise 3 — Using `nounset`

A script uses `set -u`, and a variable `OPTIONAL_COLOR` might not be provided.

**Question:** Which is safer if you want an empty string when unset: `"$OPTIONAL_COLOR"` or `"${OPTIONAL_COLOR-}"`?

**Suggested answer:** `"${OPTIONAL_COLOR-}"` is safe for an unset variable under `set -u`; directly reading `"$OPTIONAL_COLOR"` can trigger an error.

### Exercise 4 — PowerShell: created but equal to `$null`

Given:

```powershell
$Demo = $null
Write-Output ($null -eq $Demo)
```

**Question:** Does the result `True` prove `Demo` is undeclared?

**Suggested answer:** No. The variable was created and assigned `$null`; you must use `Get-Variable` with the proper scope if you need to distinguish an existing variable from a non-existent one.

### Exercise 5 — A valid value equal to `0`

Suppose a retry count configuration is `0`, meaning "do not retry". In PowerShell:

```powershell
$retries = 0
if (-not $retries) {
    $retries = 3
}
```

**Question:** Why is this wrong from a business-logic perspective? How should it be changed?

**Suggested answer:** `-not 0` evaluates to true under Boolean coercion rules, causing `0` to be overwritten even though it is valid. If you only want a default when the value is `$null`, use `if ($null -eq $retries) { $retries = 3 }` or `??=` on PowerShell 7+.

### Exercise 6 — Designing configuration

A variable `REPORT_PREFIX` has three meanings: if unset, use `daily-`; if empty, use no prefix; if non-empty, use the supplied value as-is.

**Question:** Choose `${REPORT_PREFIX-daily-}` or `${REPORT_PREFIX:-daily-}` in Bash?

**Suggested answer:** `${REPORT_PREFIX-daily-}` because you need to distinguish **unset** from **intentionally empty**.

## 16. Key takeaways

In Bash, `unset` and `X=''` are two different states: one is **unset**, and the other is **set to an empty string**. `${X-default}` falls back only when unset; `${X:-default}` falls back when unset or empty; `${X:=default}` also **assigns the variable**. Required variables should generally be checked explicitly rather than silently receiving a fallback.

In PowerShell, distinguish **variable existence**, **value `$null`**, and **empty string `''`**. `??` (PowerShell 7+) falls back on `$null`, whereas `[string]::IsNullOrEmpty` handles both null and empty. In automation, choose rules based on configuration semantics, combining variable scope, child-process export, quoting, and exit-code checks to avoid subtle bugs.
