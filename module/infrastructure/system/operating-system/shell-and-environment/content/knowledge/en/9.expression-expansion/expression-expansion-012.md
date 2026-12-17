# Limits of Double Quotes Across Each Type of Expansion

## 1. What Do Double Quotes Protect Against and What Do They Not?

In Bash, double quotes (<code>"..."</code>) keep most of a word together as an argument with clear boundaries. They are especially useful when variable values contain spaces, wildcard characters like <code>*</code>, paths with brackets, or empty strings. However, **double quotes do not disable all expansions**: Bash still performs parameter expansion, command substitution, and arithmetic expansion inside double quotes.

Start with an example:

~~~bash
name='Lan Anh'
printf 'Khong nhay kep: <%s>\n' $name
printf 'Co nhay kep: <%s>\n' "$name"
printf 'Van mo rong bien: <%s>\n' "$HOME"
~~~

On the first line, Bash splits <code>Lan Anh</code> into two arguments; the second line keeps it as **one argument**. The third line demonstrates that <code>$HOME</code> still expands to its value inside double quotes.

This lesson belongs to the **Expression Expansion** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. Knowing the boundaries of double quotes is essential for writing scripts and handling paths, `PATH`, environment variables, pipelines, data streams, and exit codes safely and testably. When invoking external programs or passing parameters across shells, knowing exactly when expansions happen also prevents dropped arguments, misinvoked tools, and filename bugs.

After this lesson, you will be able to:

- Distinguish expansion types that are **suppressed** vs. **still performed** inside Bash double quotes.
- Explain why <code>"$var"</code> generally preserves one argument while <code>"$@"</code> can produce multiple arguments.
- Check the effect of double quotes on brace, tilde, parameter, command, arithmetic, process substitution, word splitting, and pathname expansion.
- Identify the specific role of backslash escaping inside double quotes.
- Separate shell-layer quoting from wildcard, regex, and option parsing in target programs.
- Apply these rules to scripts handling paths, forwarding arguments, and verifying automation outcomes.

## 2. Overview by Expansion Type

For **ordinary Bash command words**, the table below summarizes the effect of double quotes:

| Expansion Type | When Unquoted | When Entirely Inside Double Quotes |
| --- | --- | --- |
| **Brace expansion** <code>{a,b}</code> | Can generate multiple words such as <code>a</code>, <code>b</code> | Suppressed when the brace syntax lies inside the quoted portion |
| **Tilde expansion** <code>~</code> | Can expand to HOME directory at eligible positions | Suppressed when the <code>~</code> character is quoted |
| **Parameter expansion** <code>$name</code>, <code>${name}</code> | Replaced with value; result may then undergo splitting/globbing | **Still performed**; result is generally shielded from splitting/globbing |
| **Command substitution** <code>$(command)</code> | Runs command, captures stdout; result may undergo splitting/globbing | **Still executes**; result stays inside the quoted word |
| **Arithmetic expansion** <code>$((expr))</code> | Evaluates integer expression | **Still evaluates**; result stays inside the quoted word |
| **Process substitution** <code>&lt;(cmd)</code>, <code>&gt;(cmd)</code> | Can create a stream pathname when unquoted and supported by OS | Not recognized as process substitution when the entire syntax is quoted |
| **Word splitting** | Can split unquoted expansion results using IFS | Generally **suppressed** |
| **Pathname expansion** <code>*.log</code> | Can expand to matching filenames | **Suppressed** for the quoted portion |
| **Quote removal** | Strips syntactic quote/escape characters | Still strips syntactic double quotes after eligible steps |

There are two major exceptions to the mental shortcut "double quotes make one argument": <code>"$@"</code> and <code>"${array[@]}"</code> can still produce **multiple arguments**, one per positional parameter or array element. This is specifically designed to preserve element boundaries.

~~~mermaid
flowchart TD
    A["Bash parses word and sees double quotes"] --> B["Quoted brace and tilde are suppressed"]
    B --> C["Parameter / command / arithmetic expansion still run"]
    C --> D["Quoted results are shielded from word splitting and globbing"]
    D --> E{"Using $@ or array[@]?"}
    E -->|Yes| F["Keep each parameter / element as a separate word"]
    E -->|No| G["Normally keep as one word"]
    F --> H["Quote removal and pass argv"]
    G --> H
~~~

This model helps predict **arguments**. Special contexts such as variable assignments, <code>[[ ... ]]</code> conditionals, redirections, and parameter expansion patterns have their own rules; always consider syntactic context alongside quote marks.

## 3. How Do Double Quotes Differ from Single Quotes?

