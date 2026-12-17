# Expansion Stages in Bash

## 1. Why Can One Command Line Produce Different Results?

In Bash, the characters you type **are not necessarily the exact arguments the program receives**. The shell reads and parses the command line, performs **expansions**, and only then invokes the command with the resulting arguments.

Try the following example in Bash:

~~~bash
name='Lan Anh'
printf 'Doi so: <%s>\n' $name
printf 'Doi so: <%s>\n' "$name"
~~~

The first time, Bash typically produces **two arguments**: <code>Lan</code> and <code>Anh</code>. The second time, Bash preserves **one argument**, <code>Lan Anh</code>. The difference arises because *word splitting* can occur on the result of an unquoted variable expansion.

The **Expression Expansion** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module focuses on this mechanism. Understanding the order of expansions helps you accurately predict how Bash handles environment variables, paths, quoting, wildcards, script parameters, pipelines, and exit codes—so you can write safe, testable automation commands and scripts.

After this lesson, you will be able to:

- Name the main Bash expansion stages accurately and explain their execution order.
- Distinguish **command parsing** from **value expansion**.
- Understand brace, tilde, parameter, command, arithmetic, and process substitution.
- Explain when Bash performs **word splitting**, **filename expansion**, and **quote removal**.
- Predict the count and content of arguments after expanding variables containing spaces, file patterns, and arrays.
- Analyze special contexts: assignment, <code>[[ ... ]]</code>, redirection, and scripts receiving parameters.
- Avoid path-passing bugs, shell-dependency bugs, and re-parsing data into executable shell code.

## 2. Before Expansion: Bash Reads and Parses Syntax

Bash does not simply substitute text from left to right and execute the entire result. At a high level, it:

1. Reads input from a terminal, script file, or <code>-c</code> argument.
2. Recognizes **words**, **operators**, quote marks, assignments, redirections, and syntactic constructs such as pipelines or <code>if</code>.
3. Performs the expansions permitted in each syntactic position.
4. Processes stream redirections and executes the appropriate command, function, or builtin.
5. Captures the completion status and updates values such as <code>$?</code>.

Example:

~~~bash
printf '%s\n' first; printf '%s\n' second
~~~

Bash recognizes the <code>;</code> character as a **command separator operator** during the parsing phase. Conversely:

~~~bash
text='first; second'
printf '%s\n' "$text"
~~~

The <code>;</code> character is data inside the variable value. When the variable value is expanded, Bash **does not automatically re-parse** that content into a new operator.

**Important distinction:** expansion stages operate on words that the shell has already identified in syntactic context. You cannot properly understand the expansion order if you ignore quoting or a word's position in a command.

## 3. General Expansion Order Diagram

For **ordinary command words** in Bash, the main order is:

| Stage | Expansion / Processing Type | Illustrative Example |
| --- | --- | --- |
| 1 | **Brace expansion** | <code>file{A,B}</code> produces two words; unlike <code>${name}</code>, which is parameter expansion |
| 2 | **Tilde expansion** | <code>~/logs</code> |
| 2 (same group) | **Parameter/variable expansion** | <code>$HOME</code>, <code>${name:-guest}</code> |
| 2 (same group) | **Arithmetic expansion** | <code>$((2 + 3))</code> |
| 2 (same group) | **Command substitution** | <code>$(printf 'ok')</code> |
| 2 (same group) | **Process substitution** when supported by the system | <code>&lt;(printf 'ok')</code> |
| 3 | **Word splitting** | Unquoted variable expansion result containing spaces is split |
| 4 | **Filename/pathname expansion** | <code>*.log</code> becomes matching filenames |
| 5 | **Quote removal** | Removes quote characters used solely to control how the shell reads words |

The group of **tilde, parameter, arithmetic, command, and process substitution** is processed by Bash from left to right at eligible positions within a word. Each row of group 2 should not be interpreted as a separate full-string pass in strict isolation.

~~~mermaid
flowchart TD
    A["Read command and parse syntax"] --> B["Brace expansion"]
    B --> C["Tilde / parameter / arithmetic / command / process substitution"]
    C --> D["Word splitting if context permits"]
    D --> E["Filename expansion if context permits"]
    E --> F["Quote removal"]
    F --> G["Redirection and command execution"]
~~~

This is a **learning model**: some steps may not occur, and positions such as variable assignments, operands of <code>[[ ... ]]</code>, or redirections follow different rules from ordinary command words. Not every expansion creates additional arguments.

By Bash's common rules, the three stages that can increase the number of generated words are **brace expansion**, **word splitting**, and **filename expansion**. Inside double quotes, <code>"$@"</code> and <code>"${array[@]}"</code> are important exceptions: they can produce **multiple distinct arguments** while preserving element boundaries.

