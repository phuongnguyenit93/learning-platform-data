# Privilege escalation detection on Linux

## 1. Objectives and scope

Privilege escalation detection means identifying when a process or identity is attempting to gain, has gained, or has used privileges beyond its authorized scope. In a Privileged Access Management (PAM) system, seeing a command executed as `root` is merely a technical signal. Drawing conclusions requires context: who initiated it, through which session, what they were approved to do, on which machine, during which timeframe, and via which mechanism.

For example, an on-call engineer using `sudo` to restart a service within an approved window may be completely legitimate. The same person opening a `root` shell on an out-of-scope host is another matter entirely, even though both show `euid=0`.

After this lesson, you should be able to:

- Distinguish privilege elevation attempts, successful elevation, and out-of-scope privilege usage.
- Select data sources to link user identities to privileged processes.
- Design detections for `sudo`, `su`, policy modifications, SUID/SGID, and Linux capabilities.
- Evaluate alerts against JIT/JEA approvals, asset scope, and execution time.
- Verify coverage, manage exceptions, and preserve investigative evidence.

In this lesson, PAM refers to the module's privileged access management system. **Linux-PAM**, the authentication framework using modules configured in places like `/etc/pam.d/`, is a separate concept. Linux-PAM logs can contribute authentication data, but do not represent all privileged activity on Linux.

## 2. Which privileges are being escalated?

### 2.1. User identity vs. process identity

Someone logging in with a personal account and running `sudo` can spawn processes carrying an execution identity different from the initial login account. The following fields help separate the two:

| Attribute | Meaning in investigations | Limitations to remember |
|---|---|---|
| Real UID, often shown as `uid` | Part of process identity at capture time | Does not always represent the person who originally logged in |
| EUID, often shown as `euid` | Effective identity used in many permission checks | `euid=0` does not by itself prove an attack |
| Audit login UID, often shown as `auid` | Trace of original login identity if set | May be unset; do not substitute current UID to guess the user |
| Audit session, often shown as `ses` | Groups activity belonging to an audit session | Does not default to the PAM product's session ID |
| PID, PPID, and start time | Links process to parent and execution tree | PIDs can be reused |
| Groups and supplementary groups | Privileges granted via groups | Group membership at investigation time may differ from event time |
| Capabilities | Specific privileged capabilities of a process or file | Non-`root` processes can still be very powerful |

Actual field names and granularity depend on collection sources. During normalization, retain raw records and original field semantics; never merge `auid`, `uid`, and `euid` into a single `user` field.

For instance, an event with `auid=1007` and `euid=0` suggests privileged activity originating from user 1007's session. That is an investigative lead, not proof that the account owner typed the command: their account, session, or process might have been hijacked.

### 2.2. High privilege is more than UID 0

A model checking only `euid=0` misses many cases:

- Accounts added to groups holding administrative rights or controlling sensitive services.
- Files granted capabilities enabling privileged operations despite non-zero process UIDs.
- Users able to edit units or executables that a privileged service runs.
- Processes controlling container management interfaces or equivalent resources.
- Expanded access to privileged secrets without spawning a new `root` process.

Conversely, UID 0 inside a user namespace does not default to host UID 0. Inspect namespace context, UID mappings, granted rights, and accessible host resources. Alerts should state explicitly which boundary is being crossed.

### 2.3. Three states to report separately

| State | Example evidence | Alert phrasing |
|---|---|---|
| Attempted elevation | `sudo` denies user's request | Denied privilege elevation request observed |
| Privilege obtained | Process executes successfully with EUID 0 with valid origin chain | Execution with `root` privilege observed |
| Unauthorized privilege use | Privileged process falls outside approved assets, commands, or timeframe | Privileged activity violating approval scope |

Never turn an authentication failure into a conclusion of "successful escalation." Equally, never treat the absence of denial logs as proof all activity was approved.

## 3. Detection model: linking technical privilege to approved rights

Legitimate privileged activity generally satisfies all of these conditions simultaneously:

1. A sufficiently trusted initiating identity.
2. Permitted target asset or asset group.
3. Approved action, role, or command set.
4. Within the authorized time window.
5. Passing through mandatory channels if policy requires a broker or session proxy.
6. Corresponding execution evidence and traceability.

