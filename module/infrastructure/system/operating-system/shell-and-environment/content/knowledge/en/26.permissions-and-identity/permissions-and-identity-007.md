# UAC and Elevated Sessions on Windows

A Windows user belonging to the **Administrators** group opens Command Prompt and tries an operation on a setting requiring administrative privileges. The system reports **Access is denied**. Yet when they choose **Run as administrator** and approve the confirmation prompt, the same operation succeeds. This does not mean the account was initially "not an administrator": **account identity**, **group membership**, **process access token**, and **resource access permissions** are distinct factors.

In the **Permissions and Identity** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson explains **User Account Control (UAC)**, how Windows creates an **elevated process session**, and the impact on CMD, PowerShell, Windows Terminal, IDEs, automation scripts, `PATH`, child processes, and exit codes. The content helps learners separate access-permission errors from path, quoting, or environment errors, while performing administrative operations in a controlled way rather than running everything with high privileges.

**Objectives after this lesson:**

- Distinguish a user belonging to the `Administrators` group from a **process running elevated**.
- Understand **UAC**, **Admin Approval Mode**, **filtered tokens**, **full/elevated tokens**, integrity levels, and their limits.
- Know how to inspect **identity, groups, privileges, and elevated status** in CMD/PowerShell using read-only tools.
- Open CMD, PowerShell, or Windows Terminal elevated via **Windows-supported mechanisms**, understanding consent/credential prompts.
- Distinguish `Run as administrator`, `runas.exe`, `Start-Process -Verb RunAs`, Task Scheduler, and service accounts.
- Predict effects on CWD, `PATH`, profiles, environments, parent shell variables, and child processes.
- Recognize `Access is denied`, cancelled UAC errors, file/registry/network errors, and non-permission tool errors.
- Design **least-privilege** deployment scenarios, elevating only the step that truly needs it and never attempting to bypass UAC.

## 1. "Administrator" Has at Least Three Easily Confused Meanings

When someone says "I am currently admin", ask precisely:

| Concept | Right question | Example |
| --- | --- | --- |
| **Account identity** | Which account is the process running under? | `DOMAIN\Alice`, `COMPUTER\Alice` |
| **Group membership** | Which groups does the account/token relate to? | `BUILTIN\Administrators` |
| **Process state and privileges** | Which enabled rights/groups and integrity level does the current access token hold? | Medium vs. High integrity; actual access rights |

An account **that is a member of Administrators** can log in and launch ordinary applications with a **filtered token**. Therefore, that application still lacks many elevated administrator privileges.

Conversely, there are processes not launched by the human sitting at the machine, such as services under the `LocalSystem` identity. They have their own permission model and **must not be equated** with a user opening PowerShell via `Run as administrator`.

**Identity does not equal permissions on every object.** ACLs, ownership, policies, token privileges, and resource protection state still influence access decisions.

## 2. What Is UAC and What Is Its Purpose?

**User Account Control (UAC)** is a Windows mechanism aimed at reducing how often applications run routinely with administrative privileges and establishing an **approval boundary** before operations requiring elevation.

In a typical UAC-enabled configuration:

1. The user logs in and opens everyday programs.
2. Programs normally run with rights suitable for non-administrative tasks.
3. When a task requires elevation, Windows may show a **consent prompt** or **credential prompt** depending on account type and policy.
4. When permitted, an **elevated process** is launched with the appropriate access token.

UAC is **not** a sandbox guaranteeing a process is safe, not an antivirus, and does not replace ACLs. An elevated program **can still be buggy or malicious** and cause greater damage when holding higher privileges.

Do not view UAC as a nuisance to disable so scripts run. If an application requests elevation for an entire workflow just to modify a file inside a personal folder, you may need to **fix the architecture or legitimate access rights**, not elevate by default.

## 3. Standard Users and Administrators Under UAC

In common configurations:

- **Standard user:** administrative operations may require entering **credentials of an appropriately privileged account** (*credential prompt*); the user does not gain a full administrator token merely by clicking Yes.
- **Administrator in Admin Approval Mode:** normally performs daily work under a **filtered token** and receives a *consent prompt* to launch high-privilege processes.
- **Special accounts/administrative rules:** built-in Administrator, domain accounts, enterprise policies, UAC settings, and application manifests can change details. Do not assume every machine displays the exact same prompt.

A command succeeding when elevated **does not prove** a standard user can do the same. In operational documentation, always record: **which privileges the command requires, which account runs it, whether a UAC prompt occurs, and whether rollback is needed**.

## 4. Access Tokens Are Central to Access Decisions

A Windows process has an **access token** representing its security context. A token typically carries information such as:

- **User SID**: security identifier of the account.
- **Group SIDs**: associated groups, which can be enabled or disabled/deny-only depending on the token.
- **Privileges**: system privileges assigned to the token; each can be enabled/disabled.
- **Integrity level**: a security label level used by Mandatory Integrity Control.
- **Other information**: logon session, token type, restrictions, elevation state, etc., depending on token type.

When Windows checks an operation, the **relevant process/thread token** is evaluated against the resource's security descriptor/ACL and additional rules. There is no formula saying "is admin = access to everything".

For example, a file may deny write permission to the current account; a High-integrity process can still need matching ACLs or specific privileges to perform an operation. **Elevation does not rewrite all ACLs** and does not unlock locked files.

## 5. Filtered Token vs. Full Token in Admin Approval Mode

For an account in Administrators when **Admin Approval Mode** applies, Windows typically creates an environment using a **filtered token** for everyday tasks while allowing processes to launch with a **full administrator token** after appropriate elevation steps.

Simple conceptual model:

```mermaid
flowchart TD
    A["Log in with Administrators account"] --> B["Normal apps use filtered token"]
    B --> C["Terminal/CMD/PowerShell at standard level"]
    B --> D{"Request to open elevated process?"}
    D -->|No| E["Continue with current token"]
    D -->|Yes| F["UAC consent/credential per policy"]
    F -->|Valid approval| G["New process with elevated/full token"]
    F -->|Denied or cancelled| H["No elevated process created"]
```

This diagram is a **typical model**, not a claim that every Windows machine always has two tokens in the exact same way. Enterprise policies, UAC configuration, and special accounts can differ.

**Key point:** elevation typically creates **a different process**; it is not mutating the currently running terminal's token from Medium to High via a `set` command or an environment assignment.

## 6. Integrity Level: Medium, High, and System Are Not "Account Ranks"

Windows enforces **Mandatory Integrity Control (MIC)** with common levels:

| Integrity level | Typical context | Right way to understand |
| --- | --- | --- |
| Low | Processes restricted in certain sandbox models | Not determined by username alone |
| Medium | Many desktop applications running normally | Does not mean "not in Administrators" |
| High | Common elevated administrator processes | Has additional appropriate rights/token, still subject to ACLs and policies |
| System | Certain system processes | Not a "stronger admin" button for users |

