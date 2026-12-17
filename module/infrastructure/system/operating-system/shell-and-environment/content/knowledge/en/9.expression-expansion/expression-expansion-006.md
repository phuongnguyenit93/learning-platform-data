# Brace Expansion and Support Scope

When you type `printf '%s\n' report-{draft,final}.txt` into **Bash**, you see two names—`report-draft.txt` and `report-final.txt`—even if neither file exists. That is **brace expansion**: the shell generates multiple words from a textual pattern **before** the command receives its arguments. Consequently, a single syntax can shorten directory creation commands, generate name lists, or iterate over a range of values.

However, `{a,b}`, `${name}`, `{ command; }`, and `*.txt` **are not the same mechanism**. Brace expansion is also **not a universal feature across all shells**: syntax familiar in Bash may not behave as expected in POSIX `sh`, PowerShell, or CMD.

Within the **Expression Expansion** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson covers the syntax, processing order, support scope, and limits of brace expansion. The content connects directly to mastering the shell, paths, quoting, environment variables, pipelines, and safe, testable automation scripts; examples prioritize commands that only **print output** without modifying real data.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain that Bash brace expansion is **textual expansion**, not file lookup or command execution.
- Construct **lists**, **integer sequences**, **character sequences**, **stepped sequences**, and **nested patterns**.
- Predict result order and argument counts when combining multiple brace groups.
- Distinguish brace expansion from **parameter expansion** `${var}`, **globbing** `*.txt`, and **command grouping** `{ ...; }`.
- Recognize the effect of quotes and backslashes, and understand why a variable containing `{1..5}` **does not expand again automatically**.
- Write alternatives for POSIX `sh`, PowerShell, and CMD while avoiding misuse of `eval`.
- Check version dependencies, shell options, argument volume limits, and runtime behavior before putting brace syntax into scripts.

## 2. Brace Expansion Is Text Generation

Bash can replace a pattern like `{option_1,option_2}` with **multiple words**, one per alternative:

```bash
printf '<%s>\n' file-{a,b}.txt
```

Output:

```text
<file-a.txt>
<file-b.txt>
```

Here, Bash forms two arguments, `file-a.txt` and `file-b.txt`, and passes them to `printf`. **No filesystem existence check occurs**; both names are printed even when neither file exists on disk.

Model:

```text
Bash input:    file-{a,b}.txt
                    │
                    ▼
               Brace expansion
                    │
              ┌─────┴─────┐
              ▼           ▼
        file-a.txt   file-b.txt
              │           │
              └─────┬─────┘
                    ▼
        Two arguments to printf
```

This is a key distinction from **pathname expansion (globbing)**: a pattern like `*.txt` is matched by Bash against actual filenames in the directory, whereas `{a,b}` is purely a **textual pattern**.

| Bash Expression | Role | Does File Need to Exist? |
| --- | --- | --- |
| `config-{dev,prod}.yml` | Generates two alternative strings | **No** |
| `config-{1..3}.yml` | Generates three strings from a numeric range | **No** |
| `config-*.yml` | Matches filenames via globbing | **Matches filesystem entries** |
| `"config-{dev,prod}.yml"` | One quoted string; no brace expansion | No |
| `"${name}.yml"` | Expands value of variable `name` | Does not check files itself |

If a glob pattern matches no files, Bash normally keeps the pattern intact by default (unless options such as `nullglob`/`failglob` are set). Brace expansion never queries files, so there is no concept of an "unmatched brace pattern."

## 3. List Syntax: Commas Inside Braces

A list pattern normally requires **opening and closing curly braces** and at least one **unquoted/unescaped comma**:

```bash
printf '%s\n' {dev,test,prod}
printf '%s\n' server-{east,west}.example.test
printf '%s\n' app.{log,json,yml}
```

Results are produced in the **order the alternatives appear inside the braces**:

```text
dev
test
prod
server-east.example.test
server-west.example.test
app.log
app.json
app.yml
```

Any prefix before the opening brace and suffix after the closing brace are attached to each alternative:

```bash
printf '<%s>\n' "build-"{"debug","release"}".zip"
```

This pattern generates `build-debug.zip` and `build-release.zip`: the parts `"build-"`, `"debug"`, `"release"`, and `".zip"` are quoted to protect their text, while **the braces and comma driving brace expansion remain outside quotes**.

### 3.1. Empty Alternatives Are Valid

```bash
printf '[%s]\n' file{,.bak}
```

Output:

```text
[file]
[file.bak]
```

`{,.bak}` contains an **empty string** alternative, letting you produce forms both with and without the suffix. Similarly:

```bash
printf '%s\n' prefix{,A,B}
```

Generates `prefix`, `prefixA`, `prefixB`. This is an **empty alternative inside a pattern**, not an empty `PATH` entry or a missing argument.

### 3.2. Not Every Pair of `{}` Is Expanded

```bash
printf '<%s>\n' {only}
printf '<%s>\n' {a,b
```

In Bash, these examples are **not valid brace expansion patterns** for generating multiple options: `{only}` lacks a comma or valid sequence expression; `{a,b` is missing a closing brace. The shell leaves the text intact in these cases.

Inside a list, the comma is the separator; **do not insert spaces after commas** if you want contiguous filenames. Unquoted whitespace causes Bash to split into separate words.

## 4. Numeric and Character Range Syntax

Bash supports `{x..y}` for integer sequences or eligible character sequences:

```bash
printf '%s\n' {1..5}
printf '%s\n' {5..1}
printf '%s\n' {a..d}
printf '%s\n' {D..A}
```

Illustrative output:

```text
1
2
3
4
5
5
4
3
2
1
a
b
c
d
D
C
B
A
```

Both endpoints are **inclusive**. If the start is greater than the end, Bash generates the sequence in descending order. For character sequences, stick to **simple ASCII letters** when predictability matters; non-ASCII handling and exact behavior can depend on shell version and locale.

### 4.1. Step Increment

The form `{x..y..step}` steps up or down by a specified increment magnitude:

```bash
printf '%s\n' {1..9..2}
printf '%s\n' {10..2..2}
```

Output:

```text
1
3
5
7
9
10
8
6
4
2
```

The descending example uses descending endpoints and a **positive step magnitude**. There is no need for command substitution or an external `seq` tool just to generate a small fixed list.

**Note:** stepped range syntax and certain additional brace expansion features can differ across Bash releases. If code must run on older hosts, check `$BASH_VERSION` and test the exact pattern there.

### 4.2. Zero-Padding Leading Zeros

```bash
printf '%s\n' image-{01..05}.png
```

Expected output on Bash versions supporting zero-padding:

```text
image-01.png
image-02.png
image-03.png
image-04.png
image-05.png
```

When an endpoint in a numeric sequence has a leading `0`, modern Bash can **pad shorter numbers with leading zeros** to match width. Useful for file numbering, though for complex formatting or scripts targeting multiple shells/versions, use `printf` with explicit numeric formatting:

```bash
for ((i = 1; i <= 5; i++)); do
  printf 'image-%02d.png\n' "$i"
done
```

In Bash, brace expansion generates **distinct words/arguments**; `printf '%02d'` explicitly specifies formatting rules and is more flexible when bounds come from variables.

## 5. Nested Patterns and Cartesian Products

A single word can contain multiple brace groups, generating every combination:

```bash
printf '%s\n' {api,worker}-{dev,prod}
```

Output:

```text
api-dev
api-prod
worker-dev
worker-prod
```

Model:

```text
{api,worker} × {dev,prod}
       │             │
       └──────┬──────┘
              ▼
    api-dev   api-prod
 worker-dev   worker-prod
```

When multiple groups sit side by side, Bash generates combinations **from left to right**, preserving option order within each group.

You can also nest one brace group inside another:

```bash
printf '%s\n' app-{dev,{staging,prod}}.conf
```

Output:

```text
app-dev.conf
app-staging.conf
app-prod.conf
```

With many options, the result count grows as the **product of option counts**, for example:

```bash
printf '%s\n' {red,green,blue}-{small,medium,large}-{one,two}
```

