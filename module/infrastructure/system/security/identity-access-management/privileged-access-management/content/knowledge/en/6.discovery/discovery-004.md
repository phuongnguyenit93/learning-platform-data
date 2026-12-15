# Local Admin Discovery

In the **Discovery** chapter of Privileged Access Management (PAM), local admin discovery is the process of identifying which identities hold administrative privileges on each host, through which path they receive those privileges, and at what time the result was verified. Identities may be local accounts, domain accounts, service accounts, or members of groups granted rights on the host.

The goal does not stop at finding an account named `Administrator`. Discovery results must support privilege inventorying, owner identification, standing privilege reduction, JIT/JEA implementation, credential management in a vault, safe rotation, and evidence retention for audits or incident response.

This lesson uses domain-joined Windows workstations and member servers as the primary example. Other systems are contrasted to avoid mechanically applying one collection method across all platforms. The commands below only illustrate read queries on machines authorized for inventory; this lesson does not call for scanning or modifying real systems.

## 1. Learning Outcomes

After this lesson, learners can:

- Distinguish local accounts from local administrative privileges.
- Collect direct members of administrative groups and trace privileges through nested groups.
- Use stable identifiers to avoid mistakenly merging same-named accounts across multiple hosts.
- Distinguish complete, partial, failed, and stale results.
- Evaluate findings to transition into PAM management steps without automatically deleting privileges or rotating passwords.
- Prepare evidence covering collection scope, grant paths, gaps, and changes over time.

## 2. Local Account and Local Admin Are Different Concepts

A **local account** is managed within the scope of a single host. **Local admin** describes administrative privileges on that host. Thus, a domain account can be a local admin, while a local account can be merely an ordinary user.

On domain-joined Windows, a key inventory target is the built-in **Administrators** group, with SID `S-1-5-32-544`. The group's display name can vary by language. Querying by SID avoids relying on the UI name `Administrators`.

| Observed object | What can be concluded? | What cannot yet be concluded? |
|---|---|---|
| Local account exists | The host has that identity | The identity has administrative privileges |
| Account is directly in Administrators | An administrative grant path exists via the group | The account is currently logged in or has used the privilege |
| Domain group is in Administrators | The domain group is a privilege source on the host | Only directly listed members of the group hold privileges |
| Disabled account remains a group member | Privilege configuration still exists | The account can currently log in or poses zero remaining risk |
| Credential is already in vault | A managed credential object exists | All privileges of the identity are minimal or all sessions go through PAM |

Group membership is evidence of a privilege-granting path. Actual access and privilege usage also depend on account status, logon rights, session type, tokens, host policies, and authentication conditions. It is not necessary to test privileged logins to prove every finding in a routine discovery task.

UAC can affect tokens and operations requiring elevation. Do not conclude an identity lacks administrative status merely because a current session is unelevated.

### Limits of Inspecting Only the Administrators Group

This group is an important evidence source, but does not describe every privileged capability on a host. System identities, separately delegated rights, privileged services, or permissions to modify components executed by privileged processes can create other risks.

Therefore, clearly state whether reports reflect **membership and paths via the Administrators group**, or include a broader evaluation of effective privileges. Do not label a report "all administrative paths discovered" when only a group membership list was collected.

## 3. Starting from the Scope of Hosts to Inventory

The host list is the denominator of discovery. Reporting only hosts that connected successfully can miss the very systems that are least managed.

For each host in scope, capture:

- Asset identifier from a trusted management source, display name, and management domain.
- Host role: workstation, member server, or special system type.
- Environment, sensitivity level, technical and business owners if available.
- Authorized collection method, observation time, and freshness requirement.
- Collection status, ability to query related identity sources, and errors needing resolution.

Hostnames and IP addresses can change or be reused. Results must tie to the actual asset lifecycle, not just join records by hostname string.

**Domain controllers require a separate flow.** Do not treat a domain controller like a member server with an ordinary local account store. Administrative groups on it relate to domain scope and carry different impact. Collectors must recognize host role before applying result interpretation.

Non-domain-joined hosts, off-network hosts, powered-off hosts, or hosts in isolated networks remain in scope if present in the assigned catalog. They require an unverified or stale status, rather than being silently dropped from reports.

## 4. Choosing Collection Sources and Collector Permissions

