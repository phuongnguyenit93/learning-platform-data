# Tilde and Parameter Expansion

In Bash, a command is not necessarily executed character-for-character as typed. Before passing arguments to a program, the shell performs multiple **expression expansion** steps. Two very common mechanisms are **tilde expansion** and **parameter expansion**.

Example:

~~~bash
printf '%s\n' ~/reports
printf '%s\n' "$HOME/reports"
~~~

In a typical Bash session, both can yield the same path to the `reports` directory inside the user's home directory. However, they **are not interchangeable syntaxes in every context**: `~` is expanded only in specific positions and conditions, whereas `$HOME` is a variable reference subject to quoting rules, unset/empty values, and word splitting.

This lesson belongs to the **Expression Expansion** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. Mastering these two expansions helps you manage paths, `PATH`, environment variables, CLI arguments, and Bash scripts safely and predictably, while distinguishing them from how PowerShell handles paths and variables.

> **Scope:** The examples describe **Bash** behavior. POSIX `sh`, Zsh, and PowerShell differ in several details. Paths in examples are illustrative and do not require creating real directories.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain **tilde expansion** (`~`, `~/...`, `~user`, `~+`, `~-`) and when it occurs.
- Distinguish writing `~/dir`, `"~/dir"`, and `"$HOME/dir"` when invoking CLIs or assigning variables.
- Understand **parameter expansion** with `$name` and `${name}`, as well as variable name boundaries.
- Use default-value, default-assignment, error-reporting, and conditional substitution operators: `-`, `:-`, `=`, `:=`, `?`, `:?`, `+`, `:+`.
- Use length measurement, substring slicing, pattern-based prefix/suffix removal, and string replacement when appropriate.
- Recognize the effects of quoting, `set -u`, word splitting, and pathname expansion on the result.
- Avoid bugs caused by bad `PATH` assignments, omitted quotes, confusing data with shell code, or applying Bash rules directly to PowerShell.

## 2. At Which Step Does the Shell Expand?

Input:

~~~bash
grep -n -- "$pattern" ~/logs/app.log
~~~

Bash does not pass `"$pattern"` or `~/logs/app.log` verbatim to `grep`. It parses the command, processes valid expansions, and prepares the **argument list**.

A general sequence in Bash for the relevant expansion types:

1. **Brace expansion** in supported contexts, such as `{a,b}`.
2. **Tilde expansion** in eligible syntactic positions.
3. **Parameter/variable expansion**, **arithmetic expansion**, and **command substitution**; Bash also supports process substitution where available.
4. **Word splitting** on results not suitably quoted.
5. **Pathname expansion (globbing)** on unquoted patterns.
6. **Quote removal**: stripping quote characters used as syntax.

~~~mermaid
flowchart TD
    A["Bash command line entered by user"] --> B["Syntax parsing and brace expansion"]
    B --> C["Tilde expansion at eligible positions"]
    C --> D["Parameter, arithmetic, command expansion"]
    D --> E["Word splitting and pathname expansion if applicable"]
    E --> F["Syntactic quote removal"]
    F --> G["Program receives prepared arguments"]
~~~

This diagram is a learning model and does not replace detailed rules for assignment words, shell operators, command substitution, or quoting contexts.

**Important consequence:** Bash **does not automatically re-parse** a variable's value into a new shell command. If `value='~'`, reading `"$value"` does not trigger another round of tilde expansion. If a variable contains `;` or quote marks, they do not become shell operators during normal expansion either.

## 3. What Is Tilde Expansion (`~`)?

In Bash, a word starting with an **unquoted `~`** can be recognized as a **tilde-prefix**. Bash replaces an eligible prefix with the corresponding directory path before executing the program.

~~~bash
printf '%s\n' ~
printf '%s\n' ~/Documents
~~~

On a machine whose home is `/home/lan`, illustrative output might be:

~~~text
/home/lan
/home/lan/Documents
~~~

This is **Bash syntax processing**, not a feature of `printf`. The invoked program never sees the `~` character in cases already expanded by Bash.

### Common Tilde Forms

| Bash Syntax | Common Meaning |
| --- | --- |
| `~` | Current user's home directory per Bash rules |
| `~/folder` | Directory `folder` inside home |
| `~user` | Home directory of account `user`, if Bash can look it up |
| `~+` | Current working directory value from `PWD` per Bash rules |
| `~-` | Previous working directory from `OLDPWD`, if set |
| `~+/subdir` | Path beneath the `~+` location |
| `~-/subdir` | Path beneath the `~-` location |

