# Shell session recording

## 1. What questions does shell session recording answer?

In Linux administration, privileged access is often exercised through a terminal session: an engineer connects over SSH, switches to a target account using `sudo`, edits configurations, inspects services, and exits. During an incident, a log line showing a successful login or a shell history file is usually insufficient to reveal what the administrator saw and which operations occurred inside the session.

**Shell session recording** is the collection of terminal session data for playback, typically including display output and timing metadata; some solutions also capture input streams, events, or related metadata. In this module, PAM stands for **Privileged Access Management**. Session recording mechanisms can integrate with multiple Linux components, though they are not synonymous with the Linux authentication library suite also commonly named PAM.

Session recording aids investigation and auditing of administrative privileges by adding context: who requested access, who approved it, which asset the session reached, when elevation occurred, and what appeared on the terminal. It must tie into account inventory, least privilege, JIT/JEA, vaulting, credential rotation, and incident response. A huge repository of terminal videos that cannot identify the human user or target account remains difficult-to-use evidence.

After this lesson, learners should be able to:

- Distinguish session recordings from shell history, authentication logs, and execution logs.
- Choose collection points matching the trust level of managed Linux hosts.
- Run a lab recording terminal output with `script` and replaying it with `scriptreplay`.
- Design identity correlation, log protection, sensitive data handling, and collector failure policies.
- State clearly which conclusions can and cannot be drawn from a session recording.

## 2. What does a terminal recording actually contain?

### 2.1. A terminal is not a command ledger

Interactive sessions typically use a pseudo-terminal, abbreviated as PTY. The shell and inner applications read from and write to this terminal. A recorder can observe output streams, input streams, and corresponding timing depending on implementation.

When a user types `id`, typed characters may be echoed back by the terminal. An **output** recorder may therefore contain the string `id` without capturing a separate input stream. However, that does not turn output into a complete list of executed commands.

Common sources of misunderstanding include:

- The user edits the command line before pressing Enter: terminal capture may show backspaces or cursor movements.
- A shell script runs many programs yet prints only a few lines of output.
- Full-screen applications update the display via escape sequences rather than plain text lines.
- Programs suppress echo for inputs, such as password prompts.
- The user launches background jobs or starts services that keep running after the session ends.

Therefore, distinguish **characters appearing on the terminal**, **data typed by the user**, and **program execution events**. These are three different observation angles.

### 2.2. Data types and limitations

| Source | Primarily shows | Should not be inferred alone |
|---|---|---|
| Shell history | Partial shell command lines saved | Full capture of all actions, results, or real human identity |
| SSH login logs | Authentication, connection open, and close events per config | All activity inside the shell |
| `sudo` decision logs | Recorded elevation requests or executions | Full session contents if I/O recording is not enabled |
| Terminal recordings | Configured captured terminal streams and timing progression | Every host activity, every background job, or every file transfer |
| Execution and system audit | Events selected by audit rules | Screen appearance, full output, or full business context |
| Application, database, and cloud logs | Actions and outcomes at the target service layer | Human identity if the service sees only a shared account |

A sound design joins these sources via session IDs, identities, assets, and timestamps. Never use shell history as an equivalent fallback when session recording goes down.

### 2.3. Output, input, and timing

**Output recording** captures the stream sent from the terminal to the viewer. It is generally useful for session playback and observing error messages, command output, and UI changes.

**Input recording** captures the input stream. This capability carries specific risks: passwords typed when terminal echo is disabled can still be captured in input. Never enable input recording merely for "more complete" logs. Define requirements, policies, and sensitive-data exclusions beforehand.

**Timing data** describes playback cadence. It does not replace absolute synchronized timestamps anchored to trusted sources. A timing file used for replay does not by itself prove the target host's clock was accurate.

## 3. Where to place the recorder?

The collection point determines who can bypass or tamper with evidence. Before picking a tool, identify what permissions the monitored subject holds over the recorder.

```mermaid
flowchart LR
    A[Authenticated administrator] --> B[PAM gateway and access decision]
    B --> C[SSH session to Linux]
    C --> D[Shell and elevation]
    B --> E[Metadata and recording at gateway]
    D --> F[Target host elevation and audit logs]
    E --> G[Off-host evidence store]
    F --> G
```

The diagram illustrates one layout. Not every product captures and correlates all of these streams.

### 3.1. Recording from the shell or user account

A simple example is manually running `script` before starting work. This fits labs, supervised technical support, or reproducing bugs.

It creates no enforcement mechanism by itself. Users can forget to run it, exit the recorder, open another connection, or alter files they own. Adding a command to shell startup files likewise does not guarantee every shell type, non-interactive SSH command, or alternate access path is covered.

