# Permissions for Modifying User and Machine Configuration

You open PowerShell and run:

```powershell
$env:DEMO_MODE = 'test'
```

The command succeeds **without needing Run as administrator**. Yet after closing the terminal and opening a new one, `DEMO_MODE` may be gone. You try adding a variable via the Windows *Environment Variables* UI and it persists across new sessions. When trying to edit the **System variables** section, the machine prompts for administrative privileges or organizational policy blocks the edit. These three behaviors do not contradict each other: they occur in **different configuration scopes**.

In the **Windows Environment** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson explains **who can modify configuration, where changes are stored, which processes observe changes, and when privilege elevation is required**. The content aligns with mastering shells, `PATH`, environment variables, quoting, paths, pipelines, exit codes, and writing testable scripts, while distinguishing PowerShell, CMD, and Bash/Unix behavior.

**Safety principle:** use only the **observation** examples to inspect a real machine. Snippets containing `SetEnvironmentVariable`, Registry edits, `setx`, modifying `PATH`, installing software, or elevating privileges are **side-effect examples**, not mandatory commands to run. If a real change is needed, choose an authorized test account/machine, accurately back up the old value, test, and only then apply to production.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish the **Process**, **User**, and **Machine** scopes of environment variables on Windows.
- Explain the differences among `$env:NAME`, values stored in **HKCU**, configuration stored in **HKLM**, and application-specific settings.
- Know when a **standard account** can modify its own personal configuration, when elevated Administrator privileges via **UAC** are required, and when an organization may enforce different policies.
- Use PowerShell to **read** all three configuration scopes without modifying data, while understanding why `Get-ChildItem Env:`, `GetEnvironmentVariable(...)`, and the Registry do not always represent the same snapshot.
- Understand **environment block inheritance** at process creation; why User/Machine edits do not automatically update running terminals, IDEs, services, and jobs.
- Design controlled `PATH` updates without dropping existing entries or accidentally giving precedence to untrusted executables.
- Distinguish `set` from `setx` in CMD, session vs. persistent operations in PowerShell, and GUI configuration options.
- Understand the roles of **ACLs, the Registry, Group Policy, MDM, service identities, UAC**, and the principle of least privilege.
- Construct a **scope identification → permission check → snapshot → edit → verification → rollback** workflow for a configuration change request.

## 2. Three Most Easily Confused Scopes: Process, User, Machine

Windows environment variables can be viewed across three scopes:

| Scope | Target | How long does it live? | Typical modification permissions |
| --- | --- | --- | --- |
| **Process** | Environment block of a running process | Lifetime of the process; child processes may inherit it | A process can normally modify **its own environment** |
| **User** | Persistent environment config tied to an account | Can be used when constructing environments for future processes/sessions | Account normally has write permissions to its own config area, subject to ACLs/policy |
| **Machine** | Machine-wide persistent environment config | Used as a configuration source for multiple accounts/processes | Usually requires **elevated** administrative privileges or delegated ACL rights |

**Key distinction:** "User" does not mean every process of that account immediately sees the new value, and "Machine" does not mean every running app updates simultaneously.

```text
  Persistent configuration sources
  +----------------------------+     +----------------------------+
  | Machine (HKLM)             |     | User (account's HKCU)      |
  | PATH, APP_SETTING, ...     |     | PATH, APP_SETTING, ...     |
  +----------------------------+     +----------------------------+
                \                             /
                 \  when OS/launcher builds  /
                  \ environment for process /
                   v
            +-------------------------+
            | Process A               |
            | environment snapshot    |
            +-------------------------+
                        |
                        | spawns child process
                        v
            +-------------------------+
            | Process B               |
            | can inherit A's copy    |
            +-------------------------+
```

On Windows, a **process environment** is a per-process collection of key-value strings. User/Machine data serves as a **source for initializing environments** in eligible launch scenarios; there is no "live link" forcing processes to continuously sync with the Registry.

### 2.1. Reading Process from PowerShell

```powershell
$env:PATH
$env:TEMP

# View environment variables currently in the process.
Get-ChildItem Env:
```

This is a **read** of the current PowerShell's environment. Do not conclude a variable present in `$env:` is defined at User scope: the value could come from Machine, the account, a launcher, a script/profile, or have just been set by the process itself.

### 2.2. Reading One Variable Across All Three Scopes via .NET

```powershell
$name = 'PATH'

[pscustomobject]@{
    Process = [Environment]::GetEnvironmentVariable($name, 'Process')
    User    = [Environment]::GetEnvironmentVariable($name, 'User')
    Machine = [Environment]::GetEnvironmentVariable($name, 'Machine')
}
```

On **Windows**, these .NET overloads let you inspect the environment by target scope. `Process` is the process's current active value, while `User`/`Machine` reflect persistent data per Windows/.NET mechanisms. The three values **can differ**, especially for `PATH`.

**Never print all environment variables into public tickets**: they can contain private paths, tokens, internal endpoints, or sensitive data. Select only specific variables and columns appropriate to the diagnostic task.

### 2.3. One Variable Name Can Exist Across Multiple Scopes

Example:

```text
Machine: DEMO_LEVEL = standard
User:    DEMO_LEVEL = personal
Process: DEMO_LEVEL = session-override
```

This is an **illustrative** scenario; do not create three real variables. A process sees only **its own final value** when reading `%DEMO_LEVEL%` or `$env:DEMO_LEVEL`, without carrying metadata about the original User/Machine sources.

A process's value can be supplied directly by its launcher, so **you cannot always deduce** that "Process value is definitely User overriding Machine." Merge order and exceptions depend on environment-block construction mechanisms, policies, and launchers.

## 3. Two Common Registry Regions on Windows: HKCU and HKLM

Persistent environment variables are commonly tied to these Registry regions:

| Configuration | Common Registry path | Permissions |
| --- | --- | --- |
| **User environment** | `HKEY_CURRENT_USER\Environment` | Permissions of the current account, subject to ACLs/policies |
| **Machine environment** | `HKEY_LOCAL_MACHINE\SYSTEM\CurrentControlSet\Control\Session Manager\Environment` | Normally write-restricted for standard accounts |

PowerShell's Registry provider uses the form:

```powershell
# Read-only key inspection; DO NOT edit the Registry.
Get-Item -LiteralPath 'HKCU:\Environment' -ErrorAction SilentlyContinue

Get-Item -LiteralPath 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Environment' `
    -ErrorAction SilentlyContinue
