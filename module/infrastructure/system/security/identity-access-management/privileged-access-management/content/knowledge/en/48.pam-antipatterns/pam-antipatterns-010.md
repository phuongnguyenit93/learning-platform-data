# Not testing break-glass

## 1. The problem: an emergency plan that exists only on paper

An operations team created an emergency account, locked its credentials in a safe, and documented how to recover administrative access when the PAM system fails. Six months later, SSO goes down. The on-call engineer cannot open the docs because documentation requires SSO; the custodian holding backup authentication factors transferred departments; and the emergency account is blocked from logging in by a newly introduced policy. The team has an account, yet lacks a proven emergency access path.

That is the **not testing break-glass** anti-pattern: treating account creation, credential storage, or runbook approval as proof that the organization can exercise special privileges when normal administrative paths fail.

In Privileged Access Management, break-glass is a pre-prepared emergency access mechanism designed for scenarios where normal administrative paths cannot be used. This mechanism must simultaneously satisfy three requirements:

- Authorized personnel can obtain sufficient rights to execute defined recovery tasks.
- The organization detects and traces usage of those privileges.
- Afterward, access state returns to the defined secure baseline.

If you only test logging in, the team has tested only one slice of the workflow. Without testing privilege revocation or session closure, a drill itself can leave behind the very privileged path PAM aims to govern.

After this lesson, learners can identify weak test evidence, build a dependency-failure matrix, design scoped drills, and evaluate outcomes from incident declaration through emergency privilege closure.

## 2. How does break-glass differ from normal administrative access?

On normal administrative paths, someone authenticates via IdP, completes MFA, requests JIT access, gets approved, and opens a session via a PAM proxy. This chain enforces least privilege and time-bound rights. However, a component in that chain may itself be the system needing repair.

For instance, fixing IdP configuration requires signing in via the IdP; retrieving passwords to fix the vault requires opening the vault; approving JIT rights requires the failing service for the approver too. This is a circular dependency: recovery privileges can only be retrieved after the system is already recovered.

Break-glass addresses certain lockout scenarios via a separately engineered path. It does not automatically repair completely destroyed servers, replace backups, or guarantee recovery of lost data. Clearly define **which failure types**, for **which target systems**, under **which conditions** the mechanism covers.

| Attribute | Normal access | Break-glass access |
|---|---|---|
| Purpose | Day-to-day operations per workflow | Recovery when normal admin paths cannot satisfy needs |
| Activation | Routine authorization and session-open workflow | Emergency conditions, authority, and separate approved procedures |
| Privileges | Task-based roles, preferring JIT/JEA where fitting | Sufficient for recovery tasks; exception scope must be defined |
| Dependencies | Can rely on SSO, vault, approvals, and proxies | Avoids depending on the component being rescued in protected scenarios |
| Evidence | Normal logs and session monitoring | Activation proof, actual user, actions, closure, and control restoration |
| Post-use | Session ends or grant expires | Verify permissions, sessions, credentials, and monitoring per emergency design |

Some platforms require emergency accounts with standing privileges to avoid relying on role-activation mechanics. Other platforms can use incident-issued credentials or temporary rights. Do not apply a blanket rule like "all break-glass accounts must be disabled after use." Restore the **baseline state designed for that platform** and verify rescue readiness remains intact.

## 3. Why does this anti-pattern persist?

Break-glass is rarely used in normal operations. That infrequency easily conceals breakage. A minor change can break access capability without raising any errors in daily workflows.

Common sources of configuration drift include authentication policy updates, admin workstation replacements, network ACL edits, credential storage moves, staff turnover, encryption key rotations, approval workflow changes, or target system permission updates. A once-valid runbook may fail to execute after such changes.

Organizational factors play a role too: ops fears testing in production, security checks only that accounts exist, and audit accepts configuration screenshots instead of execution proof. No single party owns the end-to-end recovery journey.

Statements below signal a need for review:

- "The account was created so it should work."
- "An admin tested logging in last year."
- "If an incident happens, just call whoever deployed the system."
- "No need for alerts because this usage is a drill."
- "The credential key is safely stored; haven't tried retrieving it on an actual shift."
- "Logging in succeeds so we pass; cleanup can happen later."