### 3.2. Recording at the elevation mechanism

An elevation management solution can record I/O of granted tasks or sessions. This ties recordings to the decision of "who is allowed to run what, as which identity."

Scope still requires verification. Recording a root session granted through an elevation tool does not automatically cover direct root logins, service accounts, consoles, containers, or out-of-band admin channels. If a general shell is permitted, terminal output does not turn it into JEA: the action scope can remain very broad.

### 3.3. Recording at the PAM gateway or bastion

An intermediary gateway can capture connection data passing through it and ship evidence off the target host. When administrators hold root on the target host, this boundary helps because they do not necessarily hold permission to edit the gateway's recording store.

However, a bastion forwarding raw TCP or SSH tunnels cannot inherently inspect encrypted SSH session contents inside. Understand where the solution terminates connections, how it initiates target connections, and what data it actually observes.

Gateway recording delivers real value when access paths are enforced: users cannot SSH directly to target hosts or use an unrecorded gateway without triggering alerts, exception tracking, and evidence.

### 3.4. Agents and audit systems on the target host

Agents can provide local context invisible to a gateway, such as processes, effective identities, or elevation events. Protection depends on agent control permissions, log shipping paths, and the operating system.

If the monitored subject holds full root privileges on the same host, never claim local logs are strictly tamper-proof. Ship data off-host promptly, monitor collector health, and detect gaps. Once a host is compromised, absence of events does not prove absence of activity.

## 4. Linking recordings to identity and granted privileges

### 4.1. Human identity vs. target account

A session may originate from user `an.nguyen`, connect via a vault-managed account, and elevate to `root`. Storing only `user=root` discards the most critical part of traceability.

Illustrative metadata record:

```yaml
sessionId: pam-linux-lab-0007
actor:
  subjectId: employee-lab-0042
  displayName: an.nguyen
access:
  requestId: request-lab-0198
  approvalId: approval-lab-0083
  purpose: Investigate service error in lab environment
target:
  assetId: linux-lab-02
  account: ops-maintenance
  effectiveUser: root
recording:
  mode: output-and-timing
  collector: bastion-lab-01
  state: complete
```

This illustrates information to link, not a mandatory schema for a specific product. In production deployments, add start/end timestamps with timezones, policy MFA verification results, policy version, upload state, and evidence object references.

Never embed vault passwords, access tokens, or private keys in metadata. Use reference IDs to cross-check authorization evidence instead of copying secrets.

### 4.2. Integrating with the JIT lifecycle

A typical control workflow includes:

1. Administrator requests access for a specific asset, task, and timeframe.
2. System authenticates, evaluates policy, and obtains approval when required.
3. Session is created with a session ID; recorder confirms readiness before granting a shell per policy.
4. During the session, elevated rights exist only within the granted scope; events and recordings are linked.
5. Upon completion or expiration, the system enforces session closure, privilege revocation, and credential handling.
6. System confirms complete recording storage or flags incomplete captures, making evidence available to authorized reviewers.

JIT privilege expiration does not always automatically close existing connections or processes. Test exact product behavior. Recording termination likewise does not prove credentials were rotated: that requires separate evidence from the vault and target system.

## 5. Lab: recording shell output with `script`

### 5.1. Objectives and prerequisites

This lab illustrates capturing terminal output streams and timing on a Linux test host equipped with appropriate util-linux tools. It does not build a PAM gateway, enforce recording across all SSH sessions, or produce tamper-proof evidence.

Run under a regular user account inside an interactive terminal on the lab host. Do not require root, do not enter real secrets, and do not test inside sessions handling production data. Tool names and flags may differ across operating systems; verify on your host:

```bash
command -v script
command -v scriptreplay
script --version
script --help
scriptreplay --help
```

Examples below use util-linux options: `--log-out`, `--log-timing`, `--command`, `--return`, `--flush`, `--quiet`. If your installed version lacks support, stop the lab and choose compatible syntax after reading local manuals; never assume programs sharing a name behave identically.

### 5.2. Create an isolated directory and start recording

In the parent shell:

```bash
umask 077
LAB_RECORDING_DIR=$(mktemp -d "${TMPDIR:-/tmp}/pam-shell-recording.XXXXXX")
printf 'Lab recording directory: %s\n' "$LAB_RECORDING_DIR"

script --quiet --flush --return \
  --log-out "$LAB_RECORDING_DIR/session.out" \
  --log-timing "$LAB_RECORDING_DIR/session.time" \
  --command '/bin/bash --noprofile --norc'
recording_rc=$?
printf 'Exit code returned by script: %s\n' "$recording_rc"
```

