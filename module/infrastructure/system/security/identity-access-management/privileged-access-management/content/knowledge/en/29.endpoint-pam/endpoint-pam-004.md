# Endpoint elevation policy

## 1. Purpose and scope

An **endpoint elevation policy** is a set of rules determining whether a user may run an operation or application with elevated privileges on an endpoint, under what conditions, and what evidence must be retained. Endpoints can be workstations, laptops, or servers brought into the corresponding management scope; this lesson focuses on interactive operations on workstations.

In Privileged Access Management (PAM), the goal is not to move users into the administrators group long-term. The goal is to allow **the right task requiring privileges, on the right device, for the right duration**, while limiting the ability to use those privileges for other tasks.

For example, an employee needs to install an approved version of design software. The business need is completing the installation, not having an administrative terminal to run arbitrary commands. An appropriate policy can let the software management service execute the verified installer package instead of granting full administrative privileges to the employee's logon session.

After this lesson, you can:

- Distinguish account-level privilege grants from process or task elevation.
- Build rules based on user, device, application, operation, and context.
- Identify weak trust conditions such as user-controlled paths.
- Design approvals, expirations, revocation, and evidence retention.
- Test policies before rollout and handle disconnected endpoint scenarios.

Product names, configuration syntax, and control capabilities depend on the platform. Configurations in this lesson are illustrative models, not schemas directly importable into a PAM product.

## 2. Which elevation is being granted?

### 2.1. Account, process, and task are three different scopes

| Scope | What is changed? | Risk to control |
|---|---|---|
| Account or group | User is added to an admin role or group | Privileges can be used across many applications while granted; removing the group does not necessarily revoke privileges from existing tokens or sessions |
| Process | A process is launched with a higher identity or privilege level | The process can open a shell, spawn child processes, or load modifiable components |
| Specific task | A service with privileges executes a restricted operation on the user's behalf | Task interface must validate inputs and avoid becoming an arbitrary command execution mechanism |

A solution may support multiple scopes. Clarify what it actually controls instead of calling every mechanism "application-based elevation."

On Windows, process privileges tie to access tokens and OS protection mechanisms. On Unix systems, execution identities, groups, and mechanisms like `sudo` play relevant roles. The two environments implement differently; rules cannot be copied verbatim between them just by changing account names.

### 2.2. Request duration does not equal execution privilege duration

Suppose a request is approved for 15 minutes. Answer separately:

1. Within those 15 minutes, how many times may the user launch?
2. Once 15 minutes expire, does it only block new launches or also terminate running processes?
3. What happens to spawned child processes?
4. Do changes made by the application need to be undone?

A process already running with high privileges typically does not lose privileges merely because the approval record expired. Process termination, process-tree management, or mid-run privilege changes depend on the solution and application. Policy must document verified behavior.

Similarly, revoking privileges does not automatically restore modified files, created accounts, or altered system configurations.

## 3. Decision model

An elevation request can be described by five components:

> Who requests + on which device + running which component + performing what operation + in what context?

### 3.1. Requesting subject

Policy can use user identity, job group, authentication state, and elevation request eligibility. A group like "engineering staff" is only an input for policy evaluation, not a sufficient reason to allow all applications.

Distinguish:

- The requester performing the work.
- The approving person or system.
- The privileged identity used by the executing process.
- The business owner of the rule.

If a request carries high risk, the requester should not self-approve their own exception. Do not hand privileged account passwords to users merely to complete an elevation flow.

### 3.2. Device and management state

A rule may apply only to devices in a specified group, with a healthy agent, active policy, and required protection conditions met.

Conditions must be verifiable. "Secure machine" is too vague; "device in Engineering-Laptops group, agent authenticated successfully, and status data fresher than the defined threshold" is testable.

Do not make user-submitted signals the sole evidence. Device tags or protection states must come from trusted sources and have rules for missing or stale data.

### 3.3. Execution target

The target is not just a filename. It may include:

- Approved software package or task identifier.
- Digital signature and trust chain properly verified.
- Hash of a specific version.
- Version, product attributes, or controlled distribution source.
- Installation location and write permissions on related files, directories, and configs.
- Installers, updaters, plugins, libraries, and scripts the program will use.