The fix is not holding another meeting, but producing evidence that accountable staff can complete the emergency path under stated failure conditions.

## 4. Test dependencies before testing accounts

Do not start with "is the password right?" Start with "when component X fails, does every step of the emergency path still function?"

```mermaid
flowchart TD
    A[Normal admin path fails] --> B[Fetch runbook and contact authorizer]
    B --> C[Retrieve emergency auth material]
    C --> D[Traverse backup admin network path]
    D --> E[Authenticate and receive rights on target]
    E --> F[Execute bounded recovery actions]
    F --> G[Close session and restore access state]
    G --> H[Reconcile evidence and re-check readiness]
```

Every node in the diagram can depend on a failing service. For example, encrypted credentials are necessary, yet if the decryption key lives solely inside the downed vault, that backup holds zero value for a vault-outage scenario.

| Needed component | Test question | Example failure point |
|---|---|---|
| Runbook | Can on-call read it when SSO is down? | Docs sit solely behind federated login portal |
| Authorizer | Are delegates and independent verification channels available? | All approvals funnel to one absent individual |
| Credential or device | Can it be retrieved and used per procedure? | Device expired, key missing from documented location |
| Admin workstation | Does the designated host run and hold needed tools? | Backup host requires signing into the broken domain |
| Admin network | Is there a designed route to control plane or console? | Backup path still traverses the same broken gateway |
| Target system | Do effective rights suffice for recovery work? | Login works yet lacks rights to edit broken config |
| Event logging | Are trails preserved when SIEM cannot ingest logs? | Logs sit on ephemeral host and vanish on close |
| Access closure | Can sessions close and emergent rights be cleaned up? | Token issuer is broken; revocation mechanics untested |

"Independent" only has meaning relative to a specific failure. Two accounts in the same IdP do not create an independent rescue path for a full IdP outage. Two credential storage spots are not independent if both require the same decryption key or network path.

Not every dependency can be eliminated. The goal is knowing residual dependencies, testing critical assumptions, and explicitly documenting protected boundaries.

## 5. Defining what constitutes a passing test

Pass criteria must be written before the drill. Writing them afterward tempts teams to tailor standards around whatever happened to work.

Results can be scored across five gates:

1. **Valid activation:** recorded scenario, incident or drill ID, executor, authorizer, and scope.
2. **Usable access achieved:** on-call uses the emergency path to obtain proper rights on target systems within target time.
3. **Representative task executed:** an approved action proves rights suffice for needed recovery, not just opening a login screen.
4. **Detectable and reconcilable:** access events reach recipients; key actions correlate to the executor and incident ID.
5. **Safe closure:** temporary rights, sessions, credentials, and drill changes are resolved; baseline state and readiness are re-verified.

Gate three can use reading a privileged config or modifying a harmless test object and reverting it, depending on the privileges the scenario must prove. A read-only action does not prove config-write rights; when proving write rights, pick matching test objects and conditions inside authorized scope.

Do not collapse all outcomes into login PASS/FAIL:

| Result | Meaning | Recording approach |
|---|---|---|
| PASS | All mandatory gates of the scenario have passing evidence | Record config version, scope, and result validity timestamp |
| FAIL | Executed and a mandatory condition was not met | Record failed step, impact, fixer, and re-test requirement |
| NOT_TESTED | Not executed or insufficient evidence | Must not count as proven readiness |
| ABORTED | Stopped by safety criteria or unexpected condition detected | Record remaining state, cleanup, and conditions to retry |

If access succeeds yet alerts never arrive or old sessions stay usable contrary to design, do not mark the full scenario PASS. Individual passing steps can be noted for diagnosis, yet overall outcomes must reflect unmet conditions.

## 6. Organizing drills by execution level

You do not need to cause a real outage to start. Testing levels answer different questions and complement one another.

### 6.1. Tabletop walkthrough

Walk on-call staff through a hypothetical outage using existing runbooks. Have them locate docs, identify approvers, select credentials, and state stop conditions. This uncovers role gaps and information dependencies, though it does not prove credentials can log in.