The `script` command launches a child shell and waits until it exits. The final two lines execute only after you exit the child shell. Note the printed path to avoid mixing up files from different sessions.

Meaning of the flags:

- `umask 077` restricts default permissions on new files and directories in the lab shell; it does not replace centralized evidence-store access controls.
- `mktemp -d` creates an isolated directory, avoiding reusing existing log files or predictable paths.
- `--log-out` sets the output file; this example does not capture a separate input stream.
- `--log-timing` saves timing for playback.
- `--flush` requests flushing data to file more frequently. It does not guarantee durable disk writes or delivery to a remote repository.
- `--return` causes `script` to return the child process's exit status per tool behavior, useful for verifying lab results.
- `--quiet` reduces tool banners on the terminal; do not assume this removes all metadata from files.
- `--noprofile --norc` reduces interference from Bash startup files in the lab. It does not create a sandbox or security boundary.

### 5.3. Actions inside the recorded shell

Once the child shell prompt appears, enter:

```bash
printf '=== START LAB SESSION ===\n'
date -u
id
tty
printf 'Testing normal output\n'
printf 'Illustrative error message\n' >&2
printf '=== END LAB SESSION ===\n'
exit 7
```

Do not enter the parent shell's exit-code check lines inside the child shell. After `exit 7`, you return to the parent shell; the launch snippet above prints the returned exit code. In a normal run, expect `7`.

Standard output and error messages can appear together in the terminal stream. A PTY recording is not a store of two separate stdout/stderr files. `tty` typically displays a PTY device, though the exact path varies per session.

### 5.4. Inspect files and replay

In the parent shell still holding `LAB_RECORDING_DIR`:

```bash
ls -ld "$LAB_RECORDING_DIR"
ls -l "$LAB_RECORDING_DIR/session.out" "$LAB_RECORDING_DIR/session.time"
wc -c "$LAB_RECORDING_DIR/session.out" "$LAB_RECORDING_DIR/session.time"

scriptreplay \
  --log-timing "$LAB_RECORDING_DIR/session.time" \
  --log-out "$LAB_RECORDING_DIR/session.out"
```

Expect both files to be non-empty and replay to display markers and command outputs at the recorded cadence. `scriptreplay` plays back terminal data; it does not re-execute recorded command text. However, display streams can contain control sequences affecting the viewing terminal, so untrusted recordings must be opened in an isolated environment or safe viewer rather than dumped directly into an administrative terminal.

To inspect the file as data showing non-printable characters on the lab host:

```bash
LC_ALL=C sed -n '1,40l' "$LAB_RECORDING_DIR/session.out"
```

This provides partial inspection, not complete sanitization for arbitrary recordings. Never rely on a file having a few readable lines as the sole criterion that replay is complete.

### 5.5. Adding an integrity checksum for the lab

Only after `script` finishes and closes the files:

```bash
(
  cd "$LAB_RECORDING_DIR" || exit 1
  sha256sum session.out session.time > SHA256SUMS
  sha256sum -c SHA256SUMS
)
```

Expect both files to verify `OK`. This illustrates detecting changes against a known digest. Anyone holding write access to both the logs and `SHA256SUMS` can regenerate digests, so files co-located in a user directory provide no independent tamper resistance.

For stronger evidentiary value, digests or manifests must be anchored where monitored subjects cannot modify them, with source authentication, key management, and repository protections. Hashes do not prove the collector captured everything or that input sources were authentic.

### 5.6. What the lab does not prove

A successful lab proves only that the created session generated readable, replayable files per configuration. It does not prove:

- Every SSH session or every Linux account is forced through recording.
- Users cannot exit the recorder, open another session, or alter logs.
- Passwords are always protected from application output.
- Background or non-terminal activities are completely captured.
- The system can automatically cut off access when the collector fails.
- Logs are retained securely for required periods and viewable only by authorized users.

Those properties must be engineered into the PAM architecture and tested independently.

## 6. Protecting sensitive data in recordings

### 6.1. Disabling echo does not mean unrecorded

Applications typically disable echo when reading passwords. In output-only mode, non-echoed passwords normally do not appear via echo. However, if input is captured, typed data can still be logged. Additionally, applications may print secrets directly to output or display them in command results.

Typical leakage sources:

- Running commands printing environment variables containing tokens.
- Viewing config files holding credentials.
- Pasting secrets onto the command line where the terminal echoes them.
- Enabling debug modes displaying authentication requests or headers.
- Querying personal or customer data and printing results.

Never ask learners to enter real passwords to "test whether recording catches them." Use clearly recognizable dummy strings in lab environments when evaluating collection policies.