A validly signed file can still contain vulnerabilities or provide overly broad functionality. A signature proves a relationship regarding publisher and integrity under the verification mechanism, not that the program is safe for all elevation cases.

### 3.4. Operation and context

Operations can be installing an approved package, restarting a designated service, or editing a restricted configuration. Additional context includes timing, ticket, reason, risk level, usage count, and re-authentication requirements.

A ticket is evidence of work association, not a technical control mechanism. A user attaching a valid ticket while requesting to run an arbitrary shell is still a broad request.

### 3.5. Decision outcomes

A clear decision model can return:

- **Allow constrained:** permitted within defined scope and conditions.
- **Require approval:** requires approval from an authorized person or system.
- **Deny:** rejects the request.
- **Unable to evaluate:** missing data or unable to verify; apply defined fallback behavior, never default to allow.

All outcomes need reason codes. User notifications can be brief, while audit events must be sufficient to explain which rule and policy version produced the decision.

## 4. Building a sufficiently tight rule

A useful rule needs to answer the following questions:

| Component | Example description |
|---|---|
| Purpose | Let design group install an approved application package |
| Owner | Endpoint management team technically accountable; design department confirms need |
| Subject | Members of Design-StandardUsers group |
| Device scope | Corporate laptops in Design-Managed group |
| Target | Installer package by release ID and verified manifest |
| Operation | Install package via software management service task |
| Constraints | Reject arbitrary scripts, download URLs, or input paths |
| Approval | Automatic if matching catalog; exceptions require separate approval |
| Duration | Single launch permission within a defined short window |
| Termination | Installation process and result tracked; overdue behavior explicitly documented |
| Evidence | Requester, device, manifest, policy version, execution outcome |
| Review | Has review date, revocation criteria, and accountable owner |

Not every product has configuration fields corresponding to every row. If the tool cannot enforce an important constraint, change how the task is delivered or narrow the scope; do not let documentation claim a level of protection the system does not provide.

### Policy model example

```yaml
# ILLUSTRATIVE MODEL — not a configuration for any specific product.
policy:
  id: EP-INSTALL-DESIGN-TOOL
  version: 7
  owner: endpoint-platform
  reviewDate: "2027-02-01"

  subject:
    group: Design-StandardUsers
    requireFreshAuthentication: true

  device:
    group: Design-Managed
    requireHealthyAgent: true
    requireValidLocalPolicy: true

  operation:
    type: managed-package-install
    packageId: design-tool-approved
    releaseManifest: design-tool-release-42
    rejectUserSuppliedExecutable: true
    rejectUserSuppliedScript: true

  grant:
    maxLaunches: 1
    launchWindowMinutes: 15
    elevationScope: managed-task
    runningTaskOnExpiry: follow-approved-task-lifecycle

  decision:
    onMatch: allow-constrained
    onMissingEvidence: deny
    onNoMatch: deny

  audit:
    recordDecision: true
    recordExecutionResult: true
    includeSecrets: false
```

This example expresses intent: a management service executes an approved package. It does not let users pick an arbitrary file and run it under a privileged account.

Dates and time windows are purely illustrative. In deployment, durations must reflect task length, actual revocation capabilities, and operational requirements.

## 5. Choosing trust conditions for applications

### 5.1. Filename and path are not enough

A rule stating "allow elevating any file named setup.exe in Downloads" identifies neither publisher, content, nor version. A user can rename another file to `setup.exe`.

Even a fixed path is insufficient if users can modify the file, replace parent directories, manipulate links, or alter content after system verification. Assess write permissions across the dependency chain and OS file-opening mechanisms.

A common gap is **time-of-check to time-of-use**: the file is checked at one time, but its content or execution target changes before use. Verification must bind to the exact object executed through the solution's appropriate mechanism; do not simply check a path and trust it will stay unchanged.

### 5.2. Hashes suit immutable objects

Hashes bind to a specific content version. Changing a single byte causes the object to no longer match the rule.

The advantage is clear scope. The disadvantage is each updated version may require a new record. If hash update processes are too slow, operators may create broad exceptions to work around them; therefore, automate intake of tested releases.

An executable's hash also does not cover all behavior if the program loads user-controlled scripts, plugins, libraries, or configurations.

### 5.3. Publisher helps manage changes but carries broad scope

