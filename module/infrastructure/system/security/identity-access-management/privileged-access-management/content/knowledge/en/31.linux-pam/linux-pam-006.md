# Command audit on Linux in PAM systems

Command audit is the recording, correlation, and protection of evidence regarding commands executed on Linux, especially during sessions using administrative privileges. The goal is to answer: **who initiated the action, under which account's privileges, which program executed, on which host, in which session, and what evidence exists of the outcome**.

A log line stating "user logged in" does not tell what that user did after receiving privileges. Conversely, a record stating "root ran program" is insufficient to hold accountable the person who opened the session. Command audit design must connect these two ends, then link them to access requests and approvals in the privileged access management system.

In this lesson, PAM in the module name stands for **Privileged Access Management**. Linux-PAM is Linux's framework for authentication, account checks, and session management. The two concepts are related but not identical: Linux-PAM modules can help preserve session identity markers; they do not turn all shell activity into a complete command log by themselves.

## 1. Learning outcomes

After this lesson, learners will be able to:

- Distinguish shell history, `sudo` decision logs, Linux Audit events, and session input/output recordings.
- Explain the differences among `auid`, `uid`, `euid`, and user identities in PAM systems.
- Design an intentional command-collection scope rather than assuming logging every `execve` equates to logging every action.
- Configure and verify illustrative audit rules in a lab host.
- Assemble records into events, reconcile against privileged sessions, and identify evidence gaps.
- Establish operational criteria for log forwarding, secret protection, and handling collection path failures.

The configuration exercises below are for authorized Linux lab hosts. Examples are not drop-in configurations for every distribution or production host.

## 2. Separating three questions: permitted, executed, and outcome

A valid request might be: "Engineer An is permitted to check payment service status for 15 minutes per ticket CHG-2048." Three layers of evidence must be separated:

| Question | Appropriate evidence source | What cannot be inferred from that source alone |
|---|---|---|
| Was An permitted to act? | PAM approval, JIT grant, `sudo` policy | Does not prove the command was actually run |
| Which program did the privileged process launch? | Execution events from Linux Audit, elevation tool command logs | Does not prove business impact completed |
| What was the command outcome? | Process exit code, output, service logs, post-change state checks | Output may be incomplete or miss full side effects |

Command audit primarily clarifies execution behavior. It supports investigation, auditing, and anomaly detection; logging itself does not replace least privilege or command-blocking controls.

For example, recording that an account-management program launched does not by itself prove a new account was created successfully. Confirming results requires checking exit codes, account data, and related logs.

Conversely, a command denied by `sudo` is important evidence of an out-of-policy request, even though no target process ran as root. Collecting only executions at `euid=0` misses these denial decisions.

## 3. Multi-layered evidence architecture

A practical design typically follows this chain:

```text
Personal identity + MFA
        |
PAM request / approval / time-bound grant
        |
SSH or management access gateway
        |
sudo / authorization tool
        |
Linux processes and audit events
        |
Off-host log collector + evidence store
```

No single key always appears across all layers. PAM may have its own session ID; Linux Audit has an audit session ID; `sudo` may have an I/O log ID. Therefore, design explicit mappings across sources rather than naming fields `session_id` everywhere and assuming they match.

| Collection layer | Primary value | Limitations to remember |
|---|---|---|
| Shell history | Helps operators review typed commands | Can be edited, miss sessions, or remain unflushed to disk |
| `sudo` event logs | Requester, target account, allowed or denied commands | Child commands inside a root shell need extra mechanisms |
| Linux Audit | Kernel-layer view of syscalls and process details | Does not log every action inside an existing process |
| I/O recording | Visual context and recorded session streams | Not equivalent to a structured log of executed programs |
| Application and service logs | Impact on target system and business logic | Needs mapping back to human operator or source request |
| Independent log store | Retention, querying, and tamper resistance | Forwarding pipeline completeness must be monitored |

Shell history remains helpful operationally, but should never be the sole evidence of a privileged session. Simply enabling `HISTTIMEFORMAT` or saving `.bash_history` does not constitute trustworthy command auditing.

