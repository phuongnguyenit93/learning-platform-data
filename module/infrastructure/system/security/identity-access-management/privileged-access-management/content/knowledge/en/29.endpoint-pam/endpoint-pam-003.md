# Privilege elevation request on endpoints

## 1. What problem does an elevation request solve?

In Endpoint Privileged Access Management (Endpoint PAM), a **privilege elevation request** is a request to allow a subject to perform a task requiring higher privileges than their current privileges on an endpoint device. For example, an engineer needs to install an approved diagnostic tool, a support staff member needs to repair a service, or an administrator needs to run a maintenance command on a workstation.

A good request does not just say "give me admin privileges." It describes **who needs to perform which action, with which program, on which device, during which time window, and for what reason**. Endpoint PAM uses this information to decide and enforce the permitted scope.

The goal of this lesson is to design an operational and auditable elevation request lifecycle: from when a user is blocked due to insufficient privileges, submits a request, gets reviewed, executes the task, until the privilege expires and results are reconciled.

The scope is privileged access management for endpoints within a PAM program: privilege inventory, least privilege, just-in-time and just-enough privileges, monitoring, evidence retention, and incident response. This lesson does not assume a specific PAM product and does not require users to know local administrator passwords.

### An opening scenario

Lan is a support engineer. Lan's regular account is not in the local administrators group. Lan needs to run a print queue repair tool on an assigned machine.

A request to "add Lan to local Administrators for today" has a very broad scope: during that time, many other programs could use administrative privileges.

A narrower-scope request is:

> Allow Lan to run the exact verified print queue repair tool, on the exact machine needing support, once within a 15-minute maintenance window, with defined inputs.

This is the direction for applying least privilege and Just Enough Administration (JEA). When it is granted and its duration reflect Just-in-Time (JIT). However, "valid for only 15 minutes" is not enough to turn a broad admin request into just-enough privilege.

## 2. Distinguishing request, approval, and actual elevation

These three concepts must be separated when designing:

| Concept | Meaning | Required evidence |
|---|---|---|
| Request | User describes the need to perform a privileged task | Requester, target, scope, reason, timestamp |
| Decision | Policy or authorized person allows or denies that scope | Decision, decision maker or mechanism, policy version, conditions |
| Execution | Trusted component on the endpoint verifies and runs the permitted task | Endpoint ID, process, execution identity, outcome, timestamp |

An approval might never be used. A user click to run might be blocked even though previously approved, for example if the executable changed or the device no longer meets requirements.

Therefore:

- `Approved` does not prove the task ran.
- `Executed` does not prove the task succeeded.
- A successful task does not prove all its changes were rolled back when the duration ended.

An operating system elevation prompt is also not inherently a business approval workflow. A user confirming a system dialog does not replace Endpoint PAM checks on scope, approver role, duration, and evidence.

### Two common grant types

**Elevating a task or application** allows a process to perform a specific job. This model can usually be restricted better, but still requires checking parameters, child processes, configuration files, and resources the program reads or executes.

**Granting privileges to an account for a duration** changes the account's capabilities, such as temporarily adding it to a privileged group. The scope is usually broader. Removing the account from the group does not guarantee already-created processes immediately lose received capabilities; effective behavior also depends on token mechanisms, logon sessions, caches, and the operating system.

Therefore, when a specific task can be reliably constrained, prefer describing requests by task. If privileges must be granted per account, explicitly document the justification, risk scope, termination method, and revocation verification method.

## 3. Components of a workflow

A minimum workflow has the following roles:

| Component | Responsibility |
|---|---|
| Requester | Declares job purpose and scope, provides ticket or required evidence |
| Policy engine | Classifies task, evaluates conditions, selects automatic path or manual approval |
| Approver | Verifies necessity and authority for the requested scope |
| Granting service | Issues time-bound execution permission bound to the approved request |
| Endpoint enforcement component | Verifies the grant, re-checks conditions, and enforces the task |
| Logging and monitoring system | Collects events, links to tickets, supports investigation and review |
| Control owner | Maintains policies, handles exceptions, and reviews grant trends |

Defining who is accountable is just as important as technology. Without clear ownership, the request queue easily becomes a place where people click approve just to clear the backlog.