Publisher-based rules can be convenient when software updates frequently. However, one publisher may supply many programs with different functions. Allowing all programs by a publisher can unintentionally include admin tools, script runners, or vulnerable legacy versions.

When supported by the tool, combine publisher with product identifier, allowed versions, distribution source, device conditions, and operation scope. Specify reactions when certificates, verification status, or trust data no longer meet requirements.

Do not build custom signature verification logic from a few string attributes. Use the platform-appropriate verification mechanism and test actual outcomes.

### 5.4. Installers and updaters require dedicated policies

A privileged updater can download and install additional components. If the updater accepts URLs or paths from users without binding source and content, trusting the initial updater file is insufficient.

Determine:

- Who controls download sources and manifests?
- How are downloaded packages verified before use?
- Can temporary directories be modified by users?
- Where do pre-install and post-install scripts come from?
- After updating, is the old rule still needed?

If software can be deployed through a controlled central management system, that is often the way to reduce interactive elevation demand for users.

## 6. Controlling parameters, child processes, and loaded content

### 6.1. A narrow program can expose broad functionality

An elevated editor can modify system files. A file manager can replace critical programs or configurations. A diagnostic tool may offer a button to open a terminal or run scripts.

Thus, allowing an executable does not equate to allowing only the purpose written in the rule name. Examine capabilities reachable from the application, including plugins, embedded consoles, and actions opening other programs.

### 6.2. Shells and interpreters must be treated as high-risk targets

Allowing PowerShell, a Unix shell, or an interpreter to run elevated with arbitrary parameters can equal granting a general-purpose execution environment.

If the need is running a fixed operation, prefer a managed task with typed inputs and valid-value lists. If running a script is unavoidable, bind the script and dependencies, write permissions, release source, parameters, and the actual execution mechanism.

Do not check only whether the command line "contains an approved script name." String concatenation, interpreter syntax, quoting styles, special characters, and parameter expansion mechanisms can make execution semantics differ from expectations.

### 6.3. Parameters must be understood semantically

Suppose an approved tool has a parameter selecting a config file. The executable is valid, but if the user passes a config allowing arbitrary hooks, the elevation scope has widened.

Instead of a broad string-matching expression, determine:

- Which parameters may appear?
- Do values belong to a valid set or structure?
- Do paths point to the exact protected objects?
- Are there options allowing specification of another executable, script, plugin, or command?
- Does execution behavior differ across versions?

If the product cannot reliably parse or bind these conditions, do not rely on a command-line pattern to claim the task is completely constrained.

### 6.4. Child processes are not safe by default

An approved parent process can spawn child processes with high privileges depending on execution mechanisms and how Endpoint PAM intervenes. Determine what the elevation tool does:

- Does it propagate high privileges down the process tree, or apply rules per launch?
- Can it block out-of-scope child processes?
- Does it track parent-child relationships and creation times?
- How does it handle a parent terminating while children keep running?

Blocking child processes can break legitimate installers or applications. Test the actual flow, then design the necessary allow set. Do not use an "allow all child processes" exception just to make tests pass.

### 6.5. Libraries, configs, and environment are also attack surface

An executable in a protected directory can still load components from user-writable locations. Working directory, library search paths, environment variables, plugins, and config files can all affect behavior.

On Unix systems, preserving the caller's environment when running privileged must be carefully evaluated. On Windows, library-loading mechanisms and extensions must also be examined per specific application. Do not infer that "protected binary" equals "all inputs to the binary are protected."

## 7. Handling multiple matching rules

A request may simultaneously match rules for user groups, device groups, applications, and emergency exceptions. Without defined precedence, operators struggle to explain why a request was allowed.

You might adopt a model where explicit deny overrides normal allow. However, that must be a configured or verified rule of the system, not a generic assumption across all products.

The design must specify:

1. How a rule is selected when multiple conditions match.
2. How specific rules are handled relative to general rules.
3. Behavior when user or device attributes are missing.
4. How emergency exceptions resolve against mandatory block conditions.
5. Which policy version and source are effective on the endpoint.

Do not merge "allow" portions from multiple rules into a broader privilege if the model does not intentionally support it. For instance, Rule A allowing software installation on design laptops and Rule B allowing diagnostics on support laptops should not create permission to install all software on both groups.

Each decision must record the winning rule ID or conflict reason. Test suites must include overlapping scenarios rather than testing only each rule independently.

