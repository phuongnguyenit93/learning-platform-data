# Deleting Variables and Distinguishing Unset from Empty Strings

Both of the following Bash commands can cause `printf '<%s>\n' "$APP_MODE"` to print `<>`:

~~~bash
unset APP_MODE
APP_MODE=''
~~~

However, they create **two different states**. `unset APP_MODE` causes the variable **not to exist**, whereas `APP_MODE=''` leaves the variable **existing with an empty string**. This difference affects how defaults are chosen, how configuration is validated, how variables are exported to child processes, and how CLI arguments are handled.

In the **Environment Variables** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module, this lesson explains how to delete variables, assign empty values, determine actual state, and pass the right environment to child programs. You will also see why the same empty assignment can carry different meanings across Bash, PowerShell, Windows Command Prompt, and Python.

> **Scope:** `unset`, `export`, and parameter expansion rules are presented for **Bash**. PowerShell sections include version notes; do not copy one shell's syntax verbatim into another.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **unset** (undefined), **set-empty** (assigned an empty string), and **set-nonempty** (assigned a non-empty value).
- Use `unset`, `NAME=''`, `export`, and `export -n` accurately in Bash.
- Check a variable's **existence**, even when its value is empty or the shell has `set -u` enabled.
- Distinguish `${NAME-default}` from `${NAME:-default}`; design policies for missing or empty configuration.
- Understand **which environment variables** a child process receives, rather than looking only at output in the parent shell.
- Delete environment variables and check for empty values in PowerShell, `cmd.exe`, and Python.
- Avoid empty-argument bugs, accidentally deleting `PATH`, and mishandling sensitive variables.

## 2. Three Distinct Data States

A regular shell variable in Bash has three states:

| State | Bash example | Does the variable name exist? | Value |
| --- | --- | --- | --- |
| **Unset** | `unset APP_MODE` | No | No value |
| **Set-empty** | `APP_MODE=''` | Yes | Zero-length string |
| **Set-nonempty** | `APP_MODE=production` | Yes | String `production` |

Do not confuse these with values that have special content:

- `' '` contains **one space character**, which differs from an empty string.
- `'0'` contains the digit character `0`, not "no value."
- `'false'` contains five letters, and does not automatically represent a Bash Boolean value.
- `'null'` is a four-character string. Bash does not treat it as a special null value.
- An empty variable can still carry domain meaning, such as "disable prefix" or "do not use a proxy."

~~~mermaid
flowchart TD
    A["Check variable NAME"] --> B{"Has NAME been assigned?"}
    B -->|No| C["Unset: variable does not exist"]
    B -->|Yes| D{"Is value 0 characters long?"}
    D -->|Yes| E["Set-empty: variable present, empty value"]
    D -->|No| F["Set-nonempty: has content"]
    C --> G["App can choose default / report missing"]
    E --> H["App can accept empty / report invalid"]
    F --> I["App validates type and uses value"]
~~~

Another dimension must be distinguished: **the export attribute**. A variable existing in Bash is not necessarily present in **the child process's environment**.

## 3. Bash: Deleting Variables vs. Assigning Empty Values

Use the name `DEMO_SETTING` for testing to avoid affecting real configuration:

~~~bash
unset DEMO_SETTING

DEMO_SETTING='value'
printf 'With content: <%s>\n' "$DEMO_SETTING"

DEMO_SETTING=''
printf 'Assigned empty: <%s>\n' "$DEMO_SETTING"

unset DEMO_SETTING
printf 'Deleted: <%s>\n' "${DEMO_SETTING-}"
~~~

Both of the last two prints display `<>`, yet **you cannot infer from the output that the states are identical**.

`unset DEMO_SETTING` applies to ordinary variables. To specify the object type explicitly, Bash allows:

~~~bash
unset -v DEMO_SETTING  # Delete variable
# unset -f function_name  # Delete function, if defined
~~~

If a variable is declared `readonly`, `unset` may fail. Never delete critical variables like `PATH`, `HOME`, `PWD`, or `IFS` in your working shell session: these affect paths, command lookup, and word-splitting syntax.

### Why Is `NAME=null` Not Deletion?

~~~bash
DEMO_SETTING=null
printf '<%s>\n' "$DEMO_SETTING"
# <null>
~~~

