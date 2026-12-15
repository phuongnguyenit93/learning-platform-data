# Full-text privileged command

## 1. What problem does full-text privileged command search solve?

An organization that has deployed Privileged Access Management (PAM) can know who opened an administrative session, which target account was granted, and how long the session lasted. However, when it is necessary to answer "what operations were performed during that session?", login information or a long video recording is often not convenient enough for investigation.

**Full-text privileged command** in this lesson is the capability to search over the text representation of privileged commands collected by the system, while linking results to the actor, account used, target host, access session, and evidence source. It helps find a command or sequence of operations without having to manually review every session.

For example, after an incident involving the payment service, the operations team wants to determine:

- Who used administrative privileges to inspect or modify the service on production hosts?
- Which commands contained the service name `payment-api` within the investigation time window?
- Did the actor have an active JIT request and a matching ticket?
- Is the search result text entered into a terminal, a recorded process, or a command rejected by policy?

Full-text search does not replace least privilege, JIT/JEA, vault credential management, or session control. It makes privileged activity data queryable, supporting auditing, anomaly detection, and incident response.

After this lesson, learners can design a command record with sufficient context, distinguish between search types, construct investigative queries, and recognize the limitations of conclusions drawn from logs.

## 2. First, determine where the "command" is collected

The same operation can produce multiple types of data. Not every string displayed on a terminal should be treated as a command that actually ran.

| Collection source | Observable data | Limitations to state explicitly |
| --- | --- | --- |
| Session gateway or proxy | Data stream passing through the monitored access channel | Command recognition depends on the protocol, terminal handling, and product capabilities |
| Shell or terminal integration | Command line, timestamp, or context provided by the integration | May cover only certain shells; aliases, scripts, nested shells, and other channels must be checked |
| Endpoint process telemetry | Processes, executables, arguments, and parent–child relationships depending on source | Does not automatically reflect every shell builtin or the user's original intent |
| Configured PowerShell telemetry | Script or command data according to enabled logging mechanisms | Scope depends on configuration; may contain sensitive data |
| Structured execution system | Tasks, parameters, accounts, and policy decisions | Does not represent operations performed through channels outside that system |
| Screen or video recording | Content visible during the session | Text extraction can be inaccurate and is not equivalent to an execution event |

For example:

~~~bash
sudo systemctl status payment-api
~~~

This line appearing on screen does not prove the user pressed Enter or that the process executed successfully. If it appears in the output of a help document, it is not even a command entered by the user.

Conversely, when a shell runs a script, the collection source may see only the script invocation, while the endpoint records additional child processes. A shell builtin command may not create a separate process. A terminal input stream may also contain line-editing keys, paste operations, terminal control sequences, or input to an interactive program.

Therefore, each record needs a **capture_type** and collection quality information. Field names in this lesson are an illustrative schema, not a mandatory standard or a commitment of any specific PAM product.

A possible set of values is:

~~~text
terminal_input
shell_command
process_execution
structured_operation
screen_text_extraction
~~~

Do not automatically promote `screen_text_extraction` to `process_execution` just because the string looks like a command.

## 3. Distinguishing full-text from related mechanisms

| Mechanism | Appropriate question | What should not be inferred |
| --- | --- | --- |
| Exact field filtering | Does the target host have `asset_id` equal to `srv-pay-01`? | Matching host name strings does not guarantee the same asset |
| Full-text token search | Which records contain the keyword `payment-api` under the analyzer in use? | Not by default equivalent to verbatim substring search |
| Phrase search | How do the words appear in order close together? | Phrase search may still go through a tokenizer; not necessarily a byte-for-byte match |
| Substring or pattern search | Does the field contain a text fragment or pattern? | Capability and cost depend on the query engine |
| Command parsing | What are the executable, parameters, and target object? | A parser does not necessarily understand every shell or dynamic expression |
| Behavior detection | Does the activity sequence deviate from the baseline or approved scope? | A single keyword is insufficient to conclude malicious behavior |

A full-text index typically analyzes text into tokens and builds structures for fast querying. Analysis can alter casing, punctuation, or word boundaries. Therefore, distinguish between:

- **Text fields:** used for content search according to the analyzer.
- **Exact/keyword fields:** used for identification, filtering, and matching exact values.
- **Evidence records:** preserve the representation and provenance required to verify results.