### 6.2. Component checks

Independently test auth-material storage, admin workstations, backup network routes, target roles, or notification flows. Good results reduce risk ahead of integrated drills, yet must not be extrapolated to claim the whole chain works.

### 6.3. Integrated drill in a test environment

Use a sufficiently similar environment to block a specific dependency, such as normal access paths from the drill machine. Run from activation through cleanup. Note differences between test and production—especially networking, auth policies, rights, and logging services.

### 6.4. Controlled validation in production

Inside an approved window, validate elements only production can prove: actual credentials, actual permissions, alert channels, and designated admin routes. Pick minimal tasks with verification value; include an observer and rollback path if the test fails.

Never shut down production IdPs or vaults just to prove you can sign in while they are down. Simulated failures can be scoped to lab hosts, test tenants, or authorized test segments. If full conditions weren't recreated, record it as a bounded test rather than calling it end-to-end proof for every outage.

## 7. Building a scenario matrix from realistic failures

Each row in the matrix needs its own failure assumption and evidence. One successful login does not cover every row.

| Scenario | What must be proved | Minimum evidence |
|---|---|---|
| SSO or federation failure | Emergency path bypasses the broken SSO flow | Failure simulation method, auth trail, target access |
| Vault unreachable | Emergency material retrievable per design without that vault | Retrieval record, custodian, timestamps, login |
| JIT or online approval broken | Authorized emergency fallback procedure executes | Authorization record and effective target rights |
| PAM proxy or bastion down | Backup path reaches right target and still leaves appropriate trails | Connection path, session ID, or target-system trail |
| Routine MFA device unusable | Emergency-designed auth method works | Backup device or method and auth outcome |
| Primary credential custodian absent | Valid delegate executes exact procedure | On-call role, handover check, time to access |
| Primary admin region disrupted | Rescue path in surviving region is sufficiently independent | Network path, credential, surviving control-plane checks |
| SIEM or primary alerting down | Trails preserved and alerts fail over to backup channel | Protected local logs, recipient ack, post-recovery reconciliation |
| Closing emergency privilege usage | Emergent rights revoked and baseline state restored | Cleanup results plus re-checks of access or related sessions |

Add service accounts and workloads where systems maintain separate rescue mechanisms for them. Never hardcode human emergency account passwords into pipelines to ride out service auth outages. Workload repair processes need separate identities, owners, and scopes.

## 8. Example verifiable drill plan

The example below is an **illustrative internal documentation model**, not a schema or config for a PAM product. Timestamps represent hypothetical organizational targets that must be calibrated per system.

```yaml
exercise:
  id: BG-DRILL-017
  objective: Restore lab admin access when routine SSO flow is unavailable
  environment: isolated-pam-lab
  target: lab-admin-control-plane
  runbook_version: bg-lab-v3
  failure:
    assumption: Only routine SSO route from drill host is blocked
    boundary: Zero impact to production SSO or networks
  roles:
    operator: on-call-operator
    authorizer: incident-lead
    observer: security-observer
    credential_custodian: designated-custodian
  credential_reference: BG-LAB-A
  allowed_action: Read designated admin config in lab
  access_time_target_seconds: 600
  alert_ack_target_seconds: 180
  evidence:
    correlation_id: BG-DRILL-017
    required:
      - activation_record
      - access_audit_reference
      - allowed_action_result
      - alert_acknowledgement
      - cleanup_verification
  stop_conditions:
    - unexpected_production_target
    - credential_exposure
    - loss_of_observer_contact
    - loss_of_designated_recovery_path
  closure:
    - end_exercise_sessions
    - remove_exercise_temporary_grants
    - handle_credential_according_to_approved_policy
    - verify_normal_access
    - verify_emergency_readiness
    - reconcile_evidence
```

Documents contain only credential references—never passwords, PINs, private keys, or recovery codes. References themselves need protection because they reveal emergency operational structure.

Roles in the example describe responsibilities; not every role must be a distinct person in every organization. However, if design mandates dual custody for retrieving credentials, test that exact mechanism, including primary custodian absence. Never drop dual controls mid-drill just to hit target times.