This pattern creates `3 × 3 × 2 = 18` arguments. When passing results to an external command, mind argument-list length limits; never build huge patterns assuming unlimited performance and memory.

## 6. Which Bash Steps Does Brace Expansion Precede?

In Bash's general sequence, brace expansion runs **before** tilde expansion, parameter/variable expansion, command substitution, arithmetic expansion, word splitting, pathname expansion, and quote removal.

```text
Bash command line
    │
    ▼
Syntax parsing / quote recognition
    │
    ▼
Brace expansion: {a,b}, {1..3}
    │
    ▼
Tilde, variable, arithmetic, command substitution
    │
    ▼
Word splitting (where applicable)
    │
    ▼
Pathname expansion / glob (where applicable)
    │
    ▼
Quote removal → final arguments
    │
    ▼
Invoke builtin, function, or external program
```

Example combining a **variable prefix and brace expansion**:

```bash
root='assets'
printf '<%s>\n' "$root"/{css,js}
```

Output:

```text
<assets/css>
<assets/js>
```

Bash recognizes `{css,js}` in the command source first, generates two branches, and then expands `"$root"` in each branch. Double quotes protect `root`'s contents from word splitting; they **do not wrap** the `{css,js}` group, so brace expansion still runs.

### 6.1. Brace Expansion Neither Opens Files Nor Executes Commands

```bash
printf '%s\n' no-such-file-{a,b,c}.txt
```

All three names are printed even when no matching files exist. If you replace `printf` with a file-manipulating program, that program is what **reads/writes/deletes files** using the received arguments.

`{...}` for brace expansion does not create a **loop**, evaluate conditions, or spawn a subprocess. It only generates a list of text words for the current command.

### 6.2. Generation Order Matters for Commands with Side Effects

```bash
printf 'Lần lượt: %s\n' step-{build,test,deploy}
```

Results appear in the order `step-build`, `step-test`, `step-deploy`. However, when passing multiple names to a program, the **actual processing order inside that program** depends on its own logic. Never confuse "argument order" with a guarantee that an external system executes tasks in that order.

## 7. Quoting and Escaping: When Are Braces Literal Characters?

In Bash, **quotes protect characters** from brace expansion:

```bash
printf '<%s>\n' '{dev,prod}'
printf '<%s>\n' "{dev,prod}"
printf '<%s>\n' \{dev,prod\}
```

All three calls print **one literal string** `{dev,prod}`. Choose quoting/escaping based on the data to protect:

| Syntax | Brace-Expanded? | Result |
| --- | --- | --- |
| `{a,b}` | Yes | Two arguments `a`, `b` |
| `'{a,b}'` | No | One argument `{a,b}` |
| `"{a,b}"` | No | One argument `{a,b}` |
| `\{a,b\}` | No | One argument `{a,b}` |
| `"prefix"{a,b}` | Yes | Two arguments `prefixa`, `prefixb` |

For instance, a regular expression like `a{1,3}` can be misread as brace expansion if written unquoted in a Bash command:

```bash
# Print only to observe; does not invoke a regex engine
printf '<%s>\n' a{1,3}

# Preserve regex expression as a single literal argument
printf '<%s>\n' 'a{1,3}'
```

The first call produces two strings, `a1` and `a3`, whereas the second keeps `a{1,3}` intact. For JSON, regex, template strings, or program arguments containing curly braces, **quote literal data** instead of letting the shell parse it as syntax.

## 8. Variables Containing Brace Patterns Do Not Re-Expand

This is the most common pitfall when trying to use dynamic ranges:

```bash
pattern='file-{1..3}.txt'

printf '%s\n' "$pattern"
```

The output is simply:

```text
file-{1..3}.txt
```

Because **brace expansion happens on the initial source syntax**, text containing `{...}` produced later from a **variable's value** is not revisited by Bash as a new brace pattern.

The same happens if you try placing a variable inside range endpoints:

```bash
n=3
printf '%s\n' {1..$n}
```