In Bash, single quotes (<code>'...'</code>) preserve every character inside verbatim: <code>$</code>, <code>~</code>, <code>*</code>, and <code>$(...)</code> are treated as literal text. Double quotes (<code>"..."</code>) protect word boundaries while **still allowing certain expansions**.

~~~bash
name='Mai'
printf '<%s>\n' '$name'
printf '<%s>\n' "$name"
printf '<%s>\n' '$(printf OK)'
printf '<%s>\n' "$(printf OK)"
~~~

Outputs, respectively:

~~~text
<$name>
<Mai>
<$(printf OK)>
<OK>
~~~

The quote marks themselves are not data passed to <code>printf</code>: Bash processes them as syntax and strips them during *quote removal*.

**Command-reading tip:** When you see a double-quoted word, first ask **"Which expansions is Bash still allowed to perform inside?"**, and only then ask **"How many arguments does the result produce?"**. Never think of double quotes as a switch that turns off all expansion.

## 4. Brace Expansion: Double Quotes Prevent Generating Branches

Bash **brace expansion** processes syntax like <code>{red,blue}</code> or <code>{1..3}</code> before ordinary variable expansions.

~~~bash
printf '<%s>\n' file{A,B}.txt
printf '<%s>\n' "file{A,B}.txt"
~~~

The first line produces two words:

~~~text
<fileA.txt>
<fileB.txt>
~~~

The second line produces one literal word:

~~~text
<file{A,B}.txt>
~~~

**Scope of protection:** Bash can combine quoted and unquoted segments within a single word. If **only the prefix** is quoted while the brace syntax remains unquoted, brace expansion still runs:

~~~bash
printf '<%s>\n' "file"{A,B}.txt
~~~

The output still includes <code>fileA.txt</code> and <code>fileB.txt</code>.

The curly braces of **parameter expansion** differ from brace expansion:

~~~bash
name='An'
printf '<%s>\n' "${name}"
~~~

<code>${name}</code> starts with a dollar sign and is therefore **parameter expansion**, which still runs inside double quotes. Never conclude "anything with curly braces is blocked by double quotes"—inspect the **full syntax**.

## 5. Tilde Expansion: A Quoted `~` Does Not Become HOME

Bash supports a leading <code>~</code> (and in certain assignment contexts) to represent the HOME directory or a user's home directory.

~~~bash
printf '<%s>\n' ~
printf '<%s>\n' ~/"my docs"
printf '<%s>\n' "~"
printf '<%s>\n' "~/my docs"
~~~

In the first two lines, <code>~</code> is unquoted in an eligible position and normally expands to HOME. The last two lines keep a literal <code>~</code> because it sits inside double quotes.

When you want a HOME path that **both expands and stays safe with spaces**, use the HOME variable:

~~~bash
docs="$HOME/my docs"
printf 'Duong dan: <%s>\n' "$docs"
~~~

Here, double quotes **do not block parameter expansion** of <code>$HOME</code>, so the real path is built while spaces in <code>my docs</code> and HOME are protected.

An often-overlooked detail:

~~~bash
path='~/project'
printf '<%s>\n' "$path"
~~~

The result is literal <code>~/project</code>. Bash **does not re-expand a tilde** produced after parameter expansion. Therefore, quoting or unquoting a variable holding <code>~</code> is not how you resolve it to HOME; build the path from <code>$HOME</code> from the start.

## 6. Parameter Expansion: Still Runs Inside Double Quotes

This is the most frequently used expansion type. Double quotes do not prevent Bash from reading variables, positional parameters, or parameter expansion operators.

### 6.1. Variable Values and Argument Boundaries

~~~bash
file='./du lieu/bao cao.txt'
printf 'Co nhay kep: <%s>\n' "$file"
printf 'Khong nhay kep: <%s>\n' $file
~~~

The quoted command passes exactly **one path value** to the program. The unquoted command can split the path into two words; if any part contains wildcards, pathname expansion can also occur afterward.

In Bash, parameter expansion occurs in both statements. The difference lies in **how the expansion result is processed**, not whether the variable expands.

### 6.2. Using Braces to Delimit Variable Names

~~~bash
name='Lan'
printf '<%s>\n' "${name}_report.csv"
~~~

The result is <code>Lan_report.csv</code>. The braces in <code>${name}</code> mark where the variable name ends. Writing <code>$name_report</code> tells Bash to look up a variable named <code>name_report</code> per naming rules.

### 6.3. Conditional Operators Still Work

~~~bash
(
  unset region
  printf 'Unset: <%s>\n' "${region:-default}"
  region=''
  printf 'Empty: <%s>\n' "${region:-default}"
  region='north zone'
  printf 'Set: <%s>\n' "${region:-default}"
)
~~~

