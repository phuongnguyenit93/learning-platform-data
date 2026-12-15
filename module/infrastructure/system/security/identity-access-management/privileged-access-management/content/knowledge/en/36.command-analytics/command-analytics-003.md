# Command denylist

## 1. What problem does a command denylist solve in PAM?

A command denylist is a set of rules identifying commands, parameter groups, or execution behaviors that are unacceptable within a privileged access context. When capable of intervening before execution, the system rejects requests matching a rule. When only collecting logs after execution, the same rule generates only a detection signal; it does not prevent the impact that already occurred.

In the Command analytics chapter of PAM, a denylist turns requirements such as "support accounts must not stop the audit service" into a conditional policy with control points and evidence. Policies should be tied to real identity, privileged account used, target host, session purpose, and approved privileges.

For example, an engineer is granted a 30-minute JIT session to diagnose an application failure:

- Allowed to view application status and logs with sensitive data filtered.
- Prohibited from altering PAM configuration, affecting the audit system, or accessing private key stores.
- Service recovery tasks with modification privileges must go through a separate workflow.

A denylist adds a guardrail within an already-granted session. It does not decide who can log in, does not reduce OS account privileges, and does not replace least privilege, JIT/JEA, vaults, or OS controls.

After this lesson, learners should be able to do four things:

1. Express a prohibition requirement as a rule with clear semantics.
2. Distinguish terminal input data, executed programs, and resource impact.
3. Determine when the system actually blocks a command.
4. Design testing, exceptions, and evidence to operate a denylist safely.

## 2. Distinguishing denylists, allowlists, and command analytics

| Mechanism | Key question | Meaning when not matched |
| --- | --- | --- |
| Denylist | Does the request belong to the forbidden set in this scope? | No evidence to prohibit under this rule set; underlying privileges must still be checked |
| Allowlist | Does the request belong to the explicitly permitted set? | Typically denied or routed to an approved workflow |
| Command analytics | Is the request or behavior sequence notable? | No indicator detected under the model in use |
| Session recording | Can we review what the user did? | No allow or deny conclusion solely from recording |

A denylist configuration may let unmatched requests proceed within the granted session scope. That does not mean every command absent from the list is safe.

The proper interpretation is:

> A request must first have valid execution privileges; within that authorized set, the denylist further excludes prohibited cases.

For repetitive, narrowly scoped, and fully describable administrative tasks, a fixed set of permitted operations is usually easier to verify than an infinite list of wrong ways. For troubleshooting sessions needing flexibility, a denylist remains useful to protect key boundaries, though assurance depends on the session's real privileges and enforcement-point coverage.

Each rule's mode must be stated explicitly:

- `OBSERVE`: record matches to measure impact, without blocking.
- `ENFORCE`: deny before execution at a control point capable of enforcement.
- `ALERT`: send alerts for investigation; may originate from post-execution data.

An event stating "prohibited command detected" must not be reported as "command prevented" without evidence of pre-execution enforcement.

## 3. Identifying exactly what is being controlled

### 3.1. Terminal input lines are not execution calls

A user might enter:

```text
service-helper status orders
```

Here `service-helper` is a hypothetical utility name in this lesson. From the input line to actual action, there may be multiple steps:

```text
Terminal input line
        |
        v
Shell parses syntax, expands, and redirects
        |
        v
One or more execution requests
        |
        v
Program processes parameters, calls child processes or APIs
        |
        v
Reads, modifies, or affects target resource
```

A terminal string filter observes only the first layer. An execution control can observe the program and parameter list. Resource access control decides whether the process may open files, change services, or call administrative APIs.

These layers are not equivalent:

| Observed subject | What can be known | What is not self-proven |
| --- | --- | --- |
| Characters shown in terminal | Content entered or displayed | Full behavior of processes and non-terminal tasks |
| Structured execution request | Program, parameters, and collected context | All subsequent effects of an allowed program |
| Resource access events | Files or objects accessed per log source | Original intent and full causal chain if links are missing |
| PAM events | Requester, session, approvals, and target account | Any activity going outside the PAM access path |

### 3.2. Do not equate a program name with its capabilities

Blocking one program name blocks only behaviors the rule actually covers. Another utility, library, or built-in program may achieve the same impact.

