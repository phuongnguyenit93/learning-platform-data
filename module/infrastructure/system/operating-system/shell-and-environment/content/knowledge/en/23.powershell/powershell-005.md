# PowerShell Variable Scopes and Environment Scopes

## 1. Why Can Two Variables with the Same Name Behave Differently?

In PowerShell, try a small example:

~~~powershell
$ProjectMode = 'development'
$env:PROJECT_MODE = 'development'

& {
    $ProjectMode = 'test'
    $env:PROJECT_MODE = 'test'
    Write-Output "Bên trong: variable=$ProjectMode; environment=$env:PROJECT_MODE"
}

Write-Output "Bên ngoài: variable=$ProjectMode; environment=$env:PROJECT_MODE"
Remove-Item Env:PROJECT_MODE -ErrorAction SilentlyContinue
~~~

When run in a test PowerShell session, the typical output is:

~~~text
Bên trong: variable=test; environment=test
Bên ngoài: variable=development; environment=test
~~~

The difference does not lie in the names <code>ProjectMode</code> and <code>PROJECT_MODE</code>, but in **two different mechanisms**:

- <code>$ProjectMode</code> is a **PowerShell variable** governed by PowerShell *scoping* rules. A script block invoked with <code>&</code> typically runs in a **child scope**; assigning without a scope modifier creates/updates a variable in that scope without modifying the parent's variable.
- <code>$env:PROJECT_MODE</code> is a **process environment variable** accessed via the <code>Env:</code> provider. The child scope still executes inside **the same PowerShell process**, so this assignment mutates the process environment; after the script block returns, the value remains <code>test</code>.

**Note:** the final line uses <code>Remove-Item</code> to clean up the exercise's environment variable. Run this only in a test session where that variable is unused; if it already existed, save and restore its original value.

This lesson belongs to the **PowerShell** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module: mastering command-line environments across shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes; practicing scripts, process control, `PATH` configuration, and distinguishing Bash from PowerShell for **safe, testable** automation. The direct topic here is **PowerShell variable scopes and environment scopes**—two layers that must be kept distinct when writing functions, scripts, modules, CI pipelines, and invoking native programs.

**After this lesson, you will be able to:**

1. Distinguish PowerShell variables, process environment variables, and Windows User/Machine settings.
2. Explain <code>Local</code>, <code>Script</code>, <code>Global</code>, <code>Private</code>, parent–child scopes, and variable lookup rules.
3. Understand the difference between invoking a script with <code>&</code> and loading it into the current scope via **dot-sourcing**.
4. Use <code>Get-Variable</code>, <code>Set-Variable</code>, and <code>Get-ChildItem Env:</code> to inspect the right layer.
5. Control how environment state flows to child processes, jobs, runspaces, and remote sessions.
6. Avoid confusing <code>$using:</code> with global variables, and avoid editing `PATH` or secrets at the wrong scope.
7. Design scripts and modules with explicit state, proper cleanup, and predictable behavior on both Windows PowerShell and PowerShell 7+.

## 2. Four Questions to Ask Before Saying "What Scope Is This Variable?"

The same name can appear in several places. When troubleshooting a missing variable, ask:

1. **What kind of variable is it?** A PowerShell variable <code>$name</code>, an environment variable <code>$env:NAME</code>, a function parameter, a provider item, or a config file entry?
2. **Which process/runspace does it live in?** The current PowerShell, a child <code>pwsh</code>, <code>powershell.exe</code>, a background job, another runspace, or a remote host?
3. **Which PowerShell scope does it belong to?** Local, Script, Global, module scope, or a numbered scope?
4. **How long does it live?** Only during a function call, until the script ends, until the PowerShell process exits, or persisted at User/Machine level?

| Syntax / Concept | Management Layer | Typical Lifetime | Auto-Propagates to Native Child? |
| --- | --- | --- | --- |
| <code>$x</code> | PowerShell variable in scope/session state | Per scope and execution | **No** |
| <code>$script:x</code> | Variable in the applicable script scope | Per script/module/session state | **No** |
| <code>$global:x</code> | Variable in the global scope of the current session state | Usually until the PowerShell session ends | **No** |
| <code>$private:x</code> | PowerShell variable restricted from child scope access | Per owning scope | **No** |
| <code>$env:X</code> | **Process** environment | Until process updates/removes it or exits | **Usually yes**, when child inherits environment |
| User/Machine environment | **Persistent Windows** environment configuration | Across process launches and logins | Not directly; depends on launcher creating new environment |
| <code>$using:x</code> | Reference/transfer syntax from caller context into supported contexts | Per remoting/job/parallel operation | **Not** an environment variable |

**Quick rule of thumb:** <code>$global:x</code> **does not mean** <code>$env:X</code>. Global is a scope inside PowerShell, whereas environment is a separate process-level table used by the OS/launcher when spawning child processes.

## 3. PowerShell's Scope Model

PowerShell uses **scopes** to determine where commands can see and modify variables, functions, aliases, and other session-state items. When a child scope is created, PowerShell can **look up into parent scopes** to read a variable if that name is not yet defined locally; however, an **unqualified assignment** generally does not edit the parent's variable, instead creating/updating a variable in the current scope.

~~~mermaid
flowchart TD
    G["Global scope: $setting = global"] --> S["Script scope: $setting = script"]
    S --> F["Function/child scope: $setting not declared"]
    F --> R["Read $setting: looks up parent scopes"]
    F --> W["Assign $setting = local: acts in current scope"]
    G --> E["Process environment: $env:SETTING"]
    E --> C["Child native process if inherited"]
~~~

This diagram is simplified to illustrate **scope lookup**. In an interactive session, scripts called from functions, modules with isolated session states, or dot-sourced script blocks can alter the actual scope tree; do not treat this as a **fixed hierarchy** for every scenario.

### 3.1. Common Scopes

| Scope | How to Reference | Meaning |
| --- | --- | --- |
| Local | <code>$local:x</code>, normally <code>$x</code> on assignment | The currently executing scope |
| Script | <code>$script:x</code> | Scope at the active script/module level per PowerShell semantics |
| Global | <code>$global:x</code> | Top-level scope of the applicable session state |
| Private | <code>$private:x</code> or `Private` option | Item accessible only in the defining scope, hidden from child lookups |
| Numbered scope | <code>Get-Variable -Scope 0</code>, <code>-Scope 1</code> | 0 is current, 1 is parent, 2 is grandparent, etc., where available |

**Scope is not the OS environment.** A function creating a child scope still runs in the same process and can modify <code>$env:NAME</code> for the current process.

### 3.2. Reading from Parent Does Not Mean Assigning Mutates Parent

~~~powershell
$Color = 'blue'

& {
    Write-Output "Đọc từ con trước gán: $Color"
    $Color = 'red'
    Write-Output "Đọc từ con sau gán: $Color"
}

Write-Output "Ở scope gọi: $Color"
~~~

Typical output:

~~~text
Đọc từ con trước gán: blue
Đọc từ con sau gán: red
Ở scope gọi: blue
~~~

PowerShell performs *scope lookup* on reads; assigning without a scope modifier inside the child creates a child-scoped variable, **shadowing** the parent's same-named value.

### 3.3. Reading vs. Mutating a Referenced Object

Suppose the parent holds a mutable object:

~~~powershell
$State = [pscustomobject]@{ Count = 0 }

& {
    $State.Count = 5
}

Write-Output "Count=$($State.Count)"
~~~

Within the same runspace sharing the object reference, the property can become <code>5</code> in the caller's scope. This **does not** prove that reassigning <code>$State = ...</code> in the child would replace the parent variable. You mutated **the object's contents** that the parent variable points to.

To avoid unintended side effects, pass immutable data or appropriate copies and return results explicitly; PowerShell scopes do not automatically deep-copy objects read from parent scopes.

### 3.4. Scopes Depend on How Code Is Invoked

PowerShell has multiple execution boundaries:

- Calling functions and scripts with the call operator <code>&</code> typically creates a child scope per PowerShell semantics.
- Dot-sourcing <code>. script.ps1</code> or <code>. { ... }</code> executes in the **current scope**.
- Modules maintain their own **session state/module scope**, so not every <code>$script:</code> is global.
- Background jobs, remote sessions, and runspaces are **larger execution boundaries than scopes** and do not automatically access arbitrary parent variables.

Practical tip: before reaching for <code>$global:</code> to fix a "variable not visible" bug, check **how the script or function is being invoked**.

