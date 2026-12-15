# Identify Executed Commands

## 1. Investigation Objective in a PAM Incident

When a privileged session is suspected of anomalous behavior, the question "what commands did the user run?" is often the starting point. The answer supports concrete decisions: which assets to isolate, which privileges to revoke, which credentials to rotate, which data scope to inspect, and which evidence to preserve.

In Privileged Access Management (PAM), the authenticated identity must be linked to the access session, target account, privilege context, and asset activity. A line of text appearing in a terminal recording does not suffice to complete this chain. A user might type and delete characters, a command might be blocked by policy, a script might spawn multiple sub-operations, and an API request might continue executing after the PAM session closes.

After this lesson, learners should be able to:

- Distinguish intent, input data, accepted requests, execution, and observed effects.
- Choose appropriate evidence sources for interactive sessions, proxied sessions, and automated tasks.
- Construct timelines containing identities, assets, privilege levels, process relationships, and time tolerances.
- Handle tricky cases such as shell builtins, pipelines, scripts, multi-hop access, and missing logs.
- Write conclusions citing evidence and explicitly stating unknowns.

The goal is reconstructing activity from evidence collected within incident scope. Re-running suspicious commands in production can alter the scene and is not a method for verifying historical execution.

## 2. "Executed" Has Multiple Levels of Meaning

### 2.1. Separate Claims Requiring Proof

Suppose a terminal recording displays:

```text
sudo /usr/bin/systemctl reload inventory-demo.service
```

Multiple distinct claims arise from that line. Each claim requires its own evidence.

| Claim | Potential Supporting Evidence | Limitations to Retain |
|---|---|---|
| Character string appeared in session | Screen recording or terminal stream | Could be output, pasted text, or an edited line |
| String was sent to shell | Input capture with clear collection boundaries and semantics | Does not prove the shell accepted or finished running it |
| Privilege elevation request approved | PAM/sudo event showing outcome and target account | Does not prove business operation succeeded |
| Program executed | Process execution telemetry with host, arguments, and process ID | Depends on collector completeness and semantics |
| Program reported success | Exit event, exit status, or application response | Program success does not always equal desired business outcome |
| Service received reload action | Service logs or relevant service manager logs | Must distinguish request received from new config actually active |
| Change exceeded approval | Cross-check ticket, JIT/JEA, access window, and granted scope | Approval and execution outcome are two distinct evidence sets |

Do not collapse this entire table into a boolean `executed=true` field unless the system explicitly defines that field's exact meaning.

### 2.2. A Way to Record Verification Levels

Investigation records can use internal labels such as:

```text
OBSERVED_INPUT       Evidence exists of session input.
REQUEST_ACCEPTED     Evidence exists that control layer accepted the request.
EXECUTION_OBSERVED   Suitable evidence exists of execution.
RESULT_REPORTED      Outcome reported by program or service.
EFFECT_CORROBORATED  Additional source confirms related impact.
UNRESOLVED           Insufficient evidence to conclude the claim under review.
```

This is a lesson convention, not a mandatory schema across all PAM products. For denied actions, record `decision=denied`; for missing sources, record `unknown` and the reason. Never use `false` to mean "unknown."

Nor are these labels a mandatory ladder where every rung must appear. Process telemetry may exist while input recordings are missing. In that case, process execution can still be confirmed while which session originated it remains uncertain.

## 3. Map of Evidence Sources

### 3.1. Each Source Answers Part of the Question