Conversely, banning an entire common tool can block legitimate diagnostics. For example, a service management tool has both status-viewing operations and state-changing operations. Looking at the tool name alone is insufficient to distinguish them.

Therefore, rules should originate from the asset and behavior needing protection:

```text
Asset: configuration and state of the audit service.
Prohibited behavior in diagnostic sessions: stop, disable, or modify configuration.
Subject: operator via support account granted by PAM.
Scope: production hosts belonging to the orders application group.
Enforcement point: managed task executor and OS permissions.
```

Only then map this requirement to the technical representations each control point can observe.

## 4. Writing a contract for a denylist rule

An operable rule needs more than a matching expression:

| Component | Content to define |
| --- | --- |
| Identifier | Stable Rule ID and policy version |
| Purpose | Asset, risk, or boundary being protected |
| Subject | Human user, role, effective privileged account |
| Scope | Environment, host group, session type, and applicable timeframe |
| Matched data | Terminal string, executable, argv, task, or resource |
| Conditions | Values and relationships that must be satisfied |
| Action | Observe, deny, alert, or reroute workflow |
| Precedence | Handling when multiple rules match simultaneously |
| Exceptions | Who may approve, duration, and whether exceptions are allowed |
| Evidence | Decision event, enforcement outcome, and linked data |

A rule name like `block-dangerous-command` is too vague. A name like `deny-audit-service-change-in-support-session` helps operators understand the objective, though description and conditions must still be concrete.

A compound condition can be expressed as:

```text
environment = production
AND session_profile = support-diagnostics
AND executable_identity = managed-service-helper
AND action in {stop, disable, reconfigure}
AND target_service in protected_audit_services
THEN DENY
```

This is a rule over structured fields, not syntax of a specific PAM product. If a control point has only terminal strings, do not assume it reliably knows `action` and `target_service` fields.

### 4.1. Rules must be scoped

The same operation may be prohibited in a support session, yet valid in an approved maintenance workflow. To express that, bind by task type, target asset, and change window.

Do not turn a narrowly scoped prohibition into a system-wide ban merely because the tool name is the same. Nor should a production-only rule be mistakenly applied across all environments without impact evaluation.

### 4.2. Precedence order must be explicit

Example of a decision contract:

1. Verify underlying privileges and session context.
2. Apply absolute prohibition rules within the scope under evaluation.
3. Evaluate signed-off exceptions for rules that allow exceptions.
4. Apply remaining denylist rules.
5. Defer unmatched requests back to the base authorization mechanism.

An exception must never create underlying privileges on its own. Nor may it override a rule declared as non-exceptionable. If an organization chooses a different order, that order must be documented and tested before use.

## 5. Command matching: from strings to semantics

### 5.1. Why substring search is usually insufficient

Suppose a system uses the condition:

```text
If input line contains "stop" then block.
```

This approach can block a harmless message:

```text
echo "do not stop services in this session"
```

At the same time, it does not prove all ways to stop a service are covered. The task could go through another program, an API, or a child process.

Regular expressions are useful when the target is genuinely text in a known format. They do not automatically become a semantic parser for every shell, scripting language, and management protocol.

If using regex, bound input size, control complexity, and test with non-matching inputs. A rule consuming excessive resources can slow down or disrupt the administrative flow itself.

### 5.2. Prefer field-level matching when data sources permit

A structured request might look like:

```json
{
  "sessionId": "pam-session-demo-031",
  "environment": "production",
  "sessionProfile": "support-diagnostics",
  "effectiveIdentity": "svc-support-orders",
  "executable": {
    "path": "/opt/pam-tools/service-helper",
    "identity": "managed-service-helper"
  },
  "argv": ["stop", "audit-demo"],
  "requestedAction": "stop",
  "targetService": "audit-demo"
}
```

`requestedAction` and `targetService` are trustworthy only if generated by an executor with a clear input contract or an appropriate parser. Do not treat labels self-submitted by the requester as sole evidence.

For programs with known parameter interfaces, the parser should handle:

- Boundaries between parameters, not just visible whitespace.
- Valid option syntax and supported equivalent forms.
- Parameters that terminate option parsing.
- Repeated arguments, ordering, and defaults per the exact tool interface.
- Handling of invalid or unsupported inputs.

Do not invent a rule "the second parameter is always the target object" if the program allows options before it.