## 4. Stage 1: Brace Expansion

**Brace expansion** generates multiple strings from alternatives or a sequence written directly in Bash syntax. This is a **textual** expansion that occurs before all other expansions.

~~~bash
printf '<%s>\n' src/{main,test}/config.yml
printf '<%s>\n' file{A,B,C}.txt
printf '<%s>\n' {1..4}
printf '<%s>\n' {a..e..2}
~~~

Main outputs:

~~~text
<src/main/config.yml>
<src/test/config.yml>
<fileA.txt>
<fileB.txt>
<fileC.txt>
<1>
<2>
<3>
<4>
<a>
<c>
<e>
~~~

Key characteristics to remember:

- Alternatives are comma-separated, such as <code>{dev,prod}</code>, or a sequence such as <code>{1..5}</code>.
- Curly braces must appear as **unquoted syntax** in a form Bash recognizes.
- Any preamble/postscript around the braces is attached to each generated result.
- You cannot store the text <code>{a,b}</code> in a variable and expect Bash to automatically run brace expansion again on the variable's content.
- Bash brace expansion is **different** from parameter expansion with a dollar sign: <code>${var}</code> is variable expansion and does not generate alternatives.

Try:

~~~bash
choices='{one,two}'
printf '<%s>\n' "$choices"
printf '<%s>\n' {one,two}
~~~

The outputs are **one** string <code>{one,two}</code>, and then **two** strings <code>one</code> and <code>two</code>, respectively.

Because brace expansion happens early, variable names have not yet been expanded at this step:

~~~bash
suffix='.txt'
printf '<%s>\n' data{A,B}"$suffix"
~~~

Bash generates two branches, <code>dataA...</code> and <code>dataB...</code>, and only then replaces <code>$suffix</code> with <code>.txt</code>. The double quotes around the variable protect the appended value from word splitting/globbing.

> **Note on size:** Large brace sequences can generate a huge number of words before the command executes. Do not generate massive sequences without knowing their impact on argument counts and operating system limits.

## 5. Stage 2: Tilde Expansion

Bash expands an unquoted <code>~</code> in eligible positions—typically at the **beginning of a word**—into the HOME directory or another designated directory according to Bash rules.

~~~bash
printf '<%s>\n' ~
printf '<%s>\n' ~/projects
printf '<%s>\n' "~"
~~~

The first two lines typically contain the current user's HOME path. The last line prints a **literal tilde** because the <code>~</code> is quoted.

If the value is read from a variable:

~~~bash
path='~/projects'
printf '%s\n' "$path"
~~~

The result remains <code>~/projects</code>. Bash does not automatically re-run tilde expansion on variable contents after parameter expansion.

In a Bash variable assignment, a <code>~</code> at an appropriate position can also be expanded:

~~~bash
HOME_COPY=~
printf '%s\n' "$HOME_COPY"
~~~

To construct a path from the HOME variable clearly and testably:

~~~bash
data_dir="$HOME/data"
printf '%s\n' "$data_dir"
~~~

Do not treat <code>~</code> and <code>$HOME</code> as identical in every situation: one is tilde expansion syntax and the other is parameter expansion; position and quoting can make them behave differently.

## 6. Stage 2: Parameter and Variable Expansion

Bash replaces variable/parameter syntax with its current value, or applies a transformation to that value. That is **parameter expansion**, covering regular variables, positional parameters, and special parameters.

### 6.1. Basic Forms: $name and ${name}

~~~bash
user='Minh'
printf 'Xin chao %s\n' "$user"
printf 'Tep: %s\n' "${user}_report.txt"
~~~

The braces in <code>${user}</code> delimit the variable name boundary. If you write <code>$user_report</code>, Bash looks for a variable named <code>user_report</code> rather than automatically interpreting it as <code>$user</code> plus the suffix <code>_report</code>.

Double quotes protect the expansion result from unwanted word splitting and filename expansion:

~~~bash
file='./du lieu/nhat ky.log'
printf '<%s>\n' "$file"
~~~

### 6.2. Default Values and Distinguishing Unset from Empty String

Bash provides these commonly used operators:

| Syntax | Meaning |
| --- | --- |
| <code>${name:-guest}</code> | Use <code>guest</code> when the variable is **unset or empty** |
| <code>${name-guest}</code> | Use <code>guest</code> only when the variable is **unset** |
| <code>${name:=guest}</code> | Assign <code>guest</code> to the variable when unset or empty, then use the value |
| <code>${name:?message}</code> | Raise an error when unset or empty, with the specified message |
| <code>${name:+present}</code> | Return <code>present</code> when the variable is set and non-empty |
| <code>${#name}</code> | Get the length of the value according to Bash semantics |

Try this in a subshell to avoid modifying variables in the main session:

~~~bash
(
  unset region
  printf 'Unset, co dau hai cham: <%s>\n' "${region:-default}"
  printf 'Unset, khong dau hai cham: <%s>\n' "${region-default}"

  region=''
  printf 'Empty, co dau hai cham: <%s>\n' "${region:-default}"
  printf 'Empty, khong dau hai cham: <%s>\n' "${region-default}"
)
~~~

The results are <code>default</code>, <code>default</code>, <code>default</code>, and an **empty string**, respectively. The colon changes the condition for treating empty values as missing.

With <code>set -u</code> (*nounset*), reading an undeclared variable normally causes an error. When a fallback value is needed, use parameter expansion such as <code>"${name:-}"</code> or <code>"${name-default}"</code> according to the intended semantics.

### 6.3. Prefix/Suffix Stripping and Pattern Substitution

Bash also supports string manipulation via parameter expansion:

~~~bash
path='reports/2026/result.csv'
printf 'Bo tien to ngan nhat: %s\n' "${path#*/}"
printf 'Bo tien to dai nhat: %s\n' "${path##*/}"
printf 'Bo hau to ngan nhat: %s\n' "${path%.*}"
printf 'Thay the: %s\n' "${path//result/output}"
~~~

Expected outputs:

~~~text
Bo tien to ngan nhat: 2026/result.csv
Bo tien to dai nhat: result.csv
Bo hau to ngan nhat: reports/2026/result
Thay the: reports/2026/output.csv
~~~

The operators <code>#</code>, <code>##</code>, <code>%</code>, and <code>%%</code> use **shell patterns**, not regular expressions. Quoting inside the pattern in these operators follows specific rules; do not assume every pattern is treated as a literal string.

### 6.4. Positional and Special Parameters

When running a script such as:

~~~bash
bash ./build.sh src/main.txt out/result.txt
~~~

the script receives <code>$1</code> and <code>$2</code> as the first two arguments, <code>$#</code> as the argument count, and <code>"$@"</code> as the standard way to preserve each argument when forwarding.

~~~bash
printf 'So doi so: %s\n' "$#"
printf 'Doi so: <%s>\n' "$@"
~~~

<code>$?</code> holds the exit status of the most recently completed command or pipeline. Save it immediately if needed:

~~~bash
grep -q 'ERROR' ./app.log
status=$?
printf 'Trang thai grep: %s\n' "$status"
~~~

The example assumes <code>app.log</code> exists. <code>grep</code> typically returns 0 when found, 1 when not found, and greater than 1 on error; the script must decide how to handle each value.

## 7. Stage 2: Command Substitution

**Command substitution** executes a command or command list and replaces the syntax with its **stdout**:

~~~bash
today=$(date +%Y-%m-%d)
printf 'Ngay: %s\n' "$today"
~~~

The example assumes the environment has the <code>date</code> utility. In Bash, the recommended syntax is <code>$( ... )</code>. The legacy backtick form also exists, but it is harder to read and nest across multiple quoting layers.

### 7.1. Command Substitution Strips Trailing Newlines from stdout

~~~bash
result=$(printf 'one\ntwo\n\n')
printf '<%s>\n' "$result"
~~~

Bash removes **trailing newline characters** from the command substitution result. Newlines in the **middle** of the content are preserved. Thus the result here corresponds to two lines, <code>one</code> and <code>two</code>, without the trailing newlines.

If you **do not quote** the command substitution result, Bash can still perform word splitting and filename expansion:

~~~bash
result=$(printf 'one two\n')
printf '<%s>\n' $result
printf '<%s>\n' "$result"
~~~

The unquoted line usually prints two arguments; the quoted line prints one argument, <code>one two</code>.

### 7.2. Stdout, Stderr, and Exit Code Are Three Separate Concerns

~~~bash
result=$(printf 'DATA\n')
status=$?
printf 'Data=<%s>, exit=%s\n' "$result" "$status"
~~~

Only **stdout** is captured as the substitution result by default. Stderr does not enter the variable unless you explicitly redirect streams. You must check the exit code if the inner command can fail.

An easy-to-miss detail:

~~~bash
result=$(false)
status=$?
printf 'Assignment status=%s\n' "$status"

printf '%s\n' "$(false)"
status=$?
printf 'Printf status=%s\n' "$status"
~~~

When an assignment contains only command substitution, the status can be the status of that substitution. However, in <code>printf '%s\n' "$(false)"</code>, the status of the overall command is typically the status of **printf**, so it can still be 0 even if the substitution failed.

So that automation does not miss failures, check status at the right level:

~~~bash
if result=$(some_command); then
  printf 'Nhan duoc: %s\n' "$result"
else
  status=$?
  printf 'some_command that bai: %s\n' "$status" >&2
fi
~~~

<code>some_command</code> in the example is a placeholder name and should only be run when replaced with an actual tool.

### 7.3. Data Output Is Not Re-Parsed into Commands

~~~bash
value=$(printf '%s\n' 'hello; $(printf danger)')
printf '<%s>\n' "$value"
~~~

After command substitution, the <code>;</code> and <code>$(printf danger)</code> in the **printed value** are just data. They do not automatically become a new operator or command substitution.

Risk arises when you actively use <code>eval</code>, build a script snippet from data and invoke <code>bash -c</code>, or pass data into another program with its own syntax without control. Passing argv with clear boundaries is the more testable choice.

## 8. Stage 2: Arithmetic Expansion

Bash uses <code>$(( ... ))</code> to evaluate arithmetic expressions:

~~~bash
count=7
printf 'Ket qua: %s\n' "$((count + 5))"
printf 'Luy thua: %s\n' "$((2 ** 3))"
~~~

The results are <code>12</code> and <code>8</code>. This is **arithmetic expansion**, not an invocation of an external program like <code>expr</code>.

Notes:

- Bash arithmetic primarily handles **integers** within the limits of the platform's integer type and does not support floating-point numbers like Python.
- Expressions can use variables, arithmetic operators, and some assignment/increment-decrement operators; therefore, avoid passing arbitrary arithmetic expressions from untrusted sources.
- Syntax errors or invalid operations (such as division by 0) can produce error messages and affect script execution flow.
- When passing the result as data, quoting still helps preserve the intent of a single argument.

Practical example:

~~~bash
total=17
batch_size=5
batches=$(( (total + batch_size - 1) / batch_size ))
printf 'So batch can chay: %s\n' "$batches"
~~~

This performs ceiling division for positive integers when <code>batch_size</code> is nonzero.

**Distinction:** <code>$(( ... ))</code> is arithmetic expansion that returns a value, whereas <code>(( ... ))</code> is a Bash arithmetic evaluation construct with its own exit status rules; use each for its intended purpose.

## 9. Stage 2: Process Substitution

When the platform supports FIFOs or <code>/dev/fd</code> paths, Bash provides **process substitution**:

~~~bash
diff <(printf 'alpha\nbeta\n') <(printf 'alpha\ngamma\n')
~~~

Here:

- <code>&lt;( ... )</code> provides a special pathname representing the **output stream** of a process.
- The <code>diff</code> command receives those paths as input arguments.
- Bash does not require manually creating two temporary data files.

With <code>&gt;( ... )</code>, Bash can provide a destination for another program to **write data into the stdin** of the specified process. This form of substitution is useful for connecting data streams to tools that expect file path arguments.

Important caveats:

- Process substitution is a Bash feature conditional on OS support, not a feature present in every <code>sh</code> shell.
- It is not the same as command substitution: <code>$(...)</code> places stdout text into a **word value** (and strips trailing newlines); <code>&lt;(...)</code> typically provides a **stream pathname**.
- The process inside process substitution can run concurrently; its failure does not automatically become the exit code of the main command. Automation designs need an appropriate error-checking mechanism.

## 10. Stage 3: Word Splitting

After eligible expansions, Bash can perform **word splitting** if the result is not protected by double quotes. Bash uses the value of the <code>IFS</code> (*Internal Field Separator*) variable to decide how to split.

~~~bash
value='alpha beta'
printf '<%s>\n' $value
printf '<%s>\n' "$value"
~~~

By default, IFS typically contains space, Tab, and newline. The unquoted result is split into two words, while the quoted version preserves <code>alpha beta</code>.

### 10.1. IFS Is a Splitting Rule, Not a CSV Parser

~~~bash
(
  IFS=:
  value='red:green:blue'
  printf '<%s>\n' $value
)
~~~

In the subshell above, IFS is temporarily changed to a colon. The result can be split on <code>:</code>. Note that splitting with **IFS whitespace** and **IFS non-whitespace** follows different rules, including for empty fields.

Do not use word splitting as a reliable CSV/JSON parser. Those formats have their own quoting, escaping, and empty-field rules; use an appropriate parser tool.

### 10.2. Empty Values and Argument Counts

~~~bash
(
  empty=''
  set -- "$empty"
  printf 'Quoted: argc=%s\n' "$#"

  set -- $empty
  printf 'Unquoted: argc=%s\n' "$#"
)
~~~

The output is usually:

~~~text
Quoted: argc=1
Unquoted: argc=0
~~~

<code>"$empty"</code> preserves **one empty argument**, whereas unquoted expansion can eliminate that argument. This is the root cause of many bugs when a script receives optional parameters or potentially empty paths.

### 10.3. Bash Arrays: Preserving Exact Argument Boundaries

~~~bash
args=('one two' '' 'three*four')
printf 'So phan tu: %s\n' "${#args[@]}"
printf '<%s>\n' "${args[@]}"
~~~

The array has **three elements**. With <code>"${args[@]}"</code>, each element is passed as a separate argument, including the empty string and the literal asterisk.

In a wrapper script:

~~~bash
#!/usr/bin/env bash
printf 'Caller truyen %s doi so\n' "$#"
bash ./next-script.sh "$@"
~~~

<code>"$@"</code> preserves the boundaries of positional parameters. Do not use <code>$*</code> or unquoted <code>$@</code> when the goal is to forward the exact arguments received.

## 11. Stage 4: Filename/Pathname Expansion

**Filename expansion** (also called *globbing*) replaces wildcard patterns such as <code>*</code>, <code>?</code>, and <code>[...]</code> with matching filenames.

~~~bash
printf '<%s>\n' *.log
printf '<%s>\n' '*.log'
~~~

- In the first line, Bash searches for files matching the pattern <code>*.log</code> in the current directory.
- In the second line, quoting protects the pattern so it becomes **a single literal argument**.

If no files match, Bash typically leaves the unmatched pattern intact by default. Options such as <code>nullglob</code> and <code>failglob</code> change that behavior.

### 11.1. Word Splitting Can Happen Before Globbing

~~~bash
(
  pattern='*.log'
  printf '<%s>\n' $pattern
  printf '<%s>\n' "$pattern"
)
~~~

The <code>pattern</code> variable is expanded first. If the unquoted result contains glob characters, Bash can perform filename expansion in the subsequent step. Therefore, the first statement can print multiple filenames, while the second prints literally <code>*.log</code>.

**Do not assume a variable containing an asterisk automatically acts as a pattern when quoted.** This is a useful property: data with special characters can be preserved intact by quoting.

### 11.2. Glob Options in Bash

~~~bash
(
  shopt -s nullglob
  matches=(./*.log)
  printf 'Tim thay %s tep .log\n' "${#matches[@]}"
)
~~~

If no files match, <code>nullglob</code> causes the unmatched pattern to vanish, leaving the array with zero elements. All <code>shopt</code> changes are scoped to the subshell.

Related options:

| Option | Typical Effect |
| --- | --- |
| <code>nullglob</code> | Unmatched pattern produces 0 words |
| <code>failglob</code> | Unmatched pattern causes an expansion error |
| <code>dotglob</code> | Allows patterns to also match names starting with a dot, per glob rules |
| <code>nocaseglob</code> | Ignores case when globbing, if enabled |
| <code>set -f</code> | Disables pathname expansion (*noglob*) for eligible commands |

Other Bash rules, such as handling <code>.</code>, <code>..</code>, or hidden files, also depend on options and shell version. Always verify in the target environment when glob behavior is part of the business outcome.

### 11.3. When to Quote a Pattern and When Not To

When **Bash** should expand the file list, leave the pattern unquoted in the appropriate position:

~~~bash
for file in ./*.log; do
  [[ -e "$file" ]] || continue
  printf 'Xu ly: %s\n' "$file"
done
~~~

The condition <code>[[ -e "$file" ]]</code> skips the literal pattern when no files match under default behavior. If you also need to handle broken symbolic links, adjust the condition accordingly.

When the **target program** needs to receive the pattern to match it itself, quote the pattern:

~~~bash
find . -type f -name '*.log'
~~~

In this example, Bash should pass the exact string <code>*.log</code> to <code>find</code>. Without quotes, Bash could expand the pattern in the current directory and alter the argument count or command meaning.

## 12. Stage 5: Quote Removal

After the appropriate expansion steps, Bash removes **the quote characters that were used to control how the input was parsed**.

~~~bash
printf '<%s>\n' "hello world"
printf '<%s>\n' 'hello world'
printf '<%s>\n' hello\ world
~~~

All three commands pass **one argument** containing <code>hello world</code> to <code>printf</code>. The quotes and escape backslash served the shell and therefore do not appear in the final data.

However, quote characters that are **data** can still be preserved:

~~~bash
printf '<%s>\n' '"hello world"'
~~~

The double quotes in this example are **inside single quotes**, so they are literal characters passed to <code>printf</code>.

Quote removal is the final stage of ordinary word expansion; it does not start a new parsing round. Bash does not take the expanded string and re-parse it as a complete shell program.

## 13. Tracing End-to-End: Three Combined Examples

### 13.1. Brace First, Parameter Second

~~~bash
suffix='.txt'
printf '<%s>\n' report{A,B}"$suffix"
~~~

| Step | Intermediate Form |
| --- | --- |
| Parse | Reads the word <code>report{A,B}"$suffix"</code> |
| Brace expansion | Two branches containing <code>reportA</code> and <code>reportB</code>, with <code>$suffix</code> still awaiting expansion |
| Parameter expansion | Appends <code>.txt</code> to both branches |
| Word splitting/glob | Does not split the suffix because <code>"$suffix"</code> is quoted |
| Quote removal | Program receives <code>reportA.txt</code> and <code>reportB.txt</code> |

Output:

~~~text
<reportA.txt>
<reportB.txt>
~~~

### 13.2. Parameter → Word Splitting → Filename Expansion

Suppose the current directory contains two files, <code>a.log</code> and <code>b.log</code>:

~~~bash
pattern='*.log'
printf '<%s>\n' $pattern
printf '<%s>\n' "$pattern"
~~~

First call: parameter expansion produces <code>*.log</code>; then pathname expansion can turn it into two filenames. Second call: double quotes preserve one literal argument <code>*.log</code>. The number of files on disk determines the argument count in the first call.

### 13.3. Command Substitution Followed by Word Splitting

~~~bash
value=$(printf 'hello world\n')
printf '<%s>\n' $value
printf '<%s>\n' "$value"
~~~

Command substitution produces the string <code>hello world</code>, stripping the trailing newline. When unquoted, word splitting separates it into <code>hello</code> and <code>world</code>. When quoted, the program receives one argument, <code>hello world</code>.

**How to observe directly:** use the format <code>printf '<%s>\n'</code> to see each argument on its own line, instead of using <code>echo</code> and guessing boundaries between arguments.

## 14. Contexts with Special Rules

The general stage table is a starting point, but **Bash does not apply every step identically to every syntactic position**.

### 14.1. Simple Variable Assignment

~~~bash
value='one two'
copy=$value
printf '<%s>\n' "$copy"
~~~

In the assignment <code>copy=$value</code>, Bash does not perform ordinary word splitting and filename expansion on the value as it would on a command argument word. Thus <code>copy</code> retains <code>one two</code> without needing <code>copy="$value"</code> to prevent word splitting in this specific simple-assignment context.

Even so, writing <code>copy="$value"</code> states intent clearly and reduces mistakes when moving snippets to other contexts. Commands like <code>export</code>, <code>local</code>, or external programs have their own syntactic contexts; do not mechanically infer from every word containing <code>=</code> that Bash treats it as an assignment word.

### 14.2. The [[ ... ]] Conditional Construct

Inside <code>[[ ... ]]</code>, Bash applies special expansion rules and does not perform word splitting or pathname expansion as on ordinary command arguments:

~~~bash
file='report final.log'
if [[ $file == *.log ]]; then
  printf 'La tep log\n'
fi
~~~

Here, the unquoted right-hand side of <code>==</code> is treated as a **pattern**. If you want a literal comparison against a string containing <code>*</code>, quote that part:

~~~bash
actual='report.log'
expected='*.log'

[[ $actual == $expected ]] && printf 'Match pattern\n'
[[ $actual == "$expected" ]] && printf 'Match literal\n'
~~~

The first line can match the pattern; the second line is true only if <code>actual</code> contains the exact characters <code>*.log</code>. This is why a mechanical "quote everything" rule cannot be applied blindly to every pattern operand.

### 14.3. Redirection Requires One Resolved Filename

~~~bash
output='./ket qua/bao cao.txt'
printf 'Done\n' > "$output"
~~~

The path in a redirection is also expanded under specific rules and must resolve to a suitable target. Quoting the filename clearly represents paths with spaces, wildcards, or special characters; it does not create missing directories or guarantee write permission.

Do not confuse the <code>></code> **redirection operator** with a <code>></code> character appearing inside a data value.

### 14.4. Quoting and Escaping Take Effect from the Start

~~~bash
name='A B'
printf '<%s>\n' "$name"
printf '<%s>\n' '$name'
printf '<%s>\n' \$name
~~~

- Double quotes allow parameter expansion while preventing argument splitting.
- Single quotes keep <code>$name</code> as a literal string.
- Escaping the <code>$</code> sign also preserves a literal dollar character.

**Quoting is recorded by Bash when reading the statement**, and quote removal removes the syntactic quote characters after the eligible steps. Thus the effect of quoting persists across the stages; you cannot "wait until the final step to decide on quoting."

## 15. Connections to PATH, Scripts, and How Bash Differs from PowerShell

### 15.1. PATH Is Not Automatically Split into Commands

~~~bash
printf 'PATH=%s\n' "$PATH"
command -v bash
~~~

PATH is an environment variable containing a list of **command search directories**, typically colon-separated on Unix. How Bash locates executables along PATH is the **command lookup** mechanism; it differs from IFS word splitting and glob filename expansion.

If a script builds a tool path from a variable:

~~~bash
tool_dir='/opt/my tools/bin'
tool="$tool_dir/report"
"$tool" --version
~~~

Quoting ensures the program path is passed as a single word. The example only runs when the file actually exists and has execute permission. Avoid concatenating a multi-part command string and using <code>eval</code> to invoke it.

### 15.2. String Concatenation Does Not Imply Code Execution

~~~bash
input='one; $(printf SHOULD_NOT_RUN)'
printf 'Value: %s\n' "$input"
~~~

The <code>;</code> and <code>$(...)</code> inside the **variable value** are data; Bash does not automatically re-parse them as commands. Risk increases when you actively assemble a command line from data and use <code>eval</code> or <code>bash -c</code> to re-parse it.

For scripts taking parameters, prefer Bash arrays and <code>"$@"</code> when passing arguments to downstream programs. Combine this with checking exit codes, stderr, and the working environment so automation behaves predictably.

### 15.3. Do Not Mechanically Apply Bash Stages to PowerShell

PowerShell also has variables, expressions, wildcards, and substitution syntax, but its processing model differs from Bash:

| Concern | Bash | PowerShell |
| --- | --- | --- |
| Variable expansion | <code>$name</code>, <code>${name}</code> | <code>$name</code>, <code>$env:NAME</code> for environment variables |
| Arithmetic evaluation in command strings | <code>$((2 + 3))</code> | <code>(2 + 3)</code> or <code>$(2 + 3)</code> inside expandable strings / appropriate contexts |
| Brace expansion like <code>{a,b}</code> | Yes | No direct equivalent |
| Word splitting from variables with spaces | Can occur if expanded unquoted | Does not apply the same Bash mechanism to a string variable |
| Globs on command arguments | Shell can expand <code>*.log</code> to filenames | Many cmdlets accept patterns via <code>-Path</code>; use <code>-LiteralPath</code> for literal paths |
| Pipelines | Typically pass byte/text streams between processes | Primarily pass objects between cmdlets |

A PowerShell script should be written in PowerShell semantics rather than copying Bash expansion order directly into cmdlet or external application calls. When running cross-platform, inspect argv boundaries and how the receiving program actually parses parameters.

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| Bash expands variables and then re-reads the string as new command syntax | Normal expansion results are not automatically re-parsed as a script |
| Brace expansion and ${var} are the same mechanism | Brace expansion is syntactic patterns like <code>{a,b}</code>; <code>${var}</code> is parameter expansion |
| <code>~</code> always expands to HOME | It depends on position and quoting; <code>"~"</code> is literal |
| <code>$(command)</code> always preserves every newline | Bash strips trailing newlines from stdout |
| A failing command substitution always fails the entire command | An outer command's exit code can mask a substitution failure |
| <code>"$@"</code> is a single string | It keeps each parameter as a separate argument in eligible Bash contexts |
| Pattern <code>*.log</code> always matches files | Depends on matching files, quoting, and glob options |
| Quote removal causes the command to be re-parsed | It only removes syntactic quote characters after expansion steps |
| Assignment <code>x=$value</code> always undergoes word splitting like <code>cmd $value</code> | Assignment words in simple contexts follow special rules |
| Bash and PowerShell expand expressions the same way | The two shells have different syntax, rules, and data models |

## 17. Step-by-Step Practice

### Exercise 1. Predict the Order of Brace and Parameter Expansion

~~~bash
suffix='_done'
printf '<%s>\n' task{1,2}"$suffix"
~~~

**Question:** How many data arguments does <code>printf</code> receive? Which strings appear?

**Answer:** Two strings: <code>task1_done</code> and <code>task2_done</code>. Brace expansion creates two branches first, and then parameter expansion substitutes the suffix value in each branch.

### Exercise 2. Compare Literal Tilde and Tilde Expansion

~~~bash
path='~/work'
printf '<%s>\n' ~
printf '<%s>\n' "$path"
printf '<%s>\n' "~"
~~~

**Question:** Which line uses tilde expansion, and which lines preserve the <code>~</code> character?

**Answer:** The first line has an unquoted <code>~</code> in an eligible position so it usually becomes HOME; the next two lines keep a literal <code>~</code>.

### Exercise 3. Observe the Stages on Data Containing Whitespace

~~~bash
text='alpha beta'
printf '<%s>\n' $text
printf '<%s>\n' "$text"
~~~

**Question:** Which line passes two arguments? Explain using the order of parameter expansion followed by word splitting.

**Answer:** The unquoted line usually passes two arguments; the quoted line remains one string.

### Exercise 4. Command Substitution and Newlines

~~~bash
value=$(printf 'a\nb\n\n')
printf '<%s>\n' "$value"
~~~

**Question:** Why are the trailing newlines gone? If you remove double quotes around <code>$value</code>, how can the argument count change?

**Answer:** Command substitution strips trailing newlines before word splitting; if quotes are removed, the middle newline can act as a separator under default IFS.

### Exercise 5. Compare Two Array Expansion Forms

~~~bash
args=('one two' '' 'three')
printf 'Mang duoc quote:\n'
printf '<%s>\n' "${args[@]}"

printf 'Mang khong quote:\n'
printf '<%s>\n' ${args[@]}
~~~

**Question:** Which element boundaries are altered or lost in the unquoted case? Why use <code>"${args[@]}"</code> in wrapper scripts?

**Answer:** The quoted form preserves every element and the empty string; the unquoted form can undergo word splitting and drop empty values.

### Exercise 6. Observe Filename Expansion Options

In a practice directory, create files and run:

~~~bash
touch first.log second.log
printf 'Mo rong: <%s>\n' ./*.log
printf 'Literal: <%s>\n' './*.log'

(
  shopt -s nullglob
  files=(./*.missing-extension)
  printf 'So ket qua khong khop: %s\n' "${#files[@]}"
)
~~~

**Expected:** The first command lists the two <code>.log</code> files; the second prints one literal pattern; the <code>files</code> array has 0 elements when no file matches the test pattern. The files <code>first.log</code> and <code>second.log</code> are created in the practice directory; clean them up manually when finished.

### Exercise 7. Write a Wrapper Forwarding argv and Returning the Exit Code

A Bash wrapper receiving arguments and calling another script must preserve arguments with spaces, wildcard characters, and empty strings:

~~~bash
#!/usr/bin/env bash

if bash ./worker.sh "$@"; then
  printf 'Worker thanh cong\n'
else
  status=$?
  printf 'Worker that bai: exit=%s\n' "$status" >&2
  exit "$status"
fi
~~~

**Question:** Why must you use <code>"$@"</code> and place the call inside an <code>if</code> condition? If <code>set -e</code> is enabled, how can error handling change?

**Answer:** <code>"$@"</code> preserves argv boundaries; <code>if</code> lets you handle both success and failure states without depending on whether the shell exits early under <code>set -e</code> in other contexts.

## 18. Checklist When Analyzing a Tricky Bash Command

1. **How did Bash parse the initial syntax?** Are there <code>;</code>, pipes, redirects, quotes, or assignments?
2. **Is there brace expansion?** Look for <code>{a,b}</code> patterns or sequences written directly.
3. **Is there an unquoted tilde in an eligible position?** Distinguish from <code>"~"</code> or a variable value containing <code>~</code>.
4. **What do variable, command, arithmetic, or process substitutions produce?** Note the value and any errors that can arise.
5. **Which values are not double-quoted?** Check how many extra arguments word splitting could create.
6. **Are there unquoted glob characters?** Check actual filenames and shell options like <code>nullglob</code>.
7. **After quote removal, what arguments does the program receive?** Are there empty arguments or filenames starting with <code>-</code>?
8. **Is there a special context?** Assignments, <code>[[ ... ]]</code>, redirections, or arrays have their own rules.
9. **Where does the exit code come from?** Check the outer command, command substitutions, and pipeline results at each level.
10. **Is the command running in Bash or another shell?** PATH, profiles, and shell versions can differ in CI/schedulers.

---

**Key takeaway:** For ordinary Bash command words, think in the sequence **brace → tilde/parameter/arithmetic/command/process substitution → word splitting → filename expansion → quote removal**. Quoting is determined when the shell reads the syntax and shapes all subsequent stages. For safe automation, preserve argument boundaries with <code>"$var"</code>, <code>"$@"</code>, or <code>"${array[@]}"</code> as needed, check exit codes, and never re-parse input data into shell commands.
