# UAC policy

## Lesson objectives

User Account Control (UAC) is an elevation control component on Windows. In Endpoint PAM, UAC configuration helps determine how the operating system handles a request to run a program with administrative privileges: requiring consent, requiring administrative credentials, or denying the request.

A sound UAC policy must pair with removing standing local admin, granting least privilege for the exact task, controlling credentials, and collecting evidence. Enabling UAC while leaving every user as a local admin does not solve the full privileged access management problem.

After this lesson, you can:

- Distinguish signing in with an administrative account from running an elevated process.
- Explain the difference between a consent prompt and a credential prompt.
- Select appropriate UAC behavior for user machines, admin machines, and support scenarios.
- Combine UAC with Endpoint PAM's application-based or task-based elevation mechanisms.
- Design tests, record exceptions, and collect evidence for auditing.

The scope of this lesson is UAC policy for Windows endpoints within the Endpoint PAM chapter. UAC does not replace a PAM system's vault, JIT/JEA, application control, session monitoring, or break-glass procedures.

## 1. Opening scenario: frequent prompts do not mean good control

An enterprise has 600 Windows laptops. Users all belong to the local Administrators group because they previously needed to install software themselves. UAC is enabled and frequently displays consent dialogs. When prompted, most users click "Yes" out of habit.

Security proposes increasing prompt frequency. Meanwhile, the Endpoint PAM team uncovers three more important problems:

1. Administrative privileges exist continuously even though users only need elevation for a few tasks per month.
2. Users are allowed to approve elevation for many programs outside the approved catalog.
3. Logs do not clearly link application, version, user, support ticket, and business justification.

UAC still helps: it separates routine working contexts from elevation contexts and highlights when a decision occurs. However, clicking "Yes" is not an organizational business approval.

The right approach is removing standing local admin, applying a consistent UAC policy, and providing a constrained elevation workflow through Endpoint PAM.

> The design question is not merely "does a prompt appear?", but "who may perform which privileged task, via what mechanism, and leaving what evidence?"

## 2. Foundation: access tokens and Admin Approval Mode

### 2.1 Access tokens define the process privilege context

When handling resource access, Windows uses the security context of a process or execution thread. An access token holds details such as identity, groups, and relevant privileges.

In standard UAC configurations with Admin Approval Mode, a member of the Administrators group can work with a filtered token instead of using full administrative privileges for every program. Upon successful elevation, the program launches with an appropriate administrative token.

This creates a distinction among:

- An account holding Administrators membership.
- A specific process currently running with elevated privileges.
- A standard user lacking pre-existing administrative privileges to self-consent.

Behavior of the built-in Administrator account and certain special configurations may differ and must be evaluated separately in policy.

### 2.2 Elevation is not changing the entire logon session

If an administrator opens a tool with "Run as administrator," other windows do not automatically become administrative windows. The newly elevated program and other processes maintain separate execution contexts.

However, an elevated program's impact scope can be large. If it spawns child processes, runs scripts, loads plugins, or invokes other tools, the execution chain may continue carrying high privileges depending on how processes are created and which tokens are used.

Thus, permitting a program to elevate is not just letting its UI open. Inspect the functions the program can perform after elevation.

### 2.3 Standard users and administrators face different prompt requirements

| Context | Source of admin privilege | Behavior to examine |
|---|---|---|
| Administrator using filtered token | That account's own admin privileges | May be prompted for consent or credentials per policy |
| Standard user | No standing admin privileges to self-consent | May be denied or required to supply admin account credentials |
| Task executed by Endpoint PAM broker | Organization-authorized agent or service mechanism | Must obey dedicated rules, task scope, and logging |
| Service or scheduled task running as privileged identity | Service or task configuration | Cannot assume an interactive UAC prompt will appear |

A task running as SYSTEM via a service does not become safe merely because UAC is enabled. That service must be protected and controlled under its own privilege model.

## 3. Consent prompt and credential prompt

### 3.1 Consent prompt: agreeing to use privileges already held

A consent prompt asks the user to confirm an elevation activity when context and policy allow. For administrators using a filtered token, this is usually deciding to exercise their own account's administrative privileges.