This **does not generate 1, 2, 3**. At the brace expansion step, `{1..$n}` does not have two valid integer endpoints, so Bash creates no sequence. After variable expansion, you typically receive a single literal string `{1..3}`.

**Never use `eval` to force the shell to re-parse data from variables.** `eval` can turn untrusted content into commands, redirections, or unintended actions. When sequence length comes from a variable, use an actual loop.

### 8.1. Arithmetic Loops for Dynamic Bounds

```bash
n=3
for ((i = 1; i <= n; i++)); do
  printf 'file-%d.txt\n' "$i"
done
```

Output:

```text
file-1.txt
file-2.txt
file-3.txt
```

Unlike `{1..3}`, the bound `n` is evaluated at loop runtime. When `n` comes from user input, **verify it is a valid integer and enforce a reasonable upper bound** to avoid infinite loops or excessive operations. If a project targets POSIX `sh` only, use `while` and `$((...))` instead.

### 8.2. Dynamic Lists Belong in Arrays

```bash
environments=('dev' 'staging' 'prod')

for env_name in "${environments[@]}"; do
  printf 'config-%s.yml\n' "$env_name"
done
```

Arrays preserve element boundaries far better than comma-separated strings stuffed into `{...}`. Elements containing spaces, `*` characters, or curly braces are not re-interpreted either when `"${environments[@]}"` is used properly.

## 9. When Should Brace Expansion Be Used for Paths?

Brace patterns are well suited for **generating known, fixed lists of paths**. Example:

```bash
printf '%s\n' project/{src,tests,docs}
printf '%s\n' project/{dev,prod}/{config,logs}
```

The second call produces four paths:

```text
project/dev/config
project/dev/logs
project/prod/config
project/prod/logs
```

To avoid creating unwanted files or directories, **print the results first** before passing them to `mkdir`, `cp`, `mv`, or other tools.

### 9.1. Lab: Creating a Structure in an Isolated Temporary Directory

The following example creates a fresh temporary directory, operates only inside it, and cleans up automatically:

```bash
(
  demo_dir="$(mktemp -d)" || exit 1
  trap 'rm -r -- "$demo_dir"' EXIT

  mkdir -p -- "$demo_dir"/{dev,prod}/{config,logs}

  printf 'Đã tạo các thư mục:\n'
  printf '%s\n' "$demo_dir"/{dev,prod}/{config,logs}
)
```

Explanation:

1. `mktemp -d` creates a dedicated test directory, avoiding collisions with existing project directories.
2. `"$demo_dir"` preserves the path even if it contains spaces; `{dev,prod}/{config,logs}` is still expanded by Bash into four combinations.
3. `mkdir -p` creates the directories; this step **actually writes to the filesystem**, unlike `printf`.
4. `trap ... EXIT` removes only the directory **created for this test**. Running inside a `(...)` subshell ensures the trap is not left in the main terminal session.

Path-generation patterns help with fixed hierarchies, yet they cannot dynamically decide which paths exist or should be created conditionally. If branch counts or directory names come from a configuration file, use lists/arrays and loops with explicit path validation.

## 10. Distinguishing Three Uses of Curly Braces in Bash

Do not confuse three syntaxes with completely different purposes:

| Syntax | Mechanism | Function |
| --- | --- | --- |
| `file-{a,b}.txt` | **Brace expansion** | Generates multiple words from one pattern |
| `"${name}"` | **Parameter expansion** | Reads or transforms a variable's value |
| `{ command1; command2; }` | **Command grouping** | Groups multiple commands to execute in the current shell |

Example:

```bash
name='Lan'

# Brace expansion: two arguments
printf '%s\n' "hello-"{a,b}

# Parameter expansion: one variable value
printf '%s\n' "${name}"

# Group command: executes two statements in one group
{
  printf 'Một\n'
  printf 'Hai\n'
}
```

In **command grouping**, curly braces are shell reserved words/syntax; they require proper command separators (newline or `;`) and required whitespace. They **do not** generate option lists. Command grouping also differs from a `( ... )` subshell: `{ ...; }` normally runs in the **current shell context**, whereas `( ... )` runs in a subshell environment.