`~+` and `~-` are tied to `PWD`/`OLDPWD`, so they reflect how the shell tracks logical paths. If `OLDPWD` is not set yet, do not assume `~-` always resolves to a valid path.

`~user` requires corresponding account information to resolve. If Bash cannot find the user or an eligible expansion target, the result may keep the string with `~` intact; **do not assume arbitrary usernames always exist**.

### `~` and `$HOME` Are Usually Similar but Not Identical

When `HOME` is validly set, `~` normally uses the home value according to Bash's mechanism. If `HOME` is unset, Bash can still fall back to system account information; exact behavior depends on the environment.

~~~bash
printf 'tilde: <%s>\n' ~
printf 'HOME: <%s>\n' "${HOME-}"
~~~

Both results may match in a normal session, but you should not use that comparison to conclude that `~` is a Bash variable name. **`~` is expansion syntax**, whereas `HOME` is an environment/shell variable that can be assigned, exported, or unset.

## 4. When Is the Tilde Not Expanded?

Tilde expansion **does not happen everywhere a `~` character appears**.

~~~bash
printf '<%s>\n' ~
printf '<%s>\n' "~"
printf '<%s>\n' '~'
printf '<%s>\n' \~
printf '<%s>\n' prefix~
~~~

In a normal Bash session:

- `~` at the start of a word and unquoted can expand to home.
- `"~"` and `'~'` preserve the tilde because the `~` is quoted.
- `\~` uses a backslash to protect the tilde, so it is passed verbatim.
- `prefix~` keeps `~` in the middle of the word; it is **not a valid tilde-prefix at the start of a word**.

When writing a literal path that contains spaces after the tilde, quote only the segment containing spaces, not the tilde itself:

~~~bash
printf '%s\n' ~/"my reports"
~~~

Here the `~` part remains eligible for expansion, while `"my reports"` is preserved as a single path component with a space. Conversely:

~~~bash
printf '%s\n' "~/my reports"
~~~

passes **a literal string starting with `~`** in Bash instead of converting it to home.

**Practical rule:** when a path value is constructed from variables, use `"$HOME/..."` or an explicit base path instead of expecting a `~` to be expanded again after variable expansion.

## 5. Tilde Expansion in Assignments and `PATH`

Besides the start of an ordinary word, Bash performs tilde expansion in an **assignment word** at eligible positions, such as immediately after `=` or after a `:` in the assigned value.

~~~bash
# The ~ immediately after = in an assignment word.
project_dir=~/projects

# ~ can also be expanded in PATH components after :.
PATH=~/bin:~/.local/bin:$PATH
export PATH
~~~

This is **Bash** behavior; when using another shell, especially POSIX `sh`, verify compatibility.

Compare:

~~~bash
first=~/projects
second="~/projects"
third="$HOME/projects"

printf 'first:  <%s>\n' "$first"
printf 'second: <%s>\n' "$second"
printf 'third:  <%s>\n' "$third"
~~~

When home is `/home/lan`:

~~~text
first:  </home/lan/projects>
second: <~/projects>
third:  </home/lan/projects>
~~~

In `second="~/projects"`, the tilde is quoted and therefore not tilde-expanded. In `third="$HOME/projects"`, however, **parameter expansion still works inside double quotes**.

### Why Should You Usually Use `$HOME` When Building `PATH`?

Readable pattern:

~~~bash
export PATH="$HOME/.local/bin:$PATH"
~~~

Inside double quotes, `$HOME` and `$PATH` still expand and the value stays inside **one assignment word**. If you write:

~~~bash
export PATH="~/.local/bin:$PATH"
~~~

then the `~` inside the quoted string **does not become home**. The directory may be recorded literally starting with a tilde, causing command lookup to fail or search the wrong location.

Do not experiment with `PATH` changes in an important live session without knowing the impact. Use a subshell to test:

~~~bash
(
  PATH="$HOME/.local/bin:$PATH"
  export PATH
  printf 'PATH thử nghiệm: %s\n' "$PATH"
)
~~~

After the subshell exits, the outer shell's `PATH` remains unchanged.

## 6. Tilde Expansion Does Not Re-Run After Parameter Expansion

A common mistake is storing `~` in a variable and expecting Bash to turn it into home at the point of use:

~~~bash
path='~/reports'