MIC is an **additional layer** for access control. A typical rule such as *no write up* restricts lower-integrity processes from writing to higher-integrity objects.

An `Access is denied` message can originate from DACLs, MIC, special rights, policies, or other protection mechanisms. Do not use integrity level as the sole deduction for every access error.

## 7. Inspecting Process Identity with `whoami` in CMD

The following commands are **read-only** and can run from CMD or PowerShell on Windows:

```bat
whoami
whoami /user
whoami /groups
whoami /priv
```

Purpose of each command:

- `whoami`: shows the account name in the current security context.
- `whoami /user`: displays the user's name and **SID**.
- `whoami /groups`: lists groups and group attributes in the token, including the integrity label when displayed.
- `whoami /priv`: lists privileges assigned to the token and their corresponding states.

To view more details in one command, there is `whoami /all`. However, output can contain domain names, SIDs, and sensitive configuration info; **do not paste all of it into public logs**.

What to compare is output from the **two windows themselves**: normal CMD and elevated CMD after user approval. Both windows can show the same account name while having **different group attributes and integrity levels**.

## 8. Reading `whoami /groups` Output Without Confusing Groups with Effective Rights

In the token of a normally running process, `BUILTIN\Administrators` may still appear yet carry an attribute like **Deny only** due to UAC filtering. That differs from a group being **enabled** to grant access.

Some integrity SIDs used on Windows:

| SID | Corresponding integrity level |
| --- | --- |
| `S-1-16-4096` | Low |
| `S-1-16-8192` | Medium |
| `S-1-16-12288` | High |
| `S-1-16-16384` | System |

These values help interpret the `Mandatory Label` line when inspecting tokens. Do not rely strictly on **localized description strings** in `whoami` as a security-decision parser. Console output can vary by version, locale, and permissions.

A token with High integrity **does not prove** every task will succeed: access still depends on DACLs, policies, specific privileges, and applications.

## 9. What Does `whoami /priv` Tell You?

`whoami /priv` output can list privileges such as `SeChangeNotifyPrivilege`, `SeBackupPrivilege`, or `SeDebugPrivilege`, depending on the token and policy.

Distinguish:

1. **Absent:** the token does not have that privilege.
2. **Present but disabled:** the privilege is assigned yet not currently enabled for relevant operations.
3. **Enabled:** the privilege is currently enabled per token state.

`Disabled` **does not mean lacking the privilege**, and `Enabled` **does not bypass every other ACL**. An application can enable certain assigned privileges through appropriate APIs per OS rules, yet cannot invent a privilege absent from the token merely with `set`.

**Do not grant or enable sensitive privileges yourself** just for an example. The goal here is reading states and explaining why a command fails or requires elevation.

## 10. PowerShell: Checking Whether the Administrator Group Is Effective in the Token

In PowerShell running on **Windows**, you can inspect the current token:

```powershell
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = [Security.Principal.WindowsPrincipal]::new($identity)

[pscustomobject]@{
    Identity = $identity.Name
    AdminGroupEnabled = $principal.IsInRole(
        [Security.Principal.WindowsBuiltInRole]::Administrator
    )
}
```

This is a **read operation** and does not trigger a UAC prompt. Under standard UAC settings, an elevated PowerShell session of an administrator account will report `AdminGroupEnabled=True`, whereas a session running with a filtered token can return `False` even though the account belongs to Administrators.

Limitations:

- `IsInRole(Administrator)` checks **effective Administrators role in the token**; it does not prove every file/service/registry access will be permitted.
- `WindowsIdentity` and `WindowsPrincipal` types belong to the Windows security context; **do not apply verbatim** to PowerShell 7 running on Linux/macOS.
- A process running with a special token or created under custom policy may need task-specific permission evaluation instead of a single Boolean.

Do not try to "measure admin rights" by writing test files into `C:\Windows` or `HKLM`: such actions can modify the system. Use token-reading APIs first, then check specific resource rights only when genuinely needed.

## 11. Distinguishing the Administrators Group from Administrative Rights on a Resource

To operate on a file, Windows inspects its **security descriptor**, containing the DACL and other protection info. A token with the Administrators group enabled can pass checks in many common ACLs, yet:

- A DACL may not grant the desired right to that group.
- A **deny** rule can restrict access.
- Ownership and permission to edit ACLs differ from permission to write contents.
- A program may be blocked by policy, Controlled Folder Access, or another protection feature.
- A folder shared over the network must account for **share permissions** alongside **NTFS permissions** and remote authentication context.

In CMD, run a **read-only** command to inspect the DACL of a path you are permitted to check:

```bat
icacls "%USERPROFILE%\Documents"
```

If the Documents folder was relocated or does not exist, the command may error. Do not assume from that error that UAC is blocking; verify the exact path with quoting and actual read permissions.

`icacls` has options to **edit ACLs**, yet this lesson only illustrates **reading**. Do not use `/grant` or `/reset` on system folders to "fix" errors without understanding the permission policy.

## 12. UAC Consent Prompt, Credential Prompt, and Secure Desktop

When a user requests elevation, Windows may display:

- **Consent prompt**: asks an administrative user whether to allow a program to launch with elevated privileges.
- **Credential prompt**: asks for credentials of an authorized account, commonly seen for standard users.
- **Secure desktop**: in many configurations, the prompt renders on a secure desktop to reduce the chance of ordinary applications interfering with the confirmation UI.

Appearance and authentication requirements depend on **UAC policy**, account, program type, and organizational configuration. Never promise the prompt will always have the same text, color, or layout.

When a prompt appears, the user should **inspect the application name, origin, publisher, and purpose** before approving. Do not turn deployment instructions into "click Yes on every prompt".

Entering credentials or approving UAC must be performed **by an authorized user/system**; never build scripts trying to suppress confirmation steps.

## 13. Elevation Is a Process-Creation Request, Not Changing an Environment Variable

In CMD:

```bat
set "IS_ADMIN=true"
```

and in PowerShell:

```powershell
$env:ELEVATED = '1'
```

only **set strings in the environment**. Those values **do not alter the access token**, do not raise integrity level, and do not add groups/privileges to the token. An application checking an `IS_ADMIN` variable to decide to skip permission checks is an insecure design.

Similarly, running `chmod` in WSL, editing `PATH`, or renaming an executable will not make Windows grant a full administrator token.

**The source of permission decisions is the OS security context/token and access checks**, not a window title, terminal color, or an `ADMIN=YES` variable. Programs should rely only on OS-supported permission APIs and still handle actual access errors.

## 14. Opening an Elevated CMD via the Windows UI

On a Windows machine you are authorized to administer, the common interactive procedure is:

1. Open **Start** or the application search tool.
2. Search for **Command Prompt**.
3. Select **Run as administrator**.
4. Carefully inspect the UAC prompt and **confirm only if it is the right program, right purpose, and you are authorized**.
5. In the new window, run `whoami /groups` and `whoami /priv` to compare with a normal CMD window.