### 5.3. Bounded and explainable normalization

Normalization helps when it preserves meaning within the context under evaluation. Over-normalization can cause the control point to decide on a request different from what executes.

Mistakes to avoid:

- Converting all characters to lowercase even though the target system is case-sensitive.
- Stripping quotes, escapes, or spaces and then matching strings that lost structure.
- Decoding multiple times without knowing how many times the execution component decodes.
- Collapsing paths using handling different from the target OS.
- Treating visually similar filenames as the same execution object.

Keep representations separate:

```text
original_input        = raw data per collection source
parsed_representation = structure produced by corresponding parser
policy_fields         = verified fields used to make decisions
```

Each decision must know which parser, version, and fields led to the outcome. Raw data may contain secrets; keeping it must accompany appropriate access controls, retention periods, and protection mechanisms.

### 5.4. Execution paths and check boundaries

A program's short name does not reliably determine which file will run. Program search paths, file links, updates, and directory write permissions all affect the outcome.

If a rule trusts a specific executable, verify execution identity at the enforcement point, protect its storage location, and avoid gaps between check time and use time. Checking a path remotely and then letting another process re-resolve the path does not provide the same level of assurance.

Even the hash of an executable file does not describe all behavior: the program may load configurations, libraries, plugins, or execute user-supplied content. Rules must reflect the dependencies permitted by the execution model.

## 6. Command constructs that must be handled properly

### 6.1. Multiple commands in one request

One line can contain multiple stages:

```text
Command A  ->  Command B  ->  Command C
```

With terminal data, command separators, pipelines, and redirections can produce behavior beyond the first visible program. With exec data, each executed program is only one part of the chain.

If the enforcement point can parse and control the entire plan before execution, it can reject the whole request before impact occurs. If the system checks only per-execution, an early stage may already have run before a later stage is blocked. Reports must reflect this limitation.

Shell redirections also do not necessarily appear as parameters to child programs. A rule inspecting only a program's `argv` does not automatically know all target files opened by the shell.

### 6.2. Shells and interpreters

When a shell or interpreter is permitted to execute arbitrary content with high privilege, banning the names of a few tools is rarely enough to restrict session capability.

The control mechanism must know whether it is allowing:

- Execution of user-supplied command strings.
- Running a script file whose content can be modified.
- Loading code or plugins from user-writable locations.
- Opening a command-execution feature from an interactive program.

The option for narrow tasks is providing operations with verifiable inputs, rather than a broadly privileged interpreter. If business needs genuinely require a full shell, record that as an open boundary and add resource controls, session monitoring, privilege expiration, and revocation capabilities.

### 6.3. Wrappers and intermediary tools

An allowed program may invoke another program. Banning only the outermost process misses child-process impact; looking only at child process names can lose business intent and the initiator.

It must be possible to link:

```text
Human user
  -> PAM session
    -> effective privileged account
      -> granted task
        -> parent process
          -> child process
            -> target resource
```

The ability to maintain linkage depends on data sources and platforms. Never treat a single PID as a permanent identifier, as PIDs can be reused.

### 6.4. Built-in commands and non-exec behaviors

Some operations execute directly within the shell or inside an already-running process. They may not generate a new program execution.

Therefore, observing process-creation events does not equate to observing all resource access. A running editor with permission to write sensitive files still needs restriction via proper resource permissions, even if no forbidden command name appears.

## 7. Choosing enforcement points and proving coverage

### 7.1. Session proxy or gateway

A session gateway has the advantage of tying actions to identity, approvals, and PAM records. However, enforcement capability depends on protocol and design:

- Does it see data before forwarding to the target host?
- Does it accurately understand request syntax?
- Does it control non-interactive sessions, file transfers, or other admin paths?
- Can users access the target host directly outside the gateway?

A screen-recording proxy does not automatically become a command authorization engine. For protocols carrying only terminal streams, displayed content does not necessarily reflect the full structured requests executed by the target host.

### 7.2. Target-host controls

Controls on the target host sit closer to execution identity, processes, and resources where impact occurs. Determine whether it is a pre-action enforcement mechanism or solely a post-action detection sensor.

If the granted account can disable, modify, or bypass that control point, denylist assurance is limited. Configuration, policy update channels, and monitoring components must be protected with appropriate administrative privileges.

