# Pattern matching in privileged command analysis

## 1. Why does PAM need command pattern matching?

An access session approved by PAM can still contain operations beyond the original purpose. An operator might use the right account, the right target host, and the right maintenance window, yet execute a command outside work scope. Therefore, login and authorization controls must be paired with visibility into actions after the session begins.

**Pattern matching** is checking whether observed data satisfies a specified condition. In command analytics, conditions can apply to program names, arguments, target resources, recorded statements, or a group of event fields.

For example, an organization wants to detect requests to stop the log-collection service on production hosts. A useful pattern must distinguish:

- Checking service status versus changing service state.
- Test hosts versus production hosts.
- Denied requests versus operations with confirmed successful outcomes.
- Work approved for the exact resource versus generic exceptions.

If you merely search for the string `auditd` across every command line, both status checks and reading documentation can trigger alerts. Conversely, matching only one exact full string may miss other representations of the same action.

The goal of this lesson is to build patterns that are **operationally meaningful, explainable, and testable**. Pattern matching supports session monitoring, detecting privilege misuse, and producing investigative evidence; it does not by itself prove user intent.

## 2. Start from the business question, not from regex

A rule should begin with a concise description:

> Detect requests to stop the log-collection service on production assets, executed by an identity using elevated privileges.

From this description, extract four components:

| Component | Question to answer | Example in lesson |
| --- | --- | --- |
| Action | What is the user requesting to do? | Stop a service |
| Target object | Which resource is affected? | Managed logging service |
| Context | What conditions make the action notable? | Production asset, elevated privilege |
| Evidence | What data confirms the conditions? | Execution event, arguments, asset metadata |

Only then choose the appropriate fields and matching method. If the source already separates program name and argument list, structured matching is usually clearer than a long expression over raw command strings.

The rule must also state **what not to conclude**. For instance, detecting a request to stop a service is insufficient to state the service has stopped, logs were lost, or the account was compromised. Those conclusions require execution outcomes and corroborating data.

Within PAM scope, this question also connects detection with least privilege and JIT/JEA: after discovering operations that frequently exceed authorization purpose, the organization can review privilege scope or permitted administrative methods.

## 3. Choosing the right data layer to match

The same activity can appear across multiple sources with differing reliability and detail.

| Data layer | Strengths | Limitations to document in the rule |
| --- | --- | --- |
| Terminal lines or session recordings | Tied to PAM session, useful for reviewing sequence | May include partially typed commands, display output, truncated strings, or control characters |
| Shell history | Easy to cross-check some interactive operations | Not a complete or immutable source; recording depends on configuration |
| Process creation events | Can provide observed program and arguments | Does not by default see every shell builtin, script content, or in-process API calls |
| Target system admin logs | Close to managed actions and resources | Requires mapping identity, session, and time with PAM sources |
| Business-outcome events | Useful to confirm actual changes | May arrive late or lack direct linkage to the command |

An output line containing a keyword does not mean the user executed a command containing that keyword. A created process does not mean the internal task succeeded. A session with no matching records also does not mean the session is safe if monitoring sources are missing data.

Rules must specify `event_type`, collection source, and fields used. If only terminal data exists, alert names should reflect that, e.g., "Matching string observed in session," rather than "Change operation succeeded."

### Event model used in examples

This is an illustrative schema for the lesson, not configuration for a specific PAM product:

```json
{
  "event_id": "evt-1042",
  "event_time": "2026-01-15T09:15:12Z",
  "event_type": "process_execution",
  "session_id": "pam-session-042",
  "actor_id": "operator-17",
  "effective_identity": "root",
  "asset_id": "server-prod-07",
  "environment": "production",
  "executable_path": "/usr/bin/systemctl",
  "executable_name": "systemctl",
  "argv": ["stop", "auditd.service"],
  "collection_status": "complete",
  "normalizer_version": "cmd-normalizer-3",
  "raw_event_ref": "evidence/evt-1042"
}
```