## 4. `$local:`, `$script:`, `$global:`, and Function Behavior

An example with colliding names:

~~~powershell
$global:Mode = 'global'

function Show-Mode {
    $local:Mode = 'local'
    Write-Output "Trong hàm (local): $Mode"
    Write-Output "Global từ hàm: $global:Mode"
}

Show-Mode
Write-Output "Sau hàm (global): $global:Mode"

Remove-Variable Mode -Scope Global -ErrorAction SilentlyContinue
~~~

In an isolated exercise session, this typically prints <code>local</code> inside the function and <code>global</code> when read through <code>$global:Mode</code>. **Do not** assign or delete globals directly in a session where running applications depend on a variable named <code>Mode</code>.

### 4.1. Global Does Not Mean "System-Wide Across Windows"

<code>$global:Mode</code> applies within its PowerShell session state. It does not synchronize to:

- Another PowerShell window already open.
- CMD, Git Bash, or a running Python process.
- A new child <code>pwsh</code> process spawned from the current one.
- Remote machines or background jobs automatically.

To pass a value to a child process, use **the environment** or an appropriate input/argument/file/IPC protocol. For cross-session persistence, use designed persistent configuration rather than assuming <code>$global:</code> persists.

### 4.2. Script Scope for File or Module State

Example inside a PowerShell script:

~~~powershell
$script:Total = 0

function Add-ItemCount {
    param([int]$Increment = 1)
    $script:Total += $Increment
}

Add-ItemCount -Increment 2
Add-ItemCount -Increment 3
Write-Output "Total=$script:Total"
~~~

When these lines share **the same script/module session state**, functions can use <code>$script:Total</code> to update shared state within that boundary.

Still, this is **mutable shared state**. In libraries or team automation, returning values via outputs and parameters is easier to test and less conflict-prone than storing everything in <code>$script:</code>.

### 4.3. `$script:` Does Not Automatically Appear in Another Script

Two separate files invoked normally have distinct script scopes. A <code>$script:Total</code> inside a module is not automatically the same variable as <code>$script:Total</code> in the script calling that module.

To exchange data across boundaries, use parameters, returned objects, exported module commands/variables, or defined protocols—never assume matching names share memory.

## 5. Dot-Sourcing and the Call Operator: Same Code, Different Scope

The distinction between **running** a script and **loading it into the current scope** is crucial.

| Form | Practical Meaning |
| --- | --- |
| <code>& './configure.ps1'</code> | Runs the target script; its regular variables do not leak into the caller |
| <code>. './configure.ps1'</code> | Dot-source; executes in the **current scope**, so new variables/functions persist in the caller |
| <code>& { ... }</code> | Runs a script block in a typical child scope |
| <code>. { ... }</code> | Executes a script block in the current scope |

### 5.1. Experiment with Script Blocks Without Writing Files

~~~powershell
$LessonCounter = 10

& {
    $LessonCounter = 20
}
Write-Output "Sau call operator: $LessonCounter"

. {
    $LessonCounter = 30
}
Write-Output "Sau dot-sourcing: $LessonCounter"
~~~

Typical output:

~~~text
Sau call operator: 10
Sau dot-sourcing: 30
~~~

With <code>&</code>, assignment in the child scope leaves the caller's local variable unchanged. With <code>. { ... }</code>, code runs in the **current scope**, updating the caller's variable directly.

### 5.2. Dot-Sourcing Can Have Broad Side Effects

When you dot-source someone else's file, every statement runs in your current scope:

- It can define or overwrite functions, aliases, or variables.
- It can alter the process environment via <code>$env:</code>.
- It can change session state, load modules, or instantiate objects.
- It can perform I/O, edit files, make network calls, or run native executables.

Therefore, only dot-source **trusted and reviewed** code. Never dot-source a path derived from untrusted input to "load config"; if you only need data, use a data format and a proper parser.

### 5.3. Compared to Bash: `source` and `export` Are Different Mechanisms

In Bash, <code>source file</code> executes code in the current shell and <code>export NAME=value</code> exports a variable into child environments. In PowerShell, **dot-sourcing** also runs in the current scope, yet <code>$env:NAME</code> is an environment variable while <code>$name</code> remains solely a PowerShell variable.

Conceptual comparison:

| Bash | PowerShell |
| --- | --- |
| <code>name=value</code> | <code>$name = 'value'</code> |
| <code>export NAME=value</code> | <code>$env:NAME = 'value'</code> |
| <code>source ./setup.sh</code> | <code>. ./setup.ps1</code> |
| <code>bash ./job.sh</code> | <code>pwsh -File ./job.ps1</code> (spawns a new process) |
| <code>./job.sh</code> runs in a subshell per shell model | <code>& ./job.ps1</code> runs the script in the existing PowerShell with a script scope |

This is a **conceptual comparison**, not a one-to-one translation of every Bash rule into PowerShell. PowerShell command pipelines carry **objects** between cmdlets, whereas Bash pipelines typically connect **byte streams**.

## 6. `Private` and `AllScope`: Controlling Visibility in the Scope Tree

<code>Private</code> and <code>AllScope</code> control item visibility within the **PowerShell scope hierarchy**. They are neither Windows ACL permissions nor data encryption mechanisms.

### 6.1. `Private` Is Not the Same as `Local`

~~~powershell
& {
    $local:VisibleToChild = 'yes'
    $private:HiddenFromChild = 'no'

    Write-Output "Owner: $HiddenFromChild"

    & {
        Write-Output "Child local lookup: $VisibleToChild"
        Write-Output "Child private lookup: <$HiddenFromChild>"
    }
}
~~~

A child scope can look up to its parent to read normal local variables like <code>VisibleToChild</code>; however, a variable marked <code>Private</code> in the parent is hidden from normal child scope lookup.

| Kind | Where Defined | Visible to Child Scopes? |
| --- | --- | --- |
| Standard local | Current scope | Generally readable via parent lookup |
| Private | Current scope with Private option | Not found via child scope lookup |
| Global | Global scope of session state | Generally accessible within the same session state |
| Script | Appropriate script/module scope | Functions in the same script/module can access via modifier |

**`Private` does not protect passwords** from memory dumps, debuggers, logs, or privileged processes reading session state. Protecting secrets requires OS protections, vaults, and real access controls.

### 6.2. `AllScope` Is a Variable Option, Not `$allScope:` Syntax

~~~powershell
& {
    New-Variable -Name LessonShared -Value 1 -Option AllScope -Scope Local

    & {
        $LessonShared = 2
        Write-Output "Inside child: $LessonShared"
    }

    Write-Output "Back in owner: $LessonShared"
}
~~~

A variable with the <code>AllScope</code> option is propagated into child scopes under PowerShell rules, so child changes can affect the owner's item. However, **AllScope does not cross processes, remote sessions, or runspaces**.

Other variable options such as <code>ReadOnly</code>/<code>Constant</code> restrict modification inside the session; they do not persist items, share them with native executables, or store secrets securely.

## 7. `Get-Variable` and `Set-Variable`: Inspecting and Writing the Exact Scope

### 7.1. Scope `0` and Scope `1` Are Relative

~~~powershell
$LessonColor = 'blue'

& {
    $LessonColor = 'red'

    Get-Variable -Name LessonColor -Scope 0 |
        Select-Object Name, Value

    Get-Variable -Name LessonColor -Scope 1 |
        Select-Object Name, Value
}
~~~

<code>Scope 0</code> is current, <code>Scope 1</code> is parent, <code>Scope 2</code> is grandparent when present. In this scope tree, the two values are typically <code>red</code> and <code>blue</code>.

Caution: a function called from different contexts may have a **different scope 1**. Never hardcode "scope 1 is always global" or mutate numeric parent scopes inside a library that does not control its caller context.

### 7.2. Explicitly Writing to a Parent Scope

~~~powershell
$LessonCounter = 1

& {
    Set-Variable -Name LessonCounter -Value 10 -Scope 1
}

Write-Output "Caller value: $LessonCounter"
~~~

Unlike an unqualified assignment in a child scope, <code>Set-Variable -Scope 1</code> explicitly writes into the parent. To avoid side effects, **returning a result** is usually easier to test:

~~~powershell
function Add-Ten {
    param([int]$Value)
    return ($Value + 10)
}

$LessonCounter = Add-Ten -Value $LessonCounter
~~~

### 7.3. Never Log All of `Get-Variable` When Sensitive Data Exists

