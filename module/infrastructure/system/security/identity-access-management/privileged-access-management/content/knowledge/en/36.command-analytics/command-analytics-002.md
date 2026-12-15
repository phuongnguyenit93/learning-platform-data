# Command allowlist (Supplement 2)

## 1. Objectives and context

In Privileged Access Management (PAM), a command allowlist is a set of rules defining which operations are permitted within a specific privilege scope. This policy turns the requirement of "granting only necessary privileges" into concrete actions that administrators or automation accounts can use.

A useful allowlist does not merely answer "is this program allowed to run?". It must also answer:

- Who is allowed to run it, using which privileged identity?
- On which assets and in which environments?
- Running which exact program, operation, and parameter set?
- Which target objects, paths, or services are permitted to be affected?
- How long is the privilege valid, and to which change request is it tied?
- Can the system block the action, or does it only record it for later analysis?
- When an operation is denied or the execution layer fails, how does the access session proceed?

This lesson presents how to build allowlists with semantic constraints, combined with JIT/JEA, vaults, session monitoring, and command analytics. The focus is on designing narrow yet sufficient operational privileges, rather than merely listing command names.

After this lesson, learners can describe a privileged operation as a control contract, identify overly broad permissions, design test suites, and read evidence to explain allow or deny decisions.

## 2. Distinguishing three control layers

### 2.1. Allowing session entry does not mean allowing every operation

For example, an engineer is granted a 15-minute JIT session to an application server. PAM permitting session creation only confirms that the person is allowed to access within the approved timeframe. It does not by itself determine whether that person may modify OS configuration, read credentials, or stop every service on the server.

Three layers must be distinguished:

| Layer | Key question | Example |
| --- | --- | --- |
| Access privilege | Who can access where and when? | Operations team can open a session to the application server during the maintenance window |
| Operational privilege | What can be done inside that session? | Only check status and restart one designated service |
| Behavioral analysis | Is the sequence of operations anomalous or outside intended purpose? | Repeatedly requesting operations outside ticket scope |

JIT limits how long privileges exist; JEA limits operational scope. A command allowlist can be part of a JEA enforcement mechanism, but its effectiveness depends on where policy is enforced and what other access paths remain.

### 2.2. Enforcement allowlists and analytical allowlists differ

A log analyzer may label a command that already ran as "outside allowlist." That is an analytical determination, not proof that the command was blocked.

In this lesson, two clear concepts are used:

- **Enforcement allowlist:** checked before granting the ability to perform an operation; the decision can prevent the action.
- **Analytical allowlist:** used to classify observed events; aids detection, investigation, or recommending adjustments.

A gateway that observes only terminal input may not fully see API calls, background tasks, or direct access paths to the server. Therefore, do not infer that "no forbidden command seen in logs" means "forbidden actions cannot be performed."

### 2.3. Supplementary denylists do not replace allowlists

A denylist enumerates forbidden actions. An allowlist starts from the set of permitted actions and denies the remaining cases within the scope it controls.

A denylist may block a few recognizable command strings while missing equivalent representations. Conversely, an overly broad allowlist—such as allowing a shell or interpreter with arbitrary arguments—can grant general-purpose execution capability even with a single rule line.

The appropriate unit of evaluation is **action capability**, not the number of command names appearing in the policy.

## 3. Modeling a controllable execution request

A privileged request can be described with the following set of information:

```text
Request =
  caller
  + execution identity
  + target asset
  + operation
  + target object
  + parameters
  + execution environment
  + authorization session
  + timestamp
```

For example, "restart service" is still too broad. A more specific request is:

> An engineer in the application operations group, authenticated and holding an active JIT grant, requests the `restart` operation for the `payment-api` service on the exact approved server in the staging environment.

Do not treat group names, ticket IDs, or environment names submitted by the caller as trusted data. The execution layer must retrieve or verify those values from authoritative identity management, inventory, and approval systems.

A design-level decision model:

```text
Allow when:
  identity is valid
  AND grant is active
  AND asset is within grant scope
  AND operation is in policy
  AND target object is permitted
  AND parameters satisfy constraints
  AND execution layer is operating per contract

All other cases: deny request.
```

This is conceptual logic, not configuration syntax for a specific PAM product.