JIT limits **when and how long** privilege exists; JEA limits **what can be done**. A session still within its JIT window can still violate JEA if it opens a full shell when only one specific command was permitted.

```mermaid
flowchart LR
    A[Logins and identities] --> D[Normalize and correlate]
    B[Process audit and privilege changes] --> D
    C[PAM sessions and JIT/JEA approvals] --> D
    D --> E[Evaluate scope and event chains]
    E --> F[Alert with confidence level]
    F --> G[Verify, respond, and preserve evidence]
```

Distinguish "no approval exists" from "approval data unavailable." If the PAM API or approval sync pipeline fails, record an unknown state. For critical assets, you may raise triage priority, but never silently default `approved=true` to suppress alerts.

## 4. Which data should be collected?

### 4.1. Authentication and elevation sources

Collect login, `sudo`, `su`, SSH, and session-change records. Depending on distribution and configuration, data may flow through journal, syslog, or auth log files. Never hardcode one path like `/var/log/auth.log` across all Linux hosts; some use `/var/log/secure`, others rely primarily on the journal.

From `sudo` logs, useful attributes include requester, target account, terminal, working directory, command, and outcome. Never assume every installation logs all attributes or has I/O logging. If using sudo I/O logs, configure them explicitly and govern access and retention because input/output streams may contain sensitive data.

A `sudo` event shows an invocation via `sudo`; it does not cover every path to privilege. Escalation via exploits, capabilities, SUID files, or misconfigured services may leave no corresponding `sudo` record.

### 4.2. Linux Audit and process data

Linux Audit supplies syscall, program execution, identity, path, and object-change records per configured rules. An audit event commonly comprises multiple records sharing an event ID, such as `SYSCALL`, `EXECVE`, `CWD`, and `PATH`; not every event contains all of these types.

During analysis, group records by audit event ID together with host identity. Never pair an `EXECVE` line with the nearest `SYSCALL` line just because they are adjacent: events from concurrent processes interleave.

Security agents or eBPF sensors can supplement process trees, credential changes, and container context. Coverage depends on sensors, kernels, collection hooks, and configuration. Document what is actually observed rather than assuming a product label equates to complete coverage.

### 4.3. Configuration changes and privileged objects

Objects to include in monitoring plans:

- `sudo` policies, included files, and their ownership.
- Local account/group databases, if used as an identity source.
- Linux-PAM, SSH configurations, and privileged login mechanisms.
- Units, timers, scheduled jobs, executables, and config directories leading to privileged execution.
- SUID/SGID files, extended attributes holding file capabilities, and parent directory write permissions.
- Audit configurations, agent health, and log forwarding paths.

Organizations using LDAP, AD, or other identity services need logs from those sources too. Watching only `/etc/group` misses remotely managed administrative group changes.

### 4.4. Context from PAM

At a minimum, correlate:

| PAM data | Intended use |
|---|---|
| Session ID, personal account, target account | Connect Linux activity to access requests |
| Ticket or approval ID | Verify justification and approver |
| Assets and action scope | Assess right host, right task |
| Start, expiration, revocation timestamps | Detect out-of-window privilege use |
| Connection channel and source device | Separate valid paths from bypasses |
| Recording or command log reference | Supplement investigative evidence |
| Break-glass events | Trigger emergency workflows and post-event reviews |

PAM session IDs and audit sessions may lack a direct 1:1 mapping. When correlating via time, host, account, and terminal, record the method and confidence level. NAT, shared accounts, or concurrent sessions reduce link reliability.

## 5. Lab observation configuration examples

The commands below illustrate setup on a lab host with Linux Audit and `sudo`. They are instructional examples, not directives to apply directly to production hosts. Real configurations must match architecture, distribution, and existing audit rulesets.

### 5.1. Observing programs executed with root privilege

Example rule for 64-bit syscall ABI:

```text
-a always,exit -F arch=b64 -S execve -F euid=0 -F auid>=1000 -F auid!=4294967295 -k pam_root_exec
```

Meaning:

- `always,exit`: record matching syscalls upon exit.
- `arch=b64`: applies to the 64-bit ABI supported on that host.
- `execve`: observe program executions through this syscall.
- `euid=0`: filter for effective identity `root` at event evaluation.
- `auid>=1000`: assumes lab user accounts start at UID 1000.
- `auid!=4294967295`: excludes unset login UIDs in audit's standard numeric representation.
- `pam_root_exec`: search key for events matching the rule.

**This is a root execution signal source, not a rule proving privilege transition.** It can capture many commands run after a user already elevated earlier. Combine credential data, process trees, and auth events to identify when and how elevation occurred.

Limitations to document in coverage records:

1. The UID 1000 threshold is a lab assumption, not a rule for all Linux systems or enterprises.
2. Direct `root` logins, low-UID accounts, and processes with unset `auid` may be excluded.
3. Service accounts starting outside user sessions generally need dedicated rules and context.
4. `execveat`, alternate ABIs, and in-process credential changes are not fully covered by this single rule.
5. Processes with powerful capabilities but non-zero EUID do not match this filter.
6. Privileged actions can happen without spawning a new program execution.

If the environment supports extra syscalls or ABIs, evaluate adding corresponding rules after testing support and event volume. Never deploy rules blindly for architectures absent from the host.

### 5.2. Observing sudo policy modifications

Example watches for existing lab paths:

```text
-w /etc/sudoers -p wa -k pam_sudo_policy
-w /etc/sudoers.d/ -p wa -k pam_sudo_policy
```

Here `w` monitors writes and `a` monitors attribute changes. Watch syntax is a readable illustration; environments standardizing on syscall rules may use equivalent forms tested on the target host.

Check additional actual include paths and file-replacement edits. Having a watch does not prove coverage of every policy file, mount, or deployment mechanism. Cross-check with configuration management and integrity checks to catch long-lived drift.

Never clear all audit rules to prepare examples. Loading and persisting rules must go through the environment's active audit management mechanism. If audit policy locks rule changes, follow established maintenance procedures.

### 5.3. Reading data to confirm rules work

Illustrative queries:

```bash
sudo auditctl -s
sudo auditctl -l
sudo ausearch -k pam_root_exec --start recent -i
sudo ausearch -k pam_sudo_policy --start recent -i
```

Commands require appropriate audit read/admin rights. In the lab, run an allowed admin operation and verify the event travels from host to central storage. Do not merely check that the rule appears in the active list.

Keep raw records alongside `-i`-interpreted versions. Interpreted usernames and paths depend on system context at read time, whereas numeric IDs and raw contents remain essential for later reconciliation.

## 6. Normalizing events while preserving evidence

The example below is an **internal illustrative schema**, not the default raw format of Linux Audit or a specific PAM product:

```json
{
  "event_time": "2026-11-20T02:10:31Z",
  "ingest_time": "2026-11-20T02:10:33Z",
  "host_id": "linux-app-lab-01",
  "boot_id": "example-boot-47",
  "source": "linux_audit",
  "source_event_id": "example-audit-9214",
  "action": "process_exec",
  "result": "success",
  "actor": {
    "audit_login_uid": 1007,
    "audit_session": "example-session-83"
  },
  "process": {
    "pid": 18520,
    "ppid": 18501,
    "start_time": "2026-11-20T02:10:31Z",
    "effective_uid": 0,
    "executable": "/usr/bin/id",
    "arguments": ["id", "-u"]
  },
  "pam_context": {
    "session_id": "example-pam-312",
    "approval_id": "example-change-104",
    "approval_lookup": "found",
    "correlation_confidence": "high"
  },
  "raw_event_reference": "example-evidence-object-9214"
}
```

Never populate `result=success` merely because the agent shipped the log successfully. It must reflect the described action's outcome. If the source lacks sufficient data to know the outcome, use an unknown state.

For process trees, combine host, boot, PID, and start time when available. Never link PPID to a process sharing the same PID from a prior boot. If parent events are missing, mark the chain incomplete and lower inference confidence.

Commands can contain tokens or sensitive data. Enforce evidence access controls, mask data per policy, and store originals in controlled repositories when needed for investigations. Hashes verify integrity; hashes alone do not prove data completeness or collector trustworthiness.

## 7. Practical detection categories

### 7.1. Root execution outside approved scope

Start from an observed privileged execution or privilege-use event. Then compare initiator, host, target account, action, and timeframe against approval records.

