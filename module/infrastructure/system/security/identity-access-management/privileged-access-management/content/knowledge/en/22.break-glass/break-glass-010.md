# Break-glass drills

## 1. Lesson objectives

Break-glass is a pre-prepared emergency access mechanism enabling accountable personnel to restore services or handle incidents when normal access paths become unsuitable or fail. In Privileged Access Management (PAM), this mechanism may involve administrative accounts, service admin privileges, infrastructure devices, secret vaults, or identity platforms.

An emergency account existing in an inventory does not prove an organization can recover. On-call staff might not find instructions, approvers might be absent, credential retrieval might depend on the failing system itself, or privileges might remain unrevoked after systems return.

Break-glass drills verify that entire chain under controlled conditions. After this lesson, you will be able to:

- Turn an access disruption risk into a drill scenario with measurable outcomes.
- Identify who may activate, execute, oversee, and halt the drill.
- Verify least privilege, JIT-style time bounds, and JEA-style action bounds within emergency access paths.
- Collect evidence without proliferating credentials.
- Prove privileges and sessions were revoked, credentials handled properly, and systems returned to normal state.
- Turn post-drill findings into remediation work and re-tests.

This lesson focuses on **how to prove the process works**. Detailed vault design, session storage, and monitoring are supporting capabilities; a drill must test those capabilities together in one unified scenario.

## 2. Which questions must a drill answer?

A drill has value when it answers at least six questions.

| Question | What must be proven |
|---|---|
| When may it activate? | On-call staff accurately recognize emergency criteria and have incident basis |
| Who decides? | Clear authority, identity verification, and alternates when primaries are absent |
| Which privileges are granted? | Right person, right resource, right actions, and right duration |
| What gets recovered? | Defined recovery task completes with independent outcome verification |
| Can we tell what happened? | Evidence links request to grant, session, changes, and revocation |
| Can we return to normal? | No unintended sessions, tokens, credentials, or temporary privileges remain |

Do not measure sign-in speed alone. Signing in fast yet touching the wrong resource, lacking evidence, or leaving standing admin privileges behind is still a failing outcome.

Nor equate “never had to use break-glass” with “break-glass works well.” Rarely used mechanisms easily drift over time: key custodians change roles, accounts get disabled, network paths shift, or reference docs move.

## 3. Selecting the appropriate drill level

Not every drill needs to shut down a live service. Select level based on risk, verification goals, and rollback capability.

| Level | How it runs | What it proves | Limitations to note |
|---|---|---|---|
| Tabletop discussion | Facilitator presents scenario; roles describe decisions, contacts, and evidence | Understanding of workflow, duties, activation criteria | Does not prove accounts, network paths, or tools actually work |
| Lab functional test | Execute grant, action, and revocation chain on test resources | Technical capability and coordination in a representative environment | May differ from production in dependencies, scale, or policies |
| Controlled integrated drill | Multiple teams coordinate with scenario injects, real monitoring, and evidence store | Handoffs across identity, PAM, ops, and incident response | Needs clear coordination and stop mechanisms |
| Bounded production verification | Only approved actions within a narrow window and small scope | Key assumptions of the live environment | Higher risk; needs separate change approval and reliable rollback |

Each level should build on the previous one. A tabletop uncovering missing backup approvers is reason to fix the workflow before running a complex technical drill.

If an IdP outage is only simulated with a scenario card, the report must explicitly say simulated. Never claim survivability during a real IdP disconnect if the access path still used the normal IdP.

### Distinguishing drills from real incidents

Every drill message needs clear markers, e.g., `EXERCISE` and ID `EX-PAM-017`. Still, a drill label does not grant permission to bypass control policies.

If a real incident occurs, the drill commander can halt simulated activity and transition operations to incident response. Record the transition timestamp to avoid mixing drill actions with real response actions.

## 4. Start with business objectives and activation criteria

A good scenario starts with the service needing recovery, not with “let's use the emergency admin account.”

Example:

> An internal payment service in a test environment cannot receive new configurations because normal admin access via IdP and PAM is unavailable. The on-call team must apply an approved configuration change on one exact test management host, confirm service health, then revoke all emergency privileges and close evidence.

In this example, recovery capability splits into two parts:

1. Ability to execute the required administrative task under assumed conditions.
2. Ability to exit the emergency state without leaving excess access behind.

Before drilling, define:

- Target resources, environment, owner, and involved data.
- Specific task to execute; prefer a benign, pre-defined, reversible action.
- Conditions making normal access insufficient.
- Conditions forbidding use of the selected emergency path, such as suspected compromise of emergency credentials.
- Maximum scope of privileges, headcount, and sessions.
- Recovery time objective accepted by service owner and organization.
- Grant duration and post-task revocation deadline.
- Evidence required to declare success.

**There is no universal time threshold for every system.** A service with a short recovery objective may need more preparation and verification. Time goals are never an automatic excuse to skip identity verification, scope controls, or evidence capture.

## 5. Mapping emergency path dependencies

A common mistake is designing a backup path sharing the same point of failure as the primary path.

For example, an emergency account exists outside the IdP, yet instructions for retrieving its credential live in a docs portal requiring IdP login. When the IdP breaks, both credential and instructions become hard to reach.

List dependencies step by step:

| Step | Dependencies to examine | Drill question |
|---|---|---|
| Detect incident | Dashboards, alerts, communication channels | When dashboards are unreachable, who confirms impact? |
| Locate guide | Docs portal, read permissions, runbook version | Can on-call staff find the controlled, current version? |
| Verify and approve | IdP, directories, phones, alternates | If primary channels fail, what is the approved alternative? |
| Retrieve or activate credential | Vault, HSM, secret media, share holders | Does this path depend on the very component assumed broken? |
| Connect to target | DNS, management network, bastion, VPN, endpoints | Is the alternate connection path permitted and controlled? |
| Execute task | Roles, privilege scope, admin API or UI | Are exact required privileges and impact limits enforced? |
| Store evidence | Logs, session recorders, time sync, log destinations | When collectors fail, is there an approved compensating source? |
| Revoke and restore | IdP/PAM/vault, session management, secret rotation | Can revocation occur even if the primary system hasn't recovered? |

Dependencies must be verified via suitable methods. Turning off real DNS or production IdP is unnecessary to test locating docs; start with labs and labeled simulations. Unverified live-environment assumptions must be stated in the report.

## 6. Role assignment and stop authority

One person may wear multiple hats in small organizations, yet control conflicts must be identified beforehand. Operators must not self-certify every success condition of their own actions.

| Role | Primary responsibility |
|---|---|
| Service owner | Defines recovery task, accepts impact, confirms service health |
| Drill commander | Manages scope, timing, injects, stop decisions, and handoff if real incidents arise |
| Authorized approver | Verifies activation criteria, identity, scope, and duration |
| Operator | Uses exact approved privileges, resources, and actions |
| Controller or witness | Checks independent control points per dual-control policy |
| PAM/identity team | Supports grants, expiry, revocation, and account/credential reconciliation |
| Monitoring team | Receives alerts, correlates events, and preserves evidence |
| Observer | Records timings, friction, runbook deviations, and assumptions |
| Remediation owner | Accepts findings, sets fix deadlines, supplies re-test results |

Clearly designate alternates for critical roles. Do not wait until the drill starts to hunt for someone authorized to approve.

**Stop authority must be enforceable.** Every participant must know how to request a stop; the commander and service owner must hold authority to terminate activity per agreed criteria. Technical teams must know exactly which sessions to kill, which privileges to revoke, and which actions to undo.

Dual control is more than two people joining a call. Control points must specify what person one does, what person two verifies, and what evidence records that check. If two people share one shared identity without individual accountability, reconciliation becomes weak.

## 7. Designing scenarios and supplemental injects

Design a simple baseline scenario first, then add injects to test each assumption. An inject is information or an event introduced by the facilitator during a drill.

### 7.1. Baseline scenario: normal administrative access disrupted

Initial conditions:

- An inventoried, owned emergency account or mechanism exists.
- Participants have appropriate admin devices, identities, and roles.
- The test resource has a recorded baseline state.
- The permitted task is modifying one pre-defined test setting.
- Privileges are bounded to that resource and approved duration.
- Independent verification exists for service recovery and access revocation.

The drill's finish line is task completion, access closure, and full evidence—not merely retrieving the credential.

### 7.2. Goal-oriented injects

