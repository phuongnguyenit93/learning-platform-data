# Collecting diagnostics and flares after reviewing sensitive data

A log-loss or missing-trace incident usually demands more than a dashboard screenshot. Support teams need to know which Agent sends the data, which configuration is effective, when errors began, and which component failed. Diagnostics and flares capture that evidence, yet they can also contain configuration parameters, infrastructure identifiers, or log snippets requiring review before sharing.

A sound workflow achieves two goals at once: **sufficient evidence to investigate and clear data-sharing boundaries**. Capture from the right Agent, component, and time window; review before sending; then hand off the inspected file alongside a reproducible problem statement.

This lesson outlines workflows for the Datadog Agent, containers, and Kubernetes. Commands are examples to adapt to your installed versions and environment, not instructions to transmit live data immediately while reading. Service names, working paths, and scenario details are hypothetical.

## 1. Diagnostics and flares answer different questions

| Evidence type | Appropriate question | Limitation to record |
| --- | --- | --- |
| Version and deployment metadata | Which component and version are running? | Does not prove functionality works |
| Agent status | What state do checks, sources, and modules report? | Point-in-time snapshot when executed |
| Diagnose | What did built-in connectivity checks observe? | Does not prove every app path works |
| Agent/check/tracer logs | In what timeline did errors occur? | Bound by log level, rotation, and retention |
| Loaded configuration | What parameters took effect? | May contain details requiring review |
| Flare | Diagnostic bundle for Datadog Support | Still requires verifying source, contents, and exact uploaded archive |