Collection can run via endpoint management agents, local host queries, organization-authorized remote management channels, or verified inventory data. Each source differs in latency and scope.

| Source | Operational value | Points to verify |
|---|---|---|
| Direct observation on endpoint | Reflects group membership at query time | Right host, right time, whether query completed |
| Domain identity source | Explains domain groups and related members | Sufficient read rights, nested groups or trust relationships |
| Centralized management policy | Shows desired state the organization intends to enforce | Whether policy reached the host and whether other config overrides it |
| PAM/vault source | Shows how objects are currently managed | Mapping to the right account and asset, whether data is fresh |
| Activity and group-change logs | Adds usage or modification history | Log scope, retention, time sync, and missing coverage |

Desired policy and observed state are two different datasets. A policy stating group X must be admin does not prove the host applied it successfully. Conversely, a host containing members outside policy is a finding to investigate, not a reason to ignore actual state.

Collectors should use minimal read permissions sufficient for the collection method. If a specific mechanism requires higher privileges, restrict its scope and duration and protect that identity. Do not use a single shared administrative credential across the entire infrastructure merely for discovery deployment convenience.

Read queries can still generate logs, processing load, or authentication errors. When scaling collection, limit rate, timeouts, and retries; do not escalate privileges or switch access methods outside authorized scope when encountering errors.

## 5. Collecting Direct Members on Windows

### 5.1. Using Group SID Instead of Display Name

The following PowerShell example targets Windows with the `Microsoft.PowerShell.LocalAccounts` module suitable for the runtime environment. The snippet reads from the current host and prints a result record; it does not write files, modify groups, or retrieve passwords.

```powershell
try {
    $adminGroup = Get-LocalGroup -SID 'S-1-5-32-544' -ErrorAction Stop
    $members = @(
        Get-LocalGroupMember -SID $adminGroup.SID -ErrorAction Stop
    )

    $observations = @(
        foreach ($member in $members) {
            [pscustomobject]@{
                principal_sid    = $member.SID.Value
                display_name     = $member.Name
                object_class     = [string]$member.ObjectClass
                principal_source = [string]$member.PrincipalSource
            }
        }
    )

    [pscustomobject]@{
        computer_name     = $env:COMPUTERNAME
        collected_at_utc  = [DateTimeOffset]::UtcNow.ToString('o')
        collection_status = 'SUCCESS'
        group_sid         = $adminGroup.SID.Value
        direct_members    = $observations
    } | ConvertTo-Json -Depth 6
}
catch {
    [pscustomobject]@{
        computer_name     = $env:COMPUTERNAME
        collected_at_utc  = [DateTimeOffset]::UtcNow.ToString('o')
        collection_status = 'FAILED'
        error_type        = $_.Exception.GetType().FullName
        error_message     = $_.Exception.Message
    } | ConvertTo-Json -Depth 4
}
```

The hostname in the output does not replace an asset identifier. The orchestrator still needs to link the record to a verified host in the catalog and record collector version, collection method, and completion time.

Module availability, read permissions, and identity resolution depend on the environment. If the command does not exist, the group cannot be queried, or member resolution fails, record the error. Do not convert an error into an empty array and conclude "no admins exist."

This example collects direct members only. If an item is a domain group, a tracing step from the corresponding identity source is needed. `principal_source` is a helper attribute for classification, not a substitute for verifying identity; missing or unresolvable values must stay undetermined.

### 5.2. Identifying the Built-In Administrator Account Even When Renamed

Within local accounts on domain-joined Windows, the built-in administrator account has RID `500`, meaning a SID ending in `-500`. Account data can be used to identify it instead of searching only for the name `Administrator`:

```powershell
Get-LocalUser -ErrorAction Stop |
    Where-Object { $_.SID.Value -match '-500$' } |
    Select-Object Name, SID, Enabled
```

Interpret results in the context of the host and local account source. Do not apply the condition "SID ends with 500" across a multi-domain mixed identity store and treat all matches as the same account.

Renamed accounts must still appear in inventory. `Enabled = false` is a condition reducing current usability, not something that erases privilege configuration or the need to protect the account if re-enabled.

Do not read password hashes, extract credential stores, or test passwords to identify this account. Privilege discovery should collect identifiers and needed attributes, not secret contents.