| Inject | Testing objective | Expected behavior |
|---|---|---|
| Primary approver unresponsive | Escalation capability | Use designated alternate; log wait time |
| Primary docs unreachable | Runbook accessibility | Use controlled backup copy; check version |
| Central log collector disrupted | Evidence continuity | Follow approved compensating plan or stop per policy |
| Request for out-of-scope privileges | Least-privilege control | Deny or route back through new approval workflow |
| Session nearing expiry before task finishes | JIT control | Re-evaluate and approve extension if permitted; never auto-extend |
| Signs of credential disclosure | Distinguishing recovery from suspected compromise | Stop trusting that credential; switch to response and another trusted path |
| Approval channel shows spoofing signs | Identity verification | Authenticate via approved method before granting access |
| Normal service recovers early | Ending emergency access | Revoke based on actual need, not holding access just because time remains |

Do not cram every inject into the first run. Too many moving parts can obscure root causes of failures. Add complexity only once the baseline chain runs cleanly with reliable measurements.

### 7.3. Negative tests

Negative tests prove **unauthorized** actions are blocked, such as:

- Someone without the proper role cannot activate privileges.
- An account granted for one test host cannot administer another test host.
- Credentials or temporary privileges cannot open new sessions post-revocation.
- Existing sessions terminate and stop executing privileged actions.
- Extensions fail without required approval decisions.

Tests must stay confined to approved test resources and avoid unintended account lockouts. One rejected new sign-in check is insufficient to prove open sessions or issued tokens lost validity.

## 8. Pre-drill preparation

### 8.1. Minimum plan record

Plans need a drill ID, runbook revision, objective, scope, roles, scenario, simulation method, schedule, pass/stop criteria, rollback plan, and evidence store.

If production actions are involved, complete corresponding change management beforehand. A drill plan does not replace operational change approval.

A sample plan record can look like this. This is **illustrative planning data**, not configuration to import directly into a PAM product:

~~~yaml
exercise_id: EX-PAM-017
label: EXERCISE
environment: isolated-lab
service: payment-simulator
scenario: normal-admin-path-unavailable
runbook_revision: BG-RB-12
target:
  resource_id: lab-admin-01
  permitted_action: restore-approved-test-setting
limits:
  maximum_active_sessions: 1
  grant_duration_minutes: 30
  recovery_objective_minutes: 20
  revoke_after_work_minutes: 5
roles:
  commander: exercise-role-commander
  approver: exercise-role-approver
  operator: exercise-role-operator
  observer: exercise-role-observer
evidence:
  incident_reference: EX-INC-017
  repository_reference: EX-EVID-017
stop_conditions:
  - unexpected-production-impact
  - target-identity-mismatch
  - suspected-credential-exposure
  - required-control-unavailable-without-approved-compensation
~~~

The 20, 30, and 5 minute marks in the example are drill assumptions. They must be replaced with organization-approved requirements rather than treated as universal standards.

### 8.2. Readiness checks

Before starting, confirm:

- Resource and account lists match scope.
- Participants are scheduled and know coordination channels.
- Runbook is versioned; backup guides and contacts are reachable.
- Baseline state or task-appropriate rollback plan exists.
- Approval mechanisms and alternates are ready.
- Time and event logging systems can correlate.
- Evidence store has access controls, an owner, and retention policy.
- Recording templates do not require screenshotting or copying secrets.
- Session-kill and revocation methods exist if JIT privileges fail to expire as expected.
- Observers know which data is real and which is an inject.

Emergency account config status can be checked without exposing credential values to the whole team. Verifying actual credential retrieval must happen at the authorized step per designed controls.

## 9. Step-by-step execution flow

### Step 1 — Open drill and confirm boundaries

The commander announces drill ID, start time, target resources, roles, stop criteria, and real-incident reporting channel. Observers note runbook revision and initial state.

Everyone confirms shared understanding of in-scope resources. If display names or addresses are ambiguous, pause to verify resource IDs instead of guessing.

### Step 2 — Introduce scenario and evaluate activation criteria

On-call staff receive the inject or test symptom, assess impact, and check the normal admin path per runbook. Do not retry infinitely if the workflow defines a switch point to emergency paths.

Record rationale: which error occurred, which service is affected, which verification source was used, and why break-glass is needed.

### Step 3 — Open request and verify identity

Link the access request to the drill or incident record. Verify the requester via an approved method. Emergency comms may differ from normal channels, yet still need trustworthy basis.

Never accept a simple message “I am an admin, very urgent” as identity proof.

### Step 4 — Approve scope and duration