Datadog documentation describes flare as bundling configs and logs into an archive while scrubbing items such as passwords, API keys, and proxy credentials. Archives can be inspected before confirming upload. [Agent Flare](https://docs.datadoghq.com/agent/troubleshooting/send_a_flare/).

Automated scrubbing reduces exposed secrets, yet does not replace contextual review by the system owner. Hostnames or internal paths are not passwords, yet may still count as internal details needing redaction before external sharing.

### 1.1. Separate generation from sharing

```mermaid
flowchart TD
    A[Define question and incident scope] --> B[Review sources and collection plan]
    B --> C[Collect baseline evidence]
    C --> D{Enough to explain?}
    D -->|Not enough| E[Collect targeted diagnostics or scoped debug]
    D -->|Enough| F[Prepare shareable output]
    E --> F
    F --> G[Build archive and inspect contents]
    G --> H{Sensitive items remain?}
    H -->|Yes| I[Create redacted share copy and re-inspect]
    I --> G
    H -->|Verified| J[Send exact file via chosen support channel]
    J --> K[Log handoff and revert debug settings]
```

This is a recommended workflow in this lesson, not an internal Datadog diagram. Crucially, final inspection must apply to the exact file transmitted, not merely the initial draft archive.

## 2. Write the support question before collecting files

A focused request:

> From 03:10 to 03:25 UTC, Logs Agent on node A logged intake retries. Metrics on the same node stayed current. Need to determine whether failure sits in logs delivery or this component's proxy configuration.

That framing selects the right diagnostics and Agent logs. Saying "Datadog is broken, sending everything" produces a bloated archive lacking anchors for the recipient.

Scope template:

```text
Symptom and affected signals:
Site / organization / environment:
Representative service, host, or pod/container:
Failure window and timezone:
Component to investigate:
Version and deployment method:
Last known healthy time:
Changes near onset:
Hypotheses to verify:
Evidence already gathered and gaps:
```

Never put API keys or credentials into this template. Record secret sources or references to inspect; responders rarely need live secrets to diagnose site, proxy, or check settings.

### 2.1. Pick the right source before increasing verbosity

| Issue | Starting source |
| --- | --- |
| Agent fails to start | Service manager/install logs and startup config |
| One check not running | Status of exact Agent and check instance |
| Logs retrying | Logs Agent status and send errors in incident window |
| Traces missing from one service | Service tracer plus Trace Agent receiving it |
| Kubernetes state/events missing | Cluster Agent, related Node Agents, and RBAC scope |
| High Agent CPU | Status, logs, and profiling tied to isolated symptom |

Do not collect from all nodes just because one app pod lacks traces. Pick one affected source and, when needed, one healthy comparison source. If broadening scope, document the new hypothesis requiring it.

### 2.2. Preserve evidence before restarting

Restarts alter PIDs, counters, runtime state, and error context. Whenever operations permit, capture status and logs before restarting. If you already restarted to restore service, record the exact timestamp and what changed.

A flare captured after errors cleared may still help, yet may lack live state from the incident. Tag every artifact with capture time and system state to avoid misreading.

## 3. Audit source data before expanded collection

Before enabling debug logging, streaming logs, or profiling, consider what data could enter the artifact. The question here is "where will collection pull from and what might it contain?", not merely grepping for `password` inside the final ZIP.

| Information class | Examples to inspect | How to preserve diagnostic value |
| --- | --- | --- |
| Auth secrets | API/app keys, tokens, proxy credentials, private keys | Keep field names and structure; strip real values |
| User data | Emails, customer IDs, request bodies, URL queries | Substitute dummy values or consistent placeholders |
| Infrastructure info | Hostnames, internal IPs, cluster/resource IDs, paths | Preserve component relationships where needed |
| App/DB content | SQL, payloads, dynamic data inside stack traces | Keep error type, data shapes, and reproducible format |
| Manifests and env | Annotations, env vars, commands, mounts | Keep only reviewed relevant configuration |
| Binaries/profiles/captures | Heap, CPU profiles, packet captures, dumps | Clearly classify data type and approved reviewers |

Do not assume an innocent filename guarantees harmless contents. Install logs or error messages can embed credential-bearing URLs, and screenshots can expose unrelated tabs.

Datadog obfuscates certain keywords and patterns in local Agent logs. [Agent Data Security](https://docs.datadoghq.com/data_security/agent/#agent-logs-obfuscation). Manual attachments or organization-specific conventions still require contextual human review.

### 3.1. Design consistent replacements

Replace values with meaningful labels such as `HOST_A`, `HOST_B`, `CUSTOMER_1`, `<REDACTED_API_KEY>`. When the same host spans multiple files, preserve the exact same label so readers can correlate timelines.

Hypothetical example:

```text
Before redaction:
proxy=https://demo-user:demo-password@proxy.internal.example:8443
service=checkout-api node=node-customer-demo-1
request_url=/pay?session=DEMO_SESSION_VALUE

Shareable version:
proxy=https://<PROXY_USER>:<REDACTED>@PROXY_A:8443
service=checkout-api node=NODE_A
request_url=/pay?session=<REDACTED_SESSION>
```

The pre-redaction strings above are synthetic. The shareable version retains scheme, port, query parameter type, and service/node relationship for troubleshooting.

Do not overwrite an entire log line with one blank label. Losing target hostnames, HTTP errors, timestamps, or instance relationships strips away the evidence needed to distinguish hypotheses.

### 3.2. Choose secure storage and clear handling ownership

Use a working directory with team-appropriate access controls, separate from public auto-sync folders or broad shared drives. Record the owner and retention period for support handling.

Keep original internal copies, working drafts, and final shareable archives clearly named and separated. If keeping a mapping table of pseudonyms internally, store it separately; never accidentally include it in the shared bundle and defeat redaction.

## 4. Collect baseline diagnostics per platform

### 4.1. Host Agent on Linux and Windows

Start with read-only version/status/help commands:

```shell
sudo datadog-agent version
sudo datadog-agent status
sudo datadog-agent diagnose --help
sudo datadog-agent flare --help
```

On Windows, example with default install path:

```powershell
& "$env:ProgramFiles\Datadog\Datadog Agent\bin\agent.exe" version
& "$env:ProgramFiles\Datadog\Datadog Agent\bin\agent.exe" status
& "$env:ProgramFiles\Datadog\Datadog Agent\bin\agent.exe" diagnose --help
& "$env:ProgramFiles\Datadog\Datadog Agent\bin\agent.exe" flare --help
```

`status`, `diagnose`, `configcheck`, and `flare` serve distinct purposes; run `--help` to confirm flags for your installed version. [Agent Commands](https://docs.datadoghq.com/agent/configuration/agent-commands/).

Run only commands suited to your platform. Save execution timestamps alongside outputs. For `diagnose`, review which checks it runs and stay within authorized scope; it can perform live network connectivity tests rather than reading static files.

### 4.2. Configurations and checks carry sensitive context

`configcheck` prints loaded and resolved configurations; do not paste the entire dump into a ticket just to prove one check exists. Extract the specific instance/source block and review before sharing.

When manually testing a check, confirm the exact check name from integration docs. Datadog documents `datadog-agent check <CHECK_NAME>` under the appropriate user. [Troubleshoot an Agent Check](https://docs.datadoghq.com/agent/troubleshooting/agent_check_status/).

Running a check may hit live endpoints or run database queries. Run targeted invocations deliberately rather than looping repeatedly just to generate logs.

### 4.3. Collect the right Agent log files

Datadog lists standard log directories as `/var/log/datadog/` on Linux and `C:\ProgramData\Datadog\logs` on Windows, with per-component files like `agent.log`, `trace-agent.log`, and `process-agent.log`. [Agent Log Files](https://docs.datadoghq.com/agent/configuration/agent-log-files/).

Select files matching the symptom and window. For systemd startup failures, inspect the service journal per troubleshooting guidance. [Agent Check and Systemd](https://docs.datadoghq.com/agent/troubleshooting/agent_check_status/#systemd).

Label clearly which logs are Agent logs versus application logs. An Agent flare does not automatically substitute for raw application samples needed to debug parsing or a specific request.

## 5. Escalate collection verbosity only with a clear question

If `status` already pinpoints a wrong site or an unresolvable endpoint, record that error and verify configuration first. Debug logs are warranted when current evidence cannot distinguish competing causes—such as needing to observe retry sequences before a queue stalls.

An escalation plan should cover five items:

1. Exact target component and instance.
2. Hypothesis or event to observe.
3. Start time, stop time, and person monitoring.
4. Free disk space and acceptable runtime impact.
5. Exact method to revert settings.

A few minutes in a test environment often suffices for consistently reproducible errors. Rare intermittent issues need a different plan; never leave debug logging running fleet-wide hoping to catch a stray occurrence.

### 5.1. Distinguish Agent debug from tracer debug

Datadog instructs enabling `DEBUG` for a bounded window and reverting to `INFO`. On Agents supporting runtime overrides, `config set log_level` can apply changes; dedicated `trace-agent` containers may require separate config mechanisms. [Debug Mode](https://docs.datadoghq.com/agent/troubleshooting/debug_mode/).

Illustrative Linux example on a supporting Agent when baseline level is `INFO`:

```shell
sudo datadog-agent config set log_level debug
# Reproduce once per plan and note timestamps.
sudo datadog-agent config set log_level info
```

Check `--help` and verify active behavior before use. If baseline differed from `INFO`, revert to that exact recorded level. If editing config files or deployment specs, remember a runtime command alone does not persist across restarts—and vice versa.

Application tracing library debug logging is an entirely separate source. Follow docs for your exact language, version, and deployment; raising Agent log level does not enable tracer debug logs. [Tracer Debug Logs](https://docs.datadoghq.com/tracing/troubleshooting/tracer_debug_logs/).

For instance, when a tracer cannot reach the Agent, isolate one app instance and its receiving Agent. Record timestamps, enable/disable steps, and output paths on both sides so responders can align events.

### 5.2. Profiles and stream logs are purposeful additions

A CPU profile helps investigate high Agent CPU. A stream-logs capture helps inspect raw incoming logs before processing. Both expand what data enters the bundle, so plan their redaction upfront.

Do not open a binary profile in a text editor and assume no sensitive information remains. Where binary analysis or specialized viewers are needed, engage authorized reviewers and tools before external sharing.

State additions concisely: "Need Agent process CPU profile during reproduction to distinguish a busy loop from check-load growth" instead of "enable every flag so Support has everything."

### 5.3. Revert temporary settings immediately afterward

Once the reproduction window ends, turn off extra debug or streaming using the matching method and verify the system returns to normal state. Never wait until ticket closure to revert log levels.

If debug must stay active longer, set a new deadline and owner. Each extension requires re-checking disk space, log rotation, and data usefulness.

## 6. Generate flares via CLI while keeping a pre-upload review stop

A flare is a point-in-time diagnostic bundle. Document which instance produced it, with which flags, and in what state. Merely having a ZIP filename does not prove every required file was collected cleanly.

### 6.1. Run interactively, check output, and decline immediate upload

Linux example:

```shell
sudo datadog-agent flare <CASE_ID>
```

Windows example with default install path:

```powershell
& "$env:ProgramFiles\Datadog\Datadog Agent\bin\agent.exe" flare <CASE_ID>
```

`<CASE_ID>` is a placeholder to replace with your real case ID if assigned; do not paste angle brackets into the shell. Pick your platform's command and read interactive prompts for your running version. Datadog documents platform commands and manual submission steps in [Agent Flare](https://docs.datadoghq.com/agent/troubleshooting/send_a_flare/).

To enforce review before sharing:

1. Run in an interactive terminal and note the start timestamp.
2. Read any warnings, collection failures, and the exact archive path printed by the CLI.
3. At the upload confirmation prompt, choose **do not send**; never answer `y` prior to review.
4. Confirm the file exists and move it to the team's designated review location.
5. Transmit only the verified final copy through the approved support channel.

The prompt acts as a review stop, yet never rely solely on muscle memory during high-stress incidents. Write "do not upload yet" explicitly into the collection plan and notify the terminal operator.

### 6.2. Do not mistake `--local` for a no-upload flag

In current Agent CLI source code, `--local` forces flare creation through the CLI process, while `--send` auto-confirms upload. The upload branch can still execute after local creation. Declining the upload prompt preserves the archive path for manual handling. `--profile` and `--with-stream-logs` attach those respective artifacts. [Datadog Agent Flare CLI Source](https://raw.githubusercontent.com/DataDog/datadog-agent/main/cmd/agent/subcommands/flare/command.go).

Therefore, **never rely on `--local` as a guarantee data will not be uploaded**. Nor pass `--send` or pipe `y` into scripts when policy requires pre-upload review.

This describes current upstream CLI source behavior; your installed version may differ. Record version, run `flare --help`, and check matching docs before picking flags. If your installed CLI cannot enforce the required pause, stop and coordinate manual diagnostic collection with support.

Calling a command "local" also does not make all its operations offline. Diagnostic connectivity checks and archive uploading are separate concerns.

### 6.3. Keep strict identity between created and reviewed files

Suppose you reviewed `flare-A.zip`, then re-ran `agent flare` and confirmed upload. The second run creates brand-new files; your review of file A does not cover the new upload.

After declining upload to inspect, use manual attachment workflows to submit **the exact reviewed final archive** per Support instructions. If incident state changes and a fresh flare is required, treat it as a separate collection and re-review it completely.

Keep a minimal collection log:

```text
Collection ID: COLLECT-20261130-01
Source: NODE_A / main Agent
Version and deployment method: recorded in case notes
Collection start / end: with timezone
Command and flags (no credentials):
Outcome: success / partial (describe gaps)
Internal path of original archive:
Final archive cleared for sharing:
Reviewer and review timestamp:
Target support case:
```

This is a recommended internal tracking record. Omit personal workstation paths, unrelated system details, or sensitive mapping tables from the external ticket.

### 6.4. Read collection errors before sending

If the CLI warns that parts could not be gathered, record the redacted error type and missing component. Never call a flare complete simply because a ZIP exists and the command exited cleanly.

Cases requiring explicit checks:

| Outcome | What to verify |
| --- | --- |
| Archive creation failed | Permissions, paths, disk space, and prior CLI errors |
| Archive created, incident logs missing | Exact component selected, log retention window, and rotation timing |
| Failed to query running process data | Process state and constraints of available packages |
| File built, upload failed | Preserve file, error text, and Support-approved handoff channel |
| Transferred file corrupted | Verify transfer mechanism, size, and checksum before re-collecting |

Never loosen filesystem or network permissions system-wide because one collection step failed. Pinpoint the exact denied operation and resource, then choose a safe collection path.

## 7. Containers, Kubernetes, and remote collection require exact targeting

### 7.1. Specify namespace, pod, and container

An Agent pod can hold multiple containers. Running successfully inside the default container may miss the failing component. Check deployment manifests and target the exact container name.

Example for main Agent container:

```shell
kubectl exec -n <DD_NAMESPACE> -it <AGENT_POD> -c <AGENT_CONTAINER> -- agent flare <CASE_ID>
```

Example for Cluster Agent:

```shell
kubectl exec -n <DD_NAMESPACE> -it <CLUSTER_AGENT_POD> -- datadog-cluster-agent flare <CASE_ID>
```

Replace placeholders with verified names. If the Cluster Agent pod contains multiple containers, add `-c <CONTAINER>`. Confirm your Kubernetes context first, and still decline upload until reviewed.

Datadog documents dedicated container workflows: e.g., process/trace containers may use `--local`, while `system-probe` is collected via container logs rather than flare. [Flares for Dedicated Containers and Cluster Agent](https://docs.datadoghq.com/agent/troubleshooting/send_a_flare/#dedicated-containers).

Do not blindly run both examples just because they sit side by side. Cluster Agent failures are not explained by Node Agent flares; single-node receiver errors do not call for cluster-wide flares.

### 7.2. Copy the exact archive created by the CLI

Once upload is declined and the printed path is known, copy the file for review. The command below shows syntax only and does not claim any path exists:

```shell
kubectl cp -n <DD_NAMESPACE> -c <AGENT_CONTAINER> <AGENT_POD>:/actual/path/flare.zip <LOCAL_ARCHIVE_PATH>
```

Use the exact path printed by your run, re-specify the right container, and verify the copied file opens intact. Never copy an outdated filename from an old guide assuming it matches your new flare.

If copy fails, record tool/permission errors and arrange a supported extraction path. Repeatedly running flare to try different filenames only litters un-managed archives without fixing file transfer.

### 7.3. Fleet Automation is a remote upload workflow

Remote flares rely on Fleet Automation and Remote Configuration; the `Agent Flare Collection` permission governs remote flare triggers. [Setup Remote Configuration](https://docs.datadoghq.com/agent/guide/setup_remote_config/), [Fleet Automation Access Control](https://docs.datadoghq.com/agent/fleet_automation/access_control/).

Seeing a host listed does not prove all remote-collection prerequisites are met. Verify feature flags, site, versions, and RBAC against environment docs.

Remote submission does not automatically provide the same pre-upload local review pause as interactive CLI runs. If policy mandates file-by-file inspection before sharing, use manual generation and handoff rather than triggering remote upload.

In site-restricted support setups, follow matching Datadog instructions; never change sites just to make an upload button work. Investigators must track which path ran, who triggered it, and which case received the data.

## 8. Review archives in two passes: structure and content

Pass one checks that the bundle came from the right source and contains data answering your question. Pass two checks whether contents are safe to share. Scanning only for secrets without verifying source risks sending a spotless archive from the wrong pod or from after the outage ended.

### 8.1. Inspect structure before deep reading

Work inside your isolated review directory, keep the untouched original per policy, and unpack a working copy. Check file inventory, component names, log timestamps, collection warnings, and any manually added attachments.

Windows example with hypothetical file and directory:

```powershell
Expand-Archive -LiteralPath 'C:\SupportReview\agent-flare.zip' -DestinationPath 'C:\SupportReview\inspect-01'
```

`Expand-Archive` extracts ZIP archives via `LiteralPath` and `DestinationPath`. Use a fresh target directory per inspection; omit `-Force` here to avoid overwriting a prior review. [Microsoft Expand-Archive](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.archive/expand-archive).

Never execute scripts or binaries found inside an archive "to inspect them." Configs and logs are data to read, not code to run. If a file is corrupted or unreadable, document the limitation explicitly instead of skipping silently.

Structural checklist:

- Does the archive match the right Agent and collection timestamp?
- Do log timestamps cover the incident window with clear timezones?
- Does the target component have real logs rather than empty files or errors?
- Were any manual files placed outside standard flare structure?
- Did unrelated source files sneak into the working folder or final bundle?

### 8.2. Search for sensitive markers without printing secrets to shared terminals

Text search helps pinpoint files to inspect, yet cannot autonomously certify an archive safe to share. The pattern below is merely an aid when `rg` is available:

```powershell
rg --files-with-matches --hidden '(?i)(api[_-]?key|password|token|authorization|client[_-]?secret|private[ _-]?key)' 'C:\SupportReview\inspect-01'
```

Printing only matching filenames lets reviewers open files safely without echoing live credential strings into screen shares or terminal histories. Filenames themselves can expose internal info, so handle output carefully.

A match does not automatically mean a leak: the file may already show a scrubbed placeholder. Zero matches also does not prove the entire archive is clean: sensitive data may sit under other field names, binaries, differing encodings, or skipped files.

Beyond keywords, inspect contextually across categories:

| Location | What to inspect |
| --- | --- |
| URLs and headers | Credentials, authorization headers, dynamic query parameters |
| Log messages | Payloads, emails, customer IDs, error bodies holding requests |
| Environment/config | Resolved secret values, connection strings, internal paths |
| Infrastructure metadata | Hostnames, IPs, account/project/cluster identifiers |
| Manual attachments | Screenshots, CLI outputs, app logs, captures |
| Profiles and dumps | Data classification, viewer tools, and approved reviewers |

Inspect sections already touched by automated scrubbing too. One properly masked field does not guarantee every representation of that data elsewhere was caught.

### 8.3. Preserve diagnostic value while redacting

Mark every redaction affecting how evidence reads. Note consistent host replacements; note removed payloads; note truncated log windows and reasons. Recipients must know what came from live logs versus what reviewers redacted.

Hypothetical error line example:

```text
2026-11-30T03:14:27Z component=logs-agent host=NODE_A
endpoint=PROXY_A:8443 error="connect timeout" attempt=3
customer=<REDACTED_CUSTOMER> query=<REMOVED_QUERY_VALUES>
```

This line retains timestamp, component, host/destination relationship, and error type. For timeout analysis, those details matter far more than real customer IDs.

If the question involves DNS or certificate hostnames, replacing the entire destination with an opaque label can erase vital evidence. Note that limitation and agree on minimal required fields; never claim all diagnostic fidelity survived if key hostnames were stripped.

Never edit binary profiles by replacing strings randomly and re-zipping. If no safe redaction exists, exclude that file and document the missing evidence, or arrange an approved restricted sharing channel.

### 8.4. Re-inspect the exact final archive

After editing the working copy and re-archiving, extract that final ZIP into another fresh folder. Inspect what is actually packaged inside rather than trusting the staging folder. Accidental inclusion of an original copy or stale file happens easily during zipping.

Never store the unredacted original inside the folder being compressed. Keep paths and filenames unmistakable so attachment never relies on guessing "latest."

You can record the SHA-256 hash of the final bundle:

```powershell
Get-FileHash -LiteralPath 'C:\SupportReview\flare-reviewed-01.zip' -Algorithm SHA256
```

Microsoft documents `Get-FileHash` as computing file hashes from contents. Hashes verify that the transmitted file matches the reviewed file; they do not verify that contents were properly redacted. [Microsoft Get-FileHash](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/get-filehash).

If anything edits the archive after hashing, re-review the change and recompute the hash. Never cite the original file's hash to describe a redacted copy; two files with different contents are distinct artifacts.

## 9. Hand off so recipients can investigate immediately

A reviewed bundle should travel with a concise incident summary, open questions, and evidence limits. Do not force recipients to reverse-engineer your goal from thousands of log lines or guess screenshot timezones.

### 9.1. Case handoff template

```text
Symptom:
Logs for service checkout-api on NODE_A do not appear in the recorded window.
Metrics from the same node continue updating.

Timeline:
Outage window: 2026-11-30 03:10–03:25 UTC.
Diagnostics/flare collected: 03:18–03:21 UTC while issue was reproducing.

Source and versions:
Main Agent on NODE_A; record version, OS/platform, and deployment method.
Site and environment: record confirmed values.

Recent changes:
Proxy change occurred at 03:05 UTC; not yet confirmed as root cause.

Evidence attached:
Reviewed flare, required status excerpts, and one timezone-tagged log excerpt.
Host/proxy replaced with consistent labels.
App payloads and internal mapping tables omitted.

Checks already run:
Status logs retries; timeout errors occur inside the outage window.
Describe actual diagnostic output without inferring beyond it.

Support question:
Need help distinguishing proxy config from logs-intake connectivity.

Limitations:
No diagnostics from other nodes.
Insufficient evidence to blame backend or conclude permanent data loss.
```

This scenario is hypothetical to illustrate handoff structure. In practice, populate only actual observations; never leave a "checked" line just because it sits in a template.

### 9.2. Deliver to the right destination and confirm receipt

Verify case ID, organization/site, recipient, and upload method per Support workflow. A local file path or chat room name does not confirm the right recipient has access or received it.

Before sending, confirm the selected file is the final reviewed copy. After sending, record timestamp, artifact filename, and delivery confirmation. A CLI or upload progress bar finishing does not prove Support can open and inspect the archive.

If upload fails, keep the exact reviewed archive and error text. When switching channels, transmit that exact reviewed file rather than grabbing an unverified temp file.

### 9.3. Frame conclusions strictly by evidence level

A flare showing timeouts does not prove Datadog intake is down. A clean diagnostic after restarting does not disprove prior errors. Separate observations, inferences, and open unknowns.

Example:

| Statement type | Phrasing |
| --- | --- |
| Observation | Logs Agent recorded timeout to designated target at 03:14 UTC |
| Hypothesis | Preceding proxy change may be related |
| Unknown | No test yet distinguishing firewall, proxy, and DNS at failure time |
| Next step | Run scoped test from the exact source if the error recurs |

This phrasing lets investigation continue seamlessly across on-call handoffs.

## 10. Scenarios that commonly degrade evidence quality

### 10.1. Debug enabled, yet required logs rolled over

The team enabled broad debug logging and waited too long to collect. The final archive holds plenty of recent lines while missing the original outage. This is a timing and disk-budget planning flaw; generating another flare cannot recover rotated-away logs.

Set tight capture windows, watch log growth, and copy critical evidence out while it exists. Note lost intervals clearly rather than pasting a later synthetic reproduction as if it were the original incident.

### 10.2. Flare taken from the wrong container in a pod

The app lacks traces, yet the flare came only from the main Agent while a dedicated Trace Agent ran in a sibling container. Recipients see zero receiver logs and cannot separate tracer issues from Agent issues.

Trace the delivery path from app instance to its exact receiver container, then collect from that component per deployment structure. Expand to Node/Cluster Agents only when questions reach those layers.

### 10.3. Thoroughly reviewed flare paired with unreviewed raw app log

The flare passed careful redaction, yet the sender attached an extra raw app log to illustrate an error. That raw log held unredacted request URLs and customer IDs.

Put every single attachment through the exact same review pipeline. A clean flare grants no exemption to files added alongside it. Treat any follow-up attachment as a fresh handoff requiring full review.

### 10.4. Over-redaction prevents distinguishing two hypotheses

Proxy, target hostname, and certificate CN were all replaced with identical `REDACTED` strings. Support can no longer tell whether two log lines refer to the same endpoint or two different ones.

Use consistent relational placeholders and preserve ports, error messages, and timestamps per investigation goal. If sensitive constraints force stripping a key field, document that limit so responders know what follow-up question to ask.

### 10.5. Archive modified after internal approval

Person A reviewed version A; person B added a profile afterward and saved over the same filename. Ticket records say "reviewed," yet no longer describe the file transmitted.

Version new artifacts distinctly and re-review additions plus the final re-packed archive. Match contents via filenames, timestamps, and hashes rather than trusting matching filenames.

## 11. Lab exercise: gather sufficient evidence with clear sharing boundaries

Practice inside a test environment using an Agent and synthetic data. If lacking a live environment, practice planning and reviewing a synthetic training bundle; never grab a production archive purely out of convenience.

### 11.1. Prompt

Service `checkout-demo` remains up, yet one log source on `NODE_A` shows delayed delivery after a proxy change. Metrics continue updating. You need to hand off evidence to another responder without leaking credentials, user IDs, or real payloads in the shared package.

Deliverables include a collection log, a reviewed evidence bundle, and a concise case summary. You do not need to upload anything externally to finish the exercise.

### 11.2. Step-by-step execution

1. Write the symptom, outage window, timezone, source, and open hypotheses.
2. Record version, collect `status`, and read `diagnose`/`flare` help on the chosen Agent.
3. List what data could enter the archive; design placeholders preserving host–proxy relationships.
4. Collect extra diagnostics or debug only if current `status` leaves questions unanswered.
5. If enabling debug, log baseline level, capture window, and revert steps; revert immediately when done.
6. Run flare via a path preserving a pre-upload pause; never auto-confirm upload.
7. Inspect archive structure, logs, config, metadata, and every attachment.
8. Build the redacted share copy, unpack the final archive elsewhere, and verify every edit.
9. Record SHA-256 hash if used for handoff tracking; draft the case note stating observations and limits.
10. Re-check Agent status and temporary debug settings post-exercise.

You do not need to break an entire cluster to practice. One controlled test with synthetic data on one representative instance teaches collection, review, and handoff cleanly.

### 11.3. Completion criteria

| Criterion | Evidence to present |
| --- | --- |
| Right scope | Identifies source, component, timestamps, and investigation goal |
| Right tools | Explains why status, diagnose, logs, or flare were selected |
| Pre-share review | Lists inspected data types and scrubbing/search limitations |
| Preserved value | Retains timeline, error class, and required source/target links |
| Verified final file | Unpacked final archive; name/version/hash match records |
| Restored operations | Debug and temp settings confirmed reverted |
| Clear handoff | Recipient knows observations, unknowns, and needed next steps |

If you cannot yet explain how `--local` differs from upload decisions, or cannot tell which exact file was reviewed, revisit the workflow steps before running any live transmission.

## 12. Conclude collection and manage leftover artifacts

After handoff, confirm temporary overrides do not continue emitting unplanned data. Verify log levels, tracer settings, stream/capture sessions, and modified deployment specs. Record those checks in the incident log so the next shift never has to guess.

Manage originals, working folders, final bundles, and copies per team retention policy. Identify which files remain needed for active cases and which can be purged; never let temporary folders turn into unowned diagnostic dumps. Clean up strictly by verified paths rather than broad wildcard deletes across multiple captures.

If review ever discovers a real credential already left internal boundaries, halt further distribution of that bundle and alert responsible owners per your organization's security incident process. Scrubbing a string in the next upload does not retract previously shared copies.

A complete collection lets recipients connect your exact question to exact evidence while understanding its bounds. The value of a flare rests on relevant data, accurate timing, exact source targeting, and a verified handoff.