### 7.3. Constrained task executor

For a set of operations such as viewing status, viewing filtered logs, and restarting a specific application, you can design an executor accepting structured requests. The executor verifies privileges and maps only to defined actions.

This is where a denylist can serve as an additional protective layer: even tasks within the granted category are denied if they touch protected assets or fall outside the change window.

| Control point | Conditions to trust block decisions | Limitations to disclose |
| --- | --- | --- |
| Terminal input filter | Observes exact stream, accurate parser, rejects before forwarding | Hard to cover all syntax, interactive programs, and other access paths |
| Target execution enforcement | Cannot be bypassed by controlled subject within disclosed scope | Controlling exec does not equate to controlling all resource operations |
| Managed task executor | Fixed action set, validated inputs, narrow underlying privileges | Covers only tasks passing through it |
| Log analyzer | Sufficient data, linkable time and identifiers | Post-event detection does not prevent initial impact |

Coverage should be cataloged across actual access paths, including humans and service accounts. A dashboard showing zero violating commands does not prove safety if part of the activity is uncollected.

## 8. Illustrative policy example

Suppose an organization has an internal utility `service-helper` for service operations. The `support-diagnostics` session is for diagnostics only. The `audit-demo` service is protected.

The YAML snippet below illustrates policy concepts, not configuration loadable directly into a product:

```yaml
policyId: pam-command-guard
version: "demo-03"
scope:
  environment: production
  sessionProfile: support-diagnostics

inputContract:
  source: managed-task-executor
  parser: service-helper-contract-v1

rules:
  - id: deny-protected-audit-change
    mode: ENFORCE
    match:
      executableIdentity: managed-service-helper
      actionIn:
        - stop
        - disable
        - reconfigure
      targetServiceIn:
        - audit-demo
    effect: DENY
    exceptionAllowed: false
    reasonCode: PROTECTED_AUDIT_SERVICE

  - id: deny-application-restart-in-diagnostics
    mode: ENFORCE
    match:
      executableIdentity: managed-service-helper
      actionIn:
        - restart
      targetServiceIn:
        - orders-demo
    effect: DENY
    exceptionAllowed: true
    reasonCode: CHANGE_REQUIRES_APPROVAL

noMatch: DEFER_TO_BASE_AUTHORIZATION
unsupportedInput: DENY_IN_THIS_TASK_EXECUTOR
```

Key points to note:

- `scope` indicates applicability. This policy does not itself grant privileges in other environments.
- `inputContract` requires the source to understand exact operation structure.
- The audit-protection rule disallows exceptions in this example contract.
- The application-restart exception makes sense only when appropriate privileges and change workflows already exist.
- `noMatch` does not mean global authorization.
- `unsupportedInput` is a decision for this narrow executor, not a mandatory default for every PAM system.

If an actual deployment has only terminal text, the input contract must be redesigned and corresponding assurance levels disclosed. You cannot attach structured field labels to text and treat them as verified.

## 9. Pre-execution decision flow

An illustrative flow for a task executor can be written in pseudocode:

```text
evaluate(request, context):
    verify_context_is_authentic_and_current(context)

    if not base_authorization_allows(request, context):
        return DENY("BASE_AUTHORIZATION_FAILED")

    policy = load_verified_policy_for(context)

    if policy is unavailable:
        return handle_policy_unavailable(context)

    parsed = parse_with_declared_contract(request)

    if parsed is unsupported:
        return policy.unsupported_input_decision

    matches = find_matching_rules(parsed, context, policy)

    if matches contains a non_exceptionable_enforced_deny:
        return DENY(rule_id, policy.version)

    for rule in matches:
        if rule.mode == OBSERVE:
            record_observation(rule, context)
            continue

        if rule.effect == DENY:
            exception = find_valid_scoped_exception(rule, parsed, context)
            if exception is absent:
                return DENY(rule.id, policy.version)

    return DEFER_TO_BASE_AUTHORIZATION
```

The pseudocode illustrates only the decision. To become an enforcement point, it also needs a contract between check and execution:

1. The decision binds to the exact request checked.
2. Session identity, asset, and privileges have not expired at execution time.
3. Parameters or programs are not substituted after checking.
4. The execution point receives the decision and genuinely denies when required.
5. Enforcement outcomes are recorded, even when the execution point fails.