If you have no genuine administrative need, you **do not need** to open an elevated window to practice read-only commands. Demonstrating how to open elevated sessions does not authorize modifying organizational machines without permission.

Elevated windows and normal windows **coexist**. Closing the elevated window does not automatically undo persistent changes its programs made, and a normal CMD window does not turn elevated simply because you approved a prompt for a new window.

## 15. Opening Elevated PowerShell via `Start-Process -Verb RunAs`

On **Windows**, PowerShell supports asking Shell to execute the `runas` verb:

```powershell
# Run only if you genuinely need an administrative session and are authorized.
Start-Process -FilePath 'powershell.exe' -Verb RunAs -ArgumentList '-NoProfile'
```

When permitted and supported by the environment, Windows launches **another PowerShell process** through the appropriate elevation flow. A UAC prompt may appear; the user may decline.

Notes:

- `powershell.exe` is typically **Windows PowerShell 5.1**, not identical to `pwsh.exe` from PowerShell 7+.
- `-NoProfile` only skips loading the PowerShell profile in the new session; it **does not grant privileges**.
- `-Verb RunAs` requires ShellExecute/Windows shell mechanisms; **it is not cross-platform for Linux/macOS**.
- Do not arbitrarily combine `-Verb RunAs` with options requiring non-shell process creation such as redirecting standard streams in the same call.
- Code **does not auto-run silently** in this lesson; if executed, it can open a new window and raise a UAC prompt requiring real human review.

If you want PowerShell 7+, verify `pwsh.exe` is installed and resolved from a trusted path, then select the appropriate executable. **Do not assume every machine's `PATH` includes `pwsh`.**

## 16. A Preview Exercise Requiring No Elevation

Before opening high privileges, record environment and token from a normal session:

```powershell
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = [Security.Principal.WindowsPrincipal]::new($identity)

[pscustomobject]@{
    User          = $identity.Name
    HasAdminRole  = $principal.IsInRole(
        [Security.Principal.WindowsBuiltInRole]::Administrator
    )
    ShellVersion  = $PSVersionTable.PSVersion.ToString()
    ProcessId     = $PID
    CurrentFolder = (Get-Location).Path
}
```

Run the **same read-only snippet** again in an elevated session (if permitted to open one). Compare:

- `User` may match for an admin *consent prompt*, yet **can differ** when authenticating with another admin account's credentials.
- `HasAdminRole` typically reflects the different tokens between filtered and elevated processes.
- `ProcessId` must differ because these are **two processes**.
- `CurrentFolder` is not guaranteed to match.
- `ShellVersion` does not change solely due to elevation, unless you launched a different executable/version.

Do not use `ProcessId`, account name, or current folder path as the **sole proof** of elevated status.

## 17. `Run as administrator` Differs from `runas.exe /user`

Windows provides `runas.exe` for **running a program under another identity** (under appropriate authentication conditions).

Syntax example provided to **contrast**, not required to run:

```bat
rem Illustrative example; target account must be permitted and verified:
rem runas /user:COMPUTER\Operator cmd.exe
```

Key differences:

| Mechanism | Primary goal | Guarantees an elevated process? |
| --- | --- | --- |
| **Run as administrator** | Requests elevation via UAC/Windows Shell mechanism | Only if the request is allowed and executes successfully |
| `Start-Process -Verb RunAs` | Asks Windows Shell to launch elevated | No if cancelled/insufficient authority |
| `runas.exe /user:...` | Runs under **another account** | **No**; a different identity is not necessarily elevated |
| `Start-Process -Credential` | Runs under different credentials where platform supports it | **Not equivalent** to `-Verb RunAs` |

Switching identity can entail **different profiles, HKCU, network drives, file permissions, and environment**. Conversely, elevating with the same account generally keeps the identity while changing the token and access capabilities.

Do not use `runas` or `-Credential` as a method to "bypass UAC". In enterprise environments, obey authorization policies and approval workflows.

## 18. `Start-Process -Verb RunAs` Can Be Cancelled or Fail

A user can choose **No/Cancel** at the UAC prompt; the system can also block it by policy. Do not continue scripting as if an elevated process was created.

Error-handling example when requesting to launch a known application:

```powershell
try {
    Start-Process -FilePath 'powershell.exe' -Verb RunAs -ArgumentList '-NoProfile' -ErrorAction Stop
    Write-Output 'The request to launch the process succeeded.'
}
catch {
    Write-Warning ('Could not open elevated process: {0}' -f $_.Exception.Message)
}
```

The message above only states that the `Start-Process` call did not error at process creation; it **does not certify** that an administrative script inside has completed. If a workflow needs results, there must be a mechanism to **wait for the process, collect exit code, or exchange output safely**.

Do not use `catch` to automatically switch to an unauthorized fallback or suppress prompts. When denied, report the error clearly and halt the elevation-requiring task.

## 19. Windows Terminal: Distinguishing Windows/Tabs from Shells Inside

**Windows Terminal** is a GUI application that can host multiple profiles such as CMD, Windows PowerShell, PowerShell 7+, or WSL. What matters for permission checks is the **security context of the process executing the command**.

Do not rely on:

- A tab title containing `Administrator` manually set by a user.
- Prompt colors or terminal icons.
- Windows Terminal having opened an elevated tab previously.
- An `ADMIN=1` variable in the shell.

Instead, inside the **exact tab executing commands**, check `whoami /groups` or the appropriate `WindowsPrincipal` API.

When Windows Terminal is opened elevated via a valid mechanism, child shells spawned from it **can inherit the corresponding token**. However, profile configurations, how tabs/instances are spawned, and policies can affect results; verify **each session** rather than assuming every tab has High integrity.

## 20. Elevated CMD and PowerShell Are Different Processes from the Calling Process

A standard process cannot **mutate its own access token** into a full administrator token just by running `setlocal`, `export`, or a variable assignment.

When you launch an elevated process from a normal PowerShell:

```text
Normal PowerShell (process A)
    token: filtered / medium (typical)
    own PATH, CWD, local variables
         |
         +-- requests Windows Shell / UAC
                    |
                    +-- Elevated PowerShell (process B)
                        token: elevated / high (if allowed)
                        B's environment/CWD set by launcher
```

Process B cannot send an `$env:VAR = 'new'` change backward to **edit A's environment block**. To return results, use IPC, protected output files, captured stdout via supported patterns, or another process/job contract.

Assuming "A is B's parent so B can modify A's variables" is wrong for standard process environment models. **Elevation and inter-process data passing are two separate problems.**

## 21. `PATH` and Profiles Can Differ Between Normal and Elevated Sessions

Running `where.exe mytool` in normal CMD or `Get-Command mytool` in normal PowerShell can find an executable, yet running elevated fails to find it. This is not necessarily a UAC bug.

Possible causes include:

1. The elevated session opened under a **different account**, bringing a different User environment/profile.
2. The launcher used a different **environment snapshot** or was opened before/after `PATH` was updated.
3. Shell startup/profiles add or modify `PATH` in one session and not the other.
4. CWD differs; the command was invoked with a relative path.
5. Multiple versions of a tool share the same name; **`PATH` order** decides which executable is found.

In PowerShell, use **read-only** commands:

```powershell
[pscustomobject]@{
    User       = [Security.Principal.WindowsIdentity]::GetCurrent().Name
    Executable = (Get-Process -Id $PID).Path
    Cwd        = (Get-Location).Path
}

Get-Command -Name 'mytool' -ErrorAction SilentlyContinue |
    Select-Object Name, Source, CommandType
```

`mytool` is an example name; if the program is absent, empty output is expected. **Do not paste your entire `PATH` or real environment into public logs** when internal configuration details are present.

If a tool is not found, check the **absolute path and trusted executable**, rather than arbitrarily adding every folder to Machine Path. **Elevation does not automatically fix `PATH`.**

## 22. Working Directory and Relative Files After Elevation

Suppose a script reads:

```powershell
Get-Content -LiteralPath '.\settings.json'
```

`.\settings.json` resolves relative to the **executing process's current working directory**, not relative to the script file's location. If an elevated app launches in a different CWD, the script may report **file not found** even with sufficient read permissions.

In a PowerShell script, to access resources next to the `.ps1` file itself, `$PSScriptRoot` is commonly used:

```powershell
# Read-only, when settings.json actually exists.
$configPath = Join-Path $PSScriptRoot 'settings.json'
if (-not (Test-Path -LiteralPath $configPath)) {
    throw "Configuration not found: $configPath"
}
Get-Content -LiteralPath $configPath -ErrorAction Stop
```

`$PSScriptRoot` has proper meaning when code runs inside a script/module context. In an interactive terminal, this variable can be empty, so verify the context before copying.

When spawning a new process, you can specify `-WorkingDirectory` **explicitly and reliably**, yet do not assume that parameter equates to folder access permission.

## 23. Elevation Does Not Fix Execution Policy or PowerShell Parser Errors

These three errors are distinct:

| Error | Example symptom | Diagnostic direction |
| --- | --- | --- |
| **UAC/access permissions** | `Access is denied` when modifying administrative resources | Token, ACL, integrity, policy |
| **PowerShell Execution Policy** | A `.ps1` is blocked per execution policy/signature | Effective policy, file origin, signature, and organizational rules |
| **Syntax/quoting error** | Parser reports missing quotes or unknown command name | PowerShell syntax, `argv`, paths, `PATH` |

Opening PowerShell via `Run as administrator` **does not mean** a blocked `.ps1` becomes legitimate to run. Execution Policy is also not a security boundary equivalent to ACLs or UAC; do not use it in place of access control.

To **read** the effective policy:

```powershell
Get-ExecutionPolicy -List
```

This command only observes. Changing machine-wide policy, skipping signature checks, or disabling UAC just to run an unverified file is not recommended. When policies come from Group Policy, work through organizational administrative channels.

## 24. Application Manifests Can Request Privilege Levels at Launch

Windows applications can embed an **application manifest** specifying `requestedExecutionLevel`. Familiar choices:

| Manifest level | General meaning |
| --- | --- |
| `asInvoker` | Runs at a token level matching the launching process, without actively requesting elevation via manifest |
| `highestAvailable` | Requests the highest level available for the identity and policy; does not grant standard users full administrator |
| `requireAdministrator` | Requires an elevated administrator token to launch; Windows may ask for consent/credentials or deny |

A `requireAdministrator` application can trigger a UAC prompt immediately when opened from Explorer. Do not strip manifests or tamper with options through unauthorized means to bypass restrictions.

Manifests and elevation also affect **compatibility** with legacy mechanisms such as UAC file/registry virtualization, which has very specific conditions and is not designed to replace storing data in valid directories.

**Good application design:** UI and routine work run with least privilege; only steps truly requiring system changes request elevation, with clear data boundaries and confirmations.

## 25. UAC File/Registry Virtualization Is Not a Permission-Granting Mechanism

Windows provides compatibility behavior for **certain legacy applications** that are not UAC-aware—particularly interactive 32-bit applications meeting specific conditions—by redirecting certain write operations into a per-user area.

This can make an older program appear to "succeed in writing" to a protected path while data actually resides in a virtualized location. **Do not generalize this assumption** to 64-bit applications, executables with manifests, Windows Services, elevated processes, or all registry branches.

Hence, if a config file "disappears" between an old app and a new app, inspect the **actual storage path, identity, and compatibility mechanism** rather than immediately granting admin rights to the whole app.

Virtualization is neither a data-protection sandbox nor a substitute for proper file placement. Modern apps should store personal data where Users have access and write system-wide changes only where administration belongs.

## 26. Task Scheduler and the **Run with highest privileges** Option

Windows Task Scheduler can run a task under a **configured security context**. The **Run with highest privileges** option requests running the task with the highest privilege level suitable for that account/permissions and applicable policy.

**Do not interpret this option as granting administrator rights to any standard user.** It does not turn an unauthorized account into an administrative account, nor does it guarantee the job succeeds when ACLs or policies block it.

A task can differ from a terminal session in:

- **Actual user/account** used when registering the task.
- **Logon type** and ability to access network resources.
- **Working directory** (many tasks fail due to relative paths).
- **Environment, `PATH`, profile**, and launch timing.
- **Interactive session**: a task may run without a desktop to show a UAC prompt.
- **Token level** per the task's options and authorized rights.

If an automated task genuinely needs administrative privileges, **pre-authorize/configure the task** by an authorized administrator rather than trying to click a UAC prompt from a non-interactive job.

## 27. A Windows Service Is Not a "Run as administrator" CMD

Windows Services are started by the Service Control Manager under a configured account, such as `LocalSystem`, `NetworkService`, `LocalService`, a user account, or a managed service account.

These identities have **their own token models, system rights, network identities, and profiles**. A service running under `LocalSystem` should not be treated as "the logged-in user's elevated PowerShell window".

Typical constraints:

1. A service lacks a normal interactive desktop for a user to approve a UAC prompt.
2. `HKEY_CURRENT_USER` points to the **process's user context**, not necessarily the person sitting at the screen.
3. Mapped drives (`Z:`, etc.) in a desktop session are **not guaranteed present** in a service session.
4. CWD may differ from the executable's installation directory.
5. Services can require **minimum ACLs** on log, config, and data directories instead of running with full machine privileges.

A task can succeed from elevated CMD yet fail inside a service due to **different account, logon/session, environment, or ACLs**. Do not conclude the service "lacks UAC" solely from that difference.

## 28. CI Runners or Build Agents Run Under Their Own Token

A CI agent on Windows can operate as a **Windows Service**, scheduled task, or interactive process. Workflows therefore need to specify clearly:

```text
agent identity
appropriate token / groups / integrity
working directory
process environment
tool executable and version
filesystem/network access
exit status contract
```

