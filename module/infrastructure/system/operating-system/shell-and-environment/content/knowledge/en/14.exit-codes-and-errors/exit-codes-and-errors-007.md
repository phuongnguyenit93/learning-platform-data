# Checking Unset Variables and Limits of Strict Options

In Bash, a very hard-to-spot bug is misspelling a variable name and passing an **empty value** to another program:

~~~bash
report_dir='/srv/reports'
printf 'Target: <%s>\n' "$reprot_dir"
~~~

By default, if `reprot_dir` was never assigned, Bash prints `Target: <>` and continues. A copy, logging, or file-deletion command receiving an empty path may fail at a later step—or behave completely differently from what was intended.

You can tell Bash to catch many reads of unset variables with:

~~~bash
set -u
~~~

However, `set -u` **does not validate every kind of bad data**; it does not treat empty strings as unset, does not validate types or paths, and does not prevent all failures in external programs. Similarly, the popular recipe `set -euo pipefail` helps catch **some** errors earlier, yet it is not a "strict mode" guaranteeing every operation succeeds.

This lesson belongs to the **Exit Codes and Errors** chapter of module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. It connects variable syntax, environment variables, quoting, pipelines, exit codes, Bash scripting, and differences with PowerShell to design automation workflows that are **safe, predictable, and testable**.

> **Practice note:** Examples with `set -u` and `set -e` sometimes trigger errors intentionally to illustrate behavior. Run them inside **a child Bash process** or a test script; do not enable those options indiscriminately in your active working terminal. This lesson requires no destructive commands or machine-configuration changes.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish three states: **unset**, **set-empty**, and **set-nonempty**.
- Use `set -u` / `set -o nounset` to catch many reads of nonexistent variables.
- Properly use `${VAR-}`, `${VAR:-fallback}`, `${VAR?message}`, `${VAR:?message}`, and variable-existence checks.
- Design required, optional, and default values by **configuration contract** instead of guessing what an empty string means.
- Understand the effects of `set -e` / `errexit`, `set -o pipefail`, and the exempt contexts `if`, `&&`, `||`, `!`.
- Spot masked errors in **pipelines**, **command substitution**, **functions**, and **process substitution**.
- Manage exit statuses with `$?`, `PIPESTATUS`, `if`/`case`, and `trap` when needed.
- Know when `set -x`, `IFS`, or other Bash options are debugging/helper tools rather than safety guarantees.
- Distinguish Bash error handling from PowerShell `Set-StrictMode`, `$ErrorActionPreference`, and `$LASTEXITCODE`.
- Write a practical script that validates inputs, avoids masking errors, and prevents dynamic data from becoming shell code.

## 2. Three States of a Bash Variable

A variable can **not exist**, **exist with an empty string**, or **hold a nonempty value**.

~~~bash
unset MODE
MODE=''
MODE='production'
~~~

These are three distinct states. To inspect them without halting a script under nounset mode, use a child Bash process:

~~~bash
bash -c '
  set -u

  unset MODE
  printf "Unset: assigned=<%s>, value=<%s>\n" \
    "${MODE+x}" "${MODE-}"

  MODE=""
  printf "Empty: assigned=<%s>, value=<%s>\n" \
    "${MODE+x}" "${MODE-}"

  MODE="production"
  printf "Value: assigned=<%s>, value=<%s>\n" \
    "${MODE+x}" "${MODE-}"
'
~~~

Output:

~~~text
Unset: assigned=<>, value=<>
Empty: assigned=<x>, value=<>
Value: assigned=<x>, value=<production>
~~~

Explanation:

- `${MODE+x}` returns `x` when `MODE` **is set**, even if its value is empty; returns empty when unset.
- `${MODE-}` expands to `MODE`'s value if set, and returns an empty string when unset.
- Both expressions are safe to use in many situations under `set -u`.

**Note:** Having an empty value is not necessarily an error. For a setting like `LOG_PREFIX=''`, an empty string may mean "no log prefix." For a required `DATABASE_URL`, empty is usually an error. Rules must come from the **application contract**.

### Decision Diagram

~~~mermaid
flowchart TD
    A["Read config NAME"] --> B{"Is NAME set?"}
    B -->|No| C["Unset"]
    B -->|Yes| D{"Is value empty?"}
    D -->|Yes| E["Set-empty"]
    D -->|No| F["Set-nonempty"]
    C --> G["Choose fallback / report error per contract"]
    E --> H["Allow empty or report error?"]
    F --> I["Validate format / path / permissions"]
~~~

## 3. What Does `set -u` / `nounset` Actually Do?

In Bash, you can enable the `nounset` option with:

~~~bash
set -u
# Equivalent:
set -o nounset
~~~

When enabled, many **parameter expansions** reading an unset variable or parameter are treated as errors rather than silently expanding to an empty string. Isolated example:

~~~bash
bash -c '
  set -u
  unset REPORT_DIR
  printf "%s\n" "$REPORT_DIR"
'
~~~

Bash typically reports an error like:

~~~text
bash: line ...: REPORT_DIR: unbound variable
~~~

The child Bash process terminates with a failure status when running non-interactively. Exact message text, line numbers, and codes can vary by version and context.

### Why Not Enable It Directly in an Open Terminal?

`set -u` alters the **options of the current shell**. If you later type a command containing an unset variable, interactive Bash may report errors or behave differently from a non-interactive script; toggling options can also affect subsequent commands.

To test safely:

~~~bash
(
  set -u
  value='ok'
  printf 'Inside subshell: %s\n' "$value"
)
~~~

Parentheses create a **subshell environment**; option changes inside are not kept in the parent shell. However, when demonstrating a fatal error, using `bash -c '...'` is clearer so the parent shell's test block does not abort unexpectedly due to error handling.

### What Is `set +u`?

~~~bash
set +u
~~~

is the syntax to **turn off** nounset. The `+` sign in this position means the opposite of `-` for `set`, not an arithmetic operator.

Do not arbitrarily toggle options on and off inside a library script `source`d into an active shell unless there is a documented before/after state contract. Isolated alternative:

~~~bash
(
  set -u
  # Commands requiring strict nounset only inside this block.
  printf '%s\n' "${NAME-default}"
)
~~~

## 4. `unset` Is Not an Empty String

Compare these two snippets:

~~~bash
bash -c '
  set -u
  MODE=""
  printf "<%s>\n" "$MODE"
'
~~~

and:

~~~bash
bash -c '
  set -u
  unset MODE
  printf "<%s>\n" "$MODE"
'
~~~

The first prints `<>` and succeeds because `MODE` **is set**. The second fails under nounset because `MODE` **is unset**.

| State of `MODE` | `"$MODE"` under `set -u` | `"${MODE-}"` | `"${MODE:-default}"` |
| --- | --- | --- | --- |
| Unset | Error | Empty string | `default` |
| Set to `''` | Empty string | Empty string | `default` |
| Set to `'x'` | `x` | `x` | `x` |

