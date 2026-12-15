# Restricting Allowed Commands

In Privileged Access Management (PAM), granting access for a short time is not enough to control what an administrative account can do. An account existing for just ten minutes can still alter security configurations, extract credentials, or create persistent access mechanisms if given a shell with overly broad permissions.

In the **JIT and JEA** chapter, restricting allowed commands is how operational needs are converted into a specific, scoped, and auditable set of operations. **Just-in-Time (JIT)** restricts when and for how long access can be used; **Just Enough Administration (JEA)** restricts which administrative functions can be performed. The two mechanisms complement each other when protecting administrative accounts, service accounts, and sensitive infrastructure.

This lesson focuses on designing allowlists of commands, controlling parameters and target objects, identifying bypass paths, and tying execution to approvals, session logs, and audit evidence.

## 1. Granting access for a business action

A request like "allow on-call staff to handle payment service incidents" is still too broad to put directly into policy. It must be translated into explicit actions, such as:

- View status of the `ContosoBillingAgent` service on the assigned application server.
- Restart that exact service after approval within a JIT window.
- Read a set of diagnostic data stripped of sensitive information.

Modifying service configuration, replacing executables, creating accounts, reading vault secrets, or running arbitrary code do not automatically belong to that request.

A useful unit of authorization takes the form:

> Authenticated subject → approved action → defined target → restricted parameters → execution identity → conditions and expiration.

Example:

| Component | Scope of one grant |
| --- | --- |
| Subject | Authenticated on-call staff assigned an appropriate role |
| Action | Restart the payment service |
| Target | Service `ContosoBillingAgent` on server `APP-PAY-02` |
| Parameters | Disallow picking other services, other hosts, or launching helper programs |
| Execution identity | Identity holding required permissions on the target service |
| Conditions | Approved change request present and within JIT window |
| Evidence | Caller, request ID, target host, action, timestamp, and outcome |

The command name is only part of the permission. `Restart-Service` with a fixed target and `Restart-Service` for any service are two permissions with vastly different impact.

## 2. Combining JIT, JEA, and actual resource permissions

The authorization decision can be described with a conceptual expression:

```text
Allow execution =
    valid authentication
    AND allowed endpoint access
    AND JIT access currently active
    AND action belongs to JEA role
    AND parameters, target, conditions valid
    AND execution identity has permission on resource
```

This expression is a design model, not a built-in feature of every PAM product. The implementation team must determine which component checks each condition and which mechanism enforces it.

Three layers must work together:

1. **Authorization layer:** decides who enters which role, during which window, and after what approval.
2. **Action layer:** exposes only functions suited to the task; validates parameters before execution.
3. **Resource layer:** restricts permissions of the execution identity on the target OS, service, database, or API.

If operators still have a direct administrative login path with the same broad rights, they can bypass the restricted endpoint. Inventory local accounts, admin groups, SSH keys, service credentials, and other access paths with equivalent impact capabilities.

Similarly, hiding commands in a PAM portal does not remove the identity's permissions on the target system. A restricted endpoint paired with an overly privileged execution account still creates major risk if an allowed function has a flaw.

## 3. From operational need to allowlist

### 3.1. Start from the work to be completed

Gather actual operational tasks: viewing status, restarting, collecting diagnostics, or deploying an approved configuration. For each task, record inputs, outputs, required permissions, and side effects.

Do not start by copying the entire command set administrators normally use. Working habits inside a full admin shell typically include privileges exceeding what on-call tasks require.

An initial matrix might look like:

| Need | Exposed interface | Key constraints | Not in this role |
| --- | --- | --- | --- |
| Check service | `Get-BillingAgentStatus` | Assigned service only; returns name and status | Reading all service configs or secrets |
| Restart | `Restart-BillingAgent` | Target host fixed per endpoint; appropriate JIT requirement | Stopping arbitrary services or changing startup config |
| Collect diagnostics | Dedicated report export function | Bounded data sources, time window, and size | Reading arbitrary paths or exporting credentials |
| Change config | Separate change workflow | Approved config templates, validated and reversible | Opening an editor with admin rights |

Not every function in the matrix needs to live in one role. A status-only role can be separated from a restart role to avoid granting unnecessary privileges.