If a build job only needs to write into the workspace, configuring **workspace ACLs** and agent credentials with the exact required permissions is usually far better than running the **entire agent elevated**.

If a driver/service installation step requires administrator rights, place it into an **authorized deployment stage** or separate administrative runner, isolated from steps processing untrusted source code.

**Never expect a UAC prompt in unattended CI.** A dialog nobody can approve can hang the job; scripts must fail cleanly or run from a legitimately pre-provisioned security context.

## 29. UAC and Remote Windows Administration

When using SSH, PowerShell Remoting/WinRM, or remote administration tools, **do not copy interactive terminal assumptions verbatim**:

- No UAC prompt may appear on the user's local machine/desktop.
- Tokens are issued according to **remote logon type**, credentials, and policy.
- Local administrator accounts can be subject to **remote UAC token filtering/restrictions** in certain remote administration scenarios.
- Domain accounts, Group Policy, endpoint permissions, and remoting configurations may differ.
- Accessing a third network resource from the remote session can be blocked by **delegation/second-hop** restrictions; this does not automatically mean "not elevated".

Consequently, a command that works when sitting at the machine using **Run as administrator** is not guaranteed to work identically over remoting.

**Do not disable remote token filtering or UAC policies just to make a symptom vanish** without a security review. Inspect endpoint permissions, authorized groups, and organization-approved remote management mechanisms.

## 30. Mapped Network Drives and UNC Paths When Elevated

For example, a user sees drive `Z:` in Explorer, yet elevated PowerShell or a scheduled task reports it does not exist:

```powershell
# Read-only; drive Z: may not exist on the learner's machine.
Get-PSDrive -Name Z -ErrorAction SilentlyContinue
```

Mapped network drives can be tied to a specific **logon/session/security context**. Processes running in another context **do not always share the same drive mappings**, even when the account looks identical on screen.

For SMB resources, when access is permitted, a UNC path `\\server\share\folder` expresses the network resource more explicitly than a per-session drive letter. Yet UNC **does not grant network permissions on its own**: credentials, share ACLs, filesystem ACLs, and network connectivity are still required.

Do not edit the registry to force all elevated processes to see mappings just because a script struggles with paths. Design jobs to use **paths and credentials suitable for the actual context**, without putting passwords into command lines or batch files.

## 31. Administrator on Machine A Does Not Mean Administrator on Machine B

UAC/elevation occurs in the **context of a specific machine and token**. A process holding local administrator rights on your laptop **does not automatically receive** administrative rights on a server or database.

When accessing remote SMB or APIs, the server evaluates the supplied identity/authentication and the **server's** ACLs/policies, never blindly trusting a client just because it runs at High integrity.

An `Access is denied` error when writing to a share can involve:

- Share permissions.
- NTFS DACL on the server.
- Network credentials/tokens used over the wire.
- Endpoint policies, group memberships, or network logon restrictions.
- Locked directories/files or other path/network errors.

**Do not conflate "local elevation" with "remote authorization".** In diagnostics, state clearly **which machine makes the decision**, which account was authenticated, and which operation was denied.

## 32. WSL `sudo` Is a Linux Privilege, Not Windows UAC Elevation

Inside Windows Subsystem for Linux (WSL), the Linux shell has its own users, UID/GID, and `sudo` mechanism:

```bash
# Read-only Linux user info inside WSL.
id
id -u
```

`sudo` (when configured and authorized) typically requests elevated privileges **inside the Linux environment**. It is **not** equivalent to `Run as administrator` for switching a Windows access token to elevated.

Similarly, opening Windows Terminal elevated should not lead you to assume every process inside WSL runs with UID 0. Boundaries exist between the Linux filesystem, mounted Windows paths, Windows identities, and the two systems' permission checks.

When invoking a Windows executable from WSL, inspect the **actual Windows process and security context** of that executable. Never use `sudo` or `chmod` as a "fix" for an unanalyzed Windows ACL error.

## 33. "Access is denied" Does Not Automatically Mean "Must Run as Administrator"

An access error can result from:

| Cause group | Example | Appropriate check |
| --- | --- | --- |
| **DACL/ACL** | User lacks write permission on folder | Read-only `icacls`, check account |
| **UAC filtered token** | Valid admin operation requires full token | Check token and policy; request elevation properly |
| **MIC/integrity** | Low-integrity process tries writing to higher object | Inspect integrity labels/token |
| **Sharing/lock** | File open in share-denying mode | Identify process holding file; do not auto-elevate |
| **Policy & system protection** | Folder blocked by specialized protection | Read relevant policies/event logs |
| **Wrong identity** | Task runs under another account | Check `whoami` inside the exact process |
| **Network authorization** | Share allows read yet forbids write | Share ACL, NTFS ACL, remote credentials |
| **Path or formatting** | Relative path, missing quotes | Print **non-sensitive** resolved path, check CWD |

When fixing errors, start from the **exact denied operation and resource**. Do not run an entire pipeline with administrative rights just to avoid debugging a wrong path.

## 34. Per-User Installation Helps Avoid Unnecessary UAC Prompts

Some tools support **user-scoped** installation—for example, a folder under the user profile—instead of modifying `Program Files` or `HKLM`.

Selection model:

- **Single account use:** install where the user is permitted, updating **User Path** if needed and allowed.
- **Machine-wide use:** install through a trusted installer, authorized administrative operation, with rollback capability.
- **CI use:** pre-provision toolchains on runners, package caches, or managed environments/containers without elevating mid-job.

**Do not alter ACLs of `C:\Program Files` or `C:\Windows` to grant Everyone write access** so normal users can write there. Weakening protection on system directories creates the risk of replacing executables used by high-privilege processes.

Conversely, with per-user installs, control `PATH` and binary sources: an elevated process launched without clear configuration can accidentally pick an executable from a directory writable by standard users.

## 35. `PATH` and Writable Directories Pose Risks in Elevated Sessions

When a high-privilege process locates a program by **bare name**, for example:

```powershell
# Illustrative call syntax only; DO NOT run without knowing the executable.
# & 'my-helper.exe'
```

command search order can lead to an unintended binary location. If a prioritized directory allows lower-privilege accounts to write files, the risk rises sharply when an elevated process executes code from it.

Safe practices:

1. Use **absolute paths** to verified executables for administrative operations.
2. Verify signatures/provenance, versions, and hashes per enterprise procedures when needed.
3. Never take `PATH` or working directory from untrusted input to invoke elevated tools.
4. Do not automatically trust an alias/function/script just because `Get-Command` finds a familiar name.
5. Allow only necessary directories in an administrative process's environment.

In PowerShell, `Get-Command -All <name>` helps observe identically named matches; do not treat its output as a safety certification.

## 36. Credentials, Secrets, and Passwords Do Not Belong Embedded in Batch Scripts

Never put hardcoded administrative credentials into:

```bat
rem DO NOT use:
rem set "ADMIN_PASSWORD=plain-text-secret"
rem some-tool.exe --password plain-text-secret
```

Environment variables, command lines, and logs **are not secure secret stores**. They can be inherited by child processes, captured in traces, leaked in logs, or read by subjects with appropriate privileges.

If operations must run under another administrative identity, use **Windows credential prompts, managed identity/service accounts, or a secret manager** per policy. Never force users to send passwords over chat or enter them into unverified scripts.

**A UAC prompt is not a password-passing API for automation.** Non-interactive tasks must be pre-provisioned with authorized identities/permissions rather than trying to read/automate UI prompts.

## 37. High-Privilege Script Execution Requires Controlling Code Sources and Inputs

Before running an elevated `.cmd`, `.ps1`, or executable:

- Verify **provenance, signature/hash, or review workflow**.
- Read the **write/delete/registry/service/network operations** the code will perform.
- Check whether config files, plugins, and imported modules load from **user-writable directories**.
- Never use `Invoke-Expression` to execute strings from inputs, logs, or untrusted files.
- In CMD, avoid concatenating data into `cmd /c` strings containing `&`, `|`, `>`, `<`, `%`, or quotes.
- Separate data from code; use typed parameters, argument vectors, or schema-validated config files where supported.

**Elevation amplifies the impact of injection bugs.** String-concatenation patterns that are already risky in normal processes can wreck machine configuration if run elevated.

Many tools provide `-WhatIf` or `--dry-run`; use them only after **verifying they truly suppress side effects** in that specific code/tool. Never assume a `DRY_RUN=1` variable automatically protects every command.

## 38. Least-Privilege Model for Automated Tasks

A workflow can be split into three phases:

```mermaid
flowchart LR
    A["Non-elevated: read input, parse, validate"] --> B["Preview operation plan"]
    B --> C{"Any step genuinely needs admin rights?"}
    C -->|No| D["Execute with standard privileges"]
    C -->|Yes| E["Authorized approver / pre-authorized job"]
    E --> F["Execute minimal step with matching token"]
    F --> G["Record result and exit code, no secret leaks"]
```

For example, an app needs to update a service. Reading configs, validating JSON, and computing the plan **do not necessarily require elevation**. Only the step interacting with the Service Control Manager to modify the service per policy may need admin rights.

Limiting the **surface area of elevated code** reduces risks from user data, arbitrary plugins, unvetted dependencies, and shell quoting bugs.

**Least privilege does not mean forcing low rights everywhere regardless of reality.** If a task genuinely needs administrator, request the **right privilege, at the right time, with the right approver**—never hide the requirement or silently loosen ACLs.

## 39. Exit Status and Logging When Users Decline Elevation

An administrative script can fail because:

1. Elevation cannot be requested due to executable/OS non-support.
2. The user cancels the UAC prompt.
3. Policy blocks it or credentials are invalid.
4. The elevated process opens, yet the **inner task** fails.
5. The process completes, yet the caller **fails to capture the exit code**.

In CLI/CI, distinguish at least:

```text
REQUEST_DENIED: could not open elevated process
STARTED: new process created
TASK_FAILED: process ran yet operation failed, specific code
TASK_OK: operation completed per contract, success code
```

These are **illustrative application status labels**, not standard Windows exit codes. When catching exceptions from `Start-Process` or invoking an executable with `ExitCode`, emit **distinct error codes and diagnostic messages** per your application contract.

Do not write `echo Success` right after spawning an elevated window and treat it as proof the service was configured. Nor should you log passwords, tokens, full environments, or sensitive config contents to "prove" an error cause.

## 40. Case Study: Account in Administrators Yet `Access is denied`

**Context:** a technician uses an account added to `Administrators`. They run an admin tool from normal CMD and receive a denial error.

Diagnostic workflow:

1. Inside the **exact failing CMD**, run `whoami /user`, `whoami /groups`, `whoami /priv`.
2. Determine whether the token is UAC-filtered and check current integrity level.
3. Check whether the resource/tool **genuinely requires elevation** or simply needs a different ACL.
4. If authorized, open an elevated process via the Windows UI, inspect the UAC prompt, and confirm deliberately.
5. Compare tokens across both processes instead of concluding from the account name.
6. Run the real operation **only after verifying change scope**.

**Explanation:** membership in Administrators does not mean all processes hold a full token. Yet if the tool still errors after elevation, **do not conclude "needs more admin rights" again**; the issue may be DACL, path, policy, or service reachability.

## 41. Case Study: Elevated PowerShell Still Cannot Write to an SMB Share

**Context:** elevated PowerShell on machine A cannot write to `\\fileserver\team\reports`. The user assumes "admin on A must be able to write everywhere".

In reality, `fileserver` enforces authorization based on the **network logon security context**, share permissions, NTFS permissions, and its own policies.

Check order:

1. Identify the account used to access the share, not only the shell account on machine A.
2. Check connectivity, DNS, UNC path, and share rights via approved tools.
3. Inspect server-side share ACL and NTFS ACL through an authorized administrator.
4. Distinguish network errors, file locks, file paths, and access denied.
5. Avoid granting broad rights to `Everyone` or disabling remote restrictions.

**Conclusion:** an elevated local process does not make an account an administrator on a remote server; permissions must be granted where the resource is protected.

## 42. Case Study: After Opening Elevated PowerShell, a CLI Vanishes from `PATH`

**Context:** in normal PowerShell, `Get-Command tool` returns a path. In elevated PowerShell, the command is not found.

Diagnostic path:

```powershell
# Read-only; 'tool' is an illustrative name.
Get-Command -Name tool -All -ErrorAction SilentlyContinue |
    Select-Object Name, Source, CommandType

[Security.Principal.WindowsIdentity]::GetCurrent().Name
(Get-Location).Path
```

Check whether the elevated process uses a **different account, different shell version, different profile, different `PATH` snapshot**, or different CWD. Then invoke the exact executable via a **verified absolute path**, rather than immediately altering system `PATH`.

Especially, never blindly copy `PATH` from a normal session into an elevated session and run bare tool names: normal `PATH` may contain directories writable by non-admin users, increasing executable-hijacking risk.

## 43. Case Study: CI Fails Installing a Tool That Works Manually

**Context:** an installer succeeds when a technician clicks Run as administrator, yet fails inside a non-interactive Windows CI runner.

Possible causes:

- The agent runs under a standard/service account lacking a sufficiently privileged token.
- The runner has no interactive desktop to approve a UAC prompt.
- The installer requires modifying `HKLM`, `Program Files`, or services.
- Runner environment, `PATH`, CWD, or permissions differ from the technician's terminal.

**Right design:** prepare the runner image/VM through an administrative process, separating high-privilege installation steps from regular builds; or use a per-user toolchain if functionality allows.

Never simulate keystrokes to accept UAC prompts, store admin passwords in CI scripts, or change machine-wide UAC policy just to make a job pass. CI should report **missing permissions/incomplete provisioning** with a clear exit code if the runner is not properly prepared.

