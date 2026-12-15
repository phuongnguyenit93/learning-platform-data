# Application elevation in Endpoint PAM

## 1. The problem: tasks require high privileges, users do not need standing admin

A support engineer needs to install an update for measurement software on a workstation. Their daily work account is a standard user account. The updater must write to a protected installation directory and modify a local service, so the task cannot run under current privileges.

If the engineer is added to the local administrators group, the organization grants broader privileges than required: turning updating a single application into the ability to change many components of the machine. If an administrative password is shared for the user to enter manually, the organization then has to solve credential exposure, password rotation, and accountability.

**Application elevation** is a mechanism that allows an identified application or a specific execution to run with higher privileges than normal, under controlled policy. In Endpoint PAM, the goal is to grant enough privileges for an authorized task, for an appropriate duration and scope, while keeping the daily work account at standard privileges.

A key point to remember: the operating system grants privileges to a process; it does not understand the business intent of the person clicking the button. A policy stating "allow this application to run elevated" is only safe when the organization knows what the application can do, what inputs it accepts, and what processes it spawns.

After this lesson, learners can:

- Distinguish application-based elevation from standing administrative privileges or merely displaying a confirmation prompt.
- Identify an application using multiple trust attributes rather than relying only on name or path.
- Design policies for applications, parameters, launch sources, and child processes.
- Address bypass vectors such as scripts, plugins, DLLs, configuration files, and updaters.
- Build workflows for requesting, approving, executing, logging, and revoking elevated privileges.

## 2. Where does application elevation fit in PAM?

PAM manages special privileges for sensitive accounts, services, and infrastructure. Endpoint PAM applies that mindset to workstations or endpoint servers: reducing standing administrative privileges, controlling operations requiring privilege, and recording sufficient evidence for investigation.

Application elevation is a tool for implementing least privilege, but it does not create least privilege by itself. If a policy allows elevating any command interpreter, the effective scope can approach full administrative privileges.

| Mechanism | Subject granted extra privileges | Control questions to ask |
|---|---|---|
| Local administrators group membership | Account and sessions/processes using those privileges | Why does this person need privileges so broad and long-lived? |
| JIT for local admin role | Account or session for a period of time | Within the JIT window, what other tasks can be performed? |
| Application elevation | A process or execution tree under policy | Which binary, which inputs, and which child processes are allowed? |
| Broker executing narrow tasks | Privileged component performing a defined operation | Who may request it, on which resources, and with which parameters? |
| Credential vault | Secret used to authenticate or run tasks | How is the credential supplied, used, and rotated? |

Mechanisms can be combined. For instance, the system only allows support engineers to request elevation for the updater during their shift; a broker executes it without revealing the admin password to the engineer; every execution is linked to a support ticket.

However, not every solution includes a broker, credential-less execution mode, parameter restrictions, or child-process control. When designing, distinguish **control requirements** from **actual capabilities of the product and operating system**.

## 3. Privilege model: identity, process, and resource

An elevation decision has at least three distinct entities to separate:

1. **Requester**: the logged-on user, enterprise identity, business group, and authentication state.
2. **Execution identity/context**: the account, token, or privilege set the process actually uses.
3. **Process and target resource**: the program executed, the action requested, and the resource modified.

The requester and the execution identity may differ. A process spawned by a management service does not necessarily run under the identity of the person sitting in front of the screen. Therefore, logs recording only the execution account are insufficient for accountability.

On Windows, a UAC dialog is not equivalent to an Endpoint PAM policy system. Depending on account type and configuration, the experience may be an elevation consent prompt or a credential prompt. A user accepting a dialog does not by itself prove the application, parameters, and purpose were approved by the organization.

Similarly, "running with local administrative privileges" does not automatically grant all permissions on databases, cloud services, or network resources. Remote access also depends on execution identity, available credentials, authentication mechanisms, and target resource policies. Even so, high local privileges can increase access to data or secrets on the endpoint; it must not be viewed as a risk confined to a single application window.

### 3.1. Application elevation is not a sandbox

If a text editor runs with high privileges and allows opening, editing, and saving arbitrary files, the user can affect many protected files. Having only a few buttons in the UI does not reduce the process's privileges.