Path names, hyphenated options, network addresses, dotted strings, and shell characters are often handled differently by tokenizers. Never assume querying `payment-api` will always have the same semantics across every engine.

For example, an analyzer configuration might split a hyphenated name into multiple tokens. When you need to verify the exact target or account, use structured `asset_id` and `account_id` fields instead of relying on how the command field is tokenized.

## 4. Minimum context of a record

A search result containing only command content without who, when, and which target host will be difficult to use in auditing. Record design must serve both querying and traceability.

### 4.1. Identity and time group

| Illustrative field | Meaning |
| --- | --- |
| `event_id` | Stable identifier of the event, supporting detection of resent copies |
| `session_id` | Link to the PAM session |
| `sequence_number` | Order in the collection source's stream when supported by the source |
| `occurred_at` | Time the source recorded the event |
| `ingested_at` | Time the system received the event |
| `source_id` | Originating source or collector |
| `capture_type` | Type of observation captured |

`occurred_at` and `ingested_at` answer two different questions. An event that occurred at 09:04 but reached the index at 09:08 does not mean the command ran at 09:08. Latency and time synchronization status must be stored; do not infer an absolute ordering from timestamps across multiple hosts that may have clock skew.

### 4.2. Subject, privilege, and asset group

Distinguish the person who opened the session from the target account they used:

~~~text
human_subject_id     = user-104
privileged_account_id = account-root-pay-01
asset_id             = srv-pay-01
environment          = production
access_request_id    = jit-204
ticket_id            = CHG-204
~~~

If two people both use the same `root` account through a control mechanism, `account_id` alone cannot attribute individual accountability. Linking the authenticated user to the brokered session is essential.

For automation, do not create a fake user just to fill out the schema. You can store a workload identity or service identity, `job_id`, and accountable owner; interpreting accountability differs from an interactive human session.

For credential issuance from a vault, you can store a reference to the account, issuance event, or credential version if policy permits. Do not put passwords, private keys, or access tokens into search records.

### 4.3. Content and outcome group

A practical design distinguishes:

- `command.search_text`: text processed for searching, with sensitive data redacted.
- `command.executable` and `command.arguments`: structured data if actually provided by the source or derived by a parser.
- `parse_status` and `parser_version`: indicate whether parsing succeeded and which version was used.
- `execution_observed`: whether a corresponding execution observation exists.
- `policy_decision`: allow, deny, or not yet evaluated.
- `execution_result`: outcome recorded by the source, or `unknown`.
- `evidence_ref`: reference to separately access-controlled evidence.

Do not populate `exit_code` with `0` when the source does not collect exit codes. An `unknown` value reflects the true level of observation better than an assumed success result.

A successful exit code also does not by itself prove the final business state is correct. For example, a tool may submit a request successfully while the backend task is still running.

## 5. Example of a data-protected event record

~~~json
{
  "schema_version": "1",
  "event_id": "evt-demo-00041",
  "session_id": "sess-demo-017",
  "sequence_number": 41,
  "occurred_at": "2026-01-15T09:04:12Z",
  "ingested_at": "2026-01-15T09:04:14Z",
  "source_id": "collector-demo-a",
  "capture_type": "shell_command",
  "human_subject_id": "user-104",
  "privileged_account_id": "account-root-pay-01",
  "asset_id": "srv-pay-01",
  "environment": "production",
  "access_request_id": "jit-204",
  "ticket_id": "CHG-204",
  "command": {
    "search_text": "sudo systemctl status payment-api",
    "executable": "systemctl",
    "arguments": ["status", "payment-api"],
    "parse_status": "derived",
    "parser_version": "demo-1"
  },
  "execution_observed": false,
  "policy_decision": "unknown",
  "execution_result": "unknown",
  "redaction": {
    "applied": true,
    "policy_version": "redact-demo-3"
  },
  "evidence_ref": "evidence-demo-017-041"
}
~~~

All identifiers are synthetic data. `executable` in the example is a parser-derived value for analysis; it does not prove the `systemctl` process appeared on the operating system. The `sudo` wrapper is also significant, so the source command representation must still be kept in the evidence layer according to policy.

