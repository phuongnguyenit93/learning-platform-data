# Privilege Reconciliation with the Directory

In Privileged Access Management (PAM), an account list in a directory does not fully show who holds administrative privileges on servers, services, or cloud resources. Privileges can stem from nested groups, local groups, directly assigned roles, service identities, or sessions issued prior to configuration changes.

**Privilege reconciliation with the directory** is the process of correlating identity data and group memberships with approved privileges, PAM configurations, and observed permissions on target systems to detect discrepancies. Results must pinpoint which principal holds which privileges, where, from which source, and how to handle them.

In the **Discovery** chapter, reconciliation completes the privileged access inventory prior to applying least privilege, JIT/JEA, credential protection, session monitoring, and retaining evidence for audits and incident response. This activity must cover human admin accounts, service accounts, and identities used for sensitive infrastructure.

## 1. Reconciliation Differs from Copying Group Memberships

A directory can be an authoritative source for account identifiers and group memberships, yet is not automatically the sole authority determining valid privileges. A group existing in a directory does not prove every member was approved as an administrator.

Distinguish three questions:

1. **Who is the identity and what is its status?** E.g., is the account active, which unit does it belong to, is it human or service?
2. **What privileges is the identity authorized to hold?** Based on job role, approvals, task scope, and duration.
3. **What can the identity actually do?** Based on grant configuration, applicable conditions, and execution state on target systems.

Reconciliation only has meaning when these sources are linked accurately. Comparing only a PAM account list against a directory list can miss a local administrator never onboarded into PAM or a cloud role directly assigned outside expected admin groups.

| Source | Information typically provided | What not to automatically infer |
|---|---|---|
| HR or identity governance records | Employment status, department, manager, job lifecycle | Effective privileges on every resource |
| Directory | Account identifiers, groups, memberships, some status attributes | Every group member has valid privileged need |
| Approval or access governance system | Approved rights, approver, scope, duration, exceptions | Target configuration already matches decisions |
| PAM | Account mappings, access roles, JIT activations, sessions, managed credentials | Every access path goes through PAM |
| Target systems | Local groups, ACLs, role assignments, policies, active sessions | Which principal is the valid owner without identity correlation |

Authoritative source roles must be defined per attribute. For instance, the directory governs account state, service owners confirm service-account needs, and the approval system governs an admin grant's duration.

## 2. Defining Reconciliation Scope

Before collecting data, define directories, domains or tenants, privileged groups, server sets, service accounts, cloud resources, and privilege types in scope.

An initial scope can include:

- Directory admin groups and groups used to grant host administrative rights.
- Dedicated employee admin accounts and links to ordinary work accounts.
- Local groups or target roles receiving directory members.
- Service accounts, workload identities, and directly granted principals.
- Eligible privileges, active JIT grants, and emergency exceptions.

Record what went unobserved: unreachable servers, unintegrated tenants, unreadable groups, or resources returning incomplete policies. Missing data does not mean zero privilege.

Collectors should hold only read permissions needed for reconciliation. Do not grant directory admin, secret-value reads, or group-edit rights merely to generate reports. If actual target-action verification is needed, separate it from config collection and run within authorized scope.

## 3. Linking Principals Using Stable Identifiers

### 3.1. Avoid Joining by Name Alone

Usernames, UPNs, emails, and distinguished names can change. The same name can appear in two domains or be reused after account deletion.

Correlation keys should include source system and appropriate stable identifier. For Active Directory, you may need both `objectGUID` to track the directory object and SID to match permissions tied to security principals. For cloud directories, use tenant plus object ID or equivalent platform identifier.

Do not treat SIDs, GUIDs, and object IDs across different systems as directly interchangeable values. In synced or federated environments, managed mapping relationships backed by authoritative evidence are required.

| Case | Handling |
|---|---|
| Account renamed while object unchanged | Retain link by stable ID; update display name |
| Old account deleted and new account created with same name | Treat as new principal; never transfer old rights by name |
| Dedicated admin account for same employee | Store explicit ownership link to human profile |
| Principal from another domain or tenant | Keep source identifier and check relevant trust relationships |
| Unresolvable principal | Flag unverified; do not auto-conclude resigned or delete |

In Active Directory, `SIDHistory`, if present, must also be evaluated during privilege analysis per applicable mechanics. It is data that can affect privileges, not a reason to arbitrarily merge old SIDs onto a new account.

### 3.2. Separating Human and Machine Identities

A service account without an HR record is not necessarily orphaned. It may belong to a valid application needing a service owner, dependent workloads, purpose, privileges, and credential lifecycle.

Likewise, break-glass accounts may be designed not to be used daily. Reconcile against approved exceptions and emergency workflows rather than treating absence of recent logs as sufficient to revoke.

Ownership links should allow one person to hold multiple privileged accounts and one service to have multiple per-environment identities. Never force every account into a 1:1 join by email.

## 4. Resolving Privileges Across Groups and Scopes

### 4.1. Direct Members Are Not the Whole Picture

Example:

```text
Engineer admin account
    -> on-call group
    -> application admin group
    -> local Administrators group on APP-02
    -> OS administrative privileges on APP-02
```

A query reading only direct members of the final group may see only the application admin group name. To find human users, resolve membership layers supported by the platform and preserve the grant path.

During resolution, handle graph cycles, scope boundaries, and explicitly log unreadable edges. Never skip unresolved principals and report the privilege set as complete.

In Active Directory, do not treat the plain `memberOf` attribute as a complete list of all effective groups. It does not automatically reflect all transitive memberships or primary group membership the same way as standard membership links. Use resolution mechanisms matched to requirements and scope.

Group type, group scope, trusts, and resource placement also affect privilege propagation. A distribution group or nested relationship seen in the directory does not automatically create security privileges at every target.

### 4.2. Linking Directory Groups to Target Configurations

Membership in `APP-OPS` becomes server privileges only if target configuration maps that group to a local group, ACL, role, or equivalent mechanism. Discovery must verify the target linkage rather than guessing from group names.

Privileges can also be granted directly to users, service accounts, or local groups bypassing intended directory groups. Reconciling only standard paths leaves out-of-band grant paths hidden.

### 4.3. Inventorying Directory Administration Rights Too

Directories hold not just accounts, but permissions administering the directory itself. Permissions to edit privileged group members, alter credentials, or modify ACLs on sensitive objects can affect every system relying on the directory.

Review relevant delegated permissions in scope, not only familiarly named administrator groups. Impact depends on managed objects, permission types, and practical constraints.

## 5. Normalizing Privileges Before Comparing

Do not compare a list of directory group names against a list of target role names and treat differing names as drift. Map both into a model describing equivalent administrative capabilities.

A normalized privilege record can include:

| Component | Example content |
|---|---|
| Principal | Source identifier and admin account ID |
| Capability | View status, restart service, manage host, or modify grants |
| Resource | Identified server, service, vault, project, or asset group |
| Grant path | Direct group, nested group, direct assignment, or resource policy |
| Time | Start time, expiration, permitted schedule |
| Mode | Standing, eligible for activation, or active JIT |
| Conditions | Approval, endpoint, authentication context, and applicable limits |
| Evidence | Source, version, observation time, and data completeness |

This model structures reconciliation; it does not replace OS or cloud authorization evaluators. When computing effective privileges, accurately process policies, denies, inheritance scopes, and target platform conditions.

Keep three evidence layers distinct:

- **Grant configuration:** observed assignment, group membership, or ACL.
- **Verified access capability:** evaluation outcome from an appropriate mechanism for a specific action and context.
- **Occurred activity:** logs showing the principal executed an action during the observation window.

Zero observed activity does not mean zero privilege. Conversely, a standing assignment does not prove every action can execute if unchecked conditions or limits apply.

## 6. Comparing Approved vs. Observed Privileges

### 6.1. Two Required Datasets

**Approved privileges** describe desired state: which principal may do what, where, under which conditions and duration. Sources may include role catalogs, task approvals, and active exceptions.

**Observed privileges** describe state collected from directories, PAM, and target resources. This dataset must include freshness, coverage, and verification levels.

Conceptually:

```text
Excess privilege: capability exceeding currently valid approved scope.
Missing privilege: necessary approved capability absent at target.
Undetermined: missing mapping, missing policy, timestamp mismatch, or unchecked conditions.
```

This is not mere set subtraction between two lists. One broad permission at the target can cover several narrow approved rights while still leaving excess. An eligible assignment should also not be compared against active permissions as equivalent states.

### 6.2. Identifying Discrepancy Types

| Discrepancy type | Example | Verification direction |
|---|---|---|
| Unapproved privilege | User holds local admin on servers outside assigned set | Check grant path and latest valid decisions |
| Missing privilege | JIT approved, yet endpoint lacks assignment | Check activation, conditions, sync errors, and target state |
| Unrevoked privilege | Termination decision issued, yet assignment remains | Check timing, revocation mechanism, and remaining access |
| Unmapped principal | ACL holds unresolvable SID or object ID | Check identity source, trusts, deleted data, and coverage |
| Unclear owner | Powerful service account lacks confirmed custodian | Identify workload, operations unit, and need |
| Out-of-band grant path | User granted directly instead of via managed group | Check exceptions and rationale for direct grant |
| Overbroad scope | App group granted rights across entire production | Compare actual resources against approved set |
| Wrong grant mode | Need is JIT-only, yet privilege exists permanently | Check actual assignment grants and enforcement rules |

Do not conclude a principal is orphaned merely because the current query failed to resolve it. The account may originate from another directory, the collector may lack read rights, or reference data may be stale. Distinguish **unresolved**, **lacking confirmed owner**, and **verified no longer valid**.

A disabled account remaining in a powerful group signals a configuration and lifecycle cleanup item. However, separate ability to log in anew, stored grant configuration, and active sessions or credentials rather than collapsing them into one state.

### 6.3. Exceptions Also Need Scope and Expiration

Emergency accounts, transition work, or third-party support may hold valid exceptions. Exceptions should explicitly state principal, privileges, assets, accountable owner, rationale, expiration, and compensating controls.

Never drop excepted objects entirely from discovery. Continue tracking privileges and verifying exceptions have not expired, expanded, or shifted subjects.

## 7. Reconciling Under Changing Data Conditions

### 7.1. Never Assume Every Source Shares One Snapshot

Directories replicate across servers; cloud sync incurs latency; PAM and target systems follow distinct update schedules. One reconciliation run can read states from slightly different timestamps.

Each source should carry at least collection time, success status, read scope, errors, and version or event markers where supported. Without a global consistent snapshot, document that limit rather than implying absolute simultaneity.

When a new member appears in a directory yet has not reached a target, you can record a pending-propagation state if a valid change event exists within defined thresholds. That state requires a re-check deadline and escalation threshold; never let it persist indefinitely.

### 7.2. Evaluating JIT at the Exact Time

Before the activation window, a person may be eligible for a role without active rights. During the window, temporary assignments may be valid. After expiration, verify revocation at the enforcement point.

If you capture approvals at 10:00 and privileges at 10:10 while the JIT window ended at 10:05, time-blind comparison can draw wrong conclusions. Every finding must state which timestamp it reflects.

### 7.3. Group Revocation Does Not Equal Revoking All Sessions

Many systems embed rights or group claims inside tokens, tickets, login sessions, or established connections. Directory changes affect future authentications or evaluations without automatically killing all existing activity.

For example, an admin session logged in before group removal may retain privilege state per platform mechanics. In emergency revocations, check sessions, tokens, credentials, and connections alongside verifying the group list is clean.

Not every already-launched job automatically halts when its initiating permission expires. Processes must define which tasks complete, which must abort, and what evidence confirms target behavior.

## 8. An Operational Reconciliation Flow

The flow below illustrates evaluation steps, not a change-applying script:

```text
1. Lock scope and authoritative sources per attribute.
2. Collect directory, approvals, PAM, and target config with timestamps.
3. Log errors, missing pagination, and unobserved scopes.
4. Correlate principals via stable identifiers; retain unclear cases.
5. Resolve group paths, assignments, trusts, and resource scopes.
6. Normalize administrative capabilities, grant modes, and durations.
7. Compare using platform semantics, considering exceptions and timing.
8. Generate findings with evidence, confidence, and accountable owners.
9. Re-verify current authoritative sources prior to any change decision.
10. Post-remediation, re-collect and check remaining impact.
```

If a revocation occurred mid-reconciliation, never use stale approval data to automatically re-grant rights. Check the latest decision, version, and change reason. Reconciliation detects discrepancies; fixes must follow current governance intent.

## 9. Example: Valid JEA Rights Alongside Remaining Local Admin

Suppose admin account `minh-admin` maps to an active employee. Current tasks only allow checking status and restarting the payment service on `APP-02`, within a JIT window from 14:00 to 14:30.

Reconciliation at 14:10 observes:

| Source | Observed data |
|---|---|
| Directory | Account active, member of group enabling access to app endpoints |
| Approval | Only two actions on assigned service at `APP-02`, expiring 14:30 |
| PAM | Matching activation and session on `APP-02` |
| Endpoint `APP-02` | JEA role exposes exactly the approved functions |
| Server `APP-03` | Account directly added to local `Administrators` group |

Comparing only directory groups with PAM roles could look compliant. Reconciling target configurations exposes direct admin rights on `APP-03` outside collected approvals.

The finding must clearly state:

- Which identifier links the principal, not just the name `minh-admin`.
- Local group config on `APP-03` as the excess privilege source.
- Current decisions cover only `APP-02` and specific service actions.
- Whether a valid exception exists for `APP-03`; how complete the data is.
- Whether execution or login on `APP-03` was verified or only grant configuration.

Suppose at 14:35 the activation group is removed from the directory, yet the session on `APP-02` remains connected. An open connection alone does not prove the user can still execute privileged actions, yet warrants verifying endpoint expiration enforcement. Never mark revocation complete simply because the directory looks clean.

In remediation, address the local admin path on `APP-03` and session lifecycle on `APP-02` separately. Both paths differ in privilege source, owner, and fix.

## 10. Prioritizing and Handling Discrepancies

### 10.1. Prioritizing by Impact and Confidence

High-priority items typically include rights on sensitive production systems, ability to alter grants, accounts losing eligibility while retaining access paths, or privileges bypassing intended PAM controls.

Separate confidence from impact. An unresolved principal configured with system-wide admin may require urgent verification even before proving the subject is invalid.

| Finding | Remediation focus |
|---|---|
| Unapproved strong rights on sensitive assets | Quickly verify current state and coordinate with asset owner |
| Disabled account with active assignments or sessions | Inspect configs, sessions, and still-usable credentials |
| Group with unresolved members | Complete data collection; assess potential blast radius |
| Missing approved rights for operations | Verify cause and current decision before adding grants |
| Drift within valid propagation window | Time-bound monitoring, re-check, and escalate past threshold |

### 10.2. Never Turn Reconciliation Into Auto-Granting or Auto-Deletion

Before fixing a discrepancy, verify the latest evidence, legitimate business need, exceptions, and service dependencies. For supposedly missing privileges, check whether removal reflects a newer security decision.

For service accounts, removing groups or rotating credentials can disrupt multiple services. Know consuming apps, dependency updates, recovery validation, and error handling.

If credential compromise is suspected, editing group membership alone may fall short. Incident response must check rights, secrets, tokens, and sessions per actual mechanics while preserving evidence. Credential rotation must pair with updating legitimate consumers to prevent uncontrolled outages.

Post-remediation, re-collect relevant privilege paths and check alternate paths. Deleting a direct assignment fails if the principal retains identical rights via another group.

### 10.3. Finding Closure Criteria

Close a finding only with a clear decision and matching evidence. For example:

- Invalid privilege removed at grant source and verified at target as required.
- Sessions or credentials requiring revocation are handled, or residual exposure is evaluated and explicitly governed.
- Legitimate privilege confirmed by current approval with appropriate scope and duration.
- Exception approved by right authority with review date.
- Missing-data finding resolved with evidence, not merely dismissed.

Changing report status without re-checking actual state does not prove the discrepancy was fixed.

## 11. Retaining Reconciliation Evidence

Each finding needs enough data for another reviewer to reconstruct conclusions without relying on the collector operator's memory.

Store principal and owner IDs, scope, approved rights, observed rights, grant paths, activation status, and timestamps. Include data sources, policy versions or snapshots, successfully collected scopes, and unchecked conditions.

Remediation tracking also records reviewer, decision, change ticket, target outcome, and re-verification timestamp. If changes happen mid-processing, preserve version links to avoid applying stale evidence to new state.

Never put passwords, tokens, or secret values into reconciliation records. Identity, group, and privilege-map data still need protection because they reveal access paths to critical systems. Separate permissions to alter or delete evidence from roles under audit.

## 12. Validation Criteria and Sustaining Reconciliation

When building the process, test against scenarios with clear expected results. The table below suggests cases for lab environments or controlled datasets, not test results from a specific deployment.

| Scenario | Expected outcome |
|---|---|
| Account renamed while ID unchanged | Mapping and history preserved accurately |
| New account reuses old name | Does not inherit links or approvals by name |
| Privileges via nested or local groups | Full grant path linked or missing segment flagged |
| Primary group, trust, or external principal present | Not missed by a naive membership query |
| Service account without HR record | Classified by machine identity and service owner |
| Eligible privilege not yet activated | Not treated as active JIT access |
| Session opened prior to revocation | Remaining persistence evaluated after directory change |
| Collector errors or incomplete pagination | Incomplete result logged; never reported clean |
| Stale approval conflicts with newer revocation | Old state does not auto-regrant privileges |
| One path removed while another persists | Finding remains open while out-of-scope access stays |

Combine periodic reconciliation with change events for accounts, groups, assignments, and approvals per system capabilities. Run full reconciliations to catch missed events or accumulated mapping drift.

Useful metrics include percentage of assets observed successfully, count of unresolved principals, data age, count of unowned special privileges, time from revocation decision to target verification, and post-remediation recurrence rate.

Reconciliation proves valuable when it connects identity, grant intent, and actual access capability within an accurate time window. Directories are a core piece of that map; PAM must join them with approval systems, target configurations, credentials, and sessions to govern privileges end to end across their lifecycle.
