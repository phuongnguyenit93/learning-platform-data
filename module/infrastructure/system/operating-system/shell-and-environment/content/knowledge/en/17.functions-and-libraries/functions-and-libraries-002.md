# Function Parameters and Variable Scope

## 1. Why Does a Shell Function Need an Explicit Parameter Interface?

As a script grows, we commonly extract repeated operations into **functions**: validating arguments, normalizing paths, logging, processing a record, or invoking a subprocess. Two questions decide whether that function is easy to reuse and reliable:

1. **How does data enter the function?** Via positional arguments, environment variables, stdin, or variables declared in another scope?
2. **Who is affected by the function's changes?** Only that single invocation, the containing script, the interactive shell, or child processes as well?

Confusing **function parameters** with **shared variables** can cause a function to accidentally alter a path, configuration, or state that a later step relies on. Conversely, passing multiple filenames in one string and splitting on whitespace can corrupt names containing spaces and special characters.

This lesson belongs to the **Functions and Libraries** chapter in the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The goal is to master Bash and POSIX-style shells, compare them with PowerShell, and apply quoting, environment variables, paths, pipelines, and exit codes to write **safe, testable** automation functions and libraries.

### 1.1. Data Flow Model Through a Function

```mermaid
flowchart LR
    C["Calling script"] -->|"Arguments of one call"| F["Function"]
    E["Shell and environment variables"] -.->|"Can be read"| F
    F -->|"stdout: data"| D["Next processing step"]
    F -->|"stderr: diagnostics"| L["Terminal or log"]
    F -->|"return: exit status"| C
    F -.->|"May mutate shared variables if unisolated"| E
```

The diagram illustrates a **design convention**, not a language rule: a function can read or modify external variables if the shell permits it. This lesson explains when that happens and how to prevent unintended side effects.

## 2. Declaring and Calling Functions in POSIX Shell

A portable function declaration syntax on POSIX-style shells:

```sh
greet() {
    printf 'Hello, %s\n' "$1"
}

greet 'Mai'
greet 'Minh Anh'
```

Each call to `greet` provides a fresh set of arguments. Inside the function body:

- `$1` is the first argument.
- `$2` is the second argument, continuing up to `$9`.
- `$#` is the **number of arguments** in the current invocation.
- `"$@"` expands to **each individual argument separately**, preserving boundaries when quoted.
- `"$*"` normally joins all arguments into **a single string** using the first character of `IFS`.

In POSIX shell, `$0` **does not become the function name**: it usually remains the name of the running shell or script. This is a common pitfall when porting examples from languages where a callable object carries its own name.

### 2.1. Function Parameters Differ from Calling Script Parameters

```sh
#!/bin/sh

describe() {
    printf 'Inside function: argc=%s\n' "$#"
    printf 'Inside function: arg1=<%s>\n' "${1-}"
}

printf 'Script argc before: %s\n' "$#"
describe 'first value' second
printf 'Script argc after: %s\n' "$#"
```

The function receives two arguments, even though the script may have been run with a different number of arguments. **The caller's positional parameters are restored after the function finishes** in ordinary shell execution; calling `describe` does not overwrite the script's argument list.

To inspect `$0` and `$1` without depending on an external file:

```sh
show_args() {
    printf '0=<%s>; 1=<%s>; count=%s\n' "$0" "${1-}" "$#"
}
show_args 'hello world'
```

Here `$1` is the string `hello world` as **one argument**, while `$0` is not `show_args`.

### 2.2. The Tenth Argument Requires Parameter Braces

In POSIX shell, use `${10}` to access the tenth argument instead of `$10` (which is normally parsed as `$1` followed by the character `0`):

```sh
show_tenth() {
    printf 'Count=%s; tenth=<%s>\n' "$#" "${10-}"
}

show_tenth a b c d e f g h i 'ten th'
```

The form `${10-}` in the example returns an empty string if the tenth parameter was not supplied; when you are certain enough arguments exist, `${10}` can be used. Check `$#` first if the tenth parameter is required.

### 2.3. Checking Argument Count Is Part of the Interface

```sh
sum_two() {
    if [ "$#" -ne 2 ]; then
        printf 'Usage: sum_two NUMBER NUMBER\n' >&2
        return 2
    fi
    printf 'Received two values: <%s> and <%s>\n' "$1" "$2"
}

if sum_two 3 5; then
    printf 'Valid function call\n' >&2
else
    status=$?
    printf 'Function call failed, code=%s\n' "$status" >&2
fi
```

The example function only checks **count**; it does not prove both values are numbers. If arithmetic is required, validate format and range before computing. Returning status **2** here is a function convention, not a universal error code across all tools.

## 3. Preserving Argument Boundaries: `"$@"`, `"$*"`, and `shift`

If a function handles a list of filenames, values containing spaces, wildcards, or empty arguments must remain intact. Quoting `"$@"` is the single most important mechanism:

```sh
inspect_args() {
    printf 'Argument count: %s\n' "$#"
    for item in "$@"; do
        printf 'ITEM=<%s>\n' "$item"
    done
}

inspect_args 'report final.txt' '' '*.log'
```

The output has **three items**: a string with a space, an empty string, and the literal string `*.log`. If you wrote unquoted `for item in $@`, the shell could split words and expand the glob into filenames in the current directory.

| Expression | In Quoted Context | When to Use? |
| --- | --- | --- |
| `"$1"` | One first argument | Required or optional parameter value |
| `"$@"` | Each positional parameter as a separate argument | **Forwarding the entire list** |
| `"$*"` | One string joined from all parameters | Only when you genuinely want a combined string |
| Unquoted `$@` | Subject to word splitting and globbing | Avoid when boundaries must be preserved |
| `"$#"` | One value representing the parameter count | Checking argument count |

### 3.1. Forwarding Arguments Between Two Functions

```sh
print_values() {
    printf 'Target argc=%s\n' "$#"
    for value in "$@"; do
        printf '[%s]\n' "$value"
    done
}

forward_values() {
    print_values "$@"
}

forward_values 'a b' '' 'c'
```

The target function still receives **three arguments**. If you wrote `print_values "$*"`, the target function would receive **a single argument** containing concatenated text.

### 3.2. Using `shift` When Parsing Ordered Arguments

Inside a function, `shift` drops the first positional parameter of **the current parameter list**, turning `$2` into `$1` and decrementing `$#`. Common pattern:

```sh
process_list() {
    if [ "$#" -lt 1 ]; then
        printf 'Missing group name\n' >&2
        return 2
    fi

    group=$1
    shift
    printf 'Group=%s; remaining=%s\n' "$group" "$#"
    for item in "$@"; do
        printf '  <%s>\n' "$item"
    done
}

process_list alpha 'one item' 'two items'
```