| Source | Investigative Value | What Not to Infer Automatically |
|---|---|---|
| PAM login and session issuance logs | Principal, MFA, access request, target asset, granted account, session ID | Physical actor is always the identity owner |
| Gateway/proxy command logs | Requests visible at control layer, allow or deny decisions | All activity on target passed through this layer |
| Session recordings | Interactive progression, output, error messages, session milestones | Every displayed line was an executed command |
| OS/EDR execution telemetry | Program, arguments if captured, parent-child links, execution identity | Telemetry is always complete, untruncated, and uninterrupted |
| Sudo or privilege escalation logs | Elevation requests, source/target accounts, policy decisions | Every command run inside an elevated shell is logged individually |
| Pre-configured shell/script logs | Script content or executed items observed by that mechanism | Complete across all hosts or captures all resolved variables |
| Database, cloud, or app audits | Semantic actions, target objects, request IDs, processing outcomes | Client-side command strings are preserved verbatim |
| File, config, service, and network artifacts | Corroborating effects or states | Only one unique cause produced that state |
| Shell history | Leads for finding actions and expanding queries | Complete, tamper-proof record sufficient for attribution |

Prioritize checking collection semantics of actual sources. "Command log" might mean raw input, lines captured by a shell hook, policy decisions, or a summary extracted from recordings. Identical field names do not guarantee identical meanings.

### 3.2. Recordings and Process Telemetry Complement Each Other

Recordings often explain context: which files an operator viewed, what errors appeared, which tools they switched to. Process telemetry helps verify which program ran under which identity. Target service audits clarify what impact the request produced.

Three copies of the same event do not constitute three independent sources. If SIEM, the PAM dashboard, and downloadable reports all pull from the same gateway, they may depend on one sensor. Records should note both the viewing source and the original generating source.

### 3.3. Distinguish Recording Scope from Incident Scope

An SSH session recorded by PAM does not mean all host access was recorded. Consider coexisting channels: other sessions, service accounts, scheduled tasks, configuration management tools, APIs, consoles, or emergency access.

If configuration records only RDP video, text-based command searching may be limited. If a proxy observes only SSH, subsequent database connections or cloud API calls may require other audit sources. These limits must appear in conclusions rather than being masked behind a seemingly complete command list.

## 4. Binding Commands to Identities and Privilege Contexts

### 4.1. Build the Identity Chain Before Attributing

A common linkage model is:

```mermaid
flowchart LR
    A[Authenticated principal] --> B[JIT request or ticket]
    B --> C[PAM session]
    C --> D[Account on target asset]
    D --> E[Effective privilege context]
    E --> F[Shell or process]
    F --> G[Operation on asset or service]
```

Each edge requires linking evidence. PAM Session IDs often do not appear automatically in all OS logs; use mappings, login events, connections, or suitable telemetry. Linking solely via timestamps and shared accounts yields lower certainty than explicit correlation keys.

Example: principal `ops.lan` opens session `PAM-S-0241`, PAM uses target account `pam-maint`, which then elevates to `root`. Reports should record all three roles separately. Writing only "root executed" loses the original principal; writing only "Lan executed" may exceed evidence if the principal's credentials or session were hijacked.

### 4.2. Important Fields

An activity record should retain, when provided by sources:

- Authenticated principal and associated authentication method.
- Access request ID, ticket, approval, and JIT/JEA duration.
- Session ID, connection ID, and account used by PAM on target.
- Stable asset identifier, hostname at incident time, and tenant/container context if applicable.
- Login identity, process identity, and effective privileges when action occurred.
- Process identifier, parent process, shell, working directory, and executable.
- Arguments or command strings with explicit source descriptions and truncation/redaction status.
- Event ID/request ID, raw timestamps, evidence source, and citation offset.

PIDs can be reused. A numeric PID on a host is not a permanent identifier. Where possible, use sensor process instance IDs or combine host, boot instance, PID, and start time. Similarly, hostnames, IPs, and account names can change or be reused.

### 4.3. Service Accounts and Automated Pipelines

For automation, the actor may be a workload rather than a person typing at a terminal. The chain to trace may be:

```text
Approver or triggering event
→ pipeline run
→ runner/workload identity
→ secret or token retrieval
→ target connection
→ process or API request
```

A checked-out secret does not prove a specific command ran. A pipeline reporting success does not prove every sensitive operation inside the job was approved. Retain pipeline run IDs, job versions, corresponding artifacts/scripts, and target system request IDs.