`effective_identity` indicates the active privilege context; `actor_id` supports tracing back to the accountable human or workload. For shared accounts, PAM data is needed to link these two identities. Do not infer the actor solely from the target account name.

## 4. Pattern matching types and when to use them

### 4.1. Exact matching

Exact matching fits finite value sets, for example:

```text
event_type == "process_execution"
environment == "production"
argv[0] == "stop"
```

The advantage is easy explainability, few unexpected hits, and generally straightforward testing. The disadvantage is needing to manage verified equivalent representations, such as service names with or without the `.service` suffix.

Do not apply one lowercasing rule to every field. Asset names, file names, identifiers, and arguments can have different case-sensitivity rules depending on the system. Normalization must follow the semantics of each field.

### 4.2. Value lists

If only a few resources require monitoring, using a set of values is usually clearer than regex:

```text
target_service IN {"auditd", "auditd.service"}
```

This list should originate from inventory and be managed as part of the rule. When the organization uses a different service to collect logs, update the target set according to actual assets instead of assuming all hosts use the same name.

### 4.3. Prefix, suffix, and glob

Prefixes or suffixes are useful for structured namespaces. Globs are often used for name or path patterns, though wildcard semantics depend on the execution engine.

For example, `*` in a glob engine does not have the same meaning as `*` in regex. Some glob engines handle directory separators in specific ways. Do not port patterns verbatim from one product to another without testing.

Prefix path matching also requires component boundaries. A prefix `/srv/admin` can accidentally match `/srv/admin-backup`. If the requirement is a directory and its children, express that explicitly.

### 4.4. Regular expressions

Regex is useful when a data field has a string format requiring recognition. The following example describes a few simple values:

```regex
^(?:auditd|auditd\.service)$
```

This pattern makes sense when the input is **an already-separated service name field**, not an entire command line. Start and end anchors prevent partial matches inside other names.

Another example, once the set of paths recorded by the source is established:

```regex
^(?:/usr/bin/)?systemctl$
```

The pattern above only illustrates accepted representations in the lesson. It does not prove the executable file is a trusted program, cover every installation location, or verify file contents. If program verification is required, use additional data such as resolved path, package origin, or system-appropriate trust attributes.

Regex must be tied to the engine name and API usage. One engine may support syntax another does not; substring search functions also behave differently from full-match functions. Do not assume a pattern "right in a test tool" is right in the production processor.

### 4.5. Structured matching

With normalized events, intent can be expressed directly:

```text
executable_name == "systemctl"
AND parsed.action == "stop"
AND parsed.target_service IN protected_logging_services
AND environment == "production"
AND privileged_context == true
```

Here, `parsed.action` and `parsed.target_service` must be produced by an appropriate parser, accompanied by parse status. Do not assume `argv[0]` is always the action if the program allows options before it.

This approach reduces dependence on whitespace, quotes, and option order. In return, parser quality becomes part of rule reliability.

## 5. Normalizing data while preserving evidence

The processing pipeline should retain both raw and derived data:

```mermaid
flowchart LR
    A["Raw event"] --> B["Store evidence and source identifier"]
    A --> C["Check schema and quality"]
    C --> D["Parse by source type"]
    D --> E["Normalized fields with provenance"]
    E --> F["Match conditions"]
    F --> G["Add context and exceptions"]
    G --> H["Alert and evidence"]
```

Normalized data serves search, correlation, and detection. Raw data serves verification, explanation, and investigation. Never overwrite raw data with normalized results.

### What can be normalized under control

- Standardize time representation while keeping both event time and ingestion time.
- Map assets to stable inventory identifiers.
- Split fields according to source-published schemas.
- Normalize equivalent service names when equivalence rules are verified.
- Record parser name, parser version, and parsing completeness.

### Practices that easily alter meaning

**Global whitespace collapsing.** Whitespace inside quoted strings can be part of an argument. Arbitrary collapsing can erase differences between two inputs.

**Stripping all quotes.** Quotes affect how shells split arguments and treat special characters. Removing them before understanding syntax can produce an "imaginary" command the user never executed.