## 44. Case Study: Task Scheduler "Run with highest privileges" Yet Config File Not Found

**Context:** the task is configured with highest privileges, yet a script reading `.\config.json` reports missing file.

The highest-privileges option does not mean CWD equals the script directory. Check:

1. **Account** the task runs under and file read permissions.
2. **Start in / Working directory** of the task; where relative files resolve from.
3. **Absolute path** to script/config.
4. `$PSScriptRoot` in `.ps1` or `%~dp0` in `.cmd` to get the script directory (in appropriate context).
5. Task environment, drive mappings, and logon session.

Do not let running a task elevated mask a "config not found" error. Distinguish **path resolution** from **file authorization**.

## 45. Case Study: `runas.exe` Switches Identity Without Granting Expected UAC Elevation

**Context:** a user runs `runas /user:...` to open CMD under another admin account, then notices an operation still lacks expected permissions.

`runas.exe` handles **logging in/running under another identity**; elevation **is not guaranteed merely by switching accounts**. Inspect the new process's token, UAC policy, and logon type used.

Also, the new account may have:

- Different `USERPROFILE` and `HKEY_CURRENT_USER`.
- Different network credentials and drive mappings.
- Different User `PATH`, config files, or PowerShell profile.
- Different resource ACL access.

If the goal is elevating the **same account**, use the Windows-supported elevation flow with authorized approval. If the goal is **another account**, treat it as an identity switch requiring its own authentication and permission checks, not a way to turn off UAC.

## 46. Case Study: Requiring Administrator Just to Write Logs into Program Files

**Context:** an application places logs next to its executable inside `C:\Program Files\Vendor\App`, so every launch demands elevation.

Usually better architectural solution:

1. Separate machine-wide executables/configs from **runtime-mutable data**.
2. User-only data: choose a user-permitted folder, such as an app location under `%LOCALAPPDATA%` when appropriate.
3. Shared data: choose a managed shared data area like `ProgramData`, granting **ACLs for exact groups and operations** per policy instead of opening system folders to everyone.
4. Only the installer/updater of shared components needs administrator when required.
5. Verify migration and rollback; never let a high-privilege executable load plugins from folders writable by untrusted users.

This example shows **proper data placement and proper ACLs** usually solve the problem far better than forcing everyday processes to run elevated.

## 47. Checklist for Safely Diagnosing "Needs Administrator Rights"

When a script or command reports needing high privileges, follow this order:

1. **Describe the operation:** does the program need **read or write**, and on which object (file, registry, service, network share)?
2. **Identify the interpreter:** CMD, Windows PowerShell 5.1, PowerShell 7+, Windows Terminal profile, or WSL?
3. **Identify the exact failing process:** do not substitute `whoami` from another tab as representative.
4. **Read identity:** `whoami /user` or `WindowsIdentity` inside the exact process.
5. **Read the token:** `whoami /groups`, `whoami /priv`; distinguish enabled/deny-only groups, integrity, and privileges.
6. **Identify the account:** standard user or administrator in Admin Approval Mode, local/domain account, or service account?
7. **Check path/quoting:** absolute path, CWD, `$PSScriptRoot` or `%~dp0`, special characters, and whether the file actually exists?
8. **Check resource ACLs:** DACL, share permissions, integrity/policy, file locks; do not treat High integrity as a universal cure.
9. **Check command lookup:** `PATH`, identically named executables, modules/profiles, and risky writable folders?
10. **Identify actions needing elevation:** can you switch to a user folder or apply an authorized minimal ACL change instead?
11. **If elevation is genuinely needed:** verify executable, purpose, authorized rights, and request via proper UAC flow.
12. **Do not bypass:** when prompts are cancelled, policies block, or accounts lack rights, report the reason and stop.
13. **Check the process after opening:** read the new token; never infer status from window title.
14. **Check post-elevation environment:** identity, CWD, User Path, tool version, network credentials, and drive mappings.
15. **Check side effects and exit codes:** distinguish process launch success from task completion.
16. **Keep logs minimal:** never print credentials, secrets, full environments, token dumps, or domain details publicly.
17. **Confirm rollback:** if making system changes, prepare a concrete recovery plan before acting.

In most hands-on exercises, only **token observation and scenario analysis** are needed; there is no need to write to `HKLM`, install services, edit system ACLs, or self-trigger high privileges.

## 48. Practice Exercises

The exercises below use **read-only or conceptual** examples. Only attempt opening elevated processes if you **own a test machine or hold authorized administrative rights**, and always read the UAC prompt before approving.

**Exercise 1 — Three Concepts.** Distinguish identity, `Administrators` membership, and process token. Why can an account in Administrators still run a non-elevated CMD?

**Exercise 2 — UAC.** Describe the goal of User Account Control. Is UAC an antivirus, a sandbox, or a replacement for ACLs?

**Exercise 3 — Consent/Credential.** Explain the difference between a consent prompt for an admin in Admin Approval Mode and a credential prompt for a standard user. Which policies can make actual UI differ from examples?

**Exercise 4 — Token.** State the roles of user SID, group SID, privileges, and integrity level. Which of these directly replaces DACL checking?

**Exercise 5 — `whoami`.** Run `whoami`, `whoami /user`, and `whoami /groups` in a **standard-privilege** CMD. Note the meaning of relevant fields without posting real domain/SID info to public systems.

**Exercise 6 — Privileges.** Inspect `whoami /priv` and distinguish **absent**, **present but disabled**, and **enabled** privileges. Why does disabled not mean the privilege was never assigned?

**Exercise 7 — Integrity.** Explain Medium, High, and System integrity. Why does High integrity not guarantee an app can edit every file?

**Exercise 8 — PowerShell Check.** Write a read-only snippet using `WindowsIdentity.GetCurrent()` and `WindowsPrincipal.IsInRole(Administrator)`. What **can** that Boolean tell you, and what can it not guarantee?

**Exercise 9 — Account and Process.** If normal/elevated sessions show the same account name yet different group attributes, explain using the filtered/full token model.

**Exercise 10 — Opening Elevated CMD.** Describe using **Run as administrator** in the Windows UI. Why must you read the prompt rather than approving every request automatically?

**Exercise 11 — PowerShell Elevation.** Explain `Start-Process -FilePath 'powershell.exe' -Verb RunAs -ArgumentList '-NoProfile'`. Does that command modify the token of the calling PowerShell?

**Exercise 12 — Cancelled UAC.** Write pseudocode for an elevation-requesting step: if the user clicks Cancel, what result must the workflow return? May it declare the administrative task complete?

**Exercise 13 — `runas`.** Compare `runas.exe /user` with `Start-Process -Verb RunAs`. Why does switching identity not automatically certify elevation?

**Exercise 14 — Fake Variables.** Why do `set "IS_ADMIN=true"` in CMD or `$env:ELEVATED='1'` in PowerShell fail to change the access token?