**Warning:** in POSIX `sh`, the `group` variable in this example is not automatically local—scoping issues are explained next. Only call `shift` when enough parameters remain; some shells report an error or behave unexpectedly if shifting past the available count.

### 3.3. `set --` Replaces the Current Parameter List

```sh
demo_parameters() {
    set -- alpha 'beta gamma'
    printf 'Function argc=%s\n' "$#"
    printf '  <%s>\n' "$@"
}

demo_parameters one two three
```

Inside a POSIX function, `set -- ...` resets the **positional parameters within the function context**, which normally restores to the caller's set when the function returns. However, if `set --` is used **at script top level**, it replaces the script's own argument list. Do not confuse manipulating `argv` with setting ordinary named variables.

## 4. Variable Scope in POSIX `sh`: Do Not Assume `local` Exists

In most programming languages, declaring a variable inside a function creates a local variable. POSIX shell **does not guarantee a `local` builtin** to scope ordinary variables locally. An assignment `name=value` inside a function typically affects the variable in the shell executing the function.

```sh
color='blue'

change_color() {
    color='red'
}

change_color
printf 'Color after function call: %s\n' "$color"
```

In typical POSIX `sh` execution, this prints `red`. The `color` variable is not automatically restored to `blue` when the function ends.

This is dangerous when two libraries both pick short variable names like `tmp`, `status`, or `path`. A helper called during validation could accidentally overwrite a variable the caller uses to select an output file.

### 4.1. Positional Parameters Are Isolated; Named Variables Are Not

Consider:

```sh
value='before'

demonstrate() {
    value='after'
    set -- 'inner one' 'inner two'
    printf 'Inside argc=%s, value=%s\n' "$#" "$value"
}

set -- 'outer'
demonstrate 'given'
printf 'Outside argc=%s, value=%s\n' "$#" "$value"
```

During the function call, `set --` modifies the function's **positional parameters**. Afterward, the caller still has `outer`. Yet the named variable assignment `value='after'` affects the shell's shared variable.

**Conclusion:** do not equate "function arguments are isolated" with "every variable assigned in a function is isolated."

### 4.2. How to Limit Collisions When Portable POSIX Is Required

If standard `/bin/sh` is mandatory:

- Pass data via **positional parameters** and minimize mutating external variables.
- Use variable names with a **library/function-specific prefix** when assignment in the same shell is truly required.
- Return results via stdout or `return` codes instead of relying on an unwieldy global "result variable."
- When you must isolate **all assignments and directory changes**, run the body inside a **subshell**.
- Do not copy `local` from Bash into a POSIX script and assume every `/bin/sh` supports it.

A prefixed variable name only **reduces the probability of collision**; it does not create true local scope. With nested calls or shared libraries, clean function interface design matters more than renaming.

## 5. Using a Subshell to Isolate State in POSIX Functions

In POSIX shell, parentheses `( ... )` create a **subshell** environment for a group of commands. Variable assignments, current directory changes, and certain shell settings inside do not propagate back to the parent shell.

```sh
current='outside'

isolated() (
    current='inside'
    printf 'Inside current=%s\n' "$current"
)

isolated
printf 'Outside current=%s\n' "$current"
```

This is a function defined with a **subshell compound command** as its body. Its body can still write to stdout or return a status code, but changing `current` does not modify the variable in the parent shell.

To keep syntax explicit across systems, you can also write:

```sh
isolated_task() {
    (
        work_dir='.'
        cd "$work_dir" || exit 3
        printf 'Work dir in subshell: %s\n' "$PWD"
    )
}

isolated_task
```

The block inside `( ... )` has its own environment; once it finishes, **the caller's current directory has not been changed** by the inner `cd`.

### 5.1. A Subshell Does Not Replace an Explicit Data Interface

A subshell limits side effects on the parent shell's variables and working directory, but it is not a "security sandbox":

- If the body creates, modifies, or deletes **files on disk**, those effects persist.
- If it calls external network services or mutates system state, those effects still happen.
- The block's output and exit status still need to be collected.
- Execution overhead and child-process state differences can apply.

Therefore, treat a subshell solely as a mechanism for **isolating shell state**, not an access-control boundary or an undo mechanism for all operations.

### 5.2. Emitting Data from a Subshell via Stdout

```sh
format_label() (
    if [ "$#" -ne 1 ]; then
        printf 'Expected exactly one argument\n' >&2
        exit 2
    fi
    printf 'LABEL:<%s>\n' "$1"
)

if result=$(format_label 'report final'); then
    printf 'Result: %s\n' "$result"
else
    status=$?
    printf 'Format failed: %s\n' "$status" >&2
fi
```

With `$(...)`, the shell captures the command's stdout into `result`; `printf` output sent to stderr inside the function **does not become part of `result`**. In POSIX shell, command substitution strips **trailing** newline characters from output. Hence it suits short text values; do not use it to transport binary data or filename lists that must preserve exact boundaries.

Notice that the assignment `result=$(format_label ...)` in this example is an **assignment in the caller**, so it affects the caller's `result` variable. What is isolated are assignments inside the subshell.

## 6. Bash Adds `local`: Function Variable Scope

In Bash, the `local` builtin creates a variable bound to the function execution context:

```bash
color='blue'

change_color() {
    local color='red'
    printf 'Inside function: %s\n' "$color"
}

change_color
printf 'Outside function: %s\n' "$color"
```

Expected output:

```text
Inside function: red
Outside function: blue
```

The statement `local color='red'` creates a local variable binding, so `color` outside the function remains unchanged after the function returns.

### 6.1. Declaring `local` and Assigning a Value Are Two Different Steps

Common Bash pattern:

```bash
build_label() {
    local name
    local prefix='report'
    name=$1
    printf '%s:%s\n' "$prefix" "$name"
}

build_label 'alpha'
```

Declaring `local name` separates the `name` binding from any outer variable with the same name. When code needs to handle errors from subcommands, separating **declaration** from **assignment via command substitution** also avoids a status trap:

```bash
# Not recommended when the original error code must be preserved:
# local output=$(some_command)

# Prefer separating:
local output
if output=$(some_command); then
    printf 'OK: %s\n' "$output"
else
    status=$?
    printf 'Command failed: %s\n' "$status" >&2
    return "$status"
fi
```

This block is a **snippet meant to sit inside a Bash function**; `some_command` is a placeholder to replace with a real command. Writing `local output=$(command)` as a single statement can make the final status reflect the `local` builtin, losing the command substitution's exit code. Separating the steps lets you inspect the `status` of the command-substitution assignment directly.

### 6.2. `local` Is Only for Bash Functions (and Not POSIX)

Do not place `local name=value` at the top level of a Bash script and assume it is always valid. In Bash, `local` is for function contexts; some environments have special behaviors that should not be relied upon.