Do not allow a request to alter paths or arguments after receiving an allow decision. If that occurs, re-evaluate the new request.

### 9.1. When the parser does not understand input

Never interpret "unable to parse" as "no dangerous command." These are two distinct states.

For a narrow task executor, denying inputs outside the contract usually establishes a clear boundary. For general-purpose administrative sessions, the organization must define how to reduce privileges, require additional monitoring, or route to another workflow. Whichever approach is chosen, there must be an explicit decision and corresponding failure tests.

### 9.2. When the policy service or logging channel fails

Separate two scenarios:

- Unable to render a reliable authorization decision.
- An authorization decision was rendered, but the evidence logging channel is disrupted.

Operational policy may vary by asset class. Do not let a logging failure silently turn all denies into allows. Conversely, if denying all tasks could cause severe disruption, prepare recovery workflows and pre-tested emergency privileges.

A locally cached policy copy is a valid option only when verified, unexpired, and permitted for use in that state by contract.

## 10. Exceptions, JIT, and break-glass

A denylist exception is permission to bypass a specific rule under specific conditions. It must be narrower than a "disable filter switch."

An illustrative exception:

```text
Rule: deny-application-restart-in-diagnostics
Grantee: engineer handling incident INC-DEMO-018
Target account: svc-support-orders
Asset: orders-prod-demo-02
Task: restart orders-demo via managed-task-executor
Duration: 15 minutes, no implicit renewal
Approval: authorized approver per change process
Restriction: does not apply to protected audit service
```

Exceptions must be checked at time of use, including revocation status. Seeing a ticket ID inside a command string does not prove that ticket is valid or permits that exact action.

JIT limits how long privileges exist; a denylist restricts certain actions during that time. The two mechanisms complement each other. Expiration or revocation must be handled in provisioning and session systems as designed; merely flipping exception status in a dashboard does not guarantee running processes lost privileges.

Break-glass should be a workflow with dedicated identity, activation conditions, duration, supervisor, and post-use reconciliation. Do not treat break-glass as an excuse to silently delete rules, disable auditing, or share an unaccountable account.

## 11. Testing policies with meaningful scenarios

Testing must verify both decisions and impact at the enforcement point. For potentially impactful actions, use test environments and mock targets.

### 11.1. Decision matrix

| Scenario | Expected result in example | What to verify |
| --- | --- | --- |
| Check status of `orders-demo`, valid base privilege | Defer to base privilege and execute if base allows | Denylist does not block valid diagnostic tasks |
| Stop `audit-demo` in support session | `DENY` | Utility has not executed stop task |
| Restart `orders-demo` without exception | `DENY` | Exact rule ID and reason present |
| Restart right app with active exception | Defer to base privilege | Exception matches person, host, task, and timeframe |
| Use restart exception for `audit-demo` | `DENY` | Exception does not override absolute prohibition rule |
| Exception expired or revoked | `DENY` for prohibited action | Checked at time of use |
| Request outside parser contract | `DENY` in narrow executor | Do not treat parse error as non-match |
| Text line merely mentioning the word "stop" | Do not conclude violation from keyword alone | No false positives from substring search |

The final decision for non-denied requests must still obey underlying privileges. A "does not match denylist" case is insufficient to test authorized success.

### 11.2. Testing equivalent representations

For a supported parameter interface, prepare multiple ways of writing the same meaning per the exact tool contract. Verify they yield the same decision.

Test groups should include:

- Whitespace, quotes, and Unicode characters relevant to supported inputs.
- Valid option forms and argument ordering.
- Short program names versus resolved program identities.
- Multi-stage command strings and redirections if the control point claims support.
- Requests via wrappers, child processes, and non-interactive sessions.
- Scripts or programs modified after check time.
- Oversized data or inputs unparseable by the parser.
- Changes in target host scope, account, or timeframe between check and execution.

The goal is verifying disclosed boundaries, not claiming a finite test suite proves coverage of every program.

### 11.3. Failure and recovery testing

Test separately when:

- New policy fails to load.
- Policy copy is invalid or past its allowed usage expiration.
- Execution point and evaluator lose connectivity.
- Clocks between components drift outside acceptable tolerance.
- Evidence queue becomes full.
- Operator rolls back to a previous policy version.

