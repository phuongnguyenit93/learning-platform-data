# PowerShell constrained language

## Objectives and Windows PAM context

PowerShell is an essential administrative tool on Windows, yet a privileged shell session can do far more than the operator's original request. In privileged access management (PAM), you must simultaneously control who gets access, what privileges are granted, usage duration, code execution capability, and session evidence.

This lesson presents **Constrained Language Mode (CLM)** within Windows PAM scope. The recurring scenario is a support team handling an application service issue during an approved window. They need to inspect status and perform several defined operations rather than receiving an all-purpose full-privilege administrative shell.

After this lesson, you will be able to:

- Explain what CLM restricts and which boundaries PAM or the operating system must still enforce.
- Distinguish language mode from execution policy, Windows permissions, and JEA.
- Distinguish testing CLM in a single session from enforcement via application control.
- Design tests for interactive sessions, trusted scripts, and different administrative paths.
- Link test results to tickets, identities, target assets, and PAM sessions.

Commands in this lesson are examples for practicing on a Windows test machine. Machine names, services, organizational paths, and illustrative tickets do not represent pre-existing configuration on your system.

## 1. CLM controls language capabilities

Language mode defines which language elements are allowed inside a PowerShell session. The four values are:

| Mode | Main meaning |
| --- | --- |
| `FullLanguage` | Full use of the PowerShell language. |
| `ConstrainedLanguage` | Preserves many common scripting capabilities while restricting object types and sensitive operations. |
| `RestrictedLanguage` | Restricts expressions and language constructs, commonly seen when processing configuration data. |
| `NoLanguage` | Disallows user entry of language constructs such as script blocks; the session primarily accepts command invocations. |

In a FullLanguage or ConstrainedLanguage session, the mode can be checked with:

```powershell
$ExecutionContext.SessionState.LanguageMode
```