### 3.2. Default deny, expand gradually with evidence

For an administrative interface, operations not yet described and tested must be denied by default. When new needs arise, add specific actions along with constraints and test evidence.

A denylist alone is usually insufficient because other programs, aliases, modules, or APIs may achieve the same result. Rather than just banning one shell name, identify which behaviors are disallowed and control every interface that could lead to those behaviors within the deployment scope.

Denials must also be logged. A blocked command may reflect an operator mistake, a policy not yet covering the job, or an attempt to exceed privilege. Do not automatically open permissions merely because many requests were blocked.

## 4. Restrict both parameters and targets

### 4.1. An allowed command name does not sufficiently define privilege

The components below must be examined together:

| Component | Question to answer | Typical restriction approach |
| --- | --- | --- |
| Command or function | Does it perform exactly one task? | Expose purpose-built functions instead of general interfaces |
| Parameters | Can they alter impact or enable dangerous modes? | Accept only needed parameters; enforce types and value domains |
| Target | Can it pivot to another host, service, tenant, or resource? | Bind target to the role and approved request |
| Path | Can it escape a directory or traverse links? | Normalize, resolve actual target, and check permissions on target |
| Execution input | Does it accept code, script blocks, or command strings? | Avoid providing arbitrary code execution capability |
| Output | Could it leak data or return credentials? | Return only fields needed for the task |
| Running identity | When the command runs, whose rights does the system use? | Use least privilege sufficient for the action |

A parameter named "diagnostic file" can become a secret-reading privilege if arbitrary paths are allowed. A "server" parameter can expand privilege to other infrastructure if the system does not verify against approved assets.

### 4.2. Prefer finite values and explicit structure

If only a few targets are valid, use a concrete list of values or a protected mapping table. If patterns are needed, define exact syntax, length limits, and value ranges; avoid overly permissive patterns.

Never concatenate user-supplied strings into a shell command running with high privilege. When a program must be invoked, pass arguments through a structured interface and validate the meaning of each argument. Separating arguments from a shell reduces character-interpretation bugs, but does not prevent a valid program option from causing out-of-bounds impact.

If paths are accepted, checking a string prefix alone is usually insufficient. Account for relative paths, `..` segments, symbolic links, junctions, and potential replacement of the target file between check and use. When safety is hard to guarantee, accept report IDs or object IDs so the system itself selects a protected path.

### 4.3. Controlling pipelines, indirect inputs, and role combinations

A policy must examine pipeline object passing, aliases, module-qualified command names, module loading, and indirect input forms supported by the technology in use.

In PowerShell JEA, when a user maps to multiple role capabilities, permissions can be additive. Do not infer that a narrow role narrows a broader role granted alongside it. Inspect the effective permission set after combining all roles and endpoint configurations.

Constraining individual commands also does not guarantee constraining an action sequence. For example, if a user can both edit a service's executable and restart that service, they can make their modified code run under the service's identity.

## 5. PowerShell JEA example: two functions for one service

Suppose on-call staff need to check status and restart `ContosoBillingAgent` on a member Windows server. Instead of exposing a full admin shell, the JEA endpoint exposes only two dedicated functions:

- `Get-BillingAgentStatus`: returns the name and status of the fixed service.
- `Restart-BillingAgent`: restarts that service and returns post-operation status.

The role capability example below illustrates the contents of a `.psrc` file. It does not by itself set up JIT groups, approvals, endpoints, service permissions, or evidence storage.