**Exercise 15 — Different Shells.** Explain why `sudo` inside WSL is not equivalent to elevating a Windows process. Use `id -u` to observe Linux identity where appropriate.

**Exercise 16 — Environment.** Open two independent shell sessions (no elevation needed) and change an environment variable in session A. Why does session B not sync automatically? Relate this to newly spawned elevated processes.

**Exercise 17 — `PATH`.** A tool appears in `Get-Command` in a normal shell yet is missing in an elevated session. List four plausible causes before editing User/Machine Path.

**Exercise 18 — Relative Paths.** An elevated script reports `.\settings.json` not found. Write a version using `$PSScriptRoot` in a `.ps1` file context and explain when that variable is unavailable.

**Exercise 19 — Execution Policy.** Why does "script execution is disabled" not automatically mean UAC? Use `Get-ExecutionPolicy -List` to inspect without modifying policy.

**Exercise 20 — Manifest.** Compare `asInvoker`, `highestAvailable`, and `requireAdministrator`. Can a standard user account gain full admin rights simply via `highestAvailable`?

**Exercise 21 — Legacy Virtualization.** Describe a scenario where an old app writes a file to a virtualized location. Why is seeing different data between a legacy app and a modern app not proof that UAC granted real write access?

**Exercise 22 — Task Scheduler.** A task marked **Run with highest privileges** still cannot read a file by relative path. Identify the account, CWD, profile, environment, and ACLs to check.

**Exercise 23 — Non-Interactive CI.** A Windows runner needs to install a service, which would require UAC consent. Design an approach based on pre-provisioning/authorization, **without automating prompt clicks**.

**Exercise 24 — Service Account.** Why does a Windows Service running under `LocalSystem` differ from a user's elevated PowerShell? Compare `HKCU`, profile, network credentials, CWD, and interactivity.

**Exercise 25 — Network.** A local administrator cannot write to `\\server\share`. Distinguish share permissions, NTFS ACL, credentials, remote access, and network errors.

**Exercise 26 — Drive Mapping.** A user sees drive `Z:` in Explorer, yet a scheduled task does not. Why can UNC paths express resources more clearly without granting permissions on their own?

**Exercise 27 — Remote UAC.** Explain why remote administration can receive a different token from interactive local login and why remote token filtering should not be disabled as a fix.

**Exercise 28 — Identifying Error Causes.** Classify the following scenarios as permission error, path error, or runtime error: missing quotes around CWD, `Access is denied` on folder with restrictive DACL, PowerShell module not installed, locked file, `PATH` pointing to wrong executable version.

**Exercise 29 — Tool Install Folders.** Compare per-user tools with machine-wide installers. Why should write access for `Everyone` never be added to `Program Files` just to avoid UAC prompts?

**Exercise 30 — `PATH` Attacks.** An elevated process invokes a bare executable name while a user-writable folder sits at the front of `PATH`. Explain the risk and design an approach calling a trusted path.

**Exercise 31 — Secrets.** Explain why putting `ADMIN_PASSWORD` in an environment variable or `argv` is not secure secret storage. Propose suitable credential/secret manager mechanisms.

**Exercise 32 — Least-Privilege Pipeline.** Split a service-updating job into three steps: reading/validating config, previewing changes, and performing the approved administrative step. Which steps can run under standard privileges?

**Exercise 33 — Task Statuses.** Distinguish elevated process **created**, inner task **succeeded**, UAC **cancelled**, and operation **Access denied** after the process ran. Design unambiguous statuses/exit codes.

**Exercise 34 — Case Study.** An app demands high privileges solely to write logs next to its executable in `Program Files`. Propose appropriate storage locations for user or shared data and minimum ACLs.

**Exercise 35 — Comprehensive Checklist.** Build a pre-flight checklist before running a high-privilege script on a test machine: identity/token, executable provenance, input files/configs, `PATH`, CWD, network access, edit scope, logging, errors, rollback, and approver. Describe or simulate only; **no real system changes needed**.

## 49. Takeaways

- **UAC** reduces everyday tasks running with administrative rights and introduces an approval step when elevation is required. **UAC does not replace ACLs, antivirus, or source verification.**
- **An account in Administrators does not mean all processes are elevated.** In Admin Approval Mode, ordinary processes can use filtered tokens, while elevated processes use full tokens after an authorized flow.
- **Identity, group membership, enabled groups/privileges, and integrity level are distinct concepts.** Checking `IsInRole(Administrator)` does not prove every operation on the machine will succeed.
- **`whoami /user`, `/groups`, and `/priv` are token-observation tools**; never treat one window's output as representative of all other windows and tasks.
- **Medium, High, and System integrity are not account names.** Access checks also rely on DACLs, policies, privileges, and resource protection mechanisms.
- **Run as administrator and `Start-Process -Verb RunAs` request creating an elevated process**, rather than editing the caller process's current token; a cancelled UAC prompt is a state that must be handled explicitly.
- **`runas.exe /user` and `Start-Process -Credential` primarily switch identity**, which does not automatically mean running elevated. Switching identity can change `HKCU`, `USERPROFILE`, `PATH`, and network credentials.
- **Opening Windows Terminal elevated does not certify every tab or executable is always elevated.** Verify the security context inside the exact process doing the work.
- **Changing environment variables does not grant administrative privileges.** `set "IS_ADMIN=true"`, `$env:ELEVATED='1'`, editing `PATH`, or running `sudo` in WSL cannot replace a Windows administrator token.
- **`PATH`, CWD, and profiles can differ between normal and elevated sessions.** "Tool/file not found" errors often require checking command lookup and paths before checking permissions.
- **Execution Policy, UAC, ACLs, and application manifests are separate mechanisms.** Elevation does not fix script syntax, missing dependencies, or policy blocks.
- **Task Scheduler, Windows Services, and CI runners have their own identities/tokens.** Never design unattended automation relying on a human clicking a UAC prompt.
- **Remote permissions belong to the target server.** Administrator on machine A does not implicitly grant write access to shares or administrative control over machine B; mapped drives are also logon/session-scoped.
- **Least privilege is the default principle:** parse inputs, validate schemas, and plan with standard privileges; run only the authorized administrative step elevated.
- **Never edit UAC policy, loosen system ACLs, or embed admin passwords in scripts** to dodge errors. Prefer the right account, right permissions, trusted executables, clear paths, and secure credential mechanisms.
- **Separate "launched process" from "task completed"**; record error codes, diagnostics, and rollback per contract instead of declaring success just because no UAC prompt remains.

Mastering **UAC and elevated sessions on Windows** enables you to answer four exact questions before every administrative command: **who is running**, **what the current token permits**, **which resource is checking permissions**, and **which task genuinely requires elevation**. Combined with knowledge of shells, `PATH`, CWD, quoting, environments, stdout/stderr, and exit codes, you can build safe, verifiable Windows scripts that never demand more privilege than necessary.
