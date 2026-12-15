# Testing Break-Glass

## 1. Objectives of Break-Glass Testing in PAM

Break-glass is a pre-designed and pre-approved emergency privileged access mechanism used when normal access paths cannot handle an incident. For example, the identity provider is down, yet operations still must restore a critical service using a scoped emergency account.

In Privileged Access Management (PAM), break-glass testing must answer two questions simultaneously:

1. Can designated responders obtain the exact required privileges when expected dependencies are failing?
2. Can the organization control activation, usage, monitoring, and revocation of those privileges?

Simply logging in successfully with a backup admin account does not prove the break-glass mechanism works completely. A test must cover the full lifecycle:

**Declare incident → verify authority → activate → perform recovery action → end access → rotate credential when needed → verify safe state.**

Results must prove both recoverability and control. Being able to log in without knowing who used the account, without restricting target access, or without revoking the session remains a control failure.

After this lesson, learners will be able to:

- Identify assumptions and dependencies of a break-glass path.
- Build test cases for both legitimate usage and misuse.
- Design bounded fault injection with clear stop criteria.
- Measure access recovery time using meaningful milestones.
- Verify evidence and revocation of credentials, sessions, and temporary rights.
- Distinguish emergency-path availability failures from security or evidence failures.

Examples in this lesson use a product-neutral model. Account names, systems, durations, and thresholds are illustrative data for drill environments.

## 2. Precisely Identifying the Mechanism Under Test

### 2.1. A Backup Account Alone Does Not Make Break-Glass

An emergency account is only one component. A complete mechanism also includes:

- Which conditions permit activation.
- Who has authority to declare an emergency.
- Who holds credentials, tokens, keys, or secret media.
- How to verify the requester when regular identity channels are down.
- Which privileges are granted, on which systems, and for how long.
- How to attribute sessions to individuals, even when targets use a shared account.
- Notification channels and evidence storage when part of monitoring is disrupted.
- How to terminate, rotate credentials, disable temporary rights, and reconcile post-incident.

Tests must align with the approved design. If the organization has not defined how to access when the IdP fails, testers must not invent an authentication bypass and call it break-glass.

### 2.2. Distinguishing Emergency Paths

| Emergency Path Type | Example | Dependencies to Test | What Must Be Proven |
|---|---|---|---|
| Through still-working PAM | Emergency credential checkout with separate policy | PAM, credential vault, network to PAM, required independent verification | Does not accidentally depend on the component simulated as failed |
| Controlled offline credential storage | Sealed physical media handed over per procedure | Custodians, storage location, decryption capability, reader device, target rights | Reachable and usable by the right person while preserving audit trail |
| Local account on target | Recovery account on a management host | Management network or console, local credential, login policy | Logs in during designed failure and holds no out-of-scope privileges |
| Time-bound emergency privilege | Activate a prepared recovery role | Entitlement service, identity source, expiration mechanism | Grants and revokes exact privilege, including when sessions are open |

Do not assume one path solves every outage. A path surviving IdP failure may still depend on DNS, management networks, time services, or media custodians.

### 2.3. Scenario Scope Must Be Specific

"All systems are down" is not a controllable test case description. Be explicit:

> In the lab, the IdP for administrative accounts is unreachable from operator workstations. Management network to targets and consoles still work. The break-glass path is designed not to require that IdP. Two emergency credential custodians can communicate via an independent drill channel.

This specification distinguishes three outcomes:

- Emergency path works per design.
- Design contains a hidden dependency.
- Test exceeded conditions the mechanism committed to support.

The third outcome must be reported as a design gap or missing commitment scope; never mask it by changing assumptions mid-test.

## 3. Defining Control Objectives and Pass Criteria

### 3.1. Positive and Negative Objectives

Positive objectives are what authorized people must be able to do. For example: on-call staff can restore a lab service using the exact emergency account within the allowed window.

Negative objectives are what must be blocked. For example: someone not on the custodian list cannot retrieve the credential; machine A's emergency account cannot access machine B; credentials rotated after the drill cannot open new login sessions.

Include both in the plan. A highly available mechanism allowing any on-call staff to wield unrestricted privileges does not meet PAM requirements.

### 3.2. Sample Criteria Set

Suppose an organization defines these criteria for a lab drill:

| Code | Criterion | Verification Method |
|---|---|---|
| BG-01 | Activation carries unique incident or drill ID | Cross-check request, activation decision, and session |
| BG-02 | Right requester and verifier per design | Check identities and verification trail on independent channel |
| BG-03 | Credentials do not appear in routine evidence | Inspect sample logs, screenshots, and evidence packages before handoff |
| BG-04 | Access path works when specified dependency fails | Perform approved fault injection and end-to-end check |
| BG-05 | Privileges suffice only for defined recovery actions | Run permitted action and a safe negative probe |
| BG-06 | Session attributable to executor | Correlate request ID, credential recipient, target, and session ID |
| BG-07 | Minimum evidence exists even during incident | Inspect local sources or backup channels per design |
| BG-08 | Emergency privilege termination verified on target | Inspect sessions, tokens, memberships, and related credentials |
| BG-09 | Normal access path verified before closing drill | Test required access and operations over normal path |
| BG-10 | No unmanaged residual changes remain | Compare configurations and exception lists post-test |

These codes are lesson naming conventions, not a mandatory standard.

If setting a threshold like "10 minutes to valid access", clarify it is an organization-specific target. Specify start time, end time, drill conditions, and which intervals are counted.

### 3.3. Do Not Collapse All Outcomes into a Single PASS

A test may yield mixed outcomes:

- **Availability:** login and recovery succeeded.
- **Privilege scope:** passed, unable to access out-of-scope resources.
- **Traceability:** failed because session could not be linked to credential recipient.
- **Revocation:** failed because old session retained privileges after account lock.

The overall result must not be recorded as PASS if a mandatory criterion fails. Accepting residual risk requires an authorized decision-maker with defined scope and remediation deadline; testers never alter criteria to make a report pass.

## 4. Preparing the Environment and Drill Roles

### 4.1. Prefer Recoverable Representative Environments

Start with a lab or test environment simulating critical dependencies:

- A target machine hosting a synthetic service.
- A normal operational account.
- A scoped emergency account or role.
- One normal access path and one emergency path.
- Log collection channels, clocks, and evidence storage.
- Fault configurations toggleable and reversible per plan.

The lab must resemble real design closely enough on points affecting conclusions. For instance, if the real emergency path uses a dedicated console, testing only SSH in the lab does not prove reachability to that console.

Production testing, if required, needs its own approved scope, change window, system owners, stop conditions, and recovery plan. Never extrapolate lab drill permission into permission to disrupt shared IdP, PAM, or networks.

### 4.2. Clear Role Assignment

| Role | Responsibility in Test |
|---|---|
| Coordinator | Drives scenario, signals start, monitors stop conditions |
| Access requester | Presents incident, confirms scope, executes recovery action |
| Verifier or second custodian | Checks authority per designed mechanism |
| Target system owner | Confirms permitted actions and service status |
| Observer | Records timestamps, detects deviations, protects result independence |
| Evidence manager | Collects, sets permissions, checks integrity, archives records |
| Config restorer | Removes fault injection and reconciles configuration post-test |

One person may wear multiple hats when policy allows, if explicitly documented. If criteria require two independent individuals, one person driving two accounts does not satisfy that criterion.

### 4.3. Pre-Drill Checks

Before starting, confirm:

1. Asset scope and recovery actions are locked in.
2. Emergency account exists, has an owner, and is not used as a routine automation account.
3. All drill credentials, keys, or tokens are authorized test material.
4. Backup communication channels work when primary channels are down.
5. Fault injection affects only approved scope.
6. Personnel and tools with sufficient rights exist to remove fault injection.
7. Drills are distinguishable from real incidents.
8. Stop conditions and decision-makers are communicated.

Preparation must not defeat test objectives. If measuring ability to locate the right runbook under emergency conditions, do not hand the on-call engineer all exact paths and credentials right before starting the timer and treat that as representative.

## 5. Mapping Break-Glass Path Dependencies

A small map helps uncover dependency loops:

```mermaid
flowchart TD
    O[Designated operator] --> C[Emergency verification channel]
    C --> K[Custodians and credential retrieval medium]
    K --> W[Admin workstation]
    W --> N[Console or management network]
    N --> T[Account or role on target]
    T --> R[Bounded recovery action]
    C --> E[Activation evidence]
    T --> L[Session logs and evidence]
    L --> E
    R --> X[Revocation and reconciliation]
```