## 9. End-to-end drill workflow

### Step 1 — Confirm scope and start conditions

Verify drill ID, target systems, authorizer, observer, communication channels, and abort plans. Confirm no competing drills or changes touch the same emergency account. If one credential is used by multiple teams simultaneously, attributing events and cleanup ownership becomes very difficult.

The observer confirms fallback recovery paths remain intact. Never intentionally sever the last working admin path without a commensurate recovery plan.

### Step 2 — Record the failure condition

Capture state or retain fitting evidence showing the normal path cannot satisfy the scenario. Describe exactly how simulation ran: blocking one endpoint on a lab host differs from taking down the entire IdP. Keep that distinction in conclusions.

### Step 3 — Activate emergency procedure

An authorized party confirms justification, privilege scope, expected duration, and executor. If the main ticketing system is unreachable, use an approved alternate logging channel and reconcile back into the main system post-recovery. Never let a ticketing outage mean zero records.

### Step 4 — Retrieve and use authentication material

Use the designated admin workstation and network route. Credential custodians execute handovers or support authentication per design. Never send secrets over chat, paste into command lines with history logging, or include secrets in proof videos.

Record start time and time to **usable privilege**, not just login prompt appearance. If multiple attempts were needed, record attempt counts and causes rather than keeping only the successful try.

### Step 5 — Prove privileges suffice for the task

Execute the exact approved representative action. Confirm account, role, and target match scope. If rights exceed expectations or the wrong target was picked, stop to evaluate; never exploit broader rights just because you are in a drill.

With JEA or constrained admin command sets, prove required recovery actions work and out-of-scope actions are blocked. With emergency accounts holding broad privileges by design, inspect usage controls and monitoring accountability rather than pretending the account has JEA.

### Step 6 — Verify alerts and evidence

The observer verifies authentication events and representative actions appear in expected storage. On-call monitoring confirms receiving and understanding the alert. An enabled rule or queued email does not prove the accountable recipient received the alert.

Tag drills so responders know context. Never disable all alerts on emergency accounts. Out-of-scope or out-of-window events must still fire detections.

### Step 7 — Restore and close access

Close sessions, handle credentials, temporary grants, and drill changes per procedure. Restore normal paths. Then re-verify both routine operations and next-time rescue readiness match design.

### Step 8 — Reconcile and remediate findings

Match every passing gate against evidence. Each finding needs impact severity, owner, fix deadline, and re-test scope. Close findings only after suitable re-test evidence; a runbook update alone does not prove execution fixes.

## 10. Example: login succeeded yet the drill still failed

A team tests an unavailable-SSO scenario in the lab. Milestones below illustrate why the full chain must be scored.

| Milestone | Observation | Evaluation |
|---|---|---|
| 09:00 | Drill start declared; authorizer confirms scope | Activation record present |
| 09:04 | Auth material retrieved from backup custodian | Retrieval step works |
| 09:07 | Emergency account logs in and reads lab admin config | Usable access meets example's 10-minute target |
| 09:10 | Alert rule sees event yet nobody receives notification | Detection gate fails |
| 09:15 | Team closes browser and assumes completion | No proof server-side session closed |
| 09:18 | Re-check shows related session still valid past requested limit | Closure gate fails |

The full scenario concludes FAIL even though usable access passed. Notification failure may stem from a stale recipient group; lingering session validity must be diagnosed via actual token and session mechanics. Closing a browser window does not equal revoking sessions across all systems.

The next fix round must verify correct recipients, re-test alert flows, apply platform-supported session termination, and verify session state post-cleanup. If a token type cannot be revoked immediately, plans must explicitly state remaining lifetime, residual rights, and fitting restrictions; never claim "fully revoked" without proof.

This example also shows the difference between **time to administrative access** and **service RTO**. Having access in seven minutes does not mean the service recovered in seven minutes. The team must still run repairs and verify service health.

## 11. Designing evidence without exposing credentials

Useful evidence must answer: who activated, who authorized, which identity was used, on which system, doing what, when, and what privilege state remained afterward.

The sample record below uses secret-free illustrative data:

```json
{
  "exerciseId": "BG-DRILL-017",
  "eventTime": "2026-11-27T02:07:00Z",
  "eventType": "EMERGENCY_ACCESS_ESTABLISHED",
  "operatorId": "operator-27",
  "authorizerId": "incident-lead-04",
  "emergencyPrincipalId": "bg-lab-a",
  "targetId": "lab-admin-control-plane",
  "sessionReference": "session-lab-071",
  "credentialReference": "BG-LAB-A",
  "runbookVersion": "bg-lab-v3",
  "result": "SUCCESS",
  "evidenceReference": "audit-event-071"
}
```

Never put access tokens, session cookies, PINs, passwords, or private key contents into logs. Audit reference IDs locate evidence inside protected stores rather than replacing evidence retention.

If using a shared emergency identity by design, target system logs may display only that identity name. Pair handover records, executor, admin workstation, timeframe, and session ID to bind activities to individuals. Never claim attribution solely from a shared account name.

Clocks across sources must be reconciled. If devices have clock skew or require offline logging, record known skew and explain it when merging timelines. Fabricated precision in timestamps can cause investigators to misalign actions.

During SIEM outages, procedures can use target logs or controlled buffers, then forward and reconcile after recovery. Verify access controls, capacity, integrity, and zero data drop during forwarding. "We'll gather logs later" with no designated store and owner is a testing gap.

## 12. Ending the drill is part of the test

Closure state must be defined per emergency mechanism type. Do not apply a single checklist with identical commands to every system.

| Mechanism type | What to verify at closure | Risk if merely closing UI |
|---|---|---|
| Temporary rights granted during incident | Grant expired or removed; verify actual effect | Rights persist even though ticket closed |
| Emergency account with standing rights by design | Remains ready, monitored, zero emergent rights beyond baseline | Accidentally disabling rescue path or leaving extra rights |
| One-time or time-bound credentials | Consumed, expired, or properly revoked | Credential remains reusable outside emergencies |
| Backup password disclosed to executor | Handle rotation, re-sealing, and backup sync per policy | Someone still knows valid secret or backup is out of sync |
| Hardware keys or certificates | Reclaim custody, inventory, and assess loss/leak per policy | Device lost or missing from location for next shift |
| Sessions and tokens | Use platform-supported mechanics; inspect state and remaining validity | Sessions stay reachable after declaring completion |

Do not blindly delete all authentication material after every test. Passwords, generated credentials, hardware keys, and certificates can follow distinct post-use handling. Rotating or re-enrolling credentials can also break backup copies if synchronization goes unchecked.

When a cleanup step fails, keep the incident or remediation item open, documenting residual rights and owners. Never award a PASS just because participants left the drill.

## 13. Testing schedules must track both time and changes

Periodic schedules catch configuration drift and keep on-call skills sharp. Post-change tests catch invalidation immediately when changes touch emergency paths.

Changes warranting re-assessment or re-testing include authentication/conditional access policy updates, IdP or vault changes, target authorization edits, admin network route modifications, emergency device replacements, custodian changes, log/alert pipeline updates, and closure workflow edits.

Re-test depth should match impact. Updating contact numbers warrants verifying notification channels and handovers; altering auth architecture may require integrated drills. If impact is unknown, explicitly state it and keep affected readiness unverified.

