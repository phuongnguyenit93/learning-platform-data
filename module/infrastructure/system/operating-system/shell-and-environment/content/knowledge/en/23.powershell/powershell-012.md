# Execution Policy and Its Limits in the Security Model

You download a `.ps1` script for an administrative task. When you try to run it, PowerShell reports that **the script is not digitally signed or is blocked by execution policy**. One colleague suggests setting the whole machine to `Unrestricted`, while another suggests using `Bypass`. Both pieces of advice skip the most important questions: **Where did the script come from, is it trustworthy, what privileges does it need, and what organizational policy applies?**

**Execution policy** is a PowerShell safety mechanism primarily on **Windows** that governs conditions under which PowerShell loads configuration files, modules, and executes **scripts from files**. It can require digital signatures or warn on files tagged as downloaded from the Internet. However, it is **not a sandbox, antivirus, authorization system, or security boundary preventing malicious code**.

In the **PowerShell** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson explains execution policies, scopes and precedence, why scripts get blocked, Authenticode signatures, file origin tags, mechanism limits, and safe diagnostics. It reinforces mastering shells, paths, quoting, environment variables, pipelines, exit codes, scripts, and Bash/PowerShell differences for **safe, testable** automation.

**Scope of actions in this lesson:** read-only observation commands like `Get-ExecutionPolicy` safely inspect state. Examples using `Set-ExecutionPolicy`, `Unblock-File`, or Group Policy changes are **operations that alter protections or metadata**, presented solely to explain how they work; never run them on a work machine, managed endpoint, or someone else's machine without authorization, verified script provenance, and a rollback plan.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **execution policy**, OS permissions, digital signatures, administrative policy, and other defensive layers.
- Explain `Restricted`, `AllSigned`, `RemoteSigned`, `Unrestricted`, `Bypass`, `Default`, and `Undefined` without overstating their security guarantees.
- Read the **effective policy** and each scope via `Get-ExecutionPolicy` and `Get-ExecutionPolicy -List`.
- Identify precedence order **MachinePolicy → UserPolicy → Process → CurrentUser → LocalMachine**; explain why lower-precedence changes may have no effect.
- Compare policy storage and enforcement between **Windows PowerShell 5.1** and **PowerShell 7+**, as well as behavior on **Linux/macOS**.
- Understand **Mark of the Web (MOTW)**, `Zone.Identifier`, Authenticode signatures, and publisher trust.
- Distinguish **locally authored scripts** from Internet-downloaded scripts under `RemoteSigned`; identify cases where MOTW is missing or UNC paths classify differently.
- Read errors, verify file provenance, inspect signatures, and escalate properly to administrators **rather than weakening policy by default**.
- Select complementary controls such as least privilege, application control, endpoint protection, logging, code review, and secret management.
- Write administrative scripts with explicit error/output contracts that do not depend on users lowering execution policy.

## 2. What Does Execution Policy Control?

Simplified Windows model:

```text
  User / program wants to run a script from a file
                         |
                         v
      PowerShell determines effective execution policy
                         |
                         v
     Checks file type, origin tag, signature as required
                         |
            +------------+-------------+
            |                          |
      Meets policy                Fails policy
            |                          |
            v                          v
    Load/execution              Blocked or warned
      proceeds                  per policy rules
            |
            v
     Code still faces ACLs, token, app permissions,
     endpoint controls, and the script's own logic
```

**"Allowed by execution policy" does not mean "the script is harmless."** A properly signed file can still hold dangerous code; an unsigned file authored locally may be legitimate in a development workflow. Execution policy answers only part of the question: *"Should PowerShell proceed with loading this file under the active rules?"*

### 2.1. Files and Activities Affected

On Windows, execution policy can govern loading/running items such as:

- PowerShell `.ps1` scripts.
- Script modules `.psm1` and related manifests `.psd1` along policy-checked load paths.
- PowerShell profiles `.ps1` and formatting/type files such as `.ps1xml`.
- PowerShell content loaded from disk through policy-enforced paths.

Exact coverage can vary by PowerShell version and load path. **Do not assume all PowerShell code is blocked** merely because policy prevents opening a `.ps1` file from disk.

### 2.2. Three Things Execution Policy Does Not Do

1. **Does not grant OS permissions.** Changing policy never lets a user write protected Registry keys or read files denied by ACLs.
2. **Does not verify logic safety.** Signatures verify provenance/integrity against a certificate trust chain, not that the script was audited or free of backdoors.
3. **Does not block every way to execute code.** PowerShell still runs interactive commands and code supplied via other mechanisms; execution policy is **defense in depth**, not a security boundary.

Therefore, **never use execution policy as your sole control** protecting hosts, data, or secrets from untrusted users or code.

## 3. Execution Policy Values

| Value | Core Windows Behavior | Limits to Remember |
| --- | --- | --- |
| `Restricted` | Allows single interactive commands, yet blocks running script files and many config/script modules | Does not prevent interactive commands with side effects |
| `AllSigned` | Requires scripts and related config files to carry a signature from a trusted publisher, even local scripts | **Signing does not guarantee clean code**; compromised publishers/keys remain risky |
| `RemoteSigned` | Lets locally created scripts run unsigned; requires trusted signatures for scripts tagged as downloaded from the Internet | Depends on zone metadata; Internet files do not always carry the tag |
| `Unrestricted` | Runs unsigned scripts; on Windows may prompt/warn on certain untrusted-zone files | Does not mean "security-checked" |
| `Bypass` | Neither blocks nor warns under execution policy | Never pick merely to silence errors; does not bypass Group Policy or ACLs |
| `Default` | Tells PowerShell to apply the platform/version default policy | Exact default varies across docs/versions; check effective policy |
| `Undefined` | **No policy configured at this scope**; PowerShell falls through to lower-precedence scopes | Does not mean effective policy is unrestricted |

**Two most confused values:** `Default` actively selects the platform default; `Undefined` means **that scope sets no rule**, letting lower scopes or platform fallback decide.

### 3.1. `Restricted` Does Not Ban All PowerShell Commands

In a Windows session enforcing `Restricted`, individual interactive commands still work:

```powershell
Get-Date
Get-Location
Get-ExecutionPolicy
```

However, a `.ps1` file or PowerShell profile failing policy is blocked. **Never test by running untrusted scripts**; the commands above only inspect current read-only state.

### 3.2. `AllSigned` Checks Local Scripts Too

If a team writes `Build-Report.ps1` locally, `AllSigned` still requires a valid signature from a trusted publisher. It does not waive signing simply because the file sits in your local folder.

This supports authenticated script release pipelines, while requiring **private key management, certificate lifecycle control, reviewer sign-off, and revocation processes**. A signature never turns unreviewed code into safe code.

### 3.3. `RemoteSigned` Does Not Mean "All Network Scripts"

The name is misleading: what matters is **how PowerShell/Windows classifies file origin** (such as an Internet zone tag), not merely whether a URL contains `https` or a file sits on a network share.

For scripts tagged as downloaded from the Internet, `RemoteSigned` requires a trusted signature. Locally authored scripts generally run unsigned. If a file loses its zone metadata, classification changes—see the MOTW section below.

### 3.4. `Unrestricted` Differs from `Bypass`

On Windows, `Unrestricted` can **warn/prompt** before running content tagged from an untrusted zone, whereas `Bypass` disables **execution policy** blocks and prompts altogether. Never pick either as a "default error fix," and never confuse them with Administrator elevation.

### 3.5. `Default` and Fallback Depend on the Runtime