**Simple space splitting.** Arguments with spaces, escapes, and quoted strings will split incorrectly. For events that already have an argument array, prefer that array.

**Unbounded iterative decoding.** A string that looks encoded does not automatically need decoding. If analysis requires it, record decoding layers, bound resources, and store provenance for each result.

**Executing to see what a command means.** The analyzer must never invoke a shell, `eval`, or execute user commands to "normalize." Data analysis must never turn into data execution.

If deterministic parsing fails, keep an unknown state rather than forcing a valid result. That state can emit a data-quality signal or ask an analyst to inspect the session.

## 6. Designing a sample rule with clear scope

The rule below detects **requests to stop a logging service**, without confirming the service stopped. `parsed.*` fields are output of a tested parser; if the source lacks sufficient data, the rule returns insufficient evidence.

```yaml
rule_id: PAM-CMD-LOGGING-STOP
rule_version: 3
purpose: Detect requests to stop logging service on production assets
mode: detect
required_event_type: process_execution
required_fields:
  - event_id
  - session_id
  - asset_id
  - actor_id
  - environment
  - privileged_context
  - parsed.program
  - parsed.action
  - parsed.target_service
  - parsed.status
conditions:
  environment_equals: production
  privileged_context_equals: true
  parser_status_equals: complete
  program_equals: systemctl
  action_equals: stop
  target_service_in:
    - auditd
    - auditd.service
on_match:
  finding: privileged_logging_stop_requested
  base_severity: high
  retain_raw_event_reference: true
on_missing_data:
  result: insufficient_data
```

This is an author's model to express logic. Do not paste this YAML verbatim into a product without translating it to that product's schema and actual capabilities.

### Technical conditions and operational conditions

A rule has two separate evaluation layers:

1. **Detection layer:** does the event indicate an action requiring tracking?
2. **Handling layer:** how should the alert be prioritized, is there a valid exception, and who receives it?

A valid change ticket does not erase the fact that the action occurred. It may shift workflow from urgent investigation to maintenance logging, while the match result and evidence are still retained.

Nor should a missing ticket automatically be assumed to be an attack. It is a contextual attribute for investigation, while the actual cause could be process violation, integration failure, or an identity issue.

## 7. Using three states instead of a single boolean

A match returning only `true/false` easily hides missing-data cases. Distinguish:

| Outcome | Meaning | Typical handling |
| --- | --- | --- |
| `MATCH` | Sufficient data and pattern conditions satisfied | Store finding, enrich context, handle per policy |
| `NO_MATCH` | Sufficient data but conditions not met | Do not generate a finding for this rule |
| `INSUFFICIENT_DATA` | Insufficient evidence to evaluate properly | Track data quality or investigate further |

`NO_MATCH` means only that the event did not match this specific rule; it is not a "safe" label for the entire event or session.

Illustrative pseudocode:

```text
function evaluate(event, rule, inventorySnapshot):
    if event.event_type != rule.required_event_type:
        return OUT_OF_SCOPE

    if requiredFieldsMissing(event, rule):
        return INSUFFICIENT_DATA("missing_required_field")

    if event.collection_status != "complete":
        return INSUFFICIENT_DATA("incomplete_collection")

    if event.parsed.status != "complete":
        return INSUFFICIENT_DATA("parser_incomplete")

    if event.environment != "production":
        return NO_MATCH

    if event.privileged_context != true:
        return NO_MATCH

    if event.parsed.program != "systemctl":
        return NO_MATCH

    if event.parsed.action != "stop":
        return NO_MATCH

    if event.parsed.target_service not in inventorySnapshot.loggingServices:
        return NO_MATCH

    return MATCH(
        reason = "privileged_logging_stop_requested",
        event_id = event.event_id,
        rule_version = rule.version,
        inventory_version = inventorySnapshot.version
    )
```

In a concrete implementation, the system can filter out-of-scope events before checking all other fields. What must be preserved is that **missing critical fields must never silently turn into `NO_MATCH`**. Evaluation order and event-counting rules must be documented so metrics can be reconciled.