If an application allows loading plugins or invoking external programs, the loaded code or invoked program may use the privileged context depending on how processes and execution are created. Actual behavior must be tested rather than inferred from the UI.

Thus, effective privilege scope is determined by the combination:

> Process privileges + callable functions + controllable inputs + dependent code + child-process creation behavior.

The harder it is for an organization to narrow this combination, the more it should consider a single-task broker, managed deployment packages, or a different support workflow.

## 4. Request and execution flow

A reference flow for updating an internal application:

```mermaid
sequenceDiagram
    actor User as Support engineer
    participant Agent as Endpoint PAM Agent
    participant Policy as Policy decision engine
    participant Approver as Approver
    participant Broker as Privileged execution component
    participant Audit as Evidence store
    User->>Agent: Request to run updater and provide reason
    Agent->>Policy: Identity, device, application, parameters, context
    Policy->>Policy: Evaluate policy and conditions
    alt Approval required
        Policy->>Approver: Request bound to specific application and task
        Approver-->>Policy: Time-bound approval or denial
    end
    alt Allowed
        Policy-->>Agent: Decision and allowed scope
        Agent->>Broker: Execution request bound to decision
        Broker->>Broker: Re-verify target before running
        Broker->>Audit: Record execution start evidence
        Broker-->>User: Run task in allowed context
        Broker->>Audit: Outcome and observed changes
    else Denied
        Policy-->>Agent: Deny with reason code
        Agent-->>User: Notification and guidance
        Agent->>Audit: Record denial event
    end
```

This is a functional model, not a mandatory deployment diagram for a specific product. The decision engine and broker may be organized differently, but the following principles should be maintained:

- The request must be bound to the object that will run, not just a display name string.
- Approval must be tied to a specific scope; one valid support ticket does not authorize every application.
- Re-verification at execution time is required to reduce the risk of file substitution after evaluation.
- Recording an allow decision does not prove the process ran or the task succeeded.

## 5. Identifying applications: file name is only the starting point

Suppose an organization wants to allow `DeviceUpdater.exe`. A policy matching only this name could allow a completely different file that was renamed. A policy matching only path could also have issues if users can write to that directory.

### 5.1. Attributes that usually need consideration

| Attribute | Control value | Limitations to remember |
|---|---|---|
| Content hash | Binds to a specific file version | Legitimate file changes also change the hash; requires an update workflow |
| Signature and publisher | Verifies origin and integrity under signing mechanism | Signed code can still have dangerous features or vulnerabilities |
| Product/binary name/version | Narrows rule scope within a publisher | Metadata alone is insufficient to prove trustworthiness |
| Normalized path | Identifies expected deployment location | Must consider write permissions, links, and path resolution |
| Installer package source | Links to a managed distribution channel | Source labels in requests do not replace actual package verification |
| Parameters and target resources | Limits actions the application may perform | Must understand how the application parses and interprets inputs |
| Parent process and launch chain | Adds execution context | Parent process name is not sole proof to allow |

No single attribute is the answer for every case. A small tool that rarely changes may fit a hash rule. A frequently updated product may need a rule combining publisher, product, tested versions, and a protected path.

Avoid using "any file signed by Vendor A." The same vendor may release interpreters, administrative tools, and utilities allowing arbitrary code execution. Bind to the exact application and exact behavior.

### 5.2. Write permissions and the executable supply chain

Checking the directory containing the binary is not enough if the application loads DLLs, scripts, plugins, configuration files, or update packages from locations users can modify. A protected executable can still load less trusted content into the same privileged process.

When assessing an application, answer:

- Who can modify the binary, parent directories, and targets pointed to by paths?
- Where does the application search for libraries, plugins, and configurations?
- Can the user control the working directory or environment variables affecting code lookup?
- At which step are update packages verified for integrity and origin?
- Is there a feature to select an arbitrary script, package, or program to run?

If the answers show that a user can introduce arbitrary code into the privileged process, the elevation rule must be redesigned. Simply adding an approval step does not resolve that trust boundary.

## 6. Parameters, input files, and post-check modification risks

### 6.1. Same binary, different actions

An installer may support both "update managed package" and "run action from user-supplied package." If the rule only identifies the binary, both actions can be elevated.