## 4. From command names to operation contracts

### 4.1. Why executable name alone is insufficient

Suppose a policy allows a service management tool. If all parameters are accepted, a user can affect services outside their task, or use other functions of the same tool.

A program can also:

- Read configuration or plugins from a user-controlled location.
- Load libraries or invoke child programs.
- Open an editor, pager, or interactive shell.
- Accept an output path and write to a sensitive location.
- Make network connections to destinations outside work scope.
- Read data from a file whose contents change between check time and use time.

Thus, "allowed program A" does not by itself prove that "only action B can occur."

### 4.2. Minimal contract template

| Component | Constraint to describe | Reason |
| --- | --- | --- |
| Caller | Group, role, authentication conditions | Avoid granting the operation to everyone with a session |
| Execution identity | Target account with least privilege | Reduce blast radius if the tool is abused |
| Asset | Controlled server identifier or asset set | Avoid expanding to other servers with the same service name |
| Operation | Finite values such as `status`, `restart` | Avoid turning the operation into an arbitrary string |
| Target object | Approved service or resource | Limit business scope |
| Parameters | Data types, value sets, bounds | Prevent optional flags from opening extra capabilities |
| Environment | Configuration, working directory, trusted paths | Reduce influence of caller environment |
| Duration | JIT grant and change window | Avoid indefinite privilege persistence |
| Evidence | Policy ID, version, decision, outcome | Explain actions later |

Depending on deployment model, the execution layer may be an endpoint agent, a constrained operation endpoint, a privileged wrapper, or an orchestration service. That specific mechanism must be evaluated directly; do not assume all gateways have the same control capabilities.

### 4.3. Prefer structured operations when tasks permit

Instead of accepting a free-form command string:

```text
execute(command_text)
```

you can design a narrow interface:

```text
restart_application_service(asset_id, service_id, grant_id)
```

The execution service maps `service_id` itself to a valid service and constructs the system call from validated data. The caller cannot supply an executable name, arbitrary flags, or an alternate run-as identity.

This approach does not eliminate the need to protect the execution service's source code, configuration, and privileges. It reduces input representations and makes control boundaries easier to test.

## 5. Command strings, argv, and execution semantics

### 5.1. Do not equate display strings with actual requests

A line of text in a log can be:

- User-typed input.
- A line processed by the shell.
- A reconstruction of the executable and arguments.
- Information inferred from a process event.
- A string truncated or redacted for sensitive data.

These data forms have different value. Do not use a single `command_text` field to simultaneously enforce policy, investigate, and assert precisely what the program did.

If the platform provides structured data, separate fields such as executable, argument list, caller, execution account, asset, working directory, and observation source. Also state limitations explicitly: missing arguments, truncated logs, missing exit events, or unobserved child processes.

### 5.2. Shells add another layer of interpretation

Command strings passed through a shell can contain mechanisms to chain multiple operations, redirect data, expand variables, or make nested calls. The string checker and the shell may interpret the same input in two different ways.

For a finite privileged task, designs are usually easier to control when they:

1. Receive a structured request.
2. Validate each field by data type and value set.
3. Build the argument list internally.
4. Invoke the target program directly without requiring a shell to interpret user input.

This removes only one interpretation layer; the target program still has its own parameter syntax and may invoke additional components. Thus, the executable's behavior and the files it uses must still be evaluated.

### 5.3. Avoid prefix-based checks

A rule stating "the string starts with an allowed command name" is usually insufficient. A prefix says nothing about subsequent parameters, affected objects, or whether another operation appears in the same string.

Similarly, overly broad wildcards can allow unexpected values. Regex is useful only when the designer clearly knows the grammar, encoding rules, full-string boundaries, and how the executor interprets the data.

For an operation accepting only two actions and one fixed service, enums and resource mappings are usually easier to verify than a general-purpose expression.

### 5.4. Normalization must follow data type

Normalization is not simply lowercasing all input and comparing. Changing case, whitespace, delimiters, or characters can change meaning on some platforms.

An appropriate workflow is:

- Identify which fields are enums, numbers, inventory identifiers, or paths.
- Apply normalization rules appropriate to the platform and data type.
- Reject ambiguous inputs or inputs outside the supported grammar.
- Validate the exact data that the executor will use.
- Do not modify a string after approval in a way that could alter meaning.