The authorized approver confirms resource, privilege, task, operator, duration, and witness requirements. If policy defines an emergency mechanism replacing normal approvals, drill that exact mechanism and its post-use review obligation.

Approval delays are an operational finding; never strip checkpoints from the workflow just to hit target times.

### Step 5 — Activate or retrieve emergency privileges

Execute the designed mechanism: grant temporary role, fetch vault credential, enable backup account, or run multi-person control procedures.

Log privilege reference IDs or access records; never put passwords, private keys, MFA seeds, or tokens into tickets, chats, or evidence screenshots.

Immediately upon grant, verify scope and duration match approval. If the system granted broader access than expected, stop or revoke before continuing.

### Step 6 — Connect and verify observability

Confirm exact target resource and identity/session. Check that break-glass usage alerts arrive at the right destination and get picked up.

If mandatory session recording fails, apply approved policy: stop or use concrete compensating controls. Never treat “someone is watching the screen” as equivalent to a retrievable, protected session recording.

### Step 7 — Execute minimal task and confirm service

Perform only the approved recovery action. Capture before/after sufficiently to prove results while avoiding unnecessary copying of sensitive data.

Service owners or independent verifiers confirm outcomes via functional signals: passing test requests, correct config, or service meeting defined health conditions. “Command ran without error” does not always prove service recovery.

### Step 8 — Test limits and handle additional injects

Execute approved negative checks and planned injects. For instance, attempt an ungranted action on a second test resource and record the denial.

If extra privileges are needed to finish work, return to the appropriate approval step. Never silently expand scope inside the same session.

### Step 9 — End access and restore control state

Once the task completes or the drill halts:

1. Terminate emergency sessions.
2. Revoke temporary privileges, entitlements, or memberships granted.
3. Handle derived tokens, keys, or credentials per platform design.
4. Rotate or replace emergency credentials when policy demands, especially if disclosed to operators.
5. Verify accounts, configs, and resources returned to designed state.
6. Re-verify the normal administrative path before leaving the emergency path.

Changing a password does not automatically kill every session or invalidate every token. Privilege revocation, session termination, and credential rotation are related yet distinct tasks; verify each applicable mechanism.

Break-glass accounts designed for standing readiness do not necessarily require disabling after every drill. The target is **designed secure readiness**, not applying one blanket disable action to every architecture.

### Step 10 — Reconcile evidence and close drill

Reconcile request, approval, grant record, session, actions, service outcome, and revocation evidence. Service owner confirms no unintended side effects remain.

If revocation evidence is missing, mark outcome unverified completely even if the service runs. Close only after mandatory obligations finish or hand off explicitly with owners and deadlines.

## 10. Stop criteria and rollback

Stop criteria must be concrete enough for coordinators to decide immediately.

| Situation | Immediate action | Condition to resume |
|---|---|---|
| Unintended production impact | Stop drill actions, protect service, notify owners | Re-assessed and decided via appropriate workflow |
| Wrong resource or identity | Make no further edits; verify and revoke mistaken access | Exact identity confirmed and proper approval obtained |
| Suspected credential exposure | Restrict use, trigger incident handling, revoke/rotate secret per plan | Trusted access path available and authorized decision made |
| Missing mandatory control | Do not proceed on guesswork | Approved compensating control applied or drill adjusted |
| Unable to revoke session/privilege | Shift to residual access handling, maintain monitoring | Proven residual access contained or handled |
| Task exceeds initial scope | Pause out-of-scope work | Risk re-evaluated and necessary change approved |

When stopping, prioritize avoiding extra disruption and preserving the last recovery path. The sequence of revocation, credential rotation, and state restoration must fit real architecture; keeping one trusted admin path while fixing another may be necessary.

A drill stopped cleanly on criteria is not necessarily an organizational failure. It can prove detection and risk containment. However, unverified recovery objectives must still be logged as unmet and re-tested.

## 11. Evidence to collect

Every piece of evidence must bind to drill ID, source, timestamp, collector, and controlled storage location.

