# Variable Expansion in Command Blocks and Delayed Expansion

## 1. The Symptom: Incrementing a Variable in a Loop Yet `echo` Prints the Old Number

Suppose you write a file <code>counter.bat</code>:

~~~bat
@echo off
setlocal
set "count=0"

for /L %%I in (1,1,3) do (
    set /a count+=1 >nul
    echo Pass %%I: %count%
)

echo Final: %count%
endlocal
~~~

You might be surprised to get this output:

~~~text
Pass 1: 0
Pass 2: 0
Pass 3: 0
Final: 3
~~~

The <code>count</code> variable **actually incremented**. However, when CMD processes a **parenthesized command block** such as the body of <code>for (...)</code>, many <code>%name%</code> expansions already occurred during **the parsing phase**, before any statement inside the block ran. Therefore all three <code>echo</code> statements use the pre-substituted value <code>0</code>, even though <code>set /a</code> keeps updating the variable.

The standard solution in batch is **delayed environment variable expansion**:

~~~bat
@echo off
setlocal EnableDelayedExpansion
set "count=0"

for /L %%I in (1,1,3) do (
    set /a count+=1 >nul
    echo Pass %%I: !count!
)

echo Final: !count!
endlocal
~~~

The output is normally:

~~~text
Pass 1: 1
Pass 2: 2
Pass 3: 3
Final: 3
~~~

The key difference: <code>%count%</code> is typically replaced **early when CMD parses the block**, whereas <code>!count!</code> is evaluated **later when the corresponding command executes** if delayed expansion is enabled.

This is the lesson **"Variable Expansion in Command Blocks and Delayed Expansion"**, in the **CMD and Batch** chapter of module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. The module equips you to master the command-line environment via shells, paths, quoting, environment variables, stdin/stdout/stderr, pipelines, and exit codes; practice scripting, process control, `PATH` configuration, and distinguishing Bash from PowerShell for safe, testable automation. This lesson focuses on **the reading and variable-substitution rules of the CMD interpreter**, without confusing them with Bash or PowerShell runtimes.

**After completing this lesson, you will be able to:**

1. Explain why <code>%VAR%</code> inside a <code>( ... )</code> block can print an old value.
2. Use <code>setlocal EnableDelayedExpansion</code> and <code>!VAR!</code> in the right places.
3. Distinguish environment variables, loop variables <code>%%I</code>, and dynamic values like <code>%ERRORLEVEL%</code>.
4. Write batches using <code>for</code>, <code>for /L</code>, <code>for /F</code>, <code>if</code>, and nested blocks without mistaking expansion timing.
5. Recognize side effects when data contains exclamation marks <code>!</code>, percent signs <code>%</code>, carets <code>^</code>, or CMD control characters.
6. Distinguish <code>setlocal/endlocal</code> from passing variables to child processes, and avoid mixing batch variables with PowerShell scopes.
7. Diagnose differences between running in interactive CMD and inside <code>.bat</code>/<code>.cmd</code> files through experiments that do not alter machine configuration.
8. Design clean batch code and reduce reliance on multi-pass expansion tricks.

## 2. Three Name Forms That Look Similar Yet Follow Different Mechanisms

In CMD, several syntaxes are easily mistaken as synonymous:

| Syntax | Example | Where commonly seen | Practical meaning |
| --- | --- | --- | --- |
| <code>%NAME%</code> | <code>%PATH%</code>, <code>%count%</code> | Interactive CMD and batch | Environment variable expansion via percent expansion; can be substituted early when reading a block |
| <code>!NAME!</code> | <code>!count!</code> | When delayed expansion is on | Environment variable expansion at a later execution phase |
| <code>%%I</code> | <code>for %%I in (...)</code> | **Batch files** | FOR parameter/loop variable; **not** environment variable <code>%I%</code> |
| <code>%I</code> | <code>for %I in (...) do ...</code> | Typed directly in interactive CMD | FOR variable in interactive command mode |
| <code>%1</code>, <code>%2</code>, <code>%*</code> | Batch input arguments | Batch files or batch calls | Batch parameters, distinct from environment variables |
| <code>%~dp0</code> | Directory containing current script | Batch files | Modifier transformation on batch parameter <code>%0</code> |
| <code>!VAR:old=new!</code> | <code>!text: =_!</code> | Delayed expansion | String replacement within the value upon expansion |

**Note:** these represent different parser rule sets. <code>%%I</code> in <code>FOR</code> can change on each iteration, while <code>%count%</code> in the same block retains the value expanded when CMD read the block. Do not assume everything containing <code>%</code> is processed at the same time.

### 2.1. Defining and Reading Environment Variables in CMD

~~~cmd
set "name=Lan"
echo %name%
set "name=Mai"
echo %name%
~~~

When typing those lines **as separate statements at the prompt**, CMD normally parses and runs each line individually; hence the two <code>echo</code> commands see <code>Lan</code> and <code>Mai</code> respectively.

If you group the commands into **a parenthesized block**:

~~~bat
@echo off
setlocal
set "name=Lan"

(
    echo Before change: %name%
    set "name=Mai"
    echo After change: %name%
)

echo Outside block: %name%
endlocal
~~~

the output is normally:

~~~text
Before change: Lan
After change: Lan
Outside block: Mai
~~~

It is not that the variable failed to change; **the text <code>Lan</code> was already substituted into both echo statements when the block was parsed**.

### 2.2. Using the Double-Quoted Pattern with `set`

Prefer writing:

~~~cmd
set "PROJECT_MODE=debug"
~~~

instead of:

~~~cmd
set PROJECT_MODE=debug
~~~

The <code>set "NAME=value"</code> pattern avoids including **accidental trailing spaces at the end of the line** in the value, and cleanly encloses assignments containing spaces or special characters.

However, quotes are not a universal decoder for arbitrary data. If values come from files/users and contain <code>"</code>, <code>%</code>, <code>!</code>, <code>^</code>, or CMD metacharacters, you must account for the appropriate **expansion and parsing stages**. Never interpolate untrusted data into a command line assuming quotes alone eliminate all risks.

## 3. When Does CMD Read a Command Block?

A **compound command** enclosed in parentheses can span multiple lines; CMD must identify the block structure before executing the statements inside.

~~~bat
(
    set "x=first"
    echo Value=%x%
)
~~~

If <code>x=old</code> before entering the block, <code>%x%</code> in the echo statement may already become <code>old</code> **before** <code>set "x=first"</code> runs.

Learning model:

~~~mermaid
flowchart TD
    A["CMD receives statement or (...) block"] --> B["Syntax parsing / percent expansion"]
    B --> C["%x% is replaced with value at parse time"]
    C --> D["Begin executing commands inside block"]
    D --> E["set x=new updates environment"]
    E --> F["echo already holds the pre-substituted value"]
    F --> G["Exit block: next command can read the new x"]
~~~

**Model limitation:** The CMD parser has multiple dedicated passes for quotes, carets, redirection, FOR variables, CALL, pipes, and delayed expansion. You cannot generalize every CMD line into strictly **one** parse step and strictly **one** execute step. The rule above is a useful mental model for common <code>IF/FOR</code> blocks; complex cases require specific verification.

### 3.1. Parentheses That Commonly Produce This Effect

- <code>IF (...) ELSE (...)</code> bodies.
- <code>FOR %%I IN (...) DO (...)</code> bodies.
- A command group <code>( ... )</code> for redirection or grouping.
- Nested <code>IF</code> and <code>FOR</code> blocks when CMD must parse a multi-line compound statement.

### 3.2. Why Does `echo` After the Block Usually See the New Value?

~~~bat
@echo off
setlocal
set "flag=old"

(
    set "flag=new"
    echo Inside block: %flag%
)

echo After block: %flag%
endlocal
~~~

CMD reads the block once, replacing <code>%flag%</code> inside the block with the value existing before the block. The <code>echo</code> command **after the closing parenthesis** is read as the next command unit and therefore normally sees the new value. This is not variable immutability; it is **different parse timing**.

### 3.3. A Multi-Statement Block Still Belongs to One Parse Pass

~~~bat
@echo off
setlocal
set "status=before"

if "a"=="a" (
    set "status=inside"
    echo IF branch: %status%
) else (
    echo ELSE branch: %status%
)

echo Later: %status%
endlocal
~~~

Output is normally <code>IF branch: before</code> and <code>Later: inside</code>. The ELSE branch is not executed, yet it is **part of the statement structure** CMD reads to parse the block. Do not rely on setting a variable in a branch and immediately using percent expansion inside that same block to read the new value.

## 4. Delayed Expansion: Asking CMD to Defer Reading Values

**Delayed expansion** allows using <code>!NAME!</code> to expand variables at a later stage, when each relevant command executes. It commonly solves loop-counter bugs or variables modified inside one branch of a compound command.

Enable inside a **batch file**:

~~~bat
@echo off
setlocal EnableDelayedExpansion

set "mode=before"

(
    echo Before: !mode!
    set "mode=after"
    echo After: !mode!
)

echo End: !mode!
endlocal
~~~

Output:

~~~text
Before: before
After: after
End: after
~~~

### 4.1. `setlocal EnableDelayedExpansion` Both Enables the Mode and Scopes the Environment

- <code>setlocal</code> creates a **save/restore scope for the environment and certain CMD states** in a batch.
- <code>EnableDelayedExpansion</code> turns on evaluation of <code>!NAME!</code> at execution time.
- <code>endlocal</code> restores the saved environment and state per <code>setlocal</code> rules.
- In a batch file, if <code>endlocal</code> is not called manually, local changes are also restored when the batch exits per CMD mechanisms.

This is **CMD's environment scope model**, not lexical scoping like a PowerShell function. Child processes spawned while the local scope is active can inherit the current environment, yet their changes never propagate back to the parent CMD.

### 4.2. A Complete, Easy-to-Observe Batch File

~~~bat
@echo off
setlocal EnableExtensions EnableDelayedExpansion

set "counter=0"
for /L %%I in (1,1,4) do (
    set /a counter+=1 >nul
    echo Item=%%I Count=!counter!
)

echo Total=!counter!
endlocal
~~~

Normally prints four lines for <code>Item=1..4</code>, with <code>Count</code> increasing accordingly. <code>EnableExtensions</code> requests command extensions for commands/options depending on them; exact support still depends on CMD/runtime.

### 4.3. Without Delayed Expansion Enabled, What Happens to Exclamation Marks?

If delayed expansion is **disabled**, the string <code>!name!</code> can remain literal text rather than a variable:

~~~bat
@echo off
setlocal DisableDelayedExpansion
set "animal=cat"
echo !animal!
endlocal
~~~

This command normally prints <code>!animal!</code>. When delayed expansion is enabled and <code>animal</code> exists, this syntax prints <code>cat</code>.

Consequently, when reading someone else's batch file, you cannot assume <code>!variable!</code> is always an active expansion; you must verify **the delayed expansion state at execution time**.

### 4.4. CMD Can Enable the Mode at Launch

Some environments/invocations can enable delayed expansion via <code>cmd /V:ON</code> (or matching CMD configuration):

~~~cmd
cmd.exe /V:ON /C "set MY_MODE=ready & echo !MY_MODE!"
~~~

This syntax can be handy for interactive testing, yet **quoting rules and parse passes** of a <code>/C</code> invocation can alter results, especially when called from another shell like PowerShell. For project-managed batch files, placing <code>setlocal EnableDelayedExpansion</code> **directly inside the file** is usually clearer and more reproducible than relying on the parent CMD's configuration.

## 5. Inside the Same Block: Direct Comparison of `%VAR%` vs. `!VAR!`

~~~bat
@echo off
setlocal EnableDelayedExpansion
set "phase=one"

(
    echo 1. Percent before update: %phase%
    echo 2. Delayed before update: !phase!
    set "phase=two"
    echo 3. Percent after update: %phase%
    echo 4. Delayed after update: !phase!
)

echo 5. Percent outside block: %phase%
endlocal
~~~

Expected:

~~~text
1. Percent before update: one
2. Delayed before update: one
3. Percent after update: one
4. Delayed after update: two
5. Percent outside block: two
~~~

The key point is not that percent **always** reads an old variable: on line 5 it reads correctly. The issue is **the value at the moment CMD reads/parses each statement unit**.

### 5.1. Do Not Mechanically Replace Every `%` with `!`

This is a common incorrect fix:

~~~bat
for /L %%I in (1,1,3) do (
    echo %%I
)
~~~

<code>%%I</code> is a **FOR variable** in batch, not <code>%I%</code>. Never change it to <code>!I!</code> just because you want delayed expansion: <code>!I!</code> refers to an **environment variable named I**, usually unrelated to the FOR parameter.

Similarly, <code>%1</code> and <code>%~dp0</code> are batch parameters and modifiers, not environment variables that can be replaced with <code>!1!</code> or <code>!~dp0!</code> with the same semantics.

### 5.2. When Is Delayed Expansion Needed?

- An environment variable is **reassigned inside the same block** and you need to read the new value.
- A counter is updated on each <code>for /L</code> iteration.
- An accumulator is modified inside a <code>for</code> body.
- An <code>if</code> decision in the same block depends on a variable just updated.
- Updated environment values must be read **inside the same compound command**.

You do not need to enable delayed expansion merely because a script contains <code>for</code> or <code>if</code>. If you only read fixed variables prepared beforehand, percent expansion can suffice and **avoids the risk of losing `!` characters in data**.

## 6. `FOR /L` and `FOR` Variables: Two Different Timelines

~~~bat
@echo off
setlocal EnableDelayedExpansion

set "sum=0"

for /L %%N in (1,1,4) do (
    set /a sum+=%%N >nul
    echo N=%%N, sumPercent=%sum%, sumDelayed=!sum!
)

echo Final=%sum%
endlocal
~~~

Output is normally:

~~~text
N=1, sumPercent=0, sumDelayed=1
N=2, sumPercent=0, sumDelayed=3
N=3, sumPercent=0, sumDelayed=6
N=4, sumPercent=0, sumDelayed=10
Final=10
~~~

**Why is <code>%%N</code> right per iteration while <code>%sum%</code> stays unchanged?** Because <code>%%N</code> is a FOR replaceable parameter updated on each iteration, whereas <code>%sum%</code> in the block body was parsed/expanded early. <code>!sum!</code> reads the environment variable after <code>set /a</code> on each pass.

### 6.1. `set /a` Is CMD's Integer Arithmetic

~~~bat
set /a sum+=3 >nul
~~~

<code>set /a</code> evaluates arithmetic expressions per CMD rules, with its own range/limits rather than Python's arbitrary-precision integers. For large datasets or high precision, use a more suitable tool such as PowerShell or a data-processing runtime.

In the example, redirecting <code>>nul</code> prevents <code>set /a</code> from printing unnecessary values/details in certain contexts. When building automated scripts, inspect stdout/stderr and error levels per contract rather than assuming an arithmetic command always succeeds.

### 6.2. Do Not Mistake `!VAR!` for Reading a PowerShell Variable

In PowerShell, an assignment like <code>$sum += 1</code> obeys PowerShell scope and script-block semantics, **not** CMD parser rules like <code>%%N</code>, <code>%sum%</code>, <code>!sum!</code>.

When calling CMD from PowerShell:

~~~powershell
cmd.exe /d /c 'echo %PATH%'
~~~

the single-quoted string is a **PowerShell argument**; the child CMD is where <code>%PATH%</code> is parsed. If you nest multiple layers of <code>cmd /c</code>, quoting/phases become more complex. Never copy CMD syntax verbatim into a PowerShell function expecting identical expansion.

## 7. `IF` Inside Parentheses: When Does the Condition Run, and When Are Variables Substituted?

An <code>IF</code> normally decides which branch runs **at execution time**, yet any <code>%var%</code> appearing across the compound command may already have been substituted at parse time.

~~~bat
@echo off
setlocal EnableDelayedExpansion
set "mode=before"

(
    set "mode=ready"

    if "%mode%"=="ready" (
        echo Percent comparison: ready
    ) else (
        echo Percent comparison: not-ready
    )

    if "!mode!"=="ready" (
        echo Delayed comparison: ready
    ) else (
        echo Delayed comparison: not-ready
    )
)

endlocal
~~~

Normally:

~~~text
Percent comparison: not-ready
Delayed comparison: ready
~~~

Explanation:

1. Before running the block, <code>%mode%</code> in the first comparison was already replaced with <code>before</code>.
2. <code>set "mode=ready"</code> actually executes, updating the environment.
3. The comparison using <code>!mode!</code> expands the value later, because delayed expansion is enabled.
4. <code>IF</code> does not "remember the condition from parse time"; **the input strings/values to the condition** were substituted early.

### 7.1. Checking a Newly Computed Variable Inside the Same Block

~~~bat
@echo off
setlocal EnableDelayedExpansion
set "total=0"

for /L %%N in (1,1,5) do (
    set /a total+=%%N >nul
    if !total! GEQ 6 (
        echo Reached threshold at N=%%N, total=!total!
    )
)
endlocal
~~~

Output normally prints when the sum reaches <code>6</code>, <code>10</code>, and <code>15</code> respectively. For script-controlled numeric values, <code>if !total! GEQ 6</code> works well. If the variable could be empty or contain invalid data, <code>IF</code> can fail with a syntax error or change meaning; validate inputs first.

### 7.2. `IF` Can Compare Strings, Yet Quoting Does Not Replace Validation

~~~bat
if /I "!mode!"=="READY" (
    echo Ready
)
~~~