If the parser cannot determine which case a request belongs to, do not relax policy to "guess the user's intent."

## 6. Paths and indirect inputs

### 6.1. Absolute paths help but are insufficient

Specifying an executable by absolute path reduces reliance on program lookup mechanisms. However, also check:

- Can the caller replace the executable?
- Can parent directories be modified or have links replaced?
- Where are configuration files, libraries, or plugins loaded from?
- Does the working directory affect resource loading?
- Can the allowed program itself run arbitrary code?

Path control does not replace protecting the execution dependency chain.

### 6.2. Input files can carry action authority

For example, a wrapper accepts only file paths under an approved directory. If file contents can control further operations, validating the path does not fully control behavior.

Distinguish between:

- **Data files:** processed against a narrow schema, carrying no execution capability.
- **Configuration files:** can alter targets, functions, or tool behavior.
- **Code or plugin files:** directly extend code execution capability.

Allowing a user to pass an arbitrary configuration file to a privileged tool can grant a much broader privilege scope than the original operation.

### 6.3. Check-to-use gap

If a system validates a file and later reopens it by path, the resource can change in the interval between the two steps. This is the time-of-check to time-of-use problem, commonly called TOCTOU.

Specific mitigations depend on the OS and programming interface, but design goals are consistent:

- Reduce the caller's ability to modify the validated resource.
- Bind verification to the exact object the operation actually uses.
- Restrict write permissions on the path and related directories.
- Avoid treating a single canonical path lookup as a permanent guarantee.
- Assess both content changes and changes to the object behind the path.

If safe path binding cannot be proven for a task, consider an interface using managed resource identifiers instead of accepting free-form paths.

## 7. Designing an illustrative policy

### 7.1. Scenario

The AppOps team needs to view status and restart the `payment-api` service on a staging host during a change window. They do not need general administrative privileges, do not need to view credentials, and do not need to affect other services.

The following policy is an **illustrative design schema**, not a configuration that can be loaded directly into a product:

```yaml
policy_id: pam-appops-payment-service
version: 4
default_decision: deny

subject:
  approved_group: appops
  authentication_required: true

target:
  asset_ids:
    - staging-app-17
  environment: staging

grant:
  jit_required: true
  approved_change_required: true
  maximum_duration_minutes: 15
  validate_at_each_request: true

operations:
  - action: service_status
    service_id: payment-api
  - action: service_restart
    service_id: payment-api

execution:
  entrypoint: managed-service-operations
  raw_command_input: false
  caller_selected_executable: false
  caller_selected_run_as: false
  caller_supplied_environment: false
  caller_supplied_config: false

failure:
  policy_unavailable: deny
  invalid_or_expired_grant: deny
  unrecognized_operation: deny
```

The flags in the example express requirements to implement; they do not by themselves create security constraints. The implementation team must identify the corresponding enforcement mechanism and test evidence for each constraint.

### 7.2. Data sources and executor privileges

The executor must map `staging-app-17` and `payment-api` from organization-managed data. Do not use client-declared display values to decide environment or execution target.

The execution identity should have only the privileges required for the two designed operations. If narrow privileges require an intermediary mechanism, that mechanism must protect inputs, source code, configuration, and call paths. Where a platform forces use of a broader identity, record that as residual risk and tightly control the execution point.

A vault can hold credentials for privileged identities, but vault storage does not automatically limit actions after a credential is used. If a user receives a credential that can be used directly outside the executor, allowlist bypass must be assessed separately.

### 7.3. Conceptual execution flow

```text
User requests restart of payment-api
        |
        v
Authenticate identity + fetch approved grant
        |
        v
Check asset, operation, target object, validity period
        |
        +-- invalid --> deny + record decision
        |
        v
Executor constructs constrained internal call
        |
        v
Execute using managed identity
        |
        v
Record outcome + link session/grant/policy
```

Do not fall back to a broader execution path just because the executor does not recognize an operation. New requirements must go through an addition workflow or an approved exception.

### 7.4. Revocation has two distinct scopes

Grant expiration can block new requests, but may not stop work initiated earlier. If an operation spawns a process or long-running task, specify:

- When permissions are checked: on request receipt, at start, and at what other points.
- Whether tasks may continue after the grant expires.
- Whether task cancellation or termination mechanisms are supported.
- Which actions require graceful stopping to avoid service errors.
- Who is authorized to decide whether to continue an operationally impactful task.

Do not claim "instant privilege revocation" if the system only blocks new sessions or requests.

## 8. Testing policy with expected-outcome scenarios

Test suites must include allowed cases, denied cases, and failures of the execution layer itself. The goal is to verify privilege boundaries; testing on production assets is not needed to prove initial design.

### 8.1. Test matrix for the AppOps scenario

| ID | Condition or request | Expected outcome | Evidence |
| --- | --- | --- | --- |
| A01 | Correct user, active grant, check status on correct service | Allow | Policy v4, grant, start and outcome events |
| A02 | Correct user, active grant, restart correct service | Allow | Correct asset, correct operation, execution outcome |
| D01 | Same user requesting a different service | Deny before execution | Reason: target object out of scope |
| D02 | Correct service but production asset | Deny before execution | Asset outside grant or policy |
| D03 | Grant expired before operation starts | Deny | Check timestamp and expiration timestamp |
| D04 | Extra parameter sent not in contract | Deny | Schema error or out-of-scope parameter |
| D05 | Alternate executable or run-as account supplied | Deny | Unsupported input field |
| D06 | Raw command string sent instead of structured operation | Deny | Request does not match granted interface |
| D07 | User not in approved group | Deny | Identity or grant verification result |
| F01 | Unable to read effective policy | Deny per contract | Policy error event, no target action |
| F02 | Execution channel disconnects after start | Unknown state until reconciled | Request link and target evidence |
| F03 | Direct access path exists outside executor | Record control-scope gap | Access path and actual privilege test result |

Row F03 cannot be resolved merely by adding a regex. It requires addressing the access paths or privileges that can bypass the execution point.

### 8.2. Testing input variants

For parameterized cases, examine:

- Empty, oversized, or wrong-type values.
- Values similar to allowed identifiers.
- Duplicate fields in the input protocol.
- Control characters or non-schema characters.
- Encodings or representations where the checker and executor interpret differently.
- Parameters valid individually but invalid in combination.
- Data loss due to log truncation or normalization steps.
- Resource changes after the request was checked.

Expected outcomes must be explicit. "No error seen" is insufficient; a denied case needs evidence that the operation was not dispatched to the target within observable scope.

### 8.3. Testing component privileges

Beyond requests, verify deployment assumptions:

- Can users modify the wrapper or policy?
- Does the executor load configuration from directories writable by callers?
- Does the execution identity hold privileges unrelated to the task?
- Are there shared accounts that lose traceability of the actual actor?
- Do sessions bypassing PAM still work?
- Does revoking a grant block new requests as designed?
- Do policy updates leave execution nodes on different versions?

A narrowly written policy that callers can modify does not establish a trustworthy privilege boundary.

## 9. Command analytics supporting allowlist operations

### 9.1. Observe to find needs, do not automatically legitimize behavior

At the design stage, command analytics helps discover frequently used operations, varying parameters, and steps that genuinely require elevated privileges.

However:

- Frequent operations may reflect a habit of overly broad privilege grants.
- Rare operations may be legitimate recovery tasks.
- A successful action does not mean it was approved.
- A denied action does not mean the user had malicious intent.

Therefore, observational data is input for service owners and privilege owners to approve, not grounds to automatically add commands to the allowlist.

### 9.2. Turning logs into operation candidates

A workflow for building candidates:

1. Select sessions with clear provenance and work purpose.
2. Group by work type, asset, and execution identity.
3. Separate operations genuinely requiring high privilege from steps runnable with standard privilege.
4. Identify relevant executables, arguments, and resources if observation data allows.
5. Propose a narrow operation interface with JIT conditions.
6. Have the service owner confirm business need and impact.
7. Test before moving from observation to enforcement.

Do not collapse every parameter difference into a wildcard. A varying parameter may represent an out-of-scope resource, a different configuration path, or completely different behavior.

### 9.3. Meaningful metrics

