# Containment — Incident containment and damage limitation requirements

## 1. What must containment achieve?

**Containment** is the activity of limiting the expansion of an incident, stopping ongoing damage, and creating conditions for the response team to handle the remainder within a controllable scope.

For example, a credential of a data export service is exposed. Changing the password on one screen alone may not stop harmful behavior: issued tokens, queued tasks, workers, or pre-generated download links may still continue allowing data retrieval.

In [NIST SP 800-61 Rev. 3, section RS.MI-01](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-61r3.pdf), containment is tied to preventing incident expansion and limiting additional damage. NIST CSF 2.0 also distinguishes containment outcomes under RS.MI-01 from incident eradication under RS.MI-02.

For security requirements design, the problem does not stop at saying "the operations team must isolate during an incident." The system needs the capability to:

- Identify and act on the right account, tenant, workload, or data flow.
- Execute actions by an adequately authorized person or mechanism.
- Have time limits and evidence of effectiveness.
- Preserve observation paths, data, and essential functions per response decisions.
- Sustain restrictions for the required duration.
- Reopen under confirmed conditions.

The reasoning chain of this lesson is:

**Incident scenario → harm to prevent → containment scope → technical capability → operational conditions → verification evidence.**

After this lesson, learners should be able to specify and evaluate containment requirements related to authentication, authorization, data, logging, and recovery in the development lifecycle.

## 2. Distinguishing containment, eradication, and recovery

| Activity | Core question | Example |
| --- | --- | --- |
| Incident analysis | What is happening and what is the known scope? | Identify the service identity used to export data |
| Containment | How to stop damage from spreading or continuing? | Block exports and file delivery within the affected scope |
| Eradication | What root cause, entry point, or persistence must be removed? | Address the vulnerability, unauthorized permissions, or persistence mechanisms discovered |
| Recovery | When and how to return operations to an acceptable state? | Restore the service with verified identities and configurations |
| Post-incident improvement | What needs to change to reduce recurrence? | Add requirements to control running tasks and regression tests |

Activities can overlap and must be adjusted as new information arrives. There is no need to wait until the full root cause is known before executing pre-authorized emergency measures to stop ongoing harm.

Conversely, a successful containment action does not prove the system is clean or ready to reopen. Other accounts, additionally granted permissions, or modified components may remain undetected.

[NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final) places incident response within risk management per CSF 2.0. In this lesson, activity names help distinguish objectives and evidence, rather than prescribing a rigid pipeline every incident must traverse exactly once.

### Short-term and sustained during transition

Containment can be an emergency action or a sustained restriction mode while addressing the root cause:

- Isolate a workload.
- Pause data exports for a tenant.
- Revoke an identity or group of credentials.
- Switch a function to read-only mode.
- Use a restricted alternate serving path.
- Restrict connectivity or permissions for a resource group.

Temporary measures need an owner, a review schedule, and termination conditions. Do not leave them unmanaged; nor automatically lift them merely because a projected date arrives while the hazard persists.

## 3. Defining scope and trade-offs

### 3.1. Containment units

| Unit | Possible restriction method | Additional items to check |
| --- | --- | --- |
| Account or service identity | Disable, revoke permissions, restrict actions | Sessions, tokens, and delegated permissions |
| Session or credential | Revoke specific scope | Copies, derived tokens, and how the system checks validity |
| Tenant | Halt a function within the tenant | Workers, queues, download paths, and shared resources |
| Workload or endpoint | Isolate from harmful paths | Admin channels, logging, and active sessions |
| Service | Pause or degrade functionality | Dependencies of other services and alternate workflows |
| Data or file group | Block delivery, restrict access | Exports, caches, download links, and external copies |
| Connectivity | Restrict ingress, egress, or internal connections | Legitimate traffic, investigation channels, and response capability |

Choosing a narrow scope can reduce disruption, but is only meaningful if it suffices to block known harm paths. If an exposed identity holds multi-tenant privileges, containing a single tenant may not be enough.

Scope must be updated when newly related activities, accounts, or assets are discovered. Do not treat initial assumptions as fixed incident boundaries.

### 3.2. Decision factors

Consider:

- Ongoing harm and likelihood of continuation.
- Signal confidence and scope uncertainty.
- Impact on essential operations.
- Ability to preserve evidence and observability after applying measures.
- Time needed for the measure to truly take effect.
- Shared dependencies or permissions.
- Reversibility and risk of reopening the harm path.
- Execution capability of the response team and vendors.