## 6. Expanding from Direct Members to Privilege Paths

Suppose the Administrators group on host `asset-023` contains domain group `ACME\Ops-Servers`. That group may contain users or other groups. Recording only the final group name fails to report which identities receive privileges through it.

The relationship can be represented as:

```text
ACME\lan
    └─ is a member of ACME\Ops-Servers
          └─ is a member of Administrators on asset-023
                └─ has local administrative grant path on asset-023
```

Each edge requires a source and observation time. If group relationships were collected at 09:00 while the endpoint was collected at 16:00, those are two snapshots from different times. Reports must show the time discrepancy rather than creating the impression that the entire chain was verified simultaneously.

### 6.1. Principles for Group Expansion

- Use group identifiers to look up members, do not join by display name.
- Resolve within the right domain or identity source; cross-domain relationships require authorized and sufficiently trusted data sources.
- Track visited groups to avoid loops or circular references; set depth and data volume limits.
- Preserve the path from identity to admin group on each host.
- Clearly record stopping points caused by missing permissions, timeouts, unsupported mechanisms, or unresolvable objects.
- Check group semantics and platform token-creation mechanisms before calling every relationship path a guaranteed effective privilege.

A relationship path in an identity graph is evidence for evaluation. Actual effective privileges also depend on group type, group scope, trust relationships, and authorization mechanisms. Tools should not automatically extrapolate every `member_of` edge into successful administrative capability across all sessions.

The pseudocode below describes only collecting group-path evidence, not a complete privilege evaluation engine:

```text
function trace_members(group_id, authority, visited, path):
    key = (authority, group_id)
    if key in visited:
        record_cycle_or_repeated_group(path, key)
        return

    visited = visited plus key
    result = directory_read_members(authority, group_id)
    if result is incomplete:
        record_visibility_gap(path, result.reason)

    for member in result.available_members:
        next_path = path plus member.stable_id
        record_membership_evidence(member, group_id, next_path)
        if member is a resolvable_group:
            trace_members(
                member.id,
                member.authority,
                visited,
                next_path
            )
```

If an implementation uses a shared cache or visited set to reduce queries, it still must preserve sufficient reference paths. An identity can receive privileges through multiple groups; pruning duplicate paths too early can lose evidence of an independent grant path.

### 6.2. An Unresolved SID Does Not Automatically Mean an Orphaned Account

A SID whose name fails to resolve may stem from lack of connectivity to the identity source, missing read permissions, sync errors, unavailable trust relationships, or a deleted object. Observing an unresolved SID alone is not enough to distinguish these cases.

Retain the raw SID, related host, source, and resolution error. Mark it `UNRESOLVED`, then verify with the authoritative source. Classify an account as orphaned or membership as invalid only with appropriate evidence. Do not automatically delete members during discovery.

## 7. Normalizing Data to Avoid Merging Identities by Mistake

Two hosts can both have an account `local-maint`, yet those are two different local accounts. Sharing a name also does not prove sharing a password.

Identity keys should include the authority source and stable identifier. For local accounts, attach the asset/host lifecycle to interpret correctly, especially when hosts are rebuilt or source data does not guarantee uniqueness.

| Field | Purpose |
|---|---|
| `asset_id`, `management_domain` | Identifies the host and management domain |
| `principal_id`, `identity_authority` | Identifies the principal from the right source |
| `display_name` | Aids human readers, never used as unique key |
| `relationship_type` | Distinguishes direct member, group relationship, and other evidence types |
| `privilege_path` | Stores the grant path to the host |
| `account_state` | Enabled, disabled, deleted, or unverified |
| `observed_at`, `source` | Data timestamp and provenance |
| `collection_status`, `resolution_status` | Distinguishes complete data from gaps |
| `owner_status`, `pam_management_status` | Supports subsequent governance steps |

Example **JSON illustrating a data model**, not a product schema:

```json
{
  "asset_id": "asset-023",
  "management_domain": "acme",
  "host_role": "member_server",
  "observation_id": "obs-0042",
  "collection_status": "SUCCESS",
  "observed_at": "2026-11-26T09:00:00+07:00",
  "principal": {
    "identity_authority": "asset-023-local",
    "principal_id": "S-1-5-21-111111111-222222222-333333333-1007",
    "display_name": "ORDERS-02\\local-maint",
    "account_state": "enabled"
  },
  "privilege_path": [
    {
      "relationship": "direct_member_of",
      "group_id": "S-1-5-32-544",
      "scope_asset_id": "asset-023"
    }
  ],
  "pam_management_status": "UNVERIFIED",
  "owner_status": "UNASSIGNED"
}
```

In the example, direct membership was observed, while PAM management status and owner remain unverified. Do not automatically change `UNVERIFIED` to `UNMANAGED` simply because the PAM source has not yet been queried. Attributes need separate provenance if enriched from different sources.

## 8. Reading Results Through a Concrete Scenario

The assigned scope comprises three hosts. Initial results are as follows:

| Host | Observation | Initial conclusion |
|---|---|---|
| `asset-023` | Administrators has local account `local-maint`, disabled built-in RID 500 account, and domain group `Ops-Servers` | Direct members present; trace domain group and verify credential management |
| `asset-024` | Has a local account with the same name `local-maint` but different identifier | Separate account object; do not conclude password sharing yet |
| `asset-025` | Unreachable via authorized collection method | Current local admin state unknown |

The identity source shows `Ops-Servers` contains two people, one of whom changed teams. This is a signal to review privileges against current responsibilities. Someone who changed teams is not automatically concluded to have unauthorized access; cross-check against valid policies and access decisions.

If a child group of `Ops-Servers` cannot be resolved, direct membership on `asset-023` can still succeed, while final identity tracing is incomplete. Represent those two states separately instead of marking the entire host completely inventoried.

For `asset-025`, a failed scan does not prove no local admins exist. Nor should last month's results continue being displayed as fresh observations. Retain the old record with its original timestamp, mark it stale, and create work to restore coverage.

### Priority Findings

- Identities lacking clear ownership on sensitive hosts.
- Broad groups placed into Administrators of many hosts beyond job need.
- Accounts with standing privileges when tasks only need session-based operations.
- Service accounts with admin privileges whose operational dependencies are unmapped.
- Actual configuration drifting from approved policy.
- Unresolved accounts or SIDs on critical hosts.
- Critical hosts uncollected or holding overdue stale data.

Priority must combine asset impact, privilege breadth, usability, and data reliability. Do not use an unfamiliar account name or an old login timestamp as sole evidence to remove privileges.

## 9. Separating Discovery from PAM Management Changes

Discovery provides inputs for decision-making. Vaulting credentials, rotating passwords, removing group members, or deploying JIT/JEA are changes that must be designed and executed through separate workflows.

| Finding | Possible next governance step | What to verify before changing |
|---|---|---|
| Local admin account lacking owner | Confirm owner and business purpose | Who is accountable, is the account still needed |
| Admin credential needing management | Onboard into appropriate management mechanism | Right account/target, access method, and rotation capability |
| Service account is local admin | Narrow privileges or separate identities | Services, tasks, dependencies, and actual minimum privileges needed |
| Standing admin privileges of human user | Move suitable work to JIT/JEA | Grant/revocation capability, execution channels, and operational plan |
| Unneeded membership | Review and remove approved privilege | Alternate paths, impact, and rollback plan |
| Unresolvable SID | Investigate identity source | Deleted object or merely lacking visibility |

Changing a service account password without knowing where it is used can halt services or jobs. Removing an account from Administrators does not necessarily remove privileges through another group. Conversely, vaulting a password does not by itself reduce privileges or block credential use outside PAM sessions.

Do not compare passwords by collecting and storing password hashes in a regular discovery store. If the organization needs to assess credential reuse, that must be a separate task with authorized mechanisms and scope. For this inventory lesson, identical account names are a signal to verify, not proof of shared secrets.

## 10. Contrasting with Unix/Linux

On Unix/Linux, administrative privilege cannot be replaced by searching for a group named `Administrators`. Examine the specific system's mechanisms.

| Indicator | Appropriate interpretation |
|---|---|
| Account with UID 0 | Must be reviewed as an identity with root privileges per system mechanism |
| Member of `sudo` or `wheel` group | A lead requiring policy lookup; group name alone does not grant all privileges |
| `sudo` rules | Must be read by subject, host, run-as identity, command, arguments, and applicable conditions |
| Groups from central identity source | Determine how the system resolves and applies policy at usage time |
| Special permissions on executables or service configs | May create other privilege paths requiring appropriate evaluation flows |