With `#!/bin/sh`, the safe rule is **do not use `local`** if you must run across diverse POSIX shells. If your target environment is explicitly Bash, use `#!/usr/bin/env bash` (when Bash in `PATH` is trusted) or a Bash shebang appropriate to the deployment system, and test under that exact interpreter.

### 6.3. Bash Uses Dynamic Scoping for `local` Variables

A counter-intuitive detail: Bash normally uses **dynamic scoping** for local variables. A function called *inside* another function can see the caller's `local` bindings:

```bash
show_context() {
    printf 'Nested sees: %s\n' "$context"
}

outer() {
    local context='only inside outer'
    show_context
}

context='global value'
outer
printf 'After call: %s\n' "$context"
```

The `show_context` function can read `outer`'s local `context` even though it is **defined outside** `outer`. After `outer` returns, the outer value remains `global value`.

Thus `local` is not equivalent to *lexical scope* in JavaScript or Python. A helper that fails to declare its own variable of the same name can accidentally read or mutate its caller's local variable.

**Better design:** pass important data as arguments, minimize dependence on implicitly inherited variables, choose clear variable names, and use `local` in every Bash function that owns state.

## 7. Bash: Global Variables, Intentional Mutation, and Namerefs

A Bash function can intentionally update a caller's variable. This is a **side effect** that needs an explicit contract because it couples the function to the calling environment:

```bash
total=0

add_one() {
    total=$((total + 1))
}

add_one
add_one
printf 'Total=%s\n' "$total"
```

The expected output is `Total=2`. This can be valid when managing a single counter in a script. However, if a library also uses a variable named `total`, the two sides can interfere with each other.

### 7.1. Return Data Instead of Mutating an Implicit Variable

For standalone computational functions, returning **data via stdout** is usually easier to test:

```bash
next_number() {
    local current=$1
    printf '%s\n' "$((current + 1))"
}

count=2
if next=$(next_number "$count"); then
    count=$next
else
    status=$?
    printf 'Failed: %s\n' "$status" >&2
fi
printf 'Count=%s\n' "$count"
```

`next_number` does not mutate `count` directly; the caller decides whether to accept the new value. The example uses `local current=$1` because it assigns from an already-present argument; when assigning the result of a command that can fail, separate declaration and assignment as explained earlier.

**Note:** arithmetic expansion has Bash integer range limits; if `current` comes from untrusted data, validate it as numeric before using `$((...))`.

### 7.2. Assigning Globals with `declare -g` Is Bash-Specific

In Bash versions supporting `declare -g`, you can explicitly declare/write a variable in global scope even from inside a function:

```bash
set_mode_global() {
    declare -g app_mode='preview'
}

set_mode_global
printf 'Global mode=%s\n' "$app_mode"
```

This behavior is **not part of POSIX `sh`** and should be used sparingly, because the helper mutates state beyond its parameter list. Do not use `declare -g` as a workaround to avoid designing explicit inputs and outputs.

### 7.3. Nameref `local -n`: Advanced and Side-Effect-Prone

Modern Bash versions support *namerefs*:

```bash
set_target() {
    local -n target_ref=$1
    target_ref=$2
}

result='old'
set_target result 'new'
printf 'Result=%s\n' "$result"
```

Here `target_ref` references the variable whose **name was passed in**. If uncontrolled, an arbitrary variable name supplied by a user can cause the function to write into unexpected state. This is a **Bash-specific feature**, not POSIX syntax, and should not be used in shared libraries when passing data via stdout/arguments suffices.

When a nameref is truly needed, validate the target name, avoid name collisions, and test on all supported Bash versions.

## 8. Shell Libraries, `.`/`source`, and When Variables Change

A shell library file typically contains function definitions for other scripts to load and use. In POSIX `sh`, the **`. path`** syntax (*dot command*) executes the file's contents in the **current shell environment**:

```sh
# Example when the library file already exists:
# . './lib/format.sh'
# format_value 'alpha beta'
```

Bash supports both `. file` and `source file`. The `source` keyword is not in POSIX `sh`, so a portable library should be loaded with `.`.

### 8.1. Loading a Library Does **Not** Create a New Namespace

If the loaded file contains:

```sh
# Illustrative library content:
format_item() {
    printf 'ITEM:<%s>\n' "$1"
}

library_mode='verbose'
```

then dot-sourcing can define `format_item` **and** modify `library_mode` directly inside the calling script. It is not like running a separate process. If the library alters `PATH`, `IFS`, `PWD`, `set` flags, or `trap` unintentionally, subsequent commands may behave differently.

Therefore, a good library should:

- Primarily **define functions**, avoiding top-level logic with side effects at load time.
- Avoid top-level `exit`, which can terminate the **entire calling shell**.
- Use clear function prefixes such as `lib_format_item` to reduce accidental overrides.
- Specify which configuration variables may be read/written and document all side effects.
- Load **only trusted library files**; dot-sourcing executes their code with the calling shell's privileges.

### 8.2. Loading via Trusted Paths and Quoting

Paths with spaces must be quoted:

```sh
library_path='./shared scripts/format.sh'

# Use only when the file is controlled and exists:
# . "$library_path"
```

The POSIX dot `.` command has `PATH`-search rules when the filename contains no slash, along with shell-specific details. Do not rely on the current directory always being searched first. Use **explicit paths** to avoid accidentally loading an identically named file from an untrusted directory.

In some environments, relative paths resolve from the **current working directory**, not automatically from the script's own directory. If the library should be located relative to the script, determine and verify the path-construction rule for that environment rather than assuming `./lib/...` always works regardless of where the script was invoked.

### 8.3. Library Functions Usually See Caller Variables

A POSIX/Bash function loaded into the current shell can reference variables already defined in the caller:

```sh
prefix='caller'

label() {
    printf '%s:%s\n' "$prefix" "$1"
}

label 'alpha'
```

This is convenient for shared configuration, yet it creates an **implicit dependency**: if the caller sets `prefix` differently, output changes without the function signature showing it. For functions reused across multiple places, prefer:

```sh
label_explicit() {
    label_prefix=$1
    label_value=$2
    printf '%s:%s\n' "$label_prefix" "$label_value"
}

label_explicit 'caller' 'alpha'
```

This makes the dependency explicit through two arguments, though it still assigns **non-local** variables `label_prefix` and `label_value` in POSIX `sh`. A version that avoids temporary assignments altogether can be written:

```sh
label_no_state() {
    if [ "$#" -ne 2 ]; then
        return 2
    fi
    printf '%s:%s\n' "$1" "$2"
}

label_no_state 'caller' 'alpha'
```

This is a more reusable pattern because the function has an **explicit parameter list**, modifies no shared variables, and runs no setup logic at source time.

## 9. Shell Variables, Environment Variables, and Functions Are Not Automatically Exported to Child Processes

**Shell variables** live in the current shell's working environment; **environment variables** are passed to child processes when the shell invokes another program if marked with `export`.