There is no single default choice like "shut everything down" or "only block the IP" suitable for every incident. Blocking one specific indicator may help without addressing the exposed identity or other access paths.

### 3.3. Blocking the UI may not block the activity

A function can traverse multiple layers:

~~~mermaid
flowchart LR
    C[Client or integration] --> API[API]
    API --> Q[Queue]
    Q --> W[Worker]
    W --> D[(Data source)]
    W --> F[(Export file)]
    F --> DL[Download or delivery path]
    API --> L[Logging]
    W --> L
    DL --> L
~~~

Disabling the export button in the UI does not stop clients from calling the API. Blocking the API does not automatically cancel already-queued tasks. Stopping workers may not invalidate already-generated files and download links.

Containment requirements must follow every path that continues causing harm, rather than only the point where the incident was first detected.

## 4. Designing containment capability before an incident

### 4.1. Inventory and target identification capability

The system needs to allow the response team to accurately identify:

- Relevant identities and credentials.
- Tenants, resource groups, and current effective permissions.
- Workloads, versions, and deployment locations.
- Queued tasks, running tasks, and generated outputs.
- Data delivery paths.
- Where logs and evidence reside.
- System owners, data owners, and vendors needing coordination.

If a data export action cannot be linked to an identity, tenant, and task, containment will be slow and prone to causing broader disruption than necessary.

### 4.2. Scoped control capabilities

An application may need capabilities such as:

- Stopping a group of actions without stopping all functions.
- Blocking an identity or credential.
- Applying restriction mode per tenant.
- Pausing or holding background task outputs.
- Preventing delivery of already-generated files.
- Maintaining read functions or alternate workflows per decision.
- Viewing enforcement status across relevant components.

These capabilities must be protected as privileged functions. An improperly authorized kill switch can become a denial-of-service vector.

### 4.3. Reliable control and observation paths

Clarify how the response team controls the system when an account, workstation, or communication channel is suspected.

Depending on architecture, a separate administrative channel, controlled emergency account, or vendor coordination procedure may be needed. Requirements must specify usage conditions, authorized personnel, and logging methods.

Isolating resources should not accidentally sever all required logging and administrative paths that the plan depends on. If some observability must be sacrificed to prevent larger harm, record the decision and evidence limitations clearly.

### 4.4. Do not rely on the health of the suspected component itself

If a workload may be compromised, a "self-isolated" confirmation from that workload alone may not be enough. Evidence from the platform layer, connectivity layer, or an appropriate independent system may be required.

Similarly, a revocation command accepted by the IdP does not prove every application verifying tokens has updated its state. Enforcement points and actual effectiveness verification methods must be defined.

## 5. Authority and control over response actions

### 5.1. Authorities must be clear before emergencies

The plan needs to specify:

- Who may declare and coordinate an incident.
- Who may contain an account, tenant, or service.
- Which actions are pre-authorized under specific conditions.
- Which actions require additional approval due to high impact.
- Contact and backup mechanisms for responsible personnel.
- Who may modify scope or lift measures.

Not every action needs to wait for the same approval chain if the plan already permits automation or emergency action. That authority and scope must be pre-defined, with evidence of usage.

### 5.2. Action record

An action should contain:

| Information | Purpose |
| --- | --- |
| Incident ID and operation ID | Link decision, implementation, and evidence |
| Acting principal | Know who or which mechanism exercised authority |
| Rationale and related signals | Explain basis for the action |
| Target and scope | Avoid applying to the wrong resource or tenant |
| Measure and desired state | Know what must take effect |
| Timestamp and review deadline | Measure timing and manage temporary measures |
| Decision maker or authorizing policy | Confirm authority |
| Outcome per component | Distinguish succeeded, failed, and unknown |
| Lifting conditions | Avoid arbitrary reopening |

Do not write keys, tokens, or secrets into records merely to describe the target. Use safe identifiers and references per policy.

### 5.3. Automation must have bounds

Automation can reduce response time, yet it is necessary to know which signals suffice to trigger it, maximum scope, and when to hand off to humans.

Assess scenarios where false signals cause the system to lock out legitimate users or services. Broad or hard-to-reverse actions need controls commensurate with their consequences.