Therefore, policy should describe allowed actions with clear structure. For example: only allow updating product `DeviceTool`, from an approved package in a protected deployment repository, without accepting arbitrary package paths from the downloads folder.

Avoid treating command-line string matching as sufficient in all situations. Quotes, whitespace, path normalization, repeated parameters, response files, and precedence rules can cause the application to interpret inputs differently from the policy filter. Controls must match the semantics of the target program.

If a PAM product only has limited parameter filtering, do not assume it performs full parsing. Fixed deployment packages or a broker accepting typed parameters may be needed.

### 6.2. Binding approval to the actual object

For example, a user requests elevation for `C:\Deploy\DeviceUpdater.exe`, the system checks the hash, and waits for manager approval. While waiting, the file is replaced. If the execution component simply re-opens the path and runs without verifying the object, the initial decision no longer binds to the code being run.

This is the **time-of-check/time-of-use** problem: an object can change between check time and use time. Re-checking the hash before running reduces risk, though by itself it does not guarantee eliminating all race conditions. Protection mechanisms must fit the OS and product: protecting write permissions, managing file/package lifecycle, verifying close to execution time, and using reliable object-binding methods when supported.

Apply the same thinking to installer packages, scripts, and input files that can alter behavior. Do not protect only the path string in the request form.

## 7. Child processes, shells, and extensions

Elevating one application can expand into elevating an entire execution chain if the application spawns child processes in the privileged context. However, do not assume every child process inherits the same privileges or that the PAM product will automatically block them. Test each launch mechanism and the solution's control capabilities.

### 7.1. Applications requiring careful evaluation

- Shells and interpreters capable of executing arbitrary commands or scripts.
- Editors supporting task runners, integrated terminals, or plugins.
- File managers with functionality to open external programs.
- Installers allowing custom actions from user-selected packages.
- Development tools taking source code, build scripts, or configurations from untrusted projects.
- Administrative tools with functionality to load extensions or invoke system utilities.

These tools are not necessarily prohibited in all environments, but their privilege scope is often broader than the initial task name. A legitimate need must be translated into a rule with clear execution boundaries and appropriate evidence.

### 7.2. Controlling the process tree

A policy may require the application to only spawn a specific helper from a protected location. If the helper needs its own privileges, clarify which rule permits it. If the product cannot restrict the process tree to the required level, treat that as a design gap.

Preventing launch of a known shell is also insufficient to restrict all dangerous behavior. An application can modify files itself, load code in-process, or use another execution path. Child-process policy must go hand in hand with assessing features, inputs, and dependencies.

On machines with multiple logon sessions, check which session the application displays its UI in and who can interact with it. Do not allow Person A's decision to unintentionally create a privileged window controllable by Person B.

## 8. Task-based policy design

A good rule starts from a business need: "device support engineers update approved measurement software on lab workstations." Only then is the need translated into technical conditions.

### 8.1. Dimensions to define

| Policy dimension | Requirement example |
|---|---|
| Requester | Active member of the device support group |
| Endpoint | Machine in lab group meeting defined management conditions |
| Application | Approved binary and update package, tightly identified |
| Action | Update exact product; reject arbitrary code or packages |
| Context | Associated work ticket, within permitted time window |
| Approval | Automatic for low-risk scenarios, manual approval for defined exceptions |
| Validity scope | Single run or finite count, explicit expiration |
| Evidence | Decision, execution, identity, rule version, and outcome |
| Termination | Handling expiration, running processes, and residual changes |

MFA or re-authentication can be a condition for sensitive requests. It strengthens confidence in the requester, but it does not prove the binary and inputs are safe.

### 8.2. Policy specification example

The block below is **pseudocode describing requirements**, not syntax for a PAM product, and cannot be used directly for deployment:

```yaml
policy_id: lab-device-updater
policy_revision: 7
requester:
  group: endpoint-device-support
device:
  managed_group: lab-workstations
application:
  identity: approved-device-updater-release
  executable_location: protected-deployment-location
  package_source: approved-internal-repository
operation:
  allowed_action: update-approved-device-tool
  arbitrary_package_path: denied
  arbitrary_script: denied
execution:
  privilege_profile: minimum-profile-supported-for-operation
  child_processes: reviewed-helper-set-only
approval:
  binding: requester-device-executable-package-operation
  maximum_launches: 1
  validity_minutes: 15
evidence:
  record_policy_decision: true
  record_execution_start_and_end: true
  protect_sensitive_arguments: true
```

