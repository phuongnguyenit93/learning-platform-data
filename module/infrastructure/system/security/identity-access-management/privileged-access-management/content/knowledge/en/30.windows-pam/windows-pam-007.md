# Windows event audit in privileged access management

## 1. Objectives and scope

Windows event auditing is configuring Windows to generate, collect, and analyze events to explain the security context in which an activity occurred. In Privileged Access Management (PAM), the goal is to link **privilege requester → privileged account → target machine → action → approval → evidence**.

A "logon succeeded" line does not answer whether that person was permitted to administer the machine. Conversely, an approved PAM request does not prove the Windows session complied with the approved scope. Windows trails must be combined with account inventory, least-privilege policies, JIT windows, JEA restrictions, vault logs, and session monitoring.

After this lesson, learners should be able to:

- Choose appropriate log sources and event groups for administrative workstations, Windows Servers, and Domain Controllers.
- Accurately read actor, affected object, logon type, and session identifier.
- Configure auditing purposefully, verify effective configuration, and confirm events actually fire.
- Correlate Windows events with PAM approvals without equating a shared account with one specific human.
- Protect and verify the evidence pipeline, even when source machines disconnect or logs are cleared.

Examples use fictitious names `CORP\adm.lan`, `APP-WIN-01`, `PAW-01`, and request ID `PAM-2048`. Configuration commands are intended for labs or approved change processes. The lesson does not require enabling domain admin rights for someone who only needs to read logs.

## 2. What does Windows audit contribute to PAM?

Three layers of information must be kept distinct during analysis:

| Information layer | Example | Question resolved |
| --- | --- | --- |
| Privilege grant decision | PAM approves 30-minute JIT to inspect a service | Who is allowed to do what, on which machine, during what time? |
| Observed Windows activity | Logon, new process, group member added | What did the machine record and under which identity? |
| Verification outcome | Actual config change, group state, post-revocation evidence | Did the activity produce results and do residual privileges remain? |

Auditing is a detective and evidence-providing control. It does not by itself replace blocking direct logons, vaulting credentials, restricting commands, or terminating sessions. If a JIT design only removes group membership upon expiration, separately test whether existing sessions or tokens continue working; membership change is not proof all sessions ended.

A solid investigative record might read:

> User Lan requested access via PAM, was granted use of a managed administrative account, connected through the gateway to APP-WIN-01, ran a process within the approved window, and left evidence reconciled against request PAM-2048.

If only `CORP\shared-admin` appears in the event, the report must preserve that limitation. Attributing to Lan requires trustworthy mapping from PAM checkout/session, timestamps, target host, and related evidence.

## 3. Choosing the right place where events occur

### 3.1. Log sources by role

No single machine holds the complete trail of every Windows administrative session.

| Source | Value in PAM | Limitations to remember |
| --- | --- | --- |
| Target Windows machine | Logon sessions, processes, local group changes, local config changes | Does not know who approved the PAM request |
| Domain Controller | Authentication trails and domain object/group changes per enabled policy | Does not replace process auditing on member servers |
| PAW or jump host | Admin-machine context, launched tools, and some credential usage | Source IP or hostname does not by itself identify the human |
| PAM/vault/gateway | Request, approval, checkout, managed account, target, and session | May miss connections bypassing the system |
| Collector/SIEM | Aggregation, normalization, alerting, retention, and querying | Cannot recover events never generated or lost prior to collection |

