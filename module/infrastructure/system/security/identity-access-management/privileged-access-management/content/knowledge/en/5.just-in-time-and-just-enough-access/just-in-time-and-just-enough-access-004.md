# Just-Enough Command

In the **JIT and JEA** chapter of Privileged Access Management (PAM), *just-enough command* is the practice of permitting only the privileged operations necessary to complete a defined job. The allowed scope must cover operation semantics, parameters, target resources, execution identity, and usage conditions; simply listing program names is insufficient.

This lesson focuses on administrative accounts, service accounts, and sensitive infrastructure. The goal is to translate operational requests into enforceable, auditable least privilege: operators can complete required work, the system maintains privilege boundaries, and every use of privilege leaves evidence for investigation.

## 1. Learning outcomes

After this lesson, you can:

- Distinguish the time limits of JIT from the operation limits of JEA.
- Turn a request such as "reload service configuration" into an operation with an explicit input and output contract.
- Identify privilege-escalation paths through parameters, shells, paths, configurations, and indirectly invoked programs.
- Design policy enforcement points, test allowed and denied requests, and retain appropriate evidence.
- Apply the same principles to interactive users and automated tasks using service identities.

You should know concepts of privileged accounts, role-based access control, and audit logs. No specific PAM product is required to understand the examples.

## 2. JIT restricts when, JEA restricts what can be done

**Just-in-time access (JIT)** grants or activates permissions for the required duration. **Just-enough administration/access (JEA)** narrows the tasks a subject can perform. Just-enough command is an operation-level implementation of JEA.

| Aspect | Question to answer | Example |
| --- | --- | --- |
| Subject | Who may request the operation? | Authenticated on-call operator |
| Time | When is access valid? | Session activated for at most 15 minutes |
| Operation | Which function may be performed? | Reload configuration of a designated service |
| Target | Which resources are affected? | Server group belonging to one application |
| Parameters | Which choices are valid? | Registered service only, no arbitrary flags |
| Conditions | What requirements must be met? | Active change ticket with approval |
| Execution | Which component holds and uses privilege? | Protected privileged executor |
| Evidence | What can be proven to have occurred? | Policy decision and per-target outcomes |

A full-privilege administrative session lasting five minutes still permits many dangerous actions during those five minutes. Conversely, a well-scoped operation granted permanently can still be abused later. Combining JIT and JEA limits both duration and privilege scope.

The authorization condition can be expressed as an intersection of constraints:

```text
Allow = right subject
      ∧ right operation
      ∧ right parameters
      ∧ right target resource
      ∧ right time window
      ∧ sufficient approval conditions
      ∧ passes through controlled enforcement point
```

If any condition is missing, the request must be denied per policy. A UI simply hiding a button creates no security boundary if the backend API still permits calling a broader operation.

## 3. From command name to operation contract

### 3.1. Why allowing a binary is not enough

A single program may support many features. An editor can spawn a shell or alter startup files; a backup tool can read sensitive data; a service management tool can affect other services; a utility can invoke helper programs via plugins or configuration options.

Therefore, a rule like "allowed to run tool X with admin rights" is usually too broad. The question to ask is:

> Across all inputs controllable by the grantee, what can this tool do under the privileged identity?

Effective scope includes indirect privileges. If a user may reload a privileged service's configuration while also able to edit configuration capable of loading code, the "reload" permission can become a path to privileged code execution.

### 3.2. What an operation contract needs

Instead of offering a free-form command line, define a narrow business action:

```text
Action name: service.reload
Inputs: service_id, environment, change_id
Targets: resources fetched from server-side managed inventory
Execution identity: identity dedicated to the operation
Preconditions: active JIT access; valid change; approved targets
Postconditions: record reload result and check status per workflow
Outputs: filtered results, returning no credentials or secret content
```

This contract does not mean the operation is always safe. Reloading can still cause disruption if configuration is faulty. The workflow must define configuration checks, impact thresholds, stop conditions, and recovery options suited to the service.

### 3.3. Components that form command scope

| Component | Controlled design | Example risk if omitted |
| --- | --- | --- |
| Program | Specify program and trusted install source | Searching for binary via user-modifiable search path |
| Action | A finite set of business actions | Allowing all subcommands of an admin tool |
| Parameters | Data type, value set, length, and valid relationships | Adding plugin-load flags or selecting arbitrary config files |
| Target | Resource ID resolved and checked server-side | Changing hostname to affect another system |
| Identity | Least privilege on OS or platform | All operations run under a full-privilege account |
| Environment | Controlled working directory, env vars, and configs | Loading libraries or init files from writable locations |
| Dependencies | Protected scripts, configs, binaries, and libraries | Modifying a script and waiting for privileged executor to invoke it |
| Output | Necessary fields filtered | Reading tokens in logs or diagnostics |
| Lifecycle | Limits on duration, attempts, and cancellation | Access expired yet new operations can still be started |