Option <code>/I</code> requests case-insensitive comparison per <code>IF</code> rules. Quotes help preserve spaces in **controlled** strings, yet when data contains quotes, parentheses, or metacharacters from untrusted sources, you must still validate data and control parsing.

**Do not interpolate raw user input verbatim into a complex `IF` and assume the code is safe just because two quotes surround it.**

## 8. Nested Blocks: Percent Expansion Can Stay "Stale" Across Multiple Levels

~~~bat
@echo off
setlocal EnableDelayedExpansion
set "stage=0"

for /L %%I in (1,1,2) do (
    set "stage=%%I"

    if "!stage!"=="1" (
        set "result=first"
        echo FIRST: !result!
    ) else (
        set "result=second"
        echo SECOND: !result!
    )
)

echo Last result=!result!
endlocal
~~~

In this example, <code>!stage!</code> and <code>!result!</code> reflect changes across branches. Using <code>%stage%</code> or <code>%result%</code> inside a <code>FOR</code> block read as a single compound command could yield values from before the loop began.

### 8.1. When Is Another Pair of Parentheses Unnecessary?

Sometimes moving a statement **outside the block** lets percent expansion work because CMD re-reads the statement after the block finishes. That is not always feasible, however: an algorithm may need updated values on **every iteration**. In such cases, delayed expansion or splitting logic into a well-designed subroutine is clearer.

### 8.2. Commands Chained with `&` or `&&` Also Have Parse Semantics

~~~cmd
set "x=old" & set "x=new" & echo %x%
~~~

When the entire string is received by CMD as **one command unit**, percent expansion can occur before <code>set "x=new"</code> runs, so <code>echo</code> may not print <code>new</code>. `&` chains commands sequentially; `&&` and `||` also depend on the previous command's success/failure status.

In complex batches, place commands on separate lines or use <code>!x!</code> in the right context instead of relying on single-pass parse luck. Also never treat `&` inside **data values** as a harmless character to inject freely into scripts; protect against command injection.

## 9. `FOR /F`: Reading Lines and the Risk of Losing Exclamation Marks

A harder lesson than incrementing counters is **reading text from a file**. In CMD, <code>FOR /F</code> iterates over command output or file lines according to its own rules. When delayed expansion is enabled, **data containing <code>!</code> can be altered the moment the FOR variable is substituted into a statement**, before your script even processes it.

Example hypothetical data file <code>sample.txt</code>:

~~~text
plain
hello!
a!b
literal!NAME!text
~~~

If the batch contains:

~~~bat
@echo off
setlocal EnableDelayedExpansion