The dialog may display program name, publisher, and source details. Those details help recognize the request, but do not prove the activity was approved by the application owner or security team.

A validly signed program can still:

- Perform functions beyond the work need.
- Accept dangerous parameters.
- Load uncontrolled content.
- Contain vulnerabilities or be misused.

### 3.2 Credential prompt: requiring credentials of an administrative identity

A credential prompt requires providing appropriate credentials to run the program under an identity holding the necessary privileges. When a standard user enters credentials of another administrative account, the elevated process can run under that identity.

This directly impacts investigation:

- The interactive logged-on user may be Employee A.
- The identity running the elevated process may be Support Account B.
- The approver in Endpoint PAM may be Manager C.

These three roles must be distinguished in evidence. Storing only Admin Account B's name fails to answer who requested and why the task occurred.

A credential prompt is also not an excuse to hand out shared local admin passwords to users. If an organization needs this flow, credentials must be managed via PAM/vault with appropriate issuance, time limits, auditing, and rotation.

### 3.3 Secure desktop protects prompt interaction

Secure desktop isolates the elevation prompt interface from the ordinary interactive desktop. It helps limit the ability of ordinary programs on the same desktop to interfere with the prompt UI.

Secure desktop has limitations:

- It does not turn a dangerous elevation request into a safe one.
- It does not verify the business purpose of the task.
- It does not restore trust on an endpoint already compromised at high privilege.
- It does not completely eliminate users being tricked by fake UI outside the real flow.

Do not train users to draw conclusions solely from screen dimming. Users must start tasks from known sources, recognize expected prompts, and stop if unexpected prompts appear.

## 4. Which part of Endpoint PAM does UAC solve?

UAC supports several important controls:

- Maintaining routine work context with reduced privileges for administrators when properly configured.
- Placing a handling gate when a program requests elevation.
- Enforcing consistent elevation behavior per endpoint group.
- Helping users notice privilege context shifts.

The following requirements need additional mechanisms:

| PAM requirement | Why UAC alone is insufficient | Additional controls |
|---|---|---|
| Elevate only one business application | Consenting at prompt does not fully restrict app features | App rules, publisher/hash, path, and parameters |
| Privileges exist for only 15 minutes | Prompts are not privilege lifecycle managers | JIT and tested revocation mechanisms |
| Must have a valid ticket | UAC does not verify business tickets | Approval workflows and ticket linking |
| Do not expose admin passwords | Credential prompts still need credential solutions | Vault, broker, or passwordless elevation mechanisms |
| Clearly log requester and approver | Process identity alone does not reflect full workflow | Correlated logs from Endpoint PAM |
| Prevent unauthorized programs from running | UAC is not a comprehensive app allow policy | Application control and endpoint protection |

Do not treat UAC as a sufficient security boundary to isolate malware from administrative privileges of the same user who is already a local admin. Removing standing administrative privileges remains the foundational step.

## 5. UAC policy groups to evaluate

On machines managed via Group Policy, UAC settings typically live under Security Options of computer security policy. Corresponding settings may be managed via other endpoint management platforms. Display names and applicability must be cross-checked against the Windows version and management tool in use.

### 5.1 Run all administrators in Admin Approval Mode

This setting governs using UAC and Admin Approval Mode for administrators. Baselines should keep UAC active; do not disable the mechanism just to make one legacy application run.

Changing UAC's foundational state may require a reboot to take full effect. Deployment plans must state timing, reboot requirements, and post-change verification.

If an application works only with UAC disabled, investigate:

- Which system resources is the app writing to?
- Which features genuinely require high privileges?
- Can data paths, ACLs, or packaging be fixed?
- Can installation be separated from daily execution?

Turning off UAC machine-wide to work around one application bug widens the exception far beyond that application.

### 5.2 Behavior of the elevation prompt for administrators

This option group controls how administrators in Admin Approval Mode are handled upon elevation, such as prompting for consent, prompting for credentials, or elevating without prompting in certain configurations.

Evaluate both control strength and operability:

- Prompting for consent may fit administrators using separate admin accounts on controlled admin workstations.
- Prompting for credentials forces authentication at elevation time, though it does not by itself create per-task approval or comprehensive credential-theft protection.
- Elevating without prompting removes an important interactive step and is usually unsuitable for user endpoint baselines.

Some choices distinguish Windows programs from other programs. Do not infer that all elevations must look identical or that every OS-trusted program is safe across all execution chains.

### 5.3 Behavior of the elevation prompt for standard users

Two common approaches exist:

**Automatically deny elevation requests**

Suitable when standard users must submit requests via Endpoint PAM or a support portal. Ensure the alternative elevation flow actually works; blocking without a valid path disrupts users.

**Prompt for credentials**

Suitable for certain controlled support models. Support staff or PAM flows supply administrative identity per approved workflow.

Never distribute a shared admin password so users can handle all prompts themselves. That reintroduces standing administrative privileges in another form.

### 5.4 Switch to the secure desktop when prompting for elevation

Baselines usually should keep secure desktop for interactive prompts. When remote support tools cannot interact with this interface, check the tool's official support mode, operator roles, and session controls.

Do not disable secure desktop across all laptops as a default fix for screen-sharing issues. If an exception is needed, document endpoint scope, justification, compensating controls, and expiration date.

### 5.5 Admin Approval Mode for the Built-in Administrator account

The built-in Administrator account must be managed separately. Account status, Admin Approval Mode policy, and credential recovery mechanisms all affect emergency workflows.

Do not use this account for daily work merely to avoid prompts. In a break-glass model, establish:

- Account owner and usage conditions.
- Unique credentials per endpoint, securely managed.
- Retrieval and usage evidence.
- Post-use credential rotation when required by process.
- Post-incident verification of privilege and policy states.

### 5.6 Detect application installations and prompt for elevation

Installer detection can assist some legacy installers. Do not treat it as an approved software catalog.

Packaging, manifests, and deployment mechanisms affect elevation prompt behavior. A file showing no prompt does not mean it is harmless; a file showing a prompt does not mean it is an approved installer.

Prefer distributing software via controlled management channels with verified packages and content sources.

### 5.7 Digital signatures, UIAccess, and application compatibility

Policies regarding signature enforcement, UIAccess, or virtualization must be assessed in compatibility baselines:

- Requiring signatures can reduce some uncontrolled execution paths, but does not replace task-based allowlisting.
- UIAccess programs have special UI interaction capabilities; do not loosen policies or install locations just to bypass support procedures.
- File/registry virtualization aids certain legacy app behaviors; it is not real write permission to system resources and is not guaranteed for every application.

When changing these policies, pilot with representative applications. Do not bundle all UAC settings into a "high security toggle" and deploy without knowing the impact.

## 6. Choosing baselines by endpoint group

The table below is an illustrative design example for discussion, not a universal configuration for all organizations.

| Endpoint group | Account model | UAC direction | Valid elevation flow |
|---|---|---|---|
| Employee laptops | Standard user | UAC enabled; standard-user elevation per chosen baseline | Endpoint PAM for specific tasks or central software deployment |
| Developer machines | Standard user for daily work | UAC enabled; avoid standing admin solely for needing many tools | Rules for restricted tools/tasks, isolated dev environments |
| Dedicated admin workstations | Separate, controlled admin accounts | Admin Approval Mode and prompts per admin workstation baseline | Admin tasks tied to granted privileges, logged and target-scoped |
| Technical support machines | Separate support accounts | UAC and secure desktop tested with remote tools | Support workflows with tickets and operator RBAC |
| Kiosks or specialized endpoints | Restricted operational identities | Restrict interactive elevation | Controlled maintenance channel and emergency procedures |

### 6.1 Finalizing decisions before choosing config values

A baseline should answer at minimum:

1. Which groups still retain administrative privileges and why?
2. May standard users enter admin credentials, or must they go through a broker?
3. Which tasks are allowed without direct human approval each time?
4. Which tasks require a ticket, justification, and approval?
5. When endpoints are offline or the agent errors, what is the support mechanism?
6. Who is responsible for testing after Windows, agent, and application updates?
7. What data proves tasks occurred under policy?

