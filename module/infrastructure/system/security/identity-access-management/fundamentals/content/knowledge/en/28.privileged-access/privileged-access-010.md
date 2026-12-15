# Emergency Access: Break-Glass Access When Normal Administrative Paths Fail

## 1. What Problem Does Emergency Access Solve?

**Emergency access** is pre-prepared access capability enabling responsible personnel to handle a severe situation when normal access paths or administrative workflows cannot meet recovery needs. In privileged access management, this concept is commonly called **break-glass access**.

For example, an organization uses SSO to administer production systems. A login policy change causes all administrators to be denied access. Fixing the policy requires signing in, yet the broken policy blocks login. Emergency access establishes a recovery path designed not to share that same circular dependency.

The goal is not to open an uncontrolled administrative gate. The goal is to maintain intentional recovery capability, with identified principals, appropriate permissions, protected authentication mechanisms, usage trails, and a workflow to restore the system to normal state.

Emergency access also does not mean every incident requires a special account. If normal administrative paths still work and suffice for the task, using standard permissions or time-limited just-enough permissions usually preserves clearer control boundaries.

## 2. Distinguishing from Other Forms of Privileged Access

| Form | Purpose | Example |
|---|---|---|
| Daily administrative access | Perform operational duties via regular workflow | Checking configuration of an assigned service |
| Just-in-time privilege | Activate permissions when needed, within specific scope and duration | Receiving production maintenance permissions for a handling window |
| Emergency access | Maintain response capability when normal paths or mechanisms cannot handle a severe situation | Restoring authentication configuration locking administrators out |
| Unmanaged shared account | Lacks clear principals and usage lifecycle | Admin password passed around in a chat group for anyone who needs it |

Emergency access may use temporary permissions, dedicated credentials, or a prepared recovery account. However, if the emergency activation mechanism depends entirely on the very system that is down, it may fail to achieve recovery.

For instance, a workflow requiring approval in an admin portal using the broken SSO may fail to activate. Usage conditions and appropriate acceptance paths must be designed beforehand rather than waiting for an incident to improvise skipping steps.

## 3. Identifying Scenarios to Support

An emergency access design must start from concrete failure scenarios. One backup account cannot be claimed to resolve every type of incident.

| Scenario | Recovery capability needed | Limits to consider |
|---|---|---|
| Identity provider or SSO federation unavailable | Authenticate via a prepared path independent of the same point of failure | Target resource must still operate and accept that mechanism |
| Misconfigured sign-in policy | An identity or admin path able to fix the policy within defined scope | Overly broad exceptions can become uncontrolled access paths |
| Administrator loses authentication factor | Ability to use backup factors or controlled recovery workflow | Do not base recovery solely on unverified identity claims |
| JIT or privilege approval system fails | Pre-prepared response method to carry out urgent duties | Do not turn outages into an excuse to grant broad rights to everyone |
| Signs of administrative account compromise | Response path with a trust anchor not jointly compromised | Another account in the same compromised environment may be unsafe |
| Target infrastructure or entire service region down | Appropriate infrastructure recovery plan | Backup credentials do not restart a halted service by themselves |

These cases help determine which access paths must be independent, which resources require administration, and which limits must be documented. Designing for an SSO outage is not automatically designing for a scenario where the entire administrative environment is compromised.

## 4. Avoiding Circular Dependencies in Recovery Paths

### 4.1. Independent at the Right Failure Point

Suppose administrators must fetch emergency credentials from a secrets vault. If logging into that vault also requires the same downed SSO, the credentials exist yet cannot be retrieved when needed.

Another circular dependency is recovery documentation stored solely inside an internal portal that administrative accounts cannot reach. Similarly, backup authentication devices may not help if no assigned person can access them within the required timeframe.

```mermaid
flowchart TD
    A[Normal administration] --> B[SSO and standard policies]
    B --> C[System needing recovery]
    D[Assigned responder] --> E[Protected emergency factor]
    E --> F[Tested emergency admin path]
    F --> C
    F --> G[Usage logging and monitoring]
    C --> H[Verify recovery and close temporary rights]
```