## 8. Lifecycle of an elevation request

```mermaid
flowchart TD
    A[Operation request] --> B[Verify identity and device]
    B --> C{Valid evidence?}
    C -- No --> D[Deny or route to defined workflow]
    C -- Yes --> E[Evaluate target and operation]
    E --> F{Policy decision}
    F -- Deny --> G[Record decision and reason]
    F -- Require approval --> H[Authorized approver reviews]
    H --> I{Approved and still valid?}
    I -- No --> G
    I -- Yes --> J[Re-check conditions before execution]
    F -- Allow constrained --> J
    J --> K{Still matches scope?}
    K -- No --> G
    K -- Yes --> L[Execute with restricted privileges]
    L --> M[Monitor outcome and process lifecycle]
    M --> N[Expire launch permission and retain evidence]
```

### 8.1. Approval must bind to a specific request

An approval should link to user, device, target, operation, scope, count, and time window. Do not use an "approved" code to open privileges for a different request.

After an approver accepts, conditions may change: the software package was replaced, the user left the group, the device was quarantined, or the policy was revoked. Therefore, re-verify relevant conditions immediately before execution.

If the tool does not support automatic binding, workflow design must document this limitation and select an appropriate alternative for high-risk tasks.

### 8.2. Re-authentication does not replace approval

Re-authentication increases confidence in the requesting subject. It does not prove a program is permitted to run with elevated privileges.

An authenticated user can still request the wrong task; a valid account can also be driven within an already logged-on session. Combine authentication with conditions on the target and permitted behavior.

### 8.3. Termination and revocation

Distinguish three actions:

- Revoking ability to create new requests or launches.
- Terminating active processes or sessions, if the solution supports it and the situation allows.
- Handling created aftermath, such as checking configs, removing resulting privileges, or investigating incidents.

Do not forcibly kill an installer actively modifying the system without assessing risk of corrupting machine state. For such tasks, mechanisms to run to a safe state, monitor, and remediate separately may be needed.

## 9. Offline endpoints and system failures

Laptops may lose network connectivity while users travel. Policy must distinguish losing server connectivity from losing verification capability on the endpoint.

A design may allow a defined set of offline tasks if the agent is healthy, local policy is authenticated, within validity period, and does not require fresh online approval. This scope must be narrow and risk-assessed beforehand.

Receiving new revocations immediately cannot be guaranteed when a device is unreachable. Therefore, local data validity periods, clock protection, anti-replay mechanisms, and reconnection requirements all impact risk.

| Scenario | Possible design handling |
|---|---|
| Network lost, valid local policy | Allow only pre-approved offline task set |
| Needs fresh approval while server unreachable | Keep request unauthorized; use defined support or emergency flow |
| Policy signature invalid or policy expired | Do not rely on that policy to grant elevation |
| Unable to verify execution target | Apply defined missing-evidence outcome |
| Log queue nearly full | Apply designed threshold and evidence-preservation plan, with alerts |
| Agent damaged or tampered with | Detect, alert, and put device into controlled recovery workflow |

A network failure should not silently turn into granting full administrative privileges. If an emergency need arises, use a separate break-glass flow with clear scope, duration, identity, evidence, and post-use review.

Elevation policies also do not replace protecting the agent, privileged services, or OS from tampering. Those mechanisms are foundational conditions of the trust model.

## 10. Audit evidence and monitoring

The goal of logs is to answer: who requested, what was requested, why it was allowed or denied, how privileges were used, and what happened.

### 10.1. Required data fields

A decision event may include:

```json
{
  "eventType": "endpoint.elevation.decision",
  "requestId": "req-example-1042",
  "userId": "user-example-18",
  "deviceId": "device-example-07",
  "policyId": "EP-INSTALL-DESIGN-TOOL",
  "policyVersion": 7,
  "operation": "managed-package-install",
  "packageManifestId": "design-tool-release-42",
  "decision": "allow-constrained",
  "reasonCode": "APPROVED_MANAGED_PACKAGE",
  "approvalReference": "catalog-preapproved",
  "launchLimit": 1,
  "launchWindowMinutes": 15
}
```

These are illustrative fields; in implementation add timestamp, timezone or UTC convention, event source, and appropriate verification details. Request ID links the decision with execution, process tree, outcome, and revocation events.