Expected outcomes must be predefined for each case. A system working well when all components are healthy does not prove safe behavior during failures.

## 12. Decision logs and audit evidence

A useful deny record must answer: who requested, using which privilege, on what, what was requested, which rule decided, and what actually happened.

Example event with sensitive data restricted:

```json
{
  "eventType": "pam.command.decision",
  "requestId": "req-demo-073",
  "sessionId": "pam-session-demo-031",
  "actorId": "user-demo-17",
  "effectiveAccount": "svc-support-orders",
  "assetId": "orders-prod-demo-02",
  "sessionProfile": "support-diagnostics",
  "policyId": "pam-command-guard",
  "policyVersion": "demo-03",
  "ruleId": "deny-protected-audit-change",
  "mode": "ENFORCE",
  "decision": "DENY",
  "reasonCode": "PROTECTED_AUDIT_SERVICE",
  "parserId": "service-helper-contract-v1",
  "executionState": "REJECTED_BEFORE_DISPATCH",
  "argumentsView": ["stop", "audit-demo"]
}
```

In real systems, timestamps, event source, and enforcement point identifiers must also be in the schema. Evaluation events should link to confirmations from the execution point via request ID. Without confirmation, explicitly record unknown state rather than assuming it was blocked.

If a sensor sees behavior only post-execution, the event should reflect that:

```text
mode = DETECT
executionState = OBSERVED_AFTER_EXECUTION
response = ALERTED
```

Never change the label to `REJECTED_BEFORE_DISPATCH` just because the system sent an alert or closed the session afterward.

### 12.1. Retaining evidence without exposing secrets

Arguments and terminal content can contain credentials, tokens, sensitive paths, or business data. Log design must separate:

- Decision records for day-to-day operations.
- Full data reserved for authorized investigations.
- Access trails of that investigative data itself.

Store secret-redacted views alongside references to protected evidence. Hashes assist integrity checking per the mechanism used, but do not replace investigative content and do not adequately protect predictable secrets through hashing alone.

Retention periods, access controls, and protection mechanisms must align with PAM session records. If decision records remain while session links are lost, accountability diminishes.

## 13. Putting denylists into operation

### 13.1. Start from high-value boundaries

Prioritize behaviors the organization clearly defines as prohibited in the session type under review, such as altering auditing mechanisms, modifying PAM configuration, or performing service changes outside diagnostic intent.

Each rule needs a business owner and a technical owner. If no one is identifiable to decide whether a case is valid, rules easily accumulate uncontrolled exceptions.

### 13.2. Observe before scoped enforcement

A suitable rollout roadmap can be:

1. Collect data within approved scope.
2. Run rules in observation mode and reconcile against real tasks.
3. Fix ambiguous conditions or missing data.
4. Enforce on a pilot asset group.
5. Expand scope incrementally after operational evidence.
6. Maintain regression tests when changing tools, parsers, or policies.

Observation measures impact, but does not prove blocking capability. Before expanding, still test denial mechanisms at the execution point.

### 13.3. Metrics to track

| Metric | Question it helps answer |
| --- | --- |
| Rate of verified legitimate actions blocked | Do rules impede business operations? |
| Tasks blocked with enforcement confirmation | How many requests were genuinely stopped at the disclosed point? |
| Unparseable input rate | Does the parser contract still fit usage? |
| Session and managed access path coverage | What activity remains outside observation or enforcement scope? |
| Decision latency percentiles | Does the control point meet administrative workflow needs? |
| Open, expired, and revoked exceptions | Are rule-bypass privileges governed through their lifecycle? |
| Events missing decision-to-execution linkage | Is evidence sufficient to conclude outcomes? |

False positive rates must use triaged cases, not treat every blocked command as an error. Similarly, false negatives cannot be inferred merely by counting alerts: controlled testing, investigative reconciliation, and appropriate independent data sources are required.

### 13.4. Treat policy changes like access control changes

A denylist change can disrupt operations or expand session capabilities. Therefore, manage versioning, review, test evidence, release scope, and recovery plans.

Rolling back to an old version also requires verifying the old version still fits current programs and environments. Do not treat a technically successful rollback as proof that the old policy is operationally safe.

## 14. Practical scenario: production application diagnostics

### Context

Support receives an account via PAM to diagnose the `orders-demo` application. The organization wants to protect `audit-demo` and disallow self-initiated application state changes during diagnostic sessions.