printf '<%s>\n' "$path"
~~~

Result:

~~~text
<~/reports>
~~~

The reason is that tilde expansion happens **before** parameter expansion at positions Bash permits. A `~/reports` value produced **by variable expansion** is not re-scanned as a new tilde expression.

The right design:

~~~bash
path="$HOME/reports"
printf '<%s>\n' "$path"
~~~

If input is a user-supplied string containing `~`, "manually expanding" it requires an explicit **path-handling contract**. Never use `eval` to turn data into Bash syntax: `eval` can execute unintended commands.

### Also Avoid Joining Paths with Unquoted Expansions

~~~bash
folder='my reports'

# Recommended:
printf '<%s>\n' "$HOME/$folder"

# Bug-prone: unquoted variable expansion can produce multiple arguments.
printf '<%s>\n' $HOME/$folder
~~~

`"$HOME/$folder"` preserves one path argument. Using `~` does not solve word splitting issues caused by unquoted variable expansions.

## 7. Parameter Expansion: `$name` and `${name}`

**Parameter expansion** is the mechanism for retrieving or transforming the value of a parameter in Bash: a named variable, positional parameter, special parameter, or array element in supported contexts.

~~~bash
name='Lan'

printf 'Xin chào %s\n' "$name"
printf 'Xin chào %s\n' "${name}"
~~~

Both read the value of `name`.

### Braces Delimit Name Boundaries

~~~bash
prefix='app'

printf '%s\n' "${prefix}_log"
printf '%s\n' "$prefix.log"
~~~

The two resulting strings:

~~~text
app_log
app.log
~~~

If you write `"$prefix_log"`, Bash looks for a different variable named `prefix_log`. Use `${prefix}` to mark the exact variable name when attaching a suffix or prefix.

Standard Bash variable names follow `[A-Za-z_][A-Za-z0-9_]*` and are case-sensitive:

~~~bash
name=Lan
NAME=Minh

printf '%s | %s\n' "$name" "$NAME"
~~~

Output is `Lan | Minh`. Never change `PATH` to `path` or vice versa.

### Positional and Special Parameters

| Expression | Role in Bash |
| --- | --- |
| `$0` | Name of the shell/script in the invocation context |
| `$1`, `$2` | Positional parameters 1 and 2 |
| `${10}` | 10th positional parameter |
| `$#` | Number of positional parameters |
| `"$@"` | Keeps each positional parameter as a separate argument |
| `"$*"` | Joins parameters into a single string inside double quotes |
| `$?` | Exit status of the previous pipeline/command |
| `$$` | Shell PID as defined by Bash |
| `$!` | PID of the most recent background job in an eligible context |

The `"$@"` form is critical for wrappers because it preserves the exact count of arguments, including empty ones.

## 8. Unset Variables, Empty Variables, and Default-Value Operators

In Bash, **unset** is distinct from **set-empty**:

~~~bash
unset MODE
MODE=''
~~~

Common parameter expansion operators:

| Bash Syntax | When Is the Alternative Value Used? | If Unset | If Empty |
| --- | --- | --- | --- |
| `${x-default}` | Only when the variable is unset | `default` | Empty string |
| `${x:-default}` | When the variable is unset **or** empty | `default` | `default` |
| `${x=default}` | Assign `default` if unset, then evaluate to the value | Assign default | Keep empty |
| `${x:=default}` | Assign default if unset **or** empty | Assign default | Assign default |
| `${x?message}` | Raise an error when unset | Error | Empty string |
| `${x:?message}` | Raise an error when unset or empty | Error | Error |
| `${x+yes}` | Use `yes` if the variable is set | Empty string | `yes` |
| `${x:+yes}` | Use `yes` if the variable is set and non-empty | Empty string | Empty string |

### Choosing the Right Configuration Contract

If `LOG_TAG` is unset, use `app`, while an empty string means **disable the log tag**:

~~~bash
log_tag="${LOG_TAG-app}"
~~~

**Do not use** `${LOG_TAG:-app}` if you need to distinguish unset from empty; that expression will replace an empty string with `app`.

If a configuration variable must be **non-empty**:

~~~bash
: "${PROJECT_ROOT:?PROJECT_ROOT phai duoc thiet lap va khac rong}"
~~~

`:` is a no-op builtin; the `${...:?}` expansion is responsible for raising the error when the condition is not satisfied.

### `set -u` and Checking Variable Existence