Along each edge, list real components and supported failure modes. Useful questions include:

- Does retrieving the offline password require logging into the exact IdP that is down?
- Is the decryption file stored in the exact unreachable vault?
- Does the token holder need a VPN depending on the lost authentication mechanism?
- Does the target system accept the emergency account when directory connectivity is interrupted?
- Does the admin workstation require DNS or certificates unavailable in the failure mode?
- Can the runbook be read if the internal documentation portal is down?
- Is the channel to reach verifiers inside the same failure domain?
- Can sessions be revoked from an independent admin path or only from the failed PAM?

Example of a dependency loop:

> The runbook requires fetching the decryption key from the vault. The vault requires SSO. SSO is the exact component simulated as lost. The emergency credential exists yet cannot be used in this scenario.

Tests must flag that design flaw at credential retrieval. Never copy the key elsewhere to push forward while ignoring the gap.

For offline storage, inspect both accessibility and security: media storage location, decryption key location, custodians, seal status, readability, and handoff workflow. Never photograph credential contents into evidence to prove successful opening.

## 6. Test Scenario Matrix

Each scenario must state failed components, surviving components, and expected results. Run only scenarios matching approved design.

| Scenario | Execution in Lab Scope | Expected Outcome |
|---|---|---|
| Valid activation during healthy state | Run drill with test ID | Correct authority, scope, and evidence; emergency right not used as shortcut |
| Admin IdP disrupted | Block planned lab dependency | Path designed to tolerate IdP failure still works |
| PAM or vault disrupted | Cut access to selected lab component | Independent path usable if committed by design; note if out of scope |
| SIEM disconnected | Cut lab stream to central collector | Minimum evidence stored per design and reconciled on recovery |
| One custodian unavailable | Use approved backup list and contact channel | Proper substitution workflow; two-person rule not silently dropped |
| Unauthorized person requests | Submit simulated request via test identity | Denied; audit trail and alert per policy |
| Wrong credential or unusable media | Use prepared faulty test data | Error recognized, right handling branch taken, no lockout-inducing retries |
| Account locked or disabled | Use lab account in set state | Clearly detected and handled via approved recovery mechanism |
| Out-of-scope access | Attempt harmless action on ungranted target | Blocked with appropriate evidence |
| Time limit expires while session open | Hold lab session past cutoff | Verify real revocation, not merely reading config timeout |
| Credential changed post-use | Attempt one fresh login with old credential in lab | Denied; new credential secured and verified |
| Normal service returns | Restore dependency and perform failback | Normal path works, emergency path closed in clean state |

Losing SIEM does not implicitly allow dropping all monitoring. If policy requires an active recorder to grant access, expected behavior when the recorder fails may be denial or switching to another approved path. If design permits temporary local evidence, specify protection, capacity, and sync deadline requirements.

Combined failures should be added based on risk. For instance, losing IdP plus internal chat may be a realistic failure domain; losing all consoles, custodians, and networks simultaneously presents a different recovery problem.

## 7. Detailed Test Case: IdP Unreachable

### 7.1. Context

The enterprise has lab host `pam-lab-db-01` running a sample service. Normal admin paths use SSO via the lab IdP. The emergency path uses local account `bg-lab-recovery`, accessed via the lab management console with defined recovery-only privileges.

The emergency account's credential is stored via an approved offline mechanism involving two people for retrieval and handoff. Requester verification uses a drill channel independent of the lab IdP. These are assumptions for this example, not default configurations for every PAM.

The operational goal is solely restarting the stopped sample service and checking the lab endpoint. No data changes, no extra accounts created, and no privileges granted on other systems.

### 7.2. Entry Conditions

- Drill ID `EX-BG-008` and test case ID `BG-IDP-01` exist.
- Target host and lab console are healthy.
- Test executor uses designated admin device.
- Sample service has a known initial state and clear rollback method.
- Verifier, custodians, and observer are assigned.
- Time thresholds, action list, and mandatory evidence are approved.
- Method to clear lab IdP connectivity fault via an IdP-independent path is verified.
- No real incident competes for drill accounts or resources.

### 7.3. Steps and Checkpoints