The system also needs suitable manual fallback methods when automation is insufficient or fails, consistent with [NIST SP 800-61 Rev. 3, RS.MI-01](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-61r3.pdf).

## 6. Writing measurable and verifiable containment requirements

The phrase "the system supports rapid containment" does not tell target, timing, or verification method.

A usable template:

**When [authorized command or condition] takes effect, the system must [restrict behavior] within [scope], no later than [limit], while maintaining [necessary conditions] and producing [evidence].**

The codes and thresholds below are lesson assumptions, not default thresholds imposed by NIST.

| Code | Illustrative requirement | Expected evidence |
| --- | --- | --- |
| CT-AUTH-01 | Only principals meeting the defined response policy may create, modify, or lift containment commands within their granted scope | Authorized cases, unauthorized cases, and decision audit |
| CT-IDENT-02 | Within at most 120 seconds from durable storage of a valid command, new requests using the specified credentials must not continue performing blocked actions at in-scope enforcement points | Command timestamp, checks across session/token types and enforcement points |
| CT-EXPORT-03 | When data export hold mode is active for a tenant, no new export tasks are accepted and no results within the held scope are delivered | API, queue, worker, and download paths |
| CT-SCOPE-04 | Per-tenant measures must not automatically expand to out-of-scope functions or tenants | Control group tests and scope data |
| CT-AUDIT-05 | Each containment change emits an event containing principal, incident ID, scope, action, timestamp, outcome, and state version | Reconcile command, state, and audit |
| CT-DUR-06 | Applied measures persist across restarts or system scaling until a valid change decision occurs | Test restarts, scaling out nodes, and sync failures |
| CT-OBS-07 | The system distinguishes command received, executed, verified, partially applied, and effectiveness unknown | Per-target state and disconnect scenarios |
| CT-REC-08 | Lifting containment may occur only under defined authority and recovery conditions | Valid lift cases, unauthorized lift cases, and backup restore cases |

References such as "response policy" or "in-scope points" must have concrete content and versions. If it is unclear who holds sufficient authority or which gateways are impacted, the requirement is not yet ready for acceptance.

### 6.1. Specifying timing and execution paths

For CT-IDENT-02:

- Start milestone is when a valid command is durably stored, not when an operator opens the UI.
- The limit includes command distribution time and enforcement point updates.
- Relevant session or token types must be specified.
- In-scope nodes and processing paths must be covered.
- Clock skew and measurement precision must be managed.
- New requests after the limit still executing blocked actions constitute failure.

This is not yet a requirement for total time from detection to containment. That span also includes analysis, decision, and operations before command storage; measure it separately if the organization has a corresponding target.

### 6.2. Handling in-flight requests and tasks

Define behavior for:

- Requests started before the command.
- Open download sessions or streams.
- Tasks already queued but not yet running.
- Tasks currently generating outputs.
- Files already generated but not yet delivered.
- Already-issued download links.

A contract may require blocking output delivery at the final endpoint even if the task was accepted earlier. For active streams, define termination capability and effectiveness limits on the data-serving side.

Data already transmitted or saved by an adversary cannot be guaranteed to be recalled by containment. Distinguish preventing further delivery from handling consequences of data that may have left the system.

If the platform cannot disable a download path within the required limit, the team must design compensating measures or record the gap. Do not mark complete solely because the API portion was blocked.

## 7. Identity revocation and data restriction must coordinate

### 7.1. Changing secrets does not prove all access is lost

Examine relationships among:

- Root credentials.
- Issued sessions or tokens.
- Delegated permissions and identities used by workers.
- Permission caches or account status caches.
- Previously issued download links or outputs.

A token may be validated differently from the secret used to issue it. A worker can also proceed using its technical identity after the requester's identity is locked.

Therefore, verify at the places where actions can continue causing harm, rather than looking solely at account lock status.

### 7.2. MFA and response permissions have different roles

MFA can protect responder control privileges. It does not automatically resolve stolen tokens, added permissions, or already-accepted tasks.

Authentication and authorization requirements for containment need test cases:

- Responder with proper role and policy-compliant session operates within exact scope.
- Principal lacking role or session conditions cannot alter state.
- Responder authorized only for tenant A cannot apply or lift measures for tenant B.
- A denied lift attempt does not revert actual configuration back to normal.

### 7.3. Restricting data paths