Results: <code>default</code>, <code>default</code>, and <code>north zone</code>. The <code>:-</code> operator uses the fallback when the variable is unset **or** empty; wrapping the expansion in double quotes does not alter that condition.

Other forms:

| Double-Quoted Expression | Meaning |
| --- | --- |
| <code>"${v-default}"</code> | Fallback when unset; empty string remains a valid value |
| <code>"${v:-default}"</code> | Fallback when unset or empty |
| <code>"${v:=default}"</code> | Assigns fallback when unset or empty |
| <code>"${v:?message}"</code> | Errors when unset or empty |
| <code>"${#v}"</code> | Gets value length per Bash rules |
| <code>"${v%.*}"</code> | Removes shortest suffix matching pattern <code>.*</code> |

**Important limit:** double quotes around <code>${v%.*}</code> protect the **result** from word splitting and globbing, yet do not turn the <code>%.*</code> syntax inside parameter expansion into literal text. Pattern operators inside parameter expansion still follow their own rules.

### 6.4. Empty Strings and Unset Variables

~~~bash
(
  empty=''
  set -- "$empty"
  printf 'Co quote: argc=%s\n' "$#"

  set -- $empty
  printf 'Bo quote: argc=%s\n' "$#"
)
~~~

Here, <code>"$empty"</code> produces **one empty argument**, whereas unquoted <code>$empty</code> produces **zero arguments**. That can completely change command meaning or the number of arguments a script receives.

Double quotes do not suppress <code>nounset</code> errors when <code>set -u</code> is enabled:

~~~bash
(
  set -u
  printf 'Gia tri co du phong: <%s>\n' "${optional-}"
)
~~~

<code>${optional-}</code> handles variables that may be undeclared. Writing <code>"$optional"</code> while unset still triggers an error under <code>set -u</code>, despite double quotes.

## 7. Command Substitution: Still Executes Inside Double Quotes

**Command substitution** <code>$( ... )</code> runs a command and uses its stdout to produce a value. Outer double quotes **do not stop the inner command from running**.

~~~bash
printf '<%s>\n' "$(printf 'hello world')"
printf '<%s>\n' '$(printf hello world)'
~~~

The first line prints <code>hello world</code>; the second prints literal <code>$(printf hello world)</code>.

### 7.1. Double Quotes Keep the Result as One Argument

~~~bash
value=$(printf 'one two')
printf 'Khong quote: <%s>\n' $value
printf 'Co quote: <%s>\n' "$value"
printf 'Quote ngay substitution: <%s>\n' "$(printf 'one two')"
~~~

The first call can produce two arguments, <code>one</code> and <code>two</code>; the next two keep <code>one two</code> as one argument.

**Wrapping the substitution in double quotes** does not change the inner command itself—it changes how Bash handles stdout data after the substitution finishes.

### 7.2. Trailing Newlines on stdout Are Still Stripped

~~~bash
result="$(printf 'alpha\nbeta\n\n')"
printf 'Ket qua nam trong 1 doi so: <%s>\n' "$result"
~~~

Bash removes **all trailing newlines from stdout** in command substitution, even when inside double quotes. Internal newlines remain; here, the value contains <code>alpha</code>, newline, and <code>beta</code>.

If you need to preserve every exact byte of output, command substitution is not a direct fit because it strips trailing newlines. Use files, pipes, or a data-reading mechanism suited to the task.

### 7.3. Outer Double Quotes Do Not Protect Inner Commands

~~~bash
value='one two'
result="$(printf '<%s>\n' $value)"
printf '%s\n' "$result"
~~~

Inside the inner <code>printf</code> command, <code>$value</code> is unquoted and can split into two arguments. Double quotes around the **outer** <code>$( ... )</code> protect only the **result returned to the outer shell**. They do not fix quoting mistakes inside the inner command syntax.

Explicitly preserving a single argument:

~~~bash
value='one two'
result="$(printf '<%s>\n' "$value")"
printf '%s\n' "$result"
~~~

Now both inner and outer layers have clear argument boundaries.

### 7.4. Double Quotes Do Not Turn Failure into Success

~~~bash
if result="$(false)"; then
  printf 'Thanh cong: %s\n' "$result"
else
  status=$?
  printf 'Substitution that bai: %s\n' "$status" >&2
fi
~~~

<code>false</code> fails; in a standalone assignment containing command substitution as shown above, the status can be checked at the assignment level. If you wrap the substitution inside another command such as <code>printf '%s\n' "$(false)"</code>, the resulting exit status is normally **printf's status**, masking the inner failure.