The record explicitly sets `execution_observed=false` and `execution_result=unknown`. This is an intentional choice: the illustrative source only provides a shell command and does not yet have corresponding outcome data.

If an additional source provides `process execution` or an outcome, link that event to the initial record using identifiers and confidence level. Do not overwrite observation history to make it look as if the system knew everything from the start.

## 6. Processing flow from collection to query

~~~text
Monitored source
    ↓
Ingestion and structural validation
    ↓
Attach identifiers, observation type, time, and privilege context
    ↓
Redact sensitive data according to policy
    ↓
Create search representation and identifier fields
    ↓
Index with access control
    ↓
Query within investigator scope
    ↓
Reconcile records with evidence and related data
~~~

This is a design flow, not a deployment configuration for a specific tool.

### 6.1. Validation and enrichment

The collector or pipeline needs to detect missing `session_id`, invalid timestamps, oversized records, and unsupported schemas. Invalid inputs need their own handling state; do not silently drop them and then present the system as having collected everything.

Asset, environment, and privilege information should have an authoritative source. If a label is user-entered, distinguish it from attributes verified against inventory or the authorization system.

Store the context at the time of the event or the corresponding mapping version. If an account changes owner three months later, historical queries must not automatically attribute all old commands to the current owner.

### 6.2. Normalizing for search while preserving verification

Normalization can make searching more convenient, but it can also lose information. There should be a representation for searching and a reference to the source, rather than keeping only the transformed string.

Pay attention to:

- Do not strip quotes, delimiters, and special characters without recording how they were processed.
- Do not automatically convert all arguments to lowercase; case sensitivity depends on the target object and environment.
- Do not automatically expand aliases or environment variables when reliable shell context is lacking.
- Do not claim a string is completely parsed when the parser recognizes only part of it.
- If data is truncated, attach a truncation flag and the original length if known.

Script invocations, dynamically constructed strings, and operations inside interactive programs are not always fully expressed through a single line of command text. When syntax cannot be understood, keep the state `unknown` or `partial` and direct the investigator back to the evidence.

### 6.3. Deduplication and gap tracking

Events may be resent when a collector recovers connectivity. A stable `event_id` helps identify resent copies. Do not deduplicate solely by command content: two runs of the same command at two different times are two separate meaningful activities.

If `sequence_number` jumps from 41 to 45, that is a signal to check according to source rules; do not assume three commands were lost if the source also uses sequence numbers for other event types.

States such as collector offline, ingestion lag, or parse failure must be queryable alongside activity data. An index returning no results while the collector is disrupted does not constitute evidence that no operations occurred.

## 7. Full-text search without turning the index into a secret store

Command lines can contain tokens, passwords, URIs with credentials, customer names, or business data. Output can also contain secrets even when input does not. Therefore, "collect as much as possible" is not an appropriate design principle.

One approach is to minimize data at the source, redact before indexing, and retain raw evidence only when there is a clear purpose, authorization, and retention period.

### 7.1. Reducing the likelihood of secrets appearing in commands

In PAM and automation design, prefer credential delivery mechanisms that do not place secrets on the command line when suitable options exist. Specific methods depend on the tool and environment; do not assume every tool has the same secure mechanism.

If a credential is found to have leaked into logs, display redaction only addresses future visibility. You must assess the exposure scope and handle the credential lifecycle according to procedure, which may include revocation or rotation. Do not conclude a credential is safe just because the search UI replaces it with `REDACTED`.

### 7.2. Redacting before text enters the index

~~~text
Text used for searching:
maintenance-tool --token <REDACTED_TOKEN> --check payment-api
~~~

The example only illustrates replacing a sensitive value with a marker. There is no need to generate a realistic-looking token to test documentation.

Placing redaction before indexing avoids putting secrets into search structures and query replicas. Redacting only in the UI may still leave data in the index, cache, exports, alerts, or APIs.

A single regex does not guarantee detection of every secret. When an argument schema exists, combine field names, per-tool policies, sensitive-data rules, and testing with synthetic data. Record the redaction policy version to explain why part of the text no longer appears.

Do not generate an easily guessable hash from a weak secret so log viewers can correlate it. Stable markers or fingerprints, if truly needed, must go through dedicated protection and authorization design.