Thus **`set -u` does not automatically detect empty configs**. If an application forbids empty values, perform a separate check.

### Do Not Confuse with Environment Variables

A Bash variable can exist **only in the shell**, or be marked `export` to enter child processes' environments:

~~~bash
APP_MODE='staging'
export APP_MODE
~~~

`set -u` checks reads of **parameters in the current Bash**; it does not prove a variable was exported, does not verify child processes receive the right config, and does not guarantee external environments contain valid values.

Example:

~~~bash
bash -c '
  set -u
  CONFIG_VALUE="inside-shell"
  printf "Current shell: %s\n" "$CONFIG_VALUE"
  bash -c '\''printf "New child: <%s>\n" "${CONFIG_VALUE-}"'\''
'
~~~

Under normal conditions, the new child shell does not see `CONFIG_VALUE` unless the parent shell exported it. **Subshells `( ... )`** and **new Bash processes via `bash -c`** do not share the same inheritance contract for unexported shell variables.

## 5. Parameter Expansion Operators Table Under `nounset`

Instead of turning off `set -u` for an optional variable, use the appropriate syntax.

| Bash Expression | When unset | When set-empty | Additional Effect |
| --- | --- | --- | --- |
| `${x-DEFAULT}` | Use `DEFAULT` | Keep empty | Does not assign `x` |
| `${x:-DEFAULT}` | Use `DEFAULT` | Use `DEFAULT` | Does not assign `x` |
| `${x=DEFAULT}` | Assign `DEFAULT` to `x` | Keep empty | Can mutate variable |
| `${x:=DEFAULT}` | Assign `DEFAULT` to `x` | Assign `DEFAULT` to `x` | Can mutate variable |
| `${x?MESSAGE}` | Error | Keep empty | Variable must be **set** |
| `${x:?MESSAGE}` | Error | Error | Variable must be **non-empty** |
| `${x+WORD}` | Return empty | Use `WORD` | Checks whether set |
| `${x:+WORD}` | Return empty | Return empty | Checks whether set **and** non-empty |

The colon `:` in this operator group is a crucial distinction: it makes the test check **unset or null (empty string)**, rather than unset alone.

### Example: Log Prefix Allowing Empty

~~~bash
bash -c '
  set -u

  unset LOG_PREFIX
  printf "Unset -> <%s>\n" "${LOG_PREFIX-app}"

  LOG_PREFIX=""
  printf "Empty -> <%s>\n" "${LOG_PREFIX-app}"
  printf "Empty with colon -> <%s>\n" "${LOG_PREFIX:-app}"
'
~~~

Output:

~~~text
Unset -> <app>
Empty -> <>
Empty with colon -> <app>
~~~

If empty carries a special meaning, use `-` instead of `:-`.

### Be Careful with the Assignment Operator `:=`

~~~bash
: "${CACHE_DIR:=$HOME/.cache/my-app}"
~~~

It can **mutate `CACHE_DIR`** in the running shell. This may be intentional when initializing defaults, yet it differs from:

~~~bash
cache_dir="${CACHE_DIR:-$HOME/.cache/my-app}"
~~~

The second form places the value into a **new variable `cache_dir`** without modifying `CACHE_DIR`. In scripts that might be `source`d or functions called repeatedly, choose deliberately.

## 6. Required Variables: `?` and `:?`

For truly mandatory variables, a clear idiom is:

~~~bash
: "${PROJECT_ROOT:?PROJECT_ROOT must be set and non-empty}"
~~~

Here `:` is the no-op builtin; the **parameter expansion** `${...:?}` checks the value before executing the command body. If the variable is unset or empty, Bash reports an error.

In non-interactive scripts, an error in this expansion form usually terminates the shell immediately. In interactive shells or special contexts, handling can differ; do not rely on it as **a general error/rollback mechanism**.

Compare:

~~~bash
: "${PROJECT_ROOT?PROJECT_ROOT is unset}"
~~~

This expression errors only when unset, **allowing empty values**.

### Configuration Requirements Must Be Explicit

| Business Requirement | Suggested Expression |
| --- | --- |
| Required to be set, empty allowed | `${VAR?message}` |
| Required non-empty | `${VAR:?message}` |
| Optional; use empty if missing | `${VAR-}` |
| Optional; use default if missing | `${VAR-default}` |
| Optional; use default if missing **or empty** | `${VAR:-default}` |

**Security note:** Do not embed token, password, or secret values directly into error `message`s. Messages should state the **field name and validity requirement**, without revealing sensitive data.

## 7. Checking "Is Set" Separately from "Is Non-Empty"

Bash has two distinct check needs:

~~~bash
bash -c '
  set -u

  unset NAME
  if [[ -v NAME ]]; then
    printf "NAME is set\n"
  else
    printf "NAME is unset\n"
  fi

  NAME=""
  if [[ -v NAME ]]; then
    printf "NAME is set, possibly empty\n"
  fi

  if [[ -n "$NAME" ]]; then
    printf "NAME is non-empty\n"
  else
    printf "NAME is empty\n"
  fi
'
~~~

`[[ -v NAME ]]` checks variable existence in Bash versions that support it; `[[ -n "$NAME" ]]` checks that the expanded string has content.

If you want a check usable in POSIX `sh`, one option relies on parameter expansion:

~~~sh
if [ "${NAME+x}" = x ]; then
  printf 'NAME is set\n'
fi
~~~

Checking **non-emptiness** safely under nounset:

~~~bash
if [[ -n "${NAME-}" ]]; then
  printf 'NAME has content\n'
fi
~~~

**Limitation:** Existence checks **do not guarantee valid format**. For example, `PORT='abc'` is set and non-empty yet is not a valid TCP port.

## 8. Positional Parameters `$1` and `$@` When Arguments Are Missing

With `set -u`, reading an unpassed positional parameter can trigger an error:

~~~bash
bash -c '
  set -u
  printf "%s\n" "$1"
'
~~~

When invoked without a first argument, the snippet above cannot fall back to `$1` as an empty string.

### Use `$#` to Validate Argument Count

~~~bash
#!/usr/bin/env bash
set -u