That is simply the string `null`. Bash has no string-variable null value equivalent to `None` in Python or `$null` in PowerShell. To **undefine a Bash variable**, use `unset`; to **keep the variable empty**, use `NAME=''` or `NAME=""`.

## 4. Checking Variable Existence in Bash

To distinguish unset from empty, check **whether the variable has been assigned**.

~~~bash
unset DEMO_SETTING
printf 'Unset: <%s>\n' "${DEMO_SETTING+x}"

DEMO_SETTING=''
printf 'Empty: <%s>\n' "${DEMO_SETTING+x}"

DEMO_SETTING='yes'
printf 'Value: <%s>\n' "${DEMO_SETTING+x}"
~~~

Output:

~~~text
Unset: <>
Empty: <x>
Value: <x>
~~~

`${DEMO_SETTING+x}` returns `x` when the variable **has been assigned**, including an empty string. If unassigned, the result is an empty string. This is a form of **parameter expansion**, not a length check.

With Bash 4.2 and later, you can use:

~~~bash
if [[ -v DEMO_SETTING ]]; then
  printf 'DEMO_SETTING exists\n'
else
  printf 'DEMO_SETTING does not exist\n'
fi
~~~

`[[ -v NAME ]]` checks the presence of a regular variable. When working with arrays and array elements, pay attention to subscript and Bash version details.

Compare with checking for a **non-empty value**:

~~~bash
if [[ -n "${DEMO_SETTING-}" ]]; then
  printf 'Has content\n'
fi
~~~

`-n` is true only when the string has at least one character, so **both unset and set-empty evaluate to false**.

| State of `NAME` | `${NAME+x}` | `${NAME-}` | `[[ -n "${NAME-}" ]]` | `[[ -v NAME ]]` |
| --- | --- | --- | --- | --- |
| Unset | `""` | `""` | False | False |
| Set-empty | `x` | `""` | False | True |
| Set to `abc` | `x` | `abc` | True | True |

## 5. Default Values: With `:` vs. Without `:`

Bash provides two different fallback styles:

~~~bash
value="${NAME-default}"
value="${NAME:-default}"
~~~

- `${NAME-default}` selects `default` **only when NAME is unset**.
- `${NAME:-default}` selects `default` when NAME is **unset or set-empty**.

Other expansions follow the same rule:

| Syntax | NAME unset | NAME empty | NAME = `prod` |
| --- | --- | --- | --- |
| `${NAME-default}` | `default` | Empty string | `prod` |
| `${NAME:-default}` | `default` | `default` | `prod` |
| `${NAME+yes}` | Empty string | `yes` | `yes` |
| `${NAME:+yes}` | Empty string | Empty string | `yes` |
| `${NAME?missing}` | Error | Empty string | `prod` |
| `${NAME:?missing}` | Error | Error | `prod` |

You can require a variable **merely to exist**:

~~~bash
: "${OPTION?OPTION must be declared}"
~~~

Or require a value **strictly to be non-empty**:

~~~bash
: "${PROJECT_ROOT:?PROJECT_ROOT must have a non-empty value}"
~~~

The `:` in `${NAME:?message}` causes **empty to also be treated as an error**.

### Configuration Contract Example

Suppose an application specifies:

- `LOG_TAG` unset: use `app` as the default tag.
- `LOG_TAG=''`: disable tagging.
- `LOG_TAG='api'`: use tag `api`.

The appropriate expression is:

~~~bash
log_tag="${LOG_TAG-app}"
~~~

If you used `${LOG_TAG:-app}`, you would **lose the "empty means disabled" behavior** because Bash would automatically replace `''` with `app`. Whether an empty string is accepted or rejected as an error must be decided by the **application's configuration contract**.

### Default Assignment Can Also Mutate the Variable

~~~bash
unset APP_MODE
: "${APP_MODE=development}"
printf '%s\n' "$APP_MODE"
~~~

`${APP_MODE=development}` assigns the default **if unset**. `${APP_MODE:=development}` also assigns when the variable is **set but empty**. Because these expressions mutate shell state, do not use them merely to "read a value" when you intend to leave the current environment untouched.

## 6. Interaction with `set -u`

Bash supports `set -u` (`nounset`) to catch many cases of expanding unset variables:

~~~bash
#!/usr/bin/env bash
set -u

unset OPTIONAL_SETTING

# The following line would report an unbound variable error:
# printf '%s\n' "$OPTIONAL_SETTING"

printf 'Safe: <%s>\n' "${OPTIONAL_SETTING-}"
printf 'Fallback: <%s>\n' "${OPTIONAL_SETTING:-fallback}"
printf 'Exists: <%s>\n' "${OPTIONAL_SETTING+x}"
~~~

`set -u` helps catch typos in variable names, but does not replace checks for whether configuration exists, is empty, or is valid for the receiving program.

If you want to **use a value only when it has been set**:

~~~bash
if [[ -v OPTIONAL_SETTING ]]; then
  printf 'Value: <%s>\n' "$OPTIONAL_SETTING"
else
  printf 'Variable is undeclared\n'
fi
~~~

In modern Bash, checking with `[[ -v ]]` as above avoids reading an unset variable before the condition is evaluated.

## 7. An Existing Bash Variable Is Not Necessarily an Environment Variable

A shell can have `DEMO_SETTING=''` without **exporting** it:

~~~bash
unset DEMO_SETTING
DEMO_SETTING=''

bash -c '
  if [[ -v DEMO_SETTING ]]; then
    printf "Child: present\n"
  else
    printf "Child: absent\n"
  fi
'
# Child: absent
~~~

The child Bash does not see `DEMO_SETTING` because the variable exists **only in the parent Bash** and was not exported.

If instead you write:

~~~bash
export DEMO_SETTING=''

bash -c '
  if [[ -v DEMO_SETTING ]]; then
    printf "Child: present, value=<%s>\n" "$DEMO_SETTING"
  else
    printf "Child: absent\n"
  fi
'
# Child: present, value=<>
~~~

then the child Bash receives an environment variable named `DEMO_SETTING` with an **empty value**.

### `export -n` Is a Third Operation

~~~bash
export DEMO_SETTING='value'
export -n DEMO_SETTING

printf 'Parent Bash still has: <%s>\n' "$DEMO_SETTING"
bash -c 'printf "Does child Bash have the variable name? <%s>\n" "${DEMO_SETTING+x}"'
~~~

`export -n` **removes the export attribute** without **deleting the variable or emptying its value in the parent shell**. In a new child Bash, the variable will not appear via the environment unless another configuration mechanism supplies it.

| Bash operation | State in parent shell | Passed to new child via environment? |
| --- | --- | --- |
| `unset DEMO_SETTING` | Does not exist | No |
| `DEMO_SETTING=''` (unexported) | Exists, empty | No |
| `export DEMO_SETTING=''` | Exists, empty | Yes, value `''` |
| `export DEMO_SETTING='yes'` | Exists, non-empty | Yes, value `yes` |
| `export -n DEMO_SETTING` | Exists, retains value | No longer exported |

A variable may already carry the export attribute from earlier. If `DEMO_SETTING` **was already exported**, reassigning `DEMO_SETTING=''` normally **retains the export attribute**. Therefore, do not infer export status solely from the latest assignment line; consider the variable's setup history in the current shell session.

## 8. Verifying Inside the Child Process Itself

The child program is where environment delivery is verified. Example using Python 3:

~~~bash
unset DEMO_SETTING
python3 -c 'import os; print("present:", "DEMO_SETTING" in os.environ)'

export DEMO_SETTING=''
python3 -c 'import os; print("present:", "DEMO_SETTING" in os.environ); print("value:", repr(os.environ.get("DEMO_SETTING")))'
~~~

Expected:

~~~text
present: False
present: True
value: ''
~~~

In Python, `"DEMO_SETTING" in os.environ` checks **presence** of the key; reading `os.environ.get("DEMO_SETTING")` returns `None` when absent and `''` when the variable is empty.

You can also use the `printenv` utility on systems that provide it:

~~~bash
unset DEMO_SETTING
printenv DEMO_SETTING
code=$?
printf 'unset status=%s\n' "$code"

export DEMO_SETTING=''
printenv DEMO_SETTING
code=$?
printf 'empty status=%s\n' "$code"
~~~