| Step | Action | Required Observation |
|---|---|---|
| 1 | Record baseline state and start test | Timestamp, coordinator, service status, existing sessions |
| 2 | Enable fault injection for lab IdP | Scoped precisely, change logged, removal method ready |
| 3 | Verify normal path fails with expected error | Do not confuse target network loss with IdP failure |
| 4 | On-call engineer declares emergency need | Test ID, asset, action, duration, justification |
| 5 | Verify authority via backup mechanism | Requester and verifier independently identified per design |
| 6 | Retrieve and hand off credential | Custody trail recorded, no credential values logged |
| 7 | Open console session to exact target host | Operator identity, target account, session ID, timestamp |
| 8 | Execute permitted recovery action | Sample service runs with independent health check |
| 9 | Execute safe negative probe | No permissions on out-of-scope resources |
| 10 | Restore lab IdP and check normal path | Normal path performs required admin operations |
| 11 | End emergency access and handle credential | Sessions, tokens, temporary rights, credentials handled per design |
| 12 | Reconcile and close test | Evidence complete, residual changes resolved or valid exception filed |

In step 3, perform only the minimum attempts needed to prove the failure. Avoid failed-login loops that could lock accounts or skew results.

In step 9, choose a harmless test resource authorized by its owner. Never run destructive actions, read sensitive data, or touch real out-of-scope systems to "test permissions".

### 7.4. Stop Criteria

Stop the drill and transition to recovery procedures when:

- Fault injection impacts assets outside the approved list.
- Ability to recover via prepared admin paths is lost.
- Signs show a test credential leaked to unauthorized people.
- Unable to verify who is receiving or using privileges.
- An intended action exceeds approved scope.
- A real incident occurs causing resource contention.
- Critical evidence or state becomes too unreliable to evaluate.

After stopping, still revoke granted privileges and safely revert changes. "Stop test" does not mean abandoning open sessions or leaving fault injections active.

## 8. Testing Privileges, Time Limits, and Existing Sessions

### 8.1. Checking Effective Target Privileges

Do not just read roles in PAM. Verify what permissions the account or session actually holds on the target system.

A configuration might list restricted rights while the account belongs to another privileged group. Conversely, PAM permissions might look right while local policy prevents the account from performing recovery.

Verification checks should include:

- Permitted recovery action completes.
- An out-of-scope action is denied.
- No persistent out-of-design privileges are created.
- No unplanned accounts or keys are added.
- Privileges do not auto-expand when policy-checking components fail.

If the target forces broad permissions for recovery, document that limitation and test approved compensating controls, such as target host scope, dedicated console, dual custody, duration, monitoring, and reconciliation. Never label broad rights "least privilege" simply because it is an emergency account.

### 8.2. Distinguishing Expiration Types

A test may encounter several expiration boundaries:

- Window allowed for activation or checkout.
- Expiration of temporary roles or memberships.
- Expiration of credentials, certificates, or tokens.
- Maximum session duration.
- Deadline to retain and backfill evidence.

These milestones are not interchangeable. Credential expiration may block new authentication without ending open sessions. Removing membership also does not guarantee every session updates permissions immediately. Changing a password does not prove all existing tokens or connections lost validity.

Therefore test separately:

1. Past the deadline, are new session requests denied?
2. Can open sessions still execute privileged actions?
3. Is there a session termination or effective-privilege revocation mechanism matching the target?
4. If revocation has not succeeded yet, does the system detect and escalate?

Pass criteria must rely on observed behavior and actual capabilities of each platform.

### 8.3. Disconnection During Revocation

If the PAM controller sends a revoke command yet the target system does not respond, never rely solely on "request accepted" to conclude revocation succeeded.

Test outcomes must distinguish:

- Revocation request sent.
- Acknowledgment received from intermediary.
- Verified on target that privilege or session is no longer active.

If the target cannot be checked yet, appropriate status is unverified or pending, with an assigned owner and planned control actions. Never mark PASS based on revocation intent.

## 9. Evidence and Accountability

### 9.1. Minimum Evidence Package

An evidence package for the test may include:

| Category | Content to Retain |
|---|---|
| Approval | Test ID, scope, runbook version, authorized personnel |
| Baseline state | Assets, dependencies, accounts, pre-drill sessions |
| Fault injection | Fault type, scope, start time, removal time |
| Activation | Requester, verifier, justification, duration |
| Custody | Who retrieved and handed off access media, timestamps, seal IDs if any |
| Usage | Target, account, session ID, actions, recovery outcome |
| Negative | Invalid requests or out-of-scope actions with denial outcomes |
| Closure | Session closure, privilege revocation, credential change, target verification |
| Reconciliation | Gaps, clock skew, exceptions, owners, status |