### 7.3. Separating search permissions from evidence-viewing permissions

Someone permitted to search redacted commands is not automatically permitted to open the raw session stream. Permissions can be separated into:

1. View metadata within assigned asset scope.
2. Search redacted command text.
3. Open detailed session records or evidence per case.
4. Export data for audit purposes.

Every query, evidence access, or export should be logged appropriately according to policy. Search queries themselves can contain sensitive data, so the search tool's own audit log must be protected.

Access control must be enforced at the query service and data export paths, not merely by hiding UI buttons. Search suggestions, result counts, and facets can also leak out-of-scope information if implemented improperly.

## 8. How to construct investigative queries

The queries below are an **illustrative pseudo-DSL to express concepts**, not runnable directly on a specific product. During implementation, they must be mapped to the actual syntax and analyzer.

### 8.1. Filter scope first, search content second

Suppose you need to find operations related to `payment-api` on a production host during an incident window:

~~~text
FILTER asset_id = "srv-pay-01"
FILTER environment = "production"
FILTER occurred_at >= "2026-01-15T09:00:00Z"
FILTER occurred_at <  "2026-01-15T09:30:00Z"
SEARCH command.search_text FOR "payment-api"
SORT occurred_at, session_id, sequence_number
~~~

Filtering by `asset_id` avoids confusing a host name appearing in command content with the host actually operated on. A half-open time interval with an inclusive start and exclusive end avoids double counting when stitching consecutive windows.

Sort order helps when reviewing results; it does not by itself resolve clock skew across sources.

### 8.2. Combining keywords with observation type

~~~text
FILTER session_id = "sess-demo-017"
FILTER capture_type = "shell_command"
SEARCH command.search_text FOR PHRASE "systemctl status"
RETURN occurred_at, human_subject_id, command.search_text, evidence_ref
~~~

After seeing results, verify the engine's phrase semantics. If the analyzer strips punctuation or tokenizes differently than expected, results may be incomplete or broader than intended.

A next step is to open neighboring events in the same `session_id`. Looking only at keyword-matching lines easily misses context: the user may be checking status after a change, or reading a file containing that string.

### 8.3. Correlating JIT scope and tickets

~~~text
FILTER human_subject_id = "user-104"
FILTER environment = "production"
FILTER occurred_at IN incident_window
JOIN access_request_id WITH approved_access_requests
RETURN session_id, asset_id, command.search_text,
       request_scope, request_validity, ticket_id
~~~

`JOIN` is an illustrative analytical requirement. Some systems do not support direct joins; in that case, query both sources and reconcile using stable identifiers.

Do not infer authorization solely from a `ticket_id` present in the log. Verify that the ticket is real, its approval status, timeframe, assets, and permitted operation types. A command occurring within a JIT window can still exceed the work scope; conversely, a late-arriving event does not mean execution happened outside the window.

### 8.4. Negative searches must be interpreted carefully

"No results" can be caused by:

- No matching activity occurred.
- The source does not cover the access channel.
- The command was inside a script or interactive interface that the source could not extract.
- The analyzer tokenized differently than assumed.
- Data was redacted, truncated, or expired past retention.
- The index has not yet received all data, or the querier lacks permission to view it.
- The time range, timezone, or filter identifier was incorrect.

A good report states "not found within this dataset, permission scope, and query criteria," along with coverage status, rather than asserting absolutely that no operation occurred.

## 9. Practical scenario: investigating a maintenance window

### 9.1. Context

The operations team received approved JIT access to `srv-pay-01` to check the `payment-api` service. Request `CHG-204` permitted only status checks and log reading. After the maintenance window, monitoring recorded an unplanned configuration change.

Simulated data with secrets redacted:

| Time UTC | Subject | Observation type | Search content |
| --- | --- | --- | --- |
| 09:04:12 | `user-104` | `shell_command` | `sudo systemctl status payment-api` |
| 09:06:20 | `user-104` | `shell_command` | `sudo journalctl -u payment-api --since 09:00` |
| 09:07:05 | `user-104` | `shell_command` | `sudo maintenance-tool --apply payment-api` |
| 09:07:06 | `user-104` | `process_execution` | `maintenance-tool --apply payment-api` |