When `set -u` is enabled, expanding an unset variable normally causes an error:

~~~bash
set -u
unset OPTIONAL

# Avoid reading directly:
# printf '%s\n' "$OPTIONAL"

printf '<%s>\n' "${OPTIONAL-}"
printf 'Có gán? <%s>\n' "${OPTIONAL+x}"
~~~

`${OPTIONAL+x}` returns `x` if the variable is set, even if empty; it returns an empty string if unset. Modern Bash versions also support `[[ -v OPTIONAL ]]` to check existence, unlike `[[ -n ... ]]`, which checks whether a value **has non-zero length**.

## 9. Length, Substring Slicing, and Case Conversion

Bash parameter expansion can handle several string tasks without spawning `sed`, `cut`, or external tools.

### Length

~~~bash
message='hello world'
printf '%s\n' "${#message}"
~~~

The result is `11` in this example. Bash counts string length according to character/locale context; do not assume the value always equals the UTF-8 byte count of the data.

### Substring Slicing by Offset

~~~bash
code='abcdef'

printf '%s\n' "${code:0:3}"  # abc
printf '%s\n' "${code:2:2}"  # cd
printf '%s\n' "${code: -2}"  # ef
~~~

The syntax `${code:offset:length}` uses 0-based offsets. For a **negative offset**, the space before `-` in `${code: -2}` distinguishes it from the default-value operator `:-`.

Rules and exceptions for positional parameters, arrays, and negative offsets/lengths have specific nuances; test on your target Bash version if handling edge cases.

### Case Conversion (Bash-Specific)

~~~bash
label='ApiServer'

printf '%s\n' "${label,,}"  # apiserver
printf '%s\n' "${label^^}"  # APISERVER
~~~

`,,` converts letters to lowercase; `^^` converts to uppercase according to Bash and locale rules. Do not copy this syntax verbatim to POSIX `sh` or PowerShell.

## 10. Stripping Prefixes and Suffixes by Pattern

Bash supports trimming the start or end of a **string value** using shell patterns.

~~~bash
file='/srv/app/logs/archive.tar.gz'

printf '%s\n' "${file##*/}"  # archive.tar.gz
printf '%s\n' "${file%.*}"   # /srv/app/logs/archive.tar
~~~

Operators:

| Expression | Meaning |
| --- | --- |
| `${x#pattern}` | Remove the **shortest match** of pattern from the start of the string |
| `${x##pattern}` | Remove the **longest match** of pattern from the start of the string |
| `${x%pattern}` | Remove the **shortest match** of pattern from the end of the string |
| `${x%%pattern}` | Remove the **longest match** of pattern from the end of the string |

Filename example:

~~~bash
name='archive.tar.gz'

printf 'Bo duoi cuoi: %s\n' "${name%.*}"   # archive.tar
printf 'Bo tu dau cham dau tien: %s\n' "${name%%.*}"  # archive
~~~

The `*` in these patterns uses **Bash pattern syntax**, **not regex**. Matching occurs against the **string value**, without requiring the filesystem path to exist. Thus `/` or `.` in the variable are simply characters in the string.

### Cases Requiring Caution

Suffix-stripping variants like `${name%.*}` work for simple filename conventions; they do not automatically account for every case such as hidden dotfiles, dots in directory names, paths ending in `/`, or filesystem metadata. For applications needing accurate cross-platform path parsing, consider the path API of a programming language.

## 11. Pattern Replacement Inside a Variable Value

Bash also supports replacing parts of a variable's contents:

~~~bash
message='api-prod-prod'

printf '%s\n' "${message/prod/test}"
printf '%s\n' "${message//prod/test}"
~~~

Output:

~~~text
api-test-prod
api-test-test
~~~

Distinction:

- `${x/pattern/replacement}`: replaces the **first match**.
- `${x//pattern/replacement}`: replaces **all matches**.
- Pattern uses **shell pattern** rules, not regular expressions.

If the data requires escaping rules, formatting, or complex Unicode/regex handling, dedicated tools or libraries may be more appropriate. Do not use parameter expansion as a general-purpose JSON or YAML parser.

### Do Not Re-Parse Data into Commands

~~~bash
user_value='hello; whoami'

# Print data as one exact argument:
printf '%s\n' "$user_value"

# Do not do this with untrusted data:
# eval "$user_value"
~~~

Bash does not treat semicolons produced by a variable expansion as **new shell operators** during the same normal pass. `eval`, however, forces **re-parsing** of the string as Bash code and can execute user-supplied content.