```

**HKCU stands for HKEY_CURRENT_USER**, representing the hive of the **account under the current security context**. When running another session under a separate Administrator account, HKCU may belong to that **other account**, no longer the original user's profile.

### 3.1. Be Careful When Reading the Registry from Scripts

`Get-Item` checks whether the key exists; to read individual values, read the corresponding key properties. Example:

```powershell
$key = 'HKCU:\Environment'

if (Test-Path -LiteralPath $key) {
    Get-ItemProperty -LiteralPath $key |
        Select-Object -Property * -ExcludeProperty PSPath, PSParentPath,
            PSChildName, PSDrive, PSProvider
}
```

Output from this operation can contain **many user values** and is unsuitable for pasting verbatim into shared channels. If investigating just one variable, use `GetEnvironmentVariable(NAME, 'User')` or read the exact property with proper permissions.

### 3.2. Do Not Edit the Registry from Memory of Key Paths

The Registry is a system data structure; the wrong value kind (`REG_SZ` vs. `REG_EXPAND_SZ`), wrong key, wrong permissions, or wrong element ordering can have broad impact. Variables containing reference strings such as `%SystemRoot%` also carry expansion semantics during environment construction.

Prefer **dedicated Windows or .NET APIs** to manage environment variables by scope; avoid calling `reg add`/`Set-ItemProperty` directly on system keys without a runbook and testing. Even an "append to PATH" edit can lose system paths if overwritten improperly.

## 4. Modification Permissions: Standard User, Administrator, and UAC

On Windows, an account **belonging to the Administrators group** does not mean every process it opens runs with a full administrative token. **User Account Control (UAC)** normally runs standard programs with an **unelevated (filtered) token** and prompts for confirmation or credentials when elevation is needed.

```text
  User opens a standard terminal
               |
               v
      Standard/filtered token
               |
        +------+------+
        |             |
   Edit HKCU        Is editing HKLM
   permitted?       ACL-restricted?
        |             |
       Yes        Usually NO
                       |
                Must follow elevation /
                delegation workflow
```

**Do not confuse "having permission to edit User config" with "having permission to edit Machine config."** A standard user can normally update eligible keys in their own profile, yet cannot by default write anywhere in HKLM or change config affecting all accounts.

### 4.1. "Run as administrator" Is a Broad-Impact Action

If opened elevated, a terminal can modify more system settings. However:

- It remains bound by ACLs, granted privileges, policies, and change procedures.
- If elevating with **another administrative account**, `$HOME`, `$env:USERPROFILE`, and **HKCU** may belong to that other account.
- Running `setx ... /M` or editing HKLM can affect new sessions of multiple accounts.
- Running routine daily commands with elevated privileges increases the risk of overwriting files, running untrusted executables, and leaking secrets.

**Principle of least privilege:** modify the **narrowest scope that meets the goal**. If a tool is needed only for the running session, persistent User/Machine writes are usually unnecessary. If intended for one user, never pick Machine.

### 4.2. ACLs Determine Specific Permissions

Unlike a simplistic rule "HKCU is always writable, HKLM always needs Admin," Windows permissions rely on **security descriptors/ACLs**, the process token, and policies. An administrator can delegate write access to specific keys, while domain policy can lock down a User setting.

When authorized to inspect a Registry key's permissions, you can use **Registry Editor** to view **Permissions** on that key, or an organization-approved admin/security-descriptor inspection tool. Whether the PowerShell provider can read security descriptors depends on version, host, permissions, and environment. Do not treat `Get-Item` reading a Registry key as proof that an ACL command will succeed or that the account has write rights.

Never use `Set-Acl`, `takeown`, or change ownership to "bypass" restrictions without clear authorization and task scope. **Permission to read a key/ACL does not equal permission to write the key**; assess exact rights and scope.

## 5. User and Machine Config Involve More Than Environment Variables

Windows has several kinds of configuration at user/machine scope:

| Configuration type | User example | Machine example | Constraints |
| --- | --- | --- | --- |
| Environment variables | `HKCU\Environment` | `HKLM\...\Environment` | Values used when constructing processes |
| Application preferences | `HKCU\Software\Vendor\App` | `HKLM\Software\Vendor\App` | The application defines precedence/semantics |
| Config files | Data in user area, e.g., `%APPDATA%` | Shared area, e.g., `%ProgramData%` | Depends on ACLs and how the app loads them |
| Software installation | Some apps support per-user install | All-users installer | Location/registry write rights and policy |
| PowerShell profile | Profile file under CurrentUser | AllUsers profile under install path | Runtime/host-specific |
| Organizational policy | Certain user policies | Computer policies | May be enforced and reapplied by GPO/MDM |

**Not every program uses the same configuration precedence.** One app may take CLI arguments first, then environment, then config file, then Registry; another app may follow a different order. Do not apply Windows' environment merge rules to all settings.

### 5.1. User Settings Can Still Affect Others via Side Effects

A user can alter their own PATH, editor config, or profile. Yet a program they run may touch shared folders, make network calls, or write team data. Therefore, **configuration scope** and **the blast radius of the program consuming the configuration** are not the same thing.

For example, a user misconfiguring an endpoint in an app might send data to another server; even though only HKCU was edited, business impact extends beyond the local account. Review the **commands consuming the configuration**, not just key write permissions.

## 6. Why Don't Persistent Changes Appear Immediately in Every Terminal?

When Windows creates a process, that process receives an **environment block**. Depending on how it is launched, it may be constructed from Machine/User settings, the parent process's environment, or a block explicitly supplied by the launcher.

```text
  09:00: Explorer/Terminal running with old PATH
          |
          +-- PowerShell A: PATH snapshot A
          |
          +-- IDE: IDE PATH snapshot

  09:05: Edit User PATH in persistent configuration
          |
          +-- PowerShell A still has PATH snapshot A
          +-- IDE still has IDE PATH snapshot
          +-- New processes from old parents may still inherit old PATH

  09:10: Launcher updates environment or starts session
         with a fresh block
          |
          +-- PowerShell B can see the new PATH
```

**Editing the Registry does not rewrite the memory of already-running processes.** An app listening for environment change notifications may update its values; another app may not. When the parent process holds an old environment, opening a new terminal tab inside **the same IDE/terminal process** can still inherit the old `PATH`.

### 6.1. `WM_SETTINGCHANGE` and Starting a New Session

On Windows, some UIs/tools updating environment settings broadcast `WM_SETTINGCHANGE` with environment-related metadata so apps have **an opportunity** to refresh their environments.

However:

- Not every process listens or reacts.
- Windows services, scheduled tasks, IDEs, and terminal hosts have different lifecycles.
- Do not assume **one notification** updates every process's environment block.
- Even after the Registry has the new value, a process spawning children from an old block can pass down the old value.

**Verification workflow:** compare the **persistent User/Machine** value via API with the running session's **Process** value, then try opening a new session via the launcher that will actually be used. When needed, restart **the exact application/launcher** per policy rather than hastily rebooting the machine or killing arbitrary processes.

### 6.2. Two PowerShell Windows Can Still Differ

```powershell
# Record value in the current PROCESS:
$env:DEMO_MODE