`maintenance-tool` is a hypothetical tool. The table does not contain its business outcome.

### 9.2. Investigation sequence

**Step 1 — Scope by identifier and time.** Find events for `srv-pay-01` within the relevant window. Check ingestion lag and collector status before assessing completeness.

**Step 2 — Search by work object.** Search `payment-api` in `command.search_text`, then open the full session containing matches. Do not keep only lines containing the keyword, as other commands may indirectly affect the service.

**Step 3 — Distinguish intent, execution, and outcome.** The `shell_command` line shows the source recorded a command. The `process_execution` event supports concluding a corresponding process existed, but the linkage still requires checking timestamps, host, process identity, or the source's correlation mechanism. There is not yet data to conclude the configuration change succeeded.

**Step 4 — Reconcile approved privileges.** Check the JIT grant, ticket, and scope. An `apply` operation, if it means modification in that tool, must be evaluated against inspect-only permissions. Do not conclude based solely on the word `apply`; the tool and evidence must be understood.

**Step 5 — Check impact.** Cross-check application logs, configuration history, or managed change sources. Determine whether the task ran, which objects changed, and what impact occurred on the service.

**Step 6 — Save the investigation record.** Record the query, query execution time, permission scope, `event_id`s, referenced evidence, data status, and unresolved conclusions. Avoid exporting entire sessions to unmanaged storage.

### 9.3. Sample conclusion at the proper evidence level

"Found a command involving an `apply` operation in session `sess-demo-017` of `user-104`; there is a related process event requiring detailed reconciliation. The provided scope for `CHG-204` permitted inspection only. There is no evidence in this dataset to conclude whether the configuration change succeeded."

This phrasing separates observation from judgment. It is clear enough to escalate the investigation without turning a full-text result into a verdict that goes beyond the data.

## 10. Integration with other PAM controls

### 10.1. Least privilege and JEA

Search results may show that a user group typically uses only certain read operations. This is input for reviewing roles, administrative endpoints, or restricted command sets. Do not automatically turn every commonly seen command into an allowlist: history may include improper operations or excessive privileges.

If pre-execution control is needed, you must use a mechanism actually capable of enforcing decisions on the execution path. A query run after a command has already occurred supports only detection and investigation.

### 10.2. JIT and break-glass

When analyzing commands outside normal privilege windows, also reconcile against managed break-glass mechanisms. An emergency label is not a reason to skip auditing; it makes accountability and post-event review requirements clearer.

Do not take the time the index received the log as the start time of privilege use. Use source time, clock quality, and privilege grant/revocation events.

### 10.3. Vault and credential rotation

A full-text index is not a place to store or retrieve credentials. It can link to managed accounts, credential issuance events, and credential lifecycle via controlled IDs.

When a command or output exposes a credential, manage the incident across the source, pipeline, and data replicas. Credential rotation addresses part of the risk of continued use; it does not automatically delete copies of the secret that have already spread.

### 10.4. Session monitoring and response

A suspicious result can open a case, increase monitoring, or propose session termination per procedure. Distinguish confidence level and operational impact before automating response.

Finding a keyword in output or documentation does not have the same meaning as observing a command executing in production. If the system automatically blocks or terminates sessions, conditions must be designed, tested, and approved for that purpose; do not treat a simple full-text rule as a mechanism that fully understands behavior.

## 11. Search service quality and auditability

### 11.1. Metrics to observe

| Metric | How to use |
| --- | --- |
| Ingestion lag | Know how far behind source time search data is |
| Collector health | Detect stopped or degraded collection channels |
| Parse failure and truncation | Assess the portion of data not fully interpreted |
| Percentage of sessions with command telemetry | Measure coverage within the set of sessions expected to be collected |
| Duplicates and gaps by source | Track resent records or signs of missing events |
| Query latency and error rate | Assess usability during investigations |
| Confirmed redaction issues | Track leaked secrets or useful data mistakenly redacted |
| Denied queries or exports | Observe enforcement and needs to adjust access controls |

The denominator of coverage must be clear. "95% of sessions passing through the gateway have command telemetry" says nothing about privileged channels not yet in inventory or not forced through the gateway.

Do not set a single universal threshold for every organization. Thresholds must reflect sensitivity, data volume, response requirements, and system capability.