Requesters must not self-approve their own requests when policy requires separation of duties. For high-risk tasks, approvers need to understand the technical scope or have support from a capable team; a direct manager title does not automatically confer this capability.

## 4. Data required in a request

### 4.1. Identifying the subject and device

Do not store only display names. The system needs stable identifiers for the requester, relevant organization or group, and intended execution endpoint.

A request approved on Lan's machine must not automatically work on another machine. Readable hostnames are helpful for operations, but should not be the sole evidence for verifying a device.

Device state information may include management status, PAM component health, time synchronization, log-shipping capability, and security signals accepted by the organization. Actual conditions must be defined in policy, not inferred from an unsourced "compliant" field.

### 4.2. Identifying the task and execution target

Depending on task type, the description may require:

- Intended executable, installer package, or script.
- Content fingerprint, publisher, or trust criteria accepted by policy.
- Permitted parameters, working directory, and target resources.
- Scope of files, directories, services, or configurations allowed to be modified.
- Rules for child processes.
- Privileged identity the system will use.
- Execution count limits and retry handling.

A path is insufficient to identify a program if users can replace the file at that path. A valid digital signature also does not mean the program is allowed to perform every task in every context. Consider the task and how the program interprets inputs.

### 4.3. Justification and timing

Justification should tie to specific work: "restore print service for ticket INC-DEMO-421," rather than "need to work."

Timing details must distinguish:

| Milestone | Question to answer |
|---|---|
| Decision pending timeout | Is the request still valid if nobody reviews it after this time? |
| Permitted start window | From when to when can the user launch the task? |
| Usage count | Can it run once or multiple times? |
| Runtime limit | If the process is still running, how does the system handle it? |
| Exception expiration | If an exception exists, when must it be reviewed or removed? |

"Approval expiration" and "process termination" are two different mechanisms. If the system only blocks new launches upon expiration, governance still needs to decide how running processes are handled.

### 4.4. Example request record

The following example is an illustrative data model, not a configuration loadable directly into a product:

~~~yaml
requestId: ELEV-DEMO-1042
requesterId: user-demo-lan
endpointId: endpoint-demo-017
task:
  type: approved-maintenance-tool
  artifactId: print-repair-package-v3
  artifactDigest: sha256:<DIGEST_OF_VERIFIED_PACKAGE>
  argumentsProfile: repair-local-print-queue
  targetResource: local-print-service
  childProcessPolicy: deny-unless-explicitly-allowed
  executionIdentityProfile: endpoint-maintenance
businessContext:
  ticketId: INC-DEMO-421
  reason: Restore print queue on assigned endpoint
requestedWindow:
  start: "2026-11-27T09:00:00+07:00"
  end: "2026-11-27T09:15:00+07:00"
constraints:
  maxExecutions: 1
  requireManagedEndpoint: true
  requireFreshAuthentication: true
  requireOnlineDecision: true
~~~

A fake digest or placeholder symbol must never be put into real policy. The example only shows that permission needs to bind to a package identified and verified through a concrete mechanism.

Do not place passwords, session tokens, private keys, or unnecessary user data in the reason field. Free-text fields are frequently copied into tickets, logs, and notifications, spreading secrets unexpectedly.

## 5. Request lifecycle and states

A lifecycle model can be represented as follows:

~~~mermaid
stateDiagram-v2
    [*] --> Submitted
    Submitted --> PendingReview: Needs approver
    Submitted --> Approved: Auto-allowed by policy
    Submitted --> Denied: Fails conditions
    PendingReview --> Approved: Approve specific scope
    PendingReview --> Denied: Deny
    PendingReview --> Cancelled: Requester cancels
    PendingReview --> Expired: Pending timeout
    Approved --> Executing: Endpoint verifies and consumes grant
    Approved --> Expired: Start window ended
    Approved --> Revoked: Revoked before use
    Executing --> Completed: Execution result received
    Executing --> Failed: Execution error
    Executing --> TerminationRequested: Stop requested
    TerminationRequested --> Terminated: Verified stopped
    TerminationRequested --> TerminationFailed: Not yet stopped
~~~