~~~powershell
Get-Variable -Name LessonCounter -ErrorAction SilentlyContinue
Get-Variable -Scope Local | Select-Object -First 10 Name, Value
~~~

These cmdlets help with debugging, but a session can hold tokens, credentials, and sensitive objects. Never dump raw <code>Get-Variable</code>, <code>Get-ChildItem Env:</code>, or full session state into shared logs.

### 7.4. Avoid Automatic Variable Names

<code>$PID</code>, <code>$PSVersionTable</code>, <code>$Error</code>, <code>$?</code>, and <code>$LASTEXITCODE</code> have reserved roles. Some are read-only or updated automatically by the runtime. Choose distinct names like <code>$workerPid</code>, <code>$buildResult</code>, or <code>$lastToolCode</code> for application state.

## 8. Functions, Parameters, Loops, and Reference Objects

### 8.1. Use Parameters and Outputs Instead of Globals

~~~powershell
function Get-DiscountedPrice {
    param(
        [decimal]$Price,
        [decimal]$Rate
    )

    $discount = $Price * $Rate
    return ($Price - $discount)
}

$final = Get-DiscountedPrice -Price 100 -Rate 0.20
Write-Output "Final price: $final"
~~~

The function never touches <code>$global:Price</code>; local calculation variables stay internal, and the caller receives explicit output.

### 8.2. `if`/`for`/`foreach` Do Not Create Their Own Function-Like Scope

~~~powershell
$LessonState = 'before'

if ($true) {
    $LessonState = 'after'
}

Write-Output "State: $LessonState"
~~~

The typical result is <code>after</code>. Curly braces alone do not imply a child scope. However, a script block invoked by **a cmdlet** may have its own scope semantics depending on the API; do not assume every script block behaves identically.

### 8.3. Reading a Parent Object Can Mutate Its Properties

~~~powershell
$State = [pscustomobject]@{ Count = 0 }

& {
    $State.Count = 5
}

Write-Output "Count=$($State.Count)"
~~~

When the child sees **the same object reference**, mutating a property updates what the caller sees. This differs from **reassigning the variable** <code>$State = ...</code> in the child scope, which creates a local variable shadowing the parent.

To avoid side effects, pass copies or immutable values by design, or return new objects; child scopes do not deep-copy parent objects on lookup.

### 8.4. Closures with `GetNewClosure()`

~~~powershell
function New-Accumulator {
    $total = 0

    $block = {
        param([int]$increment)
        $total += $increment
        $total
    }

    return $block.GetNewClosure()
}

$accumulate = New-Accumulator
& $accumulate 2
& $accumulate 3
~~~

<code>GetNewClosure()</code> captures variables from the current context into a closure. **Closures are not automatically shared across child processes**; passing script blocks/values to jobs or remoting follows separate rules.

### 8.5. Function Output Can Consist of Multiple Objects

~~~powershell
function Get-Three {
    1
    2
    return 3
}

$result = @(Get-Three)
Write-Output "Count=$($result.Count)"
~~~

PowerShell uses the **success output stream**, so <code>return</code> does not erase objects emitted earlier. Never use <code>Write-Output</code> for logging inside a function meant to return a single object; use <code>Write-Verbose</code> or an appropriate diagnostic stream.

## 9. Module Scope: `$script:` Inside a Module Is Not the Caller's `$script:`

A PowerShell module maintains its own session state. A function exported from a module normally executes within that module's session state, where <code>$script:</code> refers to state shared **inside the module**, not a same-named variable in the caller's script file.

~~~mermaid
flowchart TD
    A["PowerShell caller"] --> B["Import-Module"]
    B --> C["Module session state"]
    C --> D["Internal $script:Count"]
    C --> E["Exported function Add-Count"]
    E --> D
    A -.->|"Not the same variable"| F["Caller's $script:Count"]
~~~

### 9.1. Module Example with Private State

If you create a <code>LessonTools.psm1</code> file **inside a trusted test directory**, its contents might be:

~~~powershell
$script:Count = 0

function Add-LessonCount {
    param([int]$Amount = 1)
    $script:Count += $Amount
    return $script:Count
}

function Get-LessonCount {
    return $script:Count
}

Export-ModuleMember -Function Add-LessonCount, Get-LessonCount
~~~

From the caller:

~~~powershell
Import-Module './LessonTools.psm1' -Force
Add-LessonCount -Amount 2
Get-LessonCount
~~~

The caller receives the exported API functions. The module's <code>$script:Count</code> does not become a variable of the same name in the caller.

### 9.2. A Module Can Still Affect the Process Environment Despite Isolated State

A module that modifies <code>$env:LESSON_FLAG</code> alters the environment of the **PowerShell process hosting the module**. Other modules in the same process can read that value, even though they cannot access the module-private <code>$script:Count</code> via normal variable lookup.

Prefer exported functions, parameters, and config objects for module interfaces; avoid implicitly mutating <code>$global:</code> or <code>$env:</code>.

## 10. The `Env:` Provider Is Not Local/Script Scope

~~~powershell
Get-PSDrive -Name Env
Get-ChildItem Env: | Select-Object -First 10 Name, Value
~~~

<code>Env:</code> provides access to environment variables **of the current PowerShell process**. These are not regular PowerShell variables partitioned into <code>Local</code>, <code>Script</code>, and <code>Global</code>.

### 10.1. `$env:` and `EnvironmentVariableTarget.Process`

~~~powershell
$env:LESSON_SCOPE_DEMO = 'one'

[Environment]::SetEnvironmentVariable(
    'LESSON_SCOPE_DEMO',
    'two',
    'Process'
)

Write-Output $env:LESSON_SCOPE_DEMO
Remove-Item Env:LESSON_SCOPE_DEMO -ErrorAction SilentlyContinue
~~~

Both <code>$env:</code> syntax and the `Process` API target act on the **current process's** environment. They do not directly modify persistent User/Machine environments.

Run this only with an unused variable name in a test session. If the variable already exists, save and restore its original value.

### 10.2. Environment Variables Are Passed as Strings

~~~powershell
$BuildNumber = 42
$env:LESSON_BUILD_NUMBER = [string]$BuildNumber

Write-Output $BuildNumber.GetType().Name
Write-Output $env:LESSON_BUILD_NUMBER.GetType().Name

Remove-Item Env:LESSON_BUILD_NUMBER
~~~

A PowerShell variable can hold an <code>Int32</code> object; an environment variable is typically a <code>String</code>. A native child does not receive the PowerShell object reference or methods. Structured data should be passed via JSON, argv, files, or stdin and parsed explicitly.

### 10.3. Case Sensitivity on Windows vs. Unix

On Windows, environment variable names are generally case-insensitive (<code>Path</code> and <code>PATH</code> normally refer to the same variable). On Linux/macOS, names are case-sensitive; <code>PATH</code> and <code>Path</code> can be two distinct variables.

When PowerShell runs cross-platform, use the exact casing expected by the tool and OS. Do not assume <code>$env:Path</code> on Linux modifies the Unix executable search path.

### 10.4. Empty vs. Unset Differs by PowerShell Version

PowerShell versions differ in whether assigning an empty string keeps an empty variable or deletes it. When you truly intend to **remove** a variable, do so explicitly:

~~~powershell
Remove-Item Env:LESSON_TMP_NAME -ErrorAction SilentlyContinue
~~~

If you must distinguish unset from empty, test on PS 5.1/7+ and the target OS; do not rely solely on <code>$env:NAME -eq ''</code>.

## 11. Process Boundary: What Variables Reach a Native Child?

When PowerShell spawns an executable or another PowerShell process, the OS/launcher normally provides an environment block **inherited from the parent** unless explicitly overridden.

### 11.1. `$env:` Propagates; `$variable` Does Not Become Environment

In PowerShell on Windows:

~~~powershell
$LessonOnly = 'PowerShell variable'
$env:LESSON_CHILD_ENV = 'from-parent'

cmd.exe /d /c 'echo Child sees %LESSON_CHILD_ENV%'

Remove-Item Env:LESSON_CHILD_ENV
~~~

The child CMD prints <code>from-parent</code>, yet has no environment variable named <code>LessonOnly</code> simply because the parent holds <code>$LessonOnly</code>. Channels for passing data to children include environment, command-line arguments, stdin, files, or IPC per contract.

### 11.2. An Already-Running Child Does Not Auto-Update from Parent

