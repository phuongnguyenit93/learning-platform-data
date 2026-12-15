# PowerShell transcription

## 1. Objectives and Windows PAM context

In Windows PAM, granting time-bound administrative privileges only answers **who is allowed to do what**. Once a session ends, the organization also needs to determine which actions the operator ran, what output appeared, and where the evidence is protected. PowerShell transcription adds a text record to serve that need.

For example, an engineer is granted PAM access to `APP-WIN-12` for 20 minutes to inspect a service. The ticket states "diagnose service status," yet logon and logoff timestamps alone are not enough to evaluate the work performed. A transcript can provide command and output context, which is then linked to the PAM session, individual identity, and target machine logs.

After this lesson, you should be able to:

- Explain what kind of evidence transcripts provide and which gaps still remain.
- Distinguish proactive cmdlet-based recording from policy-based transcription configuration.
- Design storage location, access permissions, collection, and integrity checking for transcripts.
- Tie records to administrative accounts, PAM sessions, tickets, and JIT/JEA scope.
- Test scenarios involving missing output, connection loss, inability to write files, and sensitive data exposure.

This lesson covers recording PowerShell activity in Windows administration. Practice examples only read system information; they do not alter services, accounts, or security policies on the learning machine.

## 2. What is a transcript?

`Start-Transcript` creates a text record for part or all of a PowerShell session. Interactive commands entered and output rendered by the host are the key contents of the record. `Stop-Transcript` ends recording that was started. `-IncludeInvocationHeader` adds command-invocation timestamps; `-NoClobber` avoids overwriting an existing file. These capabilities are described in [Microsoft's Start-Transcript documentation](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.host/start-transcript?view=powershell-7.5).

Think of a transcript as a text log of the monitored PowerShell execution path. It is useful for reviewing session flow, yet it is not a screen video, a full process memory dump, or a recorder of every action on Windows.

A record typically has a session header, work body, and footer. The sample below only illustrates field meanings, not a fixed format across all versions and hosts:

```text
PowerShell transcript start
Start time: <start timestamp>
Username: <session identity>
RunAs User: <execution identity if applicable>
Machine: <machine running PowerShell>
Host Application: <host and launch arguments>
Process ID: <PID for process lifetime>
PSVersion: <engine version>
...
PAM_META {"pamSessionId":"PAM-LAB-0042","ticketId":"CHG-LAB-0027"}
...
PowerShell transcript end
End time: <end timestamp>
```

Do not write production parsers assuming every record contains these exact lines verbatim. Format must be tested across actual engines, hosts, locales, and session types. A transcript can also be interrupted before writing a footer.

### 2.1. Conclusions you can and cannot draw

If a transcript shows `Status = Running`, you have evidence that the session recorded such output at that time. You do not yet have independent proof that the service continued running after the session or that the operator did not act through another channel.

If a transcript lacks a configuration-change command, you likewise cannot conclude the command did not occur. You must check logging coverage, other engines, remoting, native tools, and collection status.

In PAM, investigative conclusions must rely on **multiple evidence sources matched to the action to be proven**, not solely on the presence of a text file.

## 3. Role of transcription in the evidence system

These sources answer different questions:

| Data source | Questions usually supported | Additional checks needed |
| --- | --- | --- |
| PowerShell Transcript | What sequence and text output did the session record? | Host coverage, missing output, file integrity |
| Script Block Logging | Which script content did the engine process? | Policy, engine, event destination, and sensitive data |
| Module Logging | What was the pipeline activity of selected modules? | Module list and actual detail level |
| PAM logs | Who requested, who approved, what privilege, and for how long? | Mapping from individual identity to execution account |
| Windows or target app logs | Did the action produce corresponding changes or events? | Object audit policy and collection delay |
| PAM session recording | How was operator interaction over the access path recorded? | Out-of-session channels, searchability, viewing permissions |

The transcript "invocation header" name is not synonymous with enabling Script Block Invocation Logging. Those are two separate mechanisms; baselines must clearly state which component is configured.

A reference architecture for a system with a jump host and target machine:

```mermaid
flowchart LR
    U[Individual identity] --> P[PAM: approval and JIT grant]
    P --> J[Jump host or access session]
    J --> W[PowerShell on target Windows machine]
    W --> T[Transcript at execution point]
    W --> E[Engine and OS logs]
    T --> C[Collector service]
    C --> A[Protected evidence store]
    P --> I[Correlation index]
    E --> I
    A --> I
    I --> R[Audit and investigation]
```

The diagram is a design proposal and does not imply PowerShell automatically connects these components. Collection, delivery verification, and identity correlation must be implemented separately.

## 4. Three ways to operationalize transcription

### 4.1. Starting proactively inside a session or script

The operator or script calls `Start-Transcript`, performs the work, and calls `Stop-Transcript`. This fits learning the mechanism and adding diagnostics to a specific workflow.

However, voluntary invocation is insufficient as the sole baseline for privileged accounts. Users can forget to start it, choose the wrong save location, or open a different session. Profile files also help only in launch paths that actually load that profile; they do not prove every session was recorded.

### 4.2. Enabling via centralized administrative policy

The **Turn on PowerShell Transcription** policy provides a mechanism to configure transcription for sessions within policy scope. For PowerShell 7, Microsoft provides separate Administrative Templates under `PowerShell Core`, with an option to use corresponding Windows PowerShell policy values. Therefore, check the actual engine rather than assuming one GPO covers both `powershell.exe` and `pwsh.exe`. Refer to [Group Policy settings for PowerShell](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_group_policy_settings?view=powershell-7.5).

A deployment workflow should include:

1. Inventory Windows PowerShell 5.1, PowerShell 7, and engine-embedding hosts in use.
2. Identify administrative machines, target machines, accounts, and endpoints requiring recording.
3. Configure transcription policy, invocation headers if needed, and output directory.
4. Pilot on a group representative of the different session types.
5. Open a new session after policy takes effect, then generate harmless test activity.
6. Verify files are generated and copies reach the central store.
7. Expand only with evidence of coverage and logging-failure alerts.

On Windows PowerShell, Group Policy UI typically places related settings under `Administrative Templates > Windows Components > Windows PowerShell`. For PowerShell 7, inspect templates and options for the installed build. Do not use a GPO screenshot from one machine as proof that every machine received the right configuration.

### 4.3. Recording transcripts at a JEA endpoint

JEA can configure a transcript directory in the session configuration using `TranscriptDirectory`. Microsoft documentation explains that JEA transcripts help link the connecting user to the run-as identity and executed commands; this is especially useful when multiple people share one execution identity. See [JEA session configurations](https://learn.microsoft.com/en-us/powershell/scripting/security/remoting/jea/session-configurations?view=powershell-7.5).

Illustrative configuration snippet:

```powershell
@{
    SessionType = 'RestrictedRemoteServer'
    TranscriptDirectory = 'C:\ProgramData\PAM\JEA-Transcripts'
    # Roles, run-as identities, and access rights are designed separately.
}
```

This snippet is not a complete JEA endpoint. Before registering the endpoint, design role capabilities, execution identity, access permissions, and directory ACLs. Enabling transcripts does not turn a broad-privilege endpoint into a least-privilege endpoint.

## 5. Safely practicing recording a session

### 5.1. Practice prerequisites

Run inside a PowerShell session dedicated to the lab, using a regular account if it has enough read permissions. If the session is already managed by automatic transcription, use a lab session or administrator-specified procedure; do not attempt to disable organizational recording mechanisms.

Directories under `$env:TEMP` are only for the exercise. They do not represent a production evidence store because users can edit or delete data there.

### 5.2. Read-only script template

The script creates a unique filename per run, writes mock metadata, reads engine version, current process, and the Windows Event Log service. Ticket and session variables are lab IDs only, not PAM-authenticated data.

```powershell
$pamLabRoot = Join-Path -Path $env:TEMP -ChildPath 'PamTranscriptLab'
New-Item -Path $pamLabRoot -ItemType Directory -Force -ErrorAction Stop |
    Out-Null

$pamRunId = [guid]::NewGuid().ToString('N')
$pamFileName = 'transcript-{0}-{1}.txt' -f $env:COMPUTERNAME, $pamRunId
$pamTranscriptPath = Join-Path -Path $pamLabRoot -ChildPath $pamFileName
$pamTranscriptStarted = $false

try {
    Start-Transcript -Path $pamTranscriptPath -NoClobber `
        -IncludeInvocationHeader -ErrorAction Stop | Out-Null
    $pamTranscriptStarted = $true

    $pamMetadata = [ordered]@{
        pamSessionId = 'PAM-LAB-0042'
        ticketId = 'CHG-LAB-0027'
        runId = $pamRunId
        startedAtUtc = [DateTimeOffset]::UtcNow.ToString('o')
        actor = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
        computer = $env:COMPUTERNAME
        processId = $PID
        purpose = 'Read-only validation of PowerShell transcription'
    }

    Write-Host ('PAM_META ' + ($pamMetadata | ConvertTo-Json -Compress))

    & {
        $PSVersionTable | Format-List
        Get-Process -Id $PID -ErrorAction Stop |
            Select-Object Id, ProcessName, StartTime
        Get-Service -Name 'EventLog' -ErrorAction Stop |
            Select-Object Name, Status, DisplayName
    } | Out-Default

    Write-Host 'PAM_LAB_RESULT=READ_ONLY_CHECK_COMPLETED'
}
finally {
    if ($pamTranscriptStarted) {
        Stop-Transcript -ErrorAction Stop | Out-Null
    }
}

Get-Item -LiteralPath $pamTranscriptPath |
    Select-Object FullName, Length, LastWriteTimeUtc
Get-FileHash -LiteralPath $pamTranscriptPath -Algorithm SHA256
```

Design points to understand:

- A GUID per run reduces filename collision risk across concurrent sessions.
- `-ErrorAction Stop` turns transcript initialization failure into a terminating error for the lab block before work executes.
- The flag variable requests stopping the transcript only after the script's start call succeeded.
- `finally` helps close the file on normal exit or handleable errors; it is not guaranteed to run on forced process termination or power loss.
- `Out-Default` forces the work block's output stream through host formatting before stopping the transcript. This handles the output path in the example, not a guarantee of capturing every byte of every application.
- The hash is computed after the transcript is closed. A hash computed while a file is still being written does not represent final contents.

This sample serves text observation by sending results to the host. If a production script must also return objects to a caller, design the structured output stream and the evidence stream separately; do not replace all output with `Out-Default` and break the script's interface.

### 5.3. Reading back and verifying

In the same lab session, after the script finishes:

```powershell
Get-Content -LiteralPath $pamTranscriptPath
Select-String -LiteralPath $pamTranscriptPath `
    -Pattern 'PAM_META', 'PAM_LAB_RESULT', 'EventLog'
```

Verify that `runId` matches, metadata appears, work output is in the file, and the file has an appropriate footer. If the script errored before completion, do not require the success marker; classify the run as failed or insufficient evidence.

Finding a string only proves that string resides in the file. It does not prove the entire job succeeded, all commands were recorded, or the contents were never modified.

## 6. Why can output be missing?

PowerShell processes objects in the pipeline before converting them into display content. A script can emit objects yet end transcription before the formatter actually writes them to the host. Microsoft describes this scenario and calling `Out-Default` before stopping recording in [Limitations of PowerShell transcripts](https://learn.microsoft.com/en-us/powershell/scripting/learn/deep-dives/output-missing-from-transcript).

An example prone to false expectations:

```powershell
# Illustrates display ordering issue only, not an operational template.
Start-Transcript -Path $pamTranscriptPath -NoClobber
Get-Process -Id $PID | Select-Object Id, ProcessName
Stop-Transcript
```

In some execution paths, learners see objects on screen after the script finishes and assume the transcript contains them too. Open the file to inspect rather than inferring from what just appeared on the console.

Other gaps to include in the test plan:

| Scenario | Why it matters | Verification approach |
| --- | --- | --- |
| Output redirected straight to file | Content bypasses observed display stream | Inspect separate artifacts and application logs |
| Child processes or separate windows | May not belong to the recorded host | Inspect new sessions and process telemetry |
| Background jobs or async tasks | Results may arrive only after transcript closes | Receive output inside recording window or log separately |
| Remoting | Client and server have different identities, hosts, and log scopes | Test each endpoint and collect on execution side |
| Engine-embedding host | Display behavior and recording support need confirmation | Test the exact deployed application |
| Very large outputs, errors, Unicode | Hard to parse or truncated by downstream components | Compare end-to-end samples and collector limits |
| Abrupt process termination | File may lack footer or remain uncollected | Flag incomplete records and correlate other sources |

From these scenarios comes an operational requirement: coverage policy must be based on testing actual usage paths, not solely on product names or an "Enabled" status.

## 7. Storage design for privileged environments

### 7.1. Write directly to a share or buffer locally?

Both common options carry trade-offs:

| Criterion | Write directly to central share | Write locally then collect |
| --- | --- | --- |
| Network dependency at log creation | Higher | Can continue during temporary collector outage if disk space remains |
| Time before off-host copy exists | Can be short | Depends on collection interval and reliability |
| Write-identity requirements | Needs appropriate authentication to share | Needs collector account and permissions at both ends |
| Risk on privileged machine | Still need to assess account and write process | Local copy can be tampered with before transfer |
| Scenarios to test | Share loss, auth error, wrong ACL | Disk full, collector stopped, open files, queue growth |

There is no single default right choice for all administrative tiers. One system may write locally to reduce network dependency and push promptly to a store managed under a separate identity. Another system has a stable management network path and requires direct delivery.

With remoting, do not assume a remote session identity is permitted to access a second share. Verify the authentication path and permissions for each hop; do not enable broad delegation just to make transcripts write.

### 7.2. Separating permissions by responsibility

Proposed permission separation must be tested on actual ACLs, including inheritance and file ownership:

| Role | Permissions serving work | Permissions to restrict |
| --- | --- | --- |
| Transcript producer | Create and write session records per design | View, modify, or delete other sessions' records |
| Collector | Read sources to collect and transfer to staging | Administer all accounts or change PAM policies |
| Ingestion component | Receive, validate, index, and create trusted metadata | Silently modify accepted originals |
| Investigation team | Read records related to assigned cases | Unlimited access to all transcripts or altering retention |
| Store administrator | Manage storage infrastructure per assignment | Edit evidence while self-approving without trace |

A "write-only" share does not materialize just by naming a folder `DropBox`. Share permissions, NTFS permissions, parent-folder delete rights, `CREATOR OWNER`, change-DACL rights, and ownership rights can produce unexpected results. Test using the actual operational account: create a file, open someone else's file, modify an old file, rename, and delete.

Someone with high administrative privileges on the source machine can still affect local logging mechanisms. Therefore, moving evidence off-machine and protecting the store's management plane have independent value, even when source folder ACLs are configured.

### 7.3. Hashes and delivery evidence

A suggested workflow for the collector:

1. Distinguish files currently being written from closed files using a tested mechanism; do not treat "a few seconds without size change" as absolute proof.
2. Collect interrupted records as well, marking them with an incomplete status.
3. Transfer files over a protected channel and record sender identity.
4. Compute hash on the receiving side after full receipt; record size and ingest timestamp in UTC.
5. Store the original and delivery metadata in a repository with controlled access, retention, and operation history.
6. Purge local buffers per policy only after confirming successful ingestion.

SHA-256 helps detect differences between two copies when compared against a trustworthy reference value. If an attacker who alters the file can also alter the file holding the hash, the comparison no longer provides independent assurance. Likewise, hashing data already altered before ingestion cannot reconstruct the original truth.

If digital signatures are used, define who signs, where signing keys reside, and when signing occurs. An ingestion service signature attests to the content that service received; it does not by itself prove all source actions were completely recorded.

## 8. Do not turn transcripts into a secret store

PAM often handles high-privilege accounts, so transcripts can themselves become highly sensitive data. Command lines, parameters, and output can contain credentials, tokens, connection strings, customer data, or internal configuration details.

Practical design rules:

- Do not paste passwords or bearer tokens directly onto the command line for "convenience."
- Do not print entire credential objects, configs, or API responses just to inspect one field.
- Avoid dumping variables or environments unnecessarily.
- In workflows fetching secrets from a vault, log only reference IDs and needed operation outcomes; do not print secret values.
- Grant transcript search and download rights per case or machine scope rather than giving the entire operations group read access to everything.
- Review copies sent to search systems, alert emails, and external support tools.

`SecureString`, credential objects, or storage encryption do not guarantee secrets will not appear at another step. If a script converts a secret to plaintext or a target program prints secrets to output, the record can capture that value. Do not assume transcription automatically detects and masks sensitive data.

If a secret is discovered in a transcript, response procedures should include: restricting access to the affected record, identifying where data was copied, revoking or rotating the exposed credential, and preserving evidence per incident handling rules. If a redacted copy is needed for sharing, produce a tracked derivative; do not silently edit the original and compromise chain-of-custody integrity.

## 9. Linking transcripts to identities and PAM sessions

### 9.1. Using multiple correlation keys

A machine name or shared administrative account is insufficient to distinguish all sessions. PIDs can also be reused over time. Index fields such as:

| Field | Preferred source | Role |
| --- | --- | --- |
| `pamSessionId` | PAM or managed access gateway | Links access request to evidence |
| `requesterId` | Identity/PAM system | Identifies accountable person |
| `effectiveAccount` | Target machine and auth logs | Account actually used to execute |
| `targetHost` | Target machine and asset inventory | Identifies exact administered object |
| `startedAtUtc`, `endedAtUtc` | Time-synchronized sources | Reconciles activity window |
| `engineVersion`, `hostProcessId` | Target session and telemetry | Distinguishes execution path |
| `ticketId` | Change management system | Evaluates approved purpose and scope |
| `ingestId`, `sha256` | Evidence store | Traces back to ingested copy |

User-printed metadata in the console is self-asserted data. Lab examples like `PAM_META` must not be used alone to prove a valid ticket. In production, reconcile or enrich metadata via protected PAM gateways, collectors, or ingestion systems.

### 9.2. Checking JIT windows and action scope

Suppose JIT privilege is valid from 09:00 to 09:20 UTC. A transcript starts at 09:03 and shows an operation at 09:24. That is a signal to investigate, yet conclusions cannot rely on timestamps alone: verify clocks, how PAM revokes open sessions, and effective permissions at the moment of the action.

Conversely, a transcript ending at 09:18 does not prove privileges were revoked then. Privilege revocation is a separate action requiring evidence from PAM and the target system.

With JEA using a run-as identity, retain the link from the connecting user to the endpoint session. Searching solely by the run-as account name can merge multiple people into one result set, distorting accountability.

## 10. Monitoring health of the logging pipeline

A transcript file existing is insufficient to prove the pipeline is always healthy. Monitor three states separately:

```text
Recording requested
    -> Created and writing at source
        -> Ingested and verified at store
```

Each state transition must have a corresponding trace or verification check. For example, if PAM knows 50 in-scope PowerShell sessions occurred yet the store received only 42 records, the system must explain the remaining 8: sessions that ran no commands, still-open records, uncovered execution paths, or genuine errors.

Suggested metrics:

- Percentage of in-scope sessions with ingested evidence, broken down by engine and endpoint group.
- Latency from file close to successful ingest, including sessions that never arrive.
- Buffer volume, queued file count, and age of oldest queued file.
- Counts of write errors, permission errors, share auth errors, and collector errors.
- Percentage of interrupted transcripts or ones failing header/footer parsing.
- Unusual changes in logged session volume relative to administrative activity levels.

Do not set a minimum byte threshold to automatically declare a record complete. Very short sessions can be valid, while very large files can still miss critical parts. Likewise, keyword alerts inside transcripts are only signals; tie them to identity, approved scope, and target-machine results.

### 10.1. Capacity estimation

Start with the formulas:

```text
daily volume ≈ sessions/day × average transcript size
retained volume ≈ daily volume × retention days × safety factor
```

For example, assuming 1,000 sessions per day averaging 200 KiB each, raw text alone is roughly 195 MiB per day. Retaining 90 days equals roughly 17.2 GiB before indexes, replicas, and overhead. This is only an illustrative calculation; tasks printing large lists can heavily skew the size distribution.

Measure pilot data by workload group rather than relying only on averages. Retention duration must be driven by organizational policy and investigative needs; the lesson does not prescribe a fixed number of days as a legal mandate.

## 11. Verification matrix before expansion

Acceptable coverage must tie to actual test outcomes per usage path:

| Test case | Harmless action | Expectation to prove |
| --- | --- | --- |
| Interactive Windows PowerShell | Print a distinct marker and read time | Record exists with right machine, identity, and marker |
| Interactive PowerShell 7 | Repeat on `pwsh.exe` if deployed | Corresponding policy actually takes effect |
| Non-interactive script | Read PID and process name | Required output written before session closes |
| WinRM/remoting | Read machine name on test endpoint | Evidence on execution side and client/server linkage |
| JEA | Invoke a role-allowed command | Data links connecting user to action |
| Loss of store connectivity | Create a controlled lab session | Error reporting, queueing, and recovery work as designed |
| Unwritable directory | Use permission-restricted test folder | Error detected; evidence not falsely reported complete |
| Abrupt process termination | End lab session per test scenario | Record classified incomplete, not discarded |
| Unicode and object output | Print Vietnamese strings, objects, and long output | Readable content; key parts not lost |
| Store authorization | Test using accounts with different roles | Writers cannot arbitrarily read/edit others' evidence |

Failure testing is performed only in authorized test environments within scope. Do not fill disks or cut network links on production systems to test transcription.

Organizations must decide upfront how to behave when evidence cannot be written: block normal admin sessions, permit limited diagnostics, or trigger emergency procedures. That is a PAM workflow and operational decision; enabling transcription does not automatically create an end-to-end fail-closed mechanism.

## 12. Real-world scenario: transcript exists but change evidence is missing

An operations team troubleshoots an application issue using PowerShell from a jump host. A ticket was approved to inspect a service on `APP-WIN-12`. After the session, auditors see the jump host transcript contains remoting calls but lacks detailed output on the target machine.

Do not immediately conclude the operator deleted logs. At least five hypotheses must be tested:

1. Only the jump host was configured to record; the target endpoint was not yet in deployment scope.
2. Results were returned as objects and displayed after proactive recording had already stopped.
3. The collector had not transferred the target file due to missing service account rights or a stuck queue.
4. Work ran under a different engine than the one that received the policy.
5. The record was interrupted before completion while ingestion accepts only files with footers.

The response is to preserve existing artifacts, collect PAM and target-machine logs, identify the engine/endpoint, and inspect the collection path. Once root cause is found, re-run a read-only test in an appropriate environment to confirm coverage is restored. Do not edit old transcripts to make records look complete.

For instance, suppose investigation shows policy was applied only on the jump host and the collector skipped incomplete files. Remediation must address both: extend the baseline to appropriate endpoints and update ingestion to accept interrupted records with clear status. Simply increasing retention duration will not fix either gap.

## 13. Common errors and fixes

| Error | Consequence | Appropriate fix |
| --- | --- | --- |
| Adding `Start-Transcript` only to profiles | Some launch paths remain uncovered | Use centrally managed baseline and test actual hosts |
| Assuming text files are tamper-proof | Evidence can be altered undetected | Offload to separate store, protect ingest metadata, verify integrity |
| Using one fixed filename for all sessions | Collisions, overwrites, or session confusion | Unique names, session correlation, and concurrency testing |
| Enabling logs on client and calling it enough | Missing context where privileges execute | Identify and test endpoint/target-side logging |
| Trusting every user-printed ticket ID | Misattributes actions to approved requests | Reconcile metadata from PAM and ticketing systems |
| Granting transcript read to all admins | Sensitive data exposure and widened incident scope | Scope access by task and case; log reads |
| Closing transcript before output renders | Missing auditable results | Complete formatting inside recording window and inspect file |
| Seeing matching hash and concluding complete capture | Confuses integrity with completeness | Assess coverage, delivery, and integrity separately |
| Deleting source file immediately after send | Evidence loss if receiver failed to commit | Wait for ingest confirmation per tested protocol |
| Using transcripts instead of JIT revocation | Privileges may persist after work | Verify privilege revocation and session state via separate sources |

## 14. Applied exercises

### Exercise 1: verifying a record

Run the lab template in an authorized session, then record run ID, engine, identity, size, and hash. Open the file to locate the marker, `Get-Process` output, `EventLog` status, and footer. If expectations differ, explain based on execution path rather than editing the file.

A passing result is a readable record and a reconciliation table comparing executed steps against actual file contents. Do not grant administrative rights just to "make the lab look like production" when read-only commands already run.

### Exercise 2: designing pipelines for three session types

Diagram the evidence flow for local, remoting, and JEA sessions. For each path, identify where PowerShell executes, the writing identity, collection point, correlation metadata, and how missing records are detected.

A passing result must explain how one PAM session can generate multiple transcripts, as well as how one transcript is insufficient to trace back to the requester if relying solely on a run-as account.

### Exercise 3: handling a secret-exposure incident

Assume a diagnostic script printed a token into a transcript and the record reached the search system. Write the response actions: restrict access, locate copies, revoke the token, preserve the original, and create a redacted derivative if needed.

A passing result must address the exposed credential and data-propagation paths while preserving evidence-handling history. Merely deleting a line in the source file does not resolve the situation.

## 15. Knowledge self-check

1. Why does a transcript with a footer still not prove all administrative actions were recorded?
2. Why must Windows PowerShell and PowerShell 7 be checked separately when deploying policies?
3. What does an operator-generated hash help with, and what does it fail to solve?
4. When using JEA with a shared run-as account, what data is needed to trace the connecting user?
5. Why might object output shown on screen not appear in the transcript file?
6. If the central share is unreachable, which component decides whether to allow or block the session?
7. How does script-printed ticket metadata differ from PAM-verified metadata?
8. How should an unclosed record be handled while preserving its investigative value?

A sound transcription design must answer three independent questions: **were the right sessions covered, did evidence reach a protected destination, and is the received content still intact**. In Windows PAM, combining those answers with individual identities, granted privileges, and target-machine events produces records sufficient for auditing and incident response.