If these questions remain unanswered, picking a registry value does not constitute a complete PAM policy.

### 6.2 Avoiding conflicts across management sources

An endpoint may receive configurations from domain Group Policy, local policy, MDM, or security tools. Do not assume simply that one source "always wins" in every case; precedence and applicability depend on exact settings and management mechanisms.

Designate a primary management source per setting, then verify:

- Is the endpoint in the right policy-receiving group?
- Did the intended config value become the effective configuration?
- Is any remediation tool flipping it back?
- Is a pending reboot or re-logon incomplete?
- Did an exception policy unintentionally target a broader group?

## 7. Combining UAC with task-based Endpoint PAM

### 7.1 Controlled elevation flow

~~~mermaid
flowchart TD
    A[Standard user needs privileged task] --> B[Endpoint PAM evaluates request]
    B --> C{Matches valid rule?}
    C -->|No| D[Deny or route for approval]
    C -->|Yes| E[Verify application, content, and scope]
    E --> F[Execute via designed elevation mechanism]
    F --> G[Record identity, task, and outcome]
    G --> H[Revoke privileges or end privileged session]
~~~

The diagram shows the logical flow. Not every Endpoint PAM product uses the same token mechanism or shows the same prompt. Test the real mechanism instead of assuming every agent elevation must display a standard UAC dialog.

If standard-user elevation is set to deny, a broker flow may still work when using a privileged service to execute tasks. This must be designed and tested behavior, not a deployment assumption.

### 7.2 Rules must cover what the program will run

For example, an enterprise permits elevating a VPN configuration tool:

- Binary released via management channel.
- Installation path protected from standard-user modification.
- Publisher or hash checked aligned with update lifecycle.
- Parameters permit only approved operations.
- Users cannot choose arbitrary scripts or plugins to run with high privileges.
- Rule has a clear owner and endpoint group scope.

Matching only the name `"vpn-config.exe"` is too weak. Users can place a different file of the same name in a folder they control. Even when the base binary is protected, configs, libraries, or scripts it loads can still be dangerous inputs.

### 7.3 Restricting elevation of interpreters and general tools

Permitting elevation of PowerShell, Command Prompt, or an interpreter with arbitrary parameters usually opens a privilege scope far larger than a specific business task.

If the need is changing a defined network setting, consider:

- A broker-provided action with validated parameters.
- A signed change package deployed via management channel.
- A restricted task interface instead of a full admin shell.
- A short, approved, logged privileged session when a shell is genuinely unavoidable.

Do not use the appearance of a UAC prompt as evidence that a broad administrative shell was adequately restricted.

### 7.4 JIT does not end merely by removing group membership

If an organization temporarily adds users to Administrators, handle active token lifecycles and running processes. Already-created tokens do not automatically change simply because configured group membership was removed.

Termination conditions must match actual mechanisms, such as killing privileged processes, forcing sign-out, or applying verified agent revocation.

"Removed from group" and "no longer able to continue using granted privileges" are two outcomes to verify separately.

## 8. Checking state with read-only operations

The following examples serve for observation on authorized test machines. They do not modify policies.

### 8.1 Observing current process context

~~~powershell
whoami /user
whoami /groups
whoami /priv
~~~

Run in both a normal window and a legitimately elevated window, then compare groups, group attributes, and privileges.

Do not conclude solely from whether `"Administrators"` appears in the output. The group can appear in a state that does not permit using it as an enabled granting group, such as `deny-only` in a filtered token.

Display names can differ by OS language. When building automated checks, use appropriate stable identifiers instead of matching only localized group names.

### 8.2 Reading relevant UAC values

~~~powershell
$uacPolicyPath = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System'

Get-ItemProperty -LiteralPath $uacPolicyPath |
    Select-Object EnableLUA,
                  ConsentPromptBehaviorAdmin,
                  ConsentPromptBehaviorUser,
                  PromptOnSecureDesktop,
                  FilterAdministratorToken
~~~

This is a local configuration snapshot, not sole proof of full runtime behavior.

Notes for interpretation:

- `EnableLUA` and `PromptOnSecureDesktop` are key values to inspect UAC and secure desktop status.
- Prompt behavior values must be mapped accurately to the environment's policy choices.
- A missing value in output does not automatically mean "disabled"; account for defaults and configuration sources.
- Changes may exist pending full effect due to reboot requirements.
- Endpoint PAM may enforce additional elevation policies outside these values.

Do not edit the registry directly as a "quick fix" on production machines if the organization manages those settings via policy.

### 8.3 Cross-checking policy sources

On Group Policy-managed endpoints, view the text report:

~~~powershell
gpresult /scope computer /r
~~~

Required privileges and visible details depend on execution context. This output helps identify applied computer policies, but does not replace checking individual settings and testing elevation behavior.

For MDM or other management tools, collect the corresponding effective configuration report. Do not rely solely on Group Policy reports to assert all endpoint management policies are right.

## 9. Ring-based deployment plan

### 9.1 Preparation

List tasks currently needing local admin and separate:

- Installing or updating software.
- Running daily applications.
- Changing system configuration.
- Remote support.
- Device or driver maintenance.
- Recovery when the agent or network connectivity fails.

Each task needs an owner and a handling plan. Do not assume "running the app" needs the same privileges as "installing the app."

### 9.2 Pilot

Pick a machine group with representative apps and conditions: general users, developers, remote workers, low-connectivity machines, and machines using support tools.

Make changes via the intended production management channel. Piloting via manual registry edits may miss scoping errors or policy conflicts.

### 9.3 Expansion

Expand only when mandatory cases have clear results:

- Routine work still runs at standard privileges.
- Approved tasks execute via the PAM flow.
- Out-of-scope tasks are blocked or properly routed for approval.
- Remote support works with secure desktop as designed.
- Emergency flow has been rehearsed.
- Logs suffice to reconstruct a request.

### 9.4 Controlled rollback

Rollback plans must specify baseline version, endpoint scope, operator, and expiration time. For changes needing reboots, have a way to verify endpoints completed rebooting.

Do not assume rollback means restoring local admin to everyone or disabling UAC. You can roll back a single rule, a deployment group, or a specific app compatibility change.

## 10. Minimum test matrix

| ID | Condition and action | Result to prove |
|---|---|---|
| UAC-01 | Standard user opens regular app | App runs normally without unnecessary high privileges |
| UAC-02 | Standard user requests elevation outside rules | Denied or routed into defined approval flow |
| UAC-03 | Approved app elevated via Endpoint PAM | Runs exact task with correlated logs |
| UAC-04 | File from untrusted source renamed to allowed app name | Not granted privilege solely from name collision |
| UAC-05 | Approved app launched from user-writable location | Not granted privilege if rule requires protected install path |
| UAC-06 | Out-of-scope parameters passed to elevated tool | Denied or restricted per design |
| UAC-07 | Valid admin requests interactive elevation | Prompt and secure desktop match baseline |
| UAC-08 | JIT window ends | No processes or sessions retain privileges past allowed duration |
| UAC-09 | Remote support encounters secure desktop prompt | Operator handles via approved flow with support evidence |
| UAC-10 | Offline endpoint or agent failure | Emergency flow follows policy; does not auto-allow all requests |
| UAC-11 | Application updates version | Rule stays scoped or denies cleanly without unintended expansion |
| UAC-12 | Check after reboot and policy sync | Effective config matches baseline without being overwritten |

Tests involving swapped files, parameters, and apps must use benign test data in an authorized environment. The goal is verifying rule boundaries, not deploying exploit code.

Each test case must record tester, endpoint, Windows version, agent version, policy version, timestamp, expected result, and actual result.

## 11. Logs and audit evidence

### 11.1 Data to correlate

For an Endpoint PAM-managed elevation, strive to correlate these fields:

| Information group | Example data |
|---|---|
| Requester | User, device, logon session |
| Approval | Approver, ticket, reason, timestamp, and duration |
| Execution target | App name, path, publisher, hash, or version |
| Decision | Rule ID, policy version, allow or deny |
| Privilege context | Process execution identity and elevation mechanism |
| Outcome | Start, end, errors, related processes when available |
| Revocation | Privilege expiry timestamp and task termination evidence |

