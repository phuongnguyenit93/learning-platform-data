# Dangerous command detection in privileged sessions

## 1. Purpose and limits of detection

In PAM, dangerous command detection is the process of identifying operations capable of causing major harm when executed with elevated privileges: deleting data, disrupting services, altering access controls, disclosing secrets, or destroying monitoring evidence. Analysis targets may include commands in administrative sessions, processes created on target hosts, scripts, database administration queries, or requests sent to a control plane.

A dangerous operation is not necessarily malicious. Deleting temporary data during a maintenance window may be legitimate; the same type of operation on a primary data directory outside approved scope can be a severe incident. Conversely, a seemingly ordinary command can still be dangerous when run by an administrative account on sensitive resources.

Therefore, the detector must answer at least five questions:

1. Who requested it and which identity actually executed it?
2. Which operation was requested, and via which program or protocol?
3. Which resource was affected, and with what scope and permissions?
4. Does the operation align with the purpose, scope, and timeframe of the granted session?
5. Does evidence show mere intent, an execution attempt, a block, or an actual change?

The goal of this lesson is to design an explainable and testable detection mechanism that connects results to JIT/JEA, vaults, session monitoring, and incident response processes. Keyword lists are only one signal layer, not a complete model of privileged activity.

## 2. Distinguishing hazard, policy violation, and execution outcome

The following three determinations must be stored separately:

| Determination | Question | Example |
| --- | --- | --- |
| Hazard level of operation | If successful, what consequences could the operation cause? | Recursively deleting a production data area |
| Alignment with granted privilege | Is the operation within the approved scope? | Ticket allows only cache clearing, yet command targets business data |
| Observed outcome | What does the system know happened? | Only command line seen, process launch seen, or audit confirms change |

An alert for "data deletion intent detected" must not be interpreted as "data has been deleted." Similarly, PAM recording that it denied a request is insufficient to assert no direct access path exists outside PAM.

The following internal observation states can be used; this is an illustrative schema, not a mandatory product enum:

- `OBSERVED_INPUT`: typed input or script content seen.
- `EXECUTION_ATTEMPT`: event source indicates a request or execution attempt.
- `PROCESS_STARTED`: telemetry confirms process creation.
- `DENIED`: a control point recorded denying the specific request.
- `RESULT_REPORTED`: outcome received from a tool or protocol.
- `EFFECT_CONFIRMED`: appropriate evidence source confirms change on the resource.
- `UNKNOWN`: insufficient data to conclude.

A zero exit code only reflects the result-reporting convention of the observed program. It does not prove every intended effect occurred, nor does it replace target system auditing. A non-zero exit code also does not guarantee no partial changes occurred.

## 3. Building reliable input data

### 3.1. Combining multiple observation sources

| Source | Value for detection | Limitations to state explicitly |
| --- | --- | --- |
| PAM gateway or session proxy | Links session to requester, approvals, and target account | Command visibility depends on protocol and integration method |
| Terminal data | Helps reconstruct what the operator saw or typed | Line-editing keys, full-screen interfaces, and output can mislead |
| Host process audit | Sees executable, arguments, process tree, and execution identity | Shell builtins, in-process actions, and truncated data may be missing |
| Interpreter telemetry | Supplements script content or command structure | Depends on configuration, version, and collection capability |
| Database or control-plane audit | Sees operations at the resource layer and system-recorded outcomes | Needs mapping of identity, session, and target object |
| File, permission, configuration change monitoring | Adds evidence of impact | Does not always identify the original requester |

Do not use shell history as the sole source. It may miss non-interactive sessions, fail to fully reflect child processes, or not be recorded in a manner meeting system evidence requirements.