## 4. End-to-end example: reloading a service configuration

### 4.1. Operational requirement

The on-call team needs to reload `edge-proxy` configuration on the hosts listed in change ticket `CHG-1042`. On-call staff do not need to edit system configs, create accounts, install software, or open an admin shell.

Assumptions of the example:

- Configuration has already been checked and deployed through a separate approved workflow.
- The resource inventory accurately maps service, environment, and related hosts.
- On-call staff have no direct path to extract the executor's credentials.
- Binaries, service configs, and execution dependencies cannot be modified by on-call staff using standard permissions or other roles they hold.
- Policy restricts accepting new operations only while JIT access is valid; in-flight operations follow separate lifecycle rules.

These assumptions must be verified during deployment. If they do not hold, limits at the command-invocation UI layer will be insufficient.

### 4.2. Request interface

The following example is a **self-defined illustrative interface**, not an off-the-shelf PAM tool and not a directly runnable command:

```text
pamctl service reload \
  --service edge-proxy \
  --environment production \
  --change CHG-1042
```

The interface does not accept `--command`, `--shell`, executable paths, execution accounts, or arbitrary flags forwarded to the underlying program. Requesters only select the business fields modeled by policy.

Ticket `CHG-1042` is not proof of approval simply because it appears on the command line. The server must query a trusted change source and check requester, action, resource, approval status, and effective time.

### 4.3. Illustrative policy

The YAML structure below only expresses the concept. It is not a vendor's configuration syntax or a complete deployment config.

```yaml
policy_id: edge-proxy-reload-v1
request_schema:
  action:
    enum: [service.reload]
  service_id:
    enum: [edge-proxy]
  environment:
    enum: [production]
  change_id:
    type: string
    max_length: 64
  reject_unknown_fields: true

subject:
  required_group: platform-oncall
  authentication: approved-strong-authentication

jit:
  required: true
  max_activation_minutes: 15

approval:
  source: trusted-change-system
  bind_to: [subject_id, action, service_id, target_ids, time_window]
  requester_cannot_approve_own_request: true

targets:
  source: managed-inventory
  require_change_target_match: true
  max_targets_per_request: 2

execution:
  operation: fixed-service-reload-adapter
  identity: dedicated-service-reload-identity
  accept_raw_command: false
  accept_environment_overrides: false
  timeout_seconds: 30
  max_concurrent_targets: 1
  max_attempts_per_activation: 1

audit:
  require_durable_start_record: true
  output_profile: sanitized-operation-result
```

A group list does not replace identity checks. Similarly, limiting two targets per request does not prevent splitting into multiple requests; add quotas per activation or change ticket if the goal is to cap total blast radius.

The execution identity must possess the required capabilities on the target system. Naming an account `dedicated-service-reload-identity` does not automatically create least privilege. If the platform cannot grant permissions as granularly as desired, the executor may have to hold broader privileges; it then becomes a critical trusted component needing isolation and commensurate protection.

### 4.4. Decision and execution flow

```mermaid
sequenceDiagram
    participant U as On-call operator
    participant P as PAM portal
    participant D as Policy decision engine
    participant C as Approval & inventory source
    participant E as Privileged executor
    participant A as Evidence store
    U->>P: Request service.reload
    P->>D: Authenticated identity & structured request
    D->>C: Cross-check change, targets & time
    C-->>D: Trusted context
    D-->>P: Allow or deny per policy
    P->>E: Request bound to decision
    E->>E: Check validity & preconditions
    E->>A: Durably record start event
    A-->>E: Storage ack
    E->>E: Run fixed operation & check outcome
    E->>A: Record outcome with correlation ID
    E-->>U: Return filtered result
```

The diagram shows the permitted branch. If checks fail or the start event cannot be persisted per the example's policy, the system does not launch the privileged operation.

The executor must verify request origin, integrity, and decision bindings. Never trust an `allowed: true` field sent from the client side. If execution tickets are used, tickets must be protected, time-bounded, bound to specific actions and targets, and safeguarded against replay outside policy.

## 5. Parameter control and preventing privilege expansion

### 5.1. Do not concatenate strings to build shell commands

Dangerous pseudocode pattern:

```text
run_as_privileged("service-tool reload " + user_input)
```