## 12. Arrays, Positional Parameters, and Argument Boundaries

A variable value containing spaces should become **one argument** when the application expects a single value. Therefore:

~~~bash
directory='/tmp/my reports'

printf '<%s>\n' "$directory"
printf '<%s>\n' $directory
~~~

The first case prints one line, `</tmp/my reports>`. The second can undergo **word splitting** to create two arguments, and can also trigger globbing if the value contains patterns.

Bash provides arrays to hold multiple arguments cleanly:

~~~bash
args=(-C '/home/lan/my project' status --short)

git "${args[@]}"
~~~

`"${args[@]}"` preserves each element as a separate argument. For a wrapper script:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

exec git "$@"
~~~

`"$@"` preserves the boundaries of received positional parameters, including empty ones. `"$*"` in double quotes joins parameters into a single string, so it is not a replacement when forwarding an entire argv list.

### Array References

~~~bash
files=('one.txt' 'two words.txt')

printf 'Phần tử đầu: %s\n' "${files[0]}"
printf 'Số phần tử: %s\n' "${#files[@]}"

for file in "${files[@]}"; do
  printf 'File: <%s>\n' "$file"
done
~~~

Bash arrays belong to shell state and are not automatically exported as an array type in **environment variables**. When passing structured data between processes, choose an explicit exchange format such as JSON or pass argv per the program's contract.

## 13. Quoting Determines the Result After Expansion

Easy-to-remember rules:

- **Single quotes** `'...'` keep text literal: no parameter expansion, no tilde expansion.
- **Double quotes** `"..."` allow parameter expansion while generally keeping the result as **one argument**, preventing ordinary word splitting and pathname expansion.
- **Unquoted**: in command context, parameter expansion results can undergo word splitting and pathname expansion.
- **Tilde expansion** requires an eligible `~` position and **the tilde itself to be unquoted**.
- **Backslash** can protect a tilde or special character, changing its eligibility for expansion.

~~~bash
path='my reports'

printf '<%s>\n' "$HOME/$path"
printf '<%s>\n' '$HOME/$path'
printf '<%s>\n' ~/my\ reports
~~~

Line 1 expands `HOME` and `path` into one path; line 2 prints literally; line 3 uses tilde and a backslash escaping the literal space to preserve one argument.

Summary table:

| Bash Expression | Tilde Expansion? | Parameter Expansion? | Notes |
| --- | --- | --- | --- |
| `~/work` | Yes | No variables | `~` at word start, unquoted |
| `"~/work"` | No | No | Literal string `~/work` |
| `'~/work'` | No | No | Literal string |
| `"$HOME/work"` | `~` not involved | Yes | Usually one safe argument |
| `'$HOME/work'` | No | No | Preserves literal `$` |
| `~/"my work"` | Yes | No variables | `~` outside quotes; rest is quoted |
| `path='~/work'` | No | No | Assigns literal string |
| `path=~/work` | Yes | No variables | Tilde expansion in assignment |

### Why Not Use `eval` to "Fix" Quoting?

A string inside a variable is not a pre-parsed shell statement. Passing it through `eval` to make `~`, quotes, or `;` "take effect again" turns **data into code** and creates command injection risk. Represent paths, program names, and arguments in structured form from the start.

## 14. Practical Example: Configuring Script Paths

Suppose a Bash script needs a project directory, log directory, and report name. Contract:

- `PROJECT_ROOT` unset or empty: default to `$HOME/projects/demo`.
- `LOG_DIR` unset or empty: default to the `logs` subdirectory under the project.
- Report name is the first positional argument if present; otherwise `summary.txt`.
- Paths may contain spaces and must be passed as **one argument**.

Illustrative script:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

default_root="$HOME/projects/demo"
project_root="${PROJECT_ROOT:-$default_root}"
log_dir="${LOG_DIR:-$project_root/logs}"
report_name="${1:-summary.txt}"

printf 'Project: <%s>\n' "$project_root"
printf 'Log dir: <%s>\n' "$log_dir"
printf 'Report:  <%s>\n' "$report_name"

if [[ ! -d "$project_root" ]]; then
  printf 'Không tìm thấy thư mục dự án: %s\n' "$project_root" >&2
  exit 2
fi

report_path="$log_dir/$report_name"
printf 'Đường dẫn báo cáo: <%s>\n' "$report_path"
~~~