The diagram shows two logical paths. Real independence must be checked at each dependency: authentication, credential store, devices, network, DNS, target resources, and documentation accessibility.

### 4.2. Independence Does Not Mean Dropping All Controls

An emergency path may need different handling from a policy that is currently the failure point, yet that does not eliminate authentication or authorization. If an exception must be made, document precisely which condition, which principal, which resource, and why protection goals remain met.

For example, avoiding dependence on an SSO mechanism does not mean accepting a weak password. A separate authentication mechanism suited to the recovery path with managed backup factors can be used. Every choice must be tested in the failure scenario it was designed to support.

### 4.3. Document Unremovable Dependencies

A backup administrative path may still share the same infrastructure provider or target resource. This does not automatically make the design useless, yet you must document which incidents it resolves and which it does not.

An account in the same system should not be described as "completely independent" merely because it uses a different login screen.

## 5. Emergency Identities and Authentication Factors

### 5.1. Identities Must Have Purpose and Ownership

An emergency identity must register its purpose, managed resources, owning team, and individuals responsible for usage or custody. Do not use this identity for email, web browsing, or routine daily operations if those activities fall outside recovery design.

Separating from daily work gives usage events clear meaning. If an emergency account appears across thousands of routine tasks, an anomalous use becomes hard to spot.

### 5.2. Protecting Credentials and Backup Factors

Authentication factors may be keys, certificates, hardware authenticators, or secrets appropriate to the platform. Protect both resistance to unauthorized use and retrievability when needed.

Questions that must be answered are:

- Who can access the emergency factors?
- How do they prove authority and identity during a failure scenario?
- If the primary custodian is unavailable, who can respond?
- If the primary factor is lost or damaged, where is the backup factor?
- How are checkout, return, or replacement recorded?

If using offline storage, encryption helps only if decryption keys can also be reached through a secure workflow when an incident strikes. Placing credentials and the sole mechanism to unlock them behind the very failed system merely moves the circular dependency elsewhere.

### 5.3. Individual Accountability

Individual accounts per responder help separate usage trails. In some architectures, recovery credentials are assets retrieved via a controlled checkout mechanism. In those cases, link the credential retrieval, user, administrative session, and resource events.

Logs showing only a shared account name do not by themselves identify who performed each action. External management mechanisms can supplement trails, yet never claim accountability precision that actual data does not provide.

## 6. Granting Sufficient Permissions to Recover

Emergency privileges must suffice to resolve the identified scenario. If an account only has read-config permissions, it cannot fix a policy locking out all administrators. Conversely, login-recovery permissions do not necessarily require ability to read all business data.

Analyze permissions using these questions:

1. Which components or policies must be editable to recover?
2. Which administrative resources must be reachable during the failure scenario?
3. Can permissions be scoped by environment, resource, or operation?
4. Which permissions can create credentials, identities, or long-lived access paths?
5. Who can modify the emergency path itself and its monitoring mechanisms?

Some platforms may require broad privileges to execute recovery. In those cases, acknowledge the permission scope and protect the usage path proportionately. Do not label a role "recovery-only" if its actual permissions still cover full system administration.

Permission duration and readiness of the emergency path must also be distinguished. Automatically disabling every emergency account before an incident can destroy the recovery path if no independent activation remains. Conversely, keeping an account standing by with broad permissions creates risk that must be explicitly governed. Balance depends on the failure model and platform capabilities, not a simplistic "always disable" or "always grant admin" rule.

## 7. Usage Conditions and Decision Authority

Procedures should be prepared while systems operate normally, with criteria clear enough for on-call staff to decide during emergencies.

Example criteria may include: severe incident impacting administration or critical services; normal paths unable to meet recovery timelines; user on the designated roster; actions within defined response scope.

If the workflow requires a second person's acceptance, define how to contact them and record the decision when messaging, ticketing, or SSO systems may be down. If policy lets authorized on-call personnel activate immediately in certain situations, conditions and post-event logging obligations must be defined beforehand.

Do not place an unexecutable acceptance step as a hard prerequisite and assume everyone will figure out how to bypass it. Nor let users simply enter a string `emergency=true` to receive emergency privileges.