Documentation and `Default` phrasing have evolved across PowerShell/Help releases. A key rule from `about_Execution_Policies` is: when **all scopes are `Undefined`**, effective policy on **Windows clients** is typically `Restricted`, while on **Windows Server** it is typically `RemoteSigned`. Do not memorize one static table for every PowerShell version and Windows SKU; run:

```powershell
Get-ExecutionPolicy
Get-ExecutionPolicy -List
```

to check effective policy **inside the actual session**.

## 4. Scopes and Precedence Order

PowerShell evaluates these scopes on Windows:

| Precedence | Scope | Who Typically Controls It? | Lifetime / Reach |
| --- | --- | --- | --- |
| 1 — highest | `MachinePolicy` | Machine policy set by admins / Group Policy | Sessions on managed machine |
| 2 | `UserPolicy` | Account policy set by Group Policy | User per organizational policy |
| 3 | `Process` | Setting for current PowerShell process/session | Process lifetime; may inherit into matching children |
| 4 | `CurrentUser` | Account-level policy preference | Persists across user sessions |
| 5 — lowest | `LocalMachine` | Machine-wide policy preference | Multiple users; usually requires elevation to edit |

When a scope defines a value, PowerShell picks the **effective policy** from highest precedence downward. `Undefined` leaves evaluation open to lower scopes.

```text
Is MachinePolicy set?
   ├─ Yes → machine-managed policy takes precedence
   └─ No
        |
        v
Is UserPolicy set?
   ├─ Yes → user-managed policy takes precedence
   └─ No
        |
        v
Is Process set?
   ├─ Yes → session policy takes precedence
   └─ No
        |
        v
Is CurrentUser set?
   ├─ Yes → account policy takes precedence
   └─ No
        |
        v
Is LocalMachine set?
   ├─ Yes → machine preference takes effect
   └─ No  → runtime/platform fallback applies
```

### 4.1. Higher-Precedence Scope Wins, Not the "Strictest" Policy

Suppose a session outputs:

```text
Scope           ExecutionPolicy
-----           ---------------
MachinePolicy   Undefined
UserPolicy      Undefined
Process         Undefined
CurrentUser     RemoteSigned
LocalMachine    AllSigned
```

The effective policy is **`RemoteSigned`** because `CurrentUser` outranks `LocalMachine`, **even though `AllSigned` is stricter**. Conversely, if `MachinePolicy = AllSigned`, a user cannot make effective policy `RemoteSigned` by changing `CurrentUser` or `Process`.

**Never use a "pick the strictest rule" mental model** for PowerShell execution policy; it strictly follows scope precedence. Meanwhile, **other** security controls (such as AppLocker, WDAC, and ACLs) still apply independently and can block execution.

### 4.2. Order of the Two Group Policy Scopes

`MachinePolicy` outranks `UserPolicy`. Both are pushed via centralized policy management—**not** scopes that `Set-ExecutionPolicy` edits casually like local preferences.

On managed endpoints, **inspect the top two rows first** before suggesting changes at user or machine level. `Set-ExecutionPolicy` succeeding on a lower scope **does not alter effective policy** when Group Policy governs higher scopes.

## 5. Observing Policy Without Modifying the Machine

Two essential read-only cmdlets in PowerShell:

```powershell
# Effective policy of the running session.
Get-ExecutionPolicy

# List of all scopes and values, in precedence order.
Get-ExecutionPolicy -List
```

`-List` prints a two-column table of `Scope` and `ExecutionPolicy`. **An unset scope** shows `Undefined`, not an error. When multiple scopes have values, apply **precedence order**, never the bottom row or the strictest-looking entry.

### 5.1. Reading a Specific Scope

```powershell
Get-ExecutionPolicy -Scope MachinePolicy
Get-ExecutionPolicy -Scope UserPolicy
Get-ExecutionPolicy -Scope Process
Get-ExecutionPolicy -Scope CurrentUser
Get-ExecutionPolicy -Scope LocalMachine
```

These commands are strictly **read-only**; they alter neither Group Policy nor the Registry. In Linux/macOS PowerShell sessions, enforcement semantics differ from Windows, so reading a scope name does not imply Windows-equivalent enforcement exists there.

### 5.2. Producing a Structured Summary

```powershell
$rows = @(Get-ExecutionPolicy -List)

[pscustomobject]@{
    Effective = [string](Get-ExecutionPolicy)
    HasMachinePolicy = [string](
        ($rows | Where-Object Scope -EQ 'MachinePolicy').ExecutionPolicy
    ) -ne 'Undefined'
    HasUserPolicy = [string](
        ($rows | Where-Object Scope -EQ 'UserPolicy').ExecutionPolicy
    ) -ne 'Undefined'
    ScopeCount = $rows.Count
}
```

This is a **read-only** summary returning a result object without calling `Set-ExecutionPolicy`. If a host or version behaves unusually or omits scopes, inspect raw `Get-ExecutionPolicy -List` output before relying on summaries.

### 5.3. Inspecting Version and OS

```powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
$Host.Name
```

On Windows, verify whether `powershell.exe` (**Windows PowerShell 5.1**) or `pwsh.exe` (**PowerShell 7+**) is running from version and launch details. **Never infer runtime from a Windows Terminal tab title alone.**

Because each runtime keeps separate configuration and versions, two terminals on **the same machine under the same user** can display different policies.

### 5.4. Why Asking "What Policy Is the Machine Using?" Is Incomplete

Effective policy depends on **the PowerShell session**, user, runtime, launch method, and all scopes. A session with a `Process` override behaves differently from a default session. Minimum diagnostics to include when reporting issues:

- Windows type (client/server), account, and runtime (`powershell.exe` vs. `pwsh`).
- `Get-ExecutionPolicy` and `Get-ExecutionPolicy -List` inside **the failing session**.
- File path, download origin, and signature/zone metadata if relevant.
- Full error text, not just a fragment like `"not digitally signed"`.

Redact sensitive environment variables, internal paths, or usernames before posting to public channels.

## 6. Setting Policy: Understand Impact Before Changing Anything

`Set-ExecutionPolicy` changes execution policy in a supported Windows scope:

```powershell
# SYNTAX EXAMPLE - MODIFIES CONFIGURATION:
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

This is for **reading comprehension**, **not a required step**, and should never be run blindly simply because a script was blocked. Before changing policy, verify **script trust, organizational requirements, target scope, permissions, and blast radius**.

### 6.1. `Process` Lasts Only for the Session Lifetime

```powershell
# ILLUSTRATIVE EXAMPLE - IF RUN, CHANGES SESSION POLICY:
Set-ExecutionPolicy -ExecutionPolicy AllSigned -Scope Process
```

In PowerShell on Windows, `Process` scope does not persist to user or machine settings. It is managed via `$env:PSExecutionPolicyPreference` for the session and may inherit into child processes. It is a **session preference**, not an organizational Registry security policy.

Never treat manually editing `$env:PSExecutionPolicyPreference` as an administrative policy API; use supported cmdlets or launchers for authorized tasks.

### 6.2. `CurrentUser` Persists Across the User's Sessions

```powershell
# ILLUSTRATIVE EXAMPLE - IF RUN, WRITES CURRENT USER POLICY:
Set-ExecutionPolicy -ExecutionPolicy AllSigned -Scope CurrentUser
```

Users can generally configure preferences for **themselves** unless Group Policy or permissions block it. Still, **writing this preference does not guarantee it takes effect**: `MachinePolicy`, `UserPolicy`, and `Process` all outrank it.

### 6.3. `LocalMachine` Affects All Users on the Machine

```powershell
# ILLUSTRATIVE EXAMPLE - REQUIRES AUTHORIZATION, USUALLY ELEVATION:
Set-ExecutionPolicy -ExecutionPolicy AllSigned -Scope LocalMachine
```

This is the default scope of `Set-ExecutionPolicy` when **`-Scope` is omitted**. It generally requires **Run as administrator** or equivalent privileges on Windows. Avoid beginner tutorials writing `Set-ExecutionPolicy RemoteSigned` without `-Scope`, which unintentionally asks to **change machine-wide policy**.

### 6.4. `Undefined` Clears a Scope's Setting, Not Organizational Policy

```powershell
# ROLLBACK EXAMPLE - MODIFIES CURRENT USER:
Set-ExecutionPolicy -ExecutionPolicy Undefined -Scope CurrentUser
```

This removes **`CurrentUser`'s preference** under PowerShell rules; it does not set effective policy to "unrestricted." If `LocalMachine` or Group Policy defines a value, that scope governs effective policy.

Never use `Undefined` trying to "wipe all protections" or override corporate rules. For change management, record the original policy **per scope** and restore the exact approved state.

### 6.5. `-WhatIf` Previews Intent Without Applying Changes

```powershell
# Preview intended change; -WhatIf DOES NOT execute Set-ExecutionPolicy.
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned `
    -Scope CurrentUser -WhatIf
```