```sh
project_mode='preview'
export project_mode

sh -c 'printf "Child sees: %s\n" "$project_mode"'
```

In this example, the child `sh` process can read `project_mode` because the variable was exported.

Without exporting, an ordinary child shell does not receive the variable as part of its inherited environment. You can export at assignment time:

```sh
export project_mode='verify'
sh -c 'printf "Mode=%s\n" "$project_mode"'
```

### 9.1. Exporting a Variable Does Not Make It a Function Parameter

When calling a **function in the same shell**, the function can read unexported shell variables because it runs inside the current environment. `export` only controls the **environment passed to child processes**, not local/global function scoping policy.

| Data | Same-Shell Function | Child Process |
| --- | --- | --- |
| Arguments `"$@"` | Received explicitly via call | Received only if caller passes them at launch |
| Unexported shell variable | Readable in the shell | Not automatically placed in environment |
| Exported variable (`export`) | Readable in the shell | Inherited via environment on launch |
| Shell function definition | Available in the defining/loading shell | Not part of standard POSIX environment |

Some Bash setups support `export -f function_name` to pass function definitions through a special mechanism to child Bash processes, but this is **not a POSIX feature**, is unreliable across different interpreters, and carries security/environment-coupling risks. Prefer placing functions in managed libraries and loading them explicitly when child processes need them.

### 9.2. The Environment Is Not a Safe Place to Hide Secrets

Environment variables can be inspected by child processes, diagnostic tools, or users with appropriate system permissions. Do not export tokens, passwords, or sensitive strings unnecessarily just so another function in the **same shell** can read them.

When a specific program requires a secret, design a proper provisioning/revocation mechanism and minimize the scope of processes that have access. `export` is not an encryption or secret-protection mechanism.

## 10. Variable Scope with Pipelines, Subshells, and Command Substitution

The shell has several constructs that execute commands in a different environment from the **calling shell**. If a function is called inside one, its variable assignments may not return to the caller, even without `local`.

### 10.1. Subshells Created by Parentheses

```sh
status_text='before'

update_status() {
    status_text='after'
}

(
    update_status
    printf 'Subshell: %s\n' "$status_text"
)

printf 'Caller: %s\n' "$status_text"
```

The subshell sees `after`, whereas the caller typically still sees `before`. The `( ... )` construct creates an environment boundary; it does not turn every variable in the function into a local variable of the function itself.

### 10.2. Command Substitution Creates a Result Boundary

```sh
state='original'

emit_value() {
    state='changed inside substitution'
    printf 'data\n'
}

value=$(emit_value)
printf 'value=<%s>; state=<%s>\n' "$value" "$state"
```

`value` holds `data`, while the caller's `state` normally remains `original`. This pattern is great for "take arguments → produce one value" functions, provided you remember that command substitution:

- Captures **stdout**, not stderr automatically.
- Strips trailing newlines from the result.
- Is not a safe transport for NUL bytes or arbitrary filename lists.
- Has an **exit status** that must be checked, even if stdout already contains data.

### 10.3. Pipelines Can Run Functions in an Environment That Does Not Update the Caller

```sh
count=0

printf 'a\nb\n' |
while IFS= read -r line; do
    count=$((count + 1))
done

printf 'Outside count=%s\n' "$count"
```

In many POSIX shells, the `while` loop after a pipe executes in a subshell, leaving `count` outside equal to `0`. Standards and implementations vary on pipeline-stage execution environments, so **portable scripts must not rely on variable assignments inside a pipeline propagating outward**.

When data is already in a file, you can write:

```sh
count=0
while IFS= read -r line; do
    count=$((count + 1))
done < 'input.txt'
printf 'Count=%s\n' "$count"
```

This requires `input.txt` to exist and be readable. Because redirection applies to the **entire loop** rather than creating a pipeline, incrementing `count` occurs in the current shell. If reading fails, check the actual tool's status and handle EOF per data requirements.

### 10.4. `return` Status Differs from Function Stdout

In Bash/POSIX, `return N` is an **exit status**, not "returning an integer as the value of a function call expression."

```sh
make_output() {
    printf '%s\n' 'value-123'
    return 7
}

if result=$(make_output); then
    printf 'Success: %s\n' "$result"
else
    code=$?
    printf 'Function returned code %s; captured output=<%s>\n' "$code" "$result" >&2
fi
```

A function can **emit data before failing**, so `result` may hold `value-123` even though the status is `7`. If data must be complete before use, the caller must check status and validate the output.

For complex payloads, rather than packing multiple fields into one string and decoding via word splitting, use a structured protocol: properly escaped JSON/CSV, validated intermediate files, or an appropriate language API.

## 11. Bash: Functions Handling Multiple Arguments and Arrays

Bash has **indexed arrays** and **associative arrays** (depending on version), whereas **POSIX `sh` does not guarantee Bash array support**. If a Bash function needs to preserve filenames containing spaces, arrays can help:

```bash
list_files() {
    local -a items=( "$@" )
    local item
    for item in "${items[@]}"; do
        printf 'FILE=<%s>\n' "$item"
    done
}

list_files 'quarter 1.csv' 'quarter 2.csv' '*.txt'
```

The syntax `"${items[@]}"` preserves each array element as a separate argument. Avoid `"${items[*]}"` when iterating over elements, because it produces one combined string.

### 11.1. Passing an Array from Caller to Function

```bash
paths=( 'file one.txt' 'file two.txt' '' )

consume_paths() {
    local path
    printf 'Count=%s\n' "$#"
    for path in "$@"; do
        printf '  <%s>\n' "$path"
    done
}

consume_paths "${paths[@]}"
```

The function receives all three arguments, including the empty element. Do not write `consume_paths $paths` to pass the whole array: an unquoted expansion does not preserve the elements.

### 11.2. When to Choose Arrays vs. `"$@"`?

- If you only need to **receive and forward an argument list**, `"$@"` is simpler and works in POSIX `sh`.
- If Bash needs to **append, remove, or index elements**, an array is usually better suited.
- If data is a path list from `find`, remember paths can contain newlines and arbitrary characters; do **not** read them by splitting strings on whitespace. Use a NUL-delimited stream or a boundary-preserving mechanism verified on the target Bash version.

Bash arrays do not automatically make an argument list safe for an **untrusted** command. You still must know how the target program interprets leading `-` names, relative paths, and special characters.

## 12. PowerShell: Declaring Function Parameters with `param(...)`

PowerShell uses a different parameter declaration and **parameter binding** mechanism than POSIX shells. A function can accept parameters by name, by position, with types, and with default values:

```powershell
function Get-Label {
    param(
        [string]$Name,
        [string]$Prefix = 'item'
    )

    '{0}:{1}' -f $Prefix, $Name
}

Get-Label -Name 'report final'
Get-Label -Prefix 'file' -Name 'data.csv'
```