Double quotes enforce data boundaries; they do not check exit codes, stderr, or program correctness.

## 8. Arithmetic Expansion: Still Evaluates Expressions

Bash syntax <code>$(( ... ))</code> performs **arithmetic expansion**. Double quotes do not suppress evaluation:

~~~bash
count=7
printf '<%s>\n' "$((count + 3))"
printf '<%s>\n' '$((count + 3))'
~~~

The first line prints <code>10</code>; the second prints literal <code>$((count + 3))</code>.

An automation example:

~~~bash
total=23
batch_size=5
batches="$(( (total + batch_size - 1) / batch_size ))"
printf 'So batch: %s\n' "$batches"
~~~

This evaluates to 5 when <code>total</code> and <code>batch_size</code> are positive integers and <code>batch_size</code> is nonzero.

Keep two questions distinct:

- **Does Bash run arithmetic expansion?** Yes, even inside double quotes.
- **Does the result undergo word splitting/pathname expansion afterward?** Double quotes protect the result per quoted-word rules.

Double quotes also cannot make an invalid expression valid. Bash arithmetic handles integers primarily and can error on invalid expressions or division by 0. Unvalidated input must never be treated as safe arithmetic code merely because it is quoted.

## 9. Process Substitution: Requires Unquoted Syntax

On platforms where Bash supports FIFOs or <code>/dev/fd</code>, process substitution has the form <code>&lt;(list)</code> or <code>&gt;(list)</code>. It creates a special pathname for another program to read or write data.

Example comparing two streams without manually creating temporary files:

~~~bash
diff <(printf 'alpha\n') <(printf 'beta\n')
~~~

<code>diff</code> receives two stream pathnames. This differs from command substitution: <code>$(...)</code> substitutes stdout text, whereas <code>&lt;(...)</code> provides a pathname representing the stream.

Contrast with:

~~~bash
printf '<%s>\n' "<(printf alpha)"
printf '<%s>\n' '>(cat)'
~~~