Usage justification must explain the situation and objective, though it need not require creating an online ticket beforehand if the ticketing system itself is a broken dependency. In that case, an accepted alternative recording method must capture timestamp, decision maker, and action scope to backfill once systems return.

## 8. Lifecycle of an Emergency Access Use

| Phase | Objective | Required output |
|---|---|---|
| Scenario identification | Determine why normal paths do not meet needs | Incident description and recovery goal |
| Activation or factor retrieval | Deliver access capability to authorized responder | Trail of user and issued factor |
| Authentication | Prove identity via emergency path | Reconcilable login or session-open event |
| Recovery execution | Make only changes needed for the objective | Action trail and outcomes at resources |
| Verification | Test normal path and related functions | Evidence of recovery and remaining limits |
| End of usage | Stop permissions, sessions, or credentials per design | No unintended lingering temporary access paths |
| Post-incident review | Account for actions and improve response capability | Report, factor updates, and workflow updates as needed |

These phases are a governance model, not state names in a product. One usage may involve multiple people and multiple systems, yet must preserve links among activation decision, executing principal, and performed actions.

## 9. Example: Sign-In Policy Locks Out All Administrators

### 9.1. Scenario

After a configuration change, all administrators are denied access to the production management portal. The on-call team determines target resources still operate, yet normal login paths are unusable.

Backup design includes a tested emergency authentication path for this incident class. The on-call responder holds a factor stored independently of the downed SSO and holds permissions to fix the exact configuration needed for recovery per system capabilities.

### 9.2. Activation

The responder logs the incident, invokes response authority per policy, and retrieves the emergency factor via the prepared mechanism. Usage generates monitoring events or an alternative trail if online monitoring channels are impaired.

The responder authenticates via the emergency path, double-checking the exact affected environment and configuration. The account may carry very high privileges, so verifying resource targets and understanding needed changes remain vital during emergencies.

### 9.3. Recovery and Confirmation

The responder makes the necessary change to restore the login path, then tests with an appropriate standard administrative account. If the initial change is suspected to be attacker-induced, recovery must simultaneously investigate root cause and intrusion scope; never simply revert one value and declare the incident closed.

One successful login with the emergency account proves only that the backup path works. It does not prove the normal path is fixed. Likewise, a screen message stating settings were saved does not replace verifying the policy takes effect as intended.

### 9.4. Termination

Once normal paths function, the responder closes the emergency session and handles credentials or temporary permissions per design. Changes, timestamps, actors, and results are reconciled in the report. Backup factors must be restored to appropriate readiness for the next response.

This example illustrates a workflow, not operational instructions for a specific platform, nor does it represent a real handled incident.

## 10. Ending Permissions and Re-Preparing Response Capability

After use, separate three objects: granted temporary permissions, existing sessions, and long-term emergency authentication factors.

### 10.1. Temporary Permissions or Grants

If the response created temporary role assignments or grants, terminate them per defined mechanism and verify effectiveness at relevant points. An orchestration record transitioning to closed does not by itself prove resources deny the permissions.

### 10.2. Sessions, Tokens, and Connections

Changing passwords or storing away authentication devices does not necessarily invalidate already-issued tokens or open sessions immediately. Behavior depends on authentication mechanisms, lifetimes, revocation, caches, and session policies of each resource.

If goals require zero remaining active emergency sessions, an appropriate termination or verification method is needed. Background jobs or changes created during the session can also persist after the session closes; review them according to job content.

### 10.3. Credentials and Backup Factors

Credentials disclosed to users or potentially copied must be handled per credential type and policy: replaced, rotated, revoked, or custody re-verified. Not every factor type needs the exact same post-use operation.

After replacing factors, confirm the new factor works and storage locations are updated. Deleting all old factors before confirming the new one can strip the organization of its recovery path for the next incident.

Re-enabling or maintaining the emergency path must also not restore temporary permissions generated during the incident intact. Distinguish long-term readiness configuration from permissions granted solely for the concluded response.