~~~text
T0  Parent environment: MODE=old
T1  Child #1 spawned, receives MODE=old
T2  Parent changes MODE=new
T3  Child #1 still keeps MODE=old
T4  Child #2 spawned, receives MODE=new
~~~

The parent updating a variable at T2 does not update existing children, and a child modifying its own environment does not propagate back to the parent.

### 11.3. `Start-Process` and the Child's Environment

<code>Start-Process</code> launches processes with various options. Newer PowerShell 7 releases support explicit environment overrides; Windows PowerShell 5.1 does not necessarily provide the same parameter set.

~~~powershell
$PSVersionTable.PSVersion
Get-Command Start-Process -Syntax
~~~

If a child needs an isolated environment, prefer a launcher API supporting an explicit environment block when the version supports it. If temporarily mutating the parent's <code>$env:</code> before spawning a child, account for **concurrency**: another child spawned during that window could pick up the temporary setting.

### 11.4. A New `pwsh` Is a New Process

~~~powershell
# Run only when the pwsh executable exists on the host:
pwsh -NoProfile -Command '$PSVersionTable.PSVersion'
~~~

A child <code>pwsh</code> does not inherit <code>$global:MyVar</code> across PowerShell scopes, though it can inherit <code>$env:MY_VAR</code>. On Windows PowerShell 5.1, the executable is normally <code>powershell.exe</code>, not <code>pwsh</code>.
## 12. On Windows: Process, User, and Machine Are Not PowerShell Scopes

On Windows, environment variables can be read/set by target:

- **Process:** environment block of the current process.
- **User:** persistent environment configuration for the user account.
- **Machine:** persistent machine-wide environment configuration, usually requiring administrative privileges to edit.

They **do not correspond** to <code>$local:</code>, <code>$script:</code>, and <code>$global:</code>:

| Concept | Layer | Example |
| --- | --- | --- |
| Local scope | PowerShell session state | <code>$local:Name</code> |
| Script scope | PowerShell script/module state | <code>$script:Name</code> |
| Global scope | PowerShell session state | <code>$global:Name</code> |
| Process environment | OS process | <code>$env:NAME</code> |
| User environment | Windows environment configuration | <code>GetEnvironmentVariable('NAME','User')</code> |
| Machine environment | Windows environment configuration | <code>GetEnvironmentVariable('NAME','Machine')</code> |

### 12.1. Reading the Right Target

~~~powershell
$name = 'Path'

[pscustomobject]@{
    Process = [Environment]::GetEnvironmentVariable($name, 'Process')
    User    = [Environment]::GetEnvironmentVariable($name, 'User')
    Machine = [Environment]::GetEnvironmentVariable($name, 'Machine')
}
~~~

This is a **read-only** inspection on Windows. The Process value may already combine and modify OS/launcher paths, whereas User and Machine reflect stored per-target settings. Never take the Process string and write it back to User to "sync," as that duplicates Machine entries or drops variable references.

### 12.2. Writing User/Machine Is a Persistent Change

~~~powershell
# API illustration ONLY, do not run in exercises:
# [Environment]::SetEnvironmentVariable('MY_TOOL_HOME', 'C:\Tools', 'User')
# [Environment]::SetEnvironmentVariable('MY_TOOL_HOME', 'C:\Tools', 'Machine')
~~~

On Windows, writing User/Machine updates Registry configuration, yet **does not automatically update the Process environment** of open PowerShell windows, CMD consoles, IDEs, or running Windows services.

On Linux/macOS, .NET's `User`/`Machine` targets **do not share Windows Registry semantics**, and must not be relied upon for cross-platform persistent environment storage. Persistent settings there depend on shell startup files, service managers, launch systems, and OS policy.

### 12.3. `WM_SETTINGCHANGE` Is a Notification, Not a Command Updating Every Process

Some Windows tools broadcast <code>WM_SETTINGCHANGE</code> with an <code>Environment</code> payload after editing environment settings. An application or launcher with a message loop **may** listen and refresh its configuration.

However:

- Broadcasting the notification **does not copy** new values into the environment blocks of all running processes.
- Not every console process, service, or worker has a corresponding message loop.
- An app may receive the message yet **lack logic** to reload its environment.
- New processes spawned from a **refreshed launcher** see the new values; children of an older launcher may still inherit the old values.

Therefore, "I just edited User PATH so every open PowerShell tab sees it immediately" is false.

### 12.4. `setx` in CMD Also Does Not Update the Current Shell

~~~cmd
REM Illustration only, do not run:
REM setx MY_TOOL_HOME "C:\Tools"
~~~

<code>setx</code> saves variables persistently, while an **already running** CMD/PowerShell keeps its existing process environment. In particular, never blindly run <code>setx PATH "%PATH%;C:\Tools"</code>: CMD's current `PATH` blends User and Machine values and writing it into User scope pollutes it, with additional risks of truncation or expansion issues depending on version.

## 13. `Start-Job`, `ThreadJob`, and Runspaces: Different Boundaries from Scopes

**A child scope** and **a PowerShell job** are not the same thing. Jobs have distinct execution models and data-passing mechanisms.

### 13.1. `Start-Job` Typically Runs Out-of-Process

~~~powershell
$LessonName = 'worker-A'
$env:LESSON_JOB_MODE = 'demo'

$job = Start-Job -ScriptBlock {
    param([string]$Name)

    [pscustomobject]@{
        Name        = $Name
        ProcessId   = $PID
        Environment = $env:LESSON_JOB_MODE
    }
} -ArgumentList $LessonName

Wait-Job -Job $job | Out-Null
Receive-Job -Job $job
Remove-Job -Job $job

Remove-Item Env:LESSON_JOB_MODE -ErrorAction SilentlyContinue
~~~

This exercise uses only test values and returns an object. <code>Start-Job</code> normally creates work in a **separate PowerShell process**, which can inherit the Process environment from its launcher, yet **does not share scope variables or live object references** with the parent PowerShell.

- <code>-ArgumentList</code> passes parameters intentionally.
- <code>Wait-Job</code> waits for job completion at the PowerShell job level.
- <code>Receive-Job</code> retrieves job output and records.
- <code>Remove-Job</code> cleans up the job record after collecting results.

Never assume <code>$job.Id</code> is an OS PID. The Job ID is a PowerShell job object identifier, distinct from <code>$PID</code> inside the worker and from OS process handles.

### 13.2. `$using:` Accesses Caller Values in Supported Contexts

~~~powershell
$LessonPrefix = 'RUN'

$job = Start-Job -ScriptBlock {
    Write-Output "$using:LessonPrefix-$PID"
}

Wait-Job $job | Out-Null
Receive-Job $job
Remove-Job $job
~~~

<code>$using:</code> is supported by PowerShell in certain remoting/job/parallel contexts to reference values from the caller. It is **not** a scope modifier replacing <code>$global:</code> for functions, nor is it **an OS environment variable**.

With out-of-process jobs and remoting, values are typically serialized/transferred by PowerShell; do not expect original mutable object references to remain shared two-way or preserve every method and type.

### 13.3. `Start-ThreadJob` Runs in a Thread/Runspace, Not a New Process

On PowerShell installations with the <code>ThreadJob</code> module, <code>Start-ThreadJob</code> runs background work in **another runspace inside the same process**. If the environment lacks this module, the example does not apply directly.

~~~powershell
# Run when Start-ThreadJob is available:
Get-Command Start-ThreadJob -ErrorAction SilentlyContinue

# Illustrative template:
# $job = Start-ThreadJob -ScriptBlock { $PID }
# Wait-Job $job | Out-Null
# Receive-Job $job
# Remove-Job $job
~~~

Distinguish:

- **PowerShell variables and functions:** each runspace has its own session state and scopes.
- **OS environment block:** because runspaces share **the same process**, changing the environment via OS process APIs affects all other runspaces in that process.
- **Shared objects:** a thread job may receive a reference to the same object via supported passing mechanisms, yet objects **are not automatically thread-safe**; explicit synchronization is required.

This is why you should never treat <code>$env:BUILD_MODE</code> as a "thread-job-local" variable if concurrent jobs in the same process write to it.

### 13.4. `ForEach-Object -Parallel` (PowerShell 7+) Uses Separate Runspaces

~~~powershell
# Applies only on PowerShell 7+ supporting -Parallel:
$multiplier = 2

1..3 | ForEach-Object -Parallel {
    $_ * $using:multiplier
}
~~~