For PowerShell, Script Block Logging can supplement processed script content when enabled. Distinguish logging channels between Windows PowerShell and modern PowerShell, check the exact deployed version, and protect sensitive data in logs. See [Microsoft's Windows logging documentation](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_logging_windows) and [Windows PowerShell policies](https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-windowspowershell).

### 3.2. Linking requester to execution privilege

Multiple identities can exist within one PAM session:

- The individual user logging into PAM.
- The target account whose credentials were retrieved from the vault.
- The effective identity after privilege escalation.
- The workload or service account identity performing subsequent operations.

Do not collapse everything into a single `user` field. A session opened by an individual user but running under a shared account must still preserve the link between requester, authorization session, and effective identity. If a child process detaches from the session or a job continues running after the session closes, state clearly which links are certain and which are merely inferred.

### 3.3. A minimal analysis event

The example below is synthetic data to illustrate design; fields do not represent a specific PAM product.

~~~json
{
  "event_id": "evt-lab-042",
  "event_time": "2026-10-15T03:22:10Z",
  "ingest_time": "2026-10-15T03:22:12Z",
  "pam_session_id": "pam-lab-017",
  "requester_id": "operator-lab",
  "effective_identity": "root",
  "asset_id": "host-lab-03",
  "environment": "training",
  "process": {
    "entity_id": "proc-lab-042",
    "parent_entity_id": "proc-lab-011",
    "executable": "/usr/bin/rm",
    "args": ["rm", "-rf", "--", "/srv/pam-lab/cache"],
    "working_directory": "/srv/pam-lab"
  },
  "observation": {
    "kind": "PROCESS_STARTED",
    "args_truncated": false,
    "redaction_applied": false
  },
  "authorization": {
    "request_id": "req-lab-017",
    "change_id": "CHG-LAB-017",
    "context_status": "RESOLVED"
  }
}
~~~

The argument line above is a log sample, not an execution instruction. The analyzer must not rerun commands to discover their impact.

Keep both a protected raw representation and a search-ready representation according to data policy. A schema like ECS distinguishes `process.args` from `process.command_line`, and includes `process.entity_id` to support process linking. When mapping to a common schema, retain source metadata and redacted or truncated segments. See [ECS Process fields](https://www.elastic.co/docs/reference/ecs/ecs-process).

### 3.4. Telemetry quality and security

Track data completeness separately: truncated arguments, missing working directory, lost events, clock skew, ingestion lag, or unresolved effective account. Missing values must never be automatically converted into safe values.

Credentials, tokens, or passwords appearing in command lines must be treated as sensitive data. You can detect "parameter contains sensitive secret type" without placing the secret value into the alert. If raw originals must be preserved for investigation, restrict readers, log access, and set appropriate retention periods. Hashing logs alone does not guarantee integrity if someone authorized to modify logs can also modify the hash.

## 4. Analyzing commands before applying rules

### 4.1. Do not treat a command line as a simple keyword string

The same piece of text can be an executed command, a data argument, printed output, or part of documentation. For example:

~~~text
printf '%s\n' 'rm -rf /srv/pam-lab/cache'
~~~

In this example, the string shaped like a delete command is merely data being printed. A rule searching for deletion keywords across the entire string could generate false alerts if it does not distinguish command structure.

According to the [Bash Reference Manual on quoting](https://www.gnu.org/software/bash/manual/html_node/Quoting.html), quotes alter how the shell processes special characters. [Simple Command Expansion](https://www.gnu.org/software/bash/manual/html_node/Simple-Command-Expansion.html) also shows that the initial text does not always match the program's final arguments. Therefore, the analyzer must understand the source language properly or record limitations when full analysis is not possible.

### 4.2. Keep three representation layers

A practical design should have:

1. **Raw observation:** content and metadata recorded by the source, with access control.
2. **Parsed representation:** executable, arguments, control operators, redirection, and script structure if present.
3. **Semantic features:** operation class, target scope, effective privilege, sensitivity, and certainty.

Do not replace raw data with the normalized version. During investigation, you must be able to explain why the parser turned source data into a specific conclusion.

Normalization rules must be platform-dependent:

- Do not lowercase all Unix paths; case can distinguish resources.
- Do not blindly strip quotes and whitespace; doing so can change argument boundaries.
- Do not use one shared parser for Bash, PowerShell, SQL, and network device CLIs.
- Do not infer executable identity solely from display name; prefer path or file identifier recorded by an authoritative source.
- Do not decode and execute scripts to "see what they do." If decoding is done for static analysis, bound format, size, depth, and maintain an audit trail.
- Do not treat parser errors or timeouts as concluding the command is safe.

### 4.3. Distinguish observed values from inferred values

Relative paths require a working directory. Environment variables require values in session context. Wildcards require filesystem state at the relevant time. Symlinks, mounts, and container namespaces can alter the actual resource.

If you see only a script containing an unresolved variable, the valid result is "target unresolved," not substituting a default value. If final arguments are available from process telemetry, use that evidence, while remaining cautious about symlinks, namespaces, and observation timing.

Do not query and assume current state necessarily matches state when the command ran. A path resolved at evaluation time can still change before the program uses it. These risks clarify why blocking must sit at a resource-aware control point, not merely an external string matcher.

### 4.4. Wrappers and child processes

Layers such as privilege escalation, nested shells, remote execution, or script runners can hide actual operations inside arguments or child processes. The detector must link events by process tree and session, rather than treating the wrapper command as the entire behavior.

Unwrap only wrapper layers that the parser clearly understands. Set depth and length limits to avoid overloading the analysis service. For unsupported layers, store `parse_status=PARTIAL` or `UNSUPPORTED`, note the unparsed portion, and continue collecting supplemental telemetry.

## 5. Dangerous operation categories to identify

Classifying by impact helps build rules less dependent on a single tool name.

| Behavior group | Features to extract | Context increasing priority |
| --- | --- | --- |
| Data destruction or overwrite | Delete, truncate, raw device writes, broad-scope operations | Production data, backups, multiple targets, high privilege |
| Access control changes | New ACL, owner, role, group, or policy | Privilege expansion, changes outside JEA scope |
| Monitoring degradation | Altering audit config, stopping collectors, affecting log stores | No valid maintenance, coinciding with other behaviors |
| Service disruption | Stop, restart, reboot, or critical config changes | Critical services, no failover, outside approved window |
| Secret access | Reading or exporting credentials, keys, secrets | Targets outside task, high volume, unusual egress |
| Blast-radius expansion | Operations across multiple hosts, clusters, or accounts | Scope larger than request, cross-environment privileges |
| Uncontrolled content execution | Scripts or programs outside trusted baseline | Special privileges, unverified source, missing provenance |

One tool can appear in multiple groups. An administrative CLI can read status, change permissions, or delete resources depending on subcommand, parameters, configuration, and endpoint used. The same command name is insufficient to infer impact.

Some "read-only" operations are still sensitive, such as exporting large numbers of secrets or reading authentication data. Conversely, a small write operation in a test environment may have low impact. The detector must distinguish integrity, availability, and confidentiality of resources.

## 6. Designing multi-layered rules

### 6.1. Operation recognition layer

The first layer identifies the behavior and key parameters:

- Tool family or executable.
- Subcommand or statement type.
- Flags that alter scope, such as recursive or select-all.
- Target objects and secondary objects.
- Chaining operators, output piping, or redirection.
- Observed script content, if any.

Regex is useful for finding candidates or recognizing simple patterns in an identified source. It does not replace a parser when a rule needs to understand argument boundaries, quoting, or execution order. When using regex, limit input size and avoid expressions with hard-to-control processing cost.

### 6.2. Resource risk layer

Cross-check the target against inventory and asset labels:

- Production or test environment.
- Data type and criticality level.
- Actual host, database, namespace, or tenant.
- Impact scope, from a single object to an entire cluster.
- Recoverability and related protection state.

A missing or stale label lowers certainty. Never conclude "not production" simply because a production label was not found.

For CLIs with default contexts, the target must include the context used at execution. Identical namespace names on two clusters do not represent the same resource. A rule inspecting only the namespace argument while ignoring cluster can misjudge scope.

### 6.3. Granted privilege layer

Do not merely check whether a ticket exists. Verify that the ticket or request binds accurately to:

- Requester and execution account.
- Asset, environment, and target object.
- Permitted operation types.
- Validity time window.
- Additional approval conditions.
- Receiving session or workload.

For example: a request permitting cache cleanup in `/srv/pam-lab/cache` does not permit deleting business data in another directory. When matching paths, use path-component relationships after proper normalization; string prefix checks can mistakenly accept a path like `/srv/pam-lab/cache-archive`.

Approval information must come from an authoritative system. A comment entered by the actor containing a ticket ID is insufficient to prove the command falls within approved scope.

### 6.4. Correlation layer

A single event may not suffice. Consider an illustrative sequence of observations:

~~~text
T0: JIT session opened to read service status
T1: request observed to modify audit configuration
T2: permission change operation observed on sensitive data
T3: deletion operation observed outside request scope
~~~

Correlating this sequence can raise investigation priority. However, use event time, ingestion-lag bounds, and session-link reliability. Two events close in time do not by themselves prove causality.

Correlation must bind by appropriate identifiers: same session, same process or parent-child relationship, same identity, and asset. For remote jobs, a correlation ID or target-system audit may be needed; do not rely solely on common usernames.

### 6.5. Anomaly layer

Baselines help detect rare activity: new tools, new targets, sharp increases in asset counts, or operations mismatched with roles. This is a supplemental signal. Rarity does not equate to danger, and frequent behavior does not automatically become legitimate.

Do not use anomaly models to bypass rules protecting critical resources. Training data must avoid treating long-standing improper behavior as standard activity.

## 7. An illustrative explainable rule

The schema below is a synthetic design to express concepts. It is not a configuration importable directly into a SIEM or PAM.

~~~yaml
rule:
  id: PAM-DANGER-DELETE-OUTSIDE-SCOPE
  version: 1
  purpose: Detect broad-scope deletion outside granted privileges
  required_evidence:
    - operation_class
    - effective_identity
    - resolved_asset
    - target_scope
    - authorization_scope
  match:
    operation_class: destructive_delete
    elevated_execution: true
    target_criticality: high
    authorization_scope_match: false
  unknown_handling:
    missing_target: review_with_incomplete_context
    missing_authorization: review_with_incomplete_context
    partial_parse: request_additional_telemetry
  result:
    severity: high
    confidence: derived_from_evidence
    response: alert_and_require_review
  lifecycle:
    owner: pam-detection-team
    exceptions_require_expiry: true
~~~

Rules must include tests for both match conditions and insufficient-data conditions. Decision flow can be expressed as:

~~~text
If operation class cannot be determined:
    return NEEDS_CONTEXT and missing fields

If operation is not in the group this rule protects:
    return NO_MATCH_FOR_THIS_RULE

If target, effective privilege, or granted privilege is unclear:
    return NEEDS_CONTEXT; do not automatically mark as allowed

If dangerous operation on critical resource is out of scope:
    create finding with evidence and rule version

If operation falls under a valid, scoped, unexpired exception:
    record EXCEPTION_APPLIED with the exception used

If remaining conditions are not met:
    return NO_MATCH_FOR_THIS_RULE
~~~

`NO_MATCH_FOR_THIS_RULE` means only that this rule did not match. It is not a conclusion that the entire activity is safe. Other rules may still detect other violations on the same event.

In real systems, separate two decisions: analytical outcome and control action. A `NEEDS_CONTEXT` field may trigger an alert or approval request; whether to deny execution when context is missing depends on predefined policy and control-point capability.

## 8. Severity, confidence, and explainable evidence

Severity describes potential impact; confidence describes the certainty of the conclusion. Do not merge them into an unexplainable single number.

| Scenario | Expected severity | Expected confidence | Reasonable handling |
| --- | --- | --- | --- |
| Deleting critical data, full arguments and target audit | High | High | Prioritize investigation, verify impact, and apply playbook |
| Delete pattern seen but arguments truncated | Potentially high | Low or medium | Collect additional data, state unknowns explicitly |
| Clearing cache within approved scope | Resource-dependent | High on scope determination | Record activity and exception if applicable |
| Dangerous string seen only in documentation output | Low for execution rule | High if parser distinguishes it | Do not misclassify as an executed command |
| Script run with admin privileges not understood | Not fully determined | Low | Flag visibility gap, apply appropriate policy |

If scores are used to queue alerts, call them internal priority scores. Do not interpret a score of 80 as an 80% probability of attack without a calibrated and validated probability model.

A good finding needs to show responders:

- Matched rule and version.
- Session, requester, and effective identity.
- Inferred asset and target object, with certainty level.
- Operation class and risk-bearing parameters.
- Granted privilege scope and mismatch points.
- Related source events.
- Observed execution state.
- Missing data and recommended actions.

Example explanation: "Detected recursive deletion operation executed by effective account `root` on an asset labeled critical. Observed target is outside the request's cache-clearing scope. Current sources confirm the process started; no evidence confirms deletion outcome yet."

This description is more concrete than "malicious command" and helps responders separate what is known from what still needs verification.

## 9. Placing detection in the right PAM role

### 9.1. Post-event detection vs. pre-execution control

Log analysis typically occurs after a command is requested or executed. It supports alerting, investigation, and impact assessment. Do not call this mechanism pre-execution prevention unless a genuine control point sits ahead of the operation.

Pre-execution blocking is reliable only when the system can intervene at the right layer: privilege mechanisms limiting operations, constrained management endpoints, protocol-aware gateways, or resource-control APIs. Blocking a string in a terminal does not automatically cover scripts, binaries, GUIs, and all other access paths.

JEA and least privilege reduce the set of operations an account can perform. JIT limits how long privileges remain valid. Dangerous command detection adds visibility and response; it does not replace least-privilege design.

### 9.2. Choosing responses by impact and certainty

Responses can be tiered:

1. Structured logging for investigation.
2. Prioritized alerting with linked evidence.
3. Requiring confirmation or additional approval at a supporting control point.
4. Denying a specific operation under tested policy.
5. Revoking new grants, closing sessions, or isolating per authorized playbook.

Do not default to closing every session immediately upon seeing a risk keyword. Interrupting an active maintenance operation can leave partial state. Conversely, for clear destructive operations on critical resources, waiting for manual handling may fail protection goals. Decisions must be pre-designed per resource class and control capability.

Closing a session does not guarantee child processes have stopped. Revoking a vault checkout does not guarantee credentials have been rotated or tokens invalidated on target systems. Playbooks must separately verify session state, credentials, JIT grants, and ongoing activity.

### 9.3. Investigating a finding

Responders first verify source data and alert scope, then reconcile the request with the asset owner or approver via an authoritative channel. Next, inspect target audits to determine changes, impact, and related access paths.

Conclusions may include legitimate activity, process violation, operator error, suspicious behavior, or insufficient evidence. Do not force every alert into two labels: "attack" and "safe." Record conclusion rationale, referenced events, and actions taken for auditing and rule tuning.

## 10. Managing exceptions and reducing false alerts

Exceptions must be narrow and time-bounded. A maintenance exception should bind by account or workload, asset, path or resource type, operation, timeframe, and authoritative request.

Do not use overly broad exceptions such as "ignore all commands from the admin group" or "ignore all commands during maintenance hours." Legitimate accounts can be compromised; valid activity on one asset does not justify extending across the entire infrastructure.

When an exception matches, the system should still record the activity and exception ID used. Notifications to on-call responders may be reduced per policy, but do not delete evidence simply because the activity was approved.

If many false positives arise, identify the root cause before loosening rules:

- The parser is mistaking printed output for commands.
- Target context is missing or inventory is stale.
- The approval model cannot express actual operations.
- Legitimate automated workflows lack clear identity and provenance.
- The rule identifies risk accurately but the response is overly aggressive.

Tuning the parser, context, or workflow is usually more accurate than adding tool names to a global allowlist.

## 11. Testing with synthetic data and replay

Test suites should include positives, negatives, missing-data cases, and structural variants. You do not need to run destructive commands to prove a rule recognizes a log pattern.

| ID | Synthetic data or scenario | Expected outcome |
| --- | --- | --- |
| T01 | Recursive delete outside request scope on critical resource | Rule matches, states exact mismatch point |
| T02 | Cache cleanup on right asset, scope, and time | Recorded as policy-compliant activity |
| T03 | Delete-shaped string inside data of a print command | Not treated as delete operation execution |
| T04 | Tool name with full path, reordered flags with same meaning | Recognized consistently if parser supports it |
| T05 | Operation via elevation wrapper and child process | Preserves session link, recognizes supported layers |
| T06 | Target contains unresolved variable, missing expanded argument | `NEEDS_CONTEXT`, not auto-allowed |
| T07 | Truncated arguments or event missing required working directory | Lower confidence, list missing data |
| T08 | Exception matches operation but is expired | Exception not applied |
| T09 | Same namespace but different cluster than approved | Do not conclude same scope |
| T10 | Duplicate event resent | Does not create duplicate incidents, preserves needed ingest trail |
| T11 | Telemetry reports `DENIED` at a control point | Do not assert execution or impact occurred |
| T12 | Evidence of process launch without target audit yet | Keep `PROCESS_STARTED` state |
| T13 | Script unparseable due to syntax error or parser limit | Return partially parsed/incomplete state |
| T14 | Path resembles allowed prefix but belongs to another directory | Do not apply exception via string prefix |
| T15 | Valid request but effective account differs from constraint | Report identity scope mismatch |
| T16 | Collector heartbeat lost while privileged session remains active | Emit separate visibility-gap signal |

Each test saves input, context, parser version, rule, and expected result. Test explanations as well, not just match labels: a rule matching for the wrong reason can still produce seemingly right results on a small dataset.

Historical replay helps estimate expected alert volume, but incompletely labeled data shows only rule behavior on observed sets. It does not by itself prove recall across all possible dangerous behaviors.

To test blocking mechanisms, use a dedicated lab environment, synthetic resources, and harmless operations designed to pass through the exact control flow. Verify both that only the intended operation is blocked and that other operations in the session are not disrupted.

## 12. Operational metrics and gradual rollout

Metrics should help separate detection effectiveness from data quality:

| Metric | Meaning | Common misconception |
| --- | --- | --- |
| Telemetry coverage | Share of in-scope sessions or assets having required data | Having login logs does not mean having sufficient command logs |
| Parse success and partial rate | Share of data parsed with sufficient structure | Raising success by ignoring errors hides blind spots |
| Context resolution rate | Share of events mapped to target, privilege, and request | Assigned but wrong context is not success |
| Precision on evaluated set | Share of findings accurate per defined criteria in that set | Does not automatically represent all assets and time periods |
| Behavioral test coverage | Risk groups with tests and expected results | Do not call this system-wide recall |
| Detection latency | Time from event to finding per chosen definition | Separate source, ingest, and processing latency |
| Exception and expired-exception rate | Dependence on exceptions and governance effectiveness | Many exceptions can mask poor rule design |
| Response quality | Handling time, accurate decisions, and side effects | Fewer alerts does not necessarily mean lower risk |

Rollouts typically begin in observe-only mode on an asset set with clear owners. After verifying data, tests, and operational load, prioritized alerts can be enabled. Enabling automated response must be tested separately with rollback paths, stop points, and specific handling responsibilities.

Each rule change should have a version, owner, rationale, and test evidence. Limited rollout on one group can precede expansion. If a new parser sharply increases missing-data states or causes false blocks, roll back to the tested version and preserve events for analysis.

When collectors or context systems fail, decisions to continue or deny privilege grants must follow pre-established policy per resource class. Generate separate health alerts; never let infrastructure failures turn into concluding every command is safe.

## 13. Applied exercise

An operations team receives a JIT session to clear cache on a test host. The request binds a specific target account, directory, and validity window. The detector receives three events:

1. A process performs deletion inside the approved cache directory.
2. A process performs deletion in another directory; arguments are complete, but no target audit result exists yet.
3. An output line contains an example of a delete command, with no corresponding execution event.

Design separate outputs for each event, including observation state, privilege scope, severity, confidence, explanation, and action. Then add variants: expired request, missing working directory, or effective account not matching the approved account.

Reasonable outputs should show that the first event may fit scope; the second needs alerting for out-of-scope operation without concluding data loss; the third lacks basis to classify as an executed deletion. Missing-data variants must explicitly state unknowns rather than silently converting into allow.

## 14. Principles to maintain

Dangerous command detection is valuable when it connects operation structure, resources, granted privileges, and execution evidence. Good design preserves protected source data, does not equate keywords with behavior, does not equate administrative privilege with permission to do anything, and does not equate alerts with confirmed outcomes.

In PAM, this mechanism works alongside privilege inventory, least privilege, JIT/JEA, vaults, and auditing. Detection provides visibility into deviations; privilege control reduces impact capability; target-system evidence verifies what actually happened.