If this string is interpreted by a shell, input can become control syntax or an injected command. Even without a shell, input starting with a hyphen may still be parsed by the target program as an option flag.

Better design pattern:

```text
request = parse_strict_schema(input)
subject = authenticated_subject_from_session()
context = load_trusted_context(subject, request.change_id)

validate_business_fields(request)
targets = resolve_targets_from_inventory(request, context)
decision = authorize(subject, request, targets, context)
require(decision.is_allowed)

invoke_protected_adapter(
    operation = FIXED_RELOAD_OPERATION,
    service = SERVICE_MAP[request.service_id],
    targets = targets,
    authorization = decision
)
```

Inside the adapter, if spawning a process is necessary, invoke a fixed program with an argument array constructed from validated data, without a shell and without forwarding extra options. Understand the target program's parser: an argument array avoids shell interpretation, but does not inherently prevent flag abuse, arbitrary file reads, or hazardous built-in program features.

### 5.2. Validate semantics, not just shape

An alphanumeric service ID can still point to an out-of-scope service. A properly formatted change ticket ID can still be closed. A valid address can still belong to another system.

Check simultaneously:

1. **Syntax:** correct type, length, encoding, and required character set; reject unknown fields or duplicate parameters with ambiguous handling.
2. **Semantics:** values exist, belong to the allowed set, and make sense in the business domain.
3. **Relationships:** requester, action, environment, target set, and approval must align.
4. **Timing:** permissions, approval, and resource state remain valid right before the sensitive action.

Parse input once using consistent rules and use the exact same validated representation in both decision and execution. If two components decode or normalize differently, a request could be approved under one meaning and executed under another.

### 5.3. Mutable paths, configurations, and resources

Prefer server-mapped resource IDs over accepting free-form paths. When an operation must handle files, policy must define root directory, ownership, symbolic links, mount points, and potential file replacement between check time and use time.

Checking whether a string starts with a directory path does not prove the final file lies within the allowed scope. Where supported by the platform, use methods that open and operate on an already-verified resource without reopening a path that could change after verification. Specific implementation depends on the OS and APIs used.

In the service reload example, the protected scope includes service definitions, executables, startup scripts, configurations, plugins, and their containing directories. Write permission elsewhere can defeat the current command restriction.

## 6. Enforcement points must be real privilege boundaries

An implementation typically has two logical roles:

- **Policy decision point:** answers whether the subject may perform this action on these targets in the current context.
- **Policy enforcement point:** performs the action only after verifying the decision and actual conditions.

The two roles can live in the same component or separate services. What matters is that every path to special privilege must undergo equivalent control.

### 6.1. Avoiding bypass paths

If on-call staff can still log in via a shared admin account, retrieve a privileged SSH key, or call the target API directly using a broad token, a just-enough command portal cannot block those paths. Inventory and narrow existing access paths.

The executor's credentials should be supplied through an appropriate secrets management mechanism, such as a vault or workload identity. Do not return credentials to callers; do not embed them in source code, exposed command lines, or logs. Credential rotation and revocation must match target system capabilities and operational workflows.

### 6.2. Protecting the executor itself

Users permitted only to invoke operations must not be able to modify adapters, policies, target inventories, or audit logs. Permissions to update these components must be separated from operational access and placed under change control.

Attributes needing protection include:

- Deployment source and version of the executing program.
- Write permissions on files, parent directories, configurations, and dependencies.
- Environment variables, working directory, binary search paths, and plugin loading mechanisms.
- Communication channels among PAM portal, decision engine, executor, and target systems.
- Ability to verify the currently enforced policy against the approved version.

In Windows environments, an administration endpoint with a restricted operation set can serve this goal; in Unix environments, a privileged wrapper or narrow delegation mechanism can be used. Regardless of platform, tools capable of invoking shells, running arbitrary scripts, or altering execution configs must be analyzed as privilege-escalation paths. Security cannot be inferred solely from a mechanism's name.

## 7. Time constraints and operation lifecycle

A 15-minute activation does not mean all processes automatically terminate after 15 minutes. Request acceptance time, start time, and handling of running work must each be specified.

For this example, one can choose:

- Accept and start operations only while JIT access is active.
- Requests sitting in a queue must be re-checked right before starting.
- Each target has a 30-second timeout; if exceeded, stop waiting and query target state per workflow.
- When access is revoked, do not start operations on subsequent targets; handle already-started operations according to the platform's safe cancellation capabilities.
- Never auto-escalate privileges, extend sessions, or fall back to a shell when an operation fails.