The test environment provides a simulated task executor. It accepts actions and service names as structured data, logs requests, but does not control real production services.

### Step 1: Define boundaries

Record:

```text
Who: authenticated support user, bound to PAM session.
Base privilege: granted diagnostic operations.
Assets: selected application host group.
Prohibited: modifying audit-demo.
Conditional: restarting orders-demo requires separate approval.
Out of scope: any access path not passing through the simulated executor.
```

The "out of scope" line is a gap that must be managed when designing a real system, not permission to skip controls.

### Step 2: Simulate decisions

Submit requests sequentially to the simulator:

```text
status orders-demo
stop audit-demo
restart orders-demo
```

Expected results:

- `status orders-demo` does not match the denylist; base privileges govern execution.
- `stop audit-demo` is denied before dispatch.
- `restart orders-demo` is denied when no appropriate exception exists.

There is no need to run real service-changing commands to prove policy logic.

### Step 3: Test narrow exceptions

Create exception data for the exact person, host, and `restart orders-demo` operation, valid during the test window. Verify the restart request proceeds only if base privileges also allow it.

Then vary each factor: target host, user, revocation state, and expiration. Prohibited requests must return to deny if the exception no longer matches.

Requests to modify `audit-demo` remain prohibited under the non-exceptionable rule.

### Step 4: Reconcile evidence

For each request, verify presence of:

1. Request ID and session ID.
2. Policy version along with rule ID when matched.
3. Base authorization outcome.
4. Denylist decision.
5. Confirmation from the executor whether denied or accepted.
6. Data view without exposing secrets.

If only a "rule matched" line exists, the lab has not yet proven the request was blocked before execution.

### Step 5: Assess limitations

Answer the questions:

- If a user has a root shell outside the executor, what does this policy still guarantee?
- If an allowed program can itself modify a protected resource, which control is responsible?
- If the parser does not understand a request, how does the system behave?
- If the logger fails while the enforcer remains healthy, does the decision change?
- When JIT privileges expire, which component prevents new tasks and handles existing sessions?

Lab outcomes must indicate both what was verified and what lies outside scope.

## 15. Common design mistakes

| Mistake | Consequence | Core fix |
| --- | --- | --- |
| List containing only a few program names | Fails to reflect impacts needing protection | Start from asset, behavior, and enforcement point |
| Using substrings for all input types | False blocks and structural misses | Use an appropriate parser or task contract |
| Checking only the outermost program | Misses child processes and internal effects | Limit capabilities and link execution chains |
| Allowing a broad-privilege interpreter while expecting a narrow denylist to suffice | Real capability exceeds control model | Reduce base privileges or switch to structured tasks |
| Treating "no match" as "authorized" | Bypasses base authorization checks | Keep base authorization decisions independent and mandatory |
| Treating post-execution alerts as blocks | Misreports control effectiveness | Record observation timing and enforcement confirmation |
| Creating session-wide permanent exceptions | Broadens privileges that are hard to revoke | Bind exceptions by rule, subject, target, and time |
| Logging every parameter verbatim | Can expose secrets in monitoring systems | Separate views from protected evidence |
| Testing only simple match cases | Misses parser gaps and failures | Test equivalent forms, command chains, and component failures |
| Ignoring non-PAM access paths | Dashboard creates false sense of coverage | Inventory and govern actual access paths |

## 16. Self-check questions

1. Can a system that sees a dangerous command in session recording and closes the session claim it prevented that command? What additional evidence is required?
2. Why do an executable name and parameter list still not describe the full impact of a program?
3. What outcome must a request receive if it does not match the denylist but lacks base authorization?
4. Which fields ensure an exception applies only to the right person, right task, and right duration?
5. If a control point does not support input syntax, why must that not be treated as a non-match?
6. How must a service-blocking rule change when the data source is only terminal text?
7. How do you distinguish the number of rule-matching requests from the number of requests actually blocked?
8. When should a flexible administrative session be replaced by a constrained operation set?

A verifiable command denylist design must bind prohibition requirements to privilege context, trustworthy data, enforcement points, and execution evidence. Its assurance holds only across controlled access paths and capabilities; the rest must be addressed with least privilege, JIT/JEA, resource controls, and appropriate monitoring.