if (( $# != 2 )); then
  printf 'Usage: %s INPUT OUTPUT\n' "$0" >&2
  exit 2
fi

input=$1
output=$2
~~~

In the example, once `$#` is confirmed to equal 2, `$1` and `$2` exist. However, an argument can still be an **empty string**; if empty is invalid, check further:

~~~bash
if [[ -z "$input" || -z "$output" ]]; then
  printf 'INPUT and OUTPUT must be non-empty\n' >&2
  exit 2
fi
~~~

### Using Fallbacks Directly

~~~bash
first="${1-default}"
second="${2:-default}"
~~~

`${1-default}` uses the fallback only if the first parameter is unset; `${2:-default}` uses the fallback if absent **or empty**.

### `"$@"` Is Not Like `"$*"`

In a wrapper script:

~~~bash
#!/usr/bin/env bash
set -u

printf 'Argument count: %s\n' "$#"

for arg in "$@"; do
  printf 'arg=<%s>\n' "$arg"
done
~~~

`"$@"` preserves **each individual argument**, including empty arguments; `"$*"` inside double quotes joins all arguments into one string per Bash rules.

Empty-array cases and handling of `"$@"` under `nounset` had quirks in older Bash versions; for scripts supporting very old Bash, test edge cases directly. Never switch to `"$*"` just to "dodge an error" and destroy argv boundaries.

## 9. Bash Arrays and `nounset` Edge Cases

Bash supports indexed arrays and associative arrays. Example:

~~~bash
#!/usr/bin/env bash
set -u

files=('one.txt' 'two words.txt')

printf 'Element count: %s\n' "${#files[@]}"

for file in "${files[@]}"; do
  printf 'File: <%s>\n' "$file"
done
~~~

An **empty array** is not the same as an **undeclared array**, and how Bash applies nounset to array expansions differed historically across older versions. For code supporting multiple Bash versions, test empty arrays, unset elements, and nonexistent indices.

### A Nonexistent Element

~~~bash
bash -c '
  set -u
  items=(alpha beta)

  printf "first=%s\n" "${items[0]}"
  printf "third fallback=%s\n" "${items[2]-missing}"
'
~~~

Here the third element is unset; using `-missing` provides a fallback where needed.

**Do not rely on nounset to validate indices**—for example, a user-supplied index might be a negative number or an index expression in Bash syntax, behaving differently by array kind/version. If input comes from untrusted data, validate indices explicitly and never use `eval`.

## 10. What Does `set -euo pipefail` Include?

A familiar line:

~~~bash
set -euo pipefail
~~~

In Bash, this enables three settings:

~~~bash
set -e
set -u
set -o pipefail
~~~

Table:

| Option | Approximate Purpose | What It Does **Not** Guarantee |
| --- | --- | --- |
| `-e` / `errexit` | Stops script in **certain contexts** when a command/pipeline fails | Does not catch all errors; many contexts are exempt |
| `-u` / `nounset` | Errors on many expansions of unset variables | Does not catch empty strings, bad formats, or missing permissions |
| `-o pipefail` | Computes pipeline exit code from failing stages | Does not monitor all background processes / process substitutions |
| `-x` / `xtrace`, if also enabled | Prints command traces for debugging | Does not make commands safer; risks leaking secrets |

**"Strict mode" is not a single standardized Bash mode.** It is a **bundle of options** chosen by the script author, each with its own behavior and limitations.

### Put at the Top of the Script or Use Selectively?

For standalone Bash scripts, `set -euo pipefail` can be a useful default **if the author understands the exemptions** and has designed explicit status handling for tools like `grep` or `diff`.

In interactive shells, `source`d libraries, or code heavy on command substitution, turning these options on globally can change caller behavior and cause hard-to-diagnose failures. In those cases:

- Use a **separate script** invoked via `bash script.sh`.
- Use a **subshell `( ... )`** to scope options.
- Or check errors **explicitly** at required points.

Never copy-paste `set -euo pipefail` and assume a pipeline is automatically safe without defining data flows and per-step exit statuses.

## 11. `set -e` / `errexit` Does Not Mean "Every Error Stops"

In a non-interactive Bash script, `set -e` normally makes the shell exit when a simple command fails in a **context where errexit is active**.

Isolated illustration:

~~~bash
if bash -c '
  set -e
  printf "before\n"
  false
  printf "after\n"
'; then
  printf 'Child succeeded\n'
else
  printf 'Child failed\n'
fi
~~~

Normally, `after` is not printed and the child Bash returns a failure status.

However, **`errexit` has contexts ignored by shell grammar**. So "enabling `-e`" does not mean every `false` statement halts the shell.

### Important Contexts

- Commands used as the **condition** of `if`, `while`, or `until`.
- Elements in `&&` or `||` lists whose status determines branching, except positions where errexit can still apply.
- Status **inverted with `!`**.
- **Pipeline** elements not directly determining the final status under active rules.
- **Functions or compound commands** invoked inside a context where Bash is ignoring errexit.

Exact details can be subtle when combining subshells, command substitution, POSIX mode, and `inherit_errexit`. Rather than memorizing every corner case and guessing, write explicit error-handling branches at critical steps.

## 12. Why Isn't `if` Interrupted by `set -e`?

In Bash:

~~~bash
#!/usr/bin/env bash
set -e

if grep -Fq 'READY' ./status.txt; then
  printf 'Ready\n'
else
  printf 'No READY or unreadable file\n' >&2
fi
~~~

`grep` can return non-zero inside the `if` condition, yet the purpose of `if` is to **test the status** to choose a branch, so `errexit` does not exit the shell there.

This is helpful behavior, not a flaw in `set -e`. However, the example merges **no match** and **file read error** into one branch. If those two cases carry different meanings, classify the exit code.

### Classifying `grep` Properly

~~~bash
if grep -Fq -- 'READY' ./status.txt; then
  printf 'READY found\n'
else
  rc=$?
  case $rc in
    1)
      printf 'READY not found\n'
      ;;
    *)
      printf 'Error reading/searching file (code %s)\n' "$rc" >&2
      exit "$rc"
      ;;
  esac
fi
~~~

With many `grep` implementations, code `0` means match found, `1` means no match, and higher codes mean errors. For critical systems, read the exact tool/version's exit status contract, since `-q` has special diagnostic caveats.

**Lesson:** "Command returned non-zero" is not always a system error. It can be **a valid check result**.

## 13. `&&` and `||` Do Not Replace Error Classification

Conditional operators:

~~~bash
step1 && step2
step1 || fallback
~~~

are used by Bash to decide which commands run. They also affect where `errexit` applies.

Error-masking example:

~~~bash
important_check || true
~~~

Even if `important_check` fails, `true` returns `0`; the whole list is treated as succeeding.

This is **only right** if the contract permits all failure modes of `important_check` and you **intentionally want to ignore them**. For work requiring accuracy, prefer:

~~~bash
if important_check; then
  printf 'Check passed\n'
else
  rc=$?
  printf 'Check failed with %s\n' "$rc" >&2
  exit "$rc"
fi
~~~

Do not use `|| true` out of habit just to make a script "keep going."

### Pitfall When Reading `$?` After `!`

~~~bash
if ! important_check; then
  rc=$?
  printf 'status=%s\n' "$rc"
fi
~~~

In the `then` branch, `$?` here is the status **after inversion by `!`**, which can be `0`; it is **not `important_check`'s original error code**.

If you need the original code, use:

~~~bash
if important_check; then
  printf 'Check passed\n'
else
  rc=$?
  printf 'Original status=%s\n' "$rc" >&2
fi
~~~

This mistake is common even in scripts with `set -euo pipefail` enabled.

## 14. Functions Inside `if` Can Disable `-e` Throughout the Body

Consider a function intentionally containing a failing command in the middle:

~~~bash
bash -c '
  set -e

  my_task() {
    false
    printf "still-running\n"
  }

  if my_task; then
    printf "task-reported-success\n"
  fi
'
~~~

In this context, Bash can **ignore errexit for commands inside the function** because **the function call is in the `if` condition position**. `false` does not force a stop; `printf` keeps running and returns `0`; the function is treated as succeeding.

This is one of the strongest reasons never to design functions assuming "`set -e` will always stop right after a broken command."

### Writing Functions with Explicit Checks

~~~bash
my_task() {
  if ! command -v git >/dev/null 2>&1; then
    printf 'Git not found\n' >&2
    return 127
  fi

  if git status --short; then
    return 0
  else
    rc=$?
    printf 'Git status failed: %s\n' "$rc" >&2
    return "$rc"
  fi
}
~~~

This function deliberately classifies each essential step. When called inside `if my_task; then ...`, it still returns the right result because it **does not implicitly rely** on `errexit`.

**Note:** `return` is valid only inside functions or sourced scripts in permitted contexts; at the top level of a directly executed script, use `exit` to terminate the script process.

## 15. Pipelines: Why Does `pipefail` Matter?

By default, a Bash pipeline's exit code is usually the **last command's code**:

~~~bash
bash -c 'exit 7' | cat
rc=$?
printf 'pipeline rc=%s\n' "$rc"
~~~

`cat` reads EOF and typically returns `0`, so `rc` can be `0` even though the first command returned `7`.

When enabled:

~~~bash
set -o pipefail
~~~

Bash picks the **non-zero code of the rightmost failing command** in the pipeline; if all return 0, the pipeline returns 0.

~~~bash
(
  set -o pipefail
  bash -c 'exit 7' | cat
  rc=$?
  printf 'pipeline rc=%s\n' "$rc"
)
~~~

In this example, the pipeline code is `7`. Use a subshell to avoid changing options in the parent terminal.

### `pipefail` Also Has Business Exceptions

~~~bash
printf '%s\n' alpha beta | grep -F gamma | wc -l
~~~

`wc -l` typically prints `0`, yet `grep` returns `1` because **no matching lines were found**. With `pipefail` enabled, the pipeline returns `1` even though "nothing found" is a valid application result.

Do not turn every "no match" into a fatal error. Design the contract: **is no results a failure or a valid empty result?**

## 16. `PIPESTATUS`: Seeing Every Component's Exit Code

Bash has the special array `PIPESTATUS` containing the exit statuses of commands in the most recently executed foreground pipeline, ordered left to right.

~~~bash
bash -c 'exit 7' | cat
codes=("${PIPESTATUS[@]}")

printf 'Element count: %s\n' "${#codes[@]}"
printf 'Statuses: %s\n' "${codes[*]}"
~~~

Expected output:

~~~text
Element count: 2
Statuses: 7 0
~~~

**Must save immediately after the pipeline.** Even an assignment, a `printf`, or another simple command updates `PIPESTATUS`.

Right:

~~~bash
producer | consumer
codes=("${PIPESTATUS[@]}")
~~~

Error-prone:

~~~bash
producer | consumer
printf 'About to inspect status\n'
printf '%s\n' "${PIPESTATUS[*]}"
~~~

Because the first `printf` is already a new command, the status array on the last line no longer describes the pipeline you wanted to inspect.

### `pipefail` Does Not Capture Every Individual Code

`pipefail` only adjusts the **aggregate code** of the pipeline. When you need to distinguish producer failure from consumer failure, or report per-step errors, `PIPESTATUS` or running separate steps with explicit return codes is more suitable.

## 17. `head`, `SIGPIPE`, and Intentional Failure Statuses

A consumer may stop reading early:

~~~bash
seq 1 100000 | head -n 3
~~~

`head` normally only needs three lines and then closes the pipe. When the producer keeps writing to the closed read end, it can encounter **SIGPIPE** or a broken-pipe error.

With `pipefail`, the pipeline can return non-zero because the producer was terminated by SIGPIPE, even though the consumer already got the requested data.

**Is this an error?** It depends on the contract:

- If the goal is to **grab just the first few lines**, the consumer closing early may be normal.
- If the producer must still write mandatory data or complete side effects, closing early can leave work unfinished.
- If you want to verify all producers finish error-free, choose a different pipeline or avoid early-stopping consumers.

Some Bash systems encode signal termination as `128 + signal number`; for SIGPIPE, `141` is commonly seen. Do not hardcode that number across all OSes or tools.

**Lesson:** `pipefail` exposes statuses, yet does not automatically distinguish "real failure" from "intentional early stop."

## 18. Command Substitution Can Mask Errors

Command substitution captures a command's stdout into a string:

~~~bash
result=$(some-command)
~~~

In Bash, the final outcome of an assignment **containing only command substitution** can carry the substitution's exit status. However, several other patterns mask it.

### `local` Pitfall with Command Substitution

~~~bash
demo() {
  local value=$(false)
  printf 'status after local: %s\n' "$?"
}

demo
~~~

Bash runs the `local` builtin, and the status you read after that line is usually **`local`'s status**, not `false`'s failure status.

Write it explicitly in two steps:

~~~bash
demo() {
  local value

  if value=$(some-command); then
    printf 'Received: <%s>\n' "$value"
  else
    rc=$?
    printf 'Failed to fetch data: %s\n' "$rc" >&2
    return "$rc"
  fi
}
~~~

This both preserves status information and keeps variable declaration from masking errors.

### `errexit` Inside Command Substitution

In ordinary Bash, `-e` can be **cleared inside the command substitution execution environment**; exact handling is affected by POSIX mode and `inherit_errexit` on Bash versions that support it.

Conceptual example:

~~~bash
output=$(false; printf 'continued\n')
~~~

In some configurations, `printf` still runs, making the substitution return `0` even though `false` failed. Do not rely on `errexit` inheritance when error reporting must be certain: **check each step** or use explicit conditionals right inside the command substitution.

### Trailing Newlines in Output Are Stripped

`$(...)` also strips **trailing** newlines from stdout per command substitution rules, so it does not preserve all byte data like a pipe. Never use command substitution to keep binary files or NUL-containing strings intact; choose files or appropriate data protocols.

## 19. Process Substitution and Background Jobs Are Outside `pipefail` Aggregation

Bash allows:

~~~bash
diff -u <(sort left.txt) <(sort right.txt)
~~~