If an asset has not been mapped to an environment, do not default it to a test environment. If PAM identity cannot be linked, do not treat the actor as unprivileged. Such defaults create blind spots.

## 8. Exceptions must be narrow, time-bounded, and audited

Exceptions are often necessary for maintenance, testing, and incident response. A good exception specifies who, doing what, on which resource, and during what timeframe.

```yaml
exception_id: EX-LOGGING-MAINT-017
applies_to_rule: PAM-CMD-LOGGING-STOP
actor_id: operator-17
asset_ids:
  - server-prod-07
allowed_action: stop
allowed_target_service: auditd.service
valid_from: "2026-01-15T09:00:00Z"
valid_until: "2026-01-15T09:30:00Z"
change_reference: CHG-017
approved_by_role: security-operations-approver
retain_match_evidence: true
```

This example is also an illustrative schema. Approval must be verified from an authoritative workflow source; do not trust a ticket string typed by the user in a command line.

Do not create "ignore all administrator commands" exceptions. That removes the very subject PAM needs to govern. Exceptions scoped to an entire account group, an entire subnet, or all break-glass sessions also easily broaden exemption beyond need.

For break-glass, organizations may accept emergency operations while still increasing monitoring, recording justification, and conducting post-event review. Emergency accounts are not a reason to erase trails of matched patterns.

For actions needing blocking, the precedence between allow and deny conditions must be specified separately in enforcement policy. Do not treat alert-noise suppression rules as execution authorization.

## 9. Testing patterns with both positive and negative cases

A pattern tested only with expected positive examples easily creates false confidence. Test suites must include cases that look similar but have different meanings.

The command lines below are illustrative data for analysis; they are not execution instructions on a live system.

| Case | Data or context | Expected outcome | Reason |
| --- | --- | --- | --- |
| T01 | `systemctl stop auditd.service`, production, elevated privilege, complete parser | `MATCH` | Matches program, action, and target object |
| T02 | `systemctl status auditd.service`, same context | `NO_MATCH` | Status check only |
| T03 | `systemctl stop app-demo.service`, same context | `NO_MATCH` | Not in rule's logging service set |
| T04 | `systemctl stop auditd`, parser maps verified equivalent name | `MATCH` | Equivalent representation within supported scope |
| T05 | `systemctl stop auditd.service`, verified test environment | `NO_MATCH` | Outside this pattern's production condition |
| T06 | Terminal output line merely containing the T01 string | `OUT_OF_SCOPE` | Not a required execution event |
| T07 | T01 but source reports truncated arguments | `INSUFFICIENT_DATA` | Insufficient reliable data to evaluate |
| T08 | T01 with maintenance exception matching all conditions | `MATCH`, handled per exception | Retain finding, alter handling workflow |
| T09 | T01 but asset environment undetermined | `INSUFFICIENT_DATA` | Must not assume test environment |
| T10 | T01 recorded twice with same event ID and source | One finding after deduplication | Do not duplicate one piece of evidence |
| T11 | Running a generically named script without visibility into inner commands | Do not conclude inner actions | Requires additional sources or different rules |
| T12 | T01 but operation rejected by target system | `MATCH` on request, outcome failed | Requested behavior differs from change outcome |

### What other layers should the test suite cover?

**Name boundaries.** Test similar service names, longer strings, empty fields, and wrong data types. The goal is to avoid unintended partial matches.

**Supported representations.** Test program paths, service suffixes, and option positions actually understood by the parser. Unsupported representations should appear in parser statistics rather than being hidden.

**Data quality.** Test late-arriving events, missing session IDs, lost asset mappings, and truncated data. Results must show observation limits.

**Processing cost.** Test long inputs, near-match strings that fail at the end, and bursts of concurrent events. A pattern accurate in content that stalls the pipeline still fails operational needs.

Every change to regex, parser, service sets, or exception logic requires re-running relevant cases. Keep sanitized test datasets alongside rule versions so results are reproducible.

## 10. Measuring quality without fabricating good numbers