The `validity_minutes: 15` value only illustrates the allowed launch window. Expiration does not mean a running process will be terminated or an installed service removed. Three separate lifecycles must be defined:

1. **Decision lifecycle**: how many times and until when can the decision be used to start?
2. **Process lifecycle**: how long may the process run; if overdue, does it alert, gracefully stop, or handle otherwise?
3. **Change lifecycle**: how long do created files, services, scheduled tasks, and configurations persist, who owns them, and how are they managed afterward?

Do not label a grant "JIT" and assume all three lifecycles are resolved.

## 9. Two design scenarios

### 9.1. Application updates that can be standardized

**Requirement:** support team needs to update device software without using interactive administrative tools.

**Approach:** package the update from an approved source; deploy the package into a protected location; rule permits only the exact update task; inspect helpers, configuration sources, and related services; link each run to a work ticket.

**Required evidence:** package identifier, before/after versions if the tool collects them, requester, endpoint, timestamp, policy revision, executing process, and post-update verification result.

An exit code of zero is one signal, not complete proof that the machine is in the desired state. Checking application version or service status may be required. If the system requires a reboot, task status must reflect that rather than reporting completion prematurely.

If the organization has a suitable package deployment management tool, it can be used to handle updates without users directly requesting elevation. Application elevation is not the default choice for every installation request.

### 9.2. Development tools with arbitrary input

**Requirement:** developers want to run the entire development environment with high privileges so a project can modify system configuration.

**Assessment:** a development environment can run build scripts, extensions, and terminals. Project contents are code-executable input. Elevating the entire environment can grant broad privileges to any code brought in by the project or extensions.

**Task redesign:** extract the privileged operation into a narrow action, such as updating a defined configuration via a broker that validates values and target resources; keep compiling and running project code at standard privileges. For operations that cannot be narrowed, a separately managed test environment and time-bound exception workflow may be needed.

The decision point is not the requester's job title, but execution scope. A trusted tool in the hands of a legitimate user can still run uncontrolled input.

## 10. Approval modes and exceptions

Requests can be organized into three flows:

- **Standardized tasks:** rules pre-approved by application owners and endpoint team; eligible users execute within a defined scope.
- **Tasks requiring review:** approvers receive enough technical information to assess binary, inputs, and impact; approval is granted for a specific scope and duration.
- **Denied tasks:** provide a support contact path and reason code; do not turn entering a reason into self-approval.

A meaningful approval needs to show approvers what they are accepting. Displaying only "user needs admin to work" produces decisions that are hard to audit. The form should clearly show the application, task, device, package source, and privilege scope in an understandable way.

Exceptions must have an owner, reason, expiration, closure criteria, and review schedule. Do not turn a temporary hash rule into a broad publisher rule simply because an update makes the old hash no longer match.

If the platform allows multiple rules to match simultaneously, understand rule precedence and conflict handling. A narrow rule is meaningless when another rule permits all applications for the same user group. This behavior must be tested on the actual product.

## 11. Connectivity loss, expiration, and revocation

### 11.1. Endpoint cannot reach the controller

The design must explicitly define which tasks may use locally cached policy and which require online approval. If offline mode is allowed, bind duration, scope, and decision integrity according to product capabilities.

Do not interpret "machine offline" as "give user temporary admin privileges." A new unapproved request must follow the rules defined for offline state, along with a support path when the user is blocked.

Privileges revoked on the central system may not immediately reach an offline endpoint. This is an operational limitation to document in the design, not an assumed instant synchronization state.

### 11.2. Multi-level revocation

| Action | Direct effect | What is not automatically guaranteed |
|---|---|---|
| Disable rule | Prevents new allow decisions once change takes effect | Does not automatically stop all running processes |
| Cancel unused approval | Prevents launches bound to that approval | Does not undo already-executed tasks |
| Terminate process | Stops ongoing execution if operation succeeds | Does not automatically remove persistence or restore data |
| Roll back changes | Restores identified changes | Does not guarantee safely reverting all impacts |
| Rotate credentials | Replaces secrets already used or suspected compromised | Does not replace investigating actions that already occurred |