Both `sort` commands run inside process substitutions. `$?` after the command usually reflects **`diff`**, without automatically containing every exit status from the two `sort`s. `pipefail` applies to Bash pipelines; it **does not turn process substitutions into participants in an aggregate exit code**.

If `left.txt` does not exist, `sort` can report an error while `diff` still compares against an empty stream. Thus the final outcome can be misleading.

### When You Must Confirm All Steps Succeeded

An easily testable approach:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

tmpdir=$(mktemp -d) || exit 1
trap 'rm -rf -- "$tmpdir"' EXIT

if ! LC_ALL=C sort left.txt > "$tmpdir/left.sorted"; then
  printf 'Could not create left.sorted\n' >&2
  exit 2
fi

if ! LC_ALL=C sort right.txt > "$tmpdir/right.sorted"; then
  printf 'Could not create right.sorted\n' >&2
  exit 2
fi

if diff -u "$tmpdir/left.sorted" "$tmpdir/right.sorted"; then
  printf 'Files are identical\n'
else
  rc=$?
  if (( rc == 1 )); then
    printf 'Files differ\n'
    exit 1
  fi
  printf 'diff error: %s\n' "$rc" >&2
  exit "$rc"
fi
~~~

Temporary files incur I/O cost, yet let you **check each step's exit code**, keep intermediate data, and control lifecycle. Use the `rm -rf` pattern **only when `tmpdir` was created by the program itself and validated**; never apply it to arbitrary paths. Do not run this script unless `left.txt` and `right.txt` are prepared in a separate practice directory.

### Background Jobs Need `wait`

~~~bash
(
  sleep 1
  exit 7
) &
pid=$!

if wait "$pid"; then
  printf 'Job completed cleanly\n'
else
  rc=$?
  printf 'Job failed: %s\n' "$rc" >&2
fi
~~~

A background job has its own status; if you do not `wait` or manage the job, the parent shell can continue and report success before knowing the job failed.

## 20. `IFS`, Splitting, and Quoting Cannot Be "Fixed" by Strict Options

Some guides recommend setting:

~~~bash
IFS=$'\n\t'
~~~

to prevent word splitting on spaces. However, changing `IFS` **does not replace proper quoting** and can cause other data-reading or parameter-handling code to behave unexpectedly.

Example:

~~~bash
path='/tmp/my reports/log.txt'

# Correct:
printf '<%s>\n' "$path"

# Bug-prone:
printf '<%s>\n' $path
~~~

When `$path` is unquoted, word splitting and pathname expansion can occur. `set -u` only helps detect unset variables; it **does not insert quotes for you**.

### Reading Line by Line Safely

~~~bash
while IFS= read -r line; do
  printf 'Line: <%s>\n' "$line"
done < input.txt
~~~

- `IFS=` temporarily uses an empty IFS for `read` so leading/trailing whitespace is not trimmed.
- `read -r` prevents backslashes in input from being interpreted as escape characters.
- `"$line"` keeps the data as a single argument when printing.

If the final line does not end with a newline and the application wants to process that line too:

~~~bash
while IFS= read -r line || [[ -n "$line" ]]; do
  printf 'Line: <%s>\n' "$line"
done < input.txt
~~~

Bash `read` can return non-zero on EOF even after reading the last line's content. The second expression handles trailing content lacking a newline. Pick the reading method based on the actual data format.

### Filenames Are Not Necessarily Newline-Delimited

Unix filenames can contain newlines. With Bash and a `find` supporting `-print0`:

~~~bash
while IFS= read -r -d '' file; do
  printf 'File: %q\n' "$file"
done < <(find . -type f -print0)
~~~

This is an example of NUL-delimited data. However, **`find`'s exit code inside process substitution does not automatically propagate to the loop**, so if producer failures matter, use another checking mechanism.

## 21. `set -x` and `trap`: Debugging Aids, Not Guarantees

### `set -x` / `xtrace`

~~~bash
set -x
~~~

tells Bash to print commands after expansion (per tracing rules), usually to stderr. It is useful for inspecting flow, yet **can leak tokens, passwords, sensitive paths, and variable contents** into logs.

Do not enable xtrace by default in production jobs handling secrets. When error logging is needed, prefer **selective messages** and return statuses rather than printing entire command lines containing confidential data.

### `ERR` Trap

Bash supports:

~~~bash
trap 'printf "A command reported a failure status\n" >&2' ERR
~~~

However, the `ERR` trap has **exemption conditions closely resembling `errexit`**, does not trigger automatically on every failure, and trap inheritance into functions, command substitutions, and subshells follows specific rules (such as `errtrace`).

Do not use `trap ERR` as a substitute for checking the outcome of each required operation.

### `EXIT` Trap and Resource Cleanup

~~~bash
#!/usr/bin/env bash
set -euo pipefail

workdir=$(mktemp -d) || exit 1

cleanup() {
  rm -rf -- "$workdir"
}
trap cleanup EXIT

printf 'Scratch directory: %s\n' "$workdir"
~~~

When the script finishes normally or along certain failure paths, the `EXIT` handler cleans up the temp directory. It **cannot be guaranteed to run** if the process receives `SIGKILL`, power is lost, or the OS crashes. In real code, paths must be created safely and protected from unintended mutation; never run recursive deletes on untrusted input.

If you want to preserve the original exit status while logging/cleaning up, capture `$?` at the start of the handler and control the final status as required. Cleanup commands themselves can also fail; that is an error whose reporting and handling must be decided.

## 22. Explicit Exit Status Checks Remain the Foundation

In Bash, `$?` is the exit status of the **just-completed command or pipeline** in context. Thus:

~~~bash
some-command
status=$?
printf 'status=%s\n' "$status"
~~~

is more accurate than:

~~~bash
some-command
printf 'ran\n'
status=$?
~~~

In the second version, `$?` is usually `printf`'s status, no longer `some-command`'s status.

### Pattern Independent of `-e`

~~~bash
if some-command --check; then
  printf 'Check succeeded\n'
else
  rc=$?
  printf 'Check failed, code %s\n' "$rc" >&2
  exit "$rc"
fi
~~~

This pattern checks the status in the right place whether `-e` is on or off. Inside a function, use `return "$rc"` instead of `exit "$rc"` if you want the caller to decide whether to exit the script.

### Non-Zero Status Does Not Always Mean "Technical Error"

Some tools use exit codes for **business outcomes**:

| Command / Check | Common Code | Meaning |
| --- | --- | --- |
| `true` | `0` | Success |
| `false` | `1` | Intentional failure |
| `grep -F pattern file` | `0` | Match found |
| `grep -F pattern file` | `1` | No match, potentially valid |
| `diff file1 file2` | `0` | Identical content |
| `diff file1 file2` | `1` | Different content, potentially expected |
| `command -v name` | `0` if found | Command exists per lookup mechanism |
| `command -v name` | Non-zero if not found | "Command not installed" condition |