Two common metrics for labeled datasets:

```text
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)
```

Where:

- **TP:** events belonging to the target behavior that were detected.
- **FP:** events not belonging to the target behavior that generated that finding.
- **FN:** events belonging to the target behavior that were missed.

Labels must be defined according to rule purpose. If a rule identifies "requests to stop a service," an approved stop still matches the pattern. It may be an alert not needing investigation per procedure, but it is not automatically a detection error.

For example, a test set has 20 events belonging to the target behavior. The rule detects 18 events and produces 6 false findings on other events:

```text
TP = 18
FN = 2
FP = 6

Precision = 18 / 24 = 75%
Recall    = 18 / 20 = 90%
```

These rates describe only the labeled dataset in use. Do not infer system-wide recall when missed events are unknown.

Besides precision and recall, observe:

- Percentage of events parsed successfully.
- Missing-field rate and truncation rate.
- Latency from occurrence to finding creation.
- Number of duplicate findings.
- Exception rate and number of expired exceptions.
- Alert volume by asset, user group, and shift.

Do not omit `INSUFFICIENT_DATA` events from reports without stating their count. A detector with high precision that evaluates only a small fraction of traffic may have poor coverage.

## 11. Avoiding stalling regex and overly broad patterns

Command inputs can be long or unusual. If a regex engine uses backtracking, certain constructs can incur high processing costs on non-matching inputs. Patterns containing nested quantifiers like `(a+)+$` illustrate the risk, not patterns to deploy to production.

Design principles:

1. Use exact matching or value sets when sufficient to express conditions.
2. Apply regex to short, strongly typed fields after schema validation.
3. Avoid nested quantifiers and overlapping alternation branches unless necessary.
4. Bound input size and processing resources according to engine capabilities.
5. Record regex timeouts or errors as evaluation errors, not `NO_MATCH`.
6. Test performance with both valid data and near-match failing data.

Size limits must accompany truncation flags. If a pipeline truncates a line and matches the remainder, results may not reflect the full action. Do not treat "pattern not seen in truncated part" as evidence that no behavior occurred.

Do not interpolate values from tickets, asset names, or user data directly into regex. If building a pattern from literal values is needed, use engine-appropriate escaping or switch to field comparisons. This prevents data from inadvertently altering pattern structure.

## 12. From a single pattern to session correlation

One command pattern typically provides only one signal. Combining it with PAM and target-system data helps determine handling priority.

Example sequence to examine:

```text
09:10  JIT session granted to check application status
09:12  User accesses the exact granted host
09:15  Request observed to stop logging service
09:16  Target system records service state change
09:18  No matching change ticket within session scope
```

This data supports investigating activity that may exceed authorization purpose. It still needs reconciliation against actual work and incident response procedures.

When correlating, prefer stable identifiers such as `session_id`, `asset_id`, `actor_id`, and process relationships if available. Do not join solely on account name, as multiple sessions may use the same target account.

Time windows must account for late-arriving events and clock skew. "Arriving at pipeline first" does not always mean "occurring first." Retain source time, receive time, and clock reliability.

Correlation must also have boundaries: one finding must not turn into suspicion against everyone in a group just for sharing a jump host. Each conclusion must point to the specific events and relationships supporting it.

## 13. Distinguishing detection from execution blocking

In PAM, the same pattern can be used to alert, require approval, or block. These three purposes have different requirements.

| Purpose | Key requirements | Risk if poorly designed |
| --- | --- | --- |
| Recording and alerting | Coverage, explainability, deduplication, and context enrichment | Missed detections or excessive alert noise |
| Requiring additional confirmation | Clear approver, duration, and action definition | Operational delays or approvals with wrong scope |
| Blocking execution | True blocking point in execution path, sufficiently accurate parser | False blocks, disruption, or false sense of control |

An event analyzed after a process has already run cannot retroactively block the action that occurred. If a tool only observes the terminal, it also does not by default control all processes, APIs, or other access paths.

Before using a pattern to block, define controlled channel scope clearly and test on legitimate task sets. Policies for parser failures or unresponsive sources must be designed per system; there is no single default suitable for all environments.