In NoLanguage, even this property-access expression may be rejected; therefore, a failed check command alone is not enough to conclude an endpoint is broken. Refer to [Microsoft's about_Language_Modes](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_language_modes?view=powershell-7.5).

Do not interpret the name `RestrictedLanguage` as an automatically better choice than CLM for PAM. Design decisions must start from the work to be delegated and the actual endpoint, not from a feeling about which mode has a "stricter" name.

### Two questions that must be kept separate

1. **Is the account permitted to perform the action?** This is a question of tokens, privileges, ACLs, roles, and access policies.
2. **Is the PowerShell code permitted to use that language capability?** This is a question of language mode and code trust.

A CLM session with administrative privileges can still invoke administrative cmdlets allowed by the environment. CLM does not on its own build a list saying "manage only application A's service."

Conversely, FullLanguage does not automatically grant administrative privileges. A FullLanguage script running under a regular account remains subject to Windows permission checks. PAM design must evaluate both questions instead of substituting the result of one for the other.

## 2. Restricted capabilities and what still works

CLM retains variables, conditionals, loops, pipelines, and many administrative operations via cmdlets. It narrows the use of .NET types outside an allowlist, calling sensitive methods, defining arbitrary types, and capabilities that can expand code execution. The [PowerShell Team article on CLM](https://devblogs.microsoft.com/powershell/powershell-constrained-language-mode/) explains this goal.

For example, a pipeline viewing service info does not inherently require direct .NET programming:

```powershell
Get-Service |
    Where-Object Status -eq 'Running' |
    Select-Object -First 5 -Property Name, Status
```

From a task-design perspective, prefer administrative interfaces with clearly defined inputs and outputs. If the requirement is merely checking service status, compiling C# on the fly inside a support session greatly expands the scope that must be assessed.

Restrictions do not mean "every cmdlet is blocked" or "external programs can no longer be run." Ability to run other tools also depends on application control and account permissions. An environment with CLM that still allows too many administrative tools does not meet least-privilege goals.

Additionally, a language error does not prove an action is controlled across every path. If the business requirement is to prevent modifying application configuration, you must also verify file modification rights, application admin interfaces, and corresponding remote access paths.

## 3. Distinguishing control layers

| Layer | Question it solves | Evidence to have |
| --- | --- | --- |
| Identity and MFA | Who is requesting access? | User, authentication method, timestamp. |
| PAM and JIT | Can they enter this asset in this window? | Ticket, approval, duration, and session. |
| Windows permissions | Which resources may the token affect? | Roles, groups, ACLs, and permission scope. |
| JEA | Which commands and scope may the admin session call? | Endpoint, role capability, and testing. |
| Application control | Which programs or code files are trusted? | Active policy and decision per file. |
| CLM | Which language capabilities may the PowerShell code use? | Mode in the right context and behavioral tests. |
| Logging | Can what happened be explained? | Events, matching transcripts, and session linkage. |

This table is a design model for the lesson's PAM scenario, not a claim that a single product supplies every layer automatically.

### Execution policy does not replace CLM

Execution policy governs conditions for loading configs and running scripts. It is not a security boundary to limit an account's capabilities. Applying `AllSigned` also does not mean every signed piece of code is business-appropriate or allowed by application control. Microsoft states this limitation clearly in [about_Execution_Policies](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_execution_policies?view=powershell-7.5).

Therefore, a report stating "execution policy is enabled" does not answer acceptance questions: what mode the interactive shell runs in, which scripts are trusted, or whether the operator can use current privileges to alter resources outside the ticket.

### CLM does not replace JEA

JEA serves administrative delegation via configured sets of commands, functions, and external executables. It can let regular users perform a privileged task through the endpoint's execution identity. See [JEA overview](https://learn.microsoft.com/en-us/powershell/scripting/security/remoting/jea/overview?view=powershell-7.5).

If the requirement is "only allowed to restart the ContosoWorker service," merely turning on CLM for a local administrator account is too broad for the requirement. A better design is defining a narrow task at the endpoint, validating parameters, and tying endpoint access rights to the PAM workflow.

## 4. Testing mode and enforcing via policy are two different things

You can set the mode for the current session to learn how the language responds:

```powershell
$ExecutionContext.SessionState.LanguageMode = 'ConstrainedLanguage'
```

This is an in-session test. It does not prove an enforcement policy exists on the machine, and provides no guarantee for other sessions. Likewise, testing environment variables such as `__PSLockdownPolicy` must not be used as a security deployment mechanism. This distinction is explained in the [PowerShell Team CLM post](https://devblogs.microsoft.com/powershell/powershell-constrained-language-mode/).

For real systems, PowerShell integrates with Windows application control. Microsoft now prioritizes App Control for Business, previously commonly known as WDAC; PowerShell also integrates with AppLocker. Under an appropriate policy, policy-allowed code can run in FullLanguage while untrusted code receives CLM or is blocked depending on capabilities and policy choices. Refer to [App Control and PowerShell](https://learn.microsoft.com/en-us/powershell/scripting/security/app-control/application-control?view=powershell-7.5) and [how to use App Control for PowerShell](https://learn.microsoft.com/en-us/powershell/scripting/security/app-control/how-to-use-app-control?view=powershell-7.5).

### Mode must be interpreted in the right context

A policy-allowed script can use FullLanguage while the interactive shell remains constrained. Thus, two differing mode outputs do not automatically prove policy is disabled.

When recording evidence, identify:

- Whether the result came from an interactive shell or inside a script.
- Which script file ran, which version, and why policy trusts it.
- Which engine, host, account, and machine executed it.
- Whether the test is in audit or enforce mode, and which policies are active.

For example, if the goal is checking a support operator's interactive shell, do not run a trusted script to print the mode and treat that as the user's mode.

## 5. Preparing hands-on practice on a test machine

Before testing, record a small profile:

| Attribute | Illustrative example |
| --- | --- |
| Test machine | `PAM-WIN-LAB01` |
| Account | Non-administrative test account |
| Goal | Observe CLM behavior in a single session |
| Test type | Manual mode demonstration, not policy acceptance |
| PAM session | Session ID if the lab goes through a PAM gateway |
| Data | Do not use production passwords or data |

Open a **separate** PowerShell window for the lab. If using Windows PowerShell:

```powershell
powershell.exe -NoLogo -NoProfile
```

If PowerShell 7 is installed and is the engine to test:

```powershell
pwsh.exe -NoLogo -NoProfile
```

Choose the right engine installed and in test scope; there is no need to install another engine just to run examples. Both commands open interactive sessions, so do not use them inside unattended automated workflows.

In the new session, record:

```powershell
$PSVersionTable
$PSHOME
$PID
$ExecutionContext.SessionState.LanguageMode
```

`-NoProfile` reduces profile influence when comparing results. It is not a mechanism to disable application control and does not prove the session is already CLM-enforced.

If the session is already in ConstrainedLanguage due to policy, note that fact and do not try switching to FullLanguage to run the lab. In that case, the hands-on exercise simply observes the behavior of the existing configuration.

## 6. Lab: observing allowed and restricted operations

### Step 1: switch mode in the lab session if currently FullLanguage

```powershell
$ExecutionContext.SessionState.LanguageMode = 'ConstrainedLanguage'
$ExecutionContext.SessionState.LanguageMode
```

The expected result in this test is `ConstrainedLanguage`.

### Step 2: run a read-only task

```powershell
$runningServices = Get-Service |
    Where-Object Status -eq 'Running'

$runningServices |
    Select-Object -First 5 -Property Name, Status
```

The goal is to confirm a simple administrative pipeline still works. Do not use this result to infer all business modules or scripts are compatible.

### Step 3: test calling a method outside allowed types

```powershell
[System.IO.File]::Exists("$env:WINDIR\win.ini")
```

Under CLM with constrained execution, calling a method on this type is expected to be denied. Record the actual error; a commonly seen identifier is `MethodInvocationNotSupportedInConstrainedLanguage`.

This example only checks path existence without modifying system content. Do not switch to dangerous privileged operations to "prove" CLM.

### Step 4: test compiling an arbitrary type

```powershell
Add-Type -TypeDefinition @'
public class PamClmDemo
{
    public int Value = 1;
}
'@
```

Under CLM with constrained execution, creating a type from arbitrary C# code is expected to be rejected. This test does not mean all uses of `Add-Type` behave identically: loading permitted assemblies must be checked against documentation and specific policies.

### Step 5: record an accurately scoped conclusion

Sample record:

```text
Test type: Manual session demonstration
Host: PAM-WIN-LAB01
Engine: Recorded from PSVersionTable
Interactive mode: ConstrainedLanguage
Read-only service query: Allowed
Non-core method probe: Rejected, actual error attached
Arbitrary type definition: Rejected, actual error attached
Machine-wide enforcement: Not established by this test
```

Close the lab session with `exit` when done. Do not alter profiles, system policies, or machine-wide environment variables to run this exercise. Examples are scripts for learners to run; they are not claims that your machine has been tested.

## 7. Designing the path of a PAM session

In the ContosoWorker support example, steps can be designed as follows:

```mermaid
flowchart TD
    A["Support operator submits request"] --> B["PAM authenticates and reconciles ticket"]
    B --> C["Grant access during JIT window"]
    C --> D["Designated administrative endpoint"]
    D --> E["In-scope commands and parameters"]
    E --> F["Operate on target service"]
    D --> G["Application control and language context"]
    G --> E
    F --> H["Evidence tied to user and session"]
    H --> I["Expire, close session, and verify revocation"]
```

The diagram is an illustrative design. Verify which mechanisms your specific PAM product uses to grant and revoke access.

### Assigning roles to each control

In this design:

- The approval workflow decides who has a valid need.
- JIT decides when that person gets access.
- The endpoint and execution privileges decide what work can be performed.
- Application control decides which code and tools are trusted.
- CLM narrows language capabilities of untrusted code.
- Evidence collection explains outcomes and investigates discrepancies.

JIT expiration must not be treated as proof that every open session terminated automatically. Test expiration with the exact session type, including disconnected-then-reconnected sessions, per the PAM mechanism in use.

## 8. Trusted scripts are part of the privileged scope

Allowing a script to use FullLanguage is a code-trust decision. Operations must know where the code comes from, who approves changes, and which dependencies are loaded.

Authenticode signatures help verify the signer and signature status of a file; they do not replace functional review. Signature information for an illustrative script can be read with:

```powershell
Get-AuthenticodeSignature -LiteralPath 'C:\Program Files\Contoso\PAM\Get-AppStatus.ps1' |
    Select-Object -Property Status, StatusMessage, SignerCertificate
```

Replace the path with a prepared test file. Having a valid signature does not automatically prove policy allows that file. See [about_Signing](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_signing?view=powershell-7.5).

### Approval profile for an administrative package

An allowed package in the example should have:

| Item | Evaluation question |
| --- | --- |
| Owner | Which team is accountable if code fails or must be revoked? |
| Function | Does the package only read status or can it alter configuration? |
| Inputs | Can users supply arbitrary paths, target machines, or code snippets? |
| Dependencies | Does it load modules, helpers, or configs from user-writable locations? |
| Execution identity | Does the code use the caller's privileges or another privileged identity? |
| File trust | Which policy allows the package and based on what criteria? |
| Changes | Does a new release require updating the trust decision? |
| Revocation | Can this specific package be stopped from running when risk is detected? |

Do not approve a high-privilege wrapper just because its name sounds narrow. For instance, a function named "view status" that accepts an arbitrary command-string parameter is no longer a read-only interface. Evaluation must inspect the entire input-handling path.

### Dependencies and dot-sourcing

Do not assume allowing the entry-point script makes the whole dependency chain run properly. App Control evaluates related components; modules and manifests must also be reviewed. Microsoft recommends using modules to share functionality rather than relying on dot-sourcing in these scenarios. See [App Control script enforcement](https://learn.microsoft.com/en-us/windows/security/application-security/application-control/app-control-for-business/design/script-enforcement).

Dot-sourcing imports definitions into the caller's scope. When the two sides have different language modes, PowerShell may reject it to protect trust boundaries. Do not fix this error by automatically broadening trust to every helper. See [explanation of dot-sourcing and language mode](https://devblogs.microsoft.com/powershell/powershell-constrained-language-mode-and-the-dot-source-operator/).

Operationally, list dependencies first, decide which components truly require full language capabilities, and test the entire package under the exact target policy.

## 9. Deploying in verification waves

### Wave 1: identify asset scope and access paths

List paths needing acceptance, such as:

- Shell on target machine via a PAM-granted admin session.
- PowerShell Remoting to designated endpoints.
- Automated scripts invoked by agents or scheduled tasks.
- Other support tools opening sessions or PowerShell processes.

Include only truly permitted engines and hosts in the list. A version no longer supported by the organization should not be treated as a default fallback path.

### Wave 2: test policies on representative machines

Use test machines matching real asset groups in Windows build, engine, modules, and admin tools. Record the actually active policies rather than only inspecting intended policy files.

Do not assume audit mode never alters behavior. How PowerShell handles audit mode and interactions across multiple policies depend on the engine and actual configuration. Therefore, test the effective policy set and check version-specific guidance. Refer to [App Control guidance for PowerShell](https://learn.microsoft.com/en-us/powershell/scripting/security/app-control/how-to-use-app-control?view=powershell-7.5).

### Wave 3: assess business impact

Every script failure must be classified:

1. Resource access permission error.
2. Language error under CLM.
3. File or dependency not allowed by policy.
4. Module incompatible with engine.
5. Wrong endpoint or wrong execution identity.

This classification fixes the real root cause. For example, adding administrator rights does not properly fix a CLM-restricted data type error; allowing a script FullLanguage also does not create read access to resources the account lacks.

### Wave 4: enforce and expand under control

Before expanding, the deployment team needs passing acceptance results, a tested rollback scenario, and recovery access channels per organizational workflow. Every exception needs an accountable owner, asset scope, and expiration date.

An exception for a specialized script should be tracked like a code privilege grant. If the justification is "need to handle any incident that might occur," the request scope is not yet clear enough to evaluate.

## 10. Acceptance test matrix

The matrix below is proposed for the illustrative scenario. Cells must be populated from real tests.

| ID | Context | Test | Evaluation criterion |
| --- | --- | --- | --- |
| T01 | Interactive shell via permitted PAM path | Record engine, account, mode | Matches baseline for that access path. |
| T02 | Interactive shell under CLM enforcement | Attempt method on non-allowlisted type | Appropriately denied and error logged. |
| T03 | Legitimate support task | View status of defined service | Completes via granted interface. |
| T04 | Task-constrained endpoint | Request out-of-scope service | Denied by scope control, not merely hoping CLM blocks it. |
| T05 | Policy-allowed script | Run administrative package and dependencies | Correct function, correct identity, no unintended privileges. |
| T06 | Modified script version | Re-evaluate trust per rule type | Decision matches policy; do not assume every edit is blocked. |
| T07 | Other permitted host or engine | Repeat corresponding tests | No admin path misses controls. |
| T08 | Access expiration | Attempt continuation and session re-creation | Result matches committed revocation mechanism. |
| T09 | Known event in lab | Locate evidence at collection store | Links asset, timestamp, and session. |
| T10 | Configuration rollback | Execute approved lab scenario | Restores admin service and preserves change trail. |

T06 deserves special care: hash rules and signer rules identify files differently. Allowing an updated version can be by design. The goal is verifying the intended trust decision rather than forcing one uniform result across all rule types.

For JEA endpoints, also review risks from commands capable of creating new runspaces, running arbitrary code, or escaping endpoint scope. That is a separate design requirement not solved automatically by CLM. See [JEA Security Considerations](https://learn.microsoft.com/en-us/powershell/scripting/security/remoting/jea/security-considerations).

## 11. Session evidence and monitoring

Three evidence groups should be collected for a test or operational session:

1. **Request and grant:** requester, ticket, approval, asset, and duration.
2. **Execution context:** target machine, engine, endpoint, execution identity, mode, and relevant policies.
3. **Outcome:** operations, key inputs, success or error state, session ID, and evidence location.

This is a recommended record model. Do not put passwords, tokens, or secrets into command descriptions as evidence.

### Checking PowerShell channels

PowerShell channels on a machine can be listed with a read query:

```powershell
Get-WinEvent -ListLog '*PowerShell*' |
    Select-Object -Property LogName, IsEnabled, RecordCount
```

When Script Block Logging is configured, PowerShell 7 on Windows logs event 4104 under `PowerShellCore/Operational`. Windows PowerShell has its own channel, typically `Microsoft-Windows-PowerShell/Operational`; choose the right engine. Refer to [PowerShell logging on Windows](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_logging_windows?view=powershell-7.5).

Query example on a lab machine using PowerShell 7:

```powershell
$since = (Get-Date).AddMinutes(-15)

Get-WinEvent -FilterHashtable @{
    LogName   = 'PowerShellCore/Operational'
    Id        = 4104
    StartTime = $since
} -MaxEvents 20 |
    Select-Object -Property TimeCreated, Id, RecordId, Message
```

This command does not enable logging. Empty results can stem from no events occurring, wrong channel, disabled config, expired retention, or missing read permissions. Use a known lab event to verify the collection pipeline rather than concluding "no logs means no activity."

### Interpreting application control events

Decision messages about a script file must be reconciled against actual script host behavior. An event saying a file was not allowed does not necessarily prove every line of the script was prevented from running; the host may apply restrictions instead of a complete block. Microsoft notes this in [script enforcement with App Control](https://learn.microsoft.com/en-us/windows/security/application-security/application-control/app-control-for-business/design/script-enforcement).

When investigating, link events by timestamp, target machine, file path, identity, and PAM session. A screenshot showing `ConstrainedLanguage` describes a single checkpoint; it is not enough to prove the entire session was restricted as required.

## 12. Design scenario: supporting the ContosoWorker service

Operations has the following needs:

- View ContosoWorker status on a group of application servers.
- Restart only that service when a ticket permits.
- Access only during a 20-minute window.
- Have evidence of who requested, who executed, and the outcome.

### Initial design

The team grants local administrator for 20 minutes and turns on CLM for the shell. This design narrows only part of the language capability. It does not clearly show why the user cannot affect other services using the administrator privileges they hold.

### Narrowed design

In the adjusted illustrative approach:

1. User authenticates with an individual identity at PAM.
2. Ticket specifies machine group and specific task.
3. User accesses the defined endpoint within the permitted window.
4. Endpoint exposes read and restart operations with a fixed service scope.
5. Execution identity holds only the permissions the task requires.
6. Code packages serving the endpoint are change-managed and evaluated by policy.
7. Untrusted shells or code are constrained per application control baseline.
8. Operation outcomes tie to user and session; expiration is tested separately.

Not every organization deploys identically. The value of the approach is pointing out which control owns each requirement rather than assigning every requirement to CLM.

### Exceptions to handle

Suppose a vendor diagnostic package requires FullLanguage. The team must evaluate the package's functionality, dependencies, asset scope, and execution identity. Allowing FullLanguage for the package does not imply opening an unrestricted shell for users.

The exception record must answer: which package is allowed, who owns it, who can modify it, when it expires, and how to revoke it. If any of these items is undefined, the exception is hard to audit and hard to handle in an incident.

## 13. Diagnosing common discrepancies

| Symptom | What to check | Appropriate remediation |
| --- | --- | --- |
| Only manually modified sessions show CLM | Is application control enforcing or was it only an in-session test? | Record exact test type and inspect deployed policies. |
| Trusted script reports FullLanguage | Was mode read inside the script or the shell? | Reconcile context and trust decision before concluding. |
| Signed script still fails to run as expected | Signature, allow rule, dependencies, and engine | Fix missing or wrong component, then re-test package. |
| Method invocation error | Are type and operation outside CLM capabilities? | Use an appropriate admin interface or assess code-trust need. |
| Access denied error | Token, ACLs, and target resource | Fix task permissions; do not assume this is a CLM error by default. |
| Dot-source error | Do both components share the same trust context? | Review module and dependency design. |
| Cannot read mode variable on restricted endpoint | Is it NoLanguage or RestrictedLanguage? | Use configuration profile and tests matching the endpoint. |
| Still able to modify out-of-ticket resources | Are privileges or endpoint scope too broad? | Narrow permissions and task interface. |
| Events missing centrally | Source channel, config, read rights, forwarding, and clock | Trace one lab event from source to destination. |
| JIT window expired yet session still active | Actual revocation mechanism for that session | Adjust PAM workflow or config based on testing. |

The troubleshooting principle is to fix the control layer causing the discrepancy. Do not add a broad exception at another layer to mask errors, as technical errors may disappear while access requirements remain unmet.

## 14. Recommended acceptance record

A record for a Windows PAM machine group can use this template:

```text
Asset group:
Business operation:
Requesting identity:
Execution identity:
PAM session and ticket:
Allowed endpoint and connection route:
Windows build:
PowerShell engine, version and host:
Active application control policies:
Audit or enforce observations:
Interactive language mode:
Trusted package version and trust basis:
Allowed operation result:
Out-of-scope operation result:
CLM behavior test results:
Logging source and collection evidence:
Expiry and session revocation result:
Exception owner and expiry, if any:
Reviewer and review time:
```

Mark as passed only when evidence answers three separate questions: the user entered only the approved scope, the task is constrained as designed, and restricted language capabilities work properly on the execution paths needing protection.

CLM brings value in Windows PAM when situated inside a design featuring enforced policy, trusted-code management, least privilege, and traceability. A single line displaying mode is the starting point for checking that design, not the entirety of acceptance.