Application policy must state clearly **which codes are accepted**, which require retry, and which must halt the pipeline.

## 23. Cases `nounset` Cannot Solve

Even with zero unset variables, a script can still be wrong:

### A. Nonexistent Path

~~~bash
input_file='/tmp/this-file-may-not-exist.txt'
~~~

The variable is set, so `set -u` reports no error. You must check the file and handle errors:

~~~bash
if [[ ! -f "$input_file" ]]; then
  printf 'File not found: %s\n' "$input_file" >&2
  exit 2
fi
~~~

### B. Wrong Data Type or Format

~~~bash
port='abc'
~~~

The variable is set and non-empty, yet is not a port number. Validate format, range, and application contract.

Example validating a non-negative integer before arithmetic:

~~~bash
if [[ ! $port =~ ^[0-9]+$ ]]; then
  printf 'PORT must be a non-negative integer\n' >&2
  exit 2
fi
~~~

This regex check is only a **first step**; when used as a real port number, also check the `1..65535` bounds or defined range. Never pass arbitrary values into Bash arithmetic without understanding numeric syntax and bounds.

### C. Variable Containing Spaces or Wildcards

~~~bash
folder='/tmp/my reports'
~~~

The value is valid, yet using unquoted `$folder` lets Bash split it into multiple arguments or perform globbing. `set -u` does not stop that.

### D. Variable Not Exported to Child Processes

~~~bash
MODE='staging'
~~~

The variable is valid in the current shell, yet an external program needing environment variables will not receive it. Use `export MODE` when the program's contract requires it, while avoiding exporting secrets carelessly.

### E. Command Acting in the Wrong Place

~~~bash
cd /tmp
~~~

The command succeeds yet may target the wrong business directory. `-e` and `-u` do not verify **operator intent**. Validate inputs/paths and gate mutations with explicit conditions.

## 24. Script Pattern Validating Required Variables and Handling Errors

Suppose a script reads a log file and generates a summary. Contract:

- `INPUT_LOG` (environment variable) is **required and non-empty**.
- `OUTPUT_DIR` is **required and non-empty**, and must be an existing directory.
- `SEARCH_TEXT` is optional: when unset use `ERROR`, while an empty string means "no filter" (for example, purely configuration-driven).
- Never overwrite the source file, and never mix diagnostics into stdout data.
- When a search finds no matches, do not treat it as a system error.

Illustrative script:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

: "${INPUT_LOG:?INPUT_LOG must be set and non-empty}"
: "${OUTPUT_DIR:?OUTPUT_DIR must be set and non-empty}"

search_text="${SEARCH_TEXT-ERROR}"

if [[ ! -f "$INPUT_LOG" ]]; then
  printf 'Input file not found: %s\n' "$INPUT_LOG" >&2
  exit 2
fi

if [[ ! -d "$OUTPUT_DIR" ]]; then
  printf 'Output directory not found: %s\n' "$OUTPUT_DIR" >&2
  exit 2
fi

output_file="$OUTPUT_DIR/summary.txt"

if [[ "$INPUT_LOG" == "$output_file" ]]; then
  printf 'Input and output must not be the same path\n' >&2
  exit 2
fi

tmp=$(mktemp "$OUTPUT_DIR/.summary.XXXXXXXX") || exit 1
trap 'rm -f -- "$tmp"' EXIT

if [[ -z "$search_text" ]]; then
  # Empty SEARCH_TEXT means unfiltered mode.
  if ! cp -- "$INPUT_LOG" "$tmp"; then
    printf 'Failed to copy input file\n' >&2
    exit 3
  fi
else
  if grep -F -- "$search_text" "$INPUT_LOG" > "$tmp"; then
    :
  else
    rc=$?
    case $rc in
      1) : ;;  # No match is a valid empty output.
      *)
        printf 'grep error reading input: %s\n' "$rc" >&2
        exit "$rc"
        ;;
    esac
  fi
fi

# Rename from temp file within the same output directory.
if ! mv -- "$tmp" "$output_file"; then
  printf 'Failed to save report\n' >&2
  exit 4
fi

printf 'Report created: %s\n' "$output_file" >&2
~~~

### Points This Script Intentionally Clarifies

1. **`set -u`** catches unset variable errors in many expansions.
2. **`${...:?}`** adds a **non-empty** requirement for mandatory variables.
3. **`${SEARCH_TEXT-ERROR}`** distinguishes unset from set-empty per the contract.
4. **`[[ -f ]]` and `[[ -d ]]`** perform basic existence and path-type checks.
5. **`grep` code 1** is handled as "no results" rather than a system failure.
6. **`if ...; then ... else ...`** checks exit codes of business-meaningful steps.
7. Placing the temp file in the **same output directory** reduces cross-filesystem copy risks before renaming.
8. `trap` handles cleanup when the script leaves scope; stderr carries messages.
9. The script intentionally uses common Unix-like utilities such as `mktemp`, `grep`, `cp`, and `mv`; this is a Bash example, not a native Windows script.

**Limitations:** Checking `"$INPUT_LOG" == "$output_file"` detects only string-identical paths, **not every symlink/hard-link/canonical-path alias**. `mv` can fail, file permissions/metadata can change, and atomic rename still depends on the filesystem and destination state. For critical data or secrets, add canonical path checks, permission/backup policies, and concurrency protection.

## 25. Portability with POSIX `sh`

Different shells do not support all Bash options:

| Feature | Bash | POSIX `sh` |
| --- | --- | --- |
| `set -u` | Yes | Yes |
| `${VAR-}`, `${VAR:-x}`, `${VAR:?msg}` | Yes | Yes for standard parameter expansions |
| `set -e` | Yes | Yes, though contexts/behaviors require caution |
| `set -o pipefail` | Yes | Not guaranteed |
| `[[ -v NAME ]]` | Yes in supporting Bash | No |
| `[[ ... ]]` | Yes | No |
| `PIPESTATUS` array | Yes | No |
| Bash arrays `("a" "b")` | Yes | No |
| `shopt -s inherit_errexit` | Yes in supporting Bash | No |
| `trap ... ERR` | Yes in Bash | Not guaranteed by POSIX |

If a script uses Bash features, declare:

~~~bash
#!/usr/bin/env bash
~~~

and run it with Bash. If you invoke:

~~~bash
sh script.sh
~~~

then `sh` interprets the script; **the shebang does not switch `sh` into Bash**.

### Portable Unset Variable Checks

~~~sh
: "${INPUT:?INPUT is required and must be non-empty}"
output="${OUTPUT-default.txt}"
~~~

This parameter expansion form is standard in POSIX `sh`. However, conditional blocks, external commands, pipelines, and error handling must still be tested on the exact target shell; do not bring `set -euo pipefail` over to Dash assuming it works identically.

## 26. PowerShell: `Set-StrictMode` Has a Similar Goal but Different Rules