```powershell
@{
    GUID = '94d0b8e6-18c5-4d4b-a0f7-840f83d96f73'
    Author = 'PAM Platform Team'
    Description = 'Restricted operations on ContosoBillingAgent'

    ModulesToImport = @('Microsoft.PowerShell.Management')

    VisibleCmdlets = @()
    VisibleExternalCommands = @()
    VisibleProviders = @()

    VisibleFunctions = @(
        'Get-BillingAgentStatus'
        'Restart-BillingAgent'
    )

    FunctionDefinitions = @(
        @{
            Name = 'Get-BillingAgentStatus'
            ScriptBlock = {
                [CmdletBinding()]
                param()

                $service = Microsoft.PowerShell.Management\Get-Service `
                    -Name 'ContosoBillingAgent' `
                    -ErrorAction Stop

                [pscustomobject]@{
                    Name = $service.Name
                    Status = [string]$service.Status
                }
            }
        }
        @{
            Name = 'Restart-BillingAgent'
            ScriptBlock = {
                [CmdletBinding()]
                param()

                Microsoft.PowerShell.Management\Restart-Service `
                    -Name 'ContosoBillingAgent' `
                    -ErrorAction Stop

                $service = Microsoft.PowerShell.Management\Get-Service `
                    -Name 'ContosoBillingAgent' `
                    -ErrorAction Stop

                [pscustomobject]@{
                    Name = $service.Name
                    Status = [string]$service.Status
                }
            }
        }
    )
}
```

### 5.1. Constraints demonstrated

Both functions have no business parameters letting callers pick services, paths, hosts, or command strings. PowerShell common parameters must still be factored in when evaluating behavior; `param()` does not eliminate all parameters of an advanced function.

The functions invoke management cmdlets using module-qualified names and a fixed service name. Output includes only selected fields instead of returning full service configuration details.

Empty `VisibleCmdlets`, `VisibleExternalCommands`, and `VisibleProviders` lists indicate this role capability does not proactively expose those corresponding interfaces. A JEA endpoint still includes baseline session commands depending on configuration type and may inherit permissions from other role capabilities. Effective permissions must be inspected; do not treat the snippet above as proof that a session has strictly those two commands in every deployment.

### 5.2. Deployment conditions accompanying the example

The role capability must be placed inside a PowerShell module following appropriate JEA structure, then referenced by the role definition of a session configuration using `RestrictedRemoteServer`. Capability files, modules, and endpoint configs must be controlled by policy administrators; role grantees must not be able to modify them.

The endpoint's execution identity needs permission to query and control the corresponding service. Running under a virtual account does not guarantee least privilege; determine the exact groups and actual rights that account receives in the deployment environment. Do not copy member-server assumptions verbatim onto domain controllers.

The endpoint in the example fixes the target host by where the session is established. Endpoint access policy must bind this host to the JIT request. Do not expose additional remoting commands or target-host parameters to callers without corresponding need and controls.

Executables, installation directories, configurations, and components loaded by the service must have appropriate write permissions. If callers can replace code loaded by the service, allowing only a service restart can still lead to code execution under the service's privileges.

`Restart-BillingAgent` only performs service control and reads back status. A `Running` status does not prove the application has recovered or payment transactions are working. If the task requires verifying application health, add a clearly scoped health-check function.

### 5.3. The JIT part outside role capability

A practical design might grant access to the restart endpoint via temporary groups, a PAM system, or a time-bounded orchestration portal. A status-only role can use a separate group with narrower rights.

Do not treat writing a ticket ID into a parameter as proof of approval. If the system accepts a request ID, it must check against an authoritative approval source and validate caller, action, asset, expiration, and related conditions.

When the JIT window closes, removing group membership does not guarantee closing already-authenticated sessions or stopping running jobs. Session termination, token revocation, or deadline checks at appropriate enforcement points must be designed and tested. Exact behavior depends on the authentication system and endpoint implementation.

## 6. Identifying small permissions that open big paths

### 6.1. Arbitrary code execution

Interfaces executing command strings, script blocks, subprocesses, or user-written scripts generally go beyond a narrow administrative task. For a role only needing service operations, there is no default reason to expose subshells, general execution tools, or functions accepting code content.

A wrapper that merely renames an arbitrary execution command keeps the same dangerous privilege level. A wrapper is valuable when it constrains inputs, targets, and internal behavior.

### 6.2. Files, configurations, and code-loading mechanisms

Permission to edit a file can equate to permission to run code if that file is loaded by a privileged process. Examine configs supporting hooks, plugins, modules, libraries, scheduled tasks, and startup scripts.

Write permissions on directories holding JEA modules or wrappers can also defeat command allowlists. Protecting policy code and configurations is part of the privilege boundary.

### 6.3. Reading data and accessing vaults

"Read-only" does not mean low risk. Commands reading files, environment variables, configs, or logs can expose passwords, tokens, and private keys. If a user account only needs to restart a service, do not implicitly allow retrieving the service's credentials from a vault.