`-WhatIf` is supported by `Set-ExecutionPolicy` to describe the planned change without modifying settings. Still, **do not treat `-WhatIf` output as complete verification of privileges, precedence, or business impact**. Confirm effective policy and scopes with read-only cmdlets.

### 6.6. `-Force` Is Not Privilege Escalation

`Set-ExecutionPolicy -Force` primarily **skips confirmation prompts**; it does not grant HKLM write access, bypass ACLs, or override `MachinePolicy`. Never tack `-Force` onto an unfamiliar config command merely to dismiss prompts.

## 7. Administrative Policies: `MachinePolicy` and `UserPolicy`

In enterprise environments, execution policy is often pushed via **Group Policy**. When an organizational policy is active, preferences written via `Set-ExecutionPolicy` at `LocalMachine`, `CurrentUser`, or `Process` **cannot override it**.

### 7.1. Reading Precedence in a Policy Table

Hypothetical example:

```text
Scope           ExecutionPolicy
-----           ---------------
MachinePolicy   AllSigned
UserPolicy      Undefined
Process         RemoteSigned
CurrentUser     Unrestricted
LocalMachine    Restricted
```

Effective policy is **`AllSigned`**. Even though `Process` specifies `RemoteSigned`, it **does not override** `MachinePolicy`.

### 7.2. `MachinePolicy` Is Not the Same as `LocalMachine`

| Scope | Mechanism | Editable via Normal PowerShell Preference? |
| --- | --- | --- |
| `MachinePolicy` | Managed machine-level policy | Cannot be set directly like a normal preference |
| `UserPolicy` | Managed user-level policy | Cannot be set directly like a normal preference |
| `LocalMachine` | Local machine preference | Via `Set-ExecutionPolicy` with sufficient rights, unless overridden |

A warning may report that `LocalMachine` updated yet **effective policy stayed unchanged** because of Group Policy. That is not a syntax error and cannot be fixed by repeatedly editing lower scopes.

### 7.3. Never Tamper with Registry/Group Policy to Evade Controls

On organization-managed devices:

- Identify where policy comes from and who owns it.
- Review rules for script signing, approved publishers, and distribution channels.
- If a script serves legitimate work, ask administrators to **review its provenance** and provide an approved execution path.
- Never edit policy Registry keys directly, disable endpoint protections, or alter Group Policy to "get past the error."

Execution policy is a **soft safety layer**, yet organizational policies are also **operational and compliance controls**—not bugs to bypass with tricks.

## 8. Windows PowerShell 5.1, PowerShell 7+, and Preference Storage

The two runtimes store preferences differently:

| Feature | Windows PowerShell 5.1 | PowerShell 7+ on Windows |
| --- | --- | --- |
| Executable | `powershell.exe` | `pwsh.exe` |
| Runtime | Windows PowerShell on .NET Framework | Modern cross-platform PowerShell |
| Common preference storage | Registry per Windows PowerShell mechanism | PowerShell config files such as `powershell.config.json` per scope |
| Process scope | Session preference, can use env variable | Similar Process scope concept |
| Group Policy | Can manage script execution | Can manage via matching PowerShell Core templates/policies |
| Effective policy | Depends on scope and policies | Depends on scope, runtime, and policies |

**Do not treat both runtimes as sharing one settings table.** `powershell.exe` might report `Restricted` while `pwsh.exe` reports `RemoteSigned` on the same machine. Inspect each runtime directly with `Get-ExecutionPolicy -List`.

### 8.1. PowerShell 7+ Storage Paths

In many PowerShell 7+ installs, `CurrentUser` and `LocalMachine` preferences live in runtime config files such as `powershell.config.json`. Never guess file paths and hand-edit JSON to change policy, since precedence, permissions, and runtime configuration must stay consistent.

In Windows PowerShell 5.1, preferences are stored in the Registry. Those internal storage details **are not a contract for learners to write directly into the Registry**; the administrative API is `Get-ExecutionPolicy` and `Set-ExecutionPolicy` when authorized.

### 8.2. Profiles Differ from Execution Policy

A PowerShell profile is a startup script that can define functions and aliases, yet **execution policy is evaluated before profiles load**. Never put policy-changing code inside a profile expecting it to fix **the profile itself being blocked**.

If a profile fails to load, causes include execution policy, missing file, syntax errors, permissions, `-NoProfile`, modules, or host behavior. **Never assume every startup failure is caused by execution policy.**

### 8.3. `-NoProfile` and Execution Policy Solve Different Problems

`-NoProfile` tells PowerShell **not to load startup profiles** for that invocation. It does not alter execution policy. A `.ps1` script invoked in a `-NoProfile` session is still checked against the active policy.

When a normal session breaks due to profile code, launching `pwsh -NoProfile` is a smart diagnostic step. When a script file is rejected by policy, `-NoProfile` **is not a guaranteed fix**.

## 9. Linux and macOS: Fundamental Differences

PowerShell 7+ runs on Linux/macOS, yet Windows-style execution policy **is not enforced identically**. Per Microsoft documentation:

- `Get-ExecutionPolicy` on non-Windows platforms typically returns **`Unrestricted`**.
- Effective enforcement behaves close to **`Bypass`**, because those OSes lack Windows Security Zones metadata for files.
- `Set-ExecutionPolicy` may exist yet reports that changing policy **is not supported** and provides no Windows-style enforcement.

This **does not mean** PowerShell scripts on Linux/macOS are safe by default. Protection there relies on **file permissions, code provenance, distribution signing, OS sandboxes, containers/runtimes, least privilege, and dedicated security controls**.

### 9.1. Do Not Treat the Name `Unrestricted` as a Cross-Platform Guarantee

Seeing:

```powershell
Get-ExecutionPolicy
```

return `Unrestricted` on Linux **does not mean you get Windows-style prompts on Internet files**. Never rely on `RemoteSigned` as a security gate on Linux merely because a `.ps1` was downloaded from a URL.

### 9.2. Unix File Permissions Are a Different Layer

On Unix, processes and scripts are governed by:

- UID/GID and file/directory ACLs.
- Access permissions on secrets, sockets, services, and data.
- SELinux/AppArmor or container sandboxes where configured.
- Runtime, module, and application permissions.

When running `pwsh -File script.ps1`, file read permissions and `pwsh` execution rights matter. Still, **never infer from Unix execute bits** that Windows execution policy or Authenticode signatures were verified.