## 5. Preserving Data Before Interpretation

### 5.1. Separate Originals from Derived Data

Retain raw exports of logs, recordings, session metadata, and related artifacts per organizational evidence workflows. Record who collected them, from which source, when, with which query scope, and using which tool. Filtering, timezone conversion, secret redaction, or transcript extraction must create derived data traceable back to originals.

An evidence manifest may contain:

```yaml
evidenceId: E-PAM-0241-01
sourceSystem: pam-gateway-a
sourceArtifact: session-export-PAM-S-0241
sessionId: PAM-S-0241
collectionTimeUtc: "2026-05-18T09:00:00Z"
collector: ir-analyst-02
collectionScope: "Full session export with metadata"
sha256: "<Actual SHA-256 of collected artifact>"
originalTimeZone: "UTC"
derivedArtifacts:
  - transcript-redacted-v1
```

Placeholders in examples must be replaced by actual collected data. Hashes verify whether an artifact changed since hashing; hashing alone does not prove the generating source is trustworthy or logs were complete before collection.

### 5.2. Retain Original Time Data

Store separately:

```text
event_time_raw        Timestamp recorded by source.
event_time_utc        Converted timestamp, if sufficient info exists.
ingest_time_utc       When central system received the event.
clock_offset          Measured or estimated skew, if available.
time_uncertainty      Error margin and basis for determination.
```

Never sort by ingest time and treat it as execution order. Logs can be buffered, forwarded late, or arrive out of order. If two events fall within clock error margins, do not assert causal order from a few milliseconds' difference.

### 5.3. Command Data May Contain Secrets

Arguments, environment variables, output, and recordings may contain tokens, passwords, keys, or personal data. Originals must be protected with case-scoped access controls and access auditing. Working copies or broader reports should redact data per procedure while retaining links to raw evidence and noting redacted portions.

Never paste raw commands into broadly viewable tickets, unapproved analytics services, or out-of-scope AI tools. If exposed credentials are discovered, route details to the incident's credential-handling track; redacting in reports does not make old credentials safe again.

## 6. Workflow for Identifying Executed Commands

### Step 1 — Lock Down the Question and Initial Investigation Window

Example question: "During session `PAM-S-0241`, did any privileged activity modify the inventory service on `app-demo-02` outside ticket scope?"

Identify the session, asset, account, timeframe, and actions to verify. Expand the window reasonably before and after the session to catch related logins, early processes, and lingering tasks. Explicitly note this is the initial search scope, adjustable per evidence.

### Step 2 — Check Source Coverage

Confirm whether recordings cover session start/end, whether audits ran during that window, and whether sensors stopped sending or logs truncated. Distinguish "query returned zero results" from "source logged completely and no matching event occurred."

If only fragmented history and video exist, output a candidate list with verification levels. Never title a report "complete list of executed commands" without coverage grounding.

### Step 3 — Link PAM Session to Target Activity

Cross-check session metadata with login events, accounts, connection addresses/IDs, and host identifiers. Account for concurrent sessions sharing an account or traversing the same gateway. One gateway IP may represent many sessions, so never use IP as the sole key to attribute commands to a principal.

Next, connect the initial session shell or process to child processes. If an edge cannot be connected, leave it undetermined rather than inventing links to make a diagram look complete.

### Step 4 — Compile Candidate Activities

Gather relevant records from recordings, command audits, process telemetry, and service audits. For each activity, preserve the raw string and originating source. Create normalized strings for searching or comparison only on derived copies.

One terminal line may correspond to multiple processes; multiple audit events may describe a single execution. Avoid forcing a 1:1 mapping between terminal lines and OS events.

### Step 5 — Explain How the Command Executed

Examine shell, executable, working directory, variables, aliases/functions, scripts, and effective privileges at that time. External program arguments often reflect expansions already resolved before execution, within what the source captures. Shell input strings and captured argument vectors can legitimately differ.