### 6.2. Choosing collection scope deliberately

Before enabling input recording, specify use cases, authorized viewers, retention windows, and sensitive-data handling mechanisms. If tooling offers masking, test it where data actually originates: input, output, clipboard, file transfers, or interactive UIs. A password masked on screen does not prove the raw log is masked.

Do not blindly rely on regular expressions to scrub every secret post-capture. Data may be split across chunks, contain control sequences, or appear transformed. While awaiting processing, raw captures remain sensitive data.

If creating masked derivatives for review, preserve links to protected originals and audit derivative generation per evidence policy. Never silently alter originals and present them as raw captured data.

### 6.3. Log viewing rights are also sensitive privileges

Someone barred from logging into production could still view secrets and customer data if granted access to all recordings. Therefore:

- Separate roles among session creators, recording system administrators, and auditors.
- Restrict searching, playback, and export of recordings on a need-to-know basis.
- Audit viewing, downloading, and sharing of recordings.
- Separate encryption keys and decryption rights from target-host admin rights wherever possible.
- Define retention windows, legal holds, and deletion per organizational policy.

No universal retention period fits every organization. Base it on investigative needs, contractual duties, applicable regulations, and actual data sensitivity.

## 7. Ensuring evidence integrity and availability

### 7.1. Moving evidence outside the monitored subject's admin domain

Root rights on a target host can suffice to alter local files, change collection settings, or manipulate clocks. Storing logs solely under `/var/log` owned by root does not resolve this conflict if root itself is being monitored.

An architecture can combine:

- Capturing at a gateway off the target host and shipping target-host logs to a separate store.
- Mutually authenticated transport channels protecting data in transit.
- Properly separated write, read, delete, and retention-management permissions.
- Tamper-resistant or immutable storage when platform-supported and properly configured.
- Manifests with digests, completion statuses, and source metadata per session.
- Monitoring collectors, buffers, latency, and data-loss events.

Encryption protects contents from unauthorized key holders; it does not prove logs are complete or from an authentic source. Similarly, immutable storage cannot fix inaccurate data uploaded by a compromised collector from the start.

### 7.2. Recording states must be explicit

Do not use only two states: "file exists" and "no file." Distinguish recording in progress, upload pending, complete recording, partial recording, and collection failed.

For example, the user may have exited the shell while the file still sits in an upload queue. Never display a session as "full evidence saved" until confirmed at the destination store. If the collector disconnected, metadata must retain markers and gap states rather than presenting a partial replay that looks normal while missing a segment.

### 7.3. Collector failures require an explicit access policy

When sessions cannot be recorded, there are two main options:

| Approach | Impact | Conditions to clarify |
|---|---|---|
| Block or terminate access per policy | Preserves recording mandate but can disrupt operations | Pre- and mid-session health checks, safe disconnect, recovery paths |
| Allow continuation by exception | Preserves availability but leaves an evidence gap | Who authorizes, duration, alerts, compensating sources, post-session review |

No single default fits all assets. Decisions must be pre-defined by risk and operational resilience; never let disk exhaustion accidentally become a control bypass.

For break-glass, maintain explicit emergency paths, timely notifications, and post-event review. Never assume emergency sessions are fully recorded if they traverse an access path different from the standard gateway.

## 8. Bypass paths requiring evaluation

### 8.1. Other connections and sessions

Controlling one shell does not automatically cover:

- Direct SSH using another account or key.
- Hypervisor, cloud, or hardware management consoles.
- Non-interactive SSH commands or sessions without PTY allocation.
- Automated tasks running under service accounts.
- Container exec or alternate execution environments.
- Port forwarding, direct service connections, or file transfers.

Each path may need distinct controls rather than forcing everything to look like terminal video. For example, automated tasks typically require workload identities, short-lived credentials, pipeline audits, and application logs rather than pseudo-terminal sessions.

### 8.2. Nested shells and long-lived processes

When spawning a subshell or elevating privileges inside a PTY, output passing through the same terminal may continue to be captured. Yet seeing output does not accurately identify the effective identity of every process.

Session multiplexers or background jobs can outlive the initial connection. When a user reattaches from another channel, never assume the old recorder still captures everything. Test how the system manages sessions, binds session IDs, and monitors continuing tasks.

### 8.3. Displayed output can be misleading

Terminals support cursor movement, line erasure, and control sequences. Raw text, playback, and final screen snapshots can yield different observer impressions.

Therefore, during investigations, keep raw data and metadata, use trusted viewers, and cross-check system audits. Never conclude an operation succeeded merely because the terminal displays `success`; that string could be script output or text echoed by the user.

## 9. Investigation scenario: shared account modifies a service