Conceptual logic:

```text
WHEN privileged activity is observed
  identify asset and initiating identity if evidence exists
  fetch approval scope matching event timestamp

  IF approval data is unavailable
    emit outcome: INSUFFICIENT APPROVAL CONTEXT
  IF approval exists and all scope conditions match
    record valid activity for traceability
  IF no matching approval exists or any condition mismatches
    generate alert with violated conditions and source evidence
```

Evaluate against **event time**, accounting for clock skew and ingestion latency. Logs arriving after a session expires do not mean the activity occurred after expiration. Conversely, a session opened before expiration does not permit continuing all actions past privilege expiration.

If JEA approval covers a command with restricted arguments, do not compare executable names alone. A program permitted with argument A is not inherently permitted with arbitrary arguments, inputs, or environments. Matching rules must align with actual execution policy rather than treating naive command string splitting as a security boundary.

### 7.2. Denial sequence followed by privileged activity

An investigative sequence may look like:

1. A user incurs multiple denied `sudo` requests.
2. Shortly afterward, a related privileged process or action appears on the same host and session.
3. No matching privilege grant or approval is found.

This sequence raises triage priority, though it does not prove the earlier denials caused the later activity. Another approved session or valid privilege update may have occurred concurrently.

Count thresholds and time windows must be tuned to real telemetry. Never set one threshold for everyone and assume fewer attempts are safe. A single denied attempt to open a root shell on a critical host can still merit investigation.

### 7.3. Modifying sudoers or policy then using privileges

Combine policy file write/attribute-change events with subsequent privilege usage. Helpful context includes modifier identity, modifying process, target path, ownership changes, deployment tickets, and baseline diffs.

Example grounded alert: a personal account edits an included policy file without a matching change ticket, followed by root activity from the related session. Alerts should attach both the file-edit event and execution event, rather than simply saying "sudoers changed."

Edits by configuration management tools should also be logged. Legitimate exceptions should bind deployment accounts, agents, hosts, change windows, and expected content types. An allowlist based purely on process name easily hides abuse of that process.

### 7.4. New SUID/SGID or file capability followed by execution

Monitor mode, ownership, and extended attribute changes in protected paths. Compare inventories over time to spot newly privileged files or baseline deviations.

A higher-priority chain than an isolated event is:

- File created or replaced in a user-writable location.
- File receives SUID/SGID or sensitive capabilities.
- File subsequently executes within a suspicious process chain.

SUID/SGID is a valid OS mechanism; do not treat every binary carrying those bits as malware. Likewise, logging a `setcap` command does not prove the capability took effect cleanly. Verify operation results and actual file state, factoring in mount flags, policies, and execution context.

Periodic inventory detects states present at scan time. It can miss short-lived changes that are reverted; event telemetry fills that gap. Conversely, inventory detects deviations introduced before event agents were installed.

### 7.5. Services or scheduled mechanisms leading to privileged execution

Track links between unit, job, config, or executable edits and subsequent privileged runs. No user `sudo` command is needed at the exact moment the service runs; preparing the execution path may have happened earlier.

Questions to answer:

- Who changed an object used by the privileged service?
- Did they have design authority and proper approval to edit it?
- Did the edit affect executables, arguments, environment, or search paths?
- Did the subsequent run actually use the modified object?
- Is there evidence of file restoration attempting to cover tracks?

Retain related service start or reload events when available. Detecting a file change without linking it to execution behavior makes impact hard to assess.

### 7.6. Root execution bypassing mandatory PAM channels

When policy requires administrative sessions through a broker, reconcile Linux activity against broker sessions and managed access paths. Never rely solely on source IP: multiple connections can share NAT, proxies, or bastions.

Missing PAM sessions may indicate a bypass, dropped collector data, break-glass sessions, or automated workloads outside human flows. Conclusions must follow the policy governing that subject. Workloads must be reconciled against service identities and dedicated policies rather than forced into personal accounts.

### 7.7. Loss of observability during privileged activity

Monitor agent dropouts, audit configuration changes, rising backlogs or lost events, clock skew, and log forwarding errors. These are monitoring-integrity detections; they do not by themselves prove privilege escalation occurred.