# Record persistent USER configuration:
[Environment]::GetEnvironmentVariable('DEMO_MODE', 'User')
```

If the two values differ, that **does not prove an error**: they read two different scopes. Child programs launched from the current PowerShell normally inherit the **Process** environment unless the launcher explicitly supplies a different block.

### 6.3. Service Accounts, Task Scheduler, and Run As

A service running under `LocalSystem`, `NetworkService`, a managed service account, or a dedicated account **does not necessarily use the HKCU of the user opening a terminal**. A scheduled task may also run in a different security context or custom environment construction path.

Therefore, editing a User variable in a personal account **is not a reliable way** to configure a service/job. Identify the execution account and use the **official service or job configuration mechanism**. Modifying Machine PATH just to fix one service is usually overly broad.

## 7. Distinguishing Process and User Changes with PowerShell

### 7.1. Temporary Variables for the Current Session

In PowerShell:

```powershell
# Side-effect example ONLY in the current process:
$env:DEMO_MODE = 'test'

# Inspect the active copy:
$env:DEMO_MODE
```

This is **PowerShell** syntax and requires no User/Machine Registry changes. The value can be inherited by child processes. When PowerShell exits, that Process edit **does not automatically become permanent configuration**.

If needed only for one command, bound its lifetime instead of relying on remembering to delete it afterward:

```powershell
$old = [Environment]::GetEnvironmentVariable('DEMO_MODE', 'Process')

try {
    $env:DEMO_MODE = 'temporary'
    # Invoke verified test work here.
}
finally {
    [Environment]::SetEnvironmentVariable(
        'DEMO_MODE', $old, 'Process'
    )
}
```

This pattern saves the old value, sets a temporary one, and restores via `finally` **while the runtime can execute cleanup**. It is not guaranteed if the process is forcibly terminated, though Process-local changes disappear with the process anyway.

### 7.2. Writing User: A Persistent Change

The PowerShell .NET API on **Windows** can write a value to the `User` scope:

```powershell
# ILLUSTRATION ONLY: this command alters persistent USER configuration.
[Environment]::SetEnvironmentVariable(
    'DEMO_MODE', 'user-default', 'User'
)
```

It **does more than set a session variable**. Apply it only when intent is clear and no policy forbids it.

Read back the persistent value:

```powershell
[Environment]::GetEnvironmentVariable('DEMO_MODE', 'User')
```

`$env:DEMO_MODE` in the old session itself **may still differ** until you update Process explicitly or open a session with a rebuilt environment. Never use `$env:DEMO_MODE` alone as the sole check of a User change.

### 7.3. Deleting a User Variable You Created

When you genuinely need to roll back a variable **you are authorized to edit**:

```powershell
# WARNING: modifies persistent data. Do not run on real keys
# without a snapshot and confirmed scope.
[Environment]::SetEnvironmentVariable(
    'DEMO_MODE', $null, 'User'
)
```

On Windows, passing `$null` via `SetEnvironmentVariable` for User/Machine is normally used to **delete the persistent value**. This **differs** from intentionally setting an empty string in other APIs; when an application distinguishes empty from absent, consult its contract.

Never delete `PATH`, `TEMP`, `USERPROFILE`, `SystemRoot`, or system variables just to test. `DEMO_MODE` above is a **hypothetical name**; before creating/deleting on a real machine, verify the name is not used by another tool.

### 7.4. Permission Lesson: Administrator Is Not Needed for Every Variable

**Process** edits normally require only permission to alter the **running** process's environment. For **User**, an account may have write access to its own HKCU area. That does not mean the user can write arbitrary HKLM keys, alter another user's profile, or bypass GPO/MDM.

When a script demands Administrator just to add a variable for the current session, check its **scope** before accepting the elevation prompt.

## 8. Writing Machine: Broad Impact and Required Privileges

Example targeting Machine:

```powershell
# DO NOT run unless authorized by an administrator, with exact
# variable verification and a rollback plan.
[Environment]::SetEnvironmentVariable(
    'CONTOSO_TOOL_HOME',
    'C:\Program Files\Contoso\Tools',
    'Machine'
)
```

`CONTOSO_TOOL_HOME` and that path are **hypothetical examples**, not implying the software exists or should be installed.

Differences from User scope:

- Machine settings normally write to the Registry under **HKLM**.
- The caller typically needs an **elevated administrator token** or an ACE granting write access.
- Can affect environments of multiple users/launchers when rebuilt.
- A bad change can break tools across many sessions and accounts.
- Group Policy/MDM or enterprise configuration management may reapply values later.

**Do not automatically open an elevated PowerShell and write Machine PATH** in personal install scripts without clear justification. Consider per-user installs, explicit paths, or self-contained bootstraps.

### 8.1. `GetEnvironmentVariable('X','Machine')` Is Read-Only

```powershell
[Environment]::GetEnvironmentVariable('CONTOSO_TOOL_HOME', 'Machine')
```

This read **does not require** creating/editing registry values. Returning `$null` may mean it does not exist or another access/runtime condition applies, so do not jump to thinking the machine is broken.

### 8.2. Elevation Does Not Grant Organizational Authorization

Membership in Administrators, clicking **Run as administrator**, or an elevated PowerShell session **does not replace change authorization**. On corporate systems, editing Machine `PATH`, service config, or policies may require a change ticket, review, and rollback steps. Technical privilege answers "can the command write?", not "should you write?"

### 8.3. Group Policy and MDM Can Enforce Outcomes

An organization-managed configuration can:

- Set or restrict modifying a key/setting.
- Reapply values periodically during policy sync.
- Run management scripts under SYSTEM/managed service accounts.
- Restrict config read/write rights with ACLs.

When a change "reverts on its own," do not write a loop to fight policy; identify the **configuration management source** and go through proper administrative channels.

## 9. CMD: `set` vs. `setx`

In Command Prompt:

```bat
REM Sets variable for the current cmd.exe and eligible child processes:
set DEMO_MODE=test