Do not include passwords, MFA seeds, recovery codes, or private keys in routine evidence packages. If screenshots or logs accidentally capture secrets, apply credential exposure handling and protect evidence per procedure; never merely blur an image and assume the underlying credential stays safe.

### 9.2. Linking Real People to Shared Target Accounts

An emergency account on the target might not carry a personal name. Then a log saying "`bg-lab-recovery` logged in" is insufficient to know who was at the keyboard.

A correlation chain is required, for example:

> On-call engineer A → request EX-BG-008 → verification by B → handoff record CUST-017 → console session S-204 → account bg-lab-recovery → recovery action.

If the credential can be used simultaneously by multiple people outside controlled flows, accountability degrades. Tests must identify that issue and check policy on concurrent use, observation methods, and post-use credential rotation.

### 9.3. When Central Log Collection Is Down

If design allows bounded operation when central log collectors are down, test these items in the lab:

- Local logs genuinely write and have sufficient capacity.
- Emergency users cannot silently alter or delete all evidence under designed protections.
- Independent secondary storage or an observer exists when required.
- Post-recovery backfill preserves ordering and correlation IDs within design capabilities.
- Reconcilers can see the time gap of missing central evidence.
- Temporary storage exhaustion is detected and handled per policy.

Never intentionally delete real logs to test detection in a test lacking authorization for that action. Use synthetic data and separate log sources to simulate missing records.

A checksum helps detect changes against a recorded copy, yet a checksum alone does not prove log contents are accurate, complete, or originated from a trusted source. Protect log sources, access controls, collection timestamps, and chain of custody.

### 9.4. Handling Time and Clock Skew

Explicitly note timezones or use consistent UTC timestamps in evidence. Check skew across operator workstations, targets, consoles, and log collectors.

If sources diverge, record observed skew and correlation methods. Never alter original timestamps to make a timeline look cleaner.

When drilling time-service outages, criteria must specify how event ordering and measurement confidence are determined. If exact timing cannot be measured, report that limitation instead of presenting confident-looking second counts.

## 10. Measuring Access Recovery Time

### 10.1. Name Milestones Before Running

For example:

- `t0`: on-call engineer begins declaring break-glass need.
- `t1`: authority verified.
- `t2`: emergency credential or privilege ready for use.
- `t3`: valid privileged session opened to exact target.
- `t4`: recovery action completed and verified.
- `t5`: normal path verified operational.
- `t6`: revocation and post-use verification completed.

From there, calculate:

```text
Verification time     = t1 - t0
Retrieval time        = t2 - t1
Session open time     = t3 - t2
Time to access        = t3 - t0
Sample recovery time  = t4 - t0
Privilege close time  = t6 - t5
```

"Time to access" and "service recovery time" are two distinct measurements. Neither automatically represents overall business service RTO, which also depends on business continuity scope and definitions.

### 10.2. Timeline Example

| Milestone | Illustrative Timestamp |
|---|---|
| t0 | 09:00:00 UTC |
| t1 | 09:02:10 UTC |
| t2 | 09:04:00 UTC |
| t3 | 09:05:20 UTC |
| t4 | 09:07:40 UTC |
| t5 | 09:12:00 UTC |
| t6 | 09:16:30 UTC |

Results:

- Valid access achieved after 5 minutes 20 seconds.
- Sample recovery completed after 7 minutes 40 seconds.
- Privilege closure completed after normal path ready: 4 minutes 30 seconds.

If the organization targets access within 10 minutes, the first metric passes. However, the overall test may still fail if the old credential can open new sessions or handoff evidence is missing.

Do not report only averages across multiple test runs. Retain failed runs, aborted runs, and edge conditions; one failure to reach a custodian during a night shift can matter more than many fast daytime runs.

## 11. Revocation, Credential Replacement, and Failback

### 11.1. Verify Normal Path Before Closing Emergency Path

An SSO login screen appearing is insufficient to conclude recovery. Authorized staff must test access to the exact target and execute an appropriate administrative operation.

Afterward, close the emergency path following runbook order. In real incidents, deciding whether to keep or end a recovery session depends on incident state and risk; tests must follow the approved decision with time tracking and owners.