Parallel script blocks run across managed runspaces; <code>$using:</code> accesses caller data in this context, which does not make concurrent mutations on shared objects safe.

Never share and increment a mutable hashtable or counter across multiple runspaces without proper synchronization.

## 14. Remoting: Local Scopes Do Not Automatically Exist Remotely

When using PowerShell Remoting, execution happens in a **remote session/process** with its own environment and configuration.

~~~powershell
# Illustration when remoting is configured and authorized:
# $localName = 'demo'
# Invoke-Command -ComputerName 'example-server' -ScriptBlock {
#     Write-Output $using:localName
#     Write-Output $env:COMPUTERNAME
# }
~~~

Conditions to account for:

- The remote machine has a different user account and process environment.
- Local <code>$global:Name</code> does not become global in the remote runspace.
- Remote <code>$env:PATH</code> is the **remote process** environment, not local PowerShell's `PATH`.
- <code>$using:</code> helps pass values in supported contexts, but data crossing remoting is typically **serialized**.
- Credentials and secrets should never be carelessly embedded in arguments, outputs, or remoting logs without security design.

A `PSSession` can retain state across invocations under remote session rules, yet that is **remote session state**, not a global variable shared across all PowerShell processes on the server.

## 15. `PATH` and Program Selection: `$env:PATH` or `$PATH`?

### 15.1. PowerShell Variable vs. OS Environment `PATH`

In PowerShell:

~~~powershell
$PATH = 'only-a-PowerShell-variable'

Write-Output "PS variable PATH: $PATH"
Write-Output "OS environment PATH: $env:PATH"
~~~

Assigning a normal <code>$PATH</code> variable **does not alter** the OS environment `PATH` used by native executables and launchers. To modify the process environment, use <code>$env:PATH</code> or the `Process` target; never confuse them because of the shared word `PATH`.

In real sessions, **do not** print the entire `PATH` value to shared logs if it reveals internal paths or sensitive environment details.

### 15.2. `Get-Command` Follows PowerShell Rules

~~~powershell
Get-Command git -ErrorAction SilentlyContinue

# On Windows:
where.exe git
~~~

<code>Get-Command</code> resolves cmdlets, functions, aliases, scripts, or native executables per PowerShell lookup rules. <code>where.exe</code> searches files per Windows program lookup rules and does not reflect every PowerShell command type.

In Windows PowerShell, bare <code>where</code> without <code>.exe</code> is usually an alias for <code>Where-Object</code>, not the executable finder.

### 15.3. Updating `PATH` Does Not Replace Paths Cached by Apps

An IDE or service may cache the absolute path of a compiler or SDK at startup. Even if the process later receives a new `PATH`, the app **does not necessarily re-resolve** the tool or switch binary versions. Check the actual command invoked, app settings, and reload/restart behavior, not just Registry `PATH`.

## 16. Profiles and Persistent Configuration Do Not Mean Global Scope

PowerShell supports **profile scripts** loaded per host/user and startup mode. A profile can define variables, functions, aliases, module imports, or update <code>$env:</code> for the **starting PowerShell process**.

~~~powershell
$PROFILE
$PSVersionTable.PSVersion
$Host.Name
~~~

### 16.1. `$PROFILE` Is a Profile File Path, Not a Persistent Variable Store

<code>$PROFILE</code> reports the profile location for the current host/user. A profile is an **initialization script** executed at startup when enabled, not a database where PowerShell auto-saves every <code>$global:</code> assignment.

If a session executes:

~~~powershell
$global:LessonFlag = 'on'
~~~

that **does not edit the profile file**, write User/Machine registry entries, or update other running PowerShell sessions.

### 16.2. `-NoProfile` Excludes Profile Effects in Many Workflows

~~~powershell
# When pwsh is available:
pwsh -NoProfile -Command '$PSVersionTable.PSVersion'

# On Windows PowerShell:
powershell.exe -NoProfile -Command '$PSVersionTable.PSVersion'
~~~

In CI and reproducible scripts, <code>-NoProfile</code> avoids depending on personal profiles. Yet <code>-NoProfile</code> does not strip the environment inherited from the launcher. <code>$env:</code> still receives values set by the parent.

### 16.3. Variables Meant to Persist Across Sessions Must Be Managed Explicitly

When persistent configuration is needed:

- On Windows, use User/Machine environment settings with proper authorization and rollback **when an environment variable is truly required**.
- For application settings, use config files or secret stores per policy.
- For interactive PowerShell ergonomics, profiles fit well, but CI should not depend on personal profiles.
- For a specific job, passing parameters or setting environment variables **at the launcher/job level** is often clearest with minimal side effects.

## 17. Temporarily Modifying the Environment and Restoring State Properly

Changing the process environment inside a function does not roll back when the function returns. When temporary edits are required to run a native tool, wrap them in <code>try/finally</code> and track **whether the variable existed beforehand**.

### 17.1. Pattern Without Modifying Real `PATH`: Using a Test Variable

~~~powershell
$name = 'LESSON_TEMP_MODE'
$existed = Test-Path "Env:$name"

$previous = if ($existed) {
    [Environment]::GetEnvironmentVariable($name, 'Process')
}
else {
    $null
}

try {
    [Environment]::SetEnvironmentVariable($name, 'temporary', 'Process')

    Write-Output "Inside: $env:LESSON_TEMP_MODE"

    # Invoke verified native executable here if needed.
}
finally {
    if ($existed) {
        [Environment]::SetEnvironmentVariable($name, $previous, 'Process')
    }
    else {
        Remove-Item "Env:$name" -ErrorAction SilentlyContinue
    }
}
~~~

This restoration handles a single variable name. In PowerShell sessions running concurrent threads/runspaces, another thread can still observe the temporary value and hit a race condition. Nor is <code>finally</code> guaranteed to execute if the OS forcibly kills the process.

### 17.2. If You Must Temporarily Modify Process `PATH`

~~~powershell
$originalPath = $env:PATH

try {
    $trustedDir = 'C:\Tools\Trusted'

    if (-not (Test-Path -LiteralPath $trustedDir -PathType Container)) {
        throw "Trusted tool directory does not exist: $trustedDir"
    }

    $env:PATH = "$trustedDir;$originalPath"

    # Run executable only after verifying source and version.
    # & 'C:\Tools\Trusted\my-tool.exe' --version
}
finally {
    $env:PATH = $originalPath
}
~~~

This example targets Windows and **does not touch User/Machine `PATH`**. The directory name <code>C:\Tools\Trusted</code> is illustrative; <code>Test-Path</code> checks existence only, **not content trustworthiness** or safe permissions.

### 17.3. Never Use Environment Variables as Locks for Parallel Jobs

Inside one process with multiple runspaces or threads, modifying the same <code>$env:NAME</code> across workers causes races. Pass input parameters, immutable data, or explicit per-process environments at spawn instead of having workers mutate process-wide variables and restore them.

## 18. Other Confusions: Location, Automatic Variables, and Preference Variables

### 18.1. `$PWD` Is Not Synonymous with `$env:PWD`

In PowerShell:

~~~powershell
Get-Location
$PWD
$env:PWD
~~~

<code>$PWD</code> is an automatic variable holding **PowerShell's current provider location**. <code>$env:PWD</code> is simply an environment variable named <code>PWD</code> if one happens to exist. On Windows, that environment variable is not guaranteed to match PowerShell's location.

When a native child needs a specific working directory, configure process startup properly; exporting <code>$env:PWD</code> alone is not a portable guarantee of the child's working directory.

### 18.2. Preference Variables Have Scope, Not Environment Scope

Variables such as <code>$ErrorActionPreference</code>, <code>$VerbosePreference</code>, or <code>$ProgressPreference</code> are PowerShell variables controlling cmdlet behavior under session/scope rules. Native executables do not automatically read them from the environment.

~~~powershell
& {
    $ErrorActionPreference = 'Stop'
    Write-Verbose 'example' -Verbose
}
~~~

A local assignment in a child scope is not equivalent to setting <code>$env:ErrorActionPreference</code>. When invoking external tools, capture exit codes and logs per the tool's protocol.

### 18.3. `$?` Differs from `$LASTEXITCODE`

In PowerShell, <code>$?</code> reports PowerShell's success status of the most recent command; <code>$LASTEXITCODE</code> typically holds the exit code of the most recent native executable or PowerShell script invoked accordingly.

~~~powershell
# Windows example:
cmd.exe /d /c 'exit /b 7'
$nativeExitCode = $LASTEXITCODE