REM View value in the current CMD session:
echo %DEMO_MODE%
```

`set` is a CMD built-in; it modifies the **current CMD process's environment** without creating persistent User/Machine settings.

By contrast, Windows provides the **`setx`** utility to set persistent variables:

```bat
REM ILLUSTRATION ONLY: writes persistent User; DO NOT run
REM without a valid need, snapshot, and authorization.
setx DEMO_MODE user-default
```

With the `/M` option, `setx` requests writing **Machine scope** and typically requires elevated privileges:

```bat
REM ILLUSTRATION ONLY: alters machine-wide configuration.
setx DEMO_MODE machine-default /M
```

### 9.1. Why Doesn't `setx` Immediately Change `%NAME%`?

`setx` writes the value to a persistent configuration source. An already-open CMD session normally holds its own environment block; after `setx`, calling:

```bat
echo %DEMO_MODE%
```

in the **same** session is not guaranteed to show the new value. To verify, read the appropriate persistent store or open a new session initialized with an updated environment.

### 9.2. Avoid `setx PATH ...` as a Quick Configuration Trick

`setx` differs in length limits, variable-reference expansion, and write behavior compared to editing a large PATH string directly. Different Windows/tool versions can yield unexpected results when taking a merged PATH string and writing it back.

**Not recommended:**

```bat
REM ANTI-PATTERN: can overwrite and corrupt persistent PATH.
setx PATH "%PATH%;C:\some-tool\bin"
```

`%PATH%` here is the **process's current PATH**, which may already contain Machine + User entries plus temporary edits; writing it wholesale back into User PATH risks **duplicates, wrong expansion, data loss, or exceeding limits**. For critical PATHs, always read each scope separately, snapshot, compute the update for only the target scope, and verify the result.

### 9.3. CMD and PowerShell Syntax Differ

| Purpose | PowerShell | CMD |
| --- | --- | --- |
| Read process var | `$env:DEMO_MODE` | `echo %DEMO_MODE%` |
| Set process var | `$env:DEMO_MODE = 'x'` | `set DEMO_MODE=x` |
| Read persistent User | `[Environment]::GetEnvironmentVariable('DEMO_MODE','User')` | Use appropriate tool/UI |
| Write persistent User | `[Environment]::SetEnvironmentVariable('DEMO_MODE','x','User')` | `setx DEMO_MODE x` |
| Write persistent Machine | Target `'Machine'`, requires privileges | `setx DEMO_MODE x /M`, usually requires privileges |

Do not type PowerShell `[Environment]::...` into CMD expecting it to parse like a cmdlet; nor type `set NAME=x` in PowerShell expecting CMD syntax.

## 10. Windows UI: User Variables and System Variables

Windows provides an environment variable configuration UI, typically opened from **System Properties** → **Advanced** → **Environment Variables**, or via the corresponding search item in Settings/Start. Exact access steps vary by Windows version and organizational policy.

The UI normally separates two sections:

```text
Environment Variables

  User variables for <account>
  ┌──────────────────────────────────────────────┐
  │ NAME                  VALUE                  │
  │ MY_TOOL_HOME          ...                    │
  │ Path                  ...                    │
  └──────────────────────────────────────────────┘

  System variables
  ┌──────────────────────────────────────────────┐
  │ NAME                  VALUE                  │
  │ Path                  ...                    │
  │ SystemRoot            ...                    │
  └──────────────────────────────────────────────┘
```

The diagram illustrates structure only, not a screenshot or promise that every machine has those exact rows. **Do not edit or delete `SystemRoot`, `ComSpec`, `TEMP`, `TMP`, or `PATH`** when merely practicing.

### 10.1. Permissions in the UI

- **User variables** normally allow users to edit variables for **their own current account**, unless restricted by policy.
- **System variables** normally require appropriate administrative privileges. The UI may prompt for UAC or show read-only when lacking rights.
- Enterprise-managed machines may lock options or resync values via policy.
- An application can still choose **its own configuration in Registry/files**, not necessarily reading variables set via the UI.

### 10.2. Verify the Exact Scope Before Clicking Save

Before adding a tool directory:

1. Determine whether only the **current account** or **all eligible accounts** need the tool.
2. Check whether `Path` already exists in **User**; never delete existing entries blindly.
3. Choose **User** or **System** strictly according to need and granted privileges.
4. When the UI lists PATH across multiple lines, ensure you do not accidentally delete or reorder old entries.
5. Save the **pre-edit value** using an organization-approved method.
6. Save one small change, open an eligible new session, and verify the actual executable resolved.

**Clicking "Edit" in the UI does not prove you chose the right scope.** Read the User/System pane heading before saving.

### 10.3. Why Do You Sometimes Need to Close and Reopen Apps?

User/System variable changes take effect for **newly created or refreshed environment blocks**. A previously open terminal/IDE can keep passing old `PATH` down to new tabs. Closing and reopening **the right launcher** often helps during diagnosis; do not reboot or sign out of the entire machine by reflex before knowing which program holds the old block.

## 11. PATH: Scope, Ordering, and Special Risks

`PATH` is the directory list used by certain executable name-resolution mechanisms. On Windows, the list normally uses **`;`** as separator. Element order can affect which executable is found.

```text
Machine Path
   C:\Windows\System32
   C:\Program Files\Vendor\bin

User Path
   C:\Users\<account>\bin

Process Path
   Values built/inherited by the launcher,
   may include Machine + User + temporary edits
```

These lines are **examples**; do not base edits to your machine's PATH on them. Under standard Windows user-environment creation mechanisms, **Machine PATH and User PATH are specially combined**; however, a process's environment need not fully reflect both sources if a launcher supplied a custom block.

### 11.1. Reading Each PATH Scope Without Writing

```powershell
foreach ($scope in @('Process', 'User', 'Machine')) {
    $value = [Environment]::GetEnvironmentVariable('Path', $scope)

    [pscustomobject]@{
        Scope      = $scope
        IsDefined  = ($null -ne $value)
        CharCount  = if ($null -ne $value) { $value.Length } else { 0 }
    }
}
```

This command **outputs statistics only**; avoid printing the full PATH unnecessarily, since PATH can expose account names/internal paths. When inspecting entries is required:

```powershell
$separator = [IO.Path]::PathSeparator
$userPath = [Environment]::GetEnvironmentVariable('Path', 'User')

if (-not [string]::IsNullOrEmpty($userPath)) {
    $userPath -split [regex]::Escape([string]$separator)
}
```

On Windows, `[IO.Path]::PathSeparator` is normally `;`. On Unix-like OSes it is normally `:`, though .NET's User/Machine target APIs **do not share Windows' persistent semantics**.

### 11.2. Adding PATH for One Process Without Modifying the Machine

In a **test PowerShell session**:

```powershell
$oldPath = $env:PATH
$candidate = 'C:\DemoTools\bin'   # Example only; need not exist.