## 11. Monitoring and Auditing Must Function Under Failure Conditions

Usage of emergency identities should be clearly recognizable events. Observable events may include credential retrieval, successful or failed logins, authentication factor changes, permission changes, and edits to the emergency path's own policies.

Useful audit info includes:

```text
event: emergency_access_use
incident_id: INC-318
operator: responder-17
emergency_principal: recovery-admin-prod
target: production-identity-management
purpose: restore_normal_admin_sign_in
session_id: session-862
normal_access_verification: recorded_separately
credential_recovery_actions: recorded_separately
```

This is a conceptual example, not a product schema. Full tokens, passwords, or private keys do not need to be logged. Data should suffice to correlate user, decision, session, and actions without creating another credential leak source.

Alerting channels can also be a point of failure. If alerts go solely to a system requiring the same SSO to read, visibility during an SSO outage is impaired. Designs must define alternative notification or evidence-storage mechanisms suited to selected scenarios.

When central logging systems are unavailable, never silently treat requests as not needing records. Policy must specify handling, where evidence can be kept, and how to reconcile afterward. These measures must be prepared ahead of time, because during an incident you may lack conditions to redesign audit pipelines.

People able to exercise privileges may also be able to affect some logs. Therefore, evidence storage, read/write permissions, and tamper detection must fit the trust model rather than relying solely on a file fully managed by the operator themselves.

## 12. Testing Readiness

An untested emergency path can fail due to expired credentials, disabled accounts, broken devices, departed custodians, or network changes.

Testing needs managed scope and execution to confirm response readiness without causing unintended real outages. You do not need to deliberately break production SSO to test every component in every check.

| Check area | Question needing an answer |
|---|---|
| Identity and status | Are the emergency account or mechanism still aligned with purpose and ready? |
| Factor accessibility | Can assigned personnel retrieve and use factors when normal paths fail? |
| Authentication | Is the backup mechanism actually accepted by target resources? |
| Recovery permissions | Are permissions sufficient for needed work, and are any limits unclear? |
| Dependencies | Do credential vaults, docs, devices, or approval channels loop back to the failure point? |
| Monitoring | Is usage and modification detected or logged as expected? |
| Termination | Are post-use sessions, grants, and factors handled properly? |
| People and docs | Are contacts, alternatives, and runbooks up to date? |

Major changes to IdP, access policies, authentication factors, or operations teams can invalidate old design assumptions. Retest affected portions and record results rather than assuming one past test remains valid forever.

## 13. Common Mistakes

| Mistake | Consequence | Better approach |
|---|---|---|
| Backup credentials only retrievable via the SSO needing recovery | Unreachable during the target incident | Check and eliminate exact circular dependencies |
| Using emergency accounts for daily work | Increases exposure surface and obscures unusual usage | Separate purpose and monitor every use |
| Granting exemptions to every policy | Creates an overly broad uncontrolled admin path | Define narrow exemptions per failure scenario |
| Single custodian holding sole factor | Unable to respond when person or factor is unavailable | Prepare managed backup custodians and factors |
| Workflow mandates routing through broken approval system | Emergency path blocked by the same incident | Prepare alternative conditions and acceptance ahead of time |
| Testing only that emergency login succeeds | Does not prove sufficient permissions or normal path recovery | Verify recovery objectives and actual effectiveness |
| Locking away credentials and assuming all sessions closed | Misses still-active tokens, connections, or grants | Handle access layers separately and verify |
| Rotating credentials without testing retrieval or new usage | Loses recovery path in next incident | Confirm and update readiness state after changes |
| Treating every operational error as reason for break-glass | Emergency path gradually becomes routine practice | Use clear criteria and review usage causes |

## 14. Key Takeaways

Emergency access maintains recovery capability when normal administrative paths fail to meet severe situations. Its value lies in preparing for the right failure model, avoiding circular dependencies, and keeping response permissions controlled.

A complete design must connect responder identity, authentication factors, privilege scope, usage conditions, monitoring, and access termination. After each use or major change, reconfirm response readiness so the emergency path remains usable when needed without becoming a forgotten privileged backdoor.