When the entire process substitution syntax is inside quotes as above, Bash preserves literal text; it **does not create process substitution**. In the unquoted example, Bash must recognize unquoted <code>&lt;(</code> or <code>&gt;(</code> in a syntactic position eligible for process substitution.

Note: process substitution is not supported on every OS or every <code>sh</code> implementation. It can also spawn concurrent work; the main command's exit code does not automatically prove the process inside process substitution succeeded. Double quotes do not resolve those constraints.

## 10. Word Splitting: Double Quotes Normally Suppress Splitting

In Bash, unquoted results of **parameter expansion**, **command substitution**, and **arithmetic expansion** can be split into words using <code>IFS</code> (*Internal Field Separator*). Double quotes normally suppress this stage.

~~~bash
(
  text='alpha beta'
  printf 'Khong quote: <%s>\n' $text
  printf 'Co quote: <%s>\n' "$text"
)
~~~

Under default IFS, the first command prints two values; the second prints one value.

### 10.1. Changing IFS Does Not Override Double Quotes

~~~bash
(
  IFS=:
  text='red:green:blue'
  printf 'Unquoted: <%s>\n' $text
  printf 'Quoted: <%s>\n' "$text"
)
~~~

In the subshell above, the unquoted side splits on <code>:</code>, whereas the quoted side remains one argument <code>red:green:blue</code>.

IFS is not a CSV or JSON parser; those formats have their own quoting, escaping, and empty-field rules. Use an appropriate parser for structured data.

### 10.2. Why Say "Normally Suppress" Instead of "Always Produces One Word"?

Because <code>"$@"</code> and <code>"${array[@]}"</code> are special exceptions: inside double quotes, they still produce **multiple words**, yet each word corresponds to an existing value—**not due to IFS word splitting**.

That distinction is critical when writing wrapper scripts or passing paths and empty parameters to other programs.

## 11. Pathname Expansion: Double Quotes Disable Globbing on Quoted Parts

Patterns such as <code>*.log</code>, <code>?</code>, and <code>[ab]</code> can normally be expanded by Bash into matching filenames. Inside double quotes, those characters remain literal:

~~~bash
printf 'Khong quote: <%s>\n' *.log
printf 'Co quote: <%s>\n' "*.log"
~~~

The first line can list <code>.log</code> files in the current directory; the second always passes one literal argument <code>*.log</code>.

Likewise, if a variable holds wildcards:

~~~bash
pattern='*.log'
printf 'Mo rong pattern: <%s>\n' $pattern
printf 'Giu literal pattern: <%s>\n' "$pattern"
~~~

When unquoted, parameter expansion output can undergo word splitting and then pathname expansion. With <code>"$pattern"</code>, Bash preserves the exact string <code>*.log</code>.

### 11.1. Double Quotes Protect Only the Quoted Part if Unquoted Characters Remain

~~~bash
prefix='report'
printf '<%s>\n' "$prefix"*.log
printf '<%s>\n' "$prefix*.log"
~~~

On the first line, **the asterisk is outside quotes**, so Bash can still glob filenames starting with <code>report</code> and ending in <code>.log</code>. The second line puts the asterisk inside quotes, keeping it a literal character.

The first line might match no files; under default Bash settings, unmatched patterns are retained verbatim. Options such as <code>nullglob</code> and <code>failglob</code> change that behavior.

### 11.2. When Should You Intentionally Preserve a Pattern?

When a program **handles wildcards or patterns itself**, pass a literal pattern instead of letting Bash expand it:

~~~bash
find . -type f -name '*.log'
~~~

Here <code>find</code> must receive <code>*.log</code> to test visited files itself. Quoting prevents Bash from expanding the pattern in the working directory before <code>find</code> starts.

When you intentionally want **Bash** to select current files, write:

~~~bash
for file in ./*.log; do
  [[ -e "$file" ]] || continue
  printf 'File: %s\n' "$file"
done
~~~

<code>./*.log</code> stays unquoted to glob, while <code>"$file"</code> is quoted when passing each filename to <code>printf</code>. Those are two different purposes within the same script.

## 12. The Biggest Exceptions: `"$@"` and Bash Arrays

### 12.1. `"$@"` Preserves Each Positional Parameter

Invoke a child Bash with three arguments, including an empty string:

~~~bash
bash -c '
  printf "argc=%s\n" "$#"
  printf "arg=<%s>\n" "$@"
' _ 'Lan Anh' '' 'file*.txt'
~~~

Output:

~~~text
argc=3
arg=<Lan Anh>
arg=<>
arg=<file*.txt>
~~~

Even though <code>"$@"</code> is inside double quotes, it produces **three arguments** because Bash preserves each positional parameter individually. None of those values are split on spaces or globbed into filenames.

This behavior is essential for scripts forwarding arguments:

~~~bash
#!/usr/bin/env bash
bash ./worker.sh "$@"
~~~

If you remove quotes around <code>$@</code>, arguments with spaces or wildcard characters can be mangled. When <code>"$@"</code> is expanded with zero parameters, it produces **zero words**, matching an empty argument list.

### 12.2. `"$*"` Joins into One Word Instead

In Bash, <code>"$*"</code> joins all parameters into **one word** using the first character of <code>IFS</code> as the delimiter per Bash rules.

~~~bash
bash -c '
  printf "argc=%s\n" "$#"
  printf "Gia tri ghep: <%s>\n" "$*"
' _ 'Lan Anh' 'Bao cao'
~~~

Under default IFS, the joined string is <code>Lan Anh Bao cao</code>. From that string, you **cannot reliably reconstruct** the original boundary between the two arguments.

| Written in Bash | Typical Meaning |
| --- | --- |
| <code>"$@"</code> | Each positional parameter becomes its own word |
| <code>"$*"</code> | All parameters joined into one word |
| Unquoted <code>$@</code> | Can undergo word splitting and globbing |
| <code>"${array[@]}"</code> | Each array element becomes its own word |
| <code>"${array[*]}"</code> | Joins array elements into one word using IFS |

### 12.3. Bash Arrays with Empty Elements and Asterisks

~~~bash
args=('mot hai' '' 'ba*bon')
printf 'So phan tu: %s\n' "${#args[@]}"
printf 'Phan tu: <%s>\n' "${args[@]}"
~~~

The array has three elements. The quoted form <code>"${args[@]}"</code> preserves every element, including the empty string and the literal asterisk.

If you write:

~~~bash
printf 'Mo rong khong quote: <%s>\n' ${args[@]}
~~~

Bash can perform word splitting and pathname expansion on the unquoted values, risking dropping empty elements or changing word count. For an external program's argv, choose the quoted form when preserving the array.

### 12.4. Attaching Prefixes/Suffixes to `"$@"`

An advanced edge case is placing text before or after the expansion:

~~~bash
set -- 'a b' 'c d'
printf '<%s>\n' "prefix$@suffix"
~~~

In Bash, with multiple positional parameters, the prefix attaches to the first word and the suffix attaches to the last word; intermediate parameters keep separate boundaries. Because this is error-prone, when you need a prefix/suffix **on every element**, write an explicit loop:

~~~bash
for item in "$@"; do
  printf '<%s>\n' "prefix${item}suffix"
done
~~~

Never treat <code>"$@"</code> as a single string for arbitrary concatenation when the command contract expects intact argv structure.

## 13. Backslashes Inside Double Quotes Have Limited Scope

Besides permitting certain expansions, Bash has **special escaping rules** inside double quotes. The backslash <code>\</code> can escape specific characters such as:

- Dollar sign <code>$</code>.
- Double quote <code>"</code>.
- Backslash <code>\</code>.
- Backtick.
- An actual newline immediately following the backslash (line continuation).

Example:

~~~bash
printf '<%s>\n' "\$HOME"
printf '<%s>\n' "She said: \"Hello\""
printf '<%s>\n' "\\"
~~~

The outputs are literal <code>$HOME</code>, <code>She said: "Hello"</code>, and one backslash, respectively.

**Limit to remember:** <code>\</code> inside Bash double quotes **is not a general-purpose escape character**. For instance:

~~~bash
printf '<%s>\n' "\n"
~~~

This passes the two-character string *backslash* and <code>n</code> to <code>%s</code>; it does not become a newline. To make Bash insert a newline in a string, use ANSI-C quoting <code>$'\n'</code> in an eligible position, or escape sequences in **`printf`'s format string** when appropriate.

### 13.1. Do Not Confuse Shell Syntax Escaping with Data Escaping in Other Formats

For example, JSON requires JSON escaping rules, regex requires regex escaping, and Windows paths use <code>\</code> as literal data. Putting a string inside Bash double quotes only ensures the shell passes argv properly; it does not produce valid JSON or valid regex.

For instance, to build JSON containing user values, use a proper JSON serializer instead of manually concatenating quotes:

~~~bash
name='Lan "QA"'
jq -n --arg name "$name" '{name: $name}'
~~~

Here <code>"$name"</code> preserves one argument for <code>jq</code>, and <code>jq</code> handles JSON escaping properly. This example requires <code>jq</code> to be installed.

### 13.2. Exclamation Marks in Interactive Bash

If command history (*history expansion*) is enabled in an interactive Bash session, <code>!</code> can still have special meaning **even inside double quotes**. In non-interactive Bash scripts, history expansion is normally disabled by default; POSIX mode also has specific rules for `!`.

When you need literal text containing <code>!</code> in an interactive session, single quotes are the clear choice:

~~~bash
printf '%s\n' 'Hello!'
~~~

Do not rely on double quotes always protecting exclamation marks across every interactive Bash configuration.

## 14. How Do Double Quotes Affect Quote Characters Produced by Expansion?

Quote removal strips only **quote characters that acted as syntax in the input**. If a variable contains quote marks, those characters are **data** and are not treated as protective quoting syntax:

~~~bash
value='"Lan Anh"'
printf 'Du lieu: <%s>\n' "$value"
~~~

Output:

~~~text
Du lieu: <"Lan Anh">
~~~

The double quotes at the start and end of the **value** remain in the output. Obtaining quotes from a variable does not send Bash back to parsing to reinterpret them as quoting syntax.

The same holds for operator-like characters:

~~~bash
input='abc; $(printf NOT_RUN)'
printf '<%s>\n' "$input"
~~~

The output is purely literal data; <code>$(printf NOT_RUN)</code> inside the variable value **does not execute**.

Risk arises only if you actively call <code>eval</code>, build a code string and pass it to <code>bash -c</code>, or hand data to another interpreter without using proper parameter interfaces. The safest and most testable approach is passing data as argv or structured stdin.

## 15. Special Contexts: Mechanical Rules Do Not Apply Everywhere

### 15.1. Variable Assignments Do Not Perform Ordinary Word Splitting/Globbing

~~~bash
source_name='Lan Anh'
copy=$source_name
printf '<%s>\n' "$copy"
~~~

In a simple variable assignment <code>copy=$source_name</code>, Bash applies special rules and skips ordinary word splitting and filename expansion. Thus the value stays <code>Lan Anh</code> even without writing <code>copy="$source_name"</code>.

Still, writing <code>copy="$source_name"</code> expresses intent clearly and prevents bugs if snippets are moved into command contexts. Never infer that every word containing <code>=</code> is treated as a Bash variable assignment.

### 15.2. `[[ ... ]]` Conditionals and Right-Hand-Side Patterns

Inside <code>[[ ... ]]</code>, Bash skips ordinary word splitting and pathname expansion on operands, so left-hand variables generally do not require quotes solely to avoid splitting:

~~~bash
file='report 2026.log'
if [[ $file == *.log ]]; then
  printf 'Co duoi .log\n'
fi
~~~

However, quotes **change pattern semantics** on the right-hand side:

~~~bash
file='report.log'
pattern='*.log'

[[ $file == $pattern ]] && printf 'Match theo pattern\n'
[[ $file == "$pattern" ]] && printf 'Match chuoi literal\n'
~~~

In the first comparison, the right-hand side acts as a glob pattern; in the second, the quoted side is matched literally. The two expressions can yield opposite outcomes.

Similarly, the regex operator <code>=~</code> has its own rules: quoting part of a pattern can make that part match literally rather than as regex. Do not mechanically double-quote patterns when your goal is **intentional pattern matching**.

### 15.3. Redirections and Filenames

~~~bash
output='./ket qua/bao cao.txt'
printf 'Done\n' > "$output"
~~~

<code>></code> stays outside quotes because it is the redirection operator; <code>"$output"</code> is the path value. Double quotes eliminate ambiguity when paths have spaces or glob characters; they neither create missing directories nor grant write permissions.

Bash redirections apply special expansion rules to the word following the operator; in some cases, if the result fails to resolve to a single suitable filename, Bash raises an *ambiguous redirect* error. Quoting variable paths is the clear way to prevent unnecessary failures.

### 15.4. Filenames Starting with a Hyphen Still Need Separate Handling

~~~bash
file='-report.txt'
cat -- "$file"
~~~

Double quotes keep <code>-report.txt</code> as one argument, yet **do not stop** <code>cat</code> from interpreting a leading <code>-</code> as an option flag. <code>--</code> (when supported by the utility) marks the end of options; that is a feature of the **target program**, not an effect of double quotes.

## 16. Brief Comparison with PowerShell

In PowerShell, double quotes can likewise interpolate variables and subexpressions, while single quotes keep strings literal. However, PowerShell uses **different expansion and argument-passing rules from Bash**; never apply Bash's stage table to PowerShell.

~~~powershell
$name = 'Lan Anh'
Write-Output 'Xin chao $name'
Write-Output "Xin chao $name"
Write-Output "Hom nay: $(Get-Date -Format yyyy-MM-dd)"
~~~

- Single quotes keep literal <code>$name</code>.
- Double quotes interpolate <code>$name</code>'s value.
- <code>$(...)</code> inside a PowerShell expandable string evaluates an expression/command per PowerShell rules.

Key differences:

| Aspect | Bash | PowerShell |
| --- | --- | --- |
| Do double quotes expand variables? | Yes | Yes |
| Variable with spaces left unquoted | Can undergo IFS word splitting | Does not split strings via Bash's mechanism |
| Primary escape character in double quotes | Backslash <code>\</code> for specific characters | Backtick |
| Arrays and argv | <code>"$@"</code>, <code>"${array[@]}"</code> | Argument arrays and splatting |
| Path wildcards | Bash globbing can expand before command launch | Cmdlets can process wildcards via <code>-Path</code>; use <code>-LiteralPath</code> where supported |
| Brace expansion <code>{a,b}</code> | Supported in Bash when unquoted | No matching syntax/model |

PowerShell literal path example:

~~~powershell
$file = './data[backup].txt'
Get-Content -LiteralPath $file
~~~

Here <code>-LiteralPath</code> matters because cmdlets can evaluate wildcards under <code>-Path</code> semantics. Single vs. double quoting the string **does not itself control** whether the cmdlet interprets patterns.

## 17. Practice by Expansion Type

### Exercise 1. Test Brace and Tilde Expansion

In Bash, predict and run:

~~~bash
printf '<%s>\n' {A,B}
printf '<%s>\n' "{A,B}"
printf '<%s>\n' ~
printf '<%s>\n' "~"
~~~

**Expected:** the first pair produces two strings <code>A</code>/<code>B</code> and then one string <code>{A,B}</code>; the second pair prints the user's HOME and then literal <code>~</code>.

### Exercise 2. Test Parameter Expansion and Empty Strings

~~~bash
(
  value='a b'
  printf 'Khong quote: <%s>\n' $value
  printf 'Co quote: <%s>\n' "$value"

  value=''
  set -- "$value"
  printf 'Co quote va empty: argc=%s\n' "$#"
  set -- $value
  printf 'Khong quote va empty: argc=%s\n' "$#"
)
~~~

**Expected:** a value with spaces produces two words unquoted and one word quoted; an empty string produces one argument quoted and zero arguments unquoted.

### Exercise 3. Verify Command Substitution Still Executes

~~~bash
printf '<%s>\n' "$(printf 'one two')"
printf '<%s>\n' '$(printf one two)'
~~~

**Expected:** the first line outputs <code>one two</code>; the second outputs literal <code>$(printf one two)</code>. Explain why the inner substitution still runs even though its result is quoted.

### Exercise 4. Test Arithmetic and Process Substitution

~~~bash
printf '<%s>\n' "$((2 + 3))"
printf '<%s>\n' '$((2 + 3))'
printf '<%s>\n' "<(printf A)"
~~~

**Expected:** <code>5</code>, literal <code>$((2 + 3))</code>, and literal <code>&lt;(printf A)</code>, respectively. If supported on your OS, test actual Bash syntax <code>cat &lt;(printf A)</code> in a terminal and compare with the quoted case.

### Exercise 5. Test Partial Globbing

Create two files in an **isolated practice directory**:

~~~bash
touch report-a.log report-b.log
prefix='report'
printf 'Glob: <%s>\n' "$prefix"*.log
printf 'Literal: <%s>\n' "$prefix*.log"
~~~

**Expected:** the pattern with an unquoted asterisk matches the newly created files; the asterisk inside quotes stays literal. Clean up practice files when finished.

### Exercise 6. Test `"$@"` with an Empty String

~~~bash
bash -c '
  printf "argc=%s\n" "$#"
  printf "arg=<%s>\n" "$@"
' _ 'a b' '' 'c*d'
~~~

**Expected:** three arguments, the empty value preserved, and the asterisk kept literal. Compare with <code>"$*"</code> to observe the difference between **preserving an argument array** and **joining into one string**.

### Exercise 7. Distinguish Patterns in `[[ ... ]]`

~~~bash
name='report.log'
pattern='*.log'

if [[ $name == $pattern ]]; then
  printf 'Pattern match\n'
fi

if [[ $name == "$pattern" ]]; then
  printf 'Literal match\n'
else
  printf 'Khong giong chuoi literal\n'
fi
~~~

**Expected:** pattern match succeeds, literal match fails. This illustrates how quotes can **alter pattern syntax semantics** rather than merely protecting spaces.

### Exercise 8. Write an Argument-Safe Wrapper Script

Write a Bash script that accepts an argument list and forwards it intact to a child script:

~~~bash
#!/usr/bin/env bash
set -u

if bash ./worker.sh "$@"; then
  printf 'Worker thanh cong\n'
else
  status=$?
  printf 'Worker that bai: exit=%s\n' "$status" >&2
  exit "$status"
fi
~~~

**Verification task:** pass a filename with spaces, a literal asterisk, and an empty argument. Inside <code>worker.sh</code>, print <code>"$#"</code> and each element of <code>"$@"</code> to verify argv boundaries. Verify the caller's exit code when the worker succeeds or fails.

## 18. Checklist When Using Double Quotes in Bash

1. **Passing data or intentionally writing a pattern?** Quote data values; leave pattern characters unquoted at the exact spots Bash/glob should interpret.
2. **Which expansion is being used?** Quoted braces and tildes are usually suppressed, while parameter/command/arithmetic expansions still run.
3. **Is there a subcommand inside <code>$(...)</code>?** Check quoting **inside** the command substitution in addition to quoting the outer layer.
4. **Must trailing stdout newlines be preserved?** Command substitution always strips trailing newlines, even inside double quotes.
5. **Could variables be empty or unset?** Use <code>"${name-}"</code> or appropriate checks when <code>set -u</code> is enabled.
6. **Passing a list or one string?** Use <code>"$@"</code> and <code>"${array[@]}"</code> for multiple arguments; use <code>"$*"</code> only when intentionally joining into one word.
7. **Is the asterisk inside or outside quotes?** Only the unprotected part participates in pathname expansion.
8. **Comparing patterns inside <code>[[ ... ]]</code>?** Quoting the right-hand side can turn a pattern into a literal string.
9. **Does the path have special characters or start with a hyphen?** Quote the value and pass <code>--</code> when supported by the program.
10. **Concatenating strings to re-parse as shell code?** Avoid <code>eval</code> and unnecessary re-parsing; pass argv or stdin cleanly.
11. **Verified the execution environment?** Interactive Bash, scripts, CI runners, and PowerShell differ in syntax and settings.
12. **Checked exit codes, stderr, and outputs?** Proper quoting alone does not guarantee program execution succeeded.

---

**Key takeaway:** Double quotes in Bash **do not mean "no expansion."** They primarily protect word boundaries by disabling word splitting and pathname expansion on the quoted portion, while blocking brace and tilde expansion on quoted syntax characters. Parameter, command, and arithmetic expansions still execute; <code>"$@"</code> and <code>"${array[@]}"</code> still preserve each element as a separate argument. To write reliable automation, know whether you need a **literal value**, an **expanded value**, or a **syntactic pattern**, and choose quoting per context.