Pattern matching does not replace restricting privileges. For repetitive tasks, a JEA workflow or narrowly scoped administrative operation usually reduces the ability to perform out-of-scope actions from the start.

## 14. Evidence to retain to explain a match result

An alert containing only "matched regex" poorly supports investigation. At minimum, include:

| Evidence group | Content to retain |
| --- | --- |
| Identifiers | Event ID, session ID, asset, actor, and effective identity |
| Rule | Rule ID, version, satisfied conditions |
| Data | Raw event reference, normalized fields, and matched field portion |
| Quality | Collection status, parser, truncation, or evaluation errors |
| Context | Inventory, change ticket, exception, and versions used |
| Handling | Finding ID, assignee, decision, and response times |

To reproduce results, retain relevant versions or snapshots. If inventory or exceptions change after the event, re-running against current data may yield different results. Distinguish "evaluation against state at that time" from "re-evaluation under current policy."

Commands and arguments can contain credentials, tokens, or sensitive data. Do not copy verbatim into widely broadcast notifications. The evidence-storage layer can enforce stricter access controls; the alerting layer displays appropriately redacted data while keeping identifiers for authorized retrieval.

Redaction also requires control: if pre-match redaction strips necessary fields, detector coverage may drop. Architecture must define matching placement, redaction placement, access permissions, and retention periods per practical requirements.

A hash helps verify certain forms of tampering against collected data, but does not by itself prove the source recorded everything or that the entire collection chain is trustworthy. Completeness and integrity are two different requirements.

## 15. Rule operations and improvement

A rule needs an owner, scope, and lifecycle. Documentation should include purpose, supported sources, parser limits, test data, handling criteria, and rollback procedure.

A phased rollout approach:

1. Run on labeled test datasets and verify expected results.
2. Run in observation mode with real sources to measure coverage and noise.
3. Review findings with operations and security teams.
4. Enable alerts for a selected asset scope.
5. Monitor parser errors, latency, and alert volume.
6. Expand after evidence supports the new scope.

When administrative programs, log formats, or PAM tools change, re-check parsers and test suites. When a new rule causes issues, roll back the rule version under control; do not turn off all collection or delete evidence to reduce alerts.

Repeated findings are also input for improving privilege governance. For example, many "status-check only" sessions frequently performing configuration changes may show an overly broad privilege model or insufficiently specific JIT purpose descriptions.

## 16. Applied exercise

A team has a current rule:

```text
If command string contains "auditd" then create a high-severity alert.
```

The dataset includes:

- E01: viewing logging service status on production.
- E02: requesting to stop logging service on production, elevated privilege.
- E03: terminal documentation output mentioning the logging service.
- E04: requesting to stop logging service on a test host.
- E05: execution event on production with truncated arguments.
- E06: same action as E02, with a maintenance exception matching actor, asset, and timeframe.

Redesign the rule to detect requests to stop the logging service on production and determine the outcome for each event.

### Suggested answer

First, restrict the source to events representing execution requests or corresponding administrative actions. Next, use parser-verified program, action, and target object, combined with environment and effective privilege.

- **E01:** `NO_MATCH` because the action only checks status.
- **E02:** `MATCH`; supplement with execution outcome before concluding the service stopped.
- **E03:** `OUT_OF_SCOPE` because this is terminal output, not an execution request event.
- **E04:** `NO_MATCH` for a production-only rule; environment must be verified.
- **E05:** `INSUFFICIENT_DATA`; handle data-quality issue and look up supplemental sources.
- **E06:** `MATCH` and handle under valid exception; continue retaining evidence.

If E02 is recorded by three different sources, do not assume it was executed three times. Correlate and deduplicate using identifiers, relationships, and the reliability of each source.

After the exercise, learners should be able to explain: what the pattern recognizes, which fields it relies on, which cases cannot be evaluated, and what additional evidence is needed before deciding how to handle the session. That is the foundation for command analytics to support PAM verifiably.