Values produced by the final expression become PowerShell **Success output**. In PowerShell, function calls can emit **objects** onto the pipeline rather than merely writing byte streams to stdout as in POSIX `sh`.

### 12.1. Named and Positional Parameters

```powershell
function Show-Item {
    param(
        [Parameter(Position=0)]
        [string]$Name,

        [Parameter(Position=1)]
        [int]$Count = 1
    )

    "Name=$Name; Count=$Count"
}

Show-Item 'alpha' 3
Show-Item -Count 3 -Name 'alpha'
```

PowerShell can **bind** values to parameters by position or by name, and **coerce types** on input. A string that cannot convert to `[int]` can trigger a binding error before the function body executes. This differs from POSIX `[ "$value" -eq N ]`, where the function itself must choose how to validate.

Do not assume a string resembling `-Name` is always treated as literal data when calling a PowerShell function: PowerShell syntax has rules for recognizing **named parameters**. When clarity is needed, pass arguments by verified parameter name or design the interface accordingly.

### 12.2. Unbound Arguments May Appear in `$args`

PowerShell provides the automatic `$args` variable for unbound arguments in applicable function/script contexts; in advanced functions or strict parameter bindings, unrecognized arguments behave differently.

```powershell
function Show-Unbound {
    param([string]$Name)
    "Name=$Name"
    "Extra count=$($args.Count)"
}

Show-Unbound 'alpha' 'extra-1' 'extra-2'
```

In Bash, `$#` typically represents the total number of arguments passed to the function. In PowerShell, you cannot inspect `$args.Count` and treat it as the total parameter count, because bound values have already been assigned to named parameters such as `$Name`.

### 12.3. `$PSBoundParameters` Shows Which Parameters Were Explicitly Supplied

```powershell
function Show-Configuration {
    param(
        [string]$Name = 'default',
        [int]$Retries = 0
    )

    if ($PSBoundParameters.ContainsKey('Retries')) {
        "Caller explicitly supplied Retries=$Retries"
    } else {
        "Retries used default value $Retries"
    }
}

Show-Configuration
Show-Configuration -Retries 0
```

Both invocations have `$Retries` equal to `0`, yet `$PSBoundParameters` distinguishes **omitting the parameter** from **explicitly supplying `0`**. This distinction is valuable when defaults and explicit caller overrides carry different semantics.

### 12.4. Validating Parameters with PowerShell Attributes

```powershell
function Set-DemoMode {
    param(
        [ValidateSet('preview','verify','apply')]
        [string]$Mode = 'preview'
    )

    "Selected mode: $Mode"
}

Set-DemoMode -Mode 'verify'
```

- `ValidateSet` restricts valid values for PowerShell parameter binding. This example only displays the mode and makes no system changes.
- `[Parameter(Mandatory)]` can require a parameter, though PowerShell may prompt interactively if omitted in some contexts; for non-interactive automation, design explicit error reporting and test the actual invocation mode.
- Do not include secrets in validation error messages if sensitive values might appear in logs.

## 13. Variable and Function Scope in PowerShell

PowerShell has a **scoping** system distinct from both POSIX `sh` and Bash. Calling a normal function in PowerShell typically creates a **child scope**: the function can see variables from parent scopes unless shadowed, while an unqualified assignment creates or modifies a variable in the **current scope**.

Example:

```powershell
$Color = 'blue'

function Set-ColorLocally {
    $Color = 'red'
    "Inside: $Color"
}

Set-ColorLocally
"Outside: $Color"
```

Normally this outputs `Inside: red` and `Outside: blue`. This contrasts with `color='red'` inside a POSIX `sh` function, which does not create a local variable. However, an object read from a parent scope can still have its **properties or contents mutated** by reference; reassigning a variable name and mutating the underlying object are not the same operation.

### 13.1. Common Scopes

| Scope | Operational Meaning |
| --- | --- |
| `local` | The current scope, e.g., the currently executing function's scope |
| `script` | The scope of the enclosing script or module, depending on context |
| `global` | The global scope of the PowerShell session |
| `private` | Restricts visibility of a variable in child scopes under PowerShell rules |

PowerShell supports **scope modifier** syntax:

```powershell
# Illustrative; do not run if you do not want to modify session state:
# $global:AppMode = 'preview'
# $script:Counter = 0
# $local:Temporary = 'only here'
# $private:InternalNote = 'internal'
```

Do not confuse `$script:...` with `$global:...`: inside a module, script scope belongs to that module's private state; inside a script file, it belongs to that script. `global` has a wider reach and easily causes collisions between commands or tools sharing a session.

### 13.2. Intentionally Updating a `$script:` Variable

Suppose the following sits inside a script or module managing a counter:

```powershell
$script:RequestCount = 0

function Add-RequestCount {
    $script:RequestCount = $script:RequestCount + 1
}

Add-RequestCount
Add-RequestCount
"RequestCount=$script:RequestCount"
```

The function intentionally updates a variable outside its local scope. This is an example of **intentional shared state**, not behavior every function should have. For parallel or reusable tasks, passing data in and returning explicit results is easier to reason about.

### 13.3. PowerShell Dot-Sourcing vs. Normal Script Invocation

PowerShell provides `. ./helpers.ps1` to **dot-source** a file into the current scope:

```powershell
# When helpers.ps1 is controlled and exists:
# . ./helpers.ps1
# Get-HelperResult -Name 'alpha'
```

Calling a script via the `&` operator:

```powershell
# Also with a verified script:
# & ./helpers.ps1
```

normally runs the script in a **child scope**, so variables and functions defined inside do not automatically become part of the caller's scope. When dot-sourcing, definitions and assignments in the file can directly affect the current scope.

**Safety principle:** dot-source only trusted content, because it is **code execution**, not reading a harmless data file. To distribute a PowerShell library with a managed interface, use a module with explicit exports instead of loading everything into global scope.

### 13.4. PowerShell Modules Have Their Own Scope and Export Mechanism

In a PowerShell script module `.psm1`, you can export functions meant as public API:

```powershell
# Illustrative content of a managed module:
function Get-PublicLabel {
    param([string]$Name)
    "PUBLIC:$Name"
}

function Get-InternalLabel {
    param([string]$Name)
    "INTERNAL:$Name"
}

Export-ModuleMember -Function Get-PublicLabel
```

When the module is properly imported, `Get-PublicLabel` is the public function per the export choice; `Get-InternalLabel` is not exported by this statement. This is how to organize a **PowerShell library** with an intentional interface.

Do not paste that snippet into a regular PowerShell session expecting `Export-ModuleMember` to behave as it does inside a module: the cmdlet requires a **valid module context**.

## 14. PowerShell: Forwarding Parameters via Splatting

When a wrapper calls another function, manually retyping every parameter risks dropping options. PowerShell offers **splatting**, passing a hashtable or array's contents as parameters in a call.

### 14.1. Forwarding Bound Parameters

```powershell
function Show-Target {
    param(
        [string]$Name = 'unnamed',
        [int]$Retries = 0
    )
    "Target Name=$Name; Retries=$Retries"
}

function Invoke-Wrapper {
    param(
        [string]$Name = 'unnamed',
        [int]$Retries = 0
    )

    Show-Target @PSBoundParameters
}

Invoke-Wrapper -Name 'alpha' -Retries 2
```

- `$PSBoundParameters` holds the parameters explicitly bound to the current command; `@PSBoundParameters` in an argument position is **splatting** syntax.
- Parameters omitted by the caller that fall back to defaults **are not necessarily present in `$PSBoundParameters`**. If the wrapper and target function have different defaults, splatting only bound parameters can behave differently from passing all values.
- Only forward parameters that the target command supports. A parameter valid for the wrapper is not automatically valid for the target function.

### 14.2. Splatting an Array Positionally

```powershell
function Show-Two {
    param(
        [Parameter(Position=0)][string]$First,
        [Parameter(Position=1)][string]$Second
    )
    "First=<$First>; Second=<$Second>"
}

$values = @('alpha beta', 'gamma')
Show-Two @values
```

These are two positional arguments, **not** a string split by PowerShell at the space in `alpha beta`.

When invoking **native** programs, passing argument arrays and preserving quotes/empty strings also depends on how PowerShell marshals arguments to external processes. Windows PowerShell 5.1 and PowerShell 7+ differ in details; test on the **exact target version and program** rather than extrapolating from pure PowerShell functions.

### 14.3. Avoid Turning Parameters into a Command String and Re-Executing

Do not build a PowerShell command string containing untrusted values and pass it to `Invoke-Expression`. Data containing quotes, delimiters, or special expressions can be **interpreted as code**.

Instead:

- Invoke target functions or programs with **named/positional parameters**.
- Use array/hashtable splatting when forwarding multiple values.
- Validate types and allowed domains using attributes like `ValidateSet`.
- Separate output data from diagnostics and check cmdlet/native errors per contract.

## 15. Return Data in PowerShell Differs from Bash `return`

A PowerShell function can emit data to the Success stream via **expressions**, `Write-Output`, or `return value`:

```powershell
function Get-Square {
    param([int]$Value)
    return ($Value * $Value)
}

$result = Get-Square -Value 4
"Square=$result"
```

Here `return ($Value * $Value)` places the value **16** onto the result stream and exits the function; it **does not mean** "terminate the PowerShell process with exit code 16."

### 15.1. PowerShell Has Implicit Output

```powershell
function Get-DemoOutput {
    'first'
    Write-Output 'second'
    return 'third'
}

$items = @(Get-DemoOutput)
$items
```

The function can emit three strings on success because uncaptured expressions flow onto the pipeline output. An accidental debug statement emitting output can corrupt a machine-readable data interface.

Use `Write-Verbose`, `Write-Warning`, or an appropriate diagnostic mechanism for operational messages; do not interleave logs on the Success stream when downstream consumers expect a specific object or JSON.

### 15.2. Non-Terminating Errors Do Not Automatically Halt a PowerShell Function

```powershell
function Get-RequiredItem {
    param([string]$Path)

    try {
        Get-Item -LiteralPath $Path -ErrorAction Stop
    } catch {
        Write-Error "Cannot read item: $($_.Exception.Message)"
        throw
    }
}
```

`Get-Item` may emit an error record if the file does not exist; `-ErrorAction Stop` turns matching errors into terminating errors so `catch` runs. `throw` signals failure to the caller; this differs from `return 2` in Bash, which **returns a numeric status code**.

In PowerShell, `$?` is the boolean status of the most recent operation; `$LASTEXITCODE` typically holds the exit code of the last native program where applicable. Do not use them interchangeably, and do not use `return 7` to report a native exit code to CI: at a dedicated entry point, use `exit 7` when the contract requires it.

### 15.3. Return Objects Instead of Mutating Global Variables

```powershell
function Test-Record {
    param([string]$Name)

    [pscustomobject]@{
        Name    = $Name
        IsValid = -not [string]::IsNullOrWhiteSpace($Name)
    }
}

$record = Test-Record -Name 'alpha'
if ($record.IsValid) {
    "Valid name: $($record.Name)"
}
```

Instead of writing to `$global:Result` and forcing the caller to hunt for it, the function returns an object with **two named properties**. This fits PowerShell's object pipeline, avoids implicit-state coupling, and is easy to test.

## 16. Quick Comparison: POSIX `sh`, Bash, and PowerShell

| Aspect | POSIX `sh` | Bash | PowerShell |
| --- | --- | --- | --- |
| Function declaration | `name() { ...; }` | Same form; plus extensions | `function Name { param(...) ... }` |
| Function arguments | `$1`, `$2`, `$#`, `"$@"` | Same as POSIX, plus Bash arrays | Named/positional parameters in `param` |
| 10th parameter | `${10}` | `${10}` | Via parameter name / bound argument |
| Temporary local variables | `local` builtin not guaranteed | `local` in functions; dynamic scope | Child scope by default; scope modifiers |
| Assignment side effects | Can modify caller shell variables | Unless shadowed by `local` or isolated | Unqualified assignment targets current scope |
| Environment isolation | Subshell `( ... )` | Subshell, pipeline, command substitution | Script/scope, jobs/runspaces by context |
| Loading libraries | `. path` | `. path` or `source path` | Dot-source or `Import-Module` |
| Forwarding parameters | `target "$@"` | `target "$@"` or arrays | Array/hashtable splatting, `@PSBoundParameters` |
| Data results | Usually stdout | Usually stdout | Success stream of objects |
| Status signaling | `return N`; `$?` | `return N`; `$?` | Errors/`$?`; `return value` is output, not exit code |

### 16.1. Do Not Port Syntax Literally Across Shells

A Bash example using `local -a values=( "$@" )` will not run properly on `/bin/sh` without arrays. A PowerShell example using `$script:Counter` is not equivalent to assigning `counter=...` inside a POSIX `sh` function. When authoring multi-platform libraries, decide the **supported execution environment** first, then design and test the function interface accordingly.

## 17. Synthesis Example: Clean Function Interfaces Without Mutating Shared Variables

Requirement: accept a **mode** and a **name**. The function validates argument count, checks that the mode is in the allowlist, and checks that the name is non-empty. If valid, it prints **one data line**. On error, it prints a message to stderr and returns an explicit code. The caller uses the data only when the function succeeds.

### 17.1. POSIX `sh` Version: Explicit Parameters and Return Codes

Save the following in a separate script file, such as `format-record.sh`:

```sh
#!/bin/sh

format_record() {
    if [ "$#" -ne 2 ]; then
        printf 'ERROR: MODE and NAME are required\n' >&2
        return 2
    fi

    case $1 in
        preview|verify)
            ;;
        *)
            printf 'ERROR: invalid mode\n' >&2
            return 2
            ;;
    esac

    if [ -z "$2" ]; then
        printf 'ERROR: name must not be empty\n' >&2
        return 2
    fi

    printf '%s:%s\n' "$1" "$2"
}

if record=$(format_record "$@"); then
    printf 'RESULT=<%s>\n' "$record"
    exit 0
else
    result_status=$?
    printf 'Format failed: %s\n' "$result_status" >&2
    exit "$result_status"
fi
```

Invocation example:

```sh
sh ./format-record.sh preview 'report final'
status=$?
printf 'Caller status=%s\n' "$status"
```

Expected data output is `RESULT=<preview:report final>` with status **0**. On missing arguments or invalid mode, the caller receives **2**.

Why is this pattern easy to reuse?

- The function uses **`$#`, `$1`, and `$2`** as an explicit interface without reading `mode` or `name` from the caller.
- No temporary variables are needed inside the function, avoiding accidental overwrites in POSIX `sh` scope.
- Names with spaces stay **one argument** thanks to `"$@"`.
- Data goes to stdout, error messages go to stderr, and `return` codes stay separate from data.
- When using command substitution, the script **checks status before using `record`**; if the function emits partial data and then fails, the caller never publishes the result.

This is an example of building **a single text value**, not general-purpose structured encoding. If the name contains a newline, the record may also contain a newline; if downstream systems require a single line, validate or escape that character per the data contract.

### 17.2. Bash Version: `local` Variables with the Same Contract

```bash
format_record_bash() {
    if (( $# != 2 )); then
        printf 'ERROR: need MODE and NAME\n' >&2
        return 2
    fi

    local mode=$1
    local name=$2

    case $mode in
        preview|verify) ;;
        *) printf 'ERROR: unsupported mode\n' >&2; return 2 ;;
    esac

    if [[ -z $name ]]; then
        printf 'ERROR: empty name\n' >&2
        return 2
    fi

    printf '%s:%s\n' "$mode" "$name"
}

if record=$(format_record_bash preview 'report final'); then
    printf 'RESULT=<%s>\n' "$record"
else
    status=$?
    printf 'Failed with status %s\n' "$status" >&2
fi
```

The function uses `local mode` and `local name` to prevent temporary variables from colliding with caller variables. At the same time, it uses `(( ... ))` and `[[ ... ]]`, so it is **Bash-only**, not POSIX `sh`. If preserving the exit code of a command substitution is needed, separate `local result` and `result=$(command)` as shown in Section 6.1.

### 17.3. PowerShell Version: Result Object and Parameter Binding

```powershell
function New-Record {
    param(
        [ValidateSet('preview', 'verify')]
        [string]$Mode,

        [string]$Name
    )

    if ([string]::IsNullOrWhiteSpace($Name)) {
        throw 'Name must not be empty'
    }

    [pscustomobject]@{
        Mode = $Mode
        Name = $Name
    }
}

try {
    $record = New-Record -Mode 'preview' -Name 'report final'
    "RESULT=<$($record.Mode):$($record.Name)>"
} catch {
    [Console]::Error.WriteLine("Format failed: $($_.Exception.Message)")
}
```

In PowerShell:

- `ValidateSet` checks the mode during parameter binding.
- `$Name` is a parameter in the function's scope; there is no need to write `$global:Name`.
- The function returns **an object** rather than a hand-concatenated string; callers can access `Mode` and `Name` independently.
- `throw` passes errors to the caller to handle with `try/catch`. If a **process exit code** must reach CI, the PowerShell entry point decides `exit N` per its own contract.

This example neither writes nor deletes files. In real applications, error handling should distinguish safe public messages from sensitive data to avoid leaking secrets into logs.

## 18. Common Mistakes When Passing Parameters and Managing Scope

| Symptom | Common Cause | How to Fix |
| --- | --- | --- |
| Filename with spaces splits into multiple items | Unquoted `$@` or misused `"$*"` | Use `"$@"` to preserve each argument separately |
| Function sees a different `$1` than the script | Positional parameters change per function call | Decouple function interface from script args; check `$#` |
| `$0` is not the function name | `$0` remains the shell/script name in POSIX/Bash | Do not use `$0` to detect the function name |
| Caller variable mutates after calling POSIX function | Named variable assignments in functions are not local | Avoid shared assignments; use subshells or explicit arg/stdout design |
| `local: not found` under `sh` | `local` is not guaranteed by POSIX `sh` | Explicitly run Bash or write POSIX design without `local` |
| Bash helper sees another function's `local` variable | Bash uses dynamic scoping | Declare own locals, pass data as parameters, avoid implicit deps |
| Variable incremented in pipeline stays unchanged outside | Pipeline stage may execute in a subshell | Avoid relying on pipeline side effects; use file redirection or output channels |
| `result` variable is empty or missing trailing newline | Command substitution captures stdout and strips trailing LF | Pick an output channel matching the contract; avoid for binary data |
| Function fails yet caller still uses its output | Caller reads stdout without checking status | Check `if result=$(function); then ...` |
| `local output=$(command)` masks failure | `local` builtin status replaces inner command's status | Declare `local output`, then assign and check separately |
| Library alters `PATH` or settings | Dot-source runs directly in the caller's shell | Source trusted libraries and minimize load-time side effects |
| Child process does not see shell variable | Variable was not exported | Use `export name` when environment inheritance is truly needed |
| PowerShell variable changed in function unseen by caller | Default assignment targets child scope | Return values or use intentional scope modifiers |
| Splatting skips wrapper defaults | `$PSBoundParameters` contains only explicitly bound params | Align defaults or explicitly forward required values |
| PowerShell `return 7` does not give CI exit code 7 | `return` emits data on Success stream | Translate failures into `exit 7` at the script entry point when needed |
| PowerShell function prints extra unexpected lines | Bare expressions become implicit output | Separate data from `Write-Verbose`/diagnostic streams |

### 18.1. Logical Diagnostic Sequence

1. Identify which shell is running: POSIX `sh`, which Bash version, or PowerShell.
2. Log the **argument count** and passed values (without printing secrets or sensitive data).
3. Inspect quoting of `"$@"` and variable expansions; confirm no accidental word splitting or globbing occurs.
4. Identify the **execution scope** of the function: current shell, subshell, command substitution, pipeline, or PowerShell child scope.
5. Check whether the library was loaded via **dot/`source`** or run in a separate process/scope.
6. Separate **output values** from **exit status**; capture error codes before logging.
7. Review variable export policy and side effects on environment variables or paths.
8. When forwarding arguments to native tools from PowerShell, verify argument boundaries on the target OS and runtime.

## 19. Practice Exercises with Answers