Key takeaways:

1. Use `"$HOME/projects/demo"` for an explicit path even inside double quotes.
2. `${PROJECT_ROOT:-$default_root}` provides a fallback when config is unset/empty.
3. `${1:-summary.txt}` provides a default when the first argument is absent or empty.
4. Variables are always **quoted when passed as arguments** and when printed.
5. The script only checks the directory and prints the path; it does not create the report file itself.

If the contract requires **empty to be a distinct option**, replace `:-` with `-` at the appropriate places. For instance, a configuration `REPORT_PREFIX=''` might intentionally mean "add no prefix."

### Example with `PATH`

~~~bash
# Prepend the user's bin directory to PATH without deleting existing entries.
export PATH="$HOME/.local/bin:$PATH"

# Check for a command using Bash's builtin:
command -v mytool || printf 'Chưa tìm thấy mytool\n' >&2
~~~

The directory `$HOME/.local/bin` must exist and contain the appropriate tool if you expect `mytool` to be found; the check does not assume the tool is already installed.

## 15. Distinguishing Bash from PowerShell and Other Languages

In PowerShell, the tilde can also serve as a shorthand for home in **path/provider contexts**, but PowerShell **does not apply Bash's full tilde-prefix, assignment-word, and parameter-expansion rules**.

PowerShell example:

~~~powershell
# PowerShell variable name:
$projectRoot = Join-Path -Path $HOME -ChildPath 'projects/demo'

# Environment variables have a separate namespace:
$env:PATH

# Default value can use an explicit condition:
if ([string]::IsNullOrEmpty($env:PROJECT_ROOT)) {
    $projectRoot = Join-Path $HOME 'projects/demo'
} else {
    $projectRoot = $env:PROJECT_ROOT
}

Write-Output $projectRoot
~~~

Points of comparison:

| Need | Bash | PowerShell |
| --- | --- | --- |
| Read home directory | `"$HOME"` or unquoted `~` in eligible positions | `$HOME` |
| Read `PATH` env var | `"$PATH"` | `$env:PATH` |
| Join home dir and child | `"$HOME/projects"` | `Join-Path $HOME 'projects'` |
| Append suffix to variable name | `"${name}_suffix"` | `"${name}_suffix"` (interpreted as variable-name syntax, not Bash operators) |
| Default value if unset/empty | `${x:-default}` | Write conditional/`IsNullOrEmpty` logic per requirements |
| Strip file extension by pattern | `${name%.*}` via glob pattern | String methods or appropriate path API |
| Remove an env var | `unset NAME` | `Remove-Item Env:NAME` or `$env:NAME = $null` |

Do not mistake PowerShell's `${name}` braces for Bash's `${name:-default}` operator syntax. They are **language-specific syntaxes**. Windows also has drive-letter paths and a different PATH separator from Unix; when writing cross-platform scripts, use appropriate path/environment APIs.

## 16. Common Errors and Diagnostic Workflow

| Symptom | Possible Cause | How to Fix / Check |
| --- | --- | --- |
| `"~/reports"` prints `~` instead of home | Tilde is quoted so it does not tilde-expand | Use `~/reports` in an eligible position or `"$HOME/reports"` |
| Variable `path='~/reports'` still contains `~` | Literal string assigned; expansion does not re-run | Assign `path="$HOME/reports"` |
| `PATH` contains literal `~` | Placed tilde inside quoted string during assignment | Use `export PATH="$HOME/bin:$PATH"` |
| Wrong variable read when appending suffix | Wrote `$name_suffix` instead of `${name}_suffix` | Use braces in the right place |
| Empty config replaced by default | Used `:-` even though empty has special meaning | Use `-` if fallback is only for unset |
| Unset variable errors under `set -u` | Expanded `$name` directly before checking | Use `${name-}`, `${name+x}`, or `${name:?}` appropriately |
| Path with spaces split into two arguments | Used unquoted `$path` | Use `"$path"` |
| Glob pattern expanded into filenames | Unquoted parameter expansion, then pathname expansion | Quote the value; only use globs intentionally |
| Wrong suffix stripped | Confused `%` with `%%` or thought pattern was regex | Check shortest/longest match and shell glob rules |
| PowerShell does not understand `${x:-default}` | Applied Bash syntax to PowerShell | Use `$null`/empty checks in PowerShell |

### Quick Diagnostic Workflow

