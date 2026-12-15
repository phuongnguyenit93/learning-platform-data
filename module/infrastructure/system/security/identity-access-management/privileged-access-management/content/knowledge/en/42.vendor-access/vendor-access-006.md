# Vendor command restriction

## 1. Objective of command restriction for vendors

A vendor may need system maintenance access without the enterprise handing over full administrative rights. For example, a vendor engineer is allowed to view status and restart a metrics-collection service on two hosts of a pipeline, yet must not modify accounts, read business data, or alter logging configuration.

**Vendor command restriction** is the set of controls constraining which operations an external identity may perform, on the exact resources, during the exact approved timeframe and conditions. In Privileged Access Management (PAM), this is how access shifts from "sign into a server" to "perform a specific maintenance task".

Command restriction is not merely a list of program names. An authorization decision must evaluate the user, the privileged identity used, the target host, the program or API, parameters, execution context, and session validity. The same executable may be safe in status-reading mode yet allow full system changes with different flags.

After this lesson, learners should be able to:

- Translate a vendor support request into explicit permitted and prohibited operations.
- Distinguish controls at the PAM gateway from controls at the target host or service.
- Design task-based allowlists, constrain parameters, and recognize privilege-escape paths.
- Combine command restriction with JIT, JEA, vaulting, revocation, and audit evidence.
- Build tests covering permitted actions, denied actions, and control-component failures.

## 2. Sample problem: supporting a metrics-collection agent

An enterprise hires Acme to maintain the `acme-collector` software. Within a 30-minute support window, the designated engineer needs to inspect the agent and restart it when it disconnects. Approved scope covers `collector-01` and `collector-02` in production.

A request like "grant SSH to fix the agent" is insufficient input for policy. It does not specify what must be read, what may be changed, or how far impact extends. Task descriptions should be concrete:

| Business need | Grantable operation | Constraints to enforce |
|---|---|---|
| Check whether agent is running | Read `acme-collector` status | Specific service only, two approved hosts only |
| Inspect recent error causes | Read at most 200 selected diagnostic events | Agent log source only; no arbitrary file paths |
| Recover the agent | Request agent restart | Inside JIT window only; rate and attempt limits |
| Verify post-restart health | Read health check output | No arbitrary URL or endpoint input |
| Edit system files or install packages | Not granted in this support engagement | Requires a separate change workflow if needed |

The goal is not finding a way to permit everything the vendor could possibly do. The goal is identifying the smallest set of operations sufficient to complete the approved work, while verifying whether those privileges genuinely hold inside the target environment.

If the agent needs a new configuration, the current restart policy does not automatically expand into config-modification rights. The internal team must review the change request, config contents, and deployment method before granting extra tasks.

## 3. The unit of authorization should be a meaningful operation

Three common levels appear when describing privileges:

1. **System entry access:** the vendor can SSH or RDP to a host.
2. **Program execution access:** the vendor can run certain executables or cmdlets.
3. **Operation execution access:** the vendor can view status or restart a specific service with constrained parameters.

The third level expresses business intent most clearly. Programs or APIs are how that operation is implemented, and should not become unintended broad privileges.

For instance, "allowed to run the service management tool" is broader than "allowed to read `acme-collector` status". A service management tool often has capabilities like stopping other services, changing startup modes, or operating against remote hosts. Checking only the program name misses these distinctions.

An authorization request can be represented as:

```text
Subject:     authenticated vendor identity
Action:      collector.status | collector.logs.read | collector.restart
Resource:    collector-01/acme-collector or collector-02/acme-collector
Constraints: environment, timeframe, parameters, attempt limits
Context:     PAM session, ticket, approval, and policy version
```

A generalized decision model:

```text
ALLOW = valid_identity
        AND active_session
        AND active_approval
        AND action_in_allowlist
        AND resource_in_scope
        AND valid_parameters
        AND enforcement_point_conditions_met
```

This is a conceptual model, not configuration syntax for a PAM product. Whether a product supports each attribute must be verified during deployment.

## 4. Where enforcement lives determines protective scope