Additionally, `${name:-default}` and `${name#prefix}` are forms of **parameter expansion** with their own syntax. They do not become brace expansion simply because they use `{` and `}`.

## 11. Which Shells Support Brace Expansion?

| Shell / Environment | `{a,b}` Syntax | Notes |
| --- | --- | --- |
| **Bash** | **Yes**, usually enabled by default | Supports lists, ranges, nested patterns; controlled by `braceexpand` option |
| **Zsh** | **Yes**, with similar syntax | Details and options can differ from Bash; test on actual Zsh |
| **POSIX `sh`** | **Not required by POSIX standard** | Do not rely on `{a,b}` in `#!/bin/sh` scripts |
| **Dash/BusyBox ash in `sh` mode** | Do not expect Bash syntax | Use loops or positional parameters |
| **PowerShell** | **No**, does not follow Bash | `{ ... }` is for script blocks; `@{...}` is for hashtables |
| **Windows CMD** | **No**, does not follow Bash | Use `for` loops or batch parameters |

**What decides behavior is the shell actually parsing the command**, not the terminal app or operating system. Windows Terminal can host PowerShell, CMD, Git Bash, or WSL Bash; the exact same line behaves differently across sessions.

### 11.1. Bash: Checking the `braceexpand` Option

```bash
printf 'Phiên bản Bash: %s\n' "$BASH_VERSION"

# View option state in the current shell
set -o | grep '^braceexpand'
```

In Bash, the `braceexpand` option (`set -B` to enable, `set +B` to disable) changes behavior:

```bash
(
  set +B
  printf '<%s>\n' {a,b}   # Normally prints one string {a,b}

  set -B
  printf '<%s>\n' {a,b}   # Prints two strings a and b
)
```

Parentheses open a subshell so changing options **does not affect the main session**. When a script needs predictable execution, declare its interpreter and expected shell options explicitly instead of guessing from a dev machine's configuration.

### 11.2. POSIX `sh`: Use an Explicit List or Loop

```sh
# Avoid Bash syntax: {dev,prod}
for environment in dev prod; do
  printf 'config-%s.yml\n' "$environment"
done
```

For dynamic numeric sequences:

```sh
i=1
max=3
while [ "$i" -le "$max" ]; do
  printf 'file-%s.txt\n' "$i"
  i=$((i + 1))
done
```

This is the right approach for scripts needing to run via `/bin/sh` across systems. A specific `sh` implementation might happen to support extra extensions, yet a **portable POSIX** script must never rely on unstandardized features.

### 11.3. PowerShell: Use Arrays and the Range Operator

```powershell
# Fixed choices
foreach ($name in @('dev', 'prod')) {
    "config-$name.yml"
}

# Numeric range
foreach ($i in 1..3) {
    "file-$i.txt"
}
```

`1..3` is **PowerShell's range operator**, not brace expansion syntax. Do not copy:

```bash
# Bash
printf '%s\n' file-{1..3}.txt
```

directly into PowerShell expecting it to generate three arguments as in Bash.

In PowerShell, `{ ... }` is script-block syntax and `@{ Name = 'value' }` is a hashtable. When working with patterns containing curly braces from JSON, regex, or external programs, use **PowerShell** quoting rules rather than Bash escaping.

### 11.4. CMD: Numeric Loops in Batch

```bat
@echo off
for /L %%i in (1,1,3) do echo file-%%i.txt
```

This snippet is for **`.bat` or `.cmd` files**. When typed directly in an interactive CMD prompt, use `%i` instead of `%%i`. CMD does not expand `file-{1..3}.txt` into three filenames.

## 12. Practical Limits and Pitfalls

### 12.1. Cannot Interpolate Variables to Define a Range in a Later Pass

```bash
end=4
printf '%s\n' {1..$end}
```

This does not yield four outputs as expected, because brace expansion runs **before** the `end` variable is expanded. Use an arithmetic loop or an array for dynamic bounds.

### 12.2. Overly Large Expansions Cause Performance and Limit Issues