### 11.2. Check Every Residual Category

A post-use reconciliation checklist should include:

1. Related console, SSH, RDP, or application admin sessions.
2. Issued temporary tokens, certificates, tickets, or privileges.
3. Memberships or policies modified for recovery.
4. Credentials disclosed to operators.
5. Backup credentials stored in vaults or offline media.
6. Temporary copies, clipboards, or secret-bearing files on test devices.
7. Network rules, monitoring exemptions, and fault-injection configs.
8. Sample data or services whose state changed.

Never assume changing a password resolves every item on this list.

### 11.3. Verifying New and Old Credentials

After replacing credentials per design:

- Confirm the new credential updated properly in managed storage.
- Verify usability of the new credential via a controlled check.
- Attempt one fresh login with the old credential in the lab if required by plan and safe against unintended lockouts.
- Check old sessions separately.
- Record results and how emergency media is sealed, handed over, or updated for next use.

If credential replacement fails at the target while the vault updated to the new value, the break-glass path may be broken for next use. Tests must catch this desynchronized state and escalate; never mark complete simply because a rotation job was invoked.

For non-password mechanisms, apply equivalent principles to keys, certificates, tokens, or devices. Verify invalidation and actual usability per credential type.

### 11.4. Testing Restore from Backup

A system restore can bring back old credentials, memberships, or account states. In a separate lab scenario, check:

- Does restore bring back revoked emergency credentials?
- Are vault and target still synchronized?
- Does post-restore procedure rotate or reconcile affected credentials?
- Is the offline copy held in custody still the valid version?

This is a dependency between break-glass and backup/recovery. Never run a production restore merely to add an unapproved check.

## 12. Test Case Templates and State Models

### 12.1. Illustrative Test Case Profile

The JSON template below describes only the test. It contains no secrets and is not a specific PAM product's config.

```json
{
  "testId": "BG-IDP-01",
  "exerciseId": "EX-BG-008",
  "environment": "isolated-lab",
  "target": "pam-lab-db-01",
  "scenario": "admin-idp-unreachable",
  "survivingDependencies": [
    "lab-management-console",
    "approved-offline-credential-custody",
    "independent-exercise-verification-channel"
  ],
  "allowedActions": [
    "restart-sample-service",
    "check-sample-health"
  ],
  "requiredChecks": [
    "activation-authorized",
    "credential-custody-recorded",
    "session-attributed",
    "out-of-scope-action-denied",
    "normal-access-restored",
    "emergency-session-closed",
    "old-credential-rejected-for-new-login",
    "post-test-state-reconciled"
  ],
  "timingTarget": {
    "metric": "authorized-session-opened-minus-request-started",
    "maximumSeconds": 600
  },
  "secretValuesIncluded": false
}
```

From this profile, observers must know what to measure and what evidence to collect. Never use a tester-entered "success=true" field to replace full verification checks.

### 12.2. State Model to Prevent Premature Test Closure

```text
READY
  → REQUESTED
  → AUTHORIZED
  → ACCESS_ACTIVE
  → RECOVERY_VERIFIED
  → NORMAL_ACCESS_VERIFIED
  → REVOCATION_PENDING
  → POST_STATE_VERIFIED
  → CLOSED
```

Some failure branches:

```text
REQUESTED → DENIED
ACCESS_ACTIVE → TEST_STOPPED → REVOCATION_PENDING
REVOCATION_PENDING → REVOCATION_UNVERIFIED
POST_STATE_VERIFIED → EVIDENCE_INCOMPLETE
```

This model is a test tracking tool, not a way to auto-grant real privileges. If evidence is missing or revocation is unverified, do not transition to CLOSED with PASS.

Illustrative evaluation logic:

```text
function evaluateTest(observations, criteria):
    if observations.scopeExceeded:
        return STOPPED

    if observations.revocationUnverified:
        return INCOMPLETE

    if observations.missingRequiredEvidence:
        return INCOMPLETE

    for criterion in criteria.required:
        if observations.resultOf(criterion) != PASS:
            return FAIL

    return PASS
```

In real tracking implementations, protect the integrity of observations and locked-in criteria lists. Testers should not be able to flip mandatory results from FAIL to PASS without leaving an audit trail.

## 13. Common Mistakes When Testing Break-Glass