Write-Output "Native exit code: $nativeExitCode"
~~~

**Copy the code immediately after invoking the native executable** rather than assuming it stays associated with the command you want to check. A cmdlet like <code>Write-Output</code> does not simply produce a native exit code, and native error handling also depends on PowerShell version and preferences.

### 18.4. `$PID` Is Not the PID of Every Job or Child Process

<code>$PID</code> is the process ID of the PowerShell process executing the code. A <code>Start-Job</code> running out-of-process has its own PID. A thread job in the same process shares the PID, yet has a different runspace and variable scopes.

Never pass a PowerShell Job ID as an OS process ID, and never mistake a child scope for a child process.
## 19. Diagnostic Table: Where Did the Variable "Disappear"?

| Symptom | Possible Cause | How to Verify Properly |
| --- | --- | --- |
| Function reads parent variable, yet assigning leaves parent unchanged | Child reads parent; assignment shadows locally | Inspect with <code>Get-Variable -Scope 0/1</code> |
| Script run via `&` defines a variable caller cannot see | Separate script scope | Compare with dot-sourcing in a test session |
| After dot-sourcing, caller gains new variables/functions | Code ran in caller's scope | Check how <code>. file.ps1</code> was called |
| <code>$global:Name</code> exists in tab A, missing in tab B | Global scope is per-session, not OS-wide | Check process/session boundaries and IPC |
| Module function uses <code>$script:Name</code> while caller sees another value | Separate module session state | Inspect module, exported API, and caller scope |
| <code>$private:Name</code> missing inside child function | Private visibility | Read in owning scope vs. from child |
| AllScope variable updates parent too | Shared AllScope item | Inspect <code>Get-Variable</code> and options |
| Native executable cannot see <code>$ProjectMode</code> | Not an environment variable | Check <code>$env:PROJECT_MODE</code>, argv, or stdin |
| Native child sees stale environment | Child spawned before edit or launcher overrode | Read env inside the actual child/launcher |
| Process A changes <code>$env:X</code>, running process B unchanged | Separate environment blocks | Check PIDs and launch timestamps |
| User `PATH` updated, current shell still keeps old `PATH` | Registry config vs. Process env | Compare Process/User/Machine targets |
| Newly opened PowerShell keeps old `PATH` | Terminal/IDE/runner launcher holds stale env | Identify actual parent/launcher process |
| <code>Start-Job</code> cannot see <code>$LocalVar</code> | Job typically runs in separate process | Pass via <code>-ArgumentList</code> or <code>$using:</code> |
| ThreadJob lacks caller's PowerShell variables | Separate runspace/session state | Pass parameters; design isolated state |
| Two thread jobs interfere via <code>$env:X</code> | Shared process environment | Do not use env for thread-local state |
| Remote command misses local `PATH` | Remote machine has its own environment | Check env inside the remote session |
| <code>$env:Path</code> differs from <code>$env:PATH</code> on Linux | Case-sensitive OS environment | Use the runtime's exact casing |
| <code>$PATH</code> changed yet tool still not found | Updated PowerShell variable, not OS `PATH` | Inspect <code>$env:PATH</code> and <code>Get-Command</code> |
| <code>where.exe</code> and <code>Get-Command</code> differ | Different lookup rules | Check aliases/functions/cmdlets/natives |
| Pipeline returns more objects than expected | Function wrote logs to success stream | Check <code>Write-Output</code> vs. <code>Write-Verbose</code> |
| Debug script leaks secrets | Broad dump of env/variables/xtrace/logs | Read/display non-sensitive names only |
| Function sets env then returns, yet env remains changed | Function scope does not roll back process env | Use <code>try/finally</code> with saved original state |
| Child CMD/PowerShell returns nonzero yet caller sees 0 | Checked status too late or mixed with cmdlet status | Save <code>$LASTEXITCODE</code> right after native call |

### 19.1. Ten Steps to Pinpoint a Scoping Issue

1. **Identify name and syntax**: <code>$name</code>, <code>$script:name</code>, <code>$global:name</code>, or <code>$env:NAME</code>?
2. **Identify PowerShell version/OS**: Windows PowerShell 5.1, PowerShell 7+, Windows, Linux, or macOS?
3. **Identify process/runspace**: same PowerShell session, or a <code>Start-Job</code>, <code>ThreadJob</code>, remote session, or other executable?
4. **Identify invocation mechanism**: function, <code>&</code>, dot-source, imported module, or script block?
5. **Inspect scopes directly** with <code>Get-Variable -Scope</code> for PowerShell variables.
6. **Inspect the exact process environment** with <code>$env:</code> or the `Process` target for environment variables.
7. **On Windows with persistent config**, compare User/Machine against Process without assuming equality.
8. **If native tools are involved**, verify executable path, command resolution, quoting, and exit codes.
9. **If code runs concurrently**, look for shared mutable state, process-wide env edits, or racy object references.
10. **Reproduce in an isolated test session/job** without dumping secrets, modifying Machine `PATH`, or restarting services blindly.

## 20. Exercises with Guided Answers

The following exercises are designed to run in an **isolated test PowerShell session**. Examples writing/removing environment variables use only names prefixed with <code>LESSON_</code>; if a name already exists, save and restore its original value instead of overwriting and deleting it.

### Exercise 1. Parent and Child Scope on Variable Assignment

~~~powershell
$LessonX = 'A'
& {
    Write-Output $LessonX
    $LessonX = 'B'
    Write-Output $LessonX
}
Write-Output $LessonX
~~~

**Question:** what are the three lines in order?

**Answer:** typically <code>A</code>, <code>B</code>, <code>A</code>. The child reads the parent before creating a local shadow, and local assignment does not modify the parent.

### Exercise 2. Does Dot-Sourcing Affect the Caller?

~~~powershell
$LessonX = 1
. { $LessonX = 5 }
$LessonX
~~~

**Answer:** typically <code>5</code>. Dot-sourcing executes the script block in the current scope.

### Exercise 3. Does `$global:` Cross to Another `pwsh`?

**Question:** in window A, <code>$global:BuildId = 100</code>. Will an already-open window B automatically see 100? Will a native executable spawned by A have an environment variable `BuildId`?

**Answer:** **neither happens automatically**. Global belongs to A's PowerShell session state, not the OS environment or IPC. To pass data to a child, pass arguments, stdin, files, or environment variables explicitly.

### Exercise 4. Why Did the `Private` Variable "Disappear"?

~~~powershell
& {
    $private:LessonSecretHint = 'inside'
    & { Write-Output "value=<$LessonSecretHint>" }
}
~~~

**Answer:** a `Private` item in the parent is hidden from child scopes. This is **not** secret security—only scope visibility.

### Exercise 5. Is `AllScope` Like `export`?

**Question:** does <code>New-Variable -Name X -Option AllScope ...</code> cause a child <code>cmd.exe</code> to receive an environment variable <code>X</code>?

**Answer:** no. `AllScope` applies to PowerShell child scopes, whereas a native child receives environment/arguments from the launcher.

### Exercise 6. Does `if` Create a Scope Like `& { }`?

~~~powershell
$LessonFlag = 'before'
if ($true) { $LessonFlag = 'after' }
$LessonFlag
~~~

**Answer:** typically <code>after</code>. An <code>if</code> block does not create a child scope like invoking a script block with <code>&</code> in the earlier example.

### Exercise 7. Can an Object Be Mutated via Reference?

~~~powershell
$LessonObj = [pscustomobject]@{ Value = 0 }
& { $LessonObj.Value = 9 }
$LessonObj.Value
~~~

**Answer:** it can be <code>9</code>, because a property on the same object reference was modified. This differs from reassigning a local variable, and does not imply objects are automatically shared across processes.

### Exercise 8. Does `$env:` Roll Back When a Function Returns?

~~~powershell
function Set-LessonMode {
    $env:LESSON_SAMPLE_MODE = 'on'
}
Set-LessonMode
$env:LESSON_SAMPLE_MODE
Remove-Item Env:LESSON_SAMPLE_MODE -ErrorAction SilentlyContinue
~~~

**Answer:** typically prints <code>on</code> after the function returns, because the environment is process-wide. Exiting a function scope **does not automatically revert** an environment variable.

### Exercise 9. PowerShell Variables and Environment Differ in Type

~~~powershell
$LessonNum = 10
$env:LESSON_NUM = [string]$LessonNum

$LessonNum.GetType().Name
$env:LESSON_NUM.GetType().Name