Do not treat "allowed" as "successfully executed." Separate decision, start, completion, and failure events. A request can be allowed yet the installer fails before completion.

### 10.2. Recording enough without leaking secrets

Command lines, environment variables, and script contents can contain passwords, tokens, or personal data. Log design must minimize and mask sensitive data per event type.

Hashes, package identifiers, rule IDs, and ticket references are often useful for tracing without logging entire sensitive payloads. Still, which fields are collected and retention duration must match organizational requirements.

If session recording or screen capture is used, separately govern access permissions, data scope, retention period, and required notices. Not every endpoint elevation mechanism provides session recording.

### 10.3. Protecting and using evidence

Endpoint logs must be protected from unauthorized modification or deletion and shipped to central storage when possible. For delayed logs due to offline periods, retain both source occurrence time and ingestion time to distinguish latency.

Monitoring should watch for patterns such as:

- Many denied requests for different executables in a short time.
- An object with a new hash attempting to use an old version's rule.
- An approved task spawning child processes outside the expected set.
- Spike in exception demand following an application update.
- Agent stops reporting or policy is downgraded out of process.

An anomalous signal must be investigated in context, not automatically treated as confirmed compromise.

## 11. Testing before deployment

Do not run only valid cases and conclude the policy meets requirements. Test suites must demonstrate both that needed tasks work and that out-of-scope variants are handled properly.

| Test case | Expected design outcome |
|---|---|
| User in right group, machine in right group, right manifest | Runs exact task and logs both decision and execution |
| User outside group requests same task | Denied or routed through other defined flow |
| File with same name but different content | Does not inherit privileges just from name collision |
| Valid application but out-of-scope version | Not auto-allowed if policy has not approved that version |
| File in user-replaceable location | Not trusted based on path alone |
| Parameter pointing to unapproved script or config | Blocked per task constraints |
| Package modified after approval | Re-evaluated before execution |
| Allow and deny rules both match | Outcome matches published precedence mechanism |
| Replay request after exhausting count | Does not produce extra permitted executions |
| Launch window expired | No new launch; running processes follow lifecycle rules |
| Offline device with valid vs expired policy | Both cases handled differently per design |
| Log collector temporarily unreachable | Buffer, alert threshold, and forwarding behave as designed |
| Policy revoked while application is running | Outcome matches documented actual revocation capability |
| Application updates and alters child processes | Change detected; does not auto-expand out-of-scope privileges |

Test cases capable of altering system configuration should run in an authorized test environment with recovery plans. The purpose is verifying policy boundaries, not experimenting with broad privileges on user machines.

### Limitations of observation mode

Some solutions offer an audit or simulation mode. It can help discover common requests and predict decisions.

Observation results do not prove that blocking mechanisms will work correctly in all situations once enforcement is enabled. Test real execution in a pilot group too, including user impact and remediation when a legitimate task is blocked.

Do not automatically convert all observed data into an allowlist. An activity that occurred before is not necessarily one that should continue to be allowed.

## 12. Deployment and change governance

### 12.1. Start with common tasks, small scope

Gather actual needs, identifying which tasks can move to central deployment, which need interactive elevation, and which should not be allowed on endpoints.

Select a pilot group representative of applications, OS versions, and connectivity models. Avoid piloting only on the policy-building team's machines because they may not reflect real usage conditions.

### 12.2. Policy is also a versioned artifact

Every change needs an owner, justification, impact scope, testing, and version. When delivering policy to endpoints, ensure authenticity, integrity, and a way to verify which version was applied.

Rollback must also be controlled. Restoring an old version can unintentionally reopen previously revoked privileges. Therefore, rollback does not mean skipping security checks; verify exactly which privileges will return.

Distinguish rolling back policy configuration from rolling back application side effects. Downgrading a policy version does not automatically uninstall software or restore data modified by a task.

### 12.3. Exceptions must have a lifecycle

An exception should have:

- Clear business justification and owner.
- Specific targets, devices, and users.
- Monitoring conditions and approval level.
- Expiration date or auto-close conditions.
- Plan to migrate to a standard solution if the need repeats.

An exception saying "give the whole department full admin because of one buggy app" easily becomes standing privilege. If many people need the same operation, revisit application packaging or task design rather than maintaining manual approvals.