### Exercise A — Counting Function Parameters, Not Script Parameters

```sh
show_count() {
    printf 'Count=%s\n' "$#"
}

show_count 'one item' '' 'three'
```

**Question:** how many arguments does the function receive?

**Answer:** **3**. `'one item'` is one argument because it is quoted; the empty string `''` is still passed as a real argument.

### Exercise B — How Does `"$@"` Differ from `"$*"`?

```sh
target() {
    printf 'Argc=%s\n' "$#"
}

forward_at() { target "$@"; }
forward_star() { target "$*"; }

forward_at 'a b' 'c'
forward_star 'a b' 'c'
```

**Answer:** `forward_at` makes `target` receive **2** arguments; `forward_star` makes `target` receive **1** concatenated argument. When the API requires preserving individual filenames/values, use `"$@"`.

### Exercise C — The Tenth Parameter

A POSIX shell function receives 10 arguments. Is `$10` guaranteed to fetch the tenth argument?

**Answer:** no. Use **`${10}`** for the tenth argument. When this parameter is mandatory, check `$#` first to avoid missing data; `$0` is still not the function name.

### Exercise D — Named Variables in a POSIX Function

```sh
mode='before'

change_mode() {
    mode='after'
}

change_mode
printf '%s\n' "$mode"
```

**Answer:** in typical POSIX shells, this prints **after**, because named variables are not automatically local inside functions. When isolation is needed, run the function body in `( ... )` and emit data via stdout.

### Exercise E — Does Bash `local` Mutate an Outer Variable?

```bash
value='outside'

demo() {
    local value='inside'
    printf 'Function=%s\n' "$value"
}

demo
printf 'Caller=%s\n' "$value"
```

**Answer:** inside prints `inside`; caller prints `outside`. The `local` variable shadows the outer binding for the duration of the function call. This syntax is not part of the POSIX `sh` standard.

### Exercise F — Bash Dynamic Scoping

```bash
see_value() {
    printf 'Seen=%s\n' "$label"
}

caller() {
    local label='caller-local'
    see_value
}

label='global'
caller
```

**Answer:** `see_value` can print **caller-local**, because Bash allows a called function to read `local` variables in enclosing function scopes **along the call chain**. This is dynamic scoping, not lexical scoping restricted to the text around the function's definition.

### Exercise G — Why Doesn't a Variable Increment Outside a Pipeline?

```sh
count=0
printf 'a\nb\n' |
while IFS= read -r item; do
    count=$((count + 1))
done
printf '%s\n' "$count"
```

**Answer:** in many POSIX shells, the output outside the loop is **0** because the loop stage executes in a subshell. Some shells execute the last pipeline stage differently; never write portable scripts assuming `count` will reliably update across a pipeline.

### Exercise H — Are Stdout Results and Error Codes Independent?

```sh
emit_value() {
    printf 'partial\n'
    return 7
}

if output=$(emit_value); then
    printf 'OK=%s\n' "$output"
else
    status=$?
    printf 'Failed=%s\n' "$status" >&2
fi
```

**Answer:** a function can print `partial` yet still return code **7**. The `else` branch catches the error and does not publish `output` as a successful result. Do not equate "has output" with "succeeded."

### Exercise I — How Does `source` Differ from Running a Separate Script?

**Question:** a POSIX library declares functions and assigns `PATH=...` at the top level. What can happen when `. ./library.sh` is used?

**Answer:** the library runs in the **current shell**, so both function definitions and the `PATH` assignment can affect the caller. If run via `sh ./library.sh`, those shell changes stay inside the child process and do not update the caller. Only load trusted libraries and avoid mutating configuration at load time unless intentional.

### Exercise J — Does PowerShell Create a Child Scope on Function Calls?

```powershell
$State = 'outer'
function Change-State {
    $State = 'inner'
}
Change-State
"State=$State"
```

**Answer:** typically prints **State=outer**, because assigning `$State` inside the function targets the function's scope. If you intentionally want to mutate a script-scoped variable, specify `$script:State` in the appropriate context, though returning a value is preferable.

### Exercise K — Defaults and `$PSBoundParameters`

```powershell
function Test-Options {
    param([int]$Count = 0)
    $PSBoundParameters.ContainsKey('Count')
}

Test-Options
Test-Options -Count 0
```

**Answer:** the first call typically returns `False` and the second returns `True`. `$Count` equals `0` in both cases, but only the second call **explicitly bound** the `Count` parameter.

### Exercise L — Is PowerShell `return 7` a Process Exit Code?

```powershell
function Get-Seven {
    return 7
}

$value = Get-Seven
"Value=$value"
```

**Answer:** `7` is the function's **output value**, not the exit code of the PowerShell process. If an entry point must return a nonzero code to CI, use error handling and `exit N` in the right context.

## 20. Checklist for Designing Maintainable Functions and Libraries

- **Choose the target shell:** pure POSIX `sh`, Bash, or PowerShell? Do not mix `local`, arrays, or `param(...)` across environments.
- **Argument interface:** do you validate `$#` or PowerShell parameter constraints? Are empty values, missing parameters, and defaults specified?
- **Quoting:** when forwarding lists in POSIX/Bash, have you used `"$@"` instead of unquoted `$@` or misused `"$*"`?
- **Variable scope:** can the function unintentionally overwrite caller variables? In Bash, have you used `local` properly and accounted for dynamic scoping?
- **Side effects:** does the function call `cd`, modify `PATH`/`IFS`, set traps, write files, or make external requests? Are those effects documented?
- **Isolated environments:** when using subshells, pipelines, or command substitution, is the caller expecting a variable assignment that cannot propagate back?
- **Libraries:** does loading via `.`/`source` or PowerShell dot-sourcing execute only trusted code and minimize load-time side effects?
- **Environment variables:** only `export` data needed by child processes; never export secrets unnecessarily.
- **Status codes:** distinguish shell `return N` from stdout data, and PowerShell `return value` from entry-point `exit N`.
- **Output:** does the function keep stdout / the Success stream strictly for data, placing diagnostics on stderr / Error / Verbose streams?
- **PowerShell:** have you chosen the right scope modifiers, named parameters, and splatting/`@PSBoundParameters` rules?
- **Testing:** have you tested names with spaces, empty arguments, multiple arguments, child command error codes, nested calls, shadowed scopes, and the real deployment environment?

**Conclusion:** function parameters form the **explicit interface** between caller and helper, while variable scope determines which changes can affect the rest of the script. In POSIX `sh`, rely on positional parameters and `"$@"`, and be cautious because named variables are not automatically local. Bash adds `local` and arrays but still uses dynamic scoping. PowerShell uses `param(...)`, parameter binding, scope modifiers, and splatting to structure function interfaces cleanly. Separating **inputs**, **return data**, **status**, and **side effects** makes command-line libraries safe, testable, and reliable in automation.