Not every log source has all fields. Identify what data comes from the agent, Windows, ticketing system, or vault, and correlate with appropriate identifiers.

### 11.2 Windows logs need proper configuration

Process creation logs, when corresponding audit policies are enabled, aid observing execution identity and context. Certain details appear only when extra audit configurations are enabled.

Do not assume Windows by default logs a complete record for every UAC dialog including approver and ticket. Business approval flows need evidence from the request management or Endpoint PAM system.

Command lines can contain sensitive data. Do not pass passwords in arguments for audit convenience; apply appropriate access permissions, log protection, and retention policies.

### 11.3 Audit questions to answer

A good audit sample may ask to reconstruct:

> On laptop FIN-042, why was the network config tool elevated at 10:15, who requested it, which rule permitted it, which program actually ran, and when did the privileges end?

A screenshot of a UAC dialog cannot answer all those questions. Correlate effective configuration, PAM decisions, and execution results.

## 12. Handling common operational issues

### 12.1 "No prompt appeared, so is UAC disabled?"

Do not conclude that from a single missing prompt.

Possibilities include:

- The program did not request high privileges.
- The program was opened from an already-elevated process.
- A service or agent executed the task via its own mechanism.
- Prompt policy behavior differs from expectation.
- The program declined the operation or used another data location instead of elevating.

Inspect tokens, effective configuration, parent processes, and Endpoint PAM logs to determine the cause.

### 12.2 "Entered admin password yet the app still errors"

Elevation does not fix every error. Causes may include network resource permissions, app policies, application control, drivers, configs, or per-user data.

When running under another admin identity, the app may use a different profile, network credentials, and data folders. Do not troubleshoot by expanding privileges further before identifying which resource denied access.

### 12.3 "App only fails after removing local admin"

Pinpoint the exact failing operation and classify:

1. Can ACLs on a restricted data folder be fixed?
2. Can configuration move out of system areas?
3. Does part of it only need a one-time run at installation?
4. Can a restricted elevation task be created?
5. If an exception is still required, what is the smallest scope and duration?

Do not grant broad write permission to program or service folders just to make the app run. If an elevated component loads content from user-writable space, ACL edits can create privilege escalation paths.

### 12.4 "Remote support cannot click the prompt"

Check whether the tool supports secure desktop in an approved operational mode, whether the operator has the right permissions, and whether the support session uses the right channel.

If another support mechanism is needed, document the exception and retest. Avoid letting one tool limitation cause loosening UAC for every endpoint.

### 12.5 "Policy looks right in console yet machine behaves differently"

Verify right device, target group, last sync time, competing config sources, reboot state, and current session tokens.

Distinguish clearly:

- Value declared by the administrator.
- Local value currently observed.
- Actual behavior inside a specific session.

These three layers may be out of sync during troubleshooting.

## 13. Exceptions and break-glass

A UAC exception should have a minimum record:

- Specific app or task and reason baseline handling is not yet possible.
- Business owner and technical owner.
- Target endpoint group.
- Exact deviation from baseline.
- Actual risk and compensating controls.
- Expiration date and closure criteria.
- Test results and approver.

For example, a legacy equipment maintenance tool needs elevation on 12 specialized machines for 30 days. The plan can be a restricted rule for that tool, operator conditions, and maintenance windows, accompanied by monitoring. No need to generalize into standing admin privileges for the whole department.

Break-glass must be designed before agents or network connectivity fail. If local recovery credentials exist, manage them securely, define who may retrieve them, monitor usage, and handle credentials afterward. Offline endpoints also must generate or buffer evidence per chosen mechanism capabilities, syncing when connectivity recovers.

After the event, verify the endpoint returned to baseline, privileged processes terminated, and temporary exceptions were removed.

## 14. Complete example: elevating a VPN configuration tool

### 14.1 Business requirement

Employees occasionally need to modify VPN settings using a company-supplied template. Parts of the tool require system privileges, though users do not need an admin shell or arbitrary software installation rights.

### 14.2 Design