| Mistake | Why Conclusions Are Unreliable | Redesign Approach |
|---|---|---|
| Logging in only when all dependencies are healthy | Does not prove fault tolerance | Run appropriate dependency-loss scenarios in lab |
| Using the broken IdP for emergency verification | Dependency loop exists | Test approved independent verification mechanism |
| Skipping verifier to test faster | Alters the exact control needing verification | Measure real workflow timing or clearly label limited technical check |
| Using system-wide admin account for every test | Does not prove privilege scope | Provision scenario-scoped rights and add negative probes |
| Calling password change "full revocation" | Old sessions or tokens may remain valid | Check sessions and effective privileges on target |
| Screenshotting secrets into minutes | Creates unmanaged credential storage | Store reference IDs and verification outcomes only |
| Treating missing logs as normal in emergencies | Loses accountability | Check minimum evidence channels and approved limits |
| Leaving fault injection active | Leaves fault configs behind for next run | Maintain rollback checklist and independent verifier |
| Dropping failed runs from metrics | Cosmetics metrics and hides recovery gaps | Report all runs with causes and conditions |
| Stopping once service comes back online | Misses residual privileges and disclosed credentials | Complete revocation, vault sync, and reconciliation |
| Using overly simple test secrets | Misses retrieval, entry, and usage realities | Use representative test credentials protected like secrets |
| Applying one schedule to all assets | Ignores criticality and dependency changes | Schedule by risk and retest after material changes |

Test frequency must be determined by the organization based on criticality, operational needs, and applicable policy. Changes to IdP, MFA methods, management network topology, custodians, rotation procedures, or consoles can invalidate old test results.

## 14. Practical Exercise

### 14.1. Designing a Test

In a lab with an application server and sample service, design an emergency access path for an unreachable admin IdP scenario.

Submit a plan containing:

- Asset scope and recovery operations.
- Dependencies simulated as failed vs. surviving dependencies.
- Roles of requester, verifier, custodians, and observer.
- Two positive criteria and at least three negative criteria.
- Timing milestones and illustrative thresholds with explanations.
- Stop conditions and fault-injection removal steps.
- Secret-free evidence list.
- Verification checks for revocation, credentials, and post-test state.

A real PAM system is not required to complete the design portion. Handoff workflows and privilege mechanisms can be simulated in an isolated environment, while explicitly flagging simulated parts.

### 14.2. Analyzing an Unsatisfactory Outcome

A team reports:

> Emergency session opened after 4 minutes. Lab service came back up. Password changed. Old console session was not closed because the tester assumed password change sufficed. SIEM received no logs, and no backup record exists of who retrieved the credential.

Conclude per objective:

- Access availability: positive evidence exists, compare against timing milestones.
- Service recovery: requires health-check evidence, not verbal confirmation alone.
- Revocation: failed or unverified because the old session was neither checked nor handled.
- Accountability: insufficient evidence of credential retrieval.
- Overall outcome: cannot PASS under criteria requiring revocation and traceability.

Next actions are handling the open session, ensuring emergency credentials and paths are in proper state, preserving current evidence, documenting gaps, fixing procedures, and retesting failed parts. Never alter timestamps or backfill minutes as though recorded during the drill.

### 14.3. Self-Check Questions

1. Should your break-glass path require the same IdP as your normal path?
2. If the primary custodian is unreachable, what backup branch is approved?
3. Why must role expiration and session termination be verified separately?
4. When PAM reports sending a revoke command yet the target has not responded, what state should be recorded?
5. How do you link an operator to a shared emergency account?
6. When SIEM is disrupted, where does minimum evidence still come from?
7. After rotation, which probe proves the vault and target did not desynchronize credentials?
8. How can a backup restore cause revoked credentials to reappear?
9. Where does time-to-access measurement begin and end?
10. What must be completed before closing the test?

## 15. Key Takeaways

Break-glass testing exercises the full emergency privileged access lifecycle, from activation authority to post-use state. Login capability is only one checkpoint in that lifecycle.

A valuable test requires specific failure scenarios, representative environments, explicit privilege scopes, negative probes, correlatable evidence, and locked-in timing measurements. Closure must verify credentials, sessions, tokens, temporary rights, and residual configuration against actual target behavior.

An emergency path is ready for its next real use only when both service recovery and access-control restoration have been verified.