for /F "usebackq delims=" %%L in ("sample.txt") do (
    echo(%%L
)

endlocal
~~~

you **should not** assume output will preserve every <code>!</code>. When <code>%%L</code> is replaced with text containing <code>!</code>, the delayed-expansion pass can interpret those marks as special syntax, dropping or modifying characters if they are no longer literal data during that parser stage.

### 9.1. Why Is This a Real Risk?

- Filenames can contain exclamation marks.
- Log lines can contain <code>!</code> as punctuation.
- Passwords/tokens can contain <code>!</code> or pairs like <code>!NAME!</code>.
- An arbitrary line of data can accidentally match CMD variable syntax.

Enabling delayed expansion **unconditionally for an entire file** can silently corrupt data without raising an error.

### 9.2. Common Pattern: Read Data with Delayed Expansion Off, Then Enable Temporarily When Needed

~~~bat
@echo off
setlocal DisableDelayedExpansion

for /F "usebackq delims=" %%L in ("sample.txt") do (
    set "line=%%L"

    setlocal EnableDelayedExpansion
    echo(!line!
    endlocal
)

endlocal
~~~

Here:

1. When <code>%%L</code> is substituted into <code>set "line=%%L"</code>, delayed expansion is **disabled**, reducing the chance of `!` inside the FOR data being interpreted.
2. Once the variable holds the text line, <code>setlocal EnableDelayedExpansion</code> opens a temporary scope per iteration.
3. <code>!line!</code> is expanded late to print the value. Exclamation marks **inside a value expanded at this stage** are normally not re-scanned as <code>!VAR!</code> syntax again in the same pass.
4. <code>endlocal</code> restores the environment/mode so the next read iteration starts again with delayed expansion disabled.

**Important limitation:** this is a useful *pattern* for **a constrained class of text data**, not a lossless parser for arbitrary bytes or lines. <code>FOR /F</code> skips empty lines, applies <code>eol</code> rules, tokenizes, and has line-length and code-page limits; text with quotes/metacharacters in other command-building patterns still poses injection risks. For arbitrary/binary/multi-line JSON data, use PowerShell or an appropriate parser tool.

### 9.3. `FOR /F` Has Its Own Limitations Beyond Delayed Expansion

| Factor | Typical behavior |
| --- | --- |
| Blank lines | <code>FOR /F</code> normally skips them |
| Default <code>eol</code> | Lines starting with the default comment character such as <code>;</code> can be skipped |
| <code>tokens</code>, <code>delims</code> | Can split lines into fields, not preserving all whitespace by default |
| File path in <code>in (...)</code> | Requires quoting and <code>usebackq</code> for quoted file paths per specific syntax |
| Unicode/code page | Can affect characters and text reading depending on tool/console |
| Long lines | <code>CMD</code>/<code>FOR /F</code> has limits and behaviors differing from dedicated readers |
| Binary input | Do not use <code>FOR /F</code> to preserve arbitrary bytes |

When the problem demands preserving **blank lines, control characters, Unicode, and untrusted contents**, switch to a reader with an explicit API (such as PowerShell <code>Get-Content</code> and an appropriate parser) instead of forcing <code>FOR /F</code> into a general-purpose data parser.

## 10. Exclamation Marks Stored Directly in a Variable's Value

When delayed expansion is enabled, distinguish **exclamation marks in source code** from **exclamation marks inside a stored value**.

### 10.1. Literal Data Must Be Created While the Parser Won't Corrupt It

A test in batch:

~~~bat
@echo off
setlocal DisableDelayedExpansion
set "message=Hello!World"

setlocal EnableDelayedExpansion
echo(!message!
endlocal

endlocal
~~~

Without additional parser passes or untrusted data injected, this pattern normally preserves <code>!</code> in the value and prints <code>Hello!World</code>. The essence: **assign literal values while delayed expansion is off**, then read the variable via delayed expansion when needed.

### 10.2. Do Not Assume `!` in Filenames Is Always Lost

If you assign a filename from a trusted source into a variable with delayed expansion disabled, referencing <code>!file!</code> in an appropriate context can preserve <code>!</code> inside **the stored value**. The common bug happens when a source containing <code>!</code> is inserted into a **command about to be expanded** while delayed expansion is active.

Even then, quoting/escaping is still required for `&`, `|`, `<`, `>`, `^`, parentheses, and quotes. CMD has no simple quoting formula guaranteeing absolute safety for arbitrary strings across multiple parsing passes.

### 10.3. Toggle Delayed Expansion in Clearly Bounded Sections

~~~bat
@echo off
setlocal DisableDelayedExpansion

rem Read or receive literal data here.
set "message=Bang!Important!"

setlocal EnableDelayedExpansion
echo(!message!
endlocal

rem Return to DisableDelayedExpansion mode.
endlocal
~~~

In practice, <code>Bang!Important!</code> is just a simple example. When reading files/batch arguments containing special characters, add protocol-appropriate handling. Toggling per section aims to **minimize the number of statements exposed to the delayed-expansion pass**.

## 11. String Transformations with `%VAR%` and `!VAR!`

CMD supports substitution/substring patterns inside environment variable expansion:

| Pattern | Common purpose |
| --- | --- |
| <code>%name%</code> | Value at percent-expansion time |
| <code>!name!</code> | Delayed value if mode is enabled |
| <code>%name:old=new%</code> | Replace string inside expanded value |
| <code>!name:old=new!</code> | Replace string via delayed expansion |
| <code>%name:~0,3%</code> | Extract substring from index 0, length 3 |
| <code>!name:~0,3!</code> | Extract substring via delayed expansion |

### 11.1. Substring Inside a Loop

~~~bat
@echo off
setlocal EnableDelayedExpansion
set "value=ABCDEF"

for /L %%N in (1,1,3) do (
    set "value=!value:~1!"
    echo After step %%N: !value!
)

endlocal
~~~

Output is normally:

~~~text
After step 1: BCDEF
After step 2: CDEF
After step 3: DEF
~~~

Using <code>%value:~1%</code> in the same block would expand based on **the initial value**, not the previous iteration's result.

### 11.2. String Replacement Can Also Be "Frozen"

~~~bat
@echo off
setlocal EnableDelayedExpansion
set "item=red apple"

(
    set "item=green apple"
    echo Percent replace: %item:apple=fruit%
    echo Delayed replace: !item:apple=fruit!
)

endlocal
~~~

Normally <code>%item:apple=fruit%</code> operates on <code>red apple</code>, whereas <code>!item:apple=fruit!</code> operates on <code>green apple</code>. The replacement syntax **does not alter expansion timing itself**; what matters remains the percent vs. exclamation delimiters.

### 11.3. Do Not Use String Expansion as a Comprehensive Sanitizer

CMD replacement patterns are useful for values of **known format**, not as safe parsers/encoders for arbitrary user data. A string containing special characters can be interpreted in another CMD phase. For URLs, JSON, XML, CSV, or arbitrary Unicode data, use dedicated tools with explicit encode/parse APIs.

## 12. Combining `setlocal` and `endlocal`: Which Changes Are Kept?

<code>setlocal</code> helps **isolate environment changes** inside a batch file. Example:

~~~bat
@echo off
set "color=outside"

setlocal EnableDelayedExpansion
set "color=inside"
echo Inside local: !color!
endlocal

echo Outside local: %color%
~~~

Output is normally:

~~~text
Inside local: inside
Outside local: outside
~~~

### 12.1. `setlocal` Does Not Create PowerShell-Style Lexical Scope

- In CMD batch, <code>setlocal</code>/<code>endlocal</code> save and restore the environment and matching command processor state.
- PowerShell <code>$local:</code>/<code>$script:</code> belong to PowerShell session-state scope lookup.
- Bash <code>local</code> applies inside Bash functions and <code>export</code> governs child environments.

The same word "local" does **not mean the same mechanism**. Never carry <code>setlocal</code> semantics into Bash or PowerShell as a scope replacement.

### 12.2. What If You Want to Export One Value Out of `setlocal`?

Sometimes a batch subroutine needs to compute a result in a local scope while the caller needs it after <code>endlocal</code>. A classic idiom relies on a variable expanded **before** <code>endlocal</code> completes:

~~~bat
@echo off
setlocal
set "result=old"

setlocal
set "result=new"
endlocal & set "result=%result%"

echo Exported result: %result%
endlocal
~~~

For **simple, controlled values** like <code>new</code>, CMD parses the single line <code>endlocal & set ...</code> while <code>result</code> still holds the inner value, then runs <code>endlocal</code> to restore outer scope and runs <code>set</code> with the expanded value.

**Important warning:** this idiom is unsafe for passing **arbitrary strings** containing <code>&</code>, quotes, carets, percent signs, or other special characters across multiple parsing passes. Do not abuse <code>endlocal & set</code> with untrusted input. For complex data, use structured output, managed temporary files, or move the task to a runtime with a cleaner data-passing API.

### 12.3. `setlocal` Can Change `ERRORLEVEL`

In CMD, <code>setlocal</code> can alter <code>ERRORLEVEL</code> depending on rules and options used, so you should not run another <code>setlocal</code> **before capturing the error code of the command you need to check**.

A clean style for simple tasks:

~~~bat
some-tool.exe
set "rc=%errorlevel%"
rem Do not call commands that may alter status before saving rc.

if not "%rc%"=="0" (
    echo Tool returned %rc%
)
~~~

This snippet is **illustrative**: <code>some-tool.exe</code> is a placeholder; you must install a real program and confirm its exit-code contract. When invoking commands **inside a block with delayed expansion**, use <code>!errorlevel!</code> or check <code>if errorlevel N</code> at the right time, rather than `%errorlevel%` expanded before the tool ran.

## 13. `ERRORLEVEL` and Exit Codes: Check at the Right Time

In CMD, exit codes commonly determine the next automation step. However, checking <code>%ERRORLEVEL%</code> inside a previously parsed block can accidentally read **an old value**.

### 13.1. A Small Example with a Deterministic Failing Command

~~~bat
@echo off
setlocal EnableDelayedExpansion
(
    cmd.exe /d /c exit /b 7
    echo Percent errorlevel: %ERRORLEVEL%
    echo Delayed errorlevel: !ERRORLEVEL!
)
endlocal
~~~

In standard CMD, <code>!ERRORLEVEL!</code> reflects the status of <code>cmd.exe ... exit /b 7</code> closer to the check point, whereas <code>%ERRORLEVEL%</code> inside the block may hold the value **from before the block executed**. The exact percent output depends on initial state.

**Notably:** <code>ERRORLEVEL</code> acts as a **CMD-provided dynamic value** when no real environment variable named <code>ERRORLEVEL</code> shadows it. Never create a variable via <code>set "ERRORLEVEL=something"</code> expecting <code>%ERRORLEVEL%</code> or <code>!ERRORLEVEL!</code> to still reflect CMD's runtime status.

### 13.2. `IF ERRORLEVEL N` Is Not Equality

~~~bat
@echo off
cmd.exe /d /c exit /b 7

if errorlevel 7 (
    echo Status >= 7
)

if errorlevel 1 (
    echo Nonzero positive status or higher threshold
)
~~~

In CMD, <code>if errorlevel N</code> means **ERRORLEVEL is at least N**, not <code>== N</code>. If you need exact value discrimination, capture the status and compare numerically/as strings properly.

With negative statuses or native-program conventions, <code>if errorlevel 1</code> does not cover every failure type. Rely on the executable's **exit-code contract** and capture the code right after the command runs.

### 13.3. Capture Status Immediately After the Command Under Test

~~~bat
@echo off
setlocal EnableDelayedExpansion

(
    cmd.exe /d /c exit /b 7
    set "rc=!ERRORLEVEL!"

    if not "!rc!"=="0" (
        echo Command failed with code !rc!
    )
)

endlocal
~~~

The advantage is giving no other command a chance to alter the exit code before assigning <code>rc</code>, and reading <code>rc</code> via delayed expansion in the same block.

In real scripts, decide explicitly: should that failure trigger <code>exit /b !rc!</code> from the subroutine/script? If you just echo and keep going, **the batch's final exit code may hide the failure that occurred**.

### 13.4. Do Not Place `setlocal` Between a Command and Its Status Capture

~~~bat
rem Misleading pattern:
some-tool.exe
setlocal EnableDelayedExpansion
echo !ERRORLEVEL!
~~~

<code>setlocal</code> can alter <code>ERRORLEVEL</code>, so the snippet above is not a reliable way to inspect <code>some-tool.exe</code>'s status. Capture the exit code first, or structure the script from the top so the delayed-expansion mode is already set before calling the tool.

### 13.5. Other "Dynamic" Values Are Also Subject to Parse Timing

CMD exposes names like <code>CD</code>, <code>DATE</code>, <code>TIME</code>, <code>RANDOM</code>, <code>CMDEXTVERSION</code>, and <code>CMDCMDLINE</code> from the interpreter under matching conditions, normally when unshadowed by an actual environment variable of the same name.

Example:

~~~bat
@echo off
setlocal EnableDelayedExpansion

(
    echo Percent time at block parse: %TIME%
    echo Delayed time when executed: !TIME!
)

endlocal
~~~

The two values may differ if time elapses, though they are **not guaranteed** to differ in a very short block. <code>TIME</code> also has a locale/OS-dependent format. Never use this for accurate performance benchmarking; use proper timing APIs.

## 14. Batch Parameters `%1`, `%*`, and `FOR` `%%I` Do Not Follow `!NAME!` Rules

These three are distinct:

~~~bat
echo Argument 1: %1
echo All arguments: %*
for %%I in (A B C) do echo Loop item: %%I
~~~

- <code>%1</code> is the first positional parameter of the batch file/subroutine.
- <code>%*</code> represents the argument set per batch rules.
- <code>%%I</code> is a `FOR` variable in **batch source**.

Delayed expansion is for **environment variables** of the form <code>!name!</code>. It does not turn <code>!1!</code> into the first parameter or <code>!I!</code> into a FOR item merely because the letters match.

### 14.1. When to Use `%%I` vs. `%I`?

In a <code>.bat</code>/<code>.cmd</code> file:

~~~bat
for %%I in (one two three) do echo %%I
~~~

At the **interactive** CMD prompt, syntax is normally:

~~~cmd
for %I in (one two three) do echo %I
~~~

Copying <code>%%I</code> verbatim from a batch file to the command prompt and hitting an error is a **parser context mismatch**, not delayed expansion being off.

### 14.2. Watch Out for Arguments Containing `!`

A batch running with delayed expansion enabled that uses text from <code>%1</code> or <code>%%I</code> directly in a command line can have data containing <code>!</code> modified in subsequent parse stages.

Control carefully:

1. Which data is **literal/argument**, and which is **code**.
2. Which sections have delayed expansion active.
3. Whether input text enters a CMD command via an early expansion pass.
4. Whether command chaining/parentheses/metacharacters can alter parser structure.

Never feed untrusted arguments into <code>call</code>, <code>cmd /c</code>, or a dynamically built script line relying solely on quotes against injection.

### 14.3. `%~dp0` Has a Dedicated Role

A common pattern:

~~~bat
@echo off
echo Batch directory: %~dp0
~~~

<code>%~dp0</code> expands the drive and path of batch parameter <code>%0</code> per CMD modifier rules. It is **not** an environment variable <code>~dp0</code> readable via <code>!~dp0!</code>.

When using it as a path to a sibling file, quotes are usually needed:

~~~bat
if exist "%~dp0config.ini" (
    echo Found config
)
~~~

If the path/script location is untrusted or requires matching symbolic links/junctions, extra validation steps are required; path modifiers alone do not prove file safety.

## 15. `CALL` and Multi-Pass Expansion: Why the `%%VAR%%` Trick Has Limits

In CMD, <code>CALL</code> can trigger **an extra parsing/expansion pass** for certain command patterns, which led legacy batches to emulate delayed expansion with <code>CALL</code>.

Illustrative example on a **simple, script-controlled** variable:

~~~bat
@echo off
setlocal DisableDelayedExpansion
set "word=old"

(
    set "word=new"
    call echo %%word%%
)

endlocal
~~~

Under matching CMD parser behavior, <code>call echo %%word%%</code> retrieves the value evaluated in the later pass instead of the pre-block frozen <code>%word%</code>. However, this is a **multi-pass parser trick**, not a preferred replacement for <code>!word!</code> across the board.

### 15.1. Why Is `CALL` Often Dangerous with Complex Data?

- An extra parse pass can **expand additional variables or interpret metacharacters**.
- Characters <code>^</code>, <code>%</code>, <code>&</code>, parentheses, and quotes require different escaping counts.
- Calling <code>call</code> inside large loops adds overhead compared to normal expansion.
- When input is user-controlled, a command built with <code>call</code> can unintentionally become a **command injection vector**.
- Some patterns behave differently in batch files versus typed directly at the prompt.

In new code, for **managed** numeric/string environment variables, prefer <code>setlocal EnableDelayedExpansion</code> with <code>!VAR!</code>. For data needing to preserve literal <code>!</code> and special characters, prefer cleaner parsers/logic instead of adding more <code>CALL</code> passes.

### 15.2. `CALL :label` and Changing Subroutine Parameters

Batch subroutines can be called via:

~~~bat
@echo off
setlocal
call :SayHello "Lan"
exit /b

:SayHello
echo Hello %~1
exit /b
~~~

Inside the subroutine, <code>%1</code>/<code>%~1</code> bind to the **subroutine's arguments**. They are still not <code>!1!</code>. A subroutine called inside a loop introduces its own parse semantics: do not rely on reading variables via <code>%VAR%</code> inside a block calling a subroutine to see new values **within that same block**, unless you have explicitly controlled expansion timing.

### 15.3. Avoid Using `CALL` as an Untrusted Data Parser

Never use <code>call echo %%untrusted%%</code>, <code>call set ...</code>, or <code>call %userInput%</code> as a way to "escape" arbitrary data. Once the parser runs an extra pass, input characters can change meaning. For logic accepting user data, restrict input format and process data via proper APIs/parsers.

## 16. Escaping: `%`, `!`, `^`, `&`, `|`, `>`, `<`, and Parentheses

In CMD, many characters alter command-line meaning:

| Character | Notable role | Risk when uncontrolled |
| --- | --- | --- |
| <code>%</code> | Percent expansion, batch params, FOR variables | Data may be substituted before running |
| <code>!</code> | Delayed expansion when enabled | Data containing `!` may be altered/lost |
| <code>^</code> | Escape character in many CMD contexts | Each parse pass may require different escaping |
| <code>&</code> | Command chaining | Splits commands if appearing in syntactic position |
| <code>|</code> | Pipe | Changes process/data-stream structure |
| <code>></code>, <code><</code> | Redirection | Can write/read unintended files |
| <code>(</code>, <code>)</code> | Grouping/block syntax | Can break block structure |
| <code>"</code> | Quoting (command/parse-phase dependent) | Can open/close quoted spans unexpectedly |

### 16.1. Two Different Situations Require Two Different Approaches

**Situation A:** batch source contains a literal <code>!</code> written by the author. If delayed expansion is enabled, the parser can consume it; you can choose to **disable delayed expansion** in sections containing literals instead of piling up escape characters across layers.

**Situation B:** a variable already holds a value containing <code>!</code>, and the statement uses <code>!var!</code> to expand it. Depending on the parser pass, <code>!</code> coming from an **already-expanded** value can be preserved differently from a <code>!</code> appearing directly in source code.

Do not lump A and B together as "CMD always deletes every exclamation mark".

### 16.2. Escaping Across One Layer May Fail Across Two Layers

~~~text
PowerShell caller
    -> cmd.exe /c "..."
         -> batch file
              -> call :subroutine
                   -> for /F ('another command')
~~~

In systems with multiple parser layers, a <code>^</code> or <code>%</code> can be processed multiple times. Code escaped properly at the caller layer is not automatically safe in the child batch layer.

**Principle:** keep executable and arguments **separate**, avoiding building a command string for CMD to re-parse. When data is truly arbitrary (especially from users/networks), consider moving reading/parsing to PowerShell or a runtime with reliable string/argv APIs.

### 16.3. `echo(` Helps Print Empty Strings, Yet Solves Nothing Else

~~~bat
echo(!message!
~~~

The <code>echo(</code> idiom avoids certain issues with <code>echo %var%</code> when a variable is empty (which otherwise prints ECHO status instead of a blank line). However, it does **not** make arbitrary data safe against metacharacters, multiple parse passes, or redirection.

Do not treat a text-display trick as a shell-command sanitization mechanism.

## 17. Pipes and Command Groups: Do Not Expect Variables to Be Shared Across Stages

In CMD, pipes transport a **byte stream** between commands. Depending on command structure, pipeline stages can run in separate command processor/process contexts; **there is no contract that an environment variable set on the left stage appears on the right stage or flows back to the parent CMD**.

An example of a wrong expectation:

~~~bat
@echo off
setlocal

(
    set "outcome=ready"
    echo result
) | findstr "result"

echo Outcome after pipe: %outcome%
endlocal
~~~

Even if <code>findstr</code> prints <code>result</code>, there is no reason to expect <code>outcome</code> set by the left stage updated the environment of the CMD executing the final <code>echo</code>. Pipe stages can execute in child contexts and communicate solely via **stdout/stdin bytes**.

### 17.1. Compared with Bash and PowerShell

- **Bash/Unix:** pipeline stages are normally separate processes/subshell contexts; modifying a variable in one stage does not implicitly modify the parent shell.
- **CMD:** pipes likewise do not create a shared environment across command groups.
- **PowerShell:** cmdlet pipelines normally pass **objects within the same pipeline execution**; however, jobs/runspaces/remoting and native commands have separate boundaries. Do not assume object pipelines cause all processes to share an environment.

This lesson does not require building IPC or pipe orchestration; the point is that **environment state** and **data streams** belong to two distinct layers.

### 17.2. When You Need to Pass Values Between Two Commands

Choose an explicit protocol:

- Pass the result as **stdout** for the next stage to read.
- Write a temporary output file at a managed path with cleanup and proper permissions.
- Use arguments/config files/IPC if the program supports them.
- If you simply need to update variables within the same CMD batch, keep the update step out of a pipeline stage.

Do not build critical automation on a "trick where a command inside a pipe modifies a parent variable".

## 18. `COMMAND EXTENSIONS`, `DELAYED EXPANSION`, and the Invoked CMD Session

Delayed expansion is not CMD's only setting. Several syntaxes/commands are also governed by **command extensions**.

### 18.1. `setlocal EnableExtensions EnableDelayedExpansion`

In batch:

~~~bat
@echo off
setlocal EnableExtensions EnableDelayedExpansion

rem Code using IF/FOR /L, delayed expansion, and matching features.

endlocal
~~~

This explicitly declares dependencies on the command processor when a job needs those features. It does not guarantee every CMD feature is always present or identical across all Windows versions.

### 18.2. `cmd.exe /V:ON` and `/E:ON` in a Launcher

In a launcher orchestrating CMD, you may see options:

~~~cmd
cmd.exe /D /E:ON /V:ON /C "echo Ready"
~~~

Practically:

- <code>/V:ON</code> requests enabling delayed expansion.
- <code>/E:ON</code> requests enabling command extensions.
- <code>/D</code> disables executing AutoRun commands from the Registry on CMD startup (when applicable).
- <code>/C</code> runs the command string and exits; <code>/K</code> keeps the session open after running the command.

For reproducible automation, consider <code>/D</code> when spawning child CMDs to avoid AutoRun side effects. However, it does not replace other security controls and **does not disable startup behaviors of other programs**.

### 18.3. Do Not Confuse `/V:ON` with a Scope Applying to Every Process

<code>/V:ON</code> turns on <code>!</code> expansion inside **the invoked command processor**. A Python/Java/PowerShell process launched by CMD does **not** start expanding <code>!VAR!</code> like the CMD parser; that character inside a native argument remains data per the receiving program's own parser/runtime.

### 18.4. If a Command Behaves Differently Between Interactive CMD and a Batch File

Check:

1. Is it typed directly or inside a <code>.bat</code>/<code>.cmd</code> file?
2. Is the FOR syntax <code>%I</code> or <code>%%I</code>?
3. Is delayed expansion actually enabled?
4. Are command extensions configured appropriately?
5. Is the command inside a <code>(...)</code> block that CMD reads once?
6. Are there extra parse passes via <code>cmd /c</code>, <code>CALL</code>, or <code>FOR /F</code>?
7. Is there a different profile/AutoRun/launcher environment or a new child process?
8. Does the data contain <code>!</code>, <code>%</code>, <code>^</code>, quotes, or special Unicode?

Do not change multiple variables at once while debugging. Create **a minimal test batch**, preserving exact encoding and invocation method, and expand step by step.

## 19. Diagnostic Table: Which Symptom Indicates What?

| Symptom | Common cause | Appropriate check/fix |
| --- | --- | --- |
| <code>echo %count%</code> in FOR always prints 0 | Percent expansion when parsing whole block | Enable delayed expansion and read <code>!count!</code> |
| <code>echo %count%</code> after FOR prints right value | Post-block statement is parsed later | This does not prove the variable wasn't updated inside the block |
| <code>!count!</code> prints literally | Delayed expansion is disabled | Check <code>setlocal EnableDelayedExpansion</code> or <code>cmd /V:ON</code> |
| <code>!NAME!</code> becomes empty | Variable unset/empty, or parser consumed it | Inspect variable assignment and delayed-expansion state |
| File lines containing <code>!</code> lose characters | FOR-variable content went through delayed expansion | Read data with delayed off; enable locally only when needed |
| <code>%%I</code> errors at CMD prompt | Batch syntax used at interactive prompt | Use <code>%I</code> at prompt, <code>%%I</code> in batch |
| <code>%I</code> fails as expected in `.bat` file | Prompt syntax used in batch | Use <code>%%I</code> |
| <code>%1</code> has value but <code>!1!</code> is empty | Batch parameter differs from env variable | Use proper <code>%1</code>, <code>%~1</code> syntax |
| Variable set in IF yet comparison sees old value | Percent expansion before branch runs | Compare via <code>!var!</code> if reading updated value |
| <code>if errorlevel 1</code> catches code 7 too | IF ERRORLEVEL is a threshold check | Capture code if exact comparison is needed |
| <code>%ERRORLEVEL%</code> in block ignores just-run command | Substituted before failing command ran | Capture <code>!ERRORLEVEL!</code> right after command |
| ERRORLEVEL changes after <code>setlocal</code> | `setlocal` can set status itself | Capture status before `setlocal` and other commands |
| <code>CALL</code> drops carets/percent signs | Extra parsing/expansion | Avoid `CALL` for handling arbitrary data |
| Escaping works in batch yet fails via <code>cmd /c</code> | An extra parser layer is present | Trace parser flow; reduce nesting |
| After <code>setlocal</code>, parent script doesn't see variable | Local environment was restored | Pass explicit output or API; never rely on local leaks |
| Variable on left side of pipe missing on right | Pipe transfers bytes; process contexts differ | Pass output/IPC, do not rely on environment |
| Data with <code>&</code> turns into multiple commands | Metacharacter interpreted by parser | Never build commands from untrusted text; quote/validate properly |
| <code>echo %var%</code> fails to print blank line as wanted | Echo has status-reporting syntax | Use <code>echo(</code> for display cases |
| Delayed enabled in parent yet child script differs | Different process/cmd instance or <code>setlocal</code> | Set mode explicitly in each batch entrypoint |
| Batch run from PowerShell breaks quotes | Two shells use different parsers | Pass arguments clearly; identify where CMD parses |
| `FOR /F` drops blank lines or <code>;</code> lines | `FOR /F` rules, not just delayed | Use another reader if text preservation is needed |
| PowerShell command in `FOR /F` corrupts Unicode | Output encoding/code page and `FOR /F` parser | Use tool pipelines with explicit encoding |
| Data with parentheses breaks structure | Text re-entered compound command syntax | Minimize reparsing; avoid injecting raw text into source |
| Batch returns 0 despite a failed command | Exit code wasn't saved/returned | Capture status and <code>exit /b</code> per contract |

### 19.1. Systematic Investigation Steps

1. **Identify whether the file runs in CMD or Bash/PowerShell.** <code>%VAR%</code> can be literal or different syntax in another shell.
2. **Identify the context:** <code>.bat/.cmd</code> file, direct command prompt, or string passed to <code>cmd /c</code>?
3. **Outline the CMD block being read:** <code>( ... )</code> of IF/FOR/groups, and commands chained with <code>&</code>.
4. **Note each value's source:** environment variable, FOR parameter, or batch argument?
5. **Determine the read stage:** before the block, after an assignment inside the block, or after a loop?
6. **Check delayed expansion:** enabled or disabled on the line with <code>!VAR!</code>?
7. **Inspect input data:** does it contain <code>!</code>, <code>%</code>, <code>^</code>, quotes, metacharacters, or Unicode?
8. **Check for extra parser passes:** <code>CALL</code>, <code>cmd /c</code>, <code>FOR /F ('command')</code>, pipelines?
9. **Observe status:** capture <code>ERRORLEVEL</code> right after the target command; read <code>IF ERRORLEVEL</code> as a threshold.
10. **Reduce to a small test script**, without network calls, Machine/User PATH edits, or deleting critical files.
11. **Change one factor at a time** and compare output; avoid turning delayed expansion on file-wide just for one counter.
12. **If data has complex formats**, consider another API/parser instead of adding CMD escaping layers.

## 20. Small Self-Check Experiments for Syntax

The following experiments use <code>setlocal</code> and lesson-created variables. When practicing, save them as separate <code>.cmd</code> files in **your test directory**, without editing Registry/PATH or using sensitive data.

### 20.1. Experiment A: Single Block and Percent Expansion

~~~bat
@echo off
setlocal
set "value=A"

(
    echo Before=%value%
    set "value=B"
    echo After=%value%
)

echo Outside=%value%
endlocal
~~~

**Expected:** <code>Before=A</code>, <code>After=A</code>, <code>Outside=B</code>. If you see something else, verify you are running the file itself rather than pasting lines one by one into the CMD prompt.

### 20.2. Experiment B: Same Block with Delayed Expansion

~~~bat
@echo off
setlocal EnableDelayedExpansion
set "value=A"

(
    echo Before=!value!
    set "value=B"
    echo After=!value!
)

echo Outside=!value!
endlocal
~~~

**Expected:** <code>Before=A</code>, <code>After=B</code>, <code>Outside=B</code>. This fixes the root cause, not because percent expansion stopped working altogether.

### 20.3. Experiment C: Reading an Exclamation Mark Inside a Value

~~~bat
@echo off
setlocal DisableDelayedExpansion
set "message=Ready!Go"

setlocal EnableDelayedExpansion
echo(!message!
endlocal

endlocal
~~~

**Expected:** <code>Ready!Go</code> in this simple case. The goal is to **distinguish literal `!` inside a value** from <code>!variable!</code> syntax seen by the parser in statements.

### 20.4. Experiment D: Different Code for `FOR` Variables vs. Environment Variables

~~~bat
@echo off
setlocal EnableDelayedExpansion
set "I=environment"

for %%I in (one two) do (
    echo FOR=%%I, ENV=!I!
)

endlocal
~~~

**Expected:**

~~~text
FOR=one, ENV=environment
FOR=two, ENV=environment
~~~

<code>%%I</code> belongs to FOR; <code>!I!</code> belongs to the environment and merely happens to share the same letter. There is no synchronization between them.

### 20.5. Experiment E: Reading Return Code in the Right Place

~~~bat
@echo off
setlocal EnableDelayedExpansion
(
    cmd.exe /d /c exit /b 5
    set "saved_rc=!ERRORLEVEL!"
    echo Captured status=!saved_rc!
)
endlocal
~~~

**Expected:** <code>Captured status=5</code> when the command runs as designed. In code with side effects, do not place extra <code>setlocal</code> or other commands before capturing status.

### 20.6. Experiment F: Values Do Not Leak Out of `setlocal`

~~~bat
@echo off
set "choice=outer"
setlocal
set "choice=inner"
echo Inner=%choice%
endlocal
echo Outer=%choice%
~~~

**Expected:** <code>Inner=inner</code>, <code>Outer=outer</code>. This is CMD environment localization, not a persistent change.

### 20.7. Experiment G: `FOR /F` Using a Text File

Prepare a file <code>sample.txt</code> **containing no private data**, with a few lines of text. Use:

~~~bat
@echo off
setlocal DisableDelayedExpansion

for /F "usebackq delims=" %%L in ("sample.txt") do (
    set "line=%%L"
    setlocal EnableDelayedExpansion
    echo(!line!
    endlocal
)

endlocal
~~~

Observe which lines appear and which are skipped. This exercise does not claim <code>FOR /F</code> preserves every byte of every line; try adding a blank line or a line starting with <code>;</code> to observe **parser-specific limitations**.

### 20.8. Experiment H: `%%` in a File vs. `%` at the Prompt

In a batch file:

~~~bat
@echo off
for %%X in (A B) do echo %%X
~~~

At the CMD prompt:

~~~cmd
for %X in (A B) do echo %X
~~~

Compare the syntax. Do not explain this difference by whether delayed expansion is on or off; it relates to **two modes of reading FOR syntax**.

## 21. Self-Check Exercises and Guided Answers

### Exercise 1. Why Does Counting Three Times Always Print 0?

~~~bat
set "count=0"
for /L %%I in (1,1,3) do (
    set /a count+=1 >nul
    echo %count%
)
~~~

**Answer:** <code>%count%</code> was already substituted before the FOR block executed. Enable delayed expansion and use <code>!count!</code> to read the value on each pass.

### Exercise 2. Result of the `IF` Block?

~~~bat
set "mode=off"
if "x"=="x" (
    set "mode=on"
    echo %mode%
)
echo %mode%
~~~

**Answer:** inside `IF` normally prints <code>off</code>; outside `IF` prints <code>on</code>. The assignment took effect; only the parser read timing differed.

### Exercise 3. Does `!` Automatically Activate Delayed Expansion?

**Question:** is writing <code>echo !name!</code> alone enough for CMD to understand the variable?

**Answer:** no. Delayed expansion must be enabled via <code>setlocal EnableDelayedExpansion</code> or a supporting launcher option such as <code>cmd /V:ON</code>.

### Exercise 4. `FOR` Variable and Environment Variable

~~~bat
set "X=abc"
for %%X in (1 2) do echo %%X !X!
~~~

Assume delayed expansion is enabled. **Answer:** <code>%%X</code> becomes <code>1</code>, <code>2</code> per FOR; <code>!X!</code> reads environment variable <code>X=abc</code>, not the FOR parameter.

### Exercise 5. Which Statement Is Safer for Values Containing `!`?

**Question:** why should a <code>FOR /F</code> data-reading section sometimes disable delayed expansion when assigning <code>%%L</code>?

**Answer:** because <code>!</code> in data substituted into the statement can be interpreted by the delayed-expansion parser, altering/dropping data. Turning it off during capture and enabling locally during display reduces risk, though it does not replace a lossless parser for arbitrary data.

### Exercise 6. Can `%1` Be Changed to `!1!`?

**Answer:** no. <code>%1</code> is a batch argument, whereas <code>!1!</code> (if delayed is on) is treated as an environment variable named <code>1</code> per distinct rules, not the first argument.

### Exercise 7. Difference Between `%I` and `%%I`?

**Answer:** at the CMD prompt use <code>%I</code>, in a batch file use <code>%%I</code> for FOR replaceable parameters; it is not a delayed-expansion escaping bug.

### Exercise 8. Does `IF ERRORLEVEL 2` Mean Equal to 2?

**Answer:** no. <code>if errorlevel 2</code> checks whether ERRORLEVEL is **greater than or equal to 2**. If exact equality to 2 is needed, capture the value and compare explicitly.

### Exercise 9. Why Is `!ERRORLEVEL!` Often Better Than `%ERRORLEVEL%` Inside a Block?

**Answer:** <code>!ERRORLEVEL!</code> expands later, so it can observe the status of a command just executed inside the block, whereas <code>%ERRORLEVEL%</code> may have been substituted beforehand. Avoid creating a real environment variable named <code>ERRORLEVEL</code>, and capture right after the command.

### Exercise 10. Do `setlocal`/`endlocal` Update the Registry `PATH`?

**Answer:** no. <code>setlocal/endlocal</code> scopes variables inside the batch environment; it does not write persistent User/Machine settings.

### Exercise 11. Is Using `CALL` to Avoid Delayed Expansion Always Good?

**Answer:** no. <code>CALL</code> can trigger an extra expansion pass, complicating quoting/escaping and data safety. For new code, prefer appropriate delayed expansion and avoid extra parser passes on arbitrary inputs.

### Exercise 12. Why Can <code>endlocal & set "x=%x%"</code> Carry a Value Out?

**Answer:** CMD can percent-expand the inner value while parsing that statement, then execute <code>endlocal</code>, and afterward execute <code>set</code> with the already-expanded string. This pattern should only be used with controlled data, not as a safe protocol for arbitrary inputs.

### Exercise 13. Does `FOR /F` Preserve Every Blank Line?

**Answer:** no. <code>FOR /F</code> is a text parser that skips blank lines and processes <code>eol</code>/tokens/delimiters; it should not be used for byte-for-byte preservation.

### Exercise 14. Substring Inside a Block

~~~bat
set "v=ABCDE"
(
    set "v=VWXYZ"
    echo %v:~0,2%
    echo !v:~0,2!
)
~~~

Assume delayed is enabled. **Answer:** the percent line can be <code>AB</code> from the pre-block value; the delayed line is <code>VW</code> after the in-block assignment.

### Exercise 15. Do Pipes Pass Environment Variables Between Two Sides?

**Answer:** there is no guarantee. Pipes carry bytes over streams, while process environments are copied/managed independently. To pass data, use stdout/stdin, files, or IPC.

### Exercise 16. When Run from PowerShell, Who Expands `%PATH%`?

~~~powershell
cmd.exe /d /c 'echo %PATH%'
~~~

**Answer:** PowerShell passes the argument string; the receiving CMD process interprets <code>%PATH%</code> per CMD syntax. Do not confuse with PowerShell's <code>$env:PATH</code>.

### Exercise 17. Is a Text Line Containing `&` Automatically Safe When Echoed?

**Answer:** never claim that for untrusted input. If inserted into source across multiple parse passes, <code>&</code> can act as a command separator. Pass data via explicit protocols and avoid constructing new command strings.

### Exercise 18. Must Delayed Expansion Be Enabled for the Entire Script?

**Answer:** no. If most of the script reads data containing <code>!</code>, it makes more sense to keep delayed off by default and enable it only in sections that genuinely need to read updated variables inside the same block.

### Exercise 19. Should `ERRORLEVEL` Be Used as a Business Variable Name?

**Answer:** no. It is a name with special meaning in CMD; defining an environment variable of the same name can shadow status expansion. Choose names like <code>rc</code> or <code>tool_status</code> for captured exit codes.

### Exercise 20. When Should You Move Away from Batch?

**Answer:** if the task must process multi-line JSON/CSV, complex Unicode, untrusted user data, multi-parser escaping, or parallel logic, PowerShell or a runtime with clean parsers/APIs is usually better than stacking <code>CALL</code> and escape characters in CMD.

## 22. Synthesis Scenario: A Multi-Step Status-Checking Batch

A simple system-checking tool wants to:

- Iterate over a script-supplied list of results.
- Count how many steps encountered an error status.
- Print the updated error count immediately after each update.
- Return a **nonzero exit code** if any error occurred.
- Avoid altering the caller CMD's environment and leave PATH/Registry untouched.
- Avoid handling arbitrary external data in the initial example.

### 22.1. Version with the Percent-Expansion Bug

~~~bat
@echo off
setlocal EnableExtensions
set "failures=0"

for %%S in (OK FAIL OK FAIL) do (
    if /I "%%S"=="FAIL" (
        set /a failures+=1 >nul
    )
    echo Status=%%S, failures=%failures%
)

echo Overall failures=%failures%
endlocal
~~~

<code>Overall failures</code> after the loop can print the right value <code>2</code>, yet the lines inside the loop normally print <code>failures=0</code> even though <code>set /a</code> updates the variable.

Do not "fix" this by moving <code>set /a</code> outside `FOR` if the requirement demands **accurate per-iteration counting**. The bug lies in the expansion timing of <code>%failures%</code> inside a compound command.

### 22.2. Version Using Delayed Expansion in the Right Place

~~~bat
@echo off
setlocal EnableExtensions EnableDelayedExpansion
set "failures=0"

for %%S in (OK FAIL OK FAIL) do (
    if /I "%%S"=="FAIL" (
        set /a failures+=1 >nul
    )

    echo Status=%%S, failures=!failures!
)

echo Overall failures=!failures!

if !failures! GTR 0 (
    echo [ERROR] One or more checks failed 1>&2
    exit /b 2
)

echo [OK] All checks passed
exit /b 0
~~~

In the illustrative list, cumulative failures are <code>0</code>, <code>1</code>, <code>1</code>, <code>2</code> respectively. The batch exits with <code>exit /b 2</code> on failure; when error-free, it can return <code>0</code> via <code>exit /b 0</code>.

**Example limitation:** <code>OK</code> and <code>FAIL</code> are author-controlled data. Never replace that list with strings pulled from network/users without parser/quoting control. If status comes from an external executable, **capture the exit code right after each call**, then update the counter per tool contract.

### 22.3. What Adjustments Are Needed If Data Comes from `FOR /F`?

With a hardcoded list, block-wide delayed expansion is relatively straightforward. However, if <code>%%S</code> contains file text with <code>!</code> characters, keeping delayed expansion active throughout `FOR` can corrupt data.

When processing text data:

1. Separate **reading raw data** from **computing status**.
2. Consider turning delayed expansion off while storing the <code>FOR /F</code> item into an environment variable.
3. Enable delayed expansion locally to read the stored variable and update the counter.
4. Minimize <code>CALL</code> or nested <code>cmd /c</code> parser layers.
5. Test edge cases such as <code>!</code>, quotes, parentheses, blank lines, and code pages.
6. If lossless preservation of complex input is required, move parsing to a more suitable tool.

### 22.4. What Does Returning a Nonzero Exit Code Mean?

In automation, printing "2 errors detected" is not enough. A scheduler, CI runner, or parent script typically needs **pass/fail status** via the exit code.

- <code>exit /b 0</code> is commonly understood as success.
- <code>exit /b N</code> with nonzero <code>N</code> signals failure per defined contract.
- A final <code>echo</code> statement does not propagate the right business error code.
- External command exit codes should be captured immediately; do not let <code>setlocal</code>, parser tricks, or logging steps overwrite the result.

**Do not place arbitrary error codes into a classification table without knowing the tool's contract.** A program may use distinct codes for "no match found", "no data", and "system error"; automation must distinguish them per its documentation.

## 23. Decision Matrix for Choosing Expansion Method and Script Architecture

| Situation | Recommended approach | Why |
| --- | --- | --- |
| Read a pre-set variable outside a block | <code>%VAR%</code> | Simple and readable |
| Read a fixed variable inside a block without modifying it | <code>%VAR%</code> can suffice | Parse-time value matches need |
| Increment counter in FOR body and print each pass | <code>setlocal EnableDelayedExpansion</code> + <code>!VAR!</code> | Reads updated value per iteration |
| Assign variable in IF and use right away in same block | <code>!VAR!</code> when delayed is on | Avoids stale parse-time value |
| Access FOR parameter inside batch file | <code>%%I</code> | Not an env var |
| Access FOR parameter at CMD prompt | <code>%I</code> | Differs from batch source |
| Access first batch argument | <code>%1</code>/<code>%~1</code> | Never replace with <code>!1!</code> |
| Read a text file containing `!` | Disable delayed when capturing item; enable locally if needed | Avoids parse pass dropping data |
| Data must preserve every line, Unicode, quotes | Dedicated reader/parser | `FOR /F` is not lossless |
| Read new value after a block finishes | Can use <code>%VAR%</code> in a separate statement after block | Statement is parsed after block runs |
| Compare status of just-run command inside block | <code>!ERRORLEVEL!</code> captured right away or <code>if errorlevel N</code> | Avoids stale `%ERRORLEVEL%` |
| Compare status against exact single value | Capture status and compare for equality | `IF ERRORLEVEL` is a threshold check |
| Just isolate batch environment | <code>setlocal/endlocal</code> | Prevents leaking changes to caller |
| Return one result out of `setlocal` | Explicit output protocol; <code>endlocal & set</code> only for simple values | Avoids reparsing arbitrary data |
| Multiple layers of <code>CALL/cmd /c</code> | Reduce nesting, separate arguments/code | Each parser pass complicates quoting |
| Pass values across pipe | stdout/stdin or IPC | Pipes do not share environments |
| Job receives untrusted user data | Never build CMD commands from data; use proper parser/API | Prevents quoting/injection bugs |
| Toolchain/paths with spaces | Quote paths in context; pass explicit executable/argv | Avoids confusing paths with command strings |
| Complex/cross-platform automation logic | Consider PowerShell or suitable runtime | Easier scope, data, and error management |

### 23.1. A Quick Decision Flowchart

~~~mermaid
flowchart TD
    A["Need to read a value in CMD?"] --> B{"What kind of value is it?"}
    B -->|FOR parameter| C["%%I in batch or %I at prompt"]
    B -->|Batch argument| D["%1, %*, %~modifier"]
    B -->|Environment variable| E{"Does value change inside same block?"}
    E -->|No| F["%VAR% usually suffices"]
    E -->|Yes| G{"Does data have ! or untrusted chars?"}
    G -->|No / controlled| H["EnableDelayedExpansion + !VAR!"]
    G -->|Yes| I["Isolate data reading; consider safer parser"]
    H --> J["Verify exit status and setlocal scope"]
    I --> J
~~~

This diagram helps select an initial direction, not serve as a security validator for all inputs. In batches with multiple parser passes or needing exact data preservation, inspect every specific statement.

## 24. Implementation Checklist for CMD Batches with Delayed Expansion

- **Identify where the script runs:** CMD prompt, <code>.bat/.cmd</code> file, from PowerShell, or via another launcher?
- **Distinguish `%VAR%`, `!VAR!`, `%%I`, `%1`:** each has its own semantics.
- **Draw block boundaries** before concluding a variable failed to update.
- **Know that percent expansion can occur when parsing the block**, not when `echo` runs.
- **Know that delayed expansion is a late-reading mechanism**, typically using <code>!VAR!</code> syntax.
- **Enable delayed explicitly in batch** only if truly needed: <code>setlocal EnableDelayedExpansion</code>.
- **Do not enable delayed file-wide by default** if literal <code>!</code> must be preserved in data.
- **Use <code>set "VAR=value"</code> for variable assignment** to limit unwanted trailing spaces.
- **Note the limits of CMD quotes**, especially with quotes and metacharacters from input.
- **Use `%%I` in batch and `%I` at prompt**; never confuse FOR variables with env vars.
- **Use batch parameter syntax properly**: <code>%1</code>, <code>%*</code>, <code>%~dp0</code>.
- **In `FOR /F`, control data capture timing** when delayed expansion could drop exclamation marks.
- **Know `FOR /F` can skip blank/comment lines**, split tokens, and has encoding/length limits.
- **Turn delayed off before feeding literal data containing `!` into the parser**, enabling locally only if appropriate.
- **Inspect nested blocks, command chaining, and pipes** because parse/child contexts can differ.
- **Never use `CALL` as a sanitizer or default fix**; it can trigger an extra expansion pass.
- **Never build untrusted commands via string concatenation**, especially with <code>&</code>, <code>|</code>, redirection, <code>^</code>.
- **Understand `IF ERRORLEVEL N` is a threshold `>= N`**, not equality `== N`.
- **Capture `ERRORLEVEL` right after the command of interest**, preventing other commands from altering status.
- **Never create an environment variable named `ERRORLEVEL` to hold business codes**.
- **Return explicit exit codes via <code>exit /b</code>** when a script/subroutine needs to report errors.
- **Keep environment changes within `setlocal/endlocal`** when callers should not be affected.
- **Never apply the <code>endlocal & set</code> trick to uncontrolled arbitrary data**.
- **Do not confuse CMD scope with Bash/PowerShell**, and never infer piped data shares an environment.
- **Test in a small batch with expected output** before putting into CI/scripts with side effects.
- **Never modify User/Machine `PATH` or Registry to test delayed expansion**; that is a separate concern.
- **Verify command lookup, paths, quoting, and status separately** when integrating native tools.
- **Prefer dedicated data-processing tools** when the problem demands Unicode/JSON/CSV/binary or untrusted inputs.
- **Do not treat writing Markdown as academic/publishing QA**; content still requires the platform's dedicated technical review process.

---

**Takeaway:** In CMD, <code>%VAR%</code> can be replaced with its value **as soon as CMD parses the entire command block**, causing <code>echo</code> inside <code>IF/FOR</code> to keep seeing the old value even after <code>set</code> or <code>set /a</code> updated the environment. <code>setlocal EnableDelayedExpansion</code> allows using <code>!VAR!</code> to read **the later execution-time value**, fitting counters and states modified inside a block. However, delayed expansion is not a cure-all: data containing **<code>!</code>** can be corrupted across parsing passes, while <code>CALL</code>, pipes, carets, quotes, and control characters can multiply interpretation passes. Distinguish **environment variables, FOR parameters, batch arguments, and ERRORLEVEL**, capture error codes at the exact right moment, bound changes with <code>setlocal/endlocal</code>, and choose a more suitable parser/runtime whenever data becomes complex or untrusted.