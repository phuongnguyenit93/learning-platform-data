# Revoke local admin

## 1. Revoking local admin means revoking the ability to use privileges

A technician was granted administrative privileges on a workstation for 30 minutes to install a driver. Upon expiration, the system removed the account from the Administrators group and marked the request complete. However, an already-elevated PowerShell window stayed open; a scheduled task created under the SYSTEM account also kept running.

In this situation, a change to **group membership** occurred, yet concluding "the user can no longer exercise administrative privileges" lacks sufficient evidence.

In Endpoint PAM, **revoke local admin** is the process of terminating a granted administrative privilege on an endpoint while also addressing remaining privilege usage paths within the defined scope. That process can include:

- Ending a JIT grant or temporary elevation privilege.
- Removing direct membership or updating privilege-granting groups via the authoritative management source.
- Preventing policies, tasks, or management systems from unintentionally re-granting privileges.
- Handling logon sessions, tokens, and processes still holding privileges.
- Invalidating or rotating credentials when those credentials fall within the revocation scope.
- Verifying and retaining evidence of the actual state on the endpoint.

This lesson focuses on **revoking an existing privilege**. Defining the valid local administrator list is the foundation; revocation must also handle expiration timing, impact scope, and actual runtime state.

### After this lesson, you can

1. Distinguish revoking membership, grants, credentials, and active privilege-using sessions.
2. Build a revocation plan with owner, scope, duration, and completion criteria.
3. Explain the difference between configuration changes and live tokens.
4. Orchestrate revocation across online, offline, or suspected-compromised endpoints.
5. Design evidence to avoid reporting completion merely upon sending a command.
6. Reduce the risk of privileges being re-granted by policies or automated tasks.

## 2. Identifying the exact target to revoke

"Revoke An's admin rights" is insufficient for execution. One person can use multiple accounts; one account can be granted privileges by multiple mechanisms across multiple machines.

Describe a grant with sufficiently clear attributes:

| Attribute | Question to answer |
| --- | --- |
| Subject | Which account or group received privileges? Which SID or stable identifier? |
| Endpoint | Which machine, tenant/site, and device identifier? |
| Capability | Full local admin, app-based elevation, or a specific operation? |
| Grant source | JIT, directory group, endpoint policy, direct operation, or exception? |
| Grant identifier | Which grant request or lease created the privilege? |
| Validity | When did privileges start and when do they expire? |
| Owner | Who is accountable for the privilege, endpoint, and exception decisions? |
| Revocation condition | Timeout, early completion, role change, offboarding, violation, or incident? |

Mock data example:

```yaml
grant_id: jit-ep-2026-0142
subject:
  principal_id: 'S-1-5-21-111111111-222222222-333333333-1107'
  display_name: 'EXAMPLE\an.support'
target:
  device_id: device-7b38
  hostname: WS-FIN-042
capability: local_administrator
source: endpoint_pam_jit
reason: install_approved_driver
expires_at: '2026-11-27T10:00:00+07:00'
revoke_mode: normal_expiry
owner: endpoint_operations
```

Identifiers from management systems must be cross-checked against the actual endpoint before making changes. Never use display names alone as the revocation key: two accounts across two domains can share a name; a deleted and recreated account can keep the same name while carrying a different identifier.

Hostnames can also be reused after reimaging a machine. Recording both device identifier and principal identifier helps prevent mistaken revocations.

## 3. Four layers to inspect

### 3.1. Entitlement: who is eligible to receive privileges?

Entitlement is the condition permitting a principal to use or request privileges. Examples:

- A user belongs to a directory group assigned as local administrator.
- Policy lets a support group request elevation.
- An operations team may check out local administrative accounts.

Revoking entitlement can block new requests, yet does not prove already-issued grants or open sessions have ended.

### 3.2. Grant: which specific privilege was issued?

A grant is a specific issuance: a JIT lease, temporary membership, or application elevation instance.

If only local membership on the machine is deleted while the central grant stays active, an agent or policy can re-add membership. Conversely, if only the server-side grant closes while the endpoint has not received the change, privileges may still remain on the machine.

Revocation must update the issuing source and enforcement status on the endpoint per the solution's design. With application-based elevation, there may be no Administrators membership to remove; revoke that exact lease or elevation mechanism instead.

### 3.3. Runtime: which privileges remain in tokens or processes?

On Windows, an access token describes the security context of a process or thread, including identities, groups, and privileges. Tokens are created at logon and used when the system checks access. See [Microsoft Learn: Access tokens](https://learn.microsoft.com/en-us/windows/win32/secauthz/access-tokens).

The operational consequence is that existing tokens must be checked separately. Removing membership does not retroactively modify all already-created tokens. An elevated process started before revocation can continue holding privileges.

On Linux, processes also carry active identity and group information. Updating group databases does not automatically turn an already-open root shell into an unprivileged shell.

Distinguish:

- Current privilege-granting configuration.
- Fresh logon sessions after configuration has applied.
- Sessions or processes already existing before the change.

### 3.4. Credentials and persistence traces

If a user knows a shared local administrator password, removing their personal account's membership does not invalidate that password.

If a privileged session created another account, service, or scheduled task, privileges can be exercised through the new object. Those changes must be reviewed against grant scope and endpoint trustworthiness.

Not every JIT expiration requires forensic investigation. However, when compromise is suspected, checking the Administrators group alone is insufficient to conclude the endpoint is safe.

## 4. Choosing revocation intensity by reason

| Scenario | Objective | Actions to consider |
| --- | --- | --- |
| Normal JIT expiration | Stop privilege usage after approved window | Close grant, remove privilege, handle runtime per policy, verify |
| Early task completion | End privileges no longer needed | Revoke ahead of deadline, confirm work and related sessions |
| Role transfer | Remove legacy privilege paths | Revoke entitlements, open grants, and related exceptions |
| Offboarding or suspension | Prevent former user from continuing to use privileges | Combine identity lifecycle, sessions, credentials, and endpoints |
| Credential compromised | Block compromised auth path | Revoke/rotate credential, block new grants, handle sessions |
| Suspected endpoint compromise | Contain usage and persistence | Coordinate incident response, isolate appropriately, collect evidence, rebuild trust |

Normal expiration may include advance notices and a finite wrap-up grace period if defined by policy. Incident-driven revocation may require immediate activity termination.

Do not let the subject being revoked extend privileges indefinitely. Extensions must be separate decisions with justification and a new expiration time; never quietly edit grant expirations to mask overruns.

## 5. Prerequisites

### 5.1. Valid backup administrative path exists

Before revoking what might be the last administrative access path, confirm a controlled administrative fallback remains, such as a vault-managed recovery account or a tested break-glass mechanism.

Backup paths must have an owner, access controls, and usage trails. Never create secret admin accounts for the convenience of revocation operations.

### 5.2. Know the authoritative configuration source

Membership on endpoints may be managed by GPO, MDM, configuration tools, PAM agents, scripts, or automated tasks. Know which system determines the final state.

For instance, a member removal succeeding at 09:00 can be undone by a legacy policy re-adding it at 09:05. Durable revocation requires fixing the grant path at the appropriate source, then syncing and verifying.

### 5.3. Assess business dependencies

Users may have configured tasks under personal accounts or installed services using credentials they know. Document and migrate dependencies to valid mechanisms.

Do not preserve personal privileges indefinitely because a background task relies on them. Nor should you kill batches of unowned services during routine expiration waves. Business and operational owners must have a remediation plan with clear deadlines.

### 5.4. Predefine runtime handling

Policy must answer:

- Are new elevated sessions blocked immediately upon grant expiration?
- Are open sessions closed immediately, or is there a task wrap-up period?
- Are sign-out, reboot, or other enforcement actions mandatory?
- Who decides exceptions when work is at a sensitive stage?
- Past what threshold must overdue revocation alerts fire?

Specific capabilities depend on product and operating system. Do not assume an agent can revoke every token merely because the UI has a Revoke button.

## 6. Verifiable revocation procedure

### Step 1 — Record pre-change state

Collect minimum data for reconciliation:

- Related grant and ticket.
- Subject, endpoint, privilege source, and expiration time.
- Membership or policy currently granting privileges.
- Known active sessions and privileged processes within scope.
- Endpoint online status and last check-in time.
- Approved recovery path.

Never write passwords, private keys, or authentication tokens into revocation logs.

### Step 2 — Prevent new issuance or re-granting

Close the grant or mark revoked at the authoritative source. For role changes, adjust corresponding entitlements. Check extension requests, overlapping grants, and policies that could re-grant the same privilege.

If multiple valid grants exist for the same principal on the same machine, decide clearly whether revoking one grant or the entire capability. Deleting shared membership without checking remaining active grants can disrupt another approved authorization.

Good design maintains relationships between actual capabilities and valid grants, rather than treating every group add/remove as an independent originless operation.

### Step 3 — Apply changes to the endpoint

Execute actions matching the privilege source:

- Remove direct membership created by the grant.
- Adjust indirect granting groups or policies within exact scope.
- Revoke application-based elevation leases.
- Block credential checkout or adjust vault access when that is the relevant path.

Do not wipe the entire Administrators membership to revoke one user. Do not remove an organization-wide support group from thousands of machines because one member needs revocation on one endpoint.

### Step 4 — Handle runtime

Per policy, choose to terminate related sessions, stop identified processes, require sign-out, or perform a controlled reboot.

Stopping one process does not mean every child process, service, or task it created was found. Know the coverage of the mechanism in use.

Rebooting can help clear tokens of old interactive sessions, yet does not automatically delete scheduled tasks, services, or accounts created for persistence. Therefore, a reboot is not complete proof of a clean endpoint in compromise scenarios.

### Step 5 — Handle credentials when needed

If credentials were exposed, checked out, or remain an unintended authentication path, invalidate or rotate within the approved scope.

Local administrator password managers, such as LAPS, handle password management/rotation. Changing a password does not automatically revoke all previously created tokens or sessions. Credential rotation and runtime handling solve different parts of the problem.

### Step 6 — Verify management source and endpoint

Two types of evidence are needed:

1. **Management source:** grant is inactive, desired state is accurate, no unintended new grant paths remain in scope.
2. **Endpoint:** changes applied, relevant runtime handled per policy, post-revocation checks pass.

If the endpoint has not received the command, you can conclude only "revocation requested," not "revoked on endpoint."

### Step 7 — Close the record

Record request, enforcement, and verification timestamps separately. Mark complete only when mandatory conditions all pass.

If exceptions remain, state the exception, owner, mitigations, and resolution deadline. Do not use a success status to hide an admin session still open.

## 7. Windows illustration: removing the exact direct membership

This example illustrates locating the group by SID, selecting one direct member by SID, and previewing removal. It does not handle nested groups, centralized policies, central grants, or tokens.

This example requires Windows with the `Microsoft.PowerShell.LocalAccounts` module and an appropriate administrative session. On 64-bit Windows, use 64-bit PowerShell because the module is unavailable in 32-bit PowerShell processes. Syntax and module limits are described in [Remove-LocalGroupMember](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.localaccounts/remove-localgroupmember).

```powershell
# Run only on an endpoint whose identity has been cross-checked.
# Replace mock SID with the SID from the approved grant record.
$principalSid = 'S-1-5-21-111111111-222222222-333333333-1107'

$adminGroup = Get-LocalGroup -SID 'S-1-5-32-544' -ErrorAction Stop
$membersBefore = @(
    Get-LocalGroupMember -Group $adminGroup -ErrorAction Stop
)

$targetMember = @(
    $membersBefore | Where-Object {
        $_.SID.Value -eq $principalSid
    }
)

if ($targetMember.Count -eq 0) {
    Write-Output 'No matching direct membership found.'
    Write-Output 'Check indirect privileges and policies.'
}
elseif ($targetMember.Count -ne 1) {
    throw 'Non-unique result; stopping to verify identity.'
}
else {
    $targetMember |
        Select-Object Name, SID, ObjectClass, PrincipalSource

    # Preview only, does not alter membership yet.
    $previewParameters = @{
        Group       = $adminGroup
        Member      = $targetMember[0]
        WhatIf      = $true
        ErrorAction = 'Stop'
    }
    Remove-LocalGroupMember @previewParameters
}
```

SID `S-1-5-32-544` identifies the built-in Administrators group, avoiding language-dependent group names. `Get-LocalGroup` supports selecting groups by SID; see [Get-LocalGroup documentation](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.localaccounts/get-localgroup).

After verifying endpoint, subject, privilege source, and recovery path, the execution step inside an approved workflow can be:

```powershell
# Uses variables from the inspection step above, in the same execution session.
if ($targetMember.Count -ne 1) {
    throw 'Exact single direct member to remove is not identified.'
}

$removeParameters = @{
    Group       = $adminGroup
    Member      = $targetMember[0]
    Confirm     = $true
    ErrorAction = 'Stop'
}
Remove-LocalGroupMember @removeParameters

$membersAfter = @(
    Get-LocalGroupMember -Group $adminGroup -ErrorAction Stop
)

$stillDirectMember = @(
    $membersAfter | Where-Object {
        $_.SID.Value -eq $principalSid
    }
).Count -gt 0

if ($stillDirectMember) {
    throw 'Direct membership still exists after operation.'
}

Write-Output 'DIRECT_MEMBERSHIP_REMOVAL_VERIFIED'
```

Note: `-Confirm` can be declined by the operator; only the readback step reveals whether membership remains or is gone. Do not treat cmdlet completion as the sole evidence.

`DIRECT_MEMBERSHIP_REMOVAL_VERIFIED` only means that direct membership was not seen during readback. It does not prove the principal lacks privileges via another group or lacks privileged tokens.

`Get-LocalGroupMember` returns direct members of a local group; it is not a tool to infer all effective permissions. See [Get-LocalGroupMember documentation](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.localaccounts/get-localgroupmember).

If group enumeration fails, log a verification error. Never use error suppression to turn a failed query into an empty list and report success.

### Privileges via indirect groups

Suppose Administrators contains `EXAMPLE\Endpoint-Support`, and An belongs to that group:

- Not seeing An's account in the direct list is expected.
- Removing An's direct membership, if any, still leaves the group privilege path intact.
- Changing a directory group requires assessing other endpoints and services using that group.
- Policy can re-add the support group if removed only locally on the machine.

Tracing privilege-granting paths must follow the actual identity model and policies.

### Token verification

In a fresh session per testing procedures, inspect the token:

```powershell
whoami
whoami /groups
whoami /priv
```

Do not use a previously open window as sole evidence for post-revocation state. When inspecting the Administrators SID in the token, also check group attributes; a filtered UAC token may display the group in a `deny-only` state.

Microsoft describes differences between standard tokens, admin tokens, and elevation behavior in [How User Account Control works](https://learn.microsoft.com/en-us/windows/security/application-security/application-control/user-account-control/how-it-works). Thus, a test must inspect both tokens and elevation paths, not just app UIs.

A UAC prompt asking for credentials does not prove the user is still an admin: other admin credentials entered may belong to another principal. Evidence must state who was actually authenticated.

Use only administrative test operations designed for labs or authorized environments; never test by disabling protections or altering business data.

## 8. Linux comparison: sudo and root sessions

On Linux, administrative privileges can come from groups like `sudo` or `wheel`, sudoers rules, identity providers, or other authorization mechanisms. Group names and configs depend on the system.

The following commands assist inspection, not complete revocation procedures:

```bash
id example-user
getent group sudo
getent group wheel

# Administrative privileges may be required to view another user's permissions.
sudo -l -U example-user
```

Distinguish:

- `id example-user` queries identity info per current resolution mechanisms; it does not list credentials of all running processes.
- Group member lists do not replace checking all sudo rules.
- Removing a user from a group does not delete sudo rules granted directly to them.
- Previously opened root shells still need handling.
- Clearing sudo authentication caches does not drop privileges of processes already running as root.

Sudoers changes must go through configuration workflows and syntax checks with appropriate tools, such as `visudo`, before treating the new config as valid.

Fresh sessions and appropriate privilege checks help verify state after changes. If identity providers or policies use caches, know refresh conditions and convergence times; do not assume directory changes take effect instantly on all machines.

## 9. Offline endpoints: queued vs. enforced

A grant expires at 10:00, yet the laptop lost network at 09:50. The console marks the grant closed; the laptop may not have received the membership removal command yet.

Track states separately:

```mermaid
stateDiagram-v2
    [*] --> Active
    Active --> RevocationRequested: Expiration or revocation decision
    RevocationRequested --> PendingEndpoint: Endpoint unreachable
    PendingEndpoint --> Applied: Endpoint enforces
    RevocationRequested --> Applied: Endpoint is online
    Applied --> Verified: Evidence meets requirements
    Applied --> VerificationFailed: Check failed
    VerificationFailed --> RevocationRequested: Remediate and retry
    Verified --> Closed: Save record
```

State names are illustrative. The key is never merging `RevocationRequested`, `Applied`, and `Verified`.

Offline revocation design must answer:

1. Does the grant have a designed and tested local expiration mechanism?
2. Without connectivity, are new grants permitted?
3. Which time source and component can expiration reliably trust?
4. What signals fire if the agent stops, policy is edited, or the clock is tampered with?
5. Which resources are restricted when an overdue-revocation endpoint reconnects?
6. Who handles machines failing to check in within the deadline?

A central TTL does not automatically enforce revocation on offline machines. Local expiration mechanisms must also be assessed for tamper resistance when the user currently holds full local admin.

If a machine is unverified, retain a pending state and backlog age. Do not use grant closure time as endpoint completion time.

## 10. Avoiding race conditions and privilege re-addition

### 10.1. Multiple grants relying on one membership

Grant A expires at 10:00; Grant B is valid until 11:00 for the same principal on the same machine. If revoking A deletes membership without considering B, the system can break another approved authorization.

Conversely, if membership is always kept whenever any grant trace exists, an uncleaned expired grant can preserve privileges indefinitely.

Compute the desired state from the set of genuinely active grants. Revoke actions must bind to grant ID or version to handle stale arriving requests correctly.

### 10.2. Old command arriving after a new grant

A laptop is offline during A's revocation. Later, Grant B is approved. When the machine comes online, the old command and new policy may arrive together.

The system must distinguish revoking A specifically, revoking the capability on the endpoint, and emergency-revoking all privileges in scope. A message saying only `"remove user X"` lacks context to decide right in all cases.

### 10.3. Safe repeatability

Revocation tasks may need retries. Retries must not remove extra unintended principals or overwrite valid new policies.

"Target membership is absent" can be a valid state for direct removal. However, the workflow completes only when grant, runtime, and verification layers also pass.

### 10.4. Conflicting configuration sources

If PAM removes privileges while GPO or MDM re-adds them, resolve the conflict at the authoritative source. Repeatedly running removal scripts can create an unpredictable grant/revoke oscillation loop.

After revocation, re-verify after an appropriate policy sync cycle. Wait times must reflect actual mechanisms rather than applying one number across all endpoints.

## 11. Evidence and completion criteria

A revocation record must show who was revoked, on which machine, why, when, what was checked, and what limitations remain.

Mock data example:

```json
{
  "revocationId": "revoke-2026-0271",
  "grantId": "jit-ep-2026-0142",
  "deviceId": "device-7b38",
  "principalId": "S-1-5-21-111111111-222222222-333333333-1107",
  "reason": "normal_expiry",
  "requestedAt": "2026-11-27T10:00:00+07:00",
  "appliedAt": "2026-11-27T10:00:18+07:00",
  "verifiedAt": "2026-11-27T10:01:02+07:00",
  "checks": {
    "grantInactive": "PASS",
    "directMembershipAbsent": "PASS",
    "indirectGrantPathsReviewed": "PASS",
    "runtimeHandledPerPolicy": "PASS",
    "freshSessionValidation": "PASS",
    "policyReapplicationCheck": "PASS"
  },
  "result": "VERIFIED",
  "evidenceRefs": [
    "evidence://revoke-2026-0271/endpoint-readback",
    "evidence://revoke-2026-0271/session-validation"
  ]
}
```

A `PASS` value is meaningful only when tied to an actual check, timestamp, evidence source, and clear scope. Do not pre-fill PASS because a command returned a successful exit code. If a check does not apply, record why; never turn "unknown" into "not applicable."

### Minimum criteria for normal revocation

- Target grant is inactive; no unintended re-granting mechanism remains in scope.
- Privilege configuration on the endpoint meets the desired state.
- Related direct and indirect grant paths have been reviewed.
- Runtime was handled per published policy for that grant type.
- Post-revocation checks passed, with timestamps and evidence.
- No mandatory steps remain in an unknown or unexecuted state.

In compromise scenarios, also satisfy incident response workflow criteria. "PAM grant revoked" does not equate to "endpoint is clean and safe to return to service."

### Operational metrics

| Metric | Meaning |
| --- | --- |
| Time from request to enforcement | Actual change speed on endpoint |
| Time from request to verification | Time to reach an evidenced conclusion |
| Endpoints pending revocation and age | Backlog from offline devices or agent errors |
| Privilege reappearance count | Sign of conflicting policies or unintended re-granting |
| Runtime verification error count | Gap between config and running sessions |
| Overdue exceptions | Privileges held past approved conditions |

When comparing endpoint and server times, know clock-sync quality. Timestamp skew can produce negative latencies or wrong event ordering.

## 12. Common mistakes

### Removing group member then closing ticket

**Problem:** re-grant paths, indirect privileges, or old tokens remain.

**Fix:** separate membership changes from completion criteria; verify privilege sources and runtime per policy.

### Disabling an account and assuming all sessions ended

**Problem:** account state and session lifecycle are not one single mechanism. Disabling's effect depends on authentication systems and connections; existing tokens or processes need separate evaluation.

**Fix:** combine identity lifecycle with session, credential, and endpoint handling.

### Changing password while ignoring open sessions

**Problem:** a new credential does not automatically destroy all old tokens.

**Fix:** address credential rotation and runtime termination separately.

### Removing privileges on the endpoint while forgetting policy

**Problem:** central configuration can restore privileges.

**Fix:** adjust the appropriate issuing source, monitor synchronization, and detect privilege reappearance.

### Treating offline machines as revoked

**Problem:** no evidence that actual privileges changed.

**Fix:** keep pending-endpoint status, manage backlog age, and apply appropriate access restrictions.

### Keeping privileges forever to avoid disrupting work

**Problem:** exceptions lose time bounds and defeat JIT.

**Fix:** migrate dependencies to valid mechanisms, renew via new decisions, and track deadlines.

### Rebooting and assuming compromise handling is done

**Problem:** persistence configurations can survive reboots.

**Fix:** coordinate investigation and trust recovery per incident response procedures.

## 13. Practice: finance department workstation

### Context

An was granted full local admin on `WS-FIN-042` from 09:30 to 10:00 to install an approved driver. At 09:55, An finished yet left an elevated terminal open.

A legacy policy also includes the support group in Administrators. The machine lost network at 09:58. At 10:00, the console closes the JIT grant, yet the agent has not responded.

### Analysis

There are three gaps:

1. **Connectivity:** unknown whether the endpoint applied revocation.
2. **Runtime:** the elevated terminal may continue carrying privileges.
3. **Other privilege source:** the support group may retain a privilege path for An.

The valid conclusion at 10:00 is "grant expired centrally; endpoint revocation pending verification."

### How to handle

- Record pending-endpoint status and handling deadline.
- Check whether An belongs to the policy-granted support group.
- Adjust the legacy grant path per owner and scope; avoid reckless wide-group removals.
- When the machine comes online, apply changes and receive readback.
- Handle the terminal/session per published expiration policy.
- Test a fresh session and re-check after policy synchronization.
- Close the record once no unintended privilege paths remain within verification scope.

If a new SYSTEM service outside the approved task is discovered, assess it under incident response; do not simply remove membership and ignore the service.

### Exercise

Build an evidence table with columns:

`Condition to meet | Evidence source | Timestamp | Outcome | Owner if unmet`.

The table must show grant state, endpoint state, indirect privileges, and runtime separately.

Add a variant: An holds Grant B valid until 10:30. Identify which capability revoking A alters, which membership still needs to remain, and what data must be stored so the old revocation does not break the new grant.

## 14. Self-check questions

**1. Command to remove from Administrators succeeded. Can the request be closed?**

Not yet. Check privilege-granting sources, indirect privileges, runtime per policy, and endpoint evidence.

**2. Does an old elevated terminal still working contradict the membership readback?**

No. Current membership and an already-existing process's token are different states.

**3. Why use principal ID instead of only account name?**

Names can collide or be reused. Stable identifiers match the exact grant recipient.

**4. How is a grant that expired while the endpoint was offline recorded?**

Record the grant as inactive centrally; endpoint enforcement and verification remain separate incomplete states.

**5. Why does password rotation not replace session handling?**

Passwords serve authentication; already-created tokens and processes have their own lifecycles.

**6. When must incident response be coordinated?**

When signs of credential compromise, unauthorized privilege usage, agent tampering, or persistence mechanisms outside approved scope appear.

## 15. Checklist for a revocation

- [ ] Cross-check grant, principal, and endpoint using appropriate identifiers.
- [ ] Determine reason and urgency level.
- [ ] Confirm a controlled backup administrative path exists.
- [ ] Check overlapping grants, indirect privileges, and policies that could re-grant.
- [ ] Revoke grant at the authoritative source.
- [ ] Apply changes to the endpoint and read back.
- [ ] Handle tokens, sessions, and processes per policy.
- [ ] Handle credentials if authentication paths requiring revocation remain.
- [ ] Verify a fresh session and policy synchronization behavior.
- [ ] Retain pending states for endpoints or checks lacking results.
- [ ] Save evidence, timestamps, owners, and conclusion limitations.
- [ ] Close complete only when all mandatory in-scope conditions pass.

A group removal command is an execution step. A complete revocation record must demonstrate the target privilege was removed at the issuing source and endpoint, runtime was handled per policy, and the conclusion is backed by clearly scoped evidence.