When an elevated application is suspected of compromise, coordinate Endpoint PAM with endpoint monitoring tools and incident response procedures. Decisions to isolate, terminate processes, or recover must weigh business impact and available evidence.

## 12. Audit: linking the requester to the actual task

A useful evidence chain must answer: who requested, which policy permitted, which application actually ran, which privileges were used, and what outcome was observed.

Commonly needed fields include:

- Request ID and decision ID to correlate request, approval, and execution.
- Requester identity, approver identity (if any), and execution identity.
- Endpoint identifier and related logon session.
- Verified application attributes: hash, signature information, or version per deployment mechanism.
- Permitted task, policy revision, and allow/deny reason.
- Request, decision, start, end, and system ingestion timestamps.
- Process identifier and parent/child relationship when collected; do not use a single PID as a long-term key because PIDs can be reused.
- Task outcome, errors, and post-execution verification status.

The event example below illustrates structure, not a mandatory schema for a platform:

```json
{
  "event_type": "elevation_execution_finished",
  "request_id": "REQ-LAB-0427",
  "decision_id": "DEC-LAB-0427-1",
  "execution_id": "EXEC-LAB-0427-1",
  "requester_id": "user-support-17",
  "execution_identity": "managed-privileged-context",
  "device_id": "lab-ws-031",
  "policy_id": "lab-device-updater",
  "policy_revision": 7,
  "artifact_id": "approved-device-updater-release",
  "operation": "update-approved-device-tool",
  "result": "completed_pending_restart",
  "sensitive_arguments_recorded": false
}
```

Do not log passwords, access tokens, or full environment variables in audit logs. Command lines, paths, and user-entered reasons can also contain sensitive data. Select sufficient data for investigation, with masking rules and access controls on evidence.

If events cannot be transmitted immediately, a protected local buffer and forwarding mechanism may be needed per system capabilities. Distinguish event occurrence time from ingestion time, and monitor telemetry gaps. Do not assume local logs are immune to all tampering merely because the agent runs with high privileges.

Session recording, if available, can add context. It does not replace evidence about the binary, policy, and execution context; nor is it a default capability of every Application elevation solution.

## 13. Deployment and testing in a lab environment

Do not start by removing administrative privileges from all users and waiting for tickets to arrive. First understand tasks currently relying on high privileges and classify them into: fixable resource permissions, centrally deployable, narrowly elevatable, or requiring exceptions.

### 13.1. Practice plan

Use a test VM with snapshots, a standard account, and a test application containing no real data. The goal is to test rule boundaries, not experiment on production machines.

1. Identify a specific task needing privilege and record observable success criteria.
2. List binaries, packages, configurations, libraries, helpers, and resources the task uses.
3. Create a narrow policy using the actual features of the solution in use.
4. Run the allowed scenario and confirm the daily account remains a standard account.
5. Test input variants and launch sources that could exceed scope.
6. Verify logs correlate request, decision, execution, and outcome.
7. Revoke the rule, check new runs, and observe handling of existing processes/changes.
8. Document unmet product limitations and mitigation decisions before expanding rollout.

### 13.2. Scenario matrix

| Lab scenario | Design expectation |
|---|---|
| Eligible user and device, exact application and package | Runs exact task, generates complete evidence |
| Different file renamed to allowed application name | Not granted privilege based on filename alone |
| Correct binary but unapproved input package | Denied or routed through defined review workflow |
| Run from user-modifiable location | Not trusted simply because the path looks familiar |
| Object swapped after approval | Binding/verification mechanism prevents another object from using the old decision |
| Application invokes out-of-scope helper | Behavior is blocked or identified as a gap to address |
| Reuse a single-use decision | Does not allow extra out-of-scope executions |
| Approval expires before launch | Prevents starting task with expired decision |
| Rule disabled while process is running | Behavior matches published lifecycle design |
| Connectivity lost or unable to ship logs | Follows offline policy and evidence buffering/forwarding mechanism |

Do not treat one blocked scenario as proof that all other execution paths are also blocked. Testing must start from the application's features and inputs, while explicitly recording observed scope.