## 13. Real-world scenario: installing a diagnostic utility

### 13.1. Initial request

The support team needs to run a network diagnostic utility on corporate laptops. The utility has functions requiring high privileges to access system components. Regular users must still retain accounts without standing administrative privileges.

The initial proposal is elevating any file named `NetDiag.exe`. That proposal binds neither content, source, nor behavior scope, so it falls short.

### 13.2. Boundary analysis

The endpoint team determines:

- Only an approved release distributed from the managed software repository.
- Users cannot replace the executable or dependencies used with high privileges.
- Read-only diagnostic functions are separated from configuration-changing functions.
- The tool must not accept arbitrary commands or scripts via parameters.
- Opening terminals or child processes outside the approved flow must be tested and controlled.
- Diagnostic outputs may contain internal network details, so collection and log storage need limits.

If configuration-changing features cannot be restricted by tool policy, a dedicated management task or an approved support session with clearer scope may be required.

### 13.3. Proposed rule

The rule applies only to the assigned support group on managed devices. The user selects the "collect diagnostics" task; the system executes the verified target with constrained inputs.

Modifying network configuration is not automatically included. If needed, create a separate request matched to task type, impact level, and appropriate recovery mechanism.

A 15-minute window in an approval example only restricts the launch window. Behavior of processes still running after the deadline must be tested and documented in design rather than assuming privileges vanish.

### 13.4. Evidence to conclude task success

Having an allow decision is insufficient. Require a launch record linked to request ID, the actual target executed, policy version, outcome, and child-process details per solution capabilities.

If the tool spawns an unexpected process, that is a signal to review rules and application behavior. Do not loosen the entire policy until the execution flow is understood.

## 14. Operational metrics and how to read them

Metrics help spot overly broad rules, misblocked tasks, or needs not yet in the standard catalog.

| Metric | Definition | How to use |
|---|---|---|
| Request allow rate | Requests with allow decision divided by total evaluated requests in period | Track shifts; do not treat high rate as success by itself |
| Execution success rate | Successful completions divided by executions with final outcomes in defined period | Separate application errors from policy decisions |
| Complete evidence rate | Elevations with full required fields divided by total observed elevations from defined source | Detect audit gaps; note observation limits |
| Active exceptions count | Unexpired and unclosed exceptions at measurement time | Spot temporary privileges becoming standing |
| Approval latency | Time from request to decision; inspect median and relevant percentiles | Identify operational bottlenecks |
| Valid policy coverage | In-scope endpoints reporting valid policy divided by total expected managed endpoints | Detect disconnected, unapplied, or stale-state devices |

When comparing over time, keep device scope, measurement windows, and counting rules stable. A retry may generate a new request; define counting clearly to avoid skewing rates.

Increasing denials may result from overly tight policy, a recent application update, or anomalous behavior. Inspect reason codes and context before drawing conclusions.

## 15. Design exercise

A company has 200 managed laptops. The development team needs to install an approved SDK, the support team needs to run a diagnostic tool, and some staff frequently work offline.

Design three corresponding rules and answer:

1. Which task should be centrally distributed so users do not need elevation requests?
2. For remaining interactive tasks, are privileges granted to the account, process, or task?
3. What evidence verifies the exact software and version?
4. Which inputs, scripts, plugins, and child processes need restriction?
5. Which rules apply offline, and how long is trust data valid?
6. How does request expiration affect new launches and running processes?
7. When two rules match simultaneously, how is the outcome selected?
8. Which events are sufficient to explain an execution later?

A reasonable approach might use the software management system for the SDK, a diagnostic task with constrained inputs for support, and a small pre-approved offline set. Each choice still needs validation against actual tool capabilities, update workflows, and operational needs.

### Self-check

- Why can a fixed path still be a weak trust condition?
- Why does a valid signature not equate to permitting all functions with high privileges?
- What is wrong with an approved executable loading a user-modified plugin?
- Does revoking approval automatically strip privileges from a running process?
- How do you distinguish an allowed request from a task that succeeded?
- When disconnected, what information cannot be received immediately from the server?

You have mastered this topic when you can explain an elevation event completely by subject, device, target, operation, conditions, and evidence; while also identifying where that privilege ends and which cases require separate handling mechanisms.