A PAM gateway can authenticate vendors, accept approvals, issue sessions, and record activity. Yet the target host is where actions produce real impact. Design must identify which component holds authority to block execution, rather than merely observing the session.

```mermaid
flowchart LR
    V[Vendor identity] --> P[PAM gateway and session policy]
    P --> E[Task enforcement point on target]
    E --> S[Authorized service]
    P --> A[Access decision logs]
    E --> A
    S --> A
```

In this model, the PAM gateway binds the user and session, while the target-side enforcement point restricts tasks and resources. Both layers must share the same authorization context or maintain a trustworthy linkage mechanism.

### 4.1. Terminal content filtering has limits

A component seeing only text typed into a terminal does not automatically understand full execution behavior. Interpretation depends on the shell, environment variables, invoked programs, and child processes. Operations can also arrive via automated clients, APIs, or file transfer channels rather than interactive keystrokes.

Therefore, blocked-string lists or screen recordings are insufficient to prove all out-of-policy operations are prevented. If a solution claims command-blocking capability, clarify which channels it inspects, whether checks happen pre- or post-execution, and whether it governs arguments and child processes.

### 4.2. Actual privileges of the target account

If the target account can spawn an unrestricted admin shell, alter authorization mechanisms, or edit the policy enforcement program, an external narrow command list may no longer provide a strong boundary.

A privilege boundary is only trustworthy when the vendor cannot rewrite it using already granted privileges. Combine:

- A target account with minimal baseline rights.
- Task execution mechanisms administered internally and unmodifiable by the vendor.
- Restrictions on direct connections bypassing the approved workflow.
- Controls over child processes, files, networks, or APIs per platform capabilities.
- Multi-layer logs to correlate identity, request, and actual impact.

Never claim "can only run three commands" if the vendor can still use the same credential to log in over another channel with broader rights.

## 5. Task-based allowlists and the role of denylists

An allowlist starts from explicitly granted operations; anything undescribed is denied. A denylist starts from a broad privilege set and subtracts known unwanted behaviors.

For external special privileges, allowlists are generally suited to express bounded support scope. Denylists can add alerting or defense-in-depth, yet struggle to enumerate every way different tools achieve the same outcome.

| Specification style | Strength | What to check |
|---|---|---|
| Command name or text string | Easy to understand initially | May ignore arguments, paths, shells, and other channels |
| Executable with exact argument set | Clearer about allowed behavior | Must protect the executable, environment, and referenced resources |
| Pre-defined task with typed parameters | Closely aligned with business need, reduces freeform input | Requires designing and maintaining the task execution component |
| API with action/resource authorization | Can constrain specific actions and objects | Must check token rights, backend, and asynchronous tasks |

A denylist "forbidding file deletion" still fails if the vendor can edit a configuration causing the service to purge data later. Boundaries must tie to impact and resources, not merely recognizable keywords.

Default-deny must also apply when the evaluator cannot parse a request. If parameters fail parsing, policy cannot be located, or the resource cannot be resolved, the system must never fall back to permissive mode to keep support moving.

## 6. Parameter constraints are part of authorization

Suppose the system grants `collector.logs.read`. If the task accepts an arbitrary file path, it can become a mechanism to read files the vendor is unauthorized to access. If a task accepts an arbitrary URL, it can trigger out-of-scope network traffic.

Inputs must be constrained according to the task's semantics:

| Parameter | Sample type and constraint | Reason |
|---|---|---|
| `target` | One of the two approved resource IDs | Do not accept arbitrary hostnames, IPs, or machine names |
| `action` | One value from a fixed enumeration | Do not accept scripts or freeform command lines |
| `lines` | Integer from 1 to 200 | Bound returned log volume and processing cost |
| `reason` | Length-bounded descriptive text | Used for audit evidence; never interpolated into executed commands |
| `ticket` | System-verified reference ID | Never treat a client-supplied ticket string as proof of approval |

Syntax validation does not replace authorization checks. A properly formatted host ID belonging to a different environment must still be denied. A valid integer exceeding the restart quota must still be rejected.

Separate vendor-supplied inputs from system-trusted data:

```text
Vendor supplies:  action, target, constrained diagnostic parameters
PAM supplies:     authenticated identity, session_id, approval_id
Target looks up:  real resource, task privileges, policy state
```

The vendor must never supply `approved=true` or attach an administrative role in a payload to manufacture authorization.

### 6.1. Do not concatenate strings into shell commands

A task adapter should translate an action into a predefined call, with validated parameters passed as data. Never concatenate inputs into a shell string for re-interpretation.

The pseudocode below illustrates the design pattern, not production-ready code:

```text
handle(authenticated_session, request):
    grant = load_server_side_grant(authenticated_session.id)
    require_grant_active(grant)
    require_target_in_grant(request.target, grant)

    match request.action:
        "collector.status":
            require_no_extra_fields(request, [action, target])
            return target_adapter.read_collector_status(request.target)

        "collector.logs.read":
            require_no_extra_fields(request, [action, target, lines])
            count = require_integer_in_range(request.lines, 1, 200)
            return target_adapter.read_selected_collector_events(
                request.target, count
            )

        "collector.restart":
            require_no_extra_fields(request, [action, target])
            require_change_approval(grant)
            require_restart_budget_available(grant, request.target)
            return target_adapter.restart_fixed_collector(request.target)

        otherwise:
            deny("ACTION_NOT_GRANTED")
```

Adapter functions must themselves be tightly controlled: they take no extra service names, executables, scripts, or paths from the client. Safe parameter passing does not by itself make an overly privileged API appropriate; the backend must still be scoped to the exact resource and operation.

### 6.2. Execution context must remain stable

Even when arguments are bounded, behavior can shift depending on the resolved executable, working directory, environment variables, config files, or loaded extensions. Resolve executables and execution contexts from internally managed configuration.

The vendor should not have rights to replace task files, libraries loaded by tasks, or configs dictating what a task executes. If the vendor can edit the very service binary that runs with high privilege upon restart, restart rights indirectly become arbitrary code execution under vendor control.

## 7. Privilege-escalation paths to recognize

A familiar command name does not equal a narrow capability. When evaluating an allowlist, examine full functionality and every object the operation can touch.

### 7.1. Tools capable of executing other content

Shells, interpreters, package managers, task runners, and certain diagnostic tools can execute arbitrary content. Granting such a tool with freeform input makes the "allowed only that tool" boundary nearly as broad as a general-purpose programming or admin session.

Some editors, pagers, or interactive TUIs also provide subshell escapes. Permitting them inside privileged sessions must rest on actual behavior and configuration, not labels like "viewer only".

Solutions include providing non-interactive output, exporting curated reports, or wrapping into fixed-input tasks. If a general-purpose tool must still be provided, re-evaluate the privilege level of the account running it.

### 7.2. Parameters that switch targets or modes

An administrative tool may accept service names, remote hosts, config files, or plugins. A status-reading task is only safe if the vendor cannot switch targets to another service or invoke a state-changing mode.

Using broad wildcards for parameters easily over-provisions. For example, a generic resource naming prefix might encompass both test and sensitive production assets. Policy should reference an approved resource set and validate mappings server-side.

### 7.3. Files, links, and post-check modifications

If a task accepts files, validating a path string does not prove the actual file is in scope. Inspect which file the OS actually opens, ownership, symlinks, race swaps between check and use, and vendor write permissions on parent directories.

This is the **time of check/time of use (TOCTOU)** problem: the checked object and the used object may no longer match. Mitigations depend on the platform; better yet, avoid letting the vendor pick paths when a task only needs one fixed data source.

### 7.4. Child processes, queues, and scheduled jobs

Blocking an initial request does not cover downstream effects. A tool can spawn child processes, enqueue work, or register scheduled tasks to run after the session closes.

Design must distinguish:

- Right to submit a new task.
- Right to execute a queued task.
- How running tasks are handled when privileges revoke.
- Right to create persistent configuration causing post-session execution.

Session expiration policies do not automatically roll back persistent changes written to the system. Therefore, never grant rights to create schedules or alter long-lived execution mechanisms unless included in approved work.