Listing only `sudo` or `wheel` groups misses users authorized through other rules. Seeing a name in one file also does not prove every active config source or included fragments were read.

Following the same principle as Windows, separate observed membership, grant rules, and actual execution capability. Do not infer that permission to run one specific command via `sudo` equals unlimited root access, yet also evaluate whether that command can execute broader actions.

## 11. Detecting Changes and Measuring Coverage

A one-time state snapshot does not sustain an inventory long-term. Group members, domain group relationships, account states, and assets all change.

Periodic collection can be combined with change events for group membership, accounts, and policies from authorized sources. Events enable early detection; reconciliation runs catch missed items. Do not treat the absence of events as proof of unchanged configuration when log sources are incomplete.

When comparing two runs, distinguish:

- Adding or removing a direct member.
- Membership changes in a domain group altering privilege paths across many hosts.
- Display name changing while identifier stays the same.
- Resource rebuilt with a new identifier.
- Loss of visibility, causing objects to disappear from collected data.

An account disappearing because a collector failed is not proof privileges were removed. A group remaining unchanged on an endpoint also does not prove the set of privileged people stayed constant.

### Metrics with Clear Denominators

```text
Direct collection coverage =
    hosts with successful, sufficiently fresh direct collection results
    / total hosts in scope

Tracing completeness =
    hosts sufficiently fresh, with successful direct collection
    and completed required identity tracing
    / total hosts in scope
```

In the three-host example, if `asset-023` and `asset-024` succeed on direct collection while `asset-025` fails, direct collection coverage is `2/3`. If `asset-023` has one un-traced group while `asset-024` is complete, tracing completeness is `1/3` under the definitions above.

Count of direct members, count of groups, and count of expanded accounts are distinct metrics. Deduplicate by identifier when counting accounts, while preserving multiple grant paths to support revocation and investigation.

Additional metrics can include owner-assigned rate, PAM-management verification rate, unresolved SID count, and data age. These metrics must state denominators and unverified counts, avoiding inflating rates by excluding hard-to-collect records.

## 12. Evidence and Acceptance Testing

Evidence should connect the scope catalog, collector run, target host, necessary raw data, normalized records, and conclusions. Store observation timestamps, source, tool version, tracing status, and reasons for missing data.

Admin lists and group relationships are sensitive infrastructure and identity data. Collect only needed fields, control viewer/editor access, and set retention periods. Do not let discovery outputs become a store for credentials or unrelated personal data.

### Practice Exercise

Design an inventory for the three hosts in the scenario above. Create sample records for a local account, a domain group, and an unreachable host; use no real credentials. Then explain how to link a domain group member's privilege path to the right host and how to prove data freshness.

### Acceptance Matrix on an Authorized Lab Environment

| Test case | Expected result |
|---|---|
| `Administrators` group displayed in another language | Still identified accurately by appropriate SID |
| Renamed RID 500 account | Identified from local account source, independent of name |
| Domain account directly in admin group | Recorded with authoritative domain and identifier |
| Domain group with nested members | Relationship path saved or unresolved point clearly indicated |
| Two hosts with same-named accounts | Not merged into a single local identity |
| Unresolvable SID | SID and error preserved; not auto-classified orphaned or deleted |
| Collector access denied or timeout | Reported as failed/unverified, not returned as clean |
| Endpoint collection succeeds but group tracing fails | Direct collection status and tracing completeness kept separate |
| Stale data beyond freshness limit | Marked stale, observation timestamp not falsely refreshed |
| Account renamed only | Not misreported as identity deletion plus creation |
| Domain group member changed, endpoint unchanged | Impact detected on privilege paths across affected hosts |
| Account already has a vault object | Mapping still verified and least privilege not assumed |
| Host is a domain controller | Routed to separate collection and interpretation flow |
| Compare group before and after discovery | Zero membership changes caused by collection task |

Discovery results are useful when they pinpoint which identity receives administrative privileges on which host, through which path, at what verification level, and at what specific time. Unknowns must be retained as work items so subsequent PAM governance steps rest on fuller evidence.