| Metric | Interpretation | Pitfall to avoid |
| --- | --- | --- |
| Denial rate over evaluated requests | Indicates friction and review needs | Do not automatically conclude a high rate is an attack |
| Verified legitimate requests denied | Indicates policy or provisioning data is insufficient | Do not broaden privileges solely from unverified complaints |
| Number of exception requests | Shows unstandardized work | Do not let exceptions become permanent privileges |
| Exception handling time | Measures operational support capability | Do not reduce time by skipping required approvals |
| Event coverage | Shows how many requests have linked decisions and outcomes | Do not treat missing logs as absence of action |
| Policy version mismatch rate | Detects unsynchronized nodes | Do not lump all nodes under an assumed single version |

The denominator must be defined. For example, a "5% denial rate" must specify whether it is over requests entering the executor or over all observed privileged activity. Those two numbers reflect two different scopes.

### 9.4. Distinguishing policy violations from anomaly signals

An operation compliant with the allowlist can still be anomalous: repeated excessively, occurring on an unusual set of assets, or inconsistent with ticket progression.

Conversely, an operation outside the allowlist may be a new operational need. Allow decisions and anomaly scores should not be merged into a single field.

They can be kept separate:

```text
policy_decision = ALLOW | DENY | ERROR
execution_state = NOT_STARTED | STARTED | SUCCEEDED | FAILED | UNKNOWN
analytics_assessment = contextual behavioral assessment information
```

A `SUCCEEDED` execution state only indicates the executor reported completion per its criteria. If business requirements demand the service recover, verify service health through an appropriate mechanism; do not infer it solely from the program returning a success code.

## 10. Audit evidence and data protection

### 10.1. Record enough to explain decisions

The sample decision event below uses synthetic data:

```json
{
  "event_type": "pam.operation.decision",
  "request_id": "req-example-2048",
  "session_id": "session-example-73",
  "subject_id": "user-example-12",
  "execution_identity_id": "managed-identity-example-3",
  "asset_id": "staging-app-17",
  "action": "service_restart",
  "resource_id": "payment-api",
  "grant_id": "grant-example-901",
  "change_id": "change-example-210",
  "policy_id": "pam-appops-payment-service",
  "policy_version": 4,
  "decision": "ALLOW",
  "reason_code": "ALL_CONDITIONS_MATCHED",
  "executor_id": "executor-example-2",
  "event_time": "2026-01-15T09:30:00Z"
}
```

Outcome events should link via `request_id`, adding start/end timestamps and execution state. For denied actions, the corresponding state is not started within the controlled execution path.

If disconnection occurs, do not record success or failure based on guesswork. Use an unknown state and reconcile with the target source before deciding to retry; the operation may have executed even though the client received no response.

### 10.2. Keep secrets out of arguments and logs

Arguments, session output, and error messages may contain passwords, tokens, or sensitive data. An allowlist does not make that data safe to log.

Design credential delivery channels suited to the platform and tools, avoiding secrets on the command line when better-supported options exist. Vaults and managed identities reduce direct human visibility of credentials, but how the executor uses and records them still requires control.

Record reference identifiers instead of secrets. Log only arguments needed for investigation; protect logs and session records with access controls, retention periods, and tamper-detection mechanisms aligned with organizational requirements.

Redaction must be evaluated across event streams, session recordings, output, and error messages. Do not treat redacting a single field as eliminating all secret exposure risk.

### 10.3. Correlate while stating limitations explicitly

Good evidence enables answering:

- Who requested the operation and who approved the privilege?
- To which asset, resource, and timeframe did the privilege apply?
- Which policy version did the execution node use?
- Why was the request allowed or denied?
- Did the operation start and what outcome was observed?
- Were there data losses or access paths outside observation scope?

Terminal records, process events, and executor logs can complement one another. Do not assume a single source always reflects every action completely.

## 11. Policy change lifecycle

### 11.1. From need to active policy

An allowlist change should include:

1. Business purpose and owner.
2. Authorized subjects and execution identity.
3. Asset set, operations, resources, and parameters.
4. JIT constraints, approval conditions, and duration.
5. Assumptions about execution point and alternative access paths.
6. Test suite for allow, deny, and failure cases.
7. Rollout, observation, and rollback plan.
8. Review date or expiration if temporary privilege.