Do not use the host's current state to assert state at incident time. Script files, symlinks, environment variables, `PATH`, or binaries may have changed. When historical content is needed, locate appropriately timed snapshots, deployment artifacts, or captures and verify relevance.

### Step 6 — Cross-Check Outcomes and Effects

Look for completion events, output, application audits, and change traces. Record confirmed effects separately from hypothesized effects. An accepted request may return a job ID for asynchronous processing; track that job rather than treating the initial response as the final outcome.

For background commands, schedulers, or triggered services, continue tracing past session closure. Revoking JIT rights or terminating a PAM session does not prove all previously spawned processes, tokens, or tasks stopped.

### Step 7 — Document Verifiable Conclusions

Each finding should point to corresponding artifacts and event/offset locations. Reports should allow others to retrieve data, understand linkage bases, and recognize gaps without trusting the analyst's memory.

If new evidence alters conclusions, keep analysis version history. Never modify raw data to align with an updated narrative.

## 7. Constructs That Easily Mislead Command Reading

### 7.1. Terminal Lines Are Not Always Final Input

Terminals can contain control characters, backspaces, cursor movements, multi-line pastes, and full-screen TUI applications. On replay, text seen on screen may differ from byte streams sent or the final line processed by the shell.

Do not strip all control characters with a naive regex and treat the resulting transcript as raw evidence. When producing readable transcripts, log tool/version, processing method, and recording offsets. Corroborate with clearer-semantics sources when execution claims matter.

### 7.2. Shell Builtins, Functions, and Scripts

Example:

```sh
cd /srv/inventory-demo
export REGION=lab
printf '%s\n' "$REGION" | sort
```

Depending on shell and configuration, some operations execute inside the shell without spawning a corresponding external program execution. Searching process creation only for `cd` or `export` may miss activity that shaped subsequent commands' context.

A script named `maintenance.sh` likewise does not describe its full behavior. Script contents, parameters, sourced files, child programs, and conditional branches all shape outcomes. If you only know the script ran without having its content version at that time, state that limitation explicitly.

Never `source` or execute suspicious artifacts on an investigation machine "to see what it does." Static analysis on copies and approved dynamic analysis in isolated sandboxes are separate activities, not substitutes for historical evidence.

### 7.3. Pipelines, Conditionals, and Redirections

In a pipelined line, components may execute across multiple processes. A single exit status at line end does not describe each component's outcome; semantics depend on the shell and active options.

With `A && B`, seeing B in the input string does not prove B ran. With `A || B`, A's outcome and shell context are needed. File redirections may be processed by the shell before the external program executes; thus a program failing does not always mean zero file impact occurred.

Investigations must observe each meaningful action rather than keyword-searching entire command lines. When data cannot resolve branches or partial outcomes, keep claims appropriately scoped.

### 7.4. Wrappers and Nested Privileged Sessions

A log showing a user opening a privileged shell only confirms the observed elevation boundary. Commands inside may need process telemetry, I/O recording, or additional audits. Do not assume command controls at shell launch apply identically to everything run inside that shell.

When a session hops from gateway to host A and then to host B, commands seen on A may merely be connection-opening requests. Target evidence on B is needed to confirm subsequent activity. Tag the exact target asset per event rather than assigning the first hop's host to the entire timeline.

### 7.5. PowerShell, RDP, Databases, and Cloud APIs

For PowerShell, cmdlets and runspace actions can occur inside an existing process. Launch command lines of the PowerShell process alone will not reconstruct full activity. Cross-check script/module telemetry if configured and target resource audits.

For RDP, GUI actions can make changes without typed command lines. Session video helps identify actions, while system or application audits verify specific modifications.

For databases, tie queries to connection sessions and database identities; the OS account launching the client is not always the principal logged by the database. For cloud APIs, trace request IDs, workload identities, API actions, resources, and processing results. Avoid forcing all such activities into a shell-command mold.

## 8. Example Reconstruction of a Privileged Command Session

### 8.1. Scenario