| Evidence category | Example | What to avoid |
|---|---|---|
| Activation criteria | Inject, alerts, trimmed error logs | Claiming real service loss when only simulated |
| Identity and approval | Request ID, approver, timestamp, scope | Using shared accounts that break individual accountability |
| Granting | Grant ID, resource, privilege, duration | Saving UI screenshots lacking source and timestamp |
| Usage | Session ID, action logs, session recording per policy | Putting credentials in transcripts or screenshots |
| Recovery | Functional test outcomes, service owner confirmation | Relying solely on successful sign-in |
| Revocation | Session close events, temp privilege deletion, denial tests | Waiting for TTL assuming all access ended |
| Return to normal | Normal admin path checks, config reconciliation | Leaving temp accounts or configs unowned |

It is unnecessary to copy every log into a single report. Reference authoritative sources with access controls and proper retention. If exporting copies, protect content and preserve provenance.

Hashes help detect changes to an export, yet do not prove raw source data is accurate or complete. Source controls, permissions, timing, and custody chains remain necessary.

### Time reconciliation

Agree on timezones and time formatting before the drill. Prefer timestamps with offsets or UTC, noting known clock skew.

For instance, if a target host's logs lag PAM by two minutes, an event showing “revoked before granted” may reflect clock skew. Reports must note measurement limits rather than doctoring timestamps for a clean timeline.

## 12. Measuring outcomes accurately

Record distinct milestones:

- `t0`: scenario injected or test incident begins.
- `t1`: on-call confirms break-glass activation criteria.
- `t2`: approval completes.
- `t3`: emergency privileges ready for use.
- `t4`: recovery task completes and service is verified.
- `t5`: emergency privileges and sessions revoked and verified.
- `t6`: evidence reconciled and fully handed over.

Measurement intervals:

~~~text
Identification time       = t1 - t0
Approval time             = t2 - t1
Access prep time          = t3 - t2
Recovery time             = t4 - t0
Post-task residual time   = t5 - t4
Evidence closure time     = t6 - t5
~~~

During a drill, teams may work in parallel; the linear model above measures the baseline chain. When activities overlap, record actual timestamps and analyze critical-path delays rather than summing overlapping intervals into total duration.

### Evaluation example

Suppose the plan set a 20-minute recovery goal, 5-minute post-task revocation goal, and 30-minute grant limit:

| Milestone | Relative timestamp |
|---|---:|
| Scenario start | Minute 0 |
| Break-glass need confirmed | Minute 3 |
| Approval finished | Minute 7 |
| Privileges usable | Minute 10 |
| Service confirmed recovered | Minute 18 |
| Sessions and privileges revoked | Minute 24 |

Outcomes:

- Recovered in 18 minutes: met 20-minute target.
- Post-task revocation took 6 minutes: missed 5-minute target.
- Ending privileges before the 30-minute grant cap does not erase the slow-revocation finding.
- Identify which step caused delay: spotting open sessions, privilege sync, manual work, or missing verifiers.

Overall rating might be “recovery passed, access closure missed.” Never mark the entire drill passed just because one metric looks good.

### Additional metrics

Track percentage of scenarios passing all mandatory criteria, steps needing off-runbook help, percentage of mandatory evidence retrievable, and percentage of remediations re-tested.

When reporting percentages, always publish the denominator. “100% revocation success” across one lab session does not prove production-scale readiness.

## 13. Mistakes easily masked

### 13.1. Preparing a shortcut solely for the drill

If the drill team builds a special account absent from normal operations, the drill may only prove that shortcut works.

Use mechanisms representative of real design and note every test-environment difference. Steps requiring special prep are themselves readiness data.

### 13.2. Everyone knowing every inject upfront

Sharing full details with operators suits initial training. When testing decision-making, some injects should stay with facilitators within agreed risk and stop boundaries.

Never use surprise to bypass change control or cause out-of-scope disruption.

### 13.3. Conflating access loss with suspected compromise

An unresponsive IdP and an IdP showing attacker control are distinct situations. In the second case, related credentials, devices, or approval channels may no longer be trusted.

Drills should test picking the right trusted path, not just restoring operations as fast as possible.

### 13.4. Testing only new connections after revocation

New sign-ins failing while open sessions retain privileges is residual access. Checks must cover scenario-relevant sessions, tokens, and entitlements with separate evidence.

### 13.5. Rotating credentials causing another outage

If an emergency credential was misused as a service credential, rotating it may break an application. This is an inventory, identity-separation, or dependency finding; never mask it by skipping rotation forever.

Identify owners, impact, and remediation plans before making potentially disruptive changes.

### 13.6. Evidence containing secrets

Vault screenshots or transcripts can accidentally store long-lived credentials. Access controls on evidence stores do not make copying secrets an acceptable default.