State names may differ across systems. What matters is unambiguous semantics and controlled state transitions.

### 5.1. Submission and normalization

The intake component authenticates the user, normalizes the task, and validates mandatory fields. Missing package identifiers or missing target resources should not be turned into a broader request just to "make it run."

Users can be guided to pick predefined tasks instead of typing commands manually. This reduces errors and helps approvers compare requests consistently.

### 5.2. Evaluation and decision

The decision must bind to a **snapshot of the request scope** or an immutable version of it. If the user swaps files, adds parameters, or switches endpoints after approval, the system must re-evaluate.

If the approver permits a narrower scope, the system creates a clear effective scope and notifies the requester. Do not silently interpret "approve" as a scope different from what the approver viewed.

### 5.3. Granting and consumption

Execution grants must be protected against tampering and spoofing, while binding to user, endpoint, task, time, and usage count.

For single-use grants, grant consumption must prevent two concurrent launch requests from both succeeding. Without proper coordination among components, `maxExecutions: 1` is just a label in data.

Define when one use is counted: at reservation, at successful launch, or at task completion. One common design uses reservation, launch logging, and failure reconciliation to avoid both duplicate runs and lost permissions due to communication errors.

### 5.4. Closure and reconciliation

When the task finishes, record the outcome along with the correlation ID. If the endpoint disconnects before sending results, a reasonable state may be "outcome undetermined" rather than automatically concluding success.

The reconciliation process should detect:

- Grants approved but unused.
- Grants used but missing outcomes.
- Processes running past allowed duration.
- Cases revoked where the endpoint has not acknowledged.
- Cancelled or expired requests with attempted usage.

Closing the business ticket and closing the grant lifecycle are two related events, not substitutes for each other.

## 6. Choosing the approval path by risk

Not every request needs a human click to approve, and not every task is suited for automation.

### 6.1. Conditional automatic allow

Can be applied to repeatable, clearly scoped, tested tasks with an accountable owner. Example: running an internal diagnostic package that only collects system status within a defined scope.

Conditions must be machine-enforced: right package, right user group, right device, right parameters, right time window, and right endpoint posture.

An automatic policy is still an authorization decision. It requires versioning, an accountable owner, a review schedule, and revocation capability.

### 6.2. Manual approval

Appropriate when the task is new, has high impact, or needs business context review. Approvers need to see the actual scope, not just a text justification.

For example, the approval screen should clearly show:

> User Lan proposes running the identified print service repair package on endpoint-demo-017, once before 09:15. The package runs under the local maintenance profile; child processes are restricted. Linked ticket: INC-DEMO-421.

An "Approve admin" button hides these limits and makes it hard to produce evidence of an informed decision.

### 6.3. Denial or routing to another workflow

Some requests should not be solved via standard elevation paths, such as running a tool of unverified origin or opening an administrative shell to perform "whatever operations are necessary."

If the need is valid but the scope is too broad, suggest splitting into defined tasks, using an approved deployment package, or moving to a monitored maintenance workflow. Emergency situations must follow a defined break-glass mechanism rather than turning every urgent request into an indefinite exception.

### 6.4. Decision guidance table

| Scenario | Illustrative handling | Conditions to clarify |
|---|---|---|
| Managed diagnostic tool | May be auto-allowed | Collection scope, outputs, parameters, and version |
| Installing tested internal package | Policy or approver depending on impact | Package source, system changes, reboot requirements |
| Modifying shared service configuration | Manual approval per authority | Target devices, expected changes, recovery plan |
| Running interpreter or admin shell | Separate assessment due to broad scope | Actual restriction capability and monitoring |
| Disabling endpoint protection controls | Separate exception process or denial | Security authority, expiration, compensating controls |

This table is not a universal policy. Organizations must map risk levels to specific assets, data, and operational impacts.

## 7. Enforcing scope at runtime

Server-side approval only matters if the endpoint enforces that exact scope.

### 7.1. Re-verifying the object

Between request submission and run time, files can be swapped, packages updated, or parameters altered. The enforcement component must re-verify the attributes used to make the decision.