When paired with policy edits or anomalous privilege use, telemetry gaps heighten risk and belong in the investigative timeline. Never label a window with missing data as "no activity."

## 8. Illustrative timeline

Suppose an engineer is approved to restart a service on `linux-app-lab-01` from 09:00 to 09:15 via a PAM session and restricted command set.

| Event time | Observation | Initial assessment |
|---|---|---|
| 09:02 | PAM session opens; identity and host match approval | Valid access context exists |
| 09:04 | Service restart command runs within scope | Activity aligns with approval |
| 09:06 | Privileged shell request denied | Out-of-scope attempt; success not shown |
| 09:07 | Program runs with EUID 0 in related chain, outside approved command set | Must verify privileged activity outside JEA |
| 09:08 | Agent experiences data-loss gap | Document timeline limitation |
| 09:17 | 09:07 event ingested at central storage | Evaluate 09:07 against approval, not 09:17 |

Analysis must not stop at "the session was still active." The core question is whether the 09:07 activity fell within permitted actions, via which mechanism it occurred, and whether linking evidence is strong enough.

If data shows only an executable with EUID 0 lacking origin details, the alert must note missing evidence for user attribution. Triage priority can rise, though inference must never be presented as proven fact.

## 9. Reducing false positives while maintaining coverage

### 9.1. Scoped, time-bound baselines

Common legitimate activity includes package updates, configuration management, backups, monitoring, platform operations, and break-glass workflows. Baselines should express relationships among identity, host, program, deployment source, and schedule.

For example, "verified deployment agent on app host group during change window" is more useful than "ignore any process named deploy." Static hashes are also insufficient if legitimate executables can be invoked with arguments or inputs exceeding scope.

Exceptions need owners, justifications, expiration dates, and revocation conditions. When behavior drifts beyond baseline, route activity back into review. Never suppress an entire user or host simply to quiet a noisy alert.

### 9.2. Break-glass must remain detectable

Emergency sessions may follow separate approval or post-event audit rules. They require justification, account used, asset, timestamps, accountable owner, and evidence.

Never mute alerts across all emergency accounts. Instead, classify alerts against break-glass policy and verify post-event review obligations. Having an emergency ticket does not legitimize arbitrary actions on arbitrary hosts.

### 9.3. Severity and confidence are two separate axes

Unattributed root activity on a host holding critical secrets can carry high potential impact yet low confidence regarding attack mechanism. Alerts should express both.

Priority can rise when multiple independent signals converge: anomalous policy edits, out-of-scope privilege use, new privileged files, and audit gaps. However, three copies of the same event from three collectors are not three independent pieces of evidence.

## 10. Alert verification and response

A useful alert dossier should contain:

- Host, event time, ingest time, and known clock skew details.
- Observed identities along with the method linking them to sessions/users.
- Execution privileges, affected objects, action, and outcome.
- Evaluated approvals, matching conditions, and violated conditions.
- Process tree or event sequence, explicitly noting missing links.
- References to raw records, PAM logs, and related configuration evidence.

Response workflow can follow this order:

1. **Verify data:** rule out duplicates, host misattribution, or UID misinterpretation; check timestamps and collector health.
2. **Verify scope:** look up point-in-time approvals, users, assets, actions, and break-glass flows if applicable.
3. **Assess impact:** determine which accounts, processes, secrets, configs, and assets were actually accessed or changed.
4. **Select appropriate actions:** revoke privileges, terminate sessions, isolate assets, or rotate credentials per playbook and verified impact.
5. **Preserve evidence:** retain raw data, related state, and response decisions under controlled retention.
6. **Close the loop:** document root cause, add coverage, and tune rules/exceptions based on findings.

Ending a PAM session does not guarantee all child processes, scheduled jobs, or other host sessions stopped. Revoking JIT privileges also does not revoke copied secrets. Containment confirmation must check live processes, credentials, and remaining access paths.

Never automatically kill every `root` process based on a single condition. Automation must follow playbooks tailored to assets and services; environments may run alert-only before enabling active response.

## 11. Testing coverage without exploiting vulnerabilities

Use controlled administrative activities in labs to validate detection pipelines. Never run exploits or create dangerous escalation paths in production.