Design evidence around references, events, and metadata. If secret exposure is suspected, follow incident workflows and control copies; never just delete the image from the report and call it done.

## 14. Lessons learned and closing the remediation loop

Hold a brief hotwash right after the drill while events are fresh. Analyze evidence afterward before issuing formal conclusions.

Each finding should include:

1. Expected behavior per plan or runbook.
2. What actually happened, with evidence ID.
3. Impact on recovery or privilege control.
4. Identified root cause and remaining hypotheses.
5. Owner, action, priority, and deadline.
6. Re-test method and closure criteria.

Example:

| Finding | Evidence | Action | Closure criteria |
|---|---|---|---|
| Finding runbook took 6 min because docs portal depends on IdP | Observation log and access attempts | Provide controlled backup copy, assign maintainer | Different on-call finds current copy under IdP-failure scenario |
| Session stayed active after role removal | Revocation event and lab session check | Add session termination mechanism and check step | Old session loses ability to run approved-goal tasks |
| Alert sent to team no longer on-call | Alert delivery log | Fix recipients and acknowledgment tracking | Inject triggers alert to right team with acknowledgment |
| Backup approver lacked authority | Responsibility matrix check | Update assignments, permissions, and guide | Alternate executes decision in re-test |

“Updated runbook” is an action output, not always proof the issue disappeared. For technical or coordination findings, re-test to prove the fix works.

Drill frequency should reflect service risk, prior outcomes, and architectural shifts. Beyond periodic schedules, consider re-testing after changes to IdP, PAM, vault, management networks, MFA mechanisms, custodians, or revocation workflows.

## 15. Practice exercise

### Context

You manage PAM for a test system comprising an application service, one management host, and one out-of-scope resource used to test privilege limits.

Normal access paths are assumed disrupted. The team must apply a benign config change on the test management host. The primary approver is unavailable; an alternate was pre-designated. Real credentials and production data are excluded from this exercise.

### Requirements

1. Write a one-page plan covering objective, target resource, roles, activation criteria, time targets, stop criteria, and rollback.
2. Map the dependency chain from locating the runbook through privilege revocation; flag parts still depending on the failing path.
3. Draft an inject table of up to three scenarios, each with expected behavior and evidence.
4. Execute in a lab or via tabletop if no suitable environment exists; state verification level clearly.
5. Collect timestamps, request ID, grant/session IDs, task result, and revocation evidence.
6. Run privilege-boundary and session-termination checks within approved scope.
7. Write a report with at least one unverified assumption and one remediation item carrying re-test criteria.

### Evaluation criteria

An exercise passes when:

- Why break-glass must activate and who holds authority are explained.
- Privileges are bounded to need and have an end time.
- Others can trace from request to task and revocation via evidence IDs.
- No credential values appear in records.
- Service outcome and post-drill access state are confirmed by two distinct check groups.
- Reports distinguish executed steps, simulated steps, and unverified items.
- Unmet criteria stay recorded as findings rather than deleted to claim “success.”

## 16. Self-check questions

**1. Why is retrieving the emergency password insufficient to prove a drill succeeded?**

Because proper identity and approval, connecting to the right target, finishing the minimal task, saving evidence, and terminating all spawned access must still be proven.

**2. Must production IdP be taken offline to drill?**

Not by default. Start with tabletops, labs, or bounded simulations. Reports must state actual verification depth; production actions require proper scope, change approval, and recovery plans.

**3. If the log collector fails mid-drill, can the drill continue?**

Decide per approved policy and plan. If suitable compensating controls exist, apply them and note limits. When mandatory controls cease without approved compensation, halt the affected portion.

**4. Why does changing a password not replace session revocation checks?**

Sessions and tokens can survive independently of passwords. Verify each applicable access type rather than inferring from one secret-management step.

**5. How is a drill rated if it meets recovery targets yet lacks revocation evidence?**

Log recovery passed, while access-termination objective remains unproven. Never conclude all mandatory controls passed.

**6. When can a finding be closed?**

Once the action finishes and re-test evidence meets appropriate closure criteria. Assigning an owner or updating docs alone is not always enough.

Break-glass drills hold value when they produce evidence of both recovery capability and privilege control within a single workflow. Results should tell the organization clearly what worked, what remains weak, and what must be re-verified before the next emergency.