### 9.3. WSL and Windows PowerShell Are Two Separate Worlds

One Windows machine can host:

```text
Windows PowerShell 5.1      → policy of powershell.exe
PowerShell 7 on Windows     → policy of Windows pwsh.exe
PowerShell 7 in WSL         → Linux semantics
```

`Get-ExecutionPolicy` inside WSL **says nothing about** the effective policy of PowerShell running natively on Windows. When asking "will this machine block the script?", specify **the exact executable and OS of the target process**.

## 10. Mark of the Web (MOTW) and File Provenance

On Windows, browsers and download tools often attach **Security Zone** metadata to downloaded files. On filesystems supporting alternate data streams (such as NTFS), this appears as a stream named `Zone.Identifier`, commonly called **Mark of the Web (MOTW)**.

```text
PowerShell file on Windows
    |
    +-- Content: Build-Report.ps1
    |
    +-- Origin metadata (when present)
           Zone.Identifier → e.g., Internet zone
    |
    +-- RemoteSigned checks origin/signature
        as detected by the runtime
```

**Not every file downloaded from the Internet receives MOTW.** Browsers, CLI downloaders, archive extractors, filesystems, network copies, and transfer tools may strip, omit, or fail to create this metadata.

### 10.1. Inspect Specific Files Instead of Guessing from Filenames

Check whether a script file exists:

```powershell
$path = 'C:\Example\Build-Report.ps1'  # Placeholder only.

Test-Path -LiteralPath $path -PathType Leaf
```

To **observe** the stream when the file actually exists and the provider/filesystem supports streams:

```powershell
$path = 'C:\Example\Build-Report.ps1'

if (Test-Path -LiteralPath $path -PathType Leaf) {
    Get-Item -LiteralPath $path -Stream Zone.Identifier `
        -ErrorAction SilentlyContinue
}
```

`Get-Item -Stream` relies on Windows filesystem/provider stream support. If nothing is returned, **you cannot conclude the script is safe**: metadata may simply be absent, stripped on a non-NTFS filesystem, or handled differently by the tool/version.

### 10.2. Reading Stream Contents When Authorized

Read-only inspection in PowerShell on Windows for a verified trusted file:

```powershell
$path = 'C:\Example\Build-Report.ps1'