Canceling a process on the executor side does not always cancel effects already sent to the target host. Losing connectivity does not prove the operation did not occur. Record an `unknown` state when outcome is unconfirmed, reconcile actual state, and only then decide on retries.

Reload commands are not inherently safe to repeat either. Use unique request IDs, deduplication, and explicit retry rules. If permission was granted for a single execution, a retry must not silently turn into a second execution outside the approved scope.

## 8. Logs, outputs, and audit evidence

Logs must help answer: **who requested, what was approved, what was affected, under which identity, when, and what actually happened**.

An illustrative event:

```json
{
  "event_type": "privileged_operation_finished",
  "request_id": "REQ-7102",
  "activation_id": "ACT-5021",
  "subject_id": "user:oncall-17",
  "executor_identity": "service:reload-adapter",
  "action": "service.reload",
  "service_id": "edge-proxy",
  "environment": "production",
  "target_id": "asset:proxy-02",
  "change_id": "CHG-1042",
  "policy_version": "edge-proxy-reload-v1",
  "adapter_version": "reload-adapter-v3",
  "authorization_decision": "allow",
  "started_at": "2026-11-26T02:10:00Z",
  "finished_at": "2026-11-26T02:10:03Z",
  "execution_result": "accepted",
  "post_check": "healthy",
  "output_profile": "sanitized-operation-result"
}
```

This is hypothetical data. In real deployments, start, finish, and denial events are needed, correlated with the approval source and records on target systems. A success exit code or `accepted` status only reflects one step; health checks and service behavior provide additional evidence of operational outcomes.

Evidence must be stored where operators cannot arbitrarily modify or delete it, with access controls, time synchronization, and appropriate retention policies. A single hash is insufficient to prove completeness of an entire event chain if an attacker can delete both records and hashes.

Command output is also a privilege channel. Return only information needed for the task; filter tokens, passwords, connection strings, and sensitive data. Limit output size and formatting to avoid safely/dangerously injecting untrusted content into terminals or log viewers.

For structured tasks, operation logs are often more useful than session video alone. Where interactive sessions exist, monitoring and session recording can add context, but do not replace command-restriction policies or events from target systems.

## 9. Privilege boundary test matrix

Testing must prove both sides: valid tasks run and out-of-scope variants are blocked. The table below is a test plan for an authorized lab environment, not test results from a deployed system.

| Scenario | Expected outcome | Evidence to observe |
| --- | --- | --- |
| Valid operator, valid change, right service and target | Executes within approved limits | Allow decision, start record, outcome on target |
| Right group but JIT not activated | Denied before execution | Denial reason, no effect on target |
| Well-formed change ticket that is closed | Denied | Change-source reconciliation result |
| Changing environment or picking asset outside ticket | Denied | Scope mismatch, adapter not called on foreign target |
| Sending extra field specifying shell, executable, or run-as identity | Denied by schema | Sanitized invalid-input record |
| Sending string with control syntax or out-of-set flags | Input rejected | No shell command built, no flags forwarded |
| Calling execution API directly bypassing UI | Still requires authn and authz | Decision at enforcement point |
| Tampering with or replaying execution ticket | Denied by integrity and anti-replay mechanism | Invalid or already-used ticket event |
| Access expires while request is in queue | Does not launch | Re-check decision at start time |
| Attempting to modify adapter, service definition, or dependencies | Blocked by platform permissions | File permissions and corresponding access events |
| Resending request after disconnect | Reconciles before re-executing | Request ID, query result, and retry decision |
| Audit store fails to confirm start event persistence | Does not launch per example policy | Alert and audit-channel error record |
| One target succeeds, one target indeterminate | Returns separate per-target outcomes | Does not collapse all into success |
| Output contains secret data in test environment | Filtered before return and storage | Filtered record, no test secrets leaked |

Also test revocation effectiveness, concurrency limits, and total execution counts. Testing directly against enforcement points catches cases where the UI blocks properly while the API still lets requests through.

## 10. Applying to service accounts and automation

A pipeline or scheduled job can also require privileged operations. The principles stay the same, except the subject is a workload identity rather than an interactive human user.

For example, a deployment pipeline may only call `service.reload` after configuration has been approved. Policy must bind workload identity, trusted pipeline source, artifact version, and approved target set. Never trust a `pipeline_id` field self-reported by an arbitrary client.

Standing privileges of service accounts must be inventoried. Prefer time-bounded permissions or short-lived credentials if supported; manage rotation and revocation when long-lived credentials must be used. Do not let a pipeline that only needs to reload a service hold an infrastructure-wide admin token.