A classic risk is **time-of-check to time-of-use**: the system checks one file, then executes another because the file or path changed in between. Verification and how the OS opens, holds, and executes the object must be designed cohesively to reduce this gap; computing a hash only at request submission is not enough.

If attributes differ from the approved scope, deny that run and record the reason. Do not automatically expand to "same filename" or "newer version" unless policy intentionally permits it and conditions are defined.

### 7.2. Controlling inputs and environment

A trusted program can still accept inputs causing overly broad behavior. Examples:

- Parameters pointing to another script edited by the user.
- Working directory containing components loaded by the program.
- Configuration files controlling privileged output paths.
- Features invoking external utilities or spawning child processes.
- Paths or resource names interpreted differently than expected.

Thus, allowlisting an executable does not equate to restricting all of its behavior. If the product cannot enforce the desired limits, document that limitation and choose packaged tasks or a more suitable handling path.

### 7.3. Execution identity and secrets

Authorizing a requester to run a task does not mean they need the execution account's credentials.

If the solution uses a vault-managed administrative account, the trusted component must handle credential retrieval, usage, and rotation per policy. Logs must not record credentials or data sufficient to reuse privileges.

Also distinguish the initiator from the process execution identity. When a process runs under a service or system account, logs must still trace back to the request and initiator.

### 7.4. Checking changing conditions

Before starting, the endpoint must re-evaluate conditions policy requires to remain valid: grant not revoked, device still eligible, time window not closed, and task still matching.

When a decision depends on an online signal that cannot be verified, the design must have deterministic behavior. Do not silently skip checks merely because the approval service is temporarily unreachable.

## 8. Expiration, revocation, and process termination

The three operations below solve different problems:

| Operation | Expected effect | What must not be assumed |
|---|---|---|
| Launch grant expiration | Blocks new launches after the set point | Running processes automatically stop |
| Grant revocation | Disables further use per supported mechanism | Offline endpoints have received the revocation |
| Task termination | Stops process or session within controllable scope | All system changes have been undone |

Policy may require stopping an overdue task, but verify what the product and OS support, whether child processes are controllable, and whether stopping it corrupts ongoing work.

For installation tasks, timing out does not make the application vanish. For configuration changes, revoking privileges does not automatically restore old configurations. Rollback planning is a separate part of change management.

When abuse is suspected, the system must record the revocation or termination request, acknowledgment status from the endpoint, and next steps if enforcement fails. Do not mark "handled" merely because the server sent a message.

## 9. Offline devices and error scenarios

### 9.1. Endpoint cannot reach the granting service

Two common design approaches exist:

**Online required:** no valid decision means no elevation. This is simpler for maintaining consistency on revocation and usage counts, though it can impact work during network or service outages.

**Limited offline authorization:** only for policy-preapproved tasks, with expiration and verifiable proof checked on the device. This approach additionally needs anti-replay, local state protection, clock handling, buffered logs, and reconciliation upon reconnection.

Offline authorization does not guarantee instant revocation if the device is unreachable. This is a limitation to accept deliberately, rather than mask with a "revoked" label on a dashboard.

### 9.2. Enforcement component failure

If the agent cannot verify policy or grants, do not work around it by granting broader admin privileges automatically.

Support processes should allow diagnosing errors, logging tickets, and using a controlled recovery path if genuinely necessary. Users should not have to hunt for administrative passwords to bypass agent errors.

### 9.3. Logging failure

Define which tasks require an active logging channel before running, which may buffer events locally, maximum buffer capacity, and behavior when the buffer is full.

If buffered, logs must be protected from unauthorized modification and forwarded when connectivity returns. Lost logs or sequence gaps must trigger investigation signals.

### 9.4. Resubmission, multiple clicks, and lost responses

Users may click again because the UI is slow. Services may also retry messages when no response arrives.

A request ID or idempotency key helps link those attempts. However, deduplication at the API gateway does not replace single-use enforcement at execution time. Test retries, concurrency, and lost responses after a process has already launched.

## 10. Logs and audit evidence

A useful evidence chain connects the following events:

~~~text
request.submitted
  -> policy.evaluated
  -> decision.approved or decision.denied
  -> grant.issued
  -> grant.consumed
  -> execution.started
  -> execution.completed or execution.failed
  -> request.closed