Ticket `CHG-LAB-42` granted `ops.lan` access to `app-demo-02` to check service status. During session `PAM-S-0241`, monitoring alerted on a service reload action. The response team must determine whether execution exceeded approved scope.

The example below uses synthetic data with times represented in UTC. In real investigations, preserve raw times and note skew before comparing sources.

| Time UTC | Source / Evidence ID | Observation |
|---|---|---|
| 08:10:00 | PAM / P1 | Principal `ops.lan` opened `PAM-S-0241` using target account `pam-maint` |
| 08:10:03 | Host / H1 | Logged into `app-demo-02`; session and connection mappings reconciled |
| 08:12:01 | Recording / R1@00:02:01 | Displayed `systemctl status inventory-demo.service` and status output |
| 08:12:02 | Host / H2 | Observed execution of `/usr/bin/systemctl` with args `status`, `inventory-demo.service` |
| 08:15:10 | Recording / R1@00:05:10 | Input contained `sudo /usr/bin/systemctl reload inventory-demo.service` |
| 08:15:10 | Privilege audit / S1 | Corresponding elevation request approved for target account `root` |
| 08:15:11 | Host / H3 | Observed execution of `/usr/bin/systemctl` with args `reload`, `inventory-demo.service`; effective privilege context `root` |
| 08:15:11 | Service audit / V1 | Service received corresponding reload request; outcome logged as succeeded |
| 08:18:00 | PAM / P2 | Session closed |

### 8.2. Conclusions per Claim

Regarding execution, R1, S1, and H3 support concluding the reload request crossed the elevation boundary and the program executed as `root`. V1 supports concluding the service processed the reload successfully per service log content.

Regarding approval scope, read the ticket/approval active at that time and compare with access policy. If the ticket only permitted status checks, reload requires review as exceeding approved scope. This conclusion does not by itself prove malicious intent or prove the principal was not hijacked.

Regarding business impact, one cannot claim all desired configuration took effect or no disruption occurred merely because V1 reported reload success. Broader conclusions require config data, operational state, and relevant monitoring sources.

### 8.3. What to Write if H3 Were Missing?

With only input R1 and authorization log S1, an appropriate conclusion is: "Observed reload request and approved elevation decision; no direct execution-source evidence exists in the provided dataset to confirm the program ran."

If V1 still exists, one can confirm the service processed a reload, though certainty tying that effect specifically to this session depends on correlation keys and potential other actors. Two events occurring close in time are search leads, not automatic causality.

## 9. Analysis Data Model and Querying Exports

### 9.1. Store Observations Separately from Conclusions

A derived record can be structured as:

```json
{
  "activity_id": "ACT-0241-03",
  "session_id": "PAM-S-0241",
  "target_asset_id": "asset-app-demo-02",
  "principal": "ops.lan",
  "target_account": "pam-maint",
  "effective_identity": "root",
  "event_time_utc": "2026-05-18T08:15:11Z",
  "process_instance_id": "host-sensor-proc-771",
  "executable_observed": "/usr/bin/systemctl",
  "argv_observed": ["systemctl", "reload", "inventory-demo.service"],
  "input_observed": "sudo /usr/bin/systemctl reload inventory-demo.service",
  "execution_state": "EXECUTION_OBSERVED",
  "result_state": "RESULT_REPORTED",
  "effect_state": "EFFECT_CORROBORATED",
  "evidence_refs": ["R1@00:05:10", "S1", "H3", "V1"],
  "correlation_basis": "session mapping, host process chain, service event",
  "limitations": ["business impact has not been established"]
}
```

This is an illustrative schema, not an assertion that these fields exist in a given product. When sources omit arguments or effective identities, leave blank with explanation; never reconstruct values as though sensors observed them.

Include provenance per derived field when multiple sources contribute. For instance, `principal` came from PAM, `effective_identity` from host, and `effect_state` is an assessment based on service audit. That lets readers distinguish source facts from analyst conclusions.

### 9.2. Example Query on Normalized JSON Lines