### 11.2. Evidence preservation

An index is optimized for searching and can be reindexed or have its analyzer changed. It should not be the sole source for explaining a critical event.

Evidence must be managed with appropriate access controls, retention, handling history, and tamper-detection mechanisms. A digest can support integrity checking when compared against a protected value; a digest itself does not prove the source data was collected completely or that the logger is trustworthy.

If a legal hold or established case retention requirement exists, lifecycle deletion must follow applicable policy. Do not fix a single retention day count for every data type and every organization.

When exporting results, include:

- Query criteria and time range, timezone.
- Query timestamp and relevant data status.
- `event_id`, `session_id`, `source_id`, and `capture_type`.
- Redacted or truncated fields, along with processing versions if available.
- Evidence references and access history for the case.

There is no need to export secrets or full session content just to prove that a search was performed.

## 12. Common mistakes and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating shell history as a complete, immutable log | Misses channels, sessions, or commands not recorded by the source | Define coverage, authoritative sources, and managed collection mechanisms |
| Searching for host names in command text to identify target hosts | Confuses a mentioned target with where the command ran | Filter `asset_id` from session or source context |
| Keeping only the normalized form | Hard to inspect syntax and transformations | Keep provenance and evidence references per policy |
| Using one tokenizer for all exact-match needs | Missing or excess results due to tokenization | Separate text fields and exact fields; test with representative data |
| Redacting secrets in the UI while keeping them raw in the index | APIs, exports, or replicas can still expose secrets | Redact before indexing and govern all data paths |
| Deduplicating solely by command text | Loses legitimate repeated executions | Use event identity and source rules |
| Defaulting result to success when exit code is absent | Wrong conclusions about execution or impact | Keep `unknown` and cross-check additional sources |
| Concluding no operations occurred from an empty query | Ignores lag, permissions, retention, and coverage | State dataset limitations clearly and check pipeline health |
| Triggering automated response from a single keyword | Generates false alerts or operational disruption | Add context, source quality, and appropriate response conditions |

## 13. Self-check exercises

### Exercise 1 — Minimal record design

A record currently has only `username`, `timestamp`, and `command`. Add the fields needed to distinguish the user from the privileged account, identify the target host, link JIT, distinguish observation type, and trace evidence.

**Suggested answer:** `human_subject_id` or workload identity, `privileged_account_id`, `asset_id`, `session_id`, `event_id`, `source_id`, `capture_type`, `occurred_at`, `ingested_at`, `access_request_id`, `ticket_id` when present, redacted `command.search_text`, parse/execution states, and `evidence_ref`. Do not fabricate placeholder values when the source does not provide them.

### Exercise 2 — Interpreting a search result

A query for the keyword `restart` returns a `screen_text_extraction` event. Can you conclude the service was restarted?

**Suggested answer:** Not yet. The string could be in output, documentation, or unexecuted text. You must cross-check the collection source, session context, and execution events or service state changes.

### Exercise 3 — Command not found

The audit team finds no configuration-related commands during the incident window. The collector has a 12-minute lag, and the query ends at the current time. How should the report be written?

**Suggested answer:** State that none were found in currently available data, explicitly noting the lag and incomplete window. Continue checking once full data arrives, while also verifying coverage and other change sources. Do not assert that no configuration operations occurred.

### Exercise 4 — Token appears in logs

A record was indexed with a token in the argument. After enabling UI display redaction, is the issue fully resolved?

**Suggested answer:** No. You must assess data in the index, replicas, exports, and log-receiving systems; handle the credential according to procedure. Adjust pre-index redaction and test with synthetic secrets to limit recurrence.

## 14. Key takeaways

Full-text privileged command search turns PAM activity into queryable data, but the reliability of conclusions depends on the collection source and the context of each record.

A useful design simultaneously includes data-protected command text, actor and target account identifiers, asset, session, timestamps, observation type, and evidence references. Search fields serve discovery; exact fields serve filtering; evidence sources serve verification.

During investigation, start from asset and time scope, expand by command content, reconcile JIT/JEA or tickets, and then verify execution and impact from related sources. Keyword matches are the starting point of analysis, while empty results must always be read alongside coverage, retention, latency, and access permissions.