In PowerShell:

~~~powershell
Set-StrictMode -Version 3.0
~~~

enables **a set of strict PowerShell checks**, including errors when accessing uninitialized variables and certain other invalid operations per the strict mode version.

Isolated example in a child scope:

~~~powershell
& {
    Set-StrictMode -Version 3.0

    $configured = 'staging'
    Write-Output $configured

    # Accessing an unset variable can cause an error:
    # Write-Output $missingVariable
}
~~~

`& { ... }` normally creates a **PowerShell child scope in the same process**, limiting `Set-StrictMode` changes from affecting the caller's current scope. However, a **child scope is not a child process**: changes to `$env:NAME` or shared process state can still have effects outside the script block.

### Why Not Just Use `-Version Latest` Everywhere?

~~~powershell
Set-StrictMode -Version Latest
~~~

`Latest` means the newest strict mode ruleset supported by the **running PowerShell version**. When PowerShell is upgraded, the set of checks can expand, causing a previously working script to start flagging new errors.

For automation needing stable behavior across environments, picking an **explicit strict mode version** and testing on target PowerShell versions is easier to control; if you use `Latest`, treat it as a deliberate, tested decision.

### Imperfect Equivalents

| Topic | Bash | PowerShell |
| --- | --- | --- |
| Reading unset variables | `set -u` can report `unbound variable` | `Set-StrictMode` can error on uninitialized variables |
| Empty check | `${VAR:?message}`, `[[ -n ... ]]` | `[string]::IsNullOrEmpty(...)` or appropriate validation |
| Enable checks | `set -u` in shell | `Set-StrictMode -Version ...` in scope |
| Accessing env vars | `$NAME` if passed/set | `$env:NAME` |
| Native exit code | `$?` immediately after command | `$LASTEXITCODE` |
| Stop on cmdlet error | `set -e` has no direct equivalent | `$ErrorActionPreference` or `-ErrorAction Stop` for applicable errors |
| Aggregate pipeline status | `pipefail` in Bash | PowerShell's own error and pipeline rules |

Do not mechanically translate `set -euo pipefail` into a single PowerShell line. The two shells have **different error and pipeline models**.

## 27. PowerShell: Cmdlet Errors and Native Exit Codes Are Two Different Things

PowerShell can emit **terminating** or **non-terminating** errors from cmdlets/scripts. `$ErrorActionPreference` and `-ErrorAction` control how many non-terminating PowerShell command errors are handled.

~~~powershell
try {
    Get-Item -LiteralPath './missing-file' -ErrorAction Stop |
        Out-Null
}
catch {
    Write-Error "Cannot read file: $($_.Exception.Message)"
}
~~~

`-ErrorAction Stop` converts many non-terminating cmdlet errors into terminating errors for `catch` to handle. It is **not** equivalent to `set -e` across all contexts.

### Native Executables Require Checking `$LASTEXITCODE`

~~~powershell
& git --version *> $null

$rc = $LASTEXITCODE

if ($rc -ne 0) {
    throw "Git failed, exit code $rc"
}
~~~

For native commands in PowerShell:

- `$?` is the **Boolean** success status.
- `$LASTEXITCODE` is the **numeric** exit code of the most recent native executable in contexts that update it.
- Mechanisms turning native exit codes into PowerShell errors have version-dependent changes and options, such as in modern PowerShell; do not assume every PowerShell throws an exception automatically on non-zero codes.
- `*> $null` only redirects output; it does not make a failing command succeed.

**Just like Bash:** even with strict mode enabled, you still must check the **external program's failure contract** and never mistake silence for success.

## 28. Windows Command Prompt: Missing Variables and Error Codes

In `cmd.exe`, environment variables use `%NAME%` syntax. A missing variable can expand to an empty string in many contexts, similar to default Bash behavior without checks.

In batch:

~~~bat
@echo off

if not defined APP_ROOT (
    >&2 echo APP_ROOT is required.
    exit /b 2
)

echo APP_ROOT=%APP_ROOT%
~~~

`if defined NAME` / `if not defined NAME` checks environment variables under Command Prompt rules. `cmd.exe` has no direct equivalent of `set -u` and does not support Bash's `${NAME:?message}` syntax.

### Parse Timing Note in Parenthesized Blocks

`%VAR%` inside a batch `(...)` block can be expanded **when the entire block is parsed**, before a `set` statement inside updates the variable. This causes checks/assignments to see stale values.

If you must use delayed expansion `!VAR!`, understand the risk when real data contains `!` characters. Never port a Bash script to batch simply by replacing `$NAME` with `%NAME%`.

### Exit Status in `cmd.exe`

`if errorlevel N` tests the condition using **error code greater than or equal to N**, not exact equality `N`. For CLIs returning distinct codes, inspect the specific contract rather than treating all non-zero codes identically.

## 29. Common Misconceptions

| Claim / Symptom | Reason | Accurate Understanding |
| --- | --- | --- |
| "`set -u` blocks empty strings." | Nounset only catches many reads of **unset** variables | Use `${VAR:?}` or validate emptiness per schema |
| "`set -e` stops whenever any command fails." | Errexit has shell-context exemptions | Explicitly check critical steps |
| "`pipefail` catches all errors from every process." | It only aggregates pipeline component statuses | Process substitution and background jobs need separate monitoring |
| "`|| true` is a safe error-handling pattern." | It masks all failure codes from the preceding command | Classify codes and define permitted conditions |
| "`if ! cmd; then rc=$?` gets the original code." | `!` inverted the status | Use `if cmd; then ... else rc=$? ...` |
| "`local x=$(cmd)` propagates cmd's exit code." | The `local` builtin can mask command substitution status | Declare and assign in two statements |
| "With `set -u`, PATH and files are valid." | Nounset does not check the filesystem or business config | Validate paths, permissions, and formats |
| "`set -x` improves security." | Xtrace can print secrets to stderr | Enable tracing only in controlled settings |
| "`PIPESTATUS` always remains intact." | Every subsequent command can update it | Copy immediately after the pipeline |
| "No output means success." | Output may have been redirected or suppressed | Check exit status and logs |
| "PowerShell StrictMode is identical to Bash nounset." | Scope, binder, object, and error models differ | Use `Set-StrictMode` and PowerShell error handling |
| "`set -euo pipefail` runs everywhere." | `pipefail` and many syntaxes are not POSIX `sh` | Choose the right interpreter |

## 30. Practice Exercises with Answers

### Exercise 1 — Unset or Empty?

Given:

~~~bash
unset NAME
printf '<%s>\n' "${NAME-}"

NAME=''
printf '<%s>\n' "${NAME-}"
~~~

**Question:** Do the two prints distinguish unset from empty?

**Answer:** No. Both print `<>`. Use `${NAME+x}` or `[[ -v NAME ]]` in Bash to check whether the variable is set.