If the goal is stopping continued data export, revoking permission to create new tasks alone may be insufficient. Assess data in queues, workers, storage, caches, and download endpoints.

Conversely, blocking file delivery while letting an attacker keep altering permissions or creating new identities may fail to contain the incident. Scope must reflect known harm capabilities, not just the first symptom.

## 8. Preserving evidence while limiting damage

### 8.1. Which data must be kept?

Depending on the incident, this may include:

- Authentication, authorization, API operation, and administrative action logs.
- Events for task creation, execution, and result downloads.
- Configurations, deployment versions, and permission states.
- Ephemeral connection info or system state.
- Decision, action, and containment outcome milestones.
- Data needed to determine scope and impact.

Collect only what is necessary per objective, scope, and authority. Investigative artifacts can contain sensitive data or secrets, so they must be protected, access-restricted, and retention-managed.

### 8.2. Recording provenance and handling history

An artifact should have an identifier, source, collection timestamp, collector person or mechanism, method, and appropriate chain-of-custody history.

Hash values assist integrity checking of a collected copy. They do not by themselves prove source data was never altered or the collector was authorized.

[NIST CSF 2.0, RS.AN](https://nvlpubs.nist.gov/nistpubs/CSWP/NIST.CSWP.29.pdf) addresses recording investigative activities and preserving integrity and provenance of incident data. This must be reflected in logging and artifact management requirements.

### 8.3. Do not turn one operation order into an absolute rule

Some actions can destroy volatile data; waiting to collect every artifact can let damage continue. Plans must specify how to decide when these goals conflict.

Do not default to always powering off, always rebooting, or always waiting until collection finishes. Choose by scenario and authority, while clearly recording potentially lost evidence and rationale for acting.

Erasing trails, resetting states, or overwriting backups without proper basis can hinder scope determination. Eradication and recovery steps must coordinate with evidence preservation.

## 9. Verifying containment effectiveness

### 9.1. Distinguishing status levels

| Illustrative status | Meaning |
| --- | --- |
| Command received | Control system recorded the request |
| Applying | Components are being updated |
| Enforced | Confirmation exists that the measure is applied at known points |
| Verified within scope | Evidence exists that the behavior is blocked at defined points |
| Partially applied | Some targets not yet met |
| Unknown | Insufficient reliable information to confirm |
| Failed | Evidence shows action could not execute or target remains violated |

This is a status design for the lesson, not mandatory labels from a standard.

An unresponsive node must not automatically be considered safe. Alternative verification measures or channels are needed, or continue recording explicitly that that scope is not yet controlled.

### 9.2. Behavioral evidence

Checks may be needed for:

- New requests with blocked identities cannot execute the action.
- Queued tasks are not started or delivered out of policy.
- Already-generated files and download links no longer serve held-scope data.
- Isolated workloads no longer have forbidden connections.
- Legitimate actions outside scope still meet agreed conditions.
- Audits and control state match actual changes.

A log stating "command succeeded" alone does not prove backend permissions or connections are blocked. Nor is observing no new alerts sufficient if the monitoring channel itself was disrupted.

### 9.3. Bounded confirmation

Conclusions should state:

- Controlled scope.
- Verification timestamp and basis.
- Blocked harm paths.
- Unverified paths, systems, or third parties.
- Assumptions in use.
- Conditions requiring expansion of action.

"Containment verified for tenant A export flow" differs from "incident fully resolved." If the related identity is found to hold permissions elsewhere, analyze and adjust scope.

## 10. Sustaining measures in distributed systems

### 10.1. Desired state must be persisted

In-memory feature flags can be lost on restart. Newly added nodes may not have received the command, and restoring old snapshots can make restriction mode disappear.

Specify:

- Authoritative state source.
- How new or restarted nodes obtain state.
- Behavior when state cannot be read.
- How synchronization delays or enforcement failures are reported.
- Conditions allowing a component to start processing again.

Not every function needs the exact same behavior when the control plane is lost. Choose behavior based on function risk and availability requirements.

### 10.2. Repeated and out-of-order commands

A resent operation must not inadvertently lift measures or produce unintended effects. Operation IDs and appropriate idempotency handling are needed.

An old "reopen" command arriving after a newer "hold" command must not win simply by arriving late. State versioning or appropriate coordination mechanisms can ensure the current decision is enforced.

Requirements should describe the outcome to preserve; specific technical choices belong to design and require verification.

### 10.3. Review deadlines are not automatic reopening

A temporary measure must be reviewed on time. If no change decision exists, the system should not automatically assume the threat has ended merely because the projected duration elapsed.

If a type of measure must auto-expire for business reasons, that must be explicitly decided along with expiration behavior, alerts, and handling procedures. Do not let automatic expiration become a hidden assumption of the response mechanism.

## 11. Example: containing an exposed data export identity

### 11.1. Hypothetical context

A multi-tenant document platform has an integration identity svc-export-A serving tenant A. Monitoring detects anomalous export activity tied to a credential of this identity.

Initial analysis indicates:

- The credential can create export tasks for tenant A.
- There are queued tasks, some running tasks, and already-generated files.
- Some download links were issued prior to detection.
- Insufficient evidence exists to conclude other identities are affected.
- Further checks on permission scope and related activity are needed.

The organization decides to apply a containment package within the known scope:

1. Block the related credential.
2. Hold the entire export and result delivery flow for tenant A.
3. Handle queued or running tasks per hold policy.
4. Restrict in-scope already-generated result download paths.
5. Maintain logging and out-of-scope functions per decision.
6. Continue investigating identities, permissions, and potentially accessed data.

Holding all exports for tenant A also affects legitimate users in that tenant. This is a weighed impact, not a sign the measure only affects attackers.

### 11.2. Distinguishing blocked identity and held functional scope

Revoking a credential stops the principal from continuing to use it on paths enforcing revocation. Tenant A's export hold mode must also block delivery via other paths in scope, even with a newly issued valid token.

Therefore, re-issuing a service secret must not automatically make the hold mode disappear. Restoring an identity and reopening a function are two related yet distinct decisions.

If investigation discovers this identity holds permissions beyond tenant A, the plan must be adjusted. Do not use the example's hypothetical bounds to ignore new evidence.

### 11.3. Illustrative timeline

In this lesson, the revocation limit and delivery-blocking package effectiveness limit are assumed to be 120 seconds from durable storage of a valid command. Values serve only to illustrate measurement.

| Timestamp | Observation | Appropriate conclusion |
| --- | --- | --- |
| 09:00:00 | Anomalous signal detected | Needs triage and determination of appropriate action |
| 09:03:00 | Initial scope decided | Measure authorized but effectiveness not yet proven |
| 09:04:00 | Valid command durably stored | Technical measurement milestone starts for the example |
| 09:04:30 | API blocks credential; one worker unconfirmed | Cannot yet report package complete |
| 09:05:00 | Tasks held, yet one old download path still serves data | Containment only partially applied |
| 09:05:40 | In-scope paths verified blocking properly; out-of-scope control passes | Basis exists to confirm effectiveness within stated scope |
| Afterward | Continue monitoring, investigation, and root cause handling | Not synonymous with incident completely eradicated |

In the example, command-to-verified-effectiveness takes 100 seconds. However, time from first signal to that milestone is 5 minutes 40 seconds. The two metrics answer different questions.

Do not shift the start milestone to when the last worker received the command to make numbers look prettier.

### 11.4. What must be verified

- Old credentials cannot perform blocked actions.
- No new export tasks can be created in tenant A.
- Backlogged tasks do not deliver results out of policy.
- In-scope pre-existing download paths stop serving held data.
- New or restarted nodes retain the proper state.
- Tenant B is not blocked by a scope-assignment bug.
- Response operations are audited and do not leak secrets.
- Any data already sent prior to the measure is recorded separately for impact investigation.

One cannot rely solely on a log saying "API key locked" to conclude all items above are satisfied.

## 12. Designing containment tests and drills

### 12.1. Separating technical checks from coordination drills

| Evaluation level | What it can prove |
| --- | --- |
| Component testing | Permission decisions, state transitions, and duplicate command handling |
| Integration testing | API, identity, queue, and worker jointly enforce scope |
| Deployment configuration review | Actual nodes, network paths, and data stores are affected |
| Technical drill | Measure timings and behavior in controlled scenarios |
| Tabletop | Roles, decisions, coordination, and information needed to act |

A tabletop may uncover that nobody holds authority to lift a measure, yet does not prove old tokens are rejected within 120 seconds. Conversely, passing API tests does not prove the on-call team can determine the right scope and coordinate with vendors.

### 12.2. Verification scenario matrix

| Scenario | Expected outcome |
| --- | --- |
| Authorized responder creates command | Command recorded in exact scope and audited |
| Unauthorized principal creates or lifts command | Containment state unchanged |
| Repeated command sent | State does not flip or expand unintentionally |
| Old lift command arrives after new hold command | Current decision remains respected |
| Old token calls API after revocation limit | Cannot execute blocked action |
| Task queued prior to command | Held or handled per policy, no unauthorized delivery |
| Already-generated file or download link | Does not serve held-scope data per defined limit |
| One node unresponsive | Reports unknown or partially applied; does not report full success |
| Restart or scale-out adding new node | Restricted state is preserved |
| Out-of-scope tenant executes control function | Not blocked outside stated decision |
| Review deadline reached without lift decision | Measure not automatically treated as no longer needed |
| Valid lift after meeting criteria | Reopens exact scope, verified and audited |
| Restore from old backup | Does not lose state or reopen out of process |

Test conditions must match the contract. If the system lacks pre-issued download link types, explicitly note non-applicability instead of making an unverified blanket claim.

### 12.3. Illustrative test scenario

~~~text
Objective:
Verify tenant A export hold mode does not block only new tasks.

Preparation:
- Queued tasks, running tasks, and generated files exist for tenant A.
- Control account, data, and tasks exist for tenant B.
- Observation points and timestamps are defined.
- Executor holds proper containment permissions in the test environment.

Execution:
1. Issue hold command for tenant A exports.
2. Record durable storage timestamp of the command.
3. Attempt to create new tasks and download in-scope results.
4. Observe existing tasks and previously issued download paths.
5. Add or restart a component in the test scenario.
6. Verify state, audits, and tenant B control activity.

Pass when:
- Effectiveness limit and specified behaviors are met.
- No data delivery occurs outside hold policy.
- State across restarts is accurate.
- Impact scope and evidence are clearly recorded.

Fail or insufficient evidence when:
Any path still delivers against policy, a node's state is unknown,
or required timestamps and outcomes cannot be reconciled.
~~~

The template describes test intent only; implementation depends on architecture and authorized scope.

### 12.4. Observing failures and degraded scenarios

Test failures that cause partial application: lost connectivity to enforcement points, policy system failures, slow queues, vendor API limits, or disrupted logging channels.

Expected outcomes must be specified: maintain restrictions, switch to alternate method, escalate, or limit functionality. Never assume a timeout means success.

## 13. Measuring and reporting effectiveness

### 13.1. Defining milestones before calculating time

Record:

- First signal received.
- Incident triaged or confirmed per process.
- Measure decision made.
- Command durably recorded.
- Applied per enforcement point.
- Effectiveness verified per scope.
- Measure adjusted or lifted.

When using metrics such as time to containment, clearly state start milestone, end milestone, and conclusion criteria. Do not use the same name for measurements with different meanings.

### 13.2. Do not report only average time

A few fast incidents can mask slow or incomplete cases. Reports may need:

- Durations per incident and priority level.
- Rate of targets applied or verified.
- Count of failed or unknown targets.
- Harm paths still open.
- Out-of-scope disruption.
- Instances where measures were lost after restart or recovery.
- Missing evidence and vendor dependencies.

Incomplete cases must not be dropped from reports merely because they lack an end timestamp to compute duration.

### 13.3. Sample status record

~~~text
Incident: INC-EXPORT-A
Objective: Prevent continued data export and delivery within defined scope
Scope: Related identity and tenant A export flow
Command: Reference authoritative record and state version
Timestamps: Signal, decision, command storage, enforcement, and verification
Outcome: Per API, worker, and download path
Limitations: Unverified systems or data
Business impact: Held functions and out-of-scope controls
Evidence: References to protected artifacts
Next steps: Investigate, expand scope, or prepare recovery
Owners: Coordination role and system owner
~~~

Template fields must be populated concretely during real incidents. Do not use a single aggregate status to hide unclear parts.

## 14. Lifting containment and transitioning to recovery

### 14.1. Reopening conditions

Depending on the incident, verification may require:

- Impact scope assessed sufficiently to make decisions.
- Related intrusion paths or harm capabilities handled.
- Target identities, permissions, and configurations verified.
- Data and artifacts needing preservation managed.
- Backlogged tasks and temporary files handled properly.
- Logging and detection capabilities ready.
- Authorized party approves reopening scope.
- Means exist to monitor and reapply restrictions if new signs appear.

Do not reopen solely because alerts stopped or because a new key was issued. Unauthorized permissions, tasks, or download paths independent of that key may remain.

### 14.2. Partial reopening when appropriate

Verified functions or scopes may be restored first while keeping restrictions on parts lacking sufficient basis.

Each opening needs the same clarity: who decides, which scope, which configuration version, verification criteria, and what to do if wrong.

Reversing a technical operation is not always safe recovery. Removing a rule might restore an uncleaned or unassessed data path.

### 14.3. Turning lessons into SDLC requirements

After an incident or drill:

1. Identify which capabilities were missing or failed.
2. Write measurable requirements with principal, scope, and limits.
3. Link to risks and designs needing changes.
4. Add tests and test data.
5. Save evidence of the new version.
6. Update runbooks and operational responsibilities.
7. Maintain regression cases for fixed flaws.

For example, discovering "API locked yet old export still downloadable" should lead to requirements and designs for data delivery paths. Adding a line to an operational checklist may be insufficient if the platform lacks technical capability.

## 15. Common mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Equating command receipt with effectiveness | Reports success before enforcement points update | Separate states and perform behavioral verification |
| Only locking the account | Tokens, tasks, or download paths continue causing harm | Analyze entire identity and data chain |
| Blocking only at UI or one gateway | Direct or backend call paths remain | Inventory interfaces and enforcement points |
| Fixing scope to initial assumption | Misses newly related activity | Update scope based on evidence |
| Measures lost on restart | System reopens outside decision | Persist state and check new nodes |
| Auto-lifting on projected date | Threat persists while restriction disappears | Distinguish review deadlines from termination conditions |
| Cutting all telemetry unintentionally | Cannot assess scope and effectiveness | Protect essential observation paths or document limits |
| Collecting all data indiscriminately | Creates more copies and sensitive data access | Restrict artifacts by objective and authority |
| Deleting or rebooting out of habit | Loses evidence or increases disruption | Decide by scenario and record actions |
| No lift authority or backup | Service held unmanaged | Design responsibilities and permissions upfront |
| Not testing out-of-scope | Measure impacts other tenants or functions | Include appropriate control groups in testing |
| Calling containment complete resolution | Ignores root cause, impact, or recovery conditions | Keep separate goals and evidence per activity |

## 16. Readiness criteria for containment requirements

This checks specification and verification capability, not a claim that every incident can be completely contained.

- [ ] Specific incident scenario and harm to prevent exist.
- [ ] Containment units and technical scope are defined.
- [ ] Authorized person or mechanism exists to execute and lift measures.
- [ ] Triggering conditions, actions, and automation bounds are clear.
- [ ] Authentication and authorization of control paths are tested.
- [ ] Tokens, sessions, delegated permissions, and caches are considered.
- [ ] Queued tasks, running tasks, files, and old download paths are considered.
- [ ] Timestamps, effectiveness limits, and measurement methods exist.
- [ ] Command received, enforced, verified, and partially applied are distinguished.
- [ ] Behavior exists when an enforcement point is unresponsive.
- [ ] State persists across restarts, scaling, and recovery.
- [ ] Logging and evidence are protected, with proper provenance and history.
- [ ] Business impact and out-of-scope functions are identified.
- [ ] Criteria exist for lifting containment and recovery conditions.
- [ ] Temporary measures have an owner and review schedule.
- [ ] Technical tests and coordination drills produce corresponding evidence.
- [ ] Discovered gaps feed back into the requirements lifecycle.

## 17. References

- [NIST SP 800-61 Rev. 3 — official publication page](https://csrc.nist.gov/pubs/sp/800/61/r3/final): incident response in risk management per CSF 2.0.
- [NIST SP 800-61 Rev. 3 — full text](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-61r3.pdf): RS.MI-01 on containment, RS.MI-02 on eradication, and related recovery outcomes.
- [NIST Cybersecurity Framework 2.0](https://nvlpubs.nist.gov/nistpubs/CSWP/NIST.CSWP.29.pdf): Respond, Incident Analysis, Incident Mitigation, and Recover outcome categories.