For a specific platform, consult current vendor guidance. For example, Microsoft recommends validating Entra emergency access accounts at least every 90 days, including checking eligible people, sign-in, and ability to execute admin tasks. That is guidance for Entra, not a universal mandatory cadence for all PAM solutions. [Microsoft Learn — Manage emergency access accounts](https://learn.microsoft.com/en-us/entra/identity/role-based-access-control/security-emergency-access).

Actual frequency also depends on system criticality, rate of change, on-call rotations, and prior test outcomes. A frequent schedule that checks only account existence cannot replace a scenario-driven drill.

## 14. Measuring readiness with meaningful criteria

Do not report "100% of break-glass accounts created" as proof of recovery capability. That metric describes inventory, not drill outcomes.

Track the following metrics with clear definitions and denominators:

- **Valid scenario coverage:** system–scenario pairs holding valid passing tests divided by mandatory pairs in plan.
- **Time to usable access:** from defined activation declaration to holding sufficient rights for the representative task.
- **Alert acknowledgement time:** from reportable event to accountable recipient confirming receipt; separate from SIEM ingestion latency.
- **Clean-closure rate:** drills passing all mandatory cleanup steps divided by drills executed.
- **Overdue findings:** unfixed defects or overdue re-tests past assigned deadlines.

For example, an inventory holds 12 mandatory system–scenario pairs. 9 pairs previously passed, yet 2 underwent architectural changes post-test; 3 others remain untested. Valid coverage is 7/12, roughly 58.3%—not 9/12, and certainly not 100% just because accounts exist.

For time-to-access metrics, retain FAIL and NOT_TESTED counts alongside successful timings. Averaging only successes lets unreachable systems vanish from reports.

"Valid" must tie to config versions or states, test freshness, and known changes. Without fresh evidence after major changes, do not extend old test validity automatically.

## 15. Exercise: designing a test for a rescue path

Suppose a lab administrative system has routine access via SSO, JIT workflow, vault, and PAM proxy. The emergency path is designed with separate auth material, a designated admin workstation, and a lab console. The primary custodian has a backup delegate. The goal is testing this design—never creating extra accounts or disabling production controls.

Complete these tasks on paper or in an authorized lab:

1. Pick one failure: SSO unavailable for the drill host. Write exact failure boundaries and conditions remaining functional.
2. List dependencies at each step from finding runbooks to closing access. Flag any dependencies still requiring SSO.
3. Choose a safe representative privileged action in the lab. Explain what privilege types it proves and what it does not prove.
4. Define authorizer, operator, observer, target times, and at least three stop conditions.
5. Build a secret-free evidence list proving the five gates pass.
6. Specify how sessions, temporary rights, and auth material are handled post-use per the given design.
7. Evaluate a hypothetical outcome: access meets target time, representative action succeeds, alert never arrives, and cleanup wasn't tested.

For the final step's outcome, the scenario does not fully pass. Alerting is FAIL if executed without receipt; cleanup is NOT_TESTED if skipped. Fix notifications, complete closure checks, and re-test affected scope. Do not rename the test "login-only check" after seeing results to declare completion.

Deliverables should include a dependency matrix, a short drill plan, and a results table linking evidence. Collecting real credentials is unnecessary to complete design work.

## 16. Fixes prone to creating new anti-patterns

| Practice | Why it fails to solve the problem | Adjustment |
|---|---|---|
| Testing routine admin accounts and inferring break-glass works | Two paths differ in credentials, policies, and dependencies | Test the exact emergency identity and path within allowed scope |
| Letting implementers run from memory | Fails to prove on-call staff can execute published runbooks | Rotate operators and require using published docs |
| Waiving all auth mechanisms for convenience | Increases abuse risk for special privileges | Design platform-fit emergency auth that is strong yet avoids chosen dependency failures |
| Suppressing alerts throughout the drill | Fails to validate detection; may mask out-of-scope actions | Tag drill context and verify notification receipt |
| Testing only in environments completely unlike production | Real policies or topology remain unverified | Document boundaries and add controlled checks for key differences |
| Rotating credentials without re-testing backups | Next outage may pull stale secrets | Confirm new state and usability of backup material |
| Treating login time as service RTO | Having admin access does not mean services recovered | Measure usable access and service recovery separately |
| Recording PASS and hunting for evidence later | Conclusions lack verification basis | Bind each criterion to evidence before closing results |

## 17. Takeaways

Untested break-glass is an assumption about accessibility, not proven recovery capability. Emergency paths must be tested under the exact dependency failures they are designed to withstand.

A valuable test traverses the full lifecycle: valid activation, obtaining usable rights, executing a representative task, detecting and retaining trails, and closing privileges as designed. Results hold meaning only within tested scope, time, and configuration states.

Process owners must maintain drill schedules, re-test after impactful changes, and resolve findings with execution proof. Doing so turns break-glass into a controlled part of PAM rather than a forgotten privileged account.