Suppose a Linux service fails after a maintenance window. Three engineers can all use the `ops-maintenance` target account via PAM; one session elevated to root.

An evidence analysis workflow can proceed as follows:

1. Obtain the impacted asset and detection timestamp from service monitoring.
2. Locate relevant PAM sessions within the window; map target accounts back to human identities and access requests.
3. Verify completion status, capture source, and integrity of each recording before interpreting replay.
4. Review terminal segments containing relevant operations; record session IDs and timestamps rather than taking isolated screenshots.
5. Correlate with elevation logs, file audits, service logs, and deployment records to verify actual changes.
6. Check alternate access paths and collector gaps if evidence is incomplete.
7. Preserve originals, control export permissions, and audit who accessed evidence during investigation.

If replay shows a user running a file-editing command without confirming evidence that the file changed, stop conclusions at that observation. Conversely, absence of a command in replay does not rule out changes via API, background jobs, or another management path.

If indicators show credentials exposed during a session, rotate credentials per incident response procedures and audit where recordings were exported. Deleting one replay copy does not ensure secrets were never viewed or copied.

## 10. Testing criteria for a recording deployment

Test against designed boundaries and actual tooling, not merely checking that the replay button plays. Any fault-injection or collector-disruption tests must run in authorized environments.

| Scenario | Evidence to observe | What must not be missed |
|---|---|---|
| Normal interactive SSH session | Session ID, identity, asset, output, timing, storage state | Correctly binding real human to target account |
| In-session privilege elevation | Elevation decision and relevant recording segment | Effective privilege may differ from login account |
| Sudden connection drop | Last timestamp, recording state, upload handling | Never treat partial files as complete |
| Disk full or collector stops receiving | Alerts and access behavior per policy | Gaps must never be silently ignored |
| Clock skew | Skew indicators and cross-source correlation | Relative replay timing cannot fix wrong clocks |
| Unauthorized user attempts replay view | Access denied and appropriately audited | Log viewing rights must be separately controlled |
| Target host admin attempts local log tampering | Off-host store and alerts preserve accurate evidence | Never rely solely on local hashes that can be regenerated |
| Non-interactive commands and alternate admin paths | Corresponding controls, log sources, or exceptions | Never claim terminal recording covers them by default |
| Dummy secret appears in chosen locations | Capture, masking, and access behavior per policy | Inspect both raw and derivative copies |
| Retention expiration | Proper keep/purge outcome and governance trail | Legal holds must be handled explicitly |

These criteria evaluate real deployments. Completing the `script` lab in this lesson does not mean all these criteria are met.

## 11. Common design mistakes

**Enabling recording in Bash startup files and claiming all sessions are mandatory.** Other session types may bypass those files. Identify allowed access paths and enforce at proper chokepoints.

**Recording input without considering secrets.** This can expose passwords even when ordinary terminal viewers wouldn't see them. Select collection levels per need and test sensitive flows with dummy data.

**Logging only the name `root`.** Effective accounts do not substitute for human identities. Link recordings to access requests, approvers, and assets.

**Giving target admins full rights to delete the evidence store.** When monitored subjects control the sole log store, investigations lack independent verification. Separate privilege domains and ship data off-host.

**Relying on replay to prove every command and outcome.** Terminals are one observation source. System-change conclusions require correlating appropriate audit and application sources.

**Treating recording as a privilege-limiting control.** Session recording mainly supports visibility, investigation, and deterrence; it does not replace least privilege, JIT/JEA, target scoping, or privilege revocation. Alerting and command blocking, if present, are distinct capabilities requiring separate configuration and testing.

**Declaring completion upon user logout.** Confirm the destination repository received complete data and reached complete state. Uploads may still be queued or have failed.

## 12. Self-check exercises

1. Why might output logs contain commands a user typed even without input recording enabled? In which cases can output not serve as a complete command list?
2. An engineer holds root on a target host and recording files reside only locally on that host. Which evidence components can that person alter? What additional trust boundaries are needed?
3. The system sees a closed session while upload remains unconfirmed. What status should be shown and what conditions are needed to mark completion?
4. A recording has a valid digest in the same directory as the log. What does this prove, and what does it fail to prove?
5. During collector loss in an emergency maintenance session, the organization allows continuing by exception. Which decisions, timeframes, and compensating evidence sources must be preserved?
6. A command does not appear in replay, yet application logs confirm a change occurred. List at least three hypotheses to check before ruling out the user.

A sound answer always connects three elements: **observation scope**, **control boundaries**, and **correlating evidence**. Shell session recording realizes its value in PAM only when all three elements are explicitly designed and tested.