### 7.5. Non-terminal channels

File transfer, connection forwarding, GUI tools, admin APIs, or shared accounts can create alternate avenues. A video-recorded session does not guarantee all those channels are controlled.

For GUI sessions, "allowed commands" must translate into application permissions, resource permissions, or pre-exposed actions. Telling a vendor "only click this button" is a procedural instruction, not an enforced technical boundary.

## 8. Combining JIT, JEA, and vaulted accounts

These three layers solve different problems:

| Control layer | Core question | Example in agent scenario |
|---|---|---|
| JIT — Just-in-Time | When are privileges active? | Only within the 30-minute support window |
| JEA — Just Enough Administration | Which operations may execute? | View status, read curated logs, restart exact agent |
| Vault and credential management | How is the target identity used and protected? | Broker uses managed credentials; vendor never needs long-term secrets |
| Session monitoring | Who requested and performed what? | Correlate vendor identity with request and outcomes |

Broad privilege lasting 30 minutes is still broad privilege. A narrow task lasting indefinitely still carries cumulative risk. Combine time limits with capability limits.

For vaulted accounts, hiding the password from the vendor eliminates one credential leak vector, yet leaves session capabilities intact. If the broker still provides a full admin shell, the vendor exercises broad powers throughout the session without knowing the password.

Post-session credential rotation also does not replace session revocation. Already authenticated connections or accepted tasks may survive depending on target mechanics. Closure workflows must verify grants, sessions, tokens, open connections, and spawned tasks.

### 8.1. Do not use one profile for all vendors

A profile must bind to a specific support role and system. An agent maintenance vendor does not inherently gain database or network management access. Engineers from the same company also do not inherently share the same approvals.

Map authenticated individual identities to grants and target accounts. Where a shared target account is forced by technical constraints, maintain correlation between each action and the real human inside the PAM session, while evaluating the risk of concurrent sessions interfering with one another.

## 9. Sample task-based policy

The sample below is an **illustrative design artifact**, not a schema for any PAM, sudo, or JEA product. All resource names, ticket IDs, and session IDs are synthetic data.

```yaml
policy_id: vendor-acme-collector-support
policy_version: 3
default_decision: deny

subject_scope:
  vendor_org: acme-support
  role: collector-support-engineer
  require_named_identity: true

resource_scope:
  environment: production
  target_ids:
    - collector-01
    - collector-02
  service_id: acme-collector

grant_requirements:
  require_active_approval: true
  maximum_window_minutes: 30
  require_managed_session: true

operations:
  collector.status:
    parameters: none
  collector.logs.read:
    parameters:
      lines:
        type: integer
        minimum: 1
        maximum: 200
  collector.restart:
    parameters: none
    require_change_approval: true
    maximum_attempts_per_target_per_grant: 2

execution_requirements:
  generic_shell: false
  arbitrary_file_transfer: false
  arbitrary_network_forwarding: false
  vendor_may_modify_task_definition: false

audit_requirements:
  record_authorization_decision: true
  record_operation_result: true
  correlate_session_and_target_events: true
```

Every attribute must have a matching enforcement point. If the adapter does not track restart counts, `maximum_attempts_per_target_per_grant` is merely paper intent. If the gateway cannot govern an auxiliary channel, setting an attribute to `false` does not make that channel vanish.

Attempt quotas must be updated atomically so two concurrent requests cannot both pass checks and execute together. Specify handling for retries, duplicate submissions, and cases where a task was accepted but the client missed the response. For state-changing operations, use request IDs to recognize retries and avoid unintended duplicate execution.

## 10. Applying across system types

### 10.1. Linux or Unix hosts

Distinguish login privileges, program execution privileges, and privilege escalation. A low-privilege login account can be granted a narrow set of privileged tasks via a target-enforced mechanism.

When using `sudo` or equivalents, verify exact binaries, arguments, run-as users, environment variables, and write permissions on every related component. Allowing a script editable by the vendor fails to build a trusted boundary, even if the script path sits in an allowlist.