Suppose the organization exported a normalized JSON Lines file matching an analysis schema, with fields `event_time_utc`, `session_id`, `source`, `event_type`, `event_id`, and `execution_state`. On a working copy, a read-only query can inspect events for one session:

```sh
jq -s --arg sid 'PAM-S-0241' '
  map(select(.session_id == $sid))
  | sort_by(.event_time_utc, .event_id)
  | .[]
  | {
      time: .event_time_utc,
      source: .source,
      event: .event_type,
      event_id: .event_id,
      execution_state: .execution_state
    }
' ./working-copy/events.normalized.jsonl
```

This query only filters and displays data; it does not verify causality or source completeness. String sorting on timestamps here requires consistent UTC formatting and precision. For large datasets, choose suitable streaming tools rather than slurping everything with `-s`.

Filtering solely by `session_id` can also miss unmapped events. Run supplemental queries by host, account, process, request ID, and time window to locate unlinked candidates. Never assign a session ID to candidates merely to make them appear in a report.

Treat log content strictly as data. Never feed command strings from logs into `eval`, shells, or execution engines for analysis. When displaying extracted values, watch for control characters and sensitive data in output.

## 10. Handling Missing Data and Conflicting Evidence

### 10.1. Execution Event Not Seen

Hypotheses to distinguish include: command never submitted, denied, handled internally by shell, ran on another asset, outside sensor scope, log lost, or flawed query. This list guides checks, not default conclusions.

Compare collection configs at incident time, sensor health, filters, retention, account scope, and time windows. A quiet log interval may reflect missing telemetry rather than lack of activity.

### 10.2. Recording and Process Logs Mismatch

Differences may stem from shell expansion, aliases, truncated commands, multiple commands on one line, different assets, or session mapping errors. Check raw strings, collection sources, and normalization steps before concluding logs were tampered with.

For example, input uses short name `systemctl`, while execution source logs `/usr/bin/systemctl`. Two differing strings are not a contradiction. Conversely, if the observed path belongs to a different binary than assumed, investigate that discrepancy rather than normalizing it back to a familiar tool name.

### 10.3. Skewed Clocks or Duplicate Events

Document clock offsets using reliable sources where available. Apply adjustments only to derived data while keeping calculation details. When offset cannot be measured, use time intervals and evidenced causal links rather than fabricating false precision.

For duplicate events, preserve provenance and clear deduplication keys. Never deduplicate solely on command string and second-precision timestamp because two legitimate runs can match. Nor count multiple forwards of a single event as multiple executions.

### 10.4. Insufficient Identity Evidence

Shared accounts, sessions without proper MFA, or exposed credentials reduce confidence in attributing actions to a specific human. Account and process execution can still be established, but conclusions about the controlling actor must be separated from technical activity conclusions.

Checking source endpoints, tokens, auth history, and session hijacking signs may belong to related investigation tracks. Never stretch "account X executed" into "person X intentionally performed" without matching evidence.

## 11. Handing Off Results to Support Response

A command list only holds operational value when responders understand assets, privileges, impacts, and limits. For each significant activity, hand off a structured unit of information:

```text
Activity: ACT-0241-03
Claim: Observed execution of systemctl reload on app-demo-02.
Identity: principal ops.lan → pam-maint → effective privilege root.
Time: 08:15:11Z; see skew notes in timeline record.
Evidence: R1@00:05:10, S1, H3, V1.
Linkage basis: session mapping, process relationship, service event.
Outcome: Service logged reload succeeded.
Approval scope: Ticket allowed status check only; handle scope deviation.
Undetermined: Business impact and identity of direct human controller.
Related follow-up: Reconcile configuration, check surviving tasks,
                   evaluate session/privilege revocation per incident coordination.
```

Decisions to isolate, revoke, rotate credentials, or recover must rely on incident coordination and assessed risk. Command analysis grounds those decisions; by itself, it does not prove all related sessions, processes, or privileges have been addressed.