When automation chains across multiple services, delegated identity and scope must be propagated through trusted mechanisms. An intermediary service must not use its own broad permissions to do whatever a caller asks. It must still verify the caller is authorized to request that exact action and target.

## 11. Common design mistakes

| Design | Why the boundary is weak | Improvement direction |
| --- | --- | --- |
| Allowing all commands sharing a prefix | Fails to model parser, parameters, and features fully | Use schema-backed actions, value sets, and fixed adapters |
| Blocking only a few dangerous keywords | Easy to miss alternative representations or execution paths | Permit only required inputs and eliminate free-form commands |
| Allowing script execution where caller can edit script | Effective permission becomes arbitrary code execution | Protect files, directories, and release workflows |
| Allowing config edits followed by reloading privileged service | Config may control code loaded or resources accessed | Analyze config semantics and separate change permissions |
| Checking only on client side | Server API can be called directly | Validate at every entry point and enforcement point |
| Granting a shell so on-call staff can debug errors | Vastly expands approved scope | Provide narrow diagnostic tasks or separate escalation workflows |
| Sharing execution identity and losing caller trail | Hard to attribute responsibility and investigate | Preserve links across subject, activation, request, and target |
| Treating read-only access as harmless | Can read secrets or sensitive data | Restrict data sources, readable fields, and output |
| Auto-retrying upon timeout | Can repeat an effect that already happened | Reconcile state and apply anti-replay rules |
| Emergency exceptions becoming standing access | Loses boundaries of normal tasks | Manage break-glass separately with expiration and post-event review |

Break-glass is a controlled exception path, not a flag allowing arbitrary policy bypass. Activation must identify the user, scope, expiration, and evidence for post-incident review.

## 12. Design exercise

Suppose the operations team needs three capabilities: viewing service health, reloading approved configurations, and reading partial logs for diagnostics.

### Step 1: Write three separate contracts

Do not bundle into "service admin access". Define for each action: calling identity, inputs, resources, timing, preconditions, return values, and permitted effects.

One option:

| Action | Required inputs | Specific limits |
| --- | --- | --- |
| `service.health.read` | Service ID, environment | Only defined health metrics |
| `service.reload` | Service ID, environment, change ticket | JIT, approval, targets, and execution quotas |
| `service.logs.read` | Service ID, time range, log level | Time range, line count, and secret filtering |

### Step 2: List indirect permissions

Check whether callers can edit configs, scripts, binaries, plugins, inventory sources, or policies. Check whether log output leaks credentials that bypass the PAM portal. Assess aggregate permissions across multiple roles rather than viewing each role as if it existed in isolation.

### Step 3: Describe the enforcement mechanism

Trace the path from identity to resource. At each point, note which data is caller-controlled, which comes from trusted sources, and which component holds special privilege. Mark authentication, authorization decision, and enforcement locations.

### Step 4: Define evidence and test cases

Select fields sufficient to connect caller to target impact. Write at least one valid case and one out-of-bounds case for each constraint. Add cases for expiration, revocation, disconnection, and partial success.

### Design completion criteria

The design is ready for review when every operation has an explicit scope, callers cannot convert it into arbitrary commands, indirect privileges have been analyzed, and both access decisions and operational outcomes can be verified. If a direct full-privilege account is still needed for routine work, identify the missing task and design an appropriate contract for it.

## 13. Self-check questions

**1. If you have JIT access for five minutes, do you still need command restrictions?**  
Yes. JIT limits time; within that interval, broad privileges still permit many out-of-task impacts. Both actions and resources must be restricted.

**2. Is invoking a program with an argument array safe enough?**  
No. This avoids a shell-interpretation layer, yet the program can still accept dangerous flags or access out-of-scope resources. Parameter semantics and permitted features must be controlled.

**3. Why protect configuration files when only granting permission to reload a service?**  
If configuration controls loaded code, executable paths, or sensitive resources, someone able to edit configs can combine that permission with the reload operation to escalate privileges.

**4. Can a timeout be treated as a failed operation and immediately re-run?**  
No. The operation may already have occurred on the target system. Record an indeterminate outcome, reconcile state, and apply retry rules.

**5. Is storing session video alone enough for auditing?**  
No. Identity, approval, policy version, request, execution identity, resource, and outcome must be linked. Video can add context for interactive sessions.

Just-enough command has value when boundaries are enforced end-to-end from request to actual impact. A narrow task, granted at the right time, exposing no credentials, and leaving clear evidence enables PAM to serve operations, auditing, and incident response under one least-privilege model.