Do not treat granting a privileged shell via an "allowed" wrapper command as task restriction. If the job only needs an agent restart, the target mechanism should express that exact action without taking arbitrary commands from the vendor.

### 10.2. Windows hosts

In Windows environments, task-constrained management endpoints—such as a fitting JEA endpoint—can be designed. Verify commands/cmdlets, parameters, managed objects, and backend execution identities.

A cmdlet name appearing in an allowlist does not prove every parameter combination is safe. Capabilities such as running arbitrary scripts, remote operations, or invoking external programs must be assessed against the endpoint's actual permissions.

If the vendor uses RDP with a broad admin account, documentation stating "use only the Services snap-in" does not restrict the account's other capabilities. Enforce approved scope through real permissions or application controls.

### 10.3. Network devices and specialized management tools

Some platforms support command- or command-set-based authorization. Check operating modes, configuration contexts, arguments, and indirect operations like altering authentication policies or exporting sensitive configurations.

Do not assume every vendor's command-authorization parser parses identically or at equal granularity. Test policies on the exact target platform and operating configuration.

### 10.4. Cloud, Kubernetes, and APIs

When actions go through APIs, appropriate boundaries are typically action/verb paired with resource, namespace, project, or tenant. Restricting client CLI wrappers while issuing a broad API token leaves out-of-scope access exposed.

For instance, needing to read workload status does not inherently include exec-ing inside the workload, creating new workloads, or modifying its identity. Evaluate permissions that enable indirect execution, rather than checking only the specific CLI call the vendor intends to run.

Similarly, permission to trigger an automation job depends on the job's contents, version, parameters, and run-as identity. A benign-sounding job name is insufficient proof of actual privilege scope.

## 11. Managing exceptions when vendors need new operations

During a support session, a vendor may discover the current task set is insufficient. Exception workflows should keep work moving while preserving scope and accountability.

An appropriate flow includes:

1. Vendor states the missing diagnostic, needed task, and affected resources.
2. System owner evaluates impact, accessible data, and narrower alternatives.
3. Authorized approver approves the exact privilege change for a bounded time.
4. Administration team updates a controlled profile or issues a new grant with an explicit policy version.
5. Verify new privilege effect and revoke exception rights once work ends.

Never turn an extra log-reading request into full admin privileges merely to save configuration time. Internal staff can execute one-off steps and share vetted output if that satisfies the need.

Emergency privileges require a separate mechanism with an accountable owner, lifetime, evidence, and post-use review. If general admin access must be granted in an approved emergency, record that true privilege level; never portray the session as still tightly bound to the initial three tasks.

## 12. Revoking privileges and ending sessions

Revocation is more than flipping an "Allow" switch at the portal. Identify every layer that may retain authorization state:

| Layer | What to check upon revocation |
|---|---|
| Grant / approval | Block new requests against the revoked grant |
| PAM session | Terminate or lock sessions per defined procedure |
| Token or credential | Revoke or rotate per target mechanism |
| Open connections | Verify whether they remain usable after credential changes |
| Queued tasks | Decide whether to cancel or re-check authorization before execution |
| Running tasks | Define whether to stop, finish safely, or hand over internally |
| Persistent changes | Verify no out-of-scope accounts, schedules, or configs remain |

Not every task should be killed immediately upon session expiration. Abruptly halting a maintenance operation can leave an inconsistent state. Policy must define upfront whether expiration blocks new requests, cancels queued tasks, or stops running tasks, along with safe handling for each operation type.

Privileges must be checked at the time matching their impact. For queued tasks, checking at submission time can be insufficient if the grant is revoked before execution begins. Re-checking and passing authorization context must be performed by trusted systems.

Support closure requires a business outcome: whether the agent recovered, which actions ran, whether any exception privileges remain open, and who takes handover if the issue persists.

## 13. Audit evidence: decisions and effects must connect

Session recordings are useful, yet do not replace authorization decision logs and target-side outcomes. Sound evidence answers: who requested, under what authority, what the system decided, and what actually happened.

An illustrative event:

```json
{
  "event_id": "evt-demo-1042",
  "session_id": "pam-demo-208",
  "request_id": "req-demo-771",
  "subject_id": "vendor-engineer-demo",
  "vendor_org": "acme-support",
  "approval_id": "approval-demo-92",
  "ticket_id": "SUP-DEMO-314",
  "policy_id": "vendor-acme-collector-support",
  "policy_version": 3,
  "target_id": "collector-01",
  "action": "collector.restart",
  "decision": "ALLOW",
  "execution_state": "COMPLETED",
  "result_code": "SERVICE_HEALTHY",
  "parameters_profile": "fixed-service-no-freeform-command"
}
```

In real systems, add timestamps, event origin, and suitable integrity metadata. `ALLOW` does not mean the task succeeded. A request may be permitted yet fail during execution, or be accepted and still running. Logs should distinguish these phases.

Logs and diagnostic output can contain sensitive data. Never place passwords, private keys, tokens, or secrets inside arguments, ticket descriptions, or events. Output filtering must match source data; never assume all secrets will be accurately redacted simply because the session is recorded.

Permissions to read and delete evidence must be separated from vendor support privileges. A user permitted to run tasks must not be able to edit the logs proving those tasks occurred.

If policy mandates logging decisions prior to execution, define behavior when the evidence store is unavailable. Protected local buffering may be used if designed; never silently drop logs and continue granting privileged operations. That mechanism must be tested, including capacity limits and resynchronization.

## 14. Pre-production test matrix

Testing must prove both what the vendor can do and what gets denied. Successfully running a valid command alone does not verify privilege boundaries.

| Test case | Expected result | Evidence to collect |
|---|---|---|
| Read agent status on `collector-01` inside grant | Allowed | Decision event, result, and session identity |
| Read 100 selected events | Allowed | Correct log source, count, and output profile |
| Read logs with `lines=201` | Denied pre-execution | Parameter-bound rejection reason code |
| Request status on host outside grant | Denied | Target object and out-of-scope reason |
| Add extra field naming another service | Denied | Parser does not silently accept off-schema fields |
| Send freeform string instead of action | Denied | No shell fallback path |
| Request restart while holding diagnostics-only rights | Denied | Missing change privilege despite active session |
| Restart exceeding grant quota | Denied | Quota enforced even under concurrent requests |
| Re-send same state-changing request after client disconnect | Per defined idempotency rule | Linked to same request, no unintended duplicate effect |
| Grant expires or is revoked | Blocks new requests | Revocation timestamp and target-side decision |
| Queued task reaches execution post-revocation | Per defined revocation rule | Re-authorization check or cancellation evidence |
| Direct login via out-of-band channel | Blocked by access design | Evidence at network, target, or auth layer |
| Vendor attempts to modify task definition | Denied | Ownership and change-control enforcement |
| Authorization or evidence component fails | Per defined failure mode, no implicit broadening | Failure decision and recovery mechanism |

Tests that could affect services must run in authorized environments using test resources. Never treat running disruptive commands in production as the default way to validate policy.

Beyond functional testing, test configuration changes. Tool upgrades or adapter updates can introduce new parameters, modes, or behaviors. Policies tested against an earlier version do not automatically prove the new version preserves the same boundaries.

## 15. Analysis scenario: restart allowed, service file edits prohibited

A vendor holds `collector.restart` and is allowed to upload new config files into the directory the agent loads on startup. Both permissions look separate, yet their combined impact depends on how the agent processes the file.

If the file contains strictly validated configuration data under a narrow schema, risk may be managed via proper change control. If the file can declare arbitrary modules, helper binaries, or execution sources, the vendor can indirectly alter what a privileged process runs upon restart.

Analysis must answer:

1. Who has write rights to the file and its parent directory?
2. How and against what schema is the file validated?
3. Under which identity and privileges does the agent read the file?
4. Is the file content pure data or capable of triggering execution?
5. Does the change require separate approval or fall under the current grant?

In this lesson's scenario, configuration update rights were not granted. The vendor should submit proposed changes to the internal team through an approved workflow. The internal team deploys vetted configurations, while the support grant remains confined to defined tasks.