try {
    $env:PATH = $candidate + [IO.Path]::PathSeparator + $oldPath

    # Evaluate only command names/data in the test session here.
    # Never run an executable from an unverified source just because it resolves.
}
finally {
    $env:PATH = $oldPath
}
```

This temporarily modifies **the PowerShell process's PATH**, then restores it if execution reaches `finally`. It **does not write User/Machine PATH**. In multi-step scripts, also handle an empty `$oldPath` and avoid prepending an untrusted directory.

### 11.3. Adding User PATH Requires Separating Sources, Not Taking Process PATH

A bad idea:

```powershell
# ANTI-PATTERN: do not take Process PATH and overwrite User PATH.
[Environment]::SetEnvironmentVariable(
    'Path',
    $env:PATH + ';C:\DemoTools\bin',
    'User'
)
```

Because `$env:PATH` **can include Machine entries and temporary changes**, this statement can duplicate elements, alter order, lose original reference strings, or inject wrong paths into User scope.

Instead, the workflow requires:

1. Read **persistent User PATH** separately.
2. Snapshot the **Registry value and data kind when needed** per procedure.
3. Verify the target directory exists and the executable source is trusted.
4. Split entries using the right delimiter; check duplicates and ordering.
5. Build the **new User PATH** solely from the old User PATH, never from merged Process PATH.
6. Write via authorized tool/API; verify persistent User after writing.
7. Test in a **new process** under the right account/launcher and keep a rollback plan ready.

### 11.4. Why Can Changing PATH Order Alter Which Program Executes?

Suppose two same-named executables exist in two directories:

```text
C:\ToolsTrusted\bin\foo.exe
C:\Downloads\foo.exe
```

If an untrusted path takes precedence during a lookup step, the user may unintentionally run the wrong program. In PowerShell, a command can also be shadowed by an alias, function, cmdlet, or script. Therefore, check:

```powershell
Get-Command -Name foo -All -ErrorAction SilentlyContinue |
    Select-Object CommandType, Name, Source
```

`foo` is a **placeholder**; the command only gathers information without running `foo`. When high integrity is required, use verified absolute paths or trusted package/executable management instead of relying solely on `PATH`.

### 11.5. Preserving PATH Strings and Registry Types

Some PATH sources store strings containing `%SystemRoot%`, `%JAVA_HOME%`, etc., or use Registry value types supporting expansion. When read via an API, the returned value **may already be expanded or processed**; writing it back carelessly can change the type/meaning even when strings look similar.

For critical Machine PATH changes, do not back up only the text displayed in `$env:PATH`. Use a backup/restore procedure capturing the **exact persistent source, value, and registry kind**, and check dependent apps before saving.

## 12. Software Supporting Per-User Install vs. All-Users Install

An installer may ask:

```text
Install just for me
Install for all users
```

Conceptually:

| Option | Where files typically go | Privileges | Risks to consider |
| --- | --- | --- | --- |
| Per-user | Directory under user profile | May not need Administrator if ACLs permit | Only that user gets config/launchers; must manage user PATH |
| All-users | System location like Program Files | Usually requires elevation | Updates system; affects multiple accounts |

Not **every installer** follows these exact two options or identical mechanics. Some installers use both shared files and per-user settings; some enterprise installations are managed separately via MDM or package managers.

### 12.1. `%APPDATA%`, `%LOCALAPPDATA%`, `%ProgramData%`

- `%APPDATA%`: normally points to the account's **roaming application data** area.
- `%LOCALAPPDATA%`: normally points to the account's **local data** area on Windows.
- `%ProgramData%`: normally points to **machine-shared application data**.
- `%ProgramFiles%`: normally holds machine-installed software with restricted write access by design.

Actual paths may be **redirected** or shaped by profile containers, policies, or Windows versions. Folders in ProgramData **do not by default grant write ACLs to every user**, and folders in a user profile **are not automatically private if ACLs/apps are misconfigured**.

To read only the current process's paths:

```powershell
$env:APPDATA
$env:LOCALAPPDATA
$env:ProgramData
$env:ProgramFiles
```

These are **paths from the current process environment**, not an audit of actual filesystem permissions.

### 12.2. File Write Permissions Differ from Environment Modification Permissions

Having permission to set `MY_CONFIG_PATH` does not mean you have permission to write files at the path it points to. Conversely, having permission to edit a config file in a user directory does not ensure an app running under another service account can read it.

Separate three questions: **"can I edit the value?", "can the target process see it?", and "does the target process have permission to use that resource?"**

## 13. Registry, File, Service, and Policy Permissions Are Separate Mechanisms

When someone says "I don't have permission to change machine config," identify the **specific resource type**:

```text
                  Need to change config?
                        |
       +----------------+-------------------+
       |                |                   |
   Registry          Config file           Service
       |                |                   |
   Key ACL           File/folder ACL     Service permissions
       |                |                   |
       +----------------+-------------------+
                        |
                 Policy / runtime
                 may apply additionally
```

### 13.1. HKCU and HKLM Are Not a Simple Administrator Check

On Windows:

- HKCU normally maps to the **current user's hive**.
- HKLM stores many machine settings, often with write-restricted areas.
- Actual access is determined by **security token** + **ACL** + protection/policy mechanisms.
- 32-bit and 64-bit apps may encounter different **Registry views** for certain areas such as `HKLM\SOFTWARE`, though you should not assume all environment keys redirect the same way.

Do not disable Registry virtualization or edit `WOW6432Node` just to change an environment variable. If an app still sees an "old" value, check the **exact key/view it reads** per app documentation.

### 13.2. GPO/MDM Is Not Just ACLs

**Group Policy** and **Mobile Device Management** can deploy settings, scripts, restrictions, and separate refresh lifecycles. A value a user can edit today may be **reapplied** by management systems at the next sync.

If the organization manages a setting:

1. Identify the authoritative configuration source.
2. Read documentation/runbooks on edit rights and scope.
3. Do not write scheduled scripts trying to "beat" policy.
4. Submit change requests through authorized personnel/workflows.

### 13.3. UAC Differs from PowerShell Execution Policy

| Mechanism | What it primarily controls | Should not be confused with |
| --- | --- | --- |
| **UAC/elevation** | Granting an elevated token to eligible processes | Organizational/operational authorization for any edit |
| **Registry/file ACLs** | Read/write permissions on specific objects | Guaranteeing the program uses data properly |
| **PowerShell execution policy** | Script execution conditions per policy/runtime | Security sandbox or permission to edit HKLM |
| **GPO/MDM** | Organization-managed configurations and restrictions | Automatic live sync across running processes |
| **Application authorization** | Rights to operate on business data | Depending solely on Windows admin membership |

Never suggest `Set-ExecutionPolicy Bypass` to solve an **Access denied** error when writing HKLM; the two mechanisms address completely different problems. Similarly, altering UAC policy is not a valid way to create a User variable for a simple script.

### 13.4. Inspecting Caller Context Without Elevating Privileges

```powershell
# Read-only inspection of the identity running PowerShell on Windows.
[Security.Principal.WindowsIdentity]::GetCurrent().Name