| Lab scenario | Expected outcome | What is being tested |
|---|---|---|
| Approved admin command, right host and window | Telemetry arrives, classified as matching approval | Identity and scope correlation |
| User denied an out-of-policy command | Denied-attempt event exists, no false success | Outcome interpretation |
| Out-of-JEA activity in authorized test script | Alert specifies violated condition | Action reconciliation |
| Valid change updates policy in lab | Change evidence linked to ticket | Config and exception tracking |
| Late-arriving event after session expiration | Evaluated against event time | Latency handling |
| Approval sync service temporarily unavailable | Logs insufficient-context state | Separating missing data from unauthorized use |
| Collector stopped during controlled test | Coverage alert emitted, gap documented | Monitoring integrity |
| Direct session or workload outside sample AUID filter | Dedicated source/rule verified or gap documented | Coverage outside user sessions |

Each test must record timestamps, host, test identity, permitted action, source events, destination events, and rule outcomes. Verify both alerting cases and well-documented legitimate operations.

If testing shows logs on the source host without alerts at the processor, the detection pipeline is incomplete. Conversely, an alert lacking a raw event reference fails traceability requirements.

## 12. Measurement and operations

Metrics should be defined with clear denominators and asset scopes:

- **Telemetry coverage:** fraction of in-scope hosts actively shipping all mandatory data sources.
- **Identity attribution rate:** fraction of privileged activities linkable to identities or workloads at defined confidence.
- **Approval reconciliation rate:** fraction of events carrying sufficient data for point-in-time policy evaluation.
- **Detection latency:** elapsed time from event occurrence to alert, separate from human response time.
- **Data health:** dropped events, ingest lag, parse errors, enrichment failures, and clock skew.
- **Test results:** executed scenarios, expected outcomes, actual outcomes, and open gaps.

Dropping alert counts do not prove better security. They can stem from better rules, or from dead collectors and overly broad exceptions. Whenever policies, distributions, agents, workload architectures, or PAM mechanisms change, re-test affected data pipelines.

## 13. Mistakes to avoid

| Mistake | Consequence | Fix |
|---|---|---|
| Searching only `sudo` in logs | Misses other privilege mechanisms | Combine processes, credentials, configs, and inventory |
| Treating every `euid=0` as an attack | High noise, lost prioritization | Reconcile against approval scope and behavior |
| Treating current `uid` as the login user | Wrongful attribution | Keep initiating identity, execution identity, and linking method separate |
| Reading failure logs as successful escalation | Misreported outcomes | Separate attempt, obtaining privilege, and using privilege |
| Joining trees by PID alone | Mislinked processes | Include host, boot, and start time |
| Comparing ingest time to JIT expiry | Wrong conclusions on delayed logs | Use event time and check clocks |
| Ignoring missing approval data | Silent blind spots | Record unknown status and investigate appropriately |
| Allowlisting entire accounts or executables | Hides abuse of legitimate objects | Scope, time-bound, and document exceptions with evidence |
| Closing a session and assuming all rights are gone | Leaves active processes or usable credentials | Verify host state, processes, and secrets |

## 14. Case study exercise

A Linux host lets operations use personal accounts and elevate via PAM. Approval permits one engineer to run limited diagnostic commands for 20 minutes. The system receives a denied `sudo` event, an execution with EUID 0, and a policy file modification record. Data arrives out of order; part of the process tree is missing.

Build an investigation dossier meeting these requirements:

1. Order by event time, noting ingest times and clock reliability separately.
2. Separate what data sources prove from links that are only hypotheses.
3. Identify information required to tie EUID 0 back to the login account and PAM session.
4. Reconcile asset, action, and timeframe; do not check only whether the session remained open.
5. Specify additional data needed to confirm whether the policy edit led to privileged activity.
6. Propose response actions aligned with impact, and describe how to verify privilege revocation.

A strong conclusion need not rush to claim exploitation. It clearly states evidence, confidence, identified violations if any, gaps needing clarification, and next verification steps.

Privilege escalation detection delivers value when it connects **used privileges**, **initiating identity**, **approved scope**, and **execution evidence**. Linux telemetry supplies technical traces; PAM supplies governance context. Combining both distinguishes legitimate operations, overreach attempts, and privileged activity requiring incident response.