- Users work daily with standard accounts.
- UAC operates per employee laptop baseline.
- Out-of-band elevation requests follow standard-user policy.
- Endpoint PAM allows only the managed VPN tool in a protected path.
- Rule verifies file identity and permits only approved parameter sets.
- Config templates distribute via trusted channels; users do not pick arbitrary scripts.
- Logs correlate user, endpoint, rule, tool version, and outcome.
- Task ends after applying config; leaves no general-purpose admin window open.

If the agent uses a broker to execute, confirm how the broker interacts with the UAC baseline on that exact machine group. Do not rely on assuming "once a rule exists, all UAC configs are compatible."

### 14.3 Validation

Test both valid flow and variants:

1. Tool from right source, right version, valid parameters: allowed.
2. Same-named tool in Downloads: denied.
3. Valid tool but parameter requests running another program: denied.
4. User outside permitted group: denied or requires approval.
5. Offline machine: follows designed offline policy, does not auto-allow all tasks.
6. Agent error: routes to support or controlled break-glass.
7. Post-task: no unexpected privileged processes remain.

### 14.4 Completion evidence

The deployment dossier includes the UAC baseline, Endpoint PAM rules, test case results, sample execution logs, and support instructions. Prompt count is not the primary success metric; the criterion is valid tasks running within defined privilege boundaries.

## 15. Lab exercise

On an authorized test machine, build a UAC plan for two groups: standard employees and support technicians.

### Part A — Analysis

Document account model, tasks requiring high privileges, credential flows, and remote support tools. Choose standard-user elevation behavior and explain why it suits the Endpoint PAM flow.

### Part B — Observation

Use the read-only commands from the lesson to compare a standard process context with a legitimately elevated process. Record UAC configuration and policy management sources. Do not modify configurations outside assigned scope.

### Part C — Rule design

Pick a hypothetical business tool and describe:

- Trusted file or publisher.
- Install location and write permissions.
- Permitted parameters.
- Target users and endpoints.
- Approval conditions or expiration.
- Required log fields.
- Offline behavior and privilege revocation method.

### Part D — Testing and handover

Select at least six cases from the test matrix covering allowed flow, denied flow, remote support, and privilege revocation.

The output is a baseline document with selection rationale, a rule describing scope, test outcomes, and sample evidence reconstructing the task. Do not use a screenshot of a prompt as the sole output.

## 16. Self-check

**1. Users seeing a consent prompt daily means the organization manages privileges well, right?**

No. Evaluate standing privileges, elevated program scope, approvals, privilege lifecycle, and evidence. Prompt frequency does not fully reflect those factors.

**2. Can a standard user self-consent to use admin privileges like an Administrators member?**

No. They lack standing admin privileges. Flows may ask for an admin identity's credentials, deny, or use an organization-authorized broker mechanism.

**3. Does secure desktop prove the application requesting elevation is safe?**

No. It partially protects prompt interaction. Application trustworthiness, loaded content, and task purpose still need separate controls.

**4. Does removing a user from Administrators after 15 minutes guarantee all privileges are revoked?**

Not yet. Check previously created tokens, processes, and sessions. Revocation mechanisms must be designed and tested.

**5. Should a validly signed application be elevated with any parameters?**

No. Signatures help verify origin or integrity per corresponding mechanisms, but do not restrict all features and inputs of the app.

**6. Why is the account running the process insufficient to identify the requester?**

Because the process can run under a support account or broker identity different from the logged-on person. Correlate user, ticket, approver, and rule.

**7. When an app only works after disabling UAC, what is the next step?**

Analyze the task and resources needing privileges, check possibilities for fixing or packaging the app, then design restricted elevation. Do not treat turning off UAC machine-wide as the default conclusion.

## 17. Key takeaways

UAC policy is one part of elevation control on Windows endpoints. Its effectiveness depends on account models, prompt behavior, secure desktop, and coordination with endpoint management tools.

In Endpoint PAM, prioritize standard privileges for daily work, task-exact elevation, credential protection, and verified revocation. An operable baseline requires support workflows, time-bound exceptions, realistic testing, and sufficient evidence to explain each use of administrative privilege.