When updating, know which nodes have received the new version. Editing a central policy does not prove every executor applied it immediately.

### 11.2. Scoped rollout

You can start with a representative pilot user group and test asset set. Observation-only mode helps collect data but does not provide the same prevention level as enforcement mode.

Before expanding, evaluate legitimate requests denied, log coverage, operational support readiness, and policy consistency across nodes. Do not target a large rule count; prioritize clear privilege boundaries backed by evidence.

### 11.3. Rollback must also have privilege scope

Rolling back to an older version can restore broad privileges that were previously removed. Therefore, define which versions are permitted for rollback and who is accountable for that decision.

When a new policy causes an incident, options include halting expansion, narrowing the pilot scope, or using an approved exception for the specific task. Do not default to switching the entire system to allow all commands.

### 11.4. Exceptions and break-glass

Exceptions need to specify subject, asset, task, reason, approver, and end time. Depending on urgency, organizations may use a dedicated break-glass workflow with authentication conditions, monitoring, and post-event review.

Break-glass is a managed privilege route, not an execution failure causing the system to open privileges automatically. After use, revoke temporary privileges, review related credentials per policy, and evaluate whether the need should become a standard operation.

## 12. Common design mistakes

| Mistake | Consequence | Corrective direction |
| --- | --- | --- |
| Allowing an executable name with all arguments | Effective privilege is broader than the task | Restrict operations, parameters, and resources |
| Treating terminal strings as the whole truth | Misses non-terminal actions or incomplete data | Combine observation sources, state coverage explicitly |
| Accepting raw commands and checking prefixes | Checker misses execution semantics | Use structured interfaces when appropriate |
| Allowing a general-purpose interpreter for a small task | Opens ability to run arbitrary actions | Provide narrow operations via a managed executor |
| Path is correct but file or parent directory is writable | Executed object can be altered | Protect dependency chain and bind target objects |
| Checking grant only at session creation | New requests can continue after privileges change | Define check points and revocation mechanisms |
| Auto-adding every frequent command to the allowlist | Legitimizes unnecessary privileges or behaviors | Reconcile business need and owners |
| Treating missing logs as no activity | Creates false sense of control | Monitor coverage and unknown states |
| Logging all arguments for audit | Can expose secrets | Minimize sensitive data and protect evidence |
| Allowing all operations when policy fails | Control failures turn into broad privilege grants | Define failure handling and separate emergency paths |

## 13. Practical exercise

### Prompt

An operations team has permission to use a service management tool with arbitrary arguments. Over the past month, logs primarily recorded status checks and restarts of two application services. The team proposes allowlisting the entire tool so as "not to impact operations."

Redesign the privilege scope with these conditions:

- Staging and production environments have separate approvals.
- Only two application services are in scope.
- Privileges are granted by time and specific task.
- Users do not receive the execution identity's credentials.
- Logs must distinguish privilege decisions from operation outcomes.
- Out-of-policy needs go through time-bounded exceptions.

### Deliverables

1. An operation contract table listing caller, asset, action, resource, and conditions.
2. A conceptual policy using no wildcards for resources or parameters.
3. At least three allow cases, five deny cases, and two failure cases.
4. One sample decision event and one sample outcome event with secrets removed.
5. An explanation of which access paths could bypass the execution point and how to verify.

### Self-assessment guide

The design meets its objective when you can explain why a specific request is allowed, why a similar request is denied, and what evidence demonstrates this. If the answer is still just "because the tool name is on the list," the control scope is not adequately described.

In particular, examine three scenarios: same service but wrong environment; same user but expired grant; and right tool but accepting a user-supplied configuration file. Each scenario must have a clear decision and corresponding enforcement mechanism.

## 14. Conclusion

A command allowlist is valuable when it turns special privileges into concrete, contextualized operations explainable with evidence. The command name is only one part of a request; parameters, resources, execution identity, environment, and duration together determine actual privilege scope.

In PAM, combining allowlists with JIT/JEA, credential management, executor protection, and monitoring narrows the ability to perform out-of-scope operations. Command analytics helps identify needs and deviations, while the enforcement point is responsible for preventing out-of-scope actions.