~~~

Branches for cancellation, expiration, revocation, endpoint denial, and termination failure must also be recorded.

Each event should include:

- Event identifier and request correlation ID.
- Occurrence time along with system ingestion time if distinction is needed.
- Requester, decision maker or mechanism, and endpoint.
- Policy version, approved scope, and execution object attributes.
- Outcome, reason code, and event source.
- Process or session relationship to support reconciliation.

Example of an illustrative event:

~~~json
{
  "eventType": "execution.started",
  "eventId": "evt-demo-8742",
  "requestId": "ELEV-DEMO-1042",
  "grantId": "grant-demo-337",
  "requesterId": "user-demo-lan",
  "endpointId": "endpoint-demo-017",
  "artifactId": "print-repair-package-v3",
  "policyVersion": "endpoint-maintenance-v12",
  "executionIdentityProfile": "endpoint-maintenance",
  "startedAt": "2026-11-27T09:03:12+07:00",
  "outcome": "started"
}
~~~

Do not log command lines containing secrets, full environment variables, or user file contents by default. Balance investigation capability with data minimization, read permissions, integrity protection, and retention periods per organizational requirements.

Session recording, if available, is a supplemental type of evidence. It does not replace decision logs and should not be assumed available for every type of privileged process.

## 11. End-to-end example: repairing a print service on demand

### Context

Machine `endpoint-demo-017` has a print queue failure. Lan holds ticket `INC-DEMO-421` and is authorized to support this device. The organization manages a print service repair package with fixed parameters, testing history, and a recovery plan.

### Step 1: Submit request

Lan selects the task from the catalog, selects the endpoint, and links the ticket. The system confirms the execution package along with identifying attributes required by policy.

Lan proposes running once within 15 minutes. This window is the permitted start time; runtime limits and overtime handling are declared separately in the task profile.

### Step 2: Evaluation

Policy verifies Lan belongs to the properly scoped support group, the endpoint is managed, and the task is in the catalog.

If policy only permits automatic approval for test machine groups and this endpoint belongs to critical business machines, the system routes to an authorized approver. Do not infer automatic permission simply from using the same repair package.

### Step 3: Approval

The approver reviews task, endpoint, potential impact, time window, and ticket. They approve the exact single-use scope, without granting Lan standing administrative privileges.

The decision is bound to an immutable version of the request.

### Step 4: Launch

The agent receives the grant, verifies bindings, and re-checks the package. If the package changed since approval, the run is blocked.

If valid, the agent consumes the grant under an anti-replay mechanism and launches the task under the defined execution identity. Lan never receives an administrative password.

### Step 5: Completion and reconciliation

The system records start time, process outcome, and corresponding operational checks. The ticket records whether the print issue was confirmed restored or still failing; a tool's success exit code does not automatically prove the entire service works properly.

A second run using the same grant is denied. If a rerun is needed, Lan submits a new request or uses a predefined controlled retry mechanism, with justification and a link to the previous attempt.

## 12. Common design mistakes

### "Approve once to run anything for 30 minutes"

This model can be temporary admin granting, not task-based elevation. If the organization accepts it for a special case, recognize it as broad scope and apply corresponding controls.

### "The file is in a trusted folder so it's safe"

Check who can write to the folder, replace files, edit configs, or affect paths. Folder names do not prove integrity.

### "Same publisher means any program is fine"

One publisher can provide very powerful administrative tools. Trusting a publisher's identity does not equate to permitting every behavior of every program they sign.

### "There's already a ticket so auto-approve"

A ticket is only part of the context. It may have the wrong device, already be closed, not belong to the requester, or not approve the specific task.

### "Approver clicking yes is sufficient evidence"

Store the scope they viewed, request version, timestamp, and authority. If the request is modified afterward, a single `"approved"` log line no longer explains the execution.

### "Removing admin group revokes all privileges immediately"

Verify effect on existing tokens, sessions, and processes. Session termination or extra measures may be needed depending on actual mechanisms.

### "Expiration means rollback"

Expiration usually controls ability to start or continue execution under policy, not restoring system state.

### "Every denied request is malicious activity"