Separate reports into three parts: source observations, analyst interpretation, and recommended actions. When handing data to audit, keep source references, collection details, and chain-of-custody records, applying access controls suited to sensitive data inside commands.

## 12. Common Mistakes and Corrections

| Mistake | Consequence | Correction |
|---|---|---|
| Using shell history as a full execution list | Misses or misattributes activity | Use history as a lead and corroborate with other sources |
| Treating lines on video as run commands | Confuses output, edited lines, or denied requests | Check recording semantics and find execution evidence |
| Searching only by `root` account | Loses initial principal and elevation links | Maintain chain of principal, target account, effective privileges |
| Attributing all gateway IP events to one session | Mixes multiple users or sessions | Use session mappings and extra correlation keys |
| Relying on exit code to conclude full impact | Misses pipelines, async tasks, or side effects | Check partial results and target resource audits |
| Using current script contents to describe the past | Misinterprets behavior at incident time | Locate versioned, appropriately timed artifacts |
| Editing raw transcripts when cleaning data | Loses verifiability | Preserve originals and create method-logged derivatives |
| Treating end of PAM session as end of execution | Misses surviving background processes, tokens, or jobs | Track spawned objects |
| Treating missing logs as no action | Conclusions exceed collection capability | Report coverage and telemetry gaps explicitly |
| Re-running commands to verify | Alters scene or creates new impact | Analyze copies and cross-check historical evidence |

## 13. Guided Practice Exercises

### Scenario A — Input Exists Alongside a Deny Decision

A recording shows input requesting a privileged action. Gateway logs with the same correlation ID record `decision=denied`. Provided target telemetry contains no matching execution event, yet no sensor coverage report exists.

Write a two-sentence conclusion separating what was observed from what remains unproven.

Guidance: You can confirm the request appeared and was denied by the gateway per available evidence. Do not conclude no way of executing the action occurred on target, because coverage and alternate access paths remain unassessed. Explicitly note no matching execution event appeared in the reviewed dataset.

### Scenario B — Two Sessions Sharing One Account

Two principals open concurrent sessions to the same host using target account `pam-admin`. An execution event contains only account name, timestamp, and PID; no mapping to shell process or session exists yet.

Identify what can be reported immediately and what requires more evidence.

Guidance: Technical activity of the account and process can be reported per observed sources. Overlapping time windows alone lack basis to assign it to a specific principal. Seek login IDs, connections, process trees, session metadata, or suitable correlation keys; if still missing, keep principal attribution undetermined.

### Scenario C — Script Continues After Session Closure

Execution sources show the privileged session launched a job. PAM logs session closure at 10:00, while target service audits log the job making a change at 10:03.

Explain why session end time does not rule out the later change.

Guidance: Access session lifecycles and job lifecycles can differ. Cross-check job ID, processes, identities, and request IDs to link the change to the launched job. If linked, extend the timeline to post-session activity and hand off details on surviving jobs, tokens, or privileges to relevant response tracks.

### Scenario D — Only Updated Script Contents Remain

You know `maintenance.sh` executed at 14:00. The current file was modified at 15:00, while the 14:00 deployment artifact is not yet located.

Guidance: Report that a script at the observed path executed per available sources. Never assert current contents were what ran at 14:00. Search historical sources like deployment artifacts or snapshots; if absent, document the limit on internal script behavior and continue cross-checking child processes, service audits, and observed effects.

## 14. Criteria for Usable Investigation Results

Good output must answer: what activity was observed, on which asset, under what privilege context, how it links to sessions and principals, what impact is confirmed, and where evidence is missing.

Before handoff, verify every key claim has citations; timestamps and correlation keys are grounded; raw data is preserved; secrets are handled per sharing scope; denied actions are not conflated with executed actions; and tasks outliving session lifecycles were examined.

Identifying executed commands in a PAM incident means constructing a verifiable chain of evidence. The command list is one part of that chain, alongside identities, privileges, processes, assets, outcomes, and explicitly stated limitations.