1. **Identify which shell is running:** Bash or PowerShell? Check syntax up front.
2. **Identify the position of `~`:** unquoted word start, inside an assignment, or inside variable data?
3. **Determine whether the variable is set:** distinguish unset and empty according to the contract.
4. **Check quoting:** should the value become one argument or multiple arguments?
5. **Inspect results safely with `printf`:** view exact values without executing data.
6. **Only then** invoke external programs and check the exit code immediately afterward.

~~~bash
value='a b'
printf 'Một đối số: <%s>\n' "$value"
printf 'Có thể thành nhiều đối số: <%s>\n' $value
~~~

Expected output:

~~~text
Một đối số: <a b>
Có thể thành nhiều đối số: <a>
Có thể thành nhiều đối số: <b>
~~~

## 17. Practice Exercises with Answers

### Exercise A — Tilde and Quotes

Assume `HOME=/home/lan`. Predict the values:

~~~bash
printf '<%s>\n' ~/work
printf '<%s>\n' "~/work"
printf '<%s>\n' "$HOME/work"
~~~

**Answer:**

~~~text
</home/lan/work>
<~/work>
</home/lan/work>
~~~

On the second line, the tilde is inside double quotes and therefore is not tilde-expanded.

### Exercise B — Tilde Inside a Variable

~~~bash
dir='~/tmp'
printf '<%s>\n' "$dir"
~~~

**Answer:** `<~/tmp>`. Tilde expansion does not re-run on strings produced by parameter expansion. If home is intended, store `dir="$HOME/tmp"` from the start.

### Exercise C — Choosing the Right Default Expansion

An application specifies that when `LABEL` is unset it defaults to `default`, while `LABEL=''` means "no label." Choose:

~~~bash
label="${LABEL-default}"
~~~

**Explanation:** Do not use `${LABEL:-default}` because a set-empty variable would be replaced with `default`.

### Exercise D — Length and Substring Slicing

Given:

~~~bash
item='abcdef'
~~~

Predict:

~~~bash
printf '%s\n' "${#item}"
printf '%s\n' "${item:1:3}"
printf '%s\n' "${item: -2}"
~~~

**Answer:** `6`, `bcd`, and `ef`.

### Exercise E — Stripping Filenames by Pattern

Given:

~~~bash
name='/opt/data/archive.tar.gz'
~~~

Predict:

~~~bash
printf '%s\n' "${name##*/}"
printf '%s\n' "${name%.*}"
~~~

**Answer:** `archive.tar.gz` and `/opt/data/archive.tar`. Patterns follow Bash glob rules, not regex.

### Exercise F — Global Replacement

Given:

~~~bash
text='dev-dev-prod'
~~~

Replace every occurrence of `dev` with `test`:

~~~bash
printf '%s\n' "${text//dev/test}"
~~~

**Answer:** `test-test-prod`.

### Exercise G — Passing an Argument Containing Spaces

Given:

~~~bash
repo='/home/lan/my project'
~~~

Which command passes `repo` as a single argument to Git?

~~~bash
git -C "$repo" status --short
~~~

**Explanation:** `"$repo"` preserves whitespace. Do not use `git -C $repo ...` unless you specifically intend word splitting.

### Exercise H — Arrays and Script Parameters

Suppose a script receives three arguments: `one`, `two words`, and an empty string. When invoking another program that must preserve all three, choose `"$@"` or `"$*"`?

**Answer:** Choose `"$@"`. It passes each parameter as a separate argument, including the empty argument; `"$*"` merges them into a single string according to Bash rules.

## 18. Key Takeaways

**Tilde expansion** replaces an **unquoted tilde-prefix in an eligible position** with the corresponding path, such as `~/reports`, `~+`, or `~-`. It does not re-run when `~` comes from a variable's value, and `"~/reports"` does not expand the tilde. When building paths from variables, `"$HOME/..."` is usually clearer, especially in scripts needing quoting.

**Parameter expansion** uses `$name` or `${name}` to read or transform values, with operators for unset/empty handling, strings, patterns, and arrays. The colon `:` in `:-`, `:=`, and `:?` changes the condition for handling **empty values**. When passing results to a CLI, **quote variables** or use `"${args[@]}"`/`"$@"` arrays to preserve argument boundaries.

These two mechanisms solve different problems and occur at different points while Bash prepares a command. Understanding the proper expansion order enables you to configure `PATH`, handle paths, and write testable Bash/PowerShell scripts without re-parsing data via `eval`.