```bash
# Illustrates the rule only; no need to run huge patterns:
printf '%s\n' {1..4}-{A,B}
```

That pattern creates `4 × 2 = 8` results; accidentally using ranges of tens of thousands of items with multiple nested groups makes the argument count explode rapidly. When invoking an **external program**, the OS enforces a total limit on arguments and environment (`ARG_MAX` on many Unix systems); an oversized command can fail with an error like "Argument list too long."

For large volumes, use **loops, batching, or data streams** rather than generating the entire argument list in one expansion.

### 12.3. Ordering and Existence Checks Are Not Part of Brace Patterns

```bash
printf '%s\n' log-{yesterday,today}.txt
```

Brace expansion does not know which files exist. If you want to "process only existing files," check explicitly:

```bash
for file in log-{yesterday,today}.txt; do
  if [[ -f "$file" ]]; then
    printf 'Có tệp: %s\n' "$file"
  else
    printf 'Chưa có tệp: %s\n' "$file"
  fi
done
```

Use `-f "$file"` to query the filesystem; the loop and conditional determine behavior, not brace expansion.

### 12.4. Quoting the Whole Pattern Disables Brace Expansion

```bash
printf '%s\n' "report-{draft,final}.txt"    # One literal string
printf '%s\n' report-{draft,final}.txt      # Two strings
```

Conversely, you **must quote data** such as JSON strings and regexes when you want to preserve curly braces verbatim. Script safety comes not from a rule to "always quote the entire command line," but from identifying **what is intentional syntax versus what is literal data to preserve**.

### 12.5. Brace Patterns Are Not a Templating Language for Input Data

```bash
user_value='{a,b}'
printf '%s\n' "$user_value"
```

The output is a single literal string, matching the goal of not re-evaluating data. To build lists from user data, **parse and validate according to an explicit format**, then place each item into an array or loop; never use `eval "$user_value"` to construct new commands.

## 13. Troubleshooting Checklist When Brace Expansion "Doesn't Run"

If you expected `{1..3}` to become three values but got literal text, check:

1. **Which shell is running?** In Bash, inspect `printf '%s\n' "$BASH_VERSION"`; in PowerShell, inspect `$PSVersionTable.PSVersion`. Never infer solely from the terminal app name.
2. **Is the pattern inside quotes?** `"{a,b}"` and `'{a,b}'` do not brace-expand like `{a,b}`.
3. **Is the syntax valid?** `{one}` lacks a comma; `{1..$n}` lacks valid numeric endpoints at brace-expansion time.
4. **Is the Bash option enabled?** Check `set -o | grep '^braceexpand'`; `set +B` disables the option in Bash.
5. **Are you invoking `sh script.sh`?** If a script requires Bash, run it with Bash or an appropriate shebang; `sh` is not standardized to support brace expansion.
6. **Did the value come from a variable rather than source code?** Bash does not re-parse `{a,b}` produced by `$pattern`.
7. **Are you confusing it with globbing?** Brace expansion generates names even when files do not exist, whereas `*` matches against the filesystem.
8. **Does the target program accept multiple arguments?** Preview with `printf '<%s>\n' ...` before calling any tool with side effects.

| Symptom | Common Cause | Fix |
| --- | --- | --- |
| Prints literal `{a,b}` in Bash | Braces quoted or `braceexpand` off | Move brace syntax outside quotes when expansion is intended; check `set -B` |
| `file-{1..$n}` does not become multiple names | Variables expand after braces | Use `for ((...))` for dynamic bounds |
| `sh` prints `{1..3}` verbatim | `/bin/sh` lacks Bash extension | Use Bash or a POSIX loop |
| PowerShell does not make a list from `{a,b}` | PowerShell lacks Bash brace expansion | Use `@(...)`, `foreach`, or `1..3` |
| Prints all names even though files do not exist | Brace expansion only generates text | Only operate on files after checking/creating them |
| Regex `a{1,3}` splits into two arguments | Unquoted curly braces | Quote the regex expression intact |
| Huge pattern fails as too long or slow | Too many combinations/arguments | Break up work, use loops or pipelines |