if (Test-Path -LiteralPath $path -PathType Leaf) {
    Get-Content -LiteralPath $path -Stream Zone.Identifier `
        -ErrorAction SilentlyContinue
}
```

Contents may include an identifier such as `ZoneId=3` (typically Internet Zone), though exact fields vary by source and downloader. **Never treat a ZoneId number as a safety score**: zone tags track provenance metadata, never replacing code review.

### 10.3. Situations Where MOTW Is Absent

Metadata may be missing or omitted when:

- The file was created locally in an editor.
- The download or archive extraction tool did not attach or preserve zone tags.
- The file crossed a filesystem lacking alternate data streams.
- The file was generated by another script or data pipeline.

Hence, `RemoteSigned` **does not verify every script that originated on the Internet**. An untagged script can still come from an untrusted source.

### 10.4. UNC Paths Can Classify Specially

Certain Windows zone configurations do not treat UNC shares (e.g., `\\server\share\script.ps1`) as trusted local paths the way users expect. Under `RemoteSigned`, PowerShell may block a script on a share even when users consider it "internal."

Never "fix" this by switching the whole host to `Bypass`. Verify **provenance, zone classification, share ACLs, publisher signature, and organizational policy**. A path looking "internal" never proves its contents were approved.

### 10.5. `Unblock-File` Edits Metadata, Not Safety Verification

On Windows, `Unblock-File` removes MOTW blocking metadata from a file:

```powershell
# SYNTAX EXAMPLE - MODIFIES FILE METADATA:
Unblock-File -LiteralPath 'C:\Example\Build-Report.ps1'
```

**Never run this** on freshly downloaded or uninspected files. `Unblock-File` does not scan for malware, sign the script, elevate privileges, or alter execution policy. It only strips the file tag the policy engine checks.

If a script is legitimate work, choose an **organization-approved path**: fetch a validly signed artifact from an official release, have the publisher sign it, verify contents/file hashes per process, or escalate to an administrator. Never use `Unblock-File` as a reflex after every download.

## 11. Authenticode Signatures: Publisher Trust and Integrity

`AllSigned` and `RemoteSigned` rely on **digital signatures** on policy-checked scripts/files. On Windows, PowerShell validates Authenticode signatures, certificates, publisher trust, and OS trust conditions.

A valid signature helps answer:

- Does the current file content still match what was signed?
- Is the signature tied to a certificate/publisher trusted by system policy?
- Is the signature valid under active OS trust rules?

A signature **does not answer**:

- Did anyone review every line of the script?
- Does the script match your business intent?
- Does the script contain excessive side effects or touch sensitive data?
- Was the signing key/account ever compromised?

### 11.1. Reading Signature Status on a Verified File

```powershell
$path = 'C:\Example\Build-Report.ps1'

if (Test-Path -LiteralPath $path -PathType Leaf) {
    Get-AuthenticodeSignature -LiteralPath $path |
        Select-Object Path, Status, StatusMessage, SignerCertificate
}
```

This is strictly **read-only** and does not run the script. If the file is missing or the provider lacks support, inspect the error rather than treating empty output as `NotSigned`.

Statuses you may encounter include `Valid`, `NotSigned`, `HashMismatch`, `NotTrusted`, and `UnknownError`. Interpret statuses alongside trust stores, certificate chains, and API versions.

### 11.2. `Valid` Does Not Mean Approved for Your Task

A cryptographically valid signature from a trusted publisher **does not grant business authorization**. Even a script signed by a trusted publisher on a machine can perform actions you did not want. You still need:

- Provenance and purpose verification.
- Code and dependency review.
- Governance over signing keys and certificates.
- Least privilege and confirmation prompts for side effects.

### 11.3. Modifying Content After Signing

Signatures bind to the signed file contents. Editing a file after signing invalidates the signature check. This protects **artifact integrity**, yet does not stop **malicious code that was signed** at the source.

Release pipelines should bind signing directly to build/review/release gates and maintain certificate revocation procedures.

### 11.4. Comparing Script Signing, TLS, and Hashes

| Mechanism | What Question Does It Answer? | Does Not Replace |
| --- | --- | --- |
| HTTPS/TLS on download | Was the transport connection authenticated to the endpoint? | Reviewing script contents |
| Artifact hash from trusted source | Do received bytes match the published reference hash? | Publisher identity/trust if the hash itself isn't protected |
| Authenticode signing | Content integrity and publisher identity via certificate chain | Code behavior analysis and runtime permissions |
| Execution policy | Does the file meet session load/run rules? | Firewall, sandbox, application control, auditing |
| Code review / tests | Does the script implement intended logic in test cases? | Endpoint security and operational governance |

These layers **complement one another**; no single layer secures a system alone.

## 12. Why Is Execution Policy Not a Security Boundary?

By PowerShell's design, execution policy reduces **accidental execution of inappropriate script files**, rather than preventing an actor determined to run code in any context.

### 12.1. File Policy Does Not Govern Every Kind of Code

For instance, PowerShell allows running interactive cmdlets in a session when the user holds permissions:

```powershell
# Read-only, invokes no script file:
Get-Date
Get-Location
Get-Process | Select-Object -First 3 Name, Id
```

Interactive commands **do not become safe merely because they aren't saved in a `.ps1` file**. Interactive commands can still modify data if the caller holds permissions and passes side-effecting arguments.

A user or program allowed to invoke code through other channels can execute logic without passing through **`.ps1` file-load checks**. Execution policy therefore does not isolate processes from sensitive resources.

### 12.2. Policy Does Not Restrict Permissions Once a Script Starts

```text
          Valid signature / accepted publisher
                           |
                           v
               Execution policy allows load
                           |
                           v
              Script executes with the security token
                of the current session / application
```

If the process holds privileges to delete files, read secrets, or alter configuration, an allowed script can call those APIs. **`AllSigned` does not make scripts read-only**, remove Administrator privileges, or sandbox execution.

### 12.3. Technical Capability Differs from Authorized Action

Even when someone technically can run another tool or change a local setting, execution policy alone does not block all execution paths. Still, that **never means users are authorized to bypass organizational policies**. Distinguish:

- **Technical capability:** whether a mechanism exists to run code or alter a preference.
- **Authorization/governance:** whether organizational policy permits doing so.
- **Data protection:** even with policy active, you still need ACLs, least privilege, application control, and monitoring.

Never publish operational runbooks saying "if execution policy blocks you, just run `Bypass`."

## 13. Defense-in-Depth Model: Where Does Execution Policy Sit?

```text
                  User / service account
                            |
               Authentication + authorization
                   ACL / RBAC / JEA
                            |
               Restricting allowed code
             WDAC / AppLocker / app control
                            |
               PowerShell execution policy
                (script-file loading rules)
                            |
              Behavior scanning & monitoring
             AV / EDR / AMSI / policy logging
                            |
               Change review & recovery
            code review, backups, audit, CI
```

This diagram illustrates **complementary layers**, not a mandatory kernel pipeline or a promise that every organization deploys all of them.

### 13.1. ACLs and Real OS Permissions

| Scenario | Execution Policy | OS ACL / Privileges |
| --- | --- | --- |
| Validly signed script tries to edit an Admin-only file | May allow **loading the script** | May **deny the write operation** |
| Unsigned script with MOTW under `RemoteSigned` | May block **loading the file** | Blocks before any file write is attempted |
| User runs interactive command reading unauthorized file | Does not necessarily block command entry | File read ACL can deny access |
| App launches an external non-PowerShell binary | Not a general control for external apps | OS/app control and permissions still apply |

**Never advise elevating to Administrator to "fix" a policy error** without knowing what privileges the operation genuinely needs. `Run as administrator` never makes an untrusted script safe.

### 13.2. AppLocker and Windows Defender Application Control (WDAC)

**Application control** systems enforce policies over which apps and scripts can run based on signatures, paths, or managed rules. In supporting configurations, they also interact with PowerShell's **language mode** and trust decisions.

Exact enforcement depends on AppLocker/WDAC rules, Windows version, and enterprise policy. Never claim that enabling `AllSigned` equals having WDAC, or that seeing `ConstrainedLanguage` proves the whole endpoint is secured.

### 13.3. Constrained Language Mode (CLM) Is Not Execution Policy

PowerShell defines **language modes** such as `FullLanguage` and `ConstrainedLanguage`. They restrict **language features and .NET API access** during execution, distinct from script-file signature checks.

Check the active mode:

```powershell
$ExecutionContext.SessionState.LanguageMode
```

Never attempt to alter or disable CLM on managed systems; inspect application control rules and host session configuration instead.

### 13.4. AMSI, Endpoint Protection, Logging, and Auditing

- **AMSI** integrates dynamic PowerShell content inspection where supported; it does not replace execution policy.
- **Antivirus/EDR** scans, alerts, or blocks behaviors per endpoint policy.
- **PowerShell logging** (module, script-block, and transcription logging) records activity per policy, yet coverage must be verified.
- **SIEM/auditing** aggregates events for investigation without rendering dangerous commands harmless.

Never assume these layers are active merely because `Get-ExecutionPolicy` reports `AllSigned`.

### 13.5. JEA and Least Privilege

**Just Enough Administration (JEA)** constrains available commands and privileges in PowerShell administration scenarios. When users must **only perform specific approved tasks**, execution policy is insufficient; you need real authorization such as JEA, RBAC, endpoint ACLs, or managed automation services.

## 14. Realities in CI, Services, Remoting, and IDEs

Execution policy binds to **the runtime and session**; how PowerShell launches determines active scopes and enforcement. A script passing on a developer laptop may still fail in CI, VMs, Windows services, or remote sessions.

### 14.1. Build Scripts Must Not Depend on Personal Profiles

A pipeline script should state an explicit **input and dependency contract**:

```powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$InputPath
)

if (-not (Test-Path -LiteralPath $InputPath -PathType Leaf)) {
    throw "Không tìm thấy tệp đầu vào: $InputPath"
}

# Real work starts only after validation passes.
```

This illustrates an input contract, not something you must execute blindly. Personal profiles, laptop preferences, and User environments differ from CI runners. CI should use **organization-approved script distribution and policy**, never permanently weakening runner policy to silence failures.

### 14.2. Remoting Uses Its Own Sessions and Policies

Remote sessions have their own security context, endpoint config, and lifecycle. Local `Get-ExecutionPolicy` **proves nothing** about checks enforced inside a remote session.

When diagnosing remote script errors, determine:

- Does the code execute on the **client** or **server**?
- Which machine reads the `.ps1` file?
- Which endpoint/session configuration and account token apply?
- What Group Policy and application control govern the remote host?

Never assume a local `Process` policy overrides organizational rules on a remote server.

### 14.3. Windows Services and Scheduled Tasks

These workloads often run under a **service account** or non-interactive identity with distinct environments, `CurrentUser` scopes, file ACLs, and policies.

Never fix a service failure by changing a developer's `CurrentUser` policy assuming the service shares it. Diagnose **the exact service identity, host, and launcher**, using supported administrative deployment mechanisms.

### 14.4. VS Code and Terminals Can Launch Different Runtimes

The PowerShell extension, integrated terminal, and Windows Terminal can start `powershell.exe` or `pwsh.exe` with different startup flags. When a script is blocked in only one place, compare:

```powershell
$PSVersionTable.PSVersion
$Host.Name
Get-ExecutionPolicy -List
```

Run these **inside the exact failing session**, never inferring from tab titles or another PowerShell window.

### 14.5. `-NoProfile` Does Not Turn Startup into a Sandbox

Skipping profiles avoids depending on startup customizations, yet the script still runs with the session's full user privileges. `-NoProfile` does not grant least privilege, inspect secrets, or bypass Group Policy.

## 15. Errors and Messages: Read Carefully Before Touching Policy

When a `.ps1` script is blocked, errors often resemble:

```text
... cannot be loaded because running scripts is disabled ...

... is not digitally signed ...

... UnauthorizedAccess / PSSecurityException ...
```

These are **illustrative message patterns**, not outputs from a command run in this lesson. Exact wording and exception classes vary by version, path, metadata, and host.

### 15.1. Do Not Confuse Different "Access Denied" Errors

| Context | Possible Cause | What to Inspect |
| --- | --- | --- |
| PowerShell refuses to load `.ps1` | Execution policy, MOTW, signature, trust | `Get-ExecutionPolicy -List`, signature, provenance |
| Script ran yet failed to write a file | ACLs, token, directory permissions | Identity/ACLs and actual target path |
| Script failed importing a module | Missing module, path, version, profile, signature | Module/path/host/runtime and logs |
| Script blocked by app control | WDAC/AppLocker or endpoint policy | Application control logs and rules |
| File on network share blocked | Share ACLs, zone classification, UNC handling, policy | Inspect layer by layer |
| Script loaded yet failed with syntax error | Parser, PowerShell version, encoding | Syntax parser check, runtime/version |

**Never switch the machine to `Unrestricted` upon seeing "UnauthorizedAccess."** It may not even fix the real cause while stripping away a defensive layer.

### 15.2. Syntax Checking Does Not Imply Execution Permission

PowerShell's parser can check code **without executing it**:

```powershell
$source = 'function Get-DemoValue { "ok" }'
$tokens = $null
$errors = $null

$null = [System.Management.Automation.Language.Parser]::ParseInput(
    $source, [ref]$tokens, [ref]$errors
)

if ($errors.Count -eq 0) {
    'Cú pháp hợp lệ'
}
```

This proves only that the parser accepted **an in-memory sample string**—not that a `.ps1` file passes execution policy, certificate trust, or OS permissions.

### 15.3. Automation Exit Codes Do Not Explain Root Cause Alone

When a PowerShell host fails while loading a script file, callers may see a **nonzero exit code**. However, `$LASTEXITCODE`, `$?`, exceptions, and process exit codes depend on how PowerShell was invoked.

In PowerShell, `$?` is a Boolean status of the most recent command/pipeline; `$LASTEXITCODE` tracks exit codes of **native executables** or specific script invocations. Never treat them as sole proof of an execution policy block: combine **error text, file path, and scope inspection**.

### 15.4. Inspect Path, File, and Signature in Order

Read-only diagnostic workflow:

```powershell
$path = 'C:\Example\Build-Report.ps1'

if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
    'File does not exist at target path'
}
else {
    Get-Item -LiteralPath $path |
        Select-Object FullName, Length, LastWriteTime

    Get-AuthenticodeSignature -LiteralPath $path |
        Select-Object Status, StatusMessage
}
```

This neither runs the script nor alters metadata. `LastWriteTime` and signatures **do not suffice** to verify all dependencies or file provenance; review the code and origin per policy when needed.

## 16. Simulating Precedence Without Touching Real Policy

To understand scope precedence, you can write a **pure function** over dummy data without calling `Set-ExecutionPolicy` or reading/writing machine configuration.

### 16.1. Function Evaluating Hypothetical Scope Rows

```powershell
function Resolve-DemoExecutionPolicy {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [object[]]$ScopeRows,

        [string]$Fallback = 'Restricted'
    )

    $priority = @(
        'MachinePolicy'
        'UserPolicy'
        'Process'
        'CurrentUser'
        'LocalMachine'
    )

    foreach ($scope in $priority) {
        $row = $ScopeRows |
            Where-Object { [string]$_.Scope -eq $scope } |
            Select-Object -First 1

        if (($null -ne $row) -and
            ([string]$row.ExecutionPolicy -ne 'Undefined')) {
            return [pscustomobject]@{
                Source = $scope
                Policy = [string]$row.ExecutionPolicy
            }
        }
    }

    return [pscustomobject]@{
        Source = 'Fallback'
        Policy = $Fallback
    }
}
```

**This simulates one core rule and does not replace the PowerShell runtime.** It assumes valid input, at most one row per scope, and a caller-supplied fallback matching the platform. It reads no real PowerShell config, checks no other enforcement layers, checks no versions, and approves no script execution.

### 16.2. Dummy Test Cases

After defining the function above in **an isolated test session**:

```powershell
$fakeRows = @(
    [pscustomobject]@{ Scope = 'MachinePolicy'; ExecutionPolicy = 'Undefined' }
    [pscustomobject]@{ Scope = 'UserPolicy'; ExecutionPolicy = 'Undefined' }
    [pscustomobject]@{ Scope = 'Process'; ExecutionPolicy = 'Undefined' }
    [pscustomobject]@{ Scope = 'CurrentUser'; ExecutionPolicy = 'RemoteSigned' }
    [pscustomobject]@{ Scope = 'LocalMachine'; ExecutionPolicy = 'AllSigned' }
)

Resolve-DemoExecutionPolicy -ScopeRows $fakeRows
```

Expected output:

```text
Source      Policy
------      ------
CurrentUser RemoteSigned
```

If you change **only the dummy value** of `MachinePolicy` to `AllSigned`, the simulation selects `MachinePolicy` instead of `Process` or `CurrentUser`. That lets you study precedence **without altering Registry, Group Policy, or session policy**.

### 16.3. Read-Only Cross-Check Against Live Configuration

Once you understand the model, you can inspect:

```powershell
$scopes = @(Get-ExecutionPolicy -List)

$effective = Get-ExecutionPolicy
$demo = Resolve-DemoExecutionPolicy -ScopeRows $scopes `
    -Fallback ([string]$effective)

[pscustomobject]@{
    EffectiveFromPowerShell = [string]$effective
    DemoSource              = $demo.Source
    DemoPolicy              = $demo.Policy
}
```

This **modifies no policy**. Note that passing `[string]$effective` as fallback means it cannot independently verify platform defaults when all scopes are `Undefined`. If outputs differ from expectations, trust the live PowerShell runtime and version documentation over the educational helper.

### 16.4. Pure Logic Tests Creating No Files

```powershell
$caseA = @(
    [pscustomobject]@{ Scope = 'MachinePolicy'; ExecutionPolicy = 'AllSigned' }
    [pscustomobject]@{ Scope = 'Process'; ExecutionPolicy = 'Unrestricted' }
)

$caseB = @(
    [pscustomobject]@{ Scope = 'MachinePolicy'; ExecutionPolicy = 'Undefined' }
    [pscustomobject]@{ Scope = 'Process'; ExecutionPolicy = 'RemoteSigned' }
    [pscustomobject]@{ Scope = 'LocalMachine'; ExecutionPolicy = 'AllSigned' }
)

$a = Resolve-DemoExecutionPolicy -ScopeRows $caseA
$b = Resolve-DemoExecutionPolicy -ScopeRows $caseB

if ($a.Source -ne 'MachinePolicy' -or $a.Policy -ne 'AllSigned') {
    throw 'Ca A chọn sai policy'
}
if ($b.Source -ne 'Process' -or $b.Policy -ne 'RemoteSigned') {
    throw 'Ca B chọn sai policy'
}

'Hai ca mô phỏng đều đạt'
```

Running these **pure functions on dummy data** in an isolated session creates no `.ps1` files, edits no execution policies, and executes no downloaded code.

## 17. Workflow for Diagnosing and Resolving a Blocked Script

### 17.1. Recommended Decision Flow

```text
Script failed to run?
        |
        v
Read message: is it an execution policy error?
        |
    +---+-------------------------+
    |                             |
   No                            Yes
    |                             |
    v                             v
Check ACLs, runtime,       Get-ExecutionPolicy -List
modules, syntax, path             |
                                  v
                     MachinePolicy/UserPolicy set?
                                  |
                                  v
                       Identify active policy
                                  |
                                  v
                        Verify file provenance
                     MOTW, publisher, signature
                                  |
                                  v
                      Review code and dependencies
                                  |
                                  v
                       Pick organization-approved
                       deployment path and test
```

An error saying "script file is not digitally signed" **does not authorize a user to weaken policy**. Verify provenance, consult administrators when needed, and pick a safe deployment path.

### 17.2. Step 1 — Gather Read-Only Evidence

```powershell
[pscustomobject]@{
    PowerShellVersion = $PSVersionTable.PSVersion.ToString()
    Edition           = $PSVersionTable.PSEdition
    Host              = $Host.Name
    EffectivePolicy   = [string](Get-ExecutionPolicy)
}

Get-ExecutionPolicy -List
```

Do not dump the entire environment or export registry hives unnecessarily. When filing tickets, include only diagnostic details permitted by organizational security policy.

### 17.3. Step 2 — Verify the Target File

Confirm:

1. **Exact** file path, not guessed from `Get-Location` when a user gave a relative path.
2. Does the file exist and does the user have read access?
3. Which trusted repository, artifact, or release did it originate from?
4. Does it have Internet zone metadata or an Authenticode signature?
5. Does it download external dependencies or invoke native executables?

Only with these facts can you choose a valid resolution.

### 17.4. Step 3 — Choose the Narrowest Policy-Compliant Change

Options **to evaluate against policy** include:

- Obtain a validly signed script from an official release publisher.
- Have the engineering team sign build artifacts through managed code-signing.
- Run the task via an approved automation service/runbook instead of weakening personal policies.
- For an already-reviewed file under approved organizational procedures, handle file zone metadata individually rather than lowering machine-wide policy.
- If an execution policy change is genuinely warranted, choose **the narrowest scope**, obtain owner approval, and document exact rollback.

**Never reach for `LocalMachine` or Group Policy changes as a knee-jerk reaction.** A script running after lowering policy proves only that policy was one check in the chain—not that the code is safe or risk analysis is complete.

### 17.5. Step 4 — Verify and Monitor After Remediation

After an authorized change:

- Verify **effective policy** inside the real session/launcher.
- Confirm the script matches the exact reviewed version and path, not a shadowed name in `PATH`.
- Check stdout/stderr, exit codes, and side effects in a test environment.
- Confirm no policies changed outside the approved user/host scope.
- Document original configuration and rollback steps if preferences were updated.

`Set-ExecutionPolicy` succeeding on a lower scope **does not guarantee** effective policy actually changed, especially under Group Policy.

## 18. Common Scenarios Diagnostic Table

| Symptom | Possible Cause | Appropriate Check |
| --- | --- | --- |
| `.ps1` blocked with "running scripts is disabled" | `Restricted`, Group Policy, or host enforcement | `Get-ExecutionPolicy -List` in live session |
| Web download reports "not digitally signed" | `RemoteSigned` + MOTW + missing valid signature | File origin, `Zone.Identifier`, `Get-AuthenticodeSignature` |
| Local script runs, downloaded script blocked | `RemoteSigned` distinguishes local vs. Internet origin | Compare provenance and metadata, not filename |
| Changed `CurrentUser`, effective still `AllSigned` | `MachinePolicy`, `UserPolicy`, or `Process` outranks it | Inspect all scopes |
| `Set-ExecutionPolicy` has no effect on Linux | Windows execution policy enforcement unsupported on Linux/macOS | Confirm OS/runtime; use OS controls |
| `powershell.exe` differs from `pwsh.exe` | Windows PowerShell 5.1 and PowerShell 7+ store preferences separately | Inspect policy inside each executable |
| `-NoProfile` fixed startup error yet `.ps1` still blocked | Profiles and execution policy are separate mechanisms | Inspect scopes, file signature, root error |
| File on UNC share blocked unlike local copy | Zone classification or share/NTFS ACL differs | Verify provenance/share/zone/trust; never weaken policy |
| `Get-AuthenticodeSignature` returns `NotSigned` | File has no signature | Review code and release signing process |
| Signature returns `HashMismatch` | File contents modified after signing | Re-verify artifact; never accept blindly |
| Signed script still causes dangerous side effects | Signing is not a behavioral code audit | Enforce permissions, code review, app control |
| User runs interactive commands despite `Restricted` | Policy is not a boundary blocking all code | Evaluate threat model and defense-in-depth layers |
| Policy setter reports saved yet ineffective | Higher-precedence scope overrides it | `Get-ExecutionPolicy -List` and policy owner |
| `-Force` failed to fix Access Denied | `-Force` does not grant elevation or ACLs | Check scope, privileges, and policy |
| Works on developer laptop, fails in CI | Different account, runtime, policy, or profile | Inspect runner/launcher and dependencies |
| `Get-Item -Stream` returns nothing | No MOTW or provider/filesystem lacks stream support | Never treat missing metadata as trust |
| Changed `CurrentUser` yet service still fails | Service account/session uses separate user preferences | Check service identity and host |
| Saw `ConstrainedLanguage`, assumed `Restricted` | Language mode differs from execution policy | Check `$ExecutionContext.SessionState.LanguageMode` |
| `Get-ExecutionPolicy` returns `Unrestricted` in WSL | Non-Windows enforcement differs from Windows | Verify runtime and OS |
| Script still fails after `Unblock-File` | Signature, ACL, app control, or code error remains | Diagnose layer by layer; stop guessing |

### 18.1. Five Myths to Avoid

1. **"RemoteSigned means scripts are safe."** False: it checks origin/signatures, not code logic.
2. **"AllSigned makes malicious scripts impossible."** False: malicious code can be signed or signing keys compromised.
3. **"LocalMachine is stricter than CurrentUser so it always wins."** False: scope precedence never chooses by "strictest."
4. **"Execution policy is Administrator privilege."** False: script-loading rules are distinct from tokens and ACLs.
5. **"Script blocked by policy? Just set Bypass."** False: that strips a control without addressing provenance, permissions, code, or operational policy.

### 18.2. Quick Diagnostic Checklist

- [ ] Have I verified the PowerShell runtime and OS running the script?
- [ ] Have I inspected effective policy and all five scopes in **the failing session**?
- [ ] Do I know the file's provenance and dependencies?
- [ ] Have I checked signature status and Internet zone metadata where relevant?
- [ ] Have I distinguished execution policy from ACLs, app control, and syntax errors?
- [ ] Have I identified the workload's account, host, and launcher (including CI/remoting/services)?
- [ ] Have I refrained from altering `LocalMachine`/Group Policy without authorization?
- [ ] If an authorized change is needed, do I have a snapshot, minimal scope, and rollback plan?

## 19. Practice Exercises with Solutions

### Exercise 1 — What Does Execution Policy Protect?

**Question:** Can execution policy guarantee all PowerShell commands are read-only?

**Answer:** No. Execution policy primarily governs conditions for **loading and running script and configuration files** on Windows. It does not restrict interactive commands or make scripts read-only. Data access is enforced by ACLs/tokens and application controls.

### Exercise 2 — Local vs. Internet-Downloaded Scripts

**Question:** Under `RemoteSigned`, do a locally authored script and an unsigned script tagged as from the Internet face the same requirement?

**Answer:** No. Local scripts need no signature under `RemoteSigned`; files identified as downloaded from the Internet require a signature from a trusted publisher. Both still require review and least privilege.

### Exercise 3 — Does `AllSigned` Block Signed Malicious Scripts?

**Answer:** Not guaranteed. It enforces signature/trust validation, not behavioral analysis. A script signed with a trusted publisher certificate can still contain unintended or malicious commands.

### Exercise 4 — Distinguishing `Unrestricted` and `Bypass`

**Answer:** `Unrestricted` on Windows may warn on certain Internet-origin scripts; `Bypass` suppresses **execution policy** warnings and blocks. Neither overrides ACLs, authorization, or higher-precedence Group Policy.

### Exercise 5 — Read Effective Policy Without Changing Configuration

**Answer:**

```powershell
Get-ExecutionPolicy
```

This is read-only for the running PowerShell session.

### Exercise 6 — List All Scopes in Precedence Order

**Answer:**

```powershell
Get-ExecutionPolicy -List
```

Read all five scopes in displayed order. Never run `Set-ExecutionPolicy` when the goal is purely observation.

### Exercise 7 — Does `CurrentUser` Outrank `LocalMachine`?

Suppose:

```text
MachinePolicy = Undefined
UserPolicy    = Undefined
Process       = Undefined
CurrentUser   = RemoteSigned
LocalMachine  = AllSigned
```

**Answer:** Effective policy is **`RemoteSigned`**, because `CurrentUser` outranks `LocalMachine`. PowerShell does not pick the "stricter" policy.

### Exercise 8 — Can Group Policy Outrank `Process`?

Suppose:

```text
MachinePolicy = AllSigned
UserPolicy    = Undefined
Process       = Unrestricted
```

**Answer:** Yes. Effective policy is **`AllSigned`**, because `MachinePolicy` outranks `Process`. Never try lowering scopes to evade organizational policy.

### Exercise 9 — Does `Undefined` Allow Running All Scripts?

**Answer:** No. `Undefined` merely means that scope sets no preference. PowerShell checks lower scopes or uses platform fallback when all scopes are `Undefined`. On Windows clients, fallback per `about_Execution_Policies` is typically `Restricted`.

### Exercise 10 — Which Scope Does `Set-ExecutionPolicy` Target When `-Scope` Is Omitted?

**Answer:** It defaults to **`LocalMachine`** on Windows, affecting all users and usually requiring elevation. Beginner instructions should specify `-Scope` explicitly instead of altering machine-wide policy just to run one script.

### Exercise 11 — Does `-Force` Override Administrator Permissions?

**Answer:** No. `-Force` on `Set-ExecutionPolicy` mainly skips confirmation prompts; it never creates an elevated token, bypasses ACLs, overrides higher-precedence Group Policy, or makes signed code safe.

### Exercise 12 — Does `Unblock-File` Validate a Downloaded Script?

**Answer:** No. It only modifies blocking metadata on supported filesystems. It never scans for malware, signs scripts, changes execution policy, or approves publishers. **Never use it prior to reviewing provenance, code, and policy**.

### Exercise 13 — Why Might a File on Disk Lack MOTW?

**Answer:** It may have been created locally, transferred across a filesystem lacking alternate data streams, downloaded by a tool that omitted tags, or copied/extracted without preserving provenance. **Absence of MOTW never proves a file is trustworthy**.

### Exercise 14 — Inspect Signatures Without Executing the Script

**Task:** Given a verified existing file `C:\Example\Build-Report.ps1`, check its signature status without running it.

**Answer:**

```powershell
$path = 'C:\Example\Build-Report.ps1'

if (Test-Path -LiteralPath $path -PathType Leaf) {
    Get-AuthenticodeSignature -LiteralPath $path |
        Select-Object Status, StatusMessage
}
```

`Get-AuthenticodeSignature` reads signature metadata only; `Valid` status still never replaces code review.

### Exercise 15 — Do Windows and Linux Enforce Execution Policy the Same Way?

**Answer:** No. On Linux/macOS, PowerShell 7+ reports `Unrestricted`, and **Windows-style enforcement does not apply** due to lacking Windows Security Zones. Rely on OS permissions, app control/sandboxes, and verified provenance.

### Exercise 16 — Do `-NoProfile` and Execution Policy Share the Same Purpose?

**Answer:** No. `-NoProfile` skips loading startup profiles in that session; execution policy controls conditions for loading/running script files. A `-NoProfile` session can still reject a `.ps1` due to policy.

### Exercise 17 — What Does `ParseInput` Check?

```powershell
$tokens = $null
$errors = $null

$null = [System.Management.Automation.Language.Parser]::ParseInput(
    'Get-Date', [ref]$tokens, [ref]$errors
)
```

**Answer:** It verifies **syntactic parsing** of the string; it does not execute `Get-Date`, read MOTW, or prove a script file satisfies execution policy or permissions.

### Exercise 18 — Script Runs on Laptop Yet Blocked in CI

**Answer:** The runner may use a different user/service identity, `pwsh` instead of `powershell.exe`, dedicated Group Policy, or unsigned artifacts. Check policy and runtime **on the runner**, inspect provenance and release pipeline, and never weaken machine-wide runner policy.

### Exercise 19 — Does `ConstrainedLanguage` Mean `Restricted`?

**Answer:** No. Constrained Language Mode restricts **usable PowerShell language features** under applicable conditions; `Restricted` is an **execution policy** governing script execution. Inspect both with:

```powershell
$ExecutionContext.SessionState.LanguageMode
Get-ExecutionPolicy
```

These values describe **two different mechanisms**.

### Exercise 20 — Designing a Workflow for a Blocked Script

**Task:** Outline a remediation workflow without defaulting to `Bypass` or `Unrestricted`.

**Answer:** Identify exact script path and runtime/host; read full error text; run `Get-ExecutionPolicy -List` and determine the winning scope; verify file provenance, MOTW, and signature; review source logic and dependencies; consult the policy owner on approved distribution/signing paths; test in a least-privilege environment; apply only an authorized minimal-scope change with snapshot/rollback if truly required; then verify the script works cleanly without unexpected side effects.

## 20. Takeaways

- **Execution policy is an auxiliary safety layer, not a security boundary.** It governs part of Windows script loading/execution; it is not a sandbox, permission model, or malware scanner.
- **Policies serve different roles:** `Restricted` blocks script files, `AllSigned` requires signatures, `RemoteSigned` distinguishes Internet-tagged files, `Unrestricted` can warn, `Bypass` suppresses policy blocks/warnings, and `Default`/`Undefined` depend on runtime and scope.
- **Precedence order is `MachinePolicy → UserPolicy → Process → CurrentUser → LocalMachine`.** Highest-precedence scope wins, not the strictest-looking policy. Group Policy can render lower-scope writes ineffective despite appearing to succeed.
- **Observe before editing:** `Get-ExecutionPolicy`, `Get-ExecutionPolicy -List`, `$PSVersionTable`, `$Host.Name`, signatures, and file metadata. Never pick `LocalMachine` or `-Force` merely to silence errors.
- **MOTW and signatures tell only part of the story.** Missing MOTW never proves safety; valid signatures never prove benign logic; `Unblock-File` is not security validation.
- **Windows PowerShell 5.1 and PowerShell 7+ keep separate preferences.** Cross-platform PowerShell on Linux/macOS reports `Unrestricted` without Windows enforcement semantics.
- **Separate execution policy from other controls:** ACLs/tokens, UAC, WDAC/AppLocker, CLM, JEA, EDR/AMSI, logging, and code review/authorization. Never treat execution policy as your sole authorization control.
- **CI, services, and remoting have their own runtimes, accounts, and policies.** Scripts should declare dependencies, inputs/outputs, and approved deployment mechanisms rather than relying on personal profiles or policy-lowering tricks.
- **When a script is blocked, verify provenance and policy first.** Any authorized change must use the narrowest scope, be verified in the live session, and include a rollback plan.

## Official References

The following Microsoft Learn references verify exact details for **your deployed PowerShell version** before making environment changes:

- [about_Execution_Policies — mechanism, values, scopes, and security limits](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_execution_policies)
- [Get-ExecutionPolicy — inspecting effective policy and individual scopes](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.security/get-executionpolicy)
- [Set-ExecutionPolicy — controlled edits, scopes, and `-WhatIf`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.security/set-executionpolicy)
- [about_Signing — script signing and trust conditions](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_signing)

**Note:** Different PowerShell versions and documentation branches can describe `Default` policy details or runtime nuances differently. When discrepancies occur, prioritize **version-specific documentation, read-only checks on the target host, and organizational policy**, rather than generalizing from another system.