Remove-Item Env:LESSON_NUM -ErrorAction SilentlyContinue
~~~

**Answer:** one is numeric such as <code>Int32</code>; the environment value read back is <code>String</code>. Never pass PowerShell objects via env expecting types or references to survive.

### Exercise 10. Two Processes See Different Environments

A parent PowerShell spawns child A while <code>$env:MODE = 'old'</code>, then updates parent to <code>new</code> and spawns child B.

**Answer:** A typically keeps <code>old</code>, while B typically receives <code>new</code>. Sharing a machine or account does not synchronize environment blocks.

### Exercise 11. Is User `PATH` the Same as Process `PATH`?

~~~powershell
[Environment]::GetEnvironmentVariable('Path','User')
[Environment]::GetEnvironmentVariable('Path','Process')
~~~

**Question:** must the two values be identical?

**Answer:** no. Process `PATH` can be assembled from multiple sources and adjusted by the launcher/OS; User `PATH` is the persistent per-account Windows configuration.

### Exercise 12. Which Variables Does a Job Receive?

~~~powershell
$LessonMessage = 'hello'
$job = Start-Job -ScriptBlock {
    param($message)
    "Got: $message"
} -ArgumentList $LessonMessage

Wait-Job $job | Out-Null
Receive-Job $job
Remove-Job $job
~~~

**Answer:** the job receives <code>hello</code> via an explicit **argument**. You do not need <code>$global:LessonMessage</code>, nor should jobs rely on looking up parent process variables.

### Exercise 13. Is `ThreadJob` a New Process?

**Question:** if <code>Start-ThreadJob</code> runs in another thread/runspace, must <code>$PID</code> differ from the parent?

**Answer:** no. `ThreadJob` typically uses another runspace **within the same process**, so the PID can match while session state/scopes differ. Concurrent edits to process env across thread jobs cause races.

### Exercise 14. Is `$using:` an Environment Variable?

**Question:** does using <code>$using:Label</code> inside <code>Start-Job</code> expose <code>LABEL</code> in the environment to every external executable?

**Answer:** no. <code>$using:</code> transfers/references values in supported PowerShell job/remoting/parallel contexts. Native executables require their own environment/argv/stdin.

### Exercise 15. `$script:` in Module vs. Caller

**Question:** a module defines <code>$script:Count=2</code>. The caller also defines <code>$script:Count=100</code>. Are they definitely the same shared variable?

**Answer:** no. Modules have separate session states/module scopes. Communicate via the module API rather than assuming same-named variables share state.

### Exercise 16. `PATH` on Windows vs. Linux

**Question:** a PowerShell script on Linux assigns <code>$env:Path = '...'</code> expecting tool lookup to follow <code>PATH</code>. Why can this fail?

**Answer:** Unix environment names are case-sensitive; the OS and shells use <code>PATH</code>, not <code>Path</code>. On Windows, names are normally treated case-insensitively.

### Exercise 17. `Get-Command` Differs from `where.exe`

**Question:** why can <code>Get-Command tool</code> find a function while <code>where.exe tool</code> returns nothing?

**Answer:** `Get-Command` uses PowerShell's command lookup, whereas `where.exe` searches Windows executables/files by its own rules. Do not assume from one lookup that `PATH` is broken.

### Exercise 18. How Many Objects Does the Function Return?

~~~powershell
function Get-LessonResult {
    Write-Output 'log'
    return 42
}
@(Get-LessonResult).Count
~~~

**Answer:** typically <code>2</code>. <code>Write-Output</code> emitted a string to the success stream; <code>return 42</code> emitted the number too. Use <code>Write-Verbose</code> or a proper logging stream to avoid polluting data.

### Exercise 19. Why Not Edit Machine `PATH` to Fix One Test?

**Answer:** Machine `PATH` affects future processes and users, requires privileges, and introduces `PATH` hijacking/duplication risks. A test should use scoped Process env or a launcher passing an isolated environment to the child.

### Exercise 20. How Long Do Variables Exist?

**Question:** classify the lifetimes of these three values:

- <code>$local:X</code> inside a function.
- <code>$env:X</code> set inside a function.
- <code>[Environment]::SetEnvironmentVariable('X','v','User')</code> on Windows.

**Answer:** the first is scoped to the function; the second belongs to the PowerShell process environment and can affect children spawned afterward; the third updates persistent User configuration per the API without auto-updating running processes.
## 21. CI Scenario: Separating Scope Variables and Environment When Running Workers

Suppose a PowerShell CI pipeline checks a software package:

- Internal state uses <code>$script:RunCount</code>.
- A background job acts as a worker receiving a build environment name.
- A downstream native tool may require an environment variable.
- The pipeline must preserve exit status and avoid leaking environment changes to unrelated steps.
- The script must not edit User/Machine `PATH` or rely on the runner account's profile.

### 21.1. Diagram of Data Crossing Boundaries

~~~mermaid
flowchart TD
    A["PowerShell caller/runspace"] --> B["$script:RunCount: script state"]
    A --> C["$env:LESSON_BUILD_MODE: Process environment"]
    A -->|"Start-Job + -ArgumentList"| D["PowerShell worker process"]
    C -.->|"May be inherited"| D
    D --> E["Worker's own script scope and output objects"]
    E -->|"Receive-Job"| A
    A --> F["Validate result; return CI status"]
~~~

**Key distinctions:**

1. <code>$script:RunCount</code> does not serialize automatically into the job.
2. <code>-ArgumentList</code> is the explicit channel for passing the mode name; the worker receives it via <code>param(...)</code>.
3. Process environment may be **inherited when the worker starts**, but should not be the sole data channel when runners override environment settings.
4. The job returns records/objects; the caller must collect and validate them.
5. If the caller temporarily edits the environment, restoration belongs in <code>finally</code> on supported execution paths.

### 21.2. Complete Illustrative Script Without Registry Edits

~~~powershell
# Run in a test PowerShell session supporting Start-Job.
# LESSON_BUILD_MODE is used solely for this example.

$name = 'LESSON_BUILD_MODE'
$hadOriginal = Test-Path "Env:$name"
$oldValue = [Environment]::GetEnvironmentVariable($name, 'Process')

$script:RunCount = 0
$job = $null

try {
    $env:LESSON_BUILD_MODE = 'test'
    $requestedMode = 'test'
    $script:RunCount++

    $job = Start-Job -ScriptBlock {
        param([string]$ModeArgument)

        [pscustomobject]@{
            ModeArgument = $ModeArgument
            ModeFromEnv  = $env:LESSON_BUILD_MODE
            WorkerPID    = $PID
            Completed    = $true
        }
    } -ArgumentList $requestedMode

    Wait-Job -Job $job | Out-Null

    $results = @(Receive-Job -Job $job -ErrorAction Stop)

    if ($job.State -ne 'Completed') {
        throw "Worker job did not complete: $($job.State)"
    }

    if ($results.Count -ne 1 -or
        $results[0].ModeArgument -ne 'test' -or
        $results[0].Completed -ne $true) {
        throw 'Worker returned an invalid result'
    }

    Write-Output "Run count in caller script: $script:RunCount"
    $results | Select-Object ModeArgument, ModeFromEnv, WorkerPID
}
finally {
    if ($null -ne $job) {
        if ($job.State -eq 'Running') {
            Stop-Job -Job $job -ErrorAction SilentlyContinue
        }
        Remove-Job -Job $job -Force -ErrorAction SilentlyContinue
    }

    if ($hadOriginal) {
        [Environment]::SetEnvironmentVariable($name, $oldValue, 'Process')
    }
    else {
        Remove-Item "Env:$name" -ErrorAction SilentlyContinue
    }
}
~~~

**This is an educational example**, not a production CI runner. It invokes no real build tool, sets no timeout, has no retry logic, and coordinates no multi-worker pool. Checking <code>Completed</code> status is only one job lifecycle signal and **does not replace validating business errors and output contents**. If the script block can emit non-terminating errors, add a strategy to collect error records and enforce failure policies.

### 21.3. Why Not Have Every Worker Update `$global:RunCount`?

In an out-of-process <code>Start-Job</code>, each worker has its own PowerShell process and session state. Setting <code>$global:RunCount=100</code> inside a worker only modifies **that worker's** global scope, not the caller's.

Even with ThreadJobs/runspaces in the same process, PowerShell variables live in separate session states. A reliable pattern is having **each worker return a result** and letting the caller aggregate afterward:

~~~powershell
$counts = @(1, 2, 3)
$sum = ($counts | Measure-Object -Sum).Sum
Write-Output "Aggregated count=$sum"
~~~

This illustrates aggregation only; in multi-worker workflows, correlate each result with a job/task ID and completion status.

### 21.4. Why Still Pass Arguments When Environment Is Inherited?

- Arguments make the **input contract** explicit at the worker call site.
- Functions/workers become easier to test independently of the launcher's environment.
- Avoids reading stale environment variables from an unrefreshed CI runner service.
- Simplifies schema and per-task validation.
- Environment variables fit **process-level configuration**, not arbitrary business fields, complex data structures, or sensitive secrets.

When a child is a native executable, command-line arguments can be inspected in process listings/logs; pass secrets over supported secure channels rather than assuming command-line arguments are private.

## 22. Deciding Between Variable Scope, Environment, or Parameters

| Need | Typically Appropriate | Why |
| --- | --- | --- |
| Temporary calculation inside a function | <code>$local:var</code> or parameters | Avoids polluting caller |
| Functions sharing internal module state | <code>$script:var</code> in module or state object | Controlled sharing within module |
| Multiple functions exchanging results | Parameters and output objects | Explicit API, easy to test |
| Setup script adding functions to caller | Dot-source **trusted** file or import module | Runs in target scope or module |
| Every command in one PowerShell session needs a value | Global scope **only with good reason** | Not process persistence |
| Native tool needs a config value | <code>$env:VAR</code> or arguments/stdin | Native tools cannot access PS variable scopes |
| Child process needs an isolated environment | Explicit launcher env or process-scoped setup | Limits blast radius |
| Worker job needs caller data | <code>-ArgumentList</code>, <code>$using:</code> in supported contexts | Job boundary bypasses parent scope lookup |
| Parallel workers sharing mutable objects | Shared state + explicit synchronization | Prevents races |
| Tool needs config across Windows sessions | User/Machine env per policy or config file | Persistence differs from session scope |
| Service needs live changes | Service reload API or controlled restart | Env does not update already initialized resources |
| Sensitive data | Secret store / credential mechanism | Globals and env are not default vaults |
| Large or structured data | JSON/file/pipe/objects via API | Env is string-based and size-limited |

### 22.1. Prefer the Narrowest Sufficient Scope

- Variables used inside a function: keep local or pass as parameters.
- Internal shared state of a module: keep in module scope behind explicit APIs.
- Parameters for a native child: prefer explicit child environment/arguments depending on data sensitivity.
- Changes needing persistence: manage in configuration sources with authorization and rollback.
- Never use <code>$global:</code> merely to avoid updating a function signature to accept a parameter.

Narrow scopes reduce coupling and prevent one change from breaking unrelated commands.

## 23. Security and Reproducibility Principles

### 23.1. Never Use the Environment as a Secret Vault

An environment variable can inherit into children, appear in dumps/logs/debuggers, or be shown by diagnostics. Nor are <code>$global:</code> or <code>$private:</code> variables secure vaults.

Never print unfiltered <code>Get-ChildItem Env:</code> or <code>Get-Variable</code> in CI logs. When diagnosing, log only status names or **non-sensitive** indicators—never tokens or passwords.

### 23.2. `PATH` and Command Hijacking

Prepending an untrusted directory to `PATH` lets a same-named executable or script hijack calls. If the job runs with elevated privileges, the impact can be severe.

Before modifying `PATH`:

1. Verify the directory exists and has appropriate write permissions.
2. Never trust user-writable directories when running privileged jobs.
3. Keep required `PATH` entries and avoid duplicates.
4. Verify the resolved command via <code>Get-Command</code>, full path, and version.
5. Use absolute paths for critical executables whenever possible.
6. Test in an isolated process/job before broadening scope.

### 23.3. Never Use `Invoke-Expression` to "Load Variable Values"

Strings from environment variables or parameters may contain PowerShell metacharacters. Never turn untrusted strings into code:

~~~powershell
# Not recommended if input is untrusted:
# Invoke-Expression $env:USER_SUPPLIED_SCRIPT
~~~

If content is data, parse it as data; if invoking a command, pass validated executable and arguments via APIs. Never work around scoping issues using <code>Invoke-Expression</code> or dot-sourcing untrusted files.

### 23.4. Under Concurrency, Environment Variables Become Shared Mutable State

Within one OS process, mutating <code>$env:NAME</code> in one runspace affects other runspaces. If worker A writes one value and worker B writes another, worker A has no guarantee of reading back its own value.

Prefer passing immutable config objects via parameters or spawning **separate processes with separate environments** when real isolation is required.

### 23.5. Profiles, Imported Modules, and Environment Can Break Reproducibility

A script working in an author's terminal yet failing in CI often stems from:

- The author's profile imported modules or defined functions.
- The terminal's session `PATH` was customized, missing on the runner.
- Global variables lingered from earlier manual commands.
- CI runs with <code>pwsh -NoProfile</code> or Windows PowerShell 5.1.
- A background job ran in a separate process without shared scope state.
- WSL/Git Bash differed in OS/environment/case sensitivity.
- Native tool versions, encoding, or argv behavior differed across environments.

Write **self-contained entry points with explicit configuration** and test in fresh sessions/jobs instead of relying on accumulated developer-machine state.

## 24. Checklist Before Finalizing a PowerShell Script

- **Which layer is each variable at?** <code>$x</code>, <code>$script:x</code>, <code>$global:x</code>, or <code>$env:X</code>?
- **What is the current scope?** Function call, script via <code>&</code>, dot-source, or module?
- **Understand shadowing:** children read parents, while unqualified assignments create locals.
- **Use `Private` properly:** restricts visibility, does not secure secrets.
- **Do not confuse `AllScope` with `export`:** it is a session-state variable option only.
- **Prefer parameters/outputs:** never mutate globals just to pass data.
- **Inspect with `Get-Variable -Scope`** when debugging PowerShell variables.
- **Distinguish module script scope from caller script scope.**
- **Understand objects can share references within a compatible process/runspace.**
- **Separate success output stream from logs**; never pollute returned data.
- **Environment is process-wide**, and does not roll back on function return.
- **Check the OS:** Windows environment names are usually case-insensitive; Unix names are case-sensitive.
- **Env values are strings**, losing `PSCustomObject` types.
- **New children inherit environment per launcher**, without PowerShell globals.
- **Existing children do not auto-refresh env when the parent changes.**
- **`Start-Job` and `ThreadJob` differ:** process boundary vs. runspace boundary.
- **`$using:` transfers/references values in supported contexts**, not globals or environment.
- **Remote sessions have their own scopes and `PATH`**, not local variables.
- **Distinguish Process/User/Machine** when using Windows Registry environment settings.
- **Never treat `WM_SETTINGCHANGE` as updating every running process.**
- **Never confuse `$PATH` with `$env:PATH`** when configuring command lookup.
- **Use `try/finally` when temporarily altering Process environment**, saving and restoring initial state properly.
- **Watch for races when multiple runspaces edit `$env:`**: never use process env as thread-local config.
- **Never dump secrets or the entire environment** into logs or tickets.
- **Verify native exit status** via <code>$LASTEXITCODE</code> immediately after the call.
- **Test on both Windows PowerShell 5.1 and PowerShell 7+** if both are claimed as supported.
- **Use `-NoProfile` in automation where appropriate**, remembering launcher environment still inherits.
- **Have a rollback path for User/Machine changes**, and never modify machine-wide `PATH` to fix one small test.

---

**Takeaways:** In PowerShell, **variable scopes** (<code>Local</code>, <code>Script</code>, <code>Global</code>, <code>Private</code>, and options like <code>AllScope</code>) govern where a **PowerShell variable** is visible and modifiable within session state. By contrast, <code>$env:NAME</code> accesses the **OS process's environment block**: PowerShell scopes inside the same process can modify it, while child processes typically inherit a copy upon creation. A <code>$global:Name</code> does not travel into CMD, a new <code>pwsh</code>, a background job, or a remote host; nor does <code>$using:</code> turn it into an environment variable. On Windows, **User/Machine** environment settings are a persistent layer separate from Process and do not auto-update running applications. For safe automation, **use the narrowest scope, pass data via explicit APIs/parameters, control child environments, keep `PATH` trustworthy, handle errors and cleanup properly, and verify in the exact target process, runspace, and OS**.