Audit Logon events relate to logon session creation on the accessed machine; for instance, network resource access requires looking on the resource-hosting machine. This is why collecting logs solely from Domain Controllers cannot cover all server administration activity. [Microsoft: Audit Logon](https://learn.microsoft.com/en-us/windows/security/threat-protection/auditing/audit-logon).

### 3.2. Evidence flow

```mermaid
flowchart LR
    A["PAW / admin machine"] --> B["Target Windows machine"]
    B --> C["Security and relevant channels"]
    D["Domain Controller"] --> E["Collector / WEC"]
    C --> E
    F["PAM / vault / gateway"] --> G["SIEM and correlation data"]
    E --> G
    G --> H["Alerts and investigation records"]
    E --> I["Controlled evidence store"]
```

Windows Event Forwarding (WEF) forwards selected events from source machines to a Windows Event Collector (WEC). Defining a subscription does not automatically enable auditing on source machines. Independently verify three links: **events are generated, events are forwarded, events are processed**. [Microsoft: Windows Event Forwarding](https://learn.microsoft.com/en-us/windows/security/operating-system-security/device-management/use-windows-event-forwarding-to-assist-in-intrusion-detection).

## 4. Designing audit policy around actions to prove

### 4.1. Using Advanced Audit Policy

In domain environments, manage via Group Policy under:

```text
Computer Configuration
  Policies
    Windows Settings
      Security Settings
        Advanced Audit Policy Configuration
          Audit Policies
```

Branch names may display slightly differently in local policy managers. Identify which GPOs actually apply to the OU and machine role rather than only looking at settings placed inside one GPO.

When using subcategories, verify the Security Option:

`Audit: Force audit policy subcategory settings (Windows Vista or later) to override audit policy category settings`.

This prevents basic category audit settings from skewing subcategory design. Distributing policy and checking effective policy are two distinct tasks. [Microsoft: Command line process auditing](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/manage/component-updates/command-line-process-auditing).

### 4.2. Starter matrix for a PAM lab

The matrix below is a starting point for testing, not a mandatory configuration for every organization. Add or tune according to machine role, collection capacity, risk, and retention policy.

| Subcategory | Level to test | Purpose |
| --- | --- | --- |
| Audit Logon | Success and Failure | Observe valid and failed logons |
| Audit Logoff | Success | Supplement observed session termination trails |
| Audit Special Logon | Success | Identify sessions assigned sensitive privileges |
| Audit Process Creation | Success | Observe process creation |
| Audit Security Group Management | Success | Track membership changes |
| Audit User Account Management | Success; choose Failure per need | Track account lifecycle and admin operations |
| Audit Audit Policy Change | Success; test Failure if use case exists | Monitor changes to audit settings |
| Audit Other Object Access Events | Success if tracking scheduled tasks | Supplement task creation and modification trails |
| Audit Security System Extension | Success on OS supporting needed events | Supplement service installation trails |
| Audit File System or Audit Registry | Select specific objects and access types | Prove access to critical objects |

Advanced Audit Policy documentation describes categories, subcategories, and corresponding events. Check against the Windows version, as not every event or field exists on every build. [Microsoft: Advanced Audit Policy Configuration](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/plan/security-best-practices/advanced-audit-policy-configuration).

For files and registry, enabling audit policy alone is not enough for every access to emit an event. An appropriate System Access Control List (SACL) must be configured on the monitored object. DACLs answer who is allowed access; SACLs specify which operations to audit. Do not audit every operation on every object without measuring volume and investigative value first.

## 5. Core event groups

### 5.1. Logon and credential usage

| Event ID | Core meaning | Usage in PAM |
| --- | --- | --- |
| 4624 | Successful logon creating session context | Identify account, target machine, logon type, and Logon ID |
| 4625 | Failed logon | Analyze bad credentials, disallowed conditions, or anomalous sequences |
| 4634 | A session was logged off | Supplement observed termination milestone |
| 4647 | User-initiated logoff | Distinguish user sign-out requests from other trails |
| 4648 | Process attempts logon using explicit credentials | Find context of using another account or managed credentials |
| 4672 | New session assigned sensitive privileges | Prioritize interesting sessions for further correlation |

For 4625, read `Status`, `SubStatus`, target account, `LogonType`, and connection source if present. A service that has not received new credentials after rotation can generate many failures; never just count events and conclude password guessing. Do not treat 4625 as a successful session to pair with 4672. [Microsoft: Event 4625](https://learn.microsoft.com/en-us/windows/security/threat-protection/auditing/event-4625).

4648 represents an **attempt** to use explicit credentials; it does not prove the target accepted the logon. Correlate outcomes and related log sources. Legitimate OS operations or background tasks can also generate 4648. [Microsoft: Event 4648](https://learn.microsoft.com/en-us/windows/security/threat-protection/auditing/event-4648).

4672 is not an event saying "the user just did something bad" or "just ran an admin command." SYSTEM routinely generates this event during normal operation. It indicates a session holds privileges within the event's scope, without proving each privilege was exercised. [Microsoft: Event 4672](https://learn.microsoft.com/en-us/windows/security/threat-protection/auditing/event-4672).

### 5.2. Execution and state changes

| Event ID | Activity | What to inspect |
| --- | --- | --- |
| 4688 | Process creation | Executable, command line if enabled, creator and target context |
| 4720, 4722, 4725, 4726 | Create, enable, disable, or delete account | Actor, affected account, owning machine or domain |
| 4724 | Attempt to reset account password | Distinguish actor from target account; check event outcome |
| 4728 / 4729 | Add / remove global group member | Group and member SID in relevant domain |
| 4732 / 4733 | Add / remove local or domain-local group member | Group scope, originating machine, actor, and member |
| 4756 / 4757 | Add / remove universal group member | Domain/forest scope per group design |
| 4697 | Install new service | Service name, executable, and service run-as account |
| 4698 / 4702 | Create / update scheduled task | Task name, task contents, execution context |

Account and group management events are described in [Microsoft: Advanced Audit Policy Configuration](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/plan/security-best-practices/advanced-audit-policy-configuration). In real deployments, inventory must identify which groups confer special privileges: having "admin" in the name is not the sole criterion.

Specifically for 4732, `SubjectUserSid` is the actor requesting the change, `TargetSid` identifies the group, and `MemberSid` identifies the added member. This event does not appear only on member servers; read the source and scope clearly rather than assuming every 4732 is local Administrators. [Microsoft: Event 4732](https://learn.microsoft.com/en-us/windows/security/threat-protection/auditing/event-4732).

4697 belongs to Audit Security System Extension and is documented for Windows 10/Windows Server 2016 and later. Do not build a use case depending solely on this event without verifying OS versions in inventory. The actor installing the service and the account running the service are two distinct roles. [Microsoft: Event 4697](https://learn.microsoft.com/en-us/windows/security/threat-protection/auditing/event-4697).

4698 belongs to Audit Other Object Access Events. Reading task contents reveals execution intent, yet task creation does not prove the task ran or its inner actions succeeded. Supplement with appropriate execution and outcome trails. [Microsoft: Event 4698](https://learn.microsoft.com/en-us/windows/security/threat-protection/auditing/event-4698).

### 5.3. Audit integrity

- **4719:** System audit policy changed. Check affected subcategory, actor, and corresponding change request. This event may be logged even when Audit Policy Change is not enabled; a filter dropping it still blinds the collection layer. [Microsoft: Event 4719](https://learn.microsoft.com/en-us/windows/security/threat-protection/auditing/event-4719).
- **1102:** Windows Security audit log was cleared. This signal requires prompt verification; do not infer motive before checking operational workflows and other evidence. Clearing local logs does not delete copies already forwarded to a collector, though unforwarded events may be lost. [Microsoft: Event 1102](https://learn.microsoft.com/en-us/windows/security/threat-protection/auditing/event-1102).

Also monitor log-full conditions, logging service health, subscriptions, and collection latency per platform capabilities. Absence of alert events is not enough to conclude the audit pipeline is healthy.

## 6. Reading an event with accurate semantics

### 6.1. Distinguishing Subject and Target

`Subject` usually describes the principal requesting or performing the operation; `Target` describes the affected object or destination context per each event's schema.

For example, 4732 might show:

```text
Computer:          APP-WIN-01.corp.example
SubjectUserName:   adm.lan
SubjectLogonId:    0x72a61
TargetUserName:    Administrators
TargetSid:         S-1-5-32-544
MemberSid:         S-1-5-21-...-1607
```

The direct conclusion is that actor `adm.lan` added the member with the stated SID to the designated group on the corresponding source. Never turn `MemberSid` into the actor, or turn `TargetUserName` into the logged-on account.

This example uses illustrative data; `...` inside the SID is not a valid SID for production configs or queries.

### 6.2. LogonType is context, not a verdict

Common values in 4624:

| LogonType | Context | Meaning to consider |
| --- | --- | --- |
| 2 | Interactive | Interactive session at the machine |
| 3 | Network | Network access, not synonymous with RDP |
| 4 | Batch | Batch context, often task-related |
| 5 | Service | Service logon context |
| 9 | NewCredentials | Different credentials used for outbound connections in appropriate context |
| 10 | RemoteInteractive | Remote interactive session, often RDP-related |

Do not interpret logon type 9 as the remote machine having authenticated successfully. For logon type 3, add target resource, account, timestamp, and other sources to understand behavior. IP information may be absent or reflect a gateway; do not use IP as sole proof attributing to a user. [Microsoft: Event 4624](https://learn.microsoft.com/en-us/windows/security/threat-protection/auditing/event-4624).

A service account appearing under logon type 2 or 10 generally merits investigation as potentially violating account usage design. Still, detection requires inventory confirmation that it is a service account and a time-bound exception list.

### 6.3. Privileges, elevation, and actions

For 4688, distinguish creator subject and target subject when the schema includes both. A process can be created under a different context than the calling process. Do not force every `SubjectLogonId` field to mean "executor session" in all cases.

Fields like `TokenElevationType`, `MandatoryLabel`, `ParentProcessName`, and `CommandLine` depend on schema, OS version, and config. Do not infer an empty command line means no arguments or no action occurred. [Microsoft: Event 4688](https://learn.microsoft.com/en-us/windows/security/threat-protection/auditing/event-4688).

4688 records process creation, not a full transcript of every API call, cmdlet, or data modification. A PowerShell command running inside an existing process may not emit another 4688. When deeper visibility is needed, add PowerShell logging, EDR, object auditing, or application logs according to use case and data-access permissions.

## 7. Correlation keys: avoiding mismatched sessions

A correlation model should retain at least:

```text
Source identity: asset_id + original_computer + source_channel
Event identity: provider + event_id + version + source_record_id
Timestamps: event_time_utc + ingest_time_utc
Session context: computer + boot_context + logon_id
Principals: actor_sid + target_sid/member_sid per schema
PAM context: request_id + managed_account + target_asset + approval_window
```

`boot_context` may be enriched by the system from boot telemetry or asset management; do not assume every Security event natively contains this field.

Practical rules:

1. In 4624, `TargetLogonId` describes the new session. Match `SubjectLogonId` in 4672 on the **same machine** within a reasonable timeframe.
2. For 4688, reconcile creator/target per version and SID, preserving both contexts if they differ.
3. Do not join identical Logon IDs between APP-WIN-01 and DC-01. This value is not a domain-wide global session ID.
4. Do not use PID as a long-term key. PIDs can be reused; require machine, time range, and process creation chain.
5. Do not treat `0x0`, empty strings, `-`, or an all-zero GUID as sufficient correlation keys.
6. Preserve raw data when normalizing. The same hex value may vary in case or formatting; normalization must preserve meaning.
7. When forwarding through WEC, keep the original machine identifier and source record ID in the payload. Record metadata on the collector can differ from the source.

To tie to PAM, prefer mapping account SID and asset ID. If PAM provides only account names, handle domains, identically named local accounts, and rename timestamps. If one managed account has overlapping checkouts, flag ambiguity rather than picking the nearest timestamp.

Time synchronization is also part of the evidence. For example, `2026-11-27T03:00:00Z` corresponds to 10:00 in Vietnam. Store UTC, display timezones explicitly, and measure clock skew; do not simply widen correlation windows to hide sync errors.

## 8. Checking policy and generating auditable processes

### 8.1. Reading effective configuration

The following commands are inspection examples on a Windows machine authorized for administration:

```powershell
auditpol /get /category:* /r
auditpol /list /subcategory:* /v
gpresult /r /scope computer
wevtutil gl Security
w32tm /query /status
```

`auditpol` queries, sets, and backs up audit policies. Subcategory names can be localized; retrieve names or GUIDs from the machine itself rather than copying English names and assuming commands always work. [Microsoft: auditpol](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/auditpol).

If the lab uses English Windows subcategory names, a limited configuration can be tested:

```powershell
# Policy modification: run only in a lab or approved change.
auditpol /set /subcategory:"Logon" /success:enable /failure:enable
auditpol /set /subcategory:"Special Logon" /success:enable
auditpol /set /subcategory:"Process Creation" /success:enable
auditpol /set /subcategory:"Security Group Management" /success:enable
```

Do not use local settings to replace GPO management in domain environments. After policy refresh, re-check to see if another GPO overwrote it. When finishing the lab, compare and restore the exact prior settings via change control instead of disabling all auditing.

### 8.2. Command line in 4688

Enabling Audit Process Creation sets the stage for 4688. To capture command lines, also configure the policy:

```text
Computer Configuration
  Policies
    Administrative Templates
      System
        Audit Process Creation
          Include command line in process creation events
```

Arguments are recorded in plain text inside the Security log when enabled. Passwords, tokens, or private data placed on the command line can enter the logging system. Therefore, simultaneously improve how secrets are passed and restrict read permissions on audit data. [Microsoft: Command line process auditing](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/manage/component-updates/command-line-process-auditing).

To generate simple test activity, launch a read-only process:

```powershell
whoami.exe /user
cmd.exe /c ver
```

The expected result is a new process trail when the relevant policy is effective, not an event for every single command line inside every shell. To test privileged sessions, use a lab account granted rights per design; do not add accounts to Domain Admins just to generate events.

## 9. Querying and normalizing with PowerShell

### 9.1. Filtering at the query source

Bound time range and event IDs before sending data down the pipeline:

```powershell
$filter = @{
    LogName   = 'Security'
    Id        = @(4624, 4625, 4648, 4672, 4688, 4732, 4719, 1102)
    StartTime = (Get-Date).AddHours(-2)
}

$records = Get-WinEvent -FilterHashtable $filter -ErrorAction Stop
```

`Get-WinEvent` supports filtering with hashtables, XPath, and structured XML. The example above reads the local Security log; it does not automatically query every machine in the domain. Read permissions must be granted appropriately for the channel and deployment model. [Microsoft: Get-WinEvent](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.diagnostics/get-winevent).

If no matching records appear, distinguish "no results" from access denied, nonexistent channel, or malformed query. Do not use an empty `catch` block and declare the system free of anomalous behavior.

### 9.2. Reading XML by field name

Do not rely on `Properties[5]` or parsing localized `Message` strings. Field order and display text can change. Below is an illustrative extractor for events within query scope:

```powershell
function ConvertTo-PamAuditRecord {
    param(
        [Parameter(Mandatory, ValueFromPipeline)]
        [System.Diagnostics.Eventing.Reader.EventRecord] $Record
    )

    process {
        $xml = [xml] $Record.ToXml()
        $fields = @{}

        $eventDataNodes = $xml.SelectNodes(
            "/*[local-name()='Event']" +
            "/*[local-name()='EventData']/*[local-name()='Data']"
        )

        foreach ($node in $eventDataNodes) {
            $fieldName = $node.GetAttribute('Name')
            if (-not [string]::IsNullOrWhiteSpace($fieldName)) {
                $fields[$fieldName] = $node.InnerText
            }
        }

        # 1102 places actor information under UserData/LogFileCleared.
        $userDataNodes = $xml.SelectNodes(
            "/*[local-name()='Event']/*[local-name()='UserData']/*/*"
        )

        foreach ($node in $userDataNodes) {
            if (-not $fields.ContainsKey($node.LocalName)) {
                $fields[$node.LocalName] = $node.InnerText
            }
        }

        $timeUtc = $null
        if ($null -ne $Record.TimeCreated) {
            $timeUtc = $Record.TimeCreated.ToUniversalTime().ToString('o')
        }

        [pscustomobject] @{
            Computer           = $Record.MachineName
            Channel            = $Record.LogName
            Provider           = $Record.ProviderName
            EventId            = $Record.Id
            EventVersion       = $Record.Version
            RecordId           = $Record.RecordId
            TimeUtc            = $timeUtc
            SubjectUserSid     = $fields['SubjectUserSid']
            SubjectUserName    = $fields['SubjectUserName']
            SubjectDomainName  = $fields['SubjectDomainName']
            SubjectLogonId     = $fields['SubjectLogonId']
            TargetUserSid      = $fields['TargetUserSid']
            TargetUserName     = $fields['TargetUserName']
            TargetDomainName   = $fields['TargetDomainName']
            TargetLogonId      = $fields['TargetLogonId']
            TargetSid          = $fields['TargetSid']
            MemberSid          = $fields['MemberSid']
            LogonType          = $fields['LogonType']
            IpAddress          = $fields['IpAddress']
            NewProcessName     = $fields['NewProcessName']
            NewProcessId       = $fields['NewProcessId']
            CreatorProcessId   = $fields['ProcessId']
            ParentProcessName  = $fields['ParentProcessName']
            CommandLine        = $fields['CommandLine']
            RawFields          = $fields
        }
    }
}

$normalized = @($records | ConvertTo-PamAuditRecord)

$normalized |
    Sort-Object TimeUtc |
    Select-Object TimeUtc, Computer, EventId,
        SubjectUserName, TargetUserName,
        SubjectLogonId, TargetLogonId, NewProcessName
```

This snippet only extracts fields; it does not assign uniform semantics across every event. For instance, `TargetUserName` in a group-change event can be the group name; never emit it into a generic "logged-on user" field for all events. `CreatorProcessId` should only be interpreted according to the relevant schema, especially for 4688.

The `UserData` extraction above handles the 1102 case used here, not a general parser for arbitrary nested XML structures of all providers. In production pipelines, retain original XML, parser version, ingest metadata, and test against real data for each schema.

### 9.3. Reviewing a specific session

After locating 4624 on the exact machine, filter rows with the matching Logon ID:

```powershell
$computerForReview = 'APP-WIN-01.corp.example'
$logonForReview = '0x72a61'

$normalized |
    Where-Object {
        $_.Computer -eq $computerForReview -and (
            $_.SubjectLogonId -eq $logonForReview -or
            $_.TargetLogonId -eq $logonForReview
        )
    } |
    Sort-Object TimeUtc |
    Select-Object TimeUtc, EventId, SubjectUserName,
        TargetUserName, NewProcessName, MemberSid
```

This is a manual sweep over the two-hour dataset retrieved. It does not prove identical boot context, does not recover events excluded by the filter, and does not automatically link PAM requests. Check actor SID and each field's meaning before placing rows into an official timeline.

## 10. Centralized collection and end-to-end verification

### 10.1. Example subscription filter

An illustrative XML query for the starter event set:

```xml
<QueryList>
  <Query Id="0" Path="Security">
    <Select Path="Security">
      *[System[
        (EventID=4624 or EventID=4625 or EventID=4648 or
         EventID=4672 or EventID=4688 or EventID=4732 or
         EventID=4733 or EventID=4719 or EventID=1102)
      ]]
    </Select>
  </Query>
</QueryList>
```

This is only the event selection clause, not a complete subscription configuration or full baseline. For example, this filter omits 4728, 4756, or 4698; if use cases need those behaviors, add them appropriately and test. Do not select only the Security-Auditing provider while overlooking that 1102 belongs to the Windows-Eventlog provider.

For WEF/WEC, also design eligible machine scope, connection authentication, channel read permissions, and collector administration. Do not open machine-wide read permissions or grant Domain Admin just to resolve a subscription error.

### 10.2. Proving each hop

Using a test operation with a known timestamp and executable:

1. Confirm the event appears on the source machine.
2. Locate the copy on the collector by source machine, timestamp, and identifying event data.
3. Confirm the SIEM preserves provider, event ID, version, and detection-relevant fields.
4. Measure latency from event time to ingest time; check alert latency.
5. Reconcile results against the corresponding PAM request and session.
6. Verify data remains queryable over the planned operational retention period, not only right after deployment.

In addition to observing incoming events, run periodic tests generating harmless activity with a known identifier or timestamp. When data is missing, the system must distinguish an idle machine from source failure, forwarding failure, and ingest failure.

## 11. From events to context-aware detections

The following detections are logical designs. Implement them using your actual SIEM schema and tune against organizational data.

### 11.1. Administrative session lacking matching approval

```text
Candidate:
  4624 on a machine within PAM scope
  and account classified by inventory as privileged

Enrichment:
  find 4672 on same machine / session when available
  identify access path and account SID
  locate PAM session or request matching account + asset + time

Evaluation:
  if PAM feed is healthy and no matching authorization exists:
    alert missing approval or potential bypass
  if PAM feed is broken, delayed, or account mapping is ambiguous:
    flag evidence gap rather than automatically concluding unauthorized access
```

Access via gateway is part of the approved design, not a simple IP filter. NAT, multiple gateways, or emergency support sessions may require separate verification.

### 11.2. Out-of-scope privileged group change

Candidates are 4728, 4732, or 4756 affecting groups flagged as sensitive by inventory. Reconcile member SID, actor SID, target group, JIT duration, and request purpose.

A session permitted to inspect a service is not implicitly permitted to add a service account to Administrators. Approval must match the action, not merely the account and time window.

Distinguish approved JIT automation changes from manual changes. When automation executes, include request or job IDs from the orchestrator; the Windows actor may be the PAM system's computer or service account.

### 11.3. Service account interactive logon

Combine 4624 logon type 2 or 10 with service account classification. Compare target machine, owner, maintenance window, and exceptions.

If expected during emergency handling, still preserve evidence and exception expiration. Avoid permanent allowlists simply because one historical use was legitimate.

### 11.4. Audit policy altered or logs cleared

For 4719 or 1102, check:

- Was the actor permitted to perform the action and is there a change record?
- Which subcategories had visibility reduced by the change?
- Were there notable prior admin sessions, processes, or privilege changes?
- Up to what timestamp did the collector receive events, and what evidence gap remains?
- After the action, do auditing and forwarding continue working?

A valuable alert must quantify missing data scope rather than merely reporting "log cleared" and stopping investigation.

### 11.5. Process outside session purpose

For 4688, compare executable, parent process, and arguments against the requested purpose. Detections relying on command-line strings must account for paths, legitimate invocation patterns, and missing data.

Do not use a familiar binary name to automatically declare an operation safe. Nor should you block every session merely upon seeing an administrative tool; combine behavior, asset, account, and approved scope.

## 12. Example investigation of a session exceeding JIT window

Suppose PAM-2048 permits `CORP\adm.lan` to inspect a service on APP-WIN-01 from 03:00 to 03:30 UTC. This is a hypothetical study timeline:

| Time UTC | Evidence | Initial interpretation |
| --- | --- | --- |
| 03:00 | PAM approves request, logs managed account and target machine | Usage permitted within approved scope |
| 03:05 | 4624 type 10 on APP-WIN-01, TargetLogonId 0x72a61 | Remote interactive session exists |
| 03:05 | 4672 same machine, SubjectLogonId 0x72a61 | Session holds privileges in event scope |
| 03:12 | 4688 creates information-inspection tool | Process exists; check creator/target and arguments |
| 03:30 | PAM logs expiration and group-removal job complete | Proves only that job reported completion |
| 03:34 | 4732 same machine, SubjectLogonId 0x72a61, adds member to Administrators | Post-expiration membership change needing explanation |
| 03:36 | Event copy arrives at SIEM | Ingest delay to incorporate into timeline |

Investigation sequence:

1. Confirm timezones, clock health, and latency across sources.
2. Verify account SID, source machine, and boot context to avoid Logon ID collisions.
3. Confirm whether PAM has an unsynced extension or supplemental request.
4. Inspect 4732: which actor requested the change, which group changed, which member was added.
5. Reconcile session recordings and processes if available; inspect actual revocation workflow.
6. Verify current membership and session state via authorized administrative sources.
7. Preserve evidence before performing remediation steps per response procedures.

Do not immediately write "Lan intentionally exceeded privileges." A provisional conclusion could be:

> The target machine recorded a membership change at 03:34 under the session context associated with the admin account used in PAM-2048. No valid approval was found in current PAM data. User mapping and post-revocation session/token persistence must be verified.

If further checks prove the old session remained effective after JIT removed group membership, that is a duration-enforcement defect. Improvements may include session duration caps, connection termination checks, and re-verifying effective permissions, depending on PAM architecture.

## 13. Evidence preservation and retention design

### 13.1. Read permissions, integrity, and accountability

Logs can contain account names, infrastructure topology, process arguments, and sensitive data. Apply least privilege to log readers and log administrators just as with other critical assets.

Accountability design should clarify source-machine operators, collector admins, detection engineers, and evidence-store custodians. Restrict setups where the same target-machine admin account also holds rights to edit or delete all copies of evidence.

Repositories can use appropriate tamper-resistance or retention lock mechanisms. Those mechanisms protect stored data; they do not prove the source machine was uncompromised prior to generating or forwarding events.

An evidence record should capture:

- Machine, channel, provider, event ID/version, source timestamp, and ingest timestamp.
- Data selection method, query time range, and applied filters.
- Collector identity, collection time, tooling, and storage location.
- Export file hash, custody handoff history, access permissions, and copy events.
- Data gaps, parser errors, or feed issues that could affect conclusions.

Hashes detect changes relative to the hashed copy. They do not by themselves prove trustworthy origin of the file or replace chain-of-custody records.

### 13.2. Example exporting logs without deleting the source

The example below assumes `C:\PAMAuditLab` exists with appropriate access permissions, the destination file does not yet exist, and the operator is permitted to export Security logs:

```powershell
wevtutil epl Security C:\PAMAuditLab\Security-last2h.evtx /q:"*[System[TimeCreated[timediff(@SystemTime) <= 7200000]]]" /ow:false
Get-FileHash -LiteralPath 'C:\PAMAuditLab\Security-last2h.evtx' -Algorithm SHA256
```

`epl` stands for export-log; the query above selects a relative two-hour window at execution time. Do not use a relative window if you must reproduce the exact same dataset later: instead fix explicit UTC start/end timestamps in both the record and the query. [Microsoft: wevtutil](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/wevtutil).

A filtered export is not automatically the whole log or all incident evidence. Other channels, other machines, PAM data, and central copies may be required. Do not clear the Security log to test 1102 on production machines; use sample data or a lab authorized for that action.

### 13.3. Capacity and disconnect tolerance

Initial estimation:

```text
Daily volume ≈ EPS × average bytes/event × 86,400
Local buffer window ≈ available capacity / actual write rate
```

Suppose a machine averages 20 events/second at an estimated 1,500 bytes per event. Calculated traffic is roughly 2.592 GB/day in decimal units, before overhead, indexing, replication, or compression. With only 1 GiB of local capacity allocated to a comparable dataset, simple division yields roughly 9.94 hours; traffic spikes shorten this window.

This is a sizing assumption, not a Windows benchmark. Measure actual EVTX sizes and ingest rates per machine role. When the collector loses connectivity longer than the buffer capacity, know whether data overwrites, stops recording, or is handled by another mechanism of that specific configuration.

Retention periods must stem from investigative needs, audits, privacy, internal policy, and budget. Do not impose one fixed day count on every system. When choosing overwrite-disabled modes or handling log-full scenarios, evaluate both audit loss risk and operational impact.

## 14. Practice exercise: verifying a session is traceable

### Preparation

Use an administrable Windows lab machine, an appropriately authorized account, Security log read access, and a defined test time window. If a PAM lab is available, prepare an admin request for this machine and a clearly mapped managed account. Without PAM, use a mock approval record and explicitly note the model's limitations.

### Execution

1. Record current audit policy, machine role, timezone, and Security log settings.
2. Verify needed subcategories; apply lab adjustments if missing.
3. Sign in via the permitted access path and note the UTC start timestamp.
4. Run `whoami.exe /user` and `cmd.exe /c ver` to generate simple processes.
5. Locate 4624 for the session; record account SID, LogonType, and TargetLogonId.
6. Locate 4672 if session context holds event-scoped privileges; explain if absent.
7. Locate 4688 matching the executables run, distinguishing creator and target when present.
8. If command line is empty, check related policy and schema before judging the pipeline broken.
9. If collector/SIEM exists, locate the copy and measure hop-by-hop latency.
10. End the session per procedure and reconcile observed termination trails.
11. Write a timeline noting unverified points; restore lab changes to baseline configuration.

### Completion criteria

The exercise meets goals when the learner can identify the source of each piece of evidence, explain session correlation, confirm at least one observed process, and state the limits of conclusions.

Not every lab needs 4672, every field populated, or full termination trails for every session. If a condition is unmet, analyze the cause instead of fabricating or altering evidence to make the timeline look complete.

A minimal report should answer: "Who was granted privilege?", "Which account did Windows observe?", "On which machine?", "Which processes were created?", "Is there matching approval and revocation evidence?", and "Which data is still missing?".

## 15. Common issues and troubleshooting checks

| Symptom | Possible explanation | Check direction |
| --- | --- | --- |
| No 4688 after action | Policy not effective, wrong machine/time range, action spawned no new process | Check auditpol, spawn harmless executable, read local log first |
| 4688 present but CommandLine empty | Command-line policy disabled, schema difference, or parser missing field | Compare raw XML and effective GPO |
| Event exists locally but not on collector | Filter, channel read permissions, connectivity, or subscription issue | Check each hop; avoid randomly flipping audit policy |
| Collector has event but SIEM lacks actor | Parser maps wrong field or drops UserData | Check schema/version; test 1102 and 4732 separately |
| Many 4672 events from SYSTEM | Normal system session activity | Use account inventory and context; avoid alerting per event |
| 4648 appears without successful target logon | It is an attempt, different target, or target data uncollected | Locate outcome and check source health before concluding |
| Same Logon ID seen across machines | Logon ID is not a global key | Join with computer, boot context, and timestamp |
| JIT expired yet actions continue | Revocation missed existing sessions/tokens or unsynced extension | Check live sessions, revocation job, and PAM data |
| No after-hours alert | Missing data, wrong timezone, or rule misses behavior | Test source event through to alert with known scenario |
| No logoff seen | Dropped event, disconnect, crash, or event IDs omitted | Do not equate missing logoff with session still alive |
| File/registry audit yields no data | Missing SACL or wrong operation type | Check both policy and SACL on exact object |

## 16. Criteria for evaluating a Windows audit design for PAM

An operational design must demonstrate the following:

- Asset scope and privileged accounts are inventoried; new or decommissioned machines follow update workflows.
- Audit policies map to behaviors to observe and are verified on actual machines.
- Windows and PAM sources contain sufficient data to join sessions while explicitly flagging cases that cannot be attributed to one person.
- Detections distinguish assigned privileges, logon attempts, created processes, and operation outcomes.
- Pipeline preserves provider, event ID, version, source timestamp, and required payload; data loss or delay is detectable.
- Evidence is protected, queryable for the required duration, and has custody records.
- JIT revocation workflows are confirmed by actual state, not solely by "job succeeded" messages.
- Periodic end-to-end tests exist with an assigned owner to resolve failed links.

The value of Windows event auditing in PAM lies in answering specific questions with contextualized evidence. Properly read event chains help assess least privilege, check privileged session boundaries, verify credential usage, and support incident response across Windows infrastructure.