Under standard `printenv` behavior, the **unset** case fails to find the variable and returns a non-zero code, whereas the **set-empty** variable prints a blank line and returns `0`. Looking only at the blank line makes it very easy to draw the wrong conclusion; read the **exit code** right after running it.

### Variable Changes After Launching a Child Process

A child process's environment is set when it is **created**. Once the child is running, the parent reassigning or deleting `DEMO_SETTING` **does not automatically update** the variable in the child process. Similarly, the child deleting its own variable does not push changes back to the parent.

~~~mermaid
flowchart TD
    A["Parent shell: DEMO_SETTING=before, exported"] --> B["Launch child process"]
    B --> C["Child receives DEMO_SETTING=before"]
    A --> D["Parent changes DEMO_SETTING=after"]
    D --> E["Parent uses new value"]
    C --> F["Child keeps its own environment"]
~~~

When writing scripts that manage processes, distinguish **configuring the environment before spawn** from **dynamic communication after spawn**. If two processes need ongoing data updates, use an appropriate API, IPC, socket, or protocol.

## 9. Setting Empty or Deleting for a Single Run Only

In Bash, placing a variable assignment before a command name is useful when targeting **one command**:

~~~bash
DEMO_SETTING='' python3 -c 'import os; print(repr(os.environ["DEMO_SETTING"]))'
~~~

To **remove a variable** from a child program's environment without modifying the parent shell, on systems where `env` supports `-u`:

~~~bash
env -u DEMO_SETTING python3 -c 'import os; print("DEMO_SETTING" in os.environ)'
~~~

`env -u` is available in GNU coreutils and some other systems; check your `env` manual on the machine in use. `env -i` can create an almost empty environment, but will easily strip `PATH`, `HOME`, and variables required for the program to run.

An approach relying on a Bash **subshell**:

~~~bash
export DEMO_SETTING='parent'

(
  unset DEMO_SETTING
  python3 -c 'import os; print("DEMO_SETTING" in os.environ)'
)

printf 'In parent: %s\n' "$DEMO_SETTING"
# parent
~~~

Parentheses `( ... )` create a subshell environment. The `unset` inside does not modify the variable in the parent shell, making it suitable for isolated experiments.

## 10. An Empty Argument Differs from Omitting an Argument

CLI arguments and environment variables are **two different data channels**, though both share the "empty vs. absent" distinction.

~~~bash
EMPTY_ARG=''

python3 -c 'import sys; print(repr(sys.argv[1:]))' "$EMPTY_ARG"
python3 -c 'import sys; print(repr(sys.argv[1:]))' $EMPTY_ARG
~~~

Expected in Bash with that value:

~~~text
['']
[]
~~~

The first line passes **one empty argument**. The second line expands the variable unquoted, so that argument can **disappear completely**. For a CLI expecting a parameter after `--prefix`, the two cases can lead to different parsing behavior.

The right practice in Bash is to protect paths, configuration, and arbitrary data with quotes:

~~~bash
tool --prefix "$PREFIX"
~~~

If `PREFIX` may be unset and Bash has `set -u` enabled, check or use an appropriate expansion before referencing it. When writing a wrapper that forwards arguments, use `"$@"` to preserve each argument verbatim, including empty ones.

## 11. PowerShell: Deleting Variables and Assigning Empty Strings

In PowerShell, distinguish **ordinary PowerShell variables** from **environment variables**.

### Ordinary Variables

~~~powershell
$DemoValue = ''
Test-Path Variable:DemoValue  # True

$DemoValue = $null
Test-Path Variable:DemoValue  # Still True: the variable name remains

Remove-Variable -Name DemoValue
Test-Path Variable:DemoValue  # False
~~~

Assigning `$null` to an **ordinary variable** does not delete its name. To delete an ordinary variable, use `Remove-Variable` in the appropriate scope.

### Environment Variables

~~~powershell
$env:DEMO_SETTING = 'value'
Test-Path Env:DEMO_SETTING  # True

Remove-Item -LiteralPath Env:DEMO_SETTING
Test-Path Env:DEMO_SETTING  # False
~~~

You can also delete it via:

~~~powershell
$env:DEMO_SETTING = $null
~~~

**Version difference to remember:** Starting in **PowerShell 7.5**, assigning an empty string to an environment variable can **preserve the variable name with an empty value**:

~~~powershell
# Only expect this result on PowerShell 7.5+:
$env:DEMO_SETTING = ''
Test-Path Env:DEMO_SETTING  # True
~~~

In versions **prior to 7.5**, assigning `''` to an environment variable was typically handled as **deleting the variable**. Therefore, to delete reliably, use `Remove-Item Env:DEMO_SETTING` or assign `$null`; to retain **set-empty**, verify the actual PowerShell version and API.

Check your PowerShell version:

~~~powershell
$PSVersionTable.PSVersion
~~~

Do not confuse `$DemoValue = $null` (internal variable still has a name) with `$env:DEMO_SETTING = $null` (deletes the environment variable).

### Restoring the Environment After a Temporary Operation

If you want to temporarily set an environment variable and then revert to its prior state, save **both whether the name existed and its value**:

~~~powershell
$wasPresent = Test-Path Env:DEMO_SETTING
$oldValue = if ($wasPresent) {
    (Get-Item -LiteralPath Env:DEMO_SETTING).Value
} else {
    $null
}

try {
    $env:DEMO_SETTING = 'temporary'
    & git --version
}
finally {
    if ($wasPresent) {
        $env:DEMO_SETTING = $oldValue
    } else {
        Remove-Item Env:DEMO_SETTING -ErrorAction SilentlyContinue
    }
}
~~~

On PowerShell older than 7.5, **if the original value was empty**, restoring with `$env:... = ''` may delete the variable. Thus, this pattern fully preserves all three states only when the version/API supports keeping empty environment variables. Calling `git --version` merely illustrates a child process; Git does not read `DEMO_SETTING`.

## 12. Windows Command Prompt: `set "NAME="` Means Delete

In `cmd.exe`:

~~~bat
set "DEMO_SETTING=production"
echo %DEMO_SETTING%

set "DEMO_SETTING="
if defined DEMO_SETTING (
    echo present
) else (
    echo absent
)
~~~

`set "DEMO_SETTING="` **deletes** the environment variable from the current Command Prompt session. This syntax **does not keep a set-empty variable** like `NAME=''` in Bash.

`if defined DEMO_SETTING` checks whether the variable is defined. Merely printing `%DEMO_SETTING%` and seeing blank output is insufficient to determine the cause. Moreover, in batch files, `%NAME%` inside a parenthesized block can be expanded **when the entire block is parsed**; keep *delayed expansion* `!NAME!` in mind when observing per-command changes.

### Limiting Changes in Batch Files

~~~bat
@echo off
set "DEMO_SETTING=parent"

setlocal
set "DEMO_SETTING="
if not defined DEMO_SETTING echo removed in local scope
endlocal

echo %DEMO_SETTING%
~~~

`setlocal`/`endlocal` isolates environment changes per batch scoping rules so the outer value can be restored. It is not the same as Bash's `local`, nor does it directly affect the environment of a parent process such as PowerShell or another program.

## 13. Python: Check the Key Instead of Only Reading the Value

Python uses `os.environ` to work with the current environment:

~~~python
import os

key = "DEMO_SETTING"

os.environ.pop(key, None)
print(key in os.environ)        # False
print(os.getenv(key))           # None

os.environ[key] = ""
print(key in os.environ)        # True
print(repr(os.getenv(key)))     # ''

os.environ[key] = "production"
print(key in os.environ)        # True
print(os.getenv(key))           # production
~~~

To delete, use `del os.environ[key]` if you are certain the key is present, or `os.environ.pop(key, None)` to ignore absence. To store an empty string, use `os.environ[key] = ""`.

### Two Default-Value Styles in Python

~~~python
import os

# Use default only when the variable name is missing:
mode = os.environ.get("APP_MODE", "development")

# Use default when missing or empty:
mode2 = os.getenv("APP_MODE") or "development"
~~~

The first style is analogous to `${APP_MODE-development}` in Bash, while the second is analogous to `${APP_MODE:-development}`. Python returns `None` when `os.getenv` does not find the variable, whereas a set-empty value is `''`.

### Choosing an Environment Specifically for a Child Process

~~~python
import os
import subprocess
import sys

os.environ["DEMO_SETTING"] = "parent"

child_env = os.environ.copy()
child_env.pop("DEMO_SETTING", None)