## 14. Post-deployment operations

Application elevation needs to be maintained as a security policy set with owners, not an immutable allowlist.

When an application is updated, re-evaluate binary identity, package sources, helpers, and new behaviors. A change from a simple updater to a script runner can alter the entire risk scope even though the product name stays the same.

Operations teams should track signals tied to concrete actions:

| Metric/signal | How to use |
|---|---|
| Accounts retaining standing admin privileges | Track background privilege-reduction goal alongside owned exceptions |
| Elevation count by application and user group | Detect spikes in demand or rules used unexpectedly |
| Denial rate and reasons | Distinguish effective protection from workflow disruption |
| Broad rules or expired exceptions | Prioritize narrowing and cleaning up leftover privileges |
| Runs with a complete evidence chain | Detect audit gaps and sync failures |
| Response time for valid requests | Evaluate business supportability of the workflow |
| Actual rule version on endpoints | Detect devices missing updates or holding legacy policies |

A high allow rate does not automatically prove the system is good; rules may be too broad. A high denial rate also does not automatically prove the system is secure; users may be forced to find workarounds. Read metrics alongside business needs and execution evidence.

Minimum separation of duties: application owners confirm valid behavior; the endpoint team deploys and observes; the security team reviews privilege boundaries; business managers confirm need; audit has appropriate read access to evidence. Do not let requesters create and self-approve sensitive exceptions when the control model requires separation of duties.

## 15. Common design mistakes

### Checking only whether an application is signed

A signature is one part of trusted identification, not permission for all features. Narrow by product, version, location, inputs, and task; evaluate extensibility features as well.

### Allowing everything in a directory

If users can write to the directory or a location the application uses to load code, the rule can become a path to run arbitrary code in a privileged context. Assess write permissions across the entire dependency chain.

### Approving a shell to handle all support requests

An elevated shell can perform many actions beyond the approved task. Break repetitive operations into narrow tasks; if a broad administrative session is needed, manage it at that scope with the corresponding workflow.

### Treating user-entered justification as approval

Justification serves accountability, not technical correctness. Decisions must also rely on identity, device, application, inputs, and policy conditions.

### Equating expiration with rollback

Approval expiration may only block subsequent launches. Services, files, and configurations already created may still persist. Manage decision, process, and change lifecycles separately.

### Using an overly powerful service account for the broker

Do not assume every task needs the highest-privileged identity. Choose an execution mechanism and privilege level suited to the requirement and platform capabilities; protect broker IPC/API, authenticate callers, and validate inputs. A broker accepting arbitrary program paths to run privileged is a very weak control boundary.

### Logging only the allow decision

A decision may never be used, a task may fail, or it may produce lasting changes. Correlate decision events with executions and observed outcomes.

## 16. Self-check questions

**1. Why can't you conclude a rule is safe simply because the binary has a valid signature?**

Because a signature does not restrict an application's functionality. A binary may accept scripts, plugins, installer packages, or parameters enabling broad actions. Behavior and the input/dependency chain must be checked in the privileged context.

**2. Does an approval permitting launch within 15 minutes guarantee the task stops after 15 minutes?**

No. Launch window, process lifetime, and change persistence are three separate issues. Policy must define each one and verify the product's enforcement capabilities.

**3. A standard user can replace the binary at an approved path. Which part of the design is flawed?**

The path is being used as a trusted identifier while the object there can be altered. Protect write permissions, verify content, and bind the decision to the object actually executed, including the gap between check and execution.

**4. Why do logs need both the requester and the execution identity?**

Because a broker or service may run the task under a different identity. Recording only the privileged account is insufficient to know who requested it and which mechanism permitted that action.

**5. When an application needs high privileges only to edit a fixed configuration, which design direction should be considered?**

Extract the configuration edit into a narrow task with validated resources and inputs. This approach can reduce the need to elevate an entire general-purpose application, though broker boundaries and execution privileges must still be evaluated.

Application elevation achieves its goal when a specific business need is translated into execution privilege with clear boundaries, evidence, and termination. The benchmark is that users complete the exact required task while their daily account retains standard privileges, and the organization can explain every use of elevated privilege.