## 4. Preserving original identity when switching to root

### 4.1. Identity fields

Suppose An logs in with personal account UID 1001, then runs a command via `sudo` targeting root.

| Field | Meaning when reading evidence |
|---|---|
| `auid` or login UID | Original login identity attached to the audit process chain |
| `uid` | Real UID of the process at event time |
| `euid` | Effective UID used for many permission checks |
| `ses` | Linux Audit session ID, if set |
| `pid`, `ppid` | Process and parent process on the target host |
| Target account in `sudo` logs | Account the user requested to switch to |
| PAM Actor ID | Identifier in the access management system, mapped to Linux account |

In a properly configured session, a command run as root can show `auid=1001` and `euid=0`. This is valuable: the active privilege is root, while the login origin remains UID 1001.

However, seeing 1001 alone does not guarantee it is always An. UIDs can be reused after account deletion; local accounts with the same name can differ across hosts. Store host identity and point-in-time identity mappings alongside events.

### 4.2. Role of pam_loginuid

The `pam_loginuid` module sets the login UID attribute at the session entry application. Linux-PAM documentation notes this module fits entry points like `sshd` or `login`; placing it in `sudo` or `su` can erase original identity meaning by overwriting it with the newly assumed account. See [Linux-PAM's pam_loginuid documentation](https://github.com/linux-pam/linux-pam/blob/master/modules/pam_loginuid/pam_loginuid.8.xml).

You can observe the current session via:

```bash
id
cat /proc/self/loginuid
cat /proc/self/sessionid
```

These are read-only checks. They do not configure PAM stacks and do not prove all other login paths are correct.

If login UID is `4294967295`—displayed by some tools as `unset` or `-1`—the session lacks a valid login UID. Never arbitrarily assign a person to this field to clean up reports. Identify the session entry path and fix configuration at that entry point.

An account shared by many people still lacks individual accountability even with `auid`. If a PAM gateway maps multiple humans onto one shared target account, the evidence store must preserve the actor–session–host mapping at the gateway and protect it accordingly.

## 5. Scoping before writing rules

The phrase "audit privileged commands" can refer to several distinct scopes:

1. User requests to run commands via `sudo`, including denied requests.
2. Programs executed with effective UID root inside user sessions.
3. All programs executed in a login session, before or after privilege change.
4. Programs running under application accounts, with Linux capabilities, or inside containers.
5. Remote service operations initiated by a command on the Linux host.

Never write a single rule and claim it covers all five scopes.

For instance, a rule filtering `euid=0` covers part of root activity. It does not fully cover commands under `postgres`, non-root application accounts, or processes holding sensitive capabilities with non-zero `euid`.

Similarly, `auid>=1000` is an assumption about lab user UID ranges. Enterprises using centralized identities may have different UID ranges. System accounts can also land in high UID ranges if allocation policies are inconsistent.

Collection scope should be documented as an explicit decision, such as:

> Collect program executions with euid root originating from login sessions whose auid falls within verified user ranges; supplement with sudo logs for allow/deny decisions and a separate design for automated workloads.

This statement lets readers evaluate gaps without guessing from "audit is enabled."

## 6. Preparing the lab host

Following examples assume:

- A 64-bit lab host with Linux Audit and utilities `auditctl`, `ausearch`, and `augenrules`.
- Learners use personal accounts with UID 1000 or above.
- Appropriate administrative privileges to view and configure audit on the lab host.
- Current rules are not locked immutable, or a maintenance change and reboot workflow is prepared.
- Program paths in examples are verified against the lab host.

Gather baseline inputs:

```bash
uname -m
id
sudo -V
command -v auditctl
command -v ausearch
command -v augenrules
sudo auditctl -s
sudo auditctl -l
```

`/etc/login.defs` offers local UID range hints, though `UID_MIN` alone is not proof of enterprise-wide centralized identity policy.

Save `auditctl -s` and `auditctl -l` outputs into lab records before changing anything. Inspect enabled state, daemon PID, lost record counts, and exclusion rules. Having rules in on-disk files does not prove rules are active in the kernel.

If immutable mode (`-e 2`) is active, do not try to disable or bypass it just to test loading. Lab exercises must follow proper maintenance workflows; editing on-disk files does not equate to immediate runtime effect.

## 7. Illustrative rule for root programs in user sessions

### 7.1. Intentionally narrow configuration

In environments using `augenrules`, create or edit a separately managed lab file, e.g., `/etc/audit/rules.d/50-pam-command.rules`, containing:

```text
-a always,exit -F arch=b64 -S execve,execveat -F auid>=1000 -F auid!=unset -F euid=0 -k pam_root_exec
```

This is rule file content, not a shell command line. Do not add `sudo` or an `auditctl` prefix inside the file.

Meaning of components:

| Component | Role |
|---|---|
| `always,exit` | Evaluates record creation at the syscall exit filter |
| `arch=b64` | Selects the 64-bit ABI syscall table before resolving syscall names |
| `execve,execveat` | Targets the specified program execution paths |
| `auid>=1000` | Limits to the lab's assumed login UID range |
| `auid!=unset` | Excludes unset values from numeric comparison |
| `euid=0` | Selects events matching effective UID root |
| `-k pam_root_exec` | Tags events for querying and operations |

Because `success=1` is omitted here, the rule does not proactively drop failed syscall events if other conditions match. Do not assume failed executions carry identical argument records as successful ones; inspect actual collected data.

Linux Audit's [audit.rules documentation](https://github.com/linux-audit/audit-userspace/blob/master/docs/audit.rules.7) details rule syntax, ABI separation, and unset login UIDs. Verify syntax and syscalls against the installed version.

If the kernel or audit userspace rejects `execveat`, loading may fail. Record that gap, identify supported versions, and deploy compatible changes; never leave an erroring line and mark coverage complete.

### 7.2. 32-bit ABI on bi-arch hosts

If the host permits running 32-bit programs and that is in scope, add the matching rule after confirming support:

```text
-a always,exit -F arch=b32 -S execve,execveat -F auid>=1000 -F auid!=unset -F euid=0 -k pam_root_exec
```

Do not blindly add `b32` on every architecture. Hosts lacking that ABI may fail to load the rule or have no corresponding test cases.

### 7.3. Broader option for user sessions

If requirements call for tracking programs across entire user sessions, you can choose an option without filtering `euid=0`:

```text
-a always,exit -F arch=b64 -S execve,execveat -F auid>=1000 -F auid!=unset -k pam_login_exec
```

This is an **alternative scope option**, not a line to add by default alongside the narrow one. Overlapping rules can complicate key interpretation and effective evaluation; design ordering and test with real data.

The broader option captures more context but increases event volume and risk of capturing arguments with sensitive data. It still cannot log actions occurring internally within an existing process.

## 8. Loading and verifying configuration

On a lab host confirmed to use `augenrules`:

```bash
sudo augenrules --check
sudo augenrules --load
sudo auditctl -l
sudo auditctl -s
```

`augenrules` compiles `.rules` files in the rules directory and optionally loads them into the kernel. `--check` checks whether the compiled file needs updating, not full syntax, coverage, or runtime effect. Details are in [the augenrules manual](https://github.com/linux-audit/audit-userspace/blob/master/docs/augenrules.8).

When accepting a change, distinguish:

- Does the source file contain the exact intended lines?
- Did loading report any errors?
- Does the desired rule appear in the runtime rule list?
- Does a new test event actually arrive in the evidence store?

If one rule is rejected while others load, never report the entire batch as successful. Document what applied and what failed before remediating.

Never use `auditctl -D` as routine prep because it wipes other audit rules. Never disable audit to make a lab "work." Immutable locking should also be a planned change after rules are verified, not bundled into the first test.

Lab rollback means removing strictly the configuration added by the lab and reloading per host mechanism. If runtime is locked, restoration needs an appropriate reboot schedule. Never overwrite the entire ruleset with a short sample.

## 9. Supplementing with sudo logs and I/O recording

Linux Audit shows process-level activity; `sudo` logs add elevation intent and policy decisions.

An example enabling output logging for an existing lab group:

```sudoers
Defaults:%pamops use_pty
Defaults:%pamops log_output
```

These lines grant no command execution rights to the group. Execution rights must be defined separately per least privilege. Only add configuration via the host's `sudoers` management tooling and workflow; validate with `visudo` before acceptance.

Do not enable `log_input` by default simply to collect more data. Input streams can capture passwords, keys, file contents, or customer data. Output can also contain secrets, so output-only recording does not eliminate access control and protection requirements on recordings.

Some `sudo` versions support `log_subcmds` to record child commands via intercept mechanisms. This feature has compatibility requirements and does not guarantee recording shell builtins. Test on the exact version and applications; never enable it based on option name alone.

The [sudo project's sudoers manual](https://github.com/sudo-project/sudo/blob/main/docs/sudoers.man.in) distinguishes event logging, I/O logging, and subcommand logging. Operators must consult the manual for their installed version.

Two questions must be tested independently:

1. Is there an event for the initial `sudo` request?
2. If the command opens a shell or interactive program, which source observes inner activity?

Having a record launching `sudo -i` does not mean every inner command appears in `sudo`'s event log. Linux Audit and I/O recording complement each other but neither completely replaces the other.

## 10. Execution tests and interpreting results

### 10.1. Generating an identifiable event

Start a fresh login with a personal account, inspect login UID, and record the lab start time:

```bash
date -u
id
cat /proc/self/loginuid
cat /proc/self/sessionid
```

Then run an informational command already permitted by lab policy:

```bash
sudo /usr/bin/id
```

Expected conditions under the `pam_root_exec` option:

- The `sudo` request is logged with initiating account and target account.
- An execution event for `id` matches the rule.
- Event login UID matches the personal session; target program effective UID is root.
- The event is searchable at the off-host log collector after expected forwarding latency.

The `/usr/bin/id` path must be accurate on the host. Never expand `sudo` rights just to force a sample command to run.

### 10.2. Separating launch success from completion success

If permitted by the lab, run:

```bash
sudo /usr/bin/false
```

This program launches successfully yet exits non-zero. Therefore `success=yes` on the execution syscall event must not be translated as "the command completed successfully."

Determining command completion requires a separate source, such as exit status recorded by session tooling or task outcome logs. Do not treat the `exit` field of an execution syscall record as the final exit code of the whole program.

### 10.3. Testing shell builtins

Inside a lab shell holding appropriate permissions under current policy:

```bash
type cd
type printf
cd /
printf '%s' 'PAM-LAB-BUILTIN'
/usr/bin/printf '%s' 'PAM-LAB-EXTERNAL'
```

`cd` and `printf` may be handled directly by the shell; check `type` output to see actual behavior. The external `/usr/bin/printf` serves as a comparison for separately executed programs.

Do not expect an `execve` record for every builtin. I/O recording may supply session context, though seeing strings on screen does not prove the shell successfully performed the underlying action.

### 10.4. Testing denied requests

Use a predefined lab test case to confirm policy denies properly. Expected evidence lies in `sudo` or PAM decision logs.

If the target program never launched, do not demand that the root execution audit rule emit an event as if it had run. These are two distinct event types requiring separate acceptance criteria.

## 11. Reading a multi-record event

The example below is abbreviated synthetic data to explain fields, not live host logs and not a complete parser test fixture:

```text
type=SYSCALL msg=audit(1795741200.250:4201): arch=c000003e syscall=59 success=yes exit=0 ppid=2210 pid=2211 auid=1001 uid=0 euid=0 tty=pts0 ses=42 comm="id" exe="/usr/bin/id" key="pam_root_exec"
type=EXECVE msg=audit(1795741200.250:4201): argc=1 a0="/usr/bin/id"
type=CWD msg=audit(1795741200.250:4201): cwd="/home/an"
```

Records sharing `msg=audit(...:4201)` belong to one event on this host. `ausearch` can present an event's records together; never grep only lines matching a program name and discard the rest. See [the ausearch manual](https://github.com/linux-audit/audit-userspace/blob/master/docs/ausearch.8).

Interpreting the example:

- `auid=1001` is the login UID for tracing original identity.
- `euid=0` shows effective UID in this event is root.
- `exe` shows the recorded program path; `a0` is caller-supplied argv[0], not an unconditionally trustworthy executable identifier.
- `cwd` adds working directory, useful when arguments use relative paths.
- `pid`, `ppid` aid reconstructing process relationships within that timeframe.
- `key` helps filter rule groups, not judge maliciousness.
- `success=yes` here refers to the audited syscall, not business completion.

Real events may include `PATH`, `PROCTITLE`, or other records. Never assume every execution syscall produces exactly this illustrative record set.

Arguments can be hex-encoded or split into multiple parts. Long command lines, spaces, quotes, and special characters must all be tested against parsers. Never split records on spaces assuming each token is a complete field.

In multi-host stores, serial number 4201 is not globally unique. Bind host identity, boot context when available, and event timestamp. PIDs and audit session IDs must likewise never be treated as permanently unique.

## 12. Querying for verification and investigation

The following commands only read audit data within an authorized account's scope:

```bash
sudo ausearch -k pam_root_exec -ts recent -i
sudo ausearch -k pam_root_exec -ul 1001 -ts today -i
sudo ausearch -m EXECVE -ts recent -i
sudo ausearch -a 4201 -ts today -i
```

`-ul` filters by login UID; do not confuse it with a filter on current UID only. When verifying actors, favor numeric UIDs and point-in-time identity mappings; usernames resolved on an analysis host may not accurately reflect directory state at event time.

Notes when interpreting results:

- `recent` or `today` windows are convenient in labs, but investigations need explicit time windows with timezones.
- Searching `EXECVE` checks execution records; it does not replace querying `sudo` denial decision logs.
- Searching by serial must bind host and timeframe to avoid conflating matching numbers from elsewhere.
- Rotated, archived, or centrally shipped data may no longer exist in default local query ranges.
- Empty results prove only that the current query returned nothing, not that no activity occurred.

In a central repository, an investigative query should clearly specify filter conditions:

```text
host_id = verified target host
event_time = incident timeframe
login_uid = source UID of session under investigation
event_kind = program execution or sudo decision
pam_session_id = via session correlation table, if available
```

This describes logical query intent, not syntax for a specific SIEM product.

## 13. Correlating with tickets and PAM sessions

An execution record rarely carries an approval ticket automatically. Never require operators to type a ticket into an environment variable and treat that as sole trustworthy evidence; anyone controlling the session can alter self-reported data.

A correlation design can include:

| Data group | Example fields to retain |
|---|---|
| Approval | Request ID, ticket, approver, scope, duration |
| Identity | Stable Actor ID, target login account, point-in-time UID |
| Session | PAM session ID, audit `ses`, connection source, open/close timestamps |
| Host | Host ID, hostname at event time, boot context if available |
| Execution | Event ID, PID/PPID, executable, arguments, UID/EUID, key |
| Ingestion | Collector receipt time, sender source, processing status |
| Auxiliary evidence | I/O recording ID, command outcome, service logs |

Example workflow reconciling an out-of-scope command:

1. Pull execution event on host and identify login UID, session, and timestamp.
2. Locate matching login session from SSH or session management system.
3. Map target session back to actor at the PAM gateway.
4. Locate active request, approved account, and approved resources.
5. Compare granted rights against actual actions and outcome logs.
6. Flag confidence level of conclusions and missing sources.

If two concurrent sessions share the same target account without strong session identifiers, document the ambiguity. Never pick the closest timestamp and present it as a proven link.

JIT expiration also does not guarantee previously spawned processes or credentials disappear. Auditing must watch for sessions and actions continuing past the access window, while revocation mechanisms must be tested separately.

## 14. Important blind spots

### Shells, scripts, and long-lived processes

An interpreter can execute many actions within a single process. Auditing the launch of `bash` or `python` does not log individual statements inside a script.

Pipelines spawn multiple programs; redirections are typically handled by the shell. One typed user string does not correspond 1:1 to one execution record, nor does an execution record necessarily contain the exact typed string.

Script paths or arguments do not prove exact script contents at runtime. Sensitive tasks require deployment version provenance or managed file integrity evidence.

### Remote operations

A database admin CLI can execute numerous SQL operations after launching. API CLI calls can mutate external systems.

Host auditing shows the client program, whereas server-side change conclusions require application logs, database audits, or corresponding API logs.

### Service accounts and automation

Cron, systemd, or deployment tools may launch processes with login UIDs outside human ranges or unset. Rules like `auid=unset` exclusion intentionally omit much of this group.

A workload started by a human via a service manager may also drop the interactive session's process chain and login UID. Reconcile job IDs, deployment IDs, workload accounts, and service control logs.

Never disguise a service account as a human user just to satisfy rule filters. Define distinct identities and coverage for workloads.

### Containers and non-root privileges

Containers share the host kernel and may remap UIDs across namespaces. A UID seen inside a container does not always equal the same UID on the host.

Installing `auditd` inside a container does not create an isolated kernel audit domain like a VM. Collect at the host and bind point-in-time container, pod, or workload metadata.

Linux capabilities and privileged application accounts also need separate evaluation. Filtering on root is one slice, not a complete definition of all sensitive privileges.

## 15. Protecting logs and sensitive data

Command audits easily capture secrets when programs accept credentials directly in arguments. Those values can land in `EXECVE`, elevation tool logs, and session recordings.

Good design reduces leakage sources before adding filters:

- Use appropriate application and vault secret-injection mechanisms rather than putting tokens or passwords on command lines.
- Use short-lived, least-privilege credentials to reduce blast radius if leaked.
- Review output, stdin, environment, and temp files when evaluating secret flows; moving out of argv does not make everything automatically safe.
- Separate permissions among evidence viewers, PAM operators, and target-host administrators.
- Audit searches, views, exports, and deletions in the evidence repository.

Masking data in the UI does not erase originals in storage. If keeping both raw evidence and masked views, specify explicitly who can access each.

When exporting evidence for investigations, store controlled raw copies, source metadata, export time, and package hashes. Hashes detect tampering after export; they do not prove original logs were complete or untampered prior to export.

Retention should reflect investigative needs, applicable obligations, and actual collected data types. Never pick an arbitrary universal day count as sufficient for all systems.

## 16. Operating during log spikes or forwarding failures

Checks verifying only "audit service is running" miss data loss along the pipeline. Observe at least three points:

1. Is the kernel generating and passing records to userspace?
2. Is the host writing and forwarding them?
3. Is the collector ingesting, correlating events, and storing them for queries?

Per [the auditctl documentation](https://github.com/linux-audit/audit-userspace/blob/master/docs/auditctl.8), status output shows backlog and lost counts; immutable mode `-e 2` also affects configuration mutability. Monitor metrics over time rather than taking one snapshot as permanent assurance.

On hosts, inspect disk space, write latency, rotation, and out-of-space reactions. `auditd.conf` settings must fit the service's fault tolerance; see [the auditd.conf documentation](https://github.com/linux-audit/audit-userspace/blob/master/docs/auditd.conf.5).

On the transport path, ensure:

- Authenticated and encrypted connections per forwarder capability.
- Buffers sized for expected outages with near-full alerts.
- Proper acknowledgments, retries, and deduplication.
- Monitoring latency from event time to ingest time.
- Periodic canary events confirming end-to-end searchability.

Never blindly enforce "halt everything on log loss" or "keep running regardless of loss" without impact assessment. For each asset tier, decide whether new sessions are allowed, existing sessions continue, or emergency paths activate when full evidence capture fails.

For break-glass, still record user, reason, timestamp, scope, and missing evidence windows; then reconcile and revoke or rotate credentials per workflow. Urgency does not make audit gaps negligible.

## 17. Acceptance matrix and troubleshooting

### 17.1. Scenarios to include in a lab

| Scenario | Expected evidence | Mistake to detect |
|---|---|---|
| User runs permitted root command | `sudo` event and execution event link to actor | Seeing only root, losing origin identity |
| Denied `sudo` request | Denial decision log | Expecting a root execution event even though nothing ran |
| Program launches then exits non-zero | Execution evidence, outcome distinguished | Misreading `success=yes` as business success |
| Shell builtin | Coverage accurately documented, supplemental sources if needed | Expecting an exec event for every shell statement |
| Runs under non-root application account | Captured by designed scope or documented out of scope | Claiming root rules cover everything |
| Workload with `auid` unset | Dedicated workload design or owned exception | Excluding from rules and forgetting entirely |
| Collector disconnect | Alert, buffering, and defined session policy | Assuming local logs mean central store is complete |
| Long arguments or special characters | Parser preserves data and assembles records | Truncation, bad field splitting, dropped arguments |
| Two hosts share serial or UID | Actors and events never conflated | Using serial or UID as global key |

Do not test with destructive actions. Denials, collector loss, or disk exhaustion should be simulated safely in labs with recovery plans.

### 17.2. Execution event not found

Check in sequence:

1. Are query window, timezone, and data source right?
2. Did the test command execute an external program or a builtin?
3. Did it go through elevation and meet the rule's `euid` filter?
4. Is login UID set and within range?
5. Are the actual ABI and syscall covered?
6. Is the rule loaded at runtime; did an earlier exclusion rule or setting block capture?
7. Did kernel, audit daemon, forwarder, or collector report dropped records?

Never solve missing events by loosening all filters or deleting other rules before finding the root cause.

### 17.3. Event exists but cannot be attributed to a person

Reconcile shared accounts, entry-point PAM stacks, access gateway metadata, login UID, and clock synchronization.

If historical logs are insufficient, investigation findings must state the uncertainty level. Fixing current configuration cannot recover lost historical identity mappings.

### 17.4. Excessive data volume

Measure high-volume generators before changing scope. You may need to separate interactive users from workloads, tune overlapping rules, or optimize queries.

Never drop an entire event class solely because it is noisy if that class represents committed risk coverage. All coverage reductions require documented impact and accountable owners.

## 18. Comprehensive practical scenario

Operations granted An JIT access to `app-linux-01` to inspect services during a maintenance window. SOC detects a program outside the planned task list executed as root.

Available evidence:

- PAM request recording An's actor ID, host, ticket, and access window.
- Session logs with connection start time and gateway session ID.
- Linux Audit recording executable, login UID 1001, effective UID root, and audit session ID.
- `sudo` log recording requesting account and target account.
- Collector received raw event and accompanying records.
- Service log recording a subsequent state change.

Proper analysis verifies each link, compares the command against approved scope, and checks actual impact. Running within the JIT window does not validate the command; JIT bounds duration, while task scope must still be governed.

If a record shows the program launched without outcome-confirming sources, report "program execution as root observed." Conclude "configuration successfully changed" only when supporting evidence confirms the change.

An acceptable lab handover file includes chosen scope, source configs, runtime rules, raw test events, interpretations, actor/session mappings, collector results, and remaining limitations. This enables independent verification rather than trusting a screenshot saying "audit enabled."

## 19. Self-check questions

1. Why are `auid=1001` and `euid=0` more valuable than a line merely stating "root ran command"?
2. Why can placing `pam_loginuid` at the wrong privilege-switching point break traceability?
3. What falls outside the scope of a rule filtering `euid=0` and `auid>=1000`?
4. Can a program returning exit code 1 still produce an execution event with `success=yes`?
5. Why does a root shell not generate `execve` events for internal shell builtins?
6. What additional data is needed to reliably link Linux events to PAM tickets?
7. If a host still holds local audit logs while the collector receives nothing for 20 minutes, what evidence is missing?
8. Why does hashing an exported log bundle fail to prove total host history is complete?

When answering, cite evidence sources and conclusion boundaries. The core skill in command auditing is knowing precisely what was observed, what is merely inferred, and what still lacks confirming data.