# Read-only inspection of token/group context; output can be long.
whoami /groups
```

**Do not confuse group membership lists with currently holding a full elevated token.** Members of Administrators can run in a UAC-filtered token session; resource access still depends on ACLs and how tokens are used. Do not post identity/group membership output publicly unless needed.

## 14. Windows GUI, PowerShell, CMD, and Apps: Choosing the Right Tool

| Goal | Appropriate approach | Impact scope |
| --- | --- | --- |
| Change variable just to test one command | PowerShell `$env:NAME` or CMD `set NAME=x` | Current process and inheriting children |
| View process variables | `$env:NAME`, `Get-ChildItem Env:`, CMD `set` | Reads Process |
| Read persistent User/Machine | .NET `GetEnvironmentVariable(NAME, target)` on Windows | Does not write config |
| Edit one persistent User variable | GUI **User variables** or authorized `User` target API | Corresponding account |
| Edit one persistent Machine variable | GUI **System variables**, `Machine` target API per runbook | Multiple future accounts/processes |
| Edit app config | UI, CLI, or file/Registry **supported by the app** | Follows app semantics |
| Install tool for one account | Per-user installer if supported | Usually limits impact on other accounts |
| Install machine-wide or edit service | Official installer/management tool, granted privileges | Can affect entire machine |
| CI/job environment | Explicit job config/bootstrap | Scope of the job/runner |

Do not pick a tool just because it "works." Pick the **narrowest scope, right config source, supported tool, and valid privileges**.

### 14.1. Why Not Use Process Environment to Guarantee Persistence?

The command:

```powershell
$env:JAVA_HOME = 'C:\Demo\JDK'
```

does not create a persistent User/Machine value. It only modifies the process's environment. Children launched afterward can see it, yet a new PowerShell from another launcher **does not necessarily** receive it.

### 14.2. Why Not Pick Machine Just "To Be Safe"?

A bad Machine setting can affect:

- Multiple users' developer shells.
- Task Scheduler/services after eligible environment builds.
- Tools requiring different executable versions.
- 32-bit/64-bit apps and software reading other registry/path keys.

If the task only runs a tool for one user, Process/User scope should be considered first. Any Machine choice must have an **operational justification and rollback plan**.

## 15. Controlled Configuration Change Workflow

A reliable Windows environment change should follow this order:

1. **Define the goal.** Which task needs the variable, which account runs it, and which processes must see the value?
2. **Choose the narrowest scope.** Process for a single session/job; User if needed across an account's sessions; Machine only when multiple accounts need it and rights exist.
3. **Confirm permissions and policies.** Who is allowed to edit Registry/config? Do UAC/ACLs/GPO/MDM restrict it?
4. **Snapshot existing config.** Record exact name, scope, value, Registry value kind when relevant, PATH order, and key dependencies per approved workflow.
5. **Apply one minimal change.** Do not touch other variables; never write full Process PATH into User/Machine.
6. **Verify persistent store and runtime environment.** Read User/Machine after writing; open a new process via the exact launcher; check `Get-Command`, permissions, and app behavior.
7. **Prepare rollback.** Restore exact old values, confirm new sessions/processes receive restored values, and log the change per policy.

These steps are a **design workflow**, not a requirement to edit a real machine. Executing at the wrong scope can impact multiple applications; in corporate environments, follow change management.

### 15.1. Snapshotting a Specific Variable Read-Only

```powershell
$name = 'DEMO_CONFIG_DIR'

$snapshot = [pscustomobject]@{
    Name    = $name
    Process = [Environment]::GetEnvironmentVariable($name, 'Process')
    User    = [Environment]::GetEnvironmentVariable($name, 'User')
    Machine = [Environment]::GetEnvironmentVariable($name, 'Machine')
}

$snapshot
```

This command only reads all three scopes. **Do not print this snapshot to public logging systems by default**, even if the variable name looks harmless. If values might hold secrets, never save snapshots as unprotected plaintext.

### 15.2. Distinguish "Non-Existent" from "Empty String"

An application may treat an **undefined** variable (`null` from read APIs) differently from a variable that is **defined yet empty**; how APIs/Registry represent empty strings varies by scope/runtime.

Thus rollback needs to know **whether the old value existed**, not merely whether it held characters. For PATH, preserve **ordering, empty entries, and Registry value kind** when meaningful in the target environment.

### 15.3. Do Not Try to "Edit" Another Running Process's Environment

A standard PowerShell script should not be designed assuming it can **push new environment variables directly into all already-running processes**. Windows has no ordinary user-level API to safely update arbitrary environment blocks of other processes. Use **official configuration and controlled restarts of the right components** when needed.

Injecting code or editing another process's memory with high privileges is not normal environment management, can be unsafe, and falls outside this lesson's scope.

## 16. Rollback: Restoring the Exact Scope and Checking Impact

Suppose you are authorized to set a test User variable. Rollback needs the **old User value**, not Process's `$env:NAME`.

Mental template:

```powershell
# Example PREPARING data only; does not yet write User/Machine.
$name = 'DEMO_MODE'
$oldUserValue = [Environment]::GetEnvironmentVariable($name, 'User')