subprocess.run(
    [sys.executable, "-c",
     'import os; print("DEMO_SETTING" in os.environ)'],
    env=child_env,
    check=True,
)

print(os.environ["DEMO_SETTING"])  # parent
~~~

The example shows that `env=child_env` affects only the child program; the parent Python does not lose its variable. When working with the environment in Python, prefer modifying `os.environ` rather than calling `os.putenv` or `os.unsetenv` directly, because those low-level APIs do not necessarily update the Python mapping you are inspecting as expected.

## 14. Designing Policies for Missing and Empty Configuration

A reliable application must distinguish these states:

| Environment state | Readable value | Design question |
| --- | --- | --- |
| Variable name absent | Absent / `None` depending on API | Use default or report missing? |
| Variable name has value `""` | Empty string | Is empty valid, feature disabled, or an error? |
| `"0"` | String `"0"` | Does it need numeric parsing and range validation? |
| `"false"` | String `"false"` | Is there an explicit Boolean parsing rule? |
| `"   "` | Three-space string | Should it be trimmed, and is trimming allowed? |
| `"null"` | String `"null"` | Is there a special contract or is it just literal data? |

Example `RETRY_COUNT` policy:

- Unset: default to 3.
- Set but empty: report a configuration error.
- Set and contains a valid non-negative integer: use that number.

Bash script:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

if [[ ! -v RETRY_COUNT ]]; then
  retry_count=3
elif [[ -z $RETRY_COUNT ]]; then
  printf 'RETRY_COUNT is declared but empty\n' >&2
  exit 2
elif [[ $RETRY_COUNT =~ ^[0-9]+$ ]]; then
  retry_count=$RETRY_COUNT
else
  printf 'RETRY_COUNT must be a non-negative digit string\n' >&2
  exit 2
fi

printf 'retry_count=%s\n' "$retry_count"
~~~

The `=~` operator and `[[ ... ]]` are **Bash** syntax. When using the value in arithmetic, you should also bound its range and handle overly large digit strings if input can come from untrusted sources.

### Special Case of `PATH`

`PATH` is the environment variable that helps shells or libraries locate programs by name. An **unset** `PATH` or `PATH=''` can alter how commands are looked up; the final behavior and search path depend on the shell, OS, and launch API.

Do not delete or empty `PATH` in your working shell session just to "test" an error. If you need to verify it, use a separately constructed child process environment with absolute paths for required programs.

## 15. Deleting a Variable Does Not Scrub Secret Data

Suppose a script once exported a sensitive value and launched several child programs. Later it executes `unset SECRET`. This can prevent **subsequently spawned child processes** from inheriting `SECRET`, but **does not automatically erase** every copy of the value already in existence.

The value may still remain in:

- The environments of child processes launched earlier.
- Memory or string copies created by runtimes and libraries.
- Logs, crash dumps, monitoring telemetry, or command history if ever printed or recorded.
- Config files and secret storage systems.

To check **presence** only without printing content:

~~~bash
if [[ -v APP_SECRET ]]; then
  printf 'APP_SECRET: present\n'
else
  printf 'APP_SECRET: absent\n'
fi
~~~

In production deployments, prefer proper secret management mechanisms; do not treat environment variables or `unset` as a guarantee of total security.

## 16. Comparison Table by Language

| Task | Bash | PowerShell | `cmd.exe` | Python |
| --- | --- | --- | --- | --- |
| Delete environment variable | `unset NAME` | `Remove-Item Env:NAME` or `$env:NAME = $null` | `set "NAME="` | `os.environ.pop("NAME", None)` |
| Assign empty | `NAME=''` and export if needed by children | `$env:NAME = ''` on PowerShell 7.5+ | `set "NAME="` deletes it | `os.environ["NAME"] = ""` |
| Check if variable name exists | `[[ -v NAME ]]` or `${NAME+x}` | `Test-Path Env:NAME` | `if defined NAME` | `"NAME" in os.environ` |
| Default only when missing | `${NAME-default}` | Check `Test-Path` then choose | Write custom batch logic | `os.environ.get("NAME", default)` |
| Default when missing or empty | `${NAME:-default}` | Check both existence and content | Write custom batch logic | `os.getenv("NAME") or default` |
| Drop variable for one child | `env -u` when supported or use subshell | Build child process environment with suitable API | `setlocal` to isolate changes | `subprocess.run(..., env=...)` |

**There is no universal syntax across all shells.** In particular, PowerShell's empty-string assignment behavior depends on version, and `cmd.exe`'s `set "NAME="` means deletion.

## 17. Practice Exercises with Answers

### Exercise 1 — Two Identical Outputs

~~~bash
unset LOG_TAG
printf '<%s>\n' "${LOG_TAG-}"

LOG_TAG=''
printf '<%s>\n' "$LOG_TAG"
~~~

**Question:** Why do both print `<>`, yet only one case has the variable present?

**Answer:** In the first case, the variable is unset and `${LOG_TAG-}` yields an empty fallback string. In the second case, `LOG_TAG` has been assigned an empty string. `${LOG_TAG+x}` returns an empty string and `x`, respectively; `[[ -v LOG_TAG ]]` evaluates to false and true, respectively.

### Exercise 2 — The Colon Determines the Default

Suppose `COLOR` is successively unset, empty, and equal to `blue`. Compare `${COLOR-red}` with `${COLOR:-red}`.

| `COLOR` state | `${COLOR-red}` | `${COLOR:-red}` |
| --- | --- | --- |
| Unset | `red` | `red` |
| Set-empty | Empty string | `red` |
| `blue` | `blue` | `blue` |

**Exercise takeaway:** the `:` causes Bash to treat an empty variable the same as an unset one when applying defaults.

### Exercise 3 — Variable Assigned, Yet Child Process Does Not See It

~~~bash
unset DEMO_SETTING
DEMO_SETTING=''

python3 -c 'import os; print("DEMO_SETTING" in os.environ)'

export DEMO_SETTING
python3 -c 'import os; print("DEMO_SETTING" in os.environ)'
~~~

**Answer:** Normally prints `False` then `True`. The first time, the variable exists only in the parent Bash. The second time, `export` places the empty variable into the environment for the child Python process.

### Exercise 4 — Distinguish Ordinary PowerShell Variables from `Env:`

~~~powershell
$Demo = $null
$env:DEMO_SETTING = $null
~~~

**Question:** Which command deletes the variable name?

**Answer:** Assigning `$Demo = $null` only gives the ordinary PowerShell variable the value `$null`; assigning `$env:DEMO_SETTING = $null` deletes the environment variable from the current PowerShell process.

### Exercise 5 — Configuration Policy in a CLI Application

A program specifies: if `LOG_TAG` is unset, default to `app`; if set-empty, disable the feature; if set-nonempty, use the supplied content.

**Question:** In Bash, choose `${LOG_TAG-app}` or `${LOG_TAG:-app}`?

**Answer:** Choose `${LOG_TAG-app}` so that **only** the unset case gets the default, while empty is preserved to represent "disabled."

### Exercise 6 — Exit Code Matters More Than Output

You run `printenv DEMO_SETTING` twice: once after `unset`, and once after `export DEMO_SETTING=''`. Neither run shows any text characters.

**Question:** Assuming standard `printenv` behavior, how do you tell them apart?

**Answer:** Capture the exit code **immediately after the command** with `code=$?`. An unset variable normally returns a non-zero code; a set-empty variable still has a valid entry and returns `0`. Do not run another command before capturing `$?`, because it will be overwritten.

## 18. Key Takeaways

**Unset** means the variable name **is no longer defined**; **empty** means the variable **still exists** with an empty string. In Bash, `unset NAME` differs from `NAME=''`, and only exported variables pass into child process environments under standard mechanisms. To check existence, use `${NAME+x}` or `[[ -v NAME ]]`; to pick fallbacks, distinguish `${NAME-default}` from `${NAME:-default}`.

In PowerShell, ordinary variables and environment variables have different deletion behaviors; assigning an empty string to an environment variable requires attention to the PowerShell 7.5 milestone. In `cmd.exe`, `set "NAME="` deletes the variable; Python clearly separates `os.environ.pop` from `os.environ["NAME"] = ""`.

When automating, never infer state from a blank printed line. Verify whether the variable name exists, whether its value is empty, whether it was exported, what the child process's actual environment looks like, and the command's exit code immediately after execution. These details determine whether an application falls back to a default, accepts an empty string, or reports a configuration error.