### Exercise 2 — Choosing the Right Default

Config `PREFIX`: if unset, use `app`; an empty string means no prefix.

**Answer:**

~~~bash
prefix="${PREFIX-app}"
~~~

Do not use `${PREFIX:-app}` because that replaces empty strings with `app` as well.

### Exercise 3 — Required Non-Empty Variable

**Task:** Stop a non-interactive Bash script with a clear message if `DATA_DIR` is unset or empty.

**Answer:**

~~~bash
: "${DATA_DIR:?DATA_DIR must not be missing or empty}"
~~~

And you still need to verify `DATA_DIR` points to an appropriate directory using `[[ -d "$DATA_DIR" ]]` if the contract requires it.

### Exercise 4 — Does `set -u` Catch Typos?

~~~bash
bash -c '
  set -u
  file="report.txt"
  printf "%s\n" "$fiel"
'
~~~

**Answer:** Yes, when `fiel` is unset. Bash reports `unbound variable` in the child process; it does not auto-correct the typo to `file`.

### Exercise 5 — Status Confusion After `!`

~~~bash
if ! bash -c 'exit 7'; then
  rc=$?
  printf '%s\n' "$rc"
fi
~~~

**Answer:** `rc` is usually `0` because `!` inverted failure into success. To get `7`, use `if bash -c 'exit 7'; then ... else rc=$?; ... fi`.

### Exercise 6 — Pipeline Code Without `pipefail`

~~~bash
bash -c 'exit 5' | cat
printf '%s\n' "$?"
~~~

**Answer:** Usually prints `0` because `cat` is the last command and succeeded. With `pipefail` enabled, the pipeline's code becomes `5`.

### Exercise 7 — Preserving `PIPESTATUS`

**Task:** After a two-stage pipeline, save both exit codes.

**Answer:**

~~~bash
bash -c 'exit 5' | cat
codes=("${PIPESTATUS[@]}")

printf '%s\n' "${codes[0]}" "${codes[1]}"
~~~

Values are typically `5` and `0`. You must copy the array **immediately after** the pipeline.

### Exercise 8 — When `grep` Finds No Match

~~~bash
if grep -Fq 'NEVER_FOUND' ./status.txt; then
  printf 'Found\n'
else
  rc=$?
  printf 'Status=%s\n' "$rc"
fi
~~~

**Answer:** If the file is readable without the pattern, `grep` usually returns `1`. If unreadable or another error occurs, it can return a different code. The script must classify by contract rather than treating all non-zero codes identically.

### Exercise 9 — Error Masked by `local`

~~~bash
f() {
  local output=$(false)
  printf '%s\n' "$?"
}
f
~~~

**Answer:** Usually prints `0` because the `local` declaration succeeded. Use:

~~~bash
f() {
  local output
  if output=$(false); then
    printf 'OK\n'
  else
    rc=$?
    printf 'Error: %s\n' "$rc"
  fi
}
~~~

### Exercise 10 — Running in a Subshell to Protect the Terminal

**Task:** Enable nounset and pipefail to test a few commands without leaving those options enabled in the current shell.

**Answer:**

~~~bash
(
  set -u
  set -o pipefail
  printf '%s\n' "${OPTIONAL-default}"
)
~~~

Option changes take effect only inside the group's subshell environment.

### Exercise 11 — PowerShell StrictMode

**Question:** When should `Set-StrictMode -Version 3.0` be used, and why is it not automatically equivalent to `set -euo pipefail`?

**Answer:** It helps PowerShell catch invalid operations such as accessing uninitialized variables under the chosen strict mode version. However, it does not automatically collect native executable errors or mimic Bash pipeline rules; error handling and `$LASTEXITCODE` checks are still needed.

### Exercise 12 — Choosing the Clearer Error Check

You need to run `git status --short` and proceed only when Git succeeds. Which is more reliable: implicitly relying on `set -e`, or using `if git status --short; then ... else rc=$?; ... fi`?

**Answer:** Use **`if` with explicit status handling** whenever the action needs branching, error diagnostics, code classification, or returning errors to the caller. `set -e` can still be helpful at script level, yet does not replace business decisions.

## 31. Checklist Before Enabling "Strict Options"

- [ ] I know whether the script runs in **Bash** or POSIX `sh`/PowerShell.
- [ ] I do not enable `set -euo pipefail` directly in interactive shells or `source`d libraries without a contract.
- [ ] I have distinguished **unset**, **empty**, and **non-empty value** for every configuration item.
- [ ] I use `${VAR:?message}` for variables truly required to be non-empty.
- [ ] I use `${VAR-}`/`${VAR:-default}` matching the intended meaning of an empty string.
- [ ] I validate positional parameter counts before reading `$1`, `$2`.
- [ ] I quote path/argument variables; I do not rely on `IFS` as a catch-all fix.
- [ ] I do not assume `set -u` validates schemas, the filesystem, or secrets.
- [ ] I know `set -e` is skipped in many conditions and can be affected by function call context.
- [ ] I classify return codes from `grep`, `diff`, and other "check" commands.
- [ ] I enable `pipefail` when pipeline failure aggregation is needed and understand `SIGPIPE` cases.
- [ ] I copy `PIPESTATUS` immediately after a pipeline when per-stage status is needed.
- [ ] I avoid `if ! cmd; then rc=$?` when I need the original error code.
- [ ] I avoid `local x=$(cmd)` when I need the command substitution's status.
- [ ] I manage background jobs/process substitutions whenever their outcomes must be verified.
- [ ] I never enable xtrace on secrets and never discard stderr just to make logs "clean."
- [ ] I control side effects and temporary data, never treating subshells or strict options as a sandbox.
- [ ] I have tests for **unset, empty, bad format, missing path, no-match, and failing command** cases.

## 32. Takeaways

**`set -u` / `nounset` helps Bash detect many reads of unset variables, yet does not error merely because a variable holds an empty string.** Use `${VAR-}` and `${VAR:-default}` for optional values; use `${VAR?message}` when a variable must be set, or `${VAR:?message}` when its value must be **non-empty**. Even with nounset, you still must validate **data types, paths, permissions, quoting, and external program contracts**.

**`set -e` / `errexit` does not guarantee every failure stops the script.** `if`, `&&`/`||`, `!`, functions, and command substitution have their own rules. **`pipefail`** helps surface certain pipeline errors, yet does not manage all process substitutions or background jobs. When a step truly matters, **check the exit code right where it executes**, separate valid conditions like "no match" from technical failures, and handle data deliberately.

In **PowerShell**, `Set-StrictMode` helps catch invalid language operations, while cmdlet errors and native exit codes require their own mechanisms. "Strictness" is an **error-detection aid**, not an absolute safety guarantee. Writing reliable Bash/PowerShell requires **explicit configuration contracts, explicit error checking, scoped changes, and result observability**.