# If an authorized change was made, rollback will use
# the old User value and Target 'User', NEVER the Process
# value as the backup.
```

For real edits, account for:

- Whether the previous User value **existed**.
- Whether old processes received the new value or restarted.
- Whether a policy/management tool will **reapply** a value.
- Whether another script concurrently edited that variable; avoid rolling back over newer valid edits.
- For Machine PATH and sensitive keys, preserve **registry kind, raw content, and ordering** per runbook.

Never delete an entire Registry key holding multiple variables to roll back **a single value**. Never run `reg delete` on a whole key or `Remove-Item HKCU:\Environment` just to remove one variable.

### 16.1. Rollback Does Not Immediately Revert Running Processes

Once the persistent source is restored, **processes that already received the new value still keep their snapshots**. Verify by reopening the right app/launcher per policy, rather than believing a Registry rollback edits the memory of running processes.

### 16.2. Side Effects Already Taken Are Not Rolled Back by Editing Env

Suppose a program already used an endpoint config to transmit data, or resolved another executable via PATH. Restoring the environment variable afterward **leaves already-executed transactions and side effects intact**. Those require separate business, backup, audit, and recovery procedures.

## 17. PowerShell, CMD, and Bash/WSL Have Different Models

| Aspect | PowerShell on Windows | CMD | Bash on Unix/WSL |
| --- | --- | --- | --- |
| Process variable | `$env:NAME` | `%NAME%` / `set` | `$NAME`, `export NAME=...` |
| Persistent User/Machine | Windows/.NET APIs, GUI, Registry | `setx`, GUI, or Windows tools | No equivalent HKCU/HKLM Registry concept |
| Common PATH delimiter | `;` on Windows | `;` | `:` |
| Startup configuration | PowerShell `.ps1` profile | CMD AutoRun/shortcut depending on environment | Bash startup files by shell/session |
| Permissions | Token/UAC + ACL/policy | Same Windows platform | UID/GID, file permissions, sudo/policy |
| Command resolution | Alias/function/cmdlet/script/executable and PATH | CMD internal commands and executable lookup | Builtin/function/alias/executable and PATH |

Do not assume `export PATH=...` in WSL Bash replaces **Windows Machine PATH**. WSL has its distribution/process Linux environment; it may import certain data from Windows per configuration, yet is not a UI for editing HKLM.

### 17.1. PowerShell 7 on Linux Has No Windows Registry

PowerShell provides `$env:NAME` and `[Environment]::GetEnvironmentVariable(...)` cross-platform. However, `User`/`Machine` targets **do not have the same Registry-backed persistence** on Linux/macOS. Do not copy Windows HKCU/HKLM management scripts to PowerShell on Unix expecting persistent OS config edits there.

### 17.2. Machine-Level Privileges on Unix Do Not Rely on the Administrators Group

On Unix, editing system-wide config files may require UID 0/root or corresponding permissions/capabilities, while personal config normally lives in home directories and startup files. **`sudo` is not completely equivalent to UAC**: delegation and process/environment scoping differ.

The goal of this lesson is understanding *why you must choose the right scope and privileges*, not memorizing an "elevate" command to paste into every shell.

## 18. Diagnostic Table for Common Errors

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| `$env:NAME` changes yet vanishes in a new terminal | Edited only Process | Check `User`/`Machine` target APIs and launcher |
| `GetEnvironmentVariable(NAME,'User')` updated yet `$env:NAME` is old | Process still holds snapshot | Compare scopes; open an eligible new process |
| New terminal in IDE still has old PATH | Parent IDE holds old environment | Restart the right launcher if permitted |
| `setx` succeeds yet old CMD doesn't change | Persistent write does not update current Process | Use persistent read and a new session |
| `setx PATH ...` lost or duplicated PATH | Wrote merged Process PATH into User/Machine | Restore scope-accurate snapshot; fix update method |
| Cannot edit System variables | Missing elevated privileges, ACL, or policy | Determine rights/authorization; do not bypass |
| UAC prompts for another account; User env edited for "wrong person" | Elevated security identity's HKCU differs | Check identity and HKCU context |
| User edits value yet it reverts later | GPO/MDM/management agent reapplies config | Follow management-source runbook |
| Service misses personal User variable | Different service account and startup environment | Identify service identity and official config |
| PATH is right yet wrong program runs | Multiple executables with same name, alias/function, or PATH order | `Get-Command -All`; verify actual path |
| `GetEnvironmentVariable('Machine')` returns null | Value absent/different scope/different context | Check name/scope; do not assume Windows is broken |
| App reads User config yet runs under another account | HKCU differs by account | Inspect identity and app mechanics |
| Changed `%ProgramData%` yet still cannot write files | File/folder ACL denies access | Inspect actual object permissions rather than assuming from region name |
| PowerShell script lacks privileges even after changing ExecutionPolicy | Execution policy does not grant Registry/file rights | Check UAC token, ACLs, and policy |
| 32-bit app misses a registry setting in `HKLM\SOFTWARE` | Registry view/redirection for that key type | Verify exact location app reads; don't assume all keys behave alike |
| Machine env update broke many programs | Scope too broad | Reassess requirements; consider Process/User |
| Rolled back Registry yet process still behaves old way | Process holds snapshot or side effects already occurred | Restart right component; review transaction/recovery |

### 18.1. Six-Question Diagnostic Checklist

1. **Which variable/config is involved?** Is it in environment or app-managed settings?
2. **Who runs the program?** Interactive user, elevated admin account, service, or CI runner?
3. **Where does the current value come from?** Process, HKCU, HKLM, config file, GPO/MDM, or launcher arguments?
4. **Who has permission to modify?** Are ACLs, UAC, GPO, and change approvals satisfied?
5. **Who needs to see the new value?** A running process or processes/launchers started later?
6. **How to restore?** Scope-accurate snapshot, Registry kind check, and workload impact assessment.

## 19. Practice Exercises with Solutions

### Exercise 1 — Does a Temporary Variable Need Administrator Privileges?

You only want a test PowerShell script to use `DEMO_MODE=test` for one session, without saving for future terminals.

**Answer:** Choose **Process scope**:

```powershell
$env:DEMO_MODE = 'test'
```

This is a current-process variable; elevation is normally unnecessary to modify your own environment. If restoration is needed, save the old Process value and restore via `try/finally`.

### Exercise 2 — Choose User or Machine?

A developer installs a tool in a folder belonging solely to their account. Only that person's terminals need to resolve the tool by name.

**Answer:** **User PATH** or just **Process PATH** is usually more sensible than Machine PATH. Confirm the installer and config are organization-approved. No need to write Machine PATH if there is no machine-wide requirement.

### Exercise 3 — Why Does the Same Variable Name Have Three Values?

```text
Machine = server-a
User    = server-b
Process = server-c
```

**Answer:** The three values come from **three distinct scopes**. Process contains the constructed or modified environment block; it can differ from persistent User/Machine sources. Never use Process value as a backup for User.

### Exercise 4 — Read User and Machine Without Writing

**Requirement:** View `DEMO_MODE` across both persistent scopes on Windows.

**Answer:**

```powershell
[Environment]::GetEnvironmentVariable('DEMO_MODE', 'User')
[Environment]::GetEnvironmentVariable('DEMO_MODE', 'Machine')
```

Both commands are read-only. If they return null, verify name, scope, and identity rather than creating a Machine variable.

### Exercise 5 — Whose HKCU Does a "Run as different user" Session Belong To?

You log into Windows as User A, then open an admin tool using User B's credentials.

**Answer:** The **HKCU and User environment context of process B** may belong to User B, not User A. Verify identity before editing User scope. Elevating as User A yourself and running as User B are two different cases.

### Exercise 6 — Why Isn't Admin Group Membership Enough?

An account in the Administrators group still gets "Access denied" when writing Machine Registry from a normally opened PowerShell.

**Answer:** UAC may issue a **filtered token** for unelevated processes; permissions also depend on ACLs/policies. Do not assume group membership equals all privileges currently active. If a Machine edit is legitimately required, follow proper elevation/authorization procedures.

### Exercise 7 — Saved User Edit, Why Doesn't the IDE See It?

You wrote a persistent User variable via the Windows UI. An IDE running since earlier opens a new terminal tab yet the value hasn't changed.

**Answer:** The IDE may retain an **old process environment snapshot** and pass it to child terminals. Compare Process with persistent User; when permitted, restart **the right launcher/IDE** and test in a new session.

### Exercise 8 — How Does `set` Differ from `setx`?

```bat
set DEMO_MODE=a
setx DEMO_MODE b
```

**Answer:** `set` modifies the current CMD process's environment; `setx` is a **persistent write** command (normally User without `/M`). The open CMD does not necessarily see `b` after `setx` because it still has its own process environment.

### Exercise 9 — What Impact Does `setx /M` Have?

**Answer:** `/M` targets **Machine scope**, potentially affecting multiple accounts/processes launched afterward and usually requiring elevated privileges. Do not use `/M` for personal configuration needs; valid ACLs/approval/backup are required.

### Exercise 10 — Why Not Use `setx PATH "%PATH%;..."`?

**Answer:** `%PATH%` is **Process PATH**, which may combine Machine + User PATH plus temporary edits. Writing it back into User PATH risks duplicates, changed ordering, length/truncation errors, or losing reference semantics. Read/edit the **exact persistent scope** and snapshot first.

### Exercise 11 — Reading User PATH as a List

**Requirement:** Print only User PATH entries on Windows using PowerShell, without modifying.

**Answer:**

```powershell
$value = [Environment]::GetEnvironmentVariable('Path', 'User')
if (-not [string]::IsNullOrEmpty($value)) {
    $value -split [regex]::Escape([string][IO.Path]::PathSeparator)
}
```

Do not send output externally if paths contain sensitive details. Real edits must also handle empty/duplicate entries.

### Exercise 12 — Who Decides Write Permissions on ProgramData?

**Answer:** The **ACL of the specific folder/file**, along with the token and policies. The name `ProgramData` does not guarantee every user can create/modify all files; apps may grant permissions only to a specific subfolder.

### Exercise 13 — App Running Under a Service Account Misses Developer's Variable

A service runs under a dedicated account; the developer set a User variable in their personal terminal.

**Answer:** The service account's HKCU **differs** from the developer's, and services build environments via their own mechanisms. Use the supported service/job configuration interface; do not edit Machine env just to hide a missing service dependency.

### Exercise 14 — Does Registry Kind Matter When Editing PATH?

**Answer:** It can matter. Values stored with a type supporting references like `%SystemRoot%` carry expansion rules; taking Process PATH and writing it back as another string risks losing the original reference. For critical PATHs, save **raw persistent value and kind** per runbook, not just an expanded snapshot.

### Exercise 15 — Value Overwritten by Policy

You edit a variable in the right scope, yet the next day it reverts to the company-managed value.

**Answer:** GPO/MDM/management agents may reapply policy. Never write periodic scripts to fight policy. Identify the configuration source and request changes through administrative channels.

### Exercise 16 — Has Registry Write Permission Yet Executable Still Fails

An account can set `MY_TOOL_HOME=C:\Shared\Tools`, yet running the tool still reports inability to read a config file inside that folder.

**Answer:** Permission to write a variable **differs** from permission to read/execute the target path. Inspect filesystem ACLs on the config file and the security identity running the tool, rather than assuming configuring the environment grants access to all referenced resources.

### Exercise 17 — When to Use Run as Administrator?

A script only prints current environment variables and reports missing privileges if not elevated.

**Answer:** Do not require Administrator just to read Process/most User settings or write Process variables. First determine which action genuinely needs elevated privileges, which scope is authorized for edits, and whether a lower-privilege solution exists.

### Exercise 18 — Why Doesn't Changing an Environment Variable Edit Running Processes?

**Answer:** Processes hold **their own environment blocks**; persistent User/Machine values are not a live table continuously read by all processes. You need a process/launcher initialized or refreshed with the right environment. Never push variables directly into arbitrary running processes.

### Exercise 19 — Does PowerShell on Linux Have a Machine Registry Like Windows?

**Answer:** No. `$env:NAME` syntax works across platforms in PowerShell, yet Windows' HKCU/HKLM and persistent User/Machine APIs **do not map equivalently** to how Linux stores user/system config. Never copy Registry-management scripts straight to Linux.

### Exercise 20 — What Evidence Does a Machine PATH Change Require?

**Requirement:** List a checklist before editing a machine-wide PATH value.

**Answer:** Purpose and owner, permissions/approval, list of affected users/services, raw Machine PATH snapshot with exact registry kind, trusted directory to add, duplicate/order check, rollout timing for new processes, test verifying the right executable resolves, rollback plan, and monitoring for side effects.

## 20. Takeaways

- **Process, User, and Machine are three distinct configuration scopes.** Changing `$env:NAME` or CMD `set` primarily changes the process environment; it does not mean writing persistent User/Machine.
- **User normally relates to HKCU; Machine normally relates to HKLM.** Actual permissions depend on token/UAC, ACLs, and policy; Admin group membership does not guarantee an elevated running token.
- **Broader scope means higher risk.** If needed for one session, choose Process; if needed for one account, consider User; Machine only when the task genuinely requires it and is authorized.
- **Persistent changes do not automatically update all processes.** Terminals, IDEs, services, and tasks hold separate environment snapshots; verify both the persistent source and the actual consuming process's environment.
- **`setx` differs from `set`; never write Process PATH back into User/Machine PATH.** PATH involves ordering, duplicate entries, registry kinds, and risks of executing untrusted binaries.
- **Application config is also governed by ACLs, GPO/MDM, service identities, and filesystem paths.** Permission to edit a variable does not grant permission to access the resources it points to.
- **Snapshots and rollbacks must match scope**, capturing prior value, presence/absence, PATH order, and registry kind when needed. Rolling back the Registry does not undo side effects an application has already performed.
- **PowerShell, CMD, and Bash/WSL have different syntax and persistence models.** Never apply UAC/HKCU/HKLM as universal rules for Unix shells.
- **Practice least privilege and verifiable steps.** Read before modifying, obey policies, make minimal changes, test a new process via the right launcher, and only then consider the task complete.