Denials can stem from picking the wrong task, a new package not yet in policy, or overly tight policy. Distinguish user errors, unmet legitimate needs, and abuse signals.

## 13. Testing the workflow before wide rollout

Tests should use managed test endpoints and tasks, without production secrets or assets.

| Scenario | Expected outcome |
|---|---|
| Valid user, right device, and right package | Executes within approved scope, complete evidence chain |
| Another person uses the same grant | Denied with reason code |
| Using the grant on another device | Denied at the enforcement point |
| Package replaced after approval | Out-of-scope object is not executed |
| Added parameters or changed target resource | Requires re-evaluation or is denied |
| Two concurrent launches with single-use grant | No two successful out-of-scope executions |
| Launch after start deadline | Denied, does not auto-extend deadline |
| Revoked before execution | Execution blocked per published mechanism |
| Revoked while endpoint is offline | Accurately reflects limitation and acknowledgment state |
| Process spawns child processes | Enforced or detected per task profile |
| Task runs past limit | Behavior matches policy, with handling outcome evidence |
| Lost response after task launched | Reconciled, does not auto-run duplicate |
| Log cannot be shipped | Behavior matches logging and recovery policy |
| Request edited after approval | Old decision not reused for new scope |

Do not test only the happy path in the UI. Verify the enforcement point actually denies and events are sufficient to explain decisions.

For task termination features, test child processes and operational aftermath too. A test showing "terminate command sent" does not verify the task actually stopped.

## 14. Measuring to improve policy

Track at least three aspects: request handling experience, privilege narrowing level, and evidence completeness.

Metrics may include:

- Decision wait time by task type, using percentiles rather than averages alone.
- Request denial rate with reason categories.
- Percentage of tasks in the catalog eligible for automatic handling.
- Ratio of broad account-level grants versus task-level grants.
- Unused expired grants and out-of-scope usage attempts.
- Percentage of execution chains missing start, end, or decision events.
- Count of revocations or terminations unacknowledged by endpoints.
- Exception usage frequency and overdue exception reviews.

Define denominators and measurement scopes. For example:

~~~text
Missing completion evidence rate
  = Executions past reconciliation timeout without a valid outcome
    / Total executions due for an outcome within the period
~~~

A run that just started and is not yet due to report an outcome should not be counted as missing evidence.

Do not optimize solely for fast approval rate. If that goal causes approvers to accept broad requests or skip checks, metrics look good while controls weaken. Conversely, a high denial rate may show the task catalog fails to meet real work needs.

## 15. Design practice exercise

### Prompt

A team supporting 200 workstations currently uses a shared local administrator account to install tools and repair services. The organization wants to replace it with elevation requests.

Choose a specific maintenance task and design:

1. A request record with subject, endpoint, task, reason, timing, and scope.
2. Decision rules, owners, and handling path when manual approval is needed.
3. Grant bindings and runtime re-verification.
4. Handling for expiration, revocation, connectivity loss, and long-running tasks.
5. An evidence chain along with three key negative test cases.

### Implementation hints

Choose as clear a task as possible, such as repairing a known service with a managed maintenance package. Avoid starting with "open a shell to fix all errors."

Keep launch permission, runtime duration, and post-task state changes distinct. Only document revocation or termination capabilities that the actual mechanism can enforce.

### Self-evaluation criteria

The design meets requirements when someone else can answer from data and evidence:

- Who requested and which person or policy permitted it?
- What scope was approved and was it modified?
- Did that exact task run on the right endpoint?
- Did the user receive broader privileges than necessary?
- Can the grant be reused or transferred to another person or machine?
- How effective are expiration and revocation in practice?
- If outcomes are missing, who is accountable for reconciliation?
- If the task causes errors, is there a clear operational recovery path?

## 16. Takeaways

A quality privilege elevation request is a verifiable and enforceable privilege specification, not just an admin request form.

Approval must bind to an immutable scope; endpoints must re-verify that scope before running. JIT limits when and how long, while just-enough privilege limits behavior. Both are needed to reduce standing privileges and abuse potential.

Evidence must link requester, decision, grant, and execution. Expiration does not automatically stop all processes; revocation does not automatically undo changes; and an approved decision does not prove the work completed.