When a workflow requires a secret to execute, prefer mechanisms allowing the execution component to use the secret without returning the secret value to the caller. Exposed long-lived credentials may remain usable after the JIT window ends; credential lifecycle and rotation must be managed separately.

### 6.4. Logging and evidence protection

Do not grant the same role permission to perform privileged actions and permission to delete evidence of those actions. Restrict local log modification rights and forward evidence to storage with independent access controls when auditing requires it.

Transcripts are helpful, but do not replace full execution logs or target resource logs. Outputs and error messages can also contain sensitive data; control what is logged and who can view it.

## 7. Verify boundaries before production use

Both permitted tasks and variants that must be denied need verification. The cases below are suggestions for building tests in a target system's test environment.

| Case | Expectation | Evidence to correlate |
| --- | --- | --- |
| Authorized user calls status function | Returns exact service name and status | Caller, endpoint, outcome |
| User with valid JIT calls restart function | Only assigned service is affected | Grant decision and events on target host |
| Passing another service name to function not taking this parameter | Rejected before changing resources | Parameter binding error and resource state |
| Directly calling unexposed admin cmdlet | Denied per endpoint's effective permissions | Session log and policy decision |
| Attempting to run arbitrary program or code | Fails to execute in this role | Denial event; no out-of-scope impact |
| Using alias, pipeline, or alternative invocation form | Does not bypass action constraints | Outcome matching intended policy |
| User holds multiple roles simultaneously | No broad permissions outside design appear | Aggregated effective permission list |
| JIT expires while session remains open | Further execution blocked or session terminated per design | Expiration timestamp and test result on old session |
| Attempting to modify wrapper or service code | Denied without separate change role | File permissions and access logs |
| Task fails or service does not exist | Reports clear error without escalating to broader mechanism | Execution error and no out-of-scope side actions |

Testing must use the actual identity, endpoint, and role combinations operators will use. Testing with a full admin account can mask permission errors or yield unrepresentative results.

After updating modules, wrappers, endpoint configs, or invoked programs, re-evaluate related assumptions. An update introducing new parameters or changing config-loading behavior can alter the actual capabilities of granted commands.

## 8. Linking commands to sessions and audit evidence

For every privileged action, it must be possible to trace at least:

- Requester identity, authentication method, and target execution identity.
- Request ID or access grant session along with the corresponding approval decision.
- Role, policy version, or wrapper version applied at execution.
- Normalized endpoint, target resource, action, and parameters.
- Start timestamp, end timestamp, outcome, and denial reason if any.
- References to session logs and related events on the target resource.

Do not record secret values in evidence merely to increase traceability. For sensitive inputs, record identifiers or required attributes according to data protection design.

Correlation must rely on trustworthy system-generated identifiers, not solely on caller-supplied description strings. If multiple sessions share one execution identity, sufficiently precise correlation mechanisms are needed to pinpoint the human and request behind each action.

During incident investigation, the questions to answer are: who was granted what permissions, under what conditions, what they actually did, and which resources were affected. A list of allowed command names answers only part of that chain.

## 9. Handling needs outside current scope

When a legitimate operation is blocked, record the task needing completion, affected assets, denial cause, and missing minimal permissions. Then update the role or create a dedicated workflow with corresponding tests.

Emergency situations need a predefined break-glass mechanism: eligible personnel, privilege scope, expiration, reason capture, and post-use review. Do not turn a wrapper's missing-permission error into an automatic trigger opening a full admin shell.

Each added action should update the permission matrix, operational documentation, test cases, and policy version evidence. Periodically remove permissions no longer serving real tasks, cross-checking against usage logs and on-call needs.

## 10. Principles to remember

Command restriction works when it binds **action, parameters, target, identity, and execution conditions**. A simple list of command names is insufficient if users can still run code indirectly, alter components loaded by privileged processes, or access another administrative path.

In PAM, JIT shrinks the time privilege is used; JEA shrinks the administrative capability provided; least privilege on resources limits impact if mistakes occur. Combining all three layers with access-path inventory, credential protection, session monitoring, and evidence retention keeps special privileges tied strictly to approved tasks.