The takeaway is that privilege does not reside solely in one command. It also resides in input data, loaded components, and combinations of capabilities held by the same identity.

## 16. Common misconceptions and corrections

### "We have session recording, so commands are restricted"

Recording supports observation and investigation. Only an appropriate decision and prevention mechanism can assert out-of-scope operations are blocked. Identify the enforcement point and test denied behavior.

### "Access is short-lived, so we can just grant admin"

JIT reduces how long privileges exist, not what those privileges can do while active. Whenever tasks can be expressed narrowly, apply both time and task limits.

### "Allowing just one executable is enough"

Executables can accept flags that alter behavior or load external content. Inspect arguments, resources, environment variables, and write rights on components the executable relies upon.

### "We hide the password, so they can't go out of scope"

The vendor still exercises delegated privileges via the session or broker. Vault-protected credentials are one layer; they do not replace target-side task constraints.

### "Killing the session stops all effects immediately"

Already running tasks, live tokens, or persistent configs may remain active. Revocation workflows need policies for those states plus verification evidence.

### "Allow continuation on any error so support isn't disrupted"

Permissive error-handling branches can nullify every restriction. Define upfront when to stop, when to invoke an approved fallback, and who takes responsibility.

## 17. Practical design exercise

A vendor needs to support an agent on three test hosts. Tasks consist of viewing status, reading up to 150 events, and restarting at most once per host. Modifying files, changing service configurations, or connecting to other hosts is prohibited. The support window lasts 20 minutes; restarts require change approval, whereas status and log reading require only diagnostic approval.

Create a design document covering:

1. Individual identity, vendor organization, and linkage to managed sessions.
2. Exact granted actions and resource set.
3. Typed parameters, value ranges, rejected fields, and backend permissions.
4. How restart quotas are enforced against two concurrent requests.
5. Handling grant expiration while tasks are queued or running.
6. Allow, deny, and execution-result events; data excluded from logs.
7. At least three allow tests and six deny or failure tests.

A compliant design separates diagnostic grants from restart privileges, constrains logs to a fixed source with a 150-event cap, and prevents passing arbitrary service names or commands. Restart quotas must bind per host and grant; two concurrent requests must not both consume the single remaining attempt.

When evaluating solutions, look for concrete evidence for each constraint: which component blocks file edits, which bounds target hosts, where approvals are verified, and where outcomes are logged. If the answer is merely "the vendor agreed not to do it", that constraint exists only as a procedural promise.

## 18. Knowledge self-check

**Q1. Why isn't permission to run a service management tool equivalent to restarting one agent?**

Because the tool may support many actions, multiple targets, and broad arguments. Privileges must be scoped to the exact action, exact service, exact host, and grant conditions.

**Q2. Can regex on terminal text serve as sole proof of command restriction?**

Do not rely on it as sufficient proof. Know what the enforcement point genuinely controls and test relevant channels, parameters, child processes, and interpreter behaviors within system scope.

**Q3. Why must vendors not edit scripts listed in an allowlist?**

If the script runs with elevated privileges, editing its contents lets the vendor choose what executes under those privileges. An unchanged path does not mean unchanged behavior.

**Q4. Is changing passwords post-session enough to close all access?**

Never assume so. Check grants, sessions, tokens, authenticated connections, and spawned tasks per target behavior. Credential rotation and session revocation serve different goals.

**Q5. What should happen if the vendor needs an extra operation outside the allowlist?**

Document the need and impact, evaluate narrower options, obtain appropriate approval, and issue time-bounded supplemental privileges with an explicit policy version. Never stretch an existing grant from a generic support request.

**Q6. What proves a command restriction policy is operating in practice?**

Constraints have real enforcement points, allow and deny tests produce expected results, and evidence links identity, approval, decision, and target outcome. A lone policy file or screen recording cannot answer all of these.

Vendor command restriction succeeds when an engineer completes approved work without possessing administrative capabilities broader than the job. Meaningful tasks, minimal target rights, JIT/JEA conditions, and end-to-end evidence connecting user to outcome must be designed together.