## 14. Practice Exercises and Solutions

### Exercise 1 — Predict Output Count

```bash
printf '%s\n' test-{red,blue}-{1,2}
```

**Question:** How many lines appear and in what order?

**Answer:** Four lines: `test-red-1`, `test-red-2`, `test-blue-1`, `test-blue-2`. Two groups with 2 choices each produce `2 × 2 = 4` combinations.

### Exercise 2 — Must Files Exist First?

```bash
printf '%s\n' missing-{a,b}.txt
```

**Question:** If the directory is empty, what is printed?

**Answer:** It still prints `missing-a.txt` and `missing-b.txt`. Brace expansion does not query the filesystem and does not require files to exist.

### Exercise 3 — Why Doesn't a Variable Create a Range?

```bash
count=3
printf '%s\n' task-{1..$count}
```

**Question:** Why doesn't this print `task-1`, `task-2`, `task-3`?

**Answer:** Brace expansion executes before variable expansion, so it does not see valid integer endpoints in `{1..$count}`. Replace with:

```bash
for ((i = 1; i <= count; i++)); do
  printf 'task-%d\n' "$i"
done
```

### Exercise 4 — Comparing Quoting

```bash
printf '<%s>\n' '{dev,prod}'
printf '<%s>\n' {dev,prod}
```

**Question:** How many lines are printed in total?

**Answer:** Three lines. The first command prints one string `<{dev,prod}>` because quotes protect the braces; the second prints `<dev>` and `<prod>`.

### Exercise 5 — Rewriting for POSIX `sh`

A `#!/bin/sh` script has the line:

```sh
printf '%s\n' env-{dev,prod}.conf
```

**Question:** How can you rewrite this without relying on brace expansion?

**Suggested answer:**

```sh
for name in dev prod; do
  printf 'env-%s.conf\n' "$name"
done
```

### Exercise 6 — Distinguishing from Parameter Expansion

```bash
name='Lan'
printf '%s\n' "${name}"       # ?
printf '%s\n' letter-{a,b}   # ?
```

**Question:** Do the two lines use the same mechanism?

**Answer:** No. `"${name}"` is parameter expansion, reading `Lan` into one argument; `letter-{a,b}` is brace expansion producing two arguments `letter-a` and `letter-b`.

### Exercise 7 — Translating to PowerShell

**Task:** Generate `file-1.txt`, `file-2.txt`, `file-3.txt` in PowerShell without Bash syntax.

**Answer:**

```powershell
foreach ($i in 1..3) {
    "file-$i.txt"
}
```

### Exercise 8 — Identifying Safe Bounds

A teammate plans to invoke an external command with `{1..1000000}` to pass one million names in a single call.

**Question:** What problems can occur, and what is the alternative?

**Answer:** Bash must allocate and generate huge results, consuming significant resources, and the OS may reject spawning the external process if total arguments/environment exceed limits. Use an item-by-item loop, batching, or streaming via stdin/an appropriate protocol instead of passing a million arguments in one invocation.

## 15. Key Takeaways

- **Bash brace expansion** is **textual expansion before other expansion steps**, generating multiple words from `{a,b}`, `{1..3}`, `{1..9..2}`, or nested patterns; **it does not check file existence**.
- **Quoting governs syntax:** `'{a,b}'` and `"{a,b}"` remain literal text; only unquoted `{a,b}` is expanded by Bash.
- **Variable values are not brace-expanded again.** Setting `pattern='{1..3}'` and expanding `"$pattern"` does not yield three elements; dynamic ranges belong in loops and dynamic lists belong in arrays.
- **Support depends on the shell:** Bash and Zsh offer brace expansion with their own rules, whereas POSIX `sh`, PowerShell, and CMD do not guarantee or use Bash's brace syntax.
- **Distinguish from `${var}` and `{ command; }`**: all use curly braces, yet they are parameter expansion and command grouping respectively.
- Before using brace patterns to touch files or call external programs, **print the expanded list, check the combination count, verify shell version, and review quoting**. Be especially cautious with huge patterns, user-supplied data, and commands with side effects.
