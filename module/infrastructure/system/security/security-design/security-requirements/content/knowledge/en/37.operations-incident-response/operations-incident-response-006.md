# Recovery: specifying and verifying safe recovery requirements after an incident

## 1. What must recovery restore?

After an incident, an application returning HTTP 200 is not enough to conclude recovery succeeded. The system might still use exposed keys, restore old administrative privileges, serve tampered data, or operate without audits.

Recovery is the process of returning affected services and operations to an acceptable state, with verified data, protective mechanisms, and operational capability. In this lesson, the focus is recovery after an information security incident, not merely restarting failed components.

In the Operations and Incident chapter of the Security Requirements module, the task is translating recovery objectives into concrete requirements: which services to recover, to which data point, with which permissions and configurations, within what deadline, and based on what evidence.

NIST SP 800-61 Rev. 3 places response and recovery activities in the context of cybersecurity risk management. This approach links preparation, incident handling, and resilience improvement rather than treating recovery as an isolated technical operation. [Source: NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final).

After this lesson, learners can:

- Distinguish data restoration from safe service recovery.
- Specify RTO, RPO, dependency order, and readiness criteria.
- Link recovery with authentication, authorization, data, logging, and key management.
- Design phase-transition conditions, reconnection, and responses when verification fails.
- Define evidence, drill scenarios, and post-incident improvement requirements.

Requirement IDs, thresholds, durations, and scenarios in this lesson are examples for a hypothetical system. They must be adjusted per business impact analysis, risks, and applicable obligations; they are not default values from a standard.

## 2. Distinguishing related activities

| Activity | Purpose | What that activity alone does not prove |
| --- | --- | --- |
| Backup | Create copies usable for defined purposes | Copy is still accessible, clean, and able to restore business operations |
| Restore | Bring data or state back from a recovery source | Service is safe, permissions are right, or data was not previously altered |
| Failover | Shift operations to another component or environment | Target environment lacks the same vulnerability or bad data |
| Containment | Limit incident scope and harm capability | Root cause handled or system meets conditions to operate again |
| Eradication | Address threat root cause, presence, or persistence in defined scope | All business functions are ready |
| Recovery | Restore services and protection capability under accepted conditions | Zero unknowns remain or all risk is zero |
| Business continuity | Maintain critical operations, possibly via alternate methods | Entire original system has been recovered |

Activities can overlap. The recovery team can prepare environments while the incident team continues investigating. However, returning a component to service must satisfy agreed conditions for that component and scope.

Do not assume "newest copy" means "best copy." A recent backup may already contain tampered data or compromised configurations, whereas an older copy creates a data-loss interval exceeding targets.

## 3. Starting from business services and dependency maps

Recovery priority units should tie to business functions and impact, not merely hostnames.

For example, an invoicing export function may depend on:

- Admin identities, user authentication, and revocation mechanisms.
- DNS, system time, networking, and connectivity policies.
- Keys, application secrets, and backup source access permissions.
- Databases, file storage, queues, and workers.
- Artifacts, configurations, and deployment policies.
- Audits, monitoring, and incident coordination channels.
- External systems receiving notifications or transactions.

Restoring a database first without decryption keys or proper login credentials can render the backup unusable. Restoring workers before reconciling queues can replay already-completed operations.

### Tiers and ordering

An order can be defined:

1. Capabilities needed to execute recovery: admin rights, documentation, communication channels, and artifact sources.
2. Trust foundations and security dependencies.
3. Data and business services by priority.
4. Lower-criticality functions and backlogged work.

This is an illustrative planning approach, not a fixed order for every system. Dependency maps must identify circular dependencies and bootstrap methods when primary infrastructure is unavailable.

NIST SP 800-184 emphasizes planning, prioritizing resources, building playbooks, testing, and improving recovery. Those themes can structure recovery requirements across the development lifecycle. [Source: NIST SP 800-184](https://csrc.nist.gov/pubs/sp/800/184/final).

## 4. RTO, RPO, and readiness conditions

### 4.1. RTO is a target, not a task name

Recovery Time Objective is the recovery time target. To verify it, define start milestone and completion conditions for the exact service.

In the example:

- t0 is the time the service is disrupted by the defined simulated incident.
- t_ready is when the function meets all agreed readiness conditions.
- Observed recovery time is t_ready - t0.
- RTO of the invoice export function is assumed to be at most 2 hours.

If the contract's t0 is disruption time, do not measure only from when an engineer starts restoring. Detection, coordination, and preparation time can affect the result.

### 4.2. RPO ties to actually recoverable data

Recovery Point Objective defines the target data point to recover. Under time-based measurement in the example:

- t_data is the latest consistent data milestone recoverable before t0.
- Data loss interval in time is t0 - t_data.
- RPO is assumed to be at most 15 minutes.

Backup file creation timestamp is not automatically t_data. A recent snapshot might still lack consistent transactions or required dependencies.

### 4.3. "Readiness" must include security

t_ready should not be merely when processes run or health checks return 200. Concrete conditions are needed for functionality, data, authentication, permissions, keys, audits, and operational limits.

If the organization permits partial recovery, define that service level and separate targets. Opening read-only mode does not prove RTO of export or write functions has been met.

## 5. Translating objectives into recovery requirements

A recovery requirement should include scope, scenario, preconditions, outcomes, deadlines, owner, and evidence. Do not merely list a backup tool name or write "have a DR plan."

Illustrative requirement set for the invoicing service:

| Code | Requirement | Evidence or acceptance criteria |
| --- | --- | --- |
| REC-01 | Restore invoice export function within 2 hours per defined milestone | Timeline and completed business checks in recovery environment |
| REC-02 | Restore consistent data milestone meeting 15-minute RPO | Transaction milestone, data reconciliation, and loss interval calculation |
| REC-03 | Post-recovery admin and user access rights comply with current policy | Valid cases, forbidden cases, account states, and effective configurations |
| REC-04 | Do not reintroduce secrets or credentials identified as exposed | Rotation plan, revocation results, and dependency checks |
| REC-05 | Data and recovery sources are assessed suitable for the incident | Provenance, integrity checks, contamination assessment, and conclusion limits |
| REC-06 | Mandatory audits and monitoring operate before serving sensitive scope | End-to-end test events, queries, and response when evidence is missing |
| REC-07 | Queues, workers, and external integrations do not cause duplicate side effects or wrong scope | State reconciliation, business keys, and controlled replay cases |
| REC-08 | Return service under approved conditions with handling plan when checks fail | Gate decision, traffic limits, restriction or halt triggers |

Each row must be made concrete per architecture. If a criterion lacks a verification method, that is a specification or observability gap to address prior to an incident.

### Five security requirement groups in recovery

**Authentication:** restore mechanisms recognizing proper principals, administrative methods, and revocation capabilities; do not open indefinite temporary login paths.

**Authorization:** reconcile effective permissions against authoritative sources. Old snapshots can bring back locked accounts or revoked permissions.

**Data:** check sources, consistency, encryption, and usage scope. Copies used for recovery also need protection in transit and at rest.

**Logging:** maintain capability to record who changed what during recovery and observe the service after reopening.

**Recovery:** prove business functions, timings, and data milestones meet targets, along with remaining limitations.

The groups are interdependent. An application with data yet lacking trusted identities or mandatory audits may still fail service readiness conditions.

## 6. Preparing recovery capabilities before an incident

### 6.1. Data sources and recovery environments

Specify copy types, versions, locations, permissions, protection mechanisms, and how usable copies are identified. A source sharing compromised administrative privileges may no longer provide desired independence.

Design questions include:

- Can compromised privileges in the primary environment modify or delete backups?
- Are keys needed to read backups available when primary management systems are disrupted?
- Is there enough history to pick a point prior to suspected intrusion time?
- Can a recovery environment be built without depending entirely on affected infrastructure?
- Are documentation, artifacts, and trusted configs accessible via an appropriate path?

Immutable or offline storage can help protect recovery sources, yet permissions, keys, retention, and usability still require checking. A product feature name alone is not sufficient evidence.

### 6.2. Identities, secrets, and emergency access

Establish upfront how administrative access works when the normal IdP or systems are unavailable: authorized personnel, activation conditions, authentication, scope, audit, and termination timing.

Secret rotation plans must account for dependency order. Rotating or destroying the sole key able to read backups before having a transition plan can block recovery. The Canadian Centre for Cyber Security notes avoiding changing credentials needed for restoration in ways that lose recoverability, and guides recovering in an isolated clean environment. [Source: Ransomware playbook ITSM.00.099](https://www.cyber.gc.ca/en/guidance/ransomware-playbook-itsm00099).

Retaining keys needed to decrypt historical backups does not mean continuing to use exposed secrets for running services. Clearly separate purposes, permissions, and rotation plans.

### 6.3. Executable procedures

Playbooks must be concrete enough that on-call engineers know preconditions, inputs, outputs, owners, expected durations, and stop points. Methods to contact and authenticate coordinators are needed when normal channels are no longer trusted.

A checklist without an owner or without knowing where to obtain keys has little value during an incident. Execution capability must be verified through appropriate drills.

## 7. Gated recovery workflow

An illustrative flow:

~~~mermaid
flowchart TD
    A["Activate recovery per incident scope"] --> B["Select source and data point"]
    B --> C["Build environment, restore foundation controls"]
    C --> D["Restore data and functions"]
    D --> E{"Meet data, security, and business criteria?"}
    E -->|"Not met"| F["Keep limits, address cause, and re-verify"]
    F --> C
    E -->|"Met"| G["Reopen per decided scope"]
    G --> H["Heightened monitoring and reconciliation"]
    H --> I{"Stable per exit criteria?"}
    I -->|"No"| F
    I -->|"Yes"| J["Close recovery phase, track improvements"]
~~~

This flow does not replace investigation or containment workflows. If checks uncover signs the threat remains active, coordinate back with incident coordination rather than simply running restore again.

### Gate 1: sufficient basis to select source

Identify source, data milestone, verification method, impact scope, and unknowns. Do not pick solely by newest timestamp.

### Gate 2: environment and foundation controls ready

Confirm the recovery environment has suitable connectivity boundaries, controlled artifacts and configurations, accurate admin identities, and active observability mechanisms.

### Gate 3: data and business checks pass

Check consistency, referential keys or required business invariants, data milestone, task states, and relevant transactions. Test both allowed behaviors and behaviors that must be denied.

### Gate 4: traffic transition authorized

Authorized decision makers decide based on evidence, scope, residual risk, and transition criteria. Partial reopening is possible if separate criteria exist for that service level.

Before allowing data writes, identify the authoritative source and handle old nodes possibly returning. Two sides accepting writes simultaneously can produce inconsistent data.

### Gate 5: monitoring and closure

Monitor business and security signals for the defined duration. If signs of re-intrusion, data errors, permission bugs, or missing mandatory audits appear, execute prepared responses.

Returning the service does not mean immediately deleting investigation environments or incident data. Retention, handoff, and handling of evidence must follow related processes.

## 8. Assessing recovery sources and trusted data

### 8.1. File integrity does not equal clean data

Appropriate checksums or signatures can help verify an artifact is unchanged relative to a trusted reference source. They do not prove the copy lacks unauthorized changes existing before the backup was taken.

Combine appropriate grounds:

- Provenance and permissions to create, modify, or delete backups.
- Data milestone and potentially affected time interval.
- Known technical indicators within investigation scope.
- Comparing configurations, artifacts, and data against trusted baselines.
- Business invariants and independent reconciliation sources when available.
- Test restoration results in controlled environments.

A malware scan finding nothing supports conclusions only within that scan's capability and scope. Do not write "definitely clean" without grounds for that level of certainty.

### 8.2. Nearest recovery point may be unusable

If the newest copy already contains tampered data, choosing an older copy may be necessary yet increases data loss. When that interval exceeds RPO, record non-compliance and escalate decisions per authority.

Transaction reconstruction from trusted sources may be considered, yet must evaluate each data type. Replaying the entire change log could reintroduce the very unauthorized operations. Do not assume replay proves every transaction is valid.

### 8.3. Components do not share the same point in time

Databases, object storage, queues, search indexes, and external systems may sit at different milestones. Identify the authoritative source for each state and how to handle discrepancies.

For instance, a database records an invoice issued while a queue from an old backup still holds the send task. If workers run immediately, customers may receive duplicates or an integration may be called again.

Requirements must specify business keys, idempotency within supported scope, and reconciliation before replay. When uncertain whether an external transaction completed, follow a specific handling procedure rather than unconditionally resending.

## 9. Scenario: recovering the invoicing service after intrusion

### 9.1. Context

Suppose a worker's credentials were exposed. Evidence shows data was tampered with during an interval and the invoice export service had to stop for handling.

Approved targets are 2-hour RTO and 15-minute RPO, alongside criteria REC-03 through REC-08. The service reaches readiness only when functions, data, authentication, permissions, and audits meet defined criteria.

Incident and recovery teams determine a backup with a consistent data milestone at 08:50 is suitable based on collected evidence. A newer copy at 08:58 lacks sufficient trust basis because it falls within the affected window.

### 9.2. Illustrative timeline

| Timestamp | Event | Meaning for requirements |
| --- | --- | --- |
| 08:50 | Consistent data milestone of chosen recovery source | Used as t_data, not file modification time |
| 09:00 | Invoice export function disrupted | Measurement contract t0 |
| 09:15 | Recovery activated, scope and source recorded | Coordinator and gating basis present |
| 09:30 | Recovery environment, admin rights, and platform dependencies ready | Not synonymous with business recovered |
| 09:50 | Data restore complete, health check returns 200 | Confirms only one technical step |
| 10:10 | Testing detects old permissions appearing in snapshot | Service not yet allowed to reopen per permission criteria |
| 10:30 | Current permission state applied, related queues and configs handled | Changes require re-verification |
| 10:45 | Data, permissions, functions, audits, and reopening checks pass | t_ready confirmed per scope |
| After 10:45 | Controlled reopening and heightened monitoring | Watch stability conditions and response triggers |

Calculate results per contract:

~~~text
Observed recovery time:
  10:45 - 09:00 = 1 hour 45 minutes
  <= 2-hour RTO target

Data loss interval in time:
  09:00 - 08:50 = 10 minutes
  <= 15-minute RPO target
~~~

Do not use 09:50 as t_ready when permission criteria were only met at 10:45. Furthermore, arithmetic results hold validity only when bases for data milestones and readiness criteria are verified.

### 9.3. Security items requiring confirmation

**Access credentials:** exposed worker secrets can no longer access systems; replacement secrets are issued in exact scope and dependencies updated.

**Permissions and sessions:** revoked accounts, permissions, or sessions do not resurrect from restoring an old snapshot. Current permission sources and re-application methods must be recorded.

**Data:** business relationships and values are verified via appropriate reconciliation sources; do not check only record counts.

**Workers:** backlogged tasks are classified rather than automatically replaying everything. Completed or uncertain operations are handled per process.

**Audits:** recovery operations and post-reopening behavior are reconciled via correlation IDs, principals, and timestamps. Do not write new secrets into records.

**Entry path:** remediation and restrictions are confirmed by responsible teams within decided scope. If the vulnerability or related access capability is insufficiently controlled, restoring data does not resolve re-intrusion risk.

### 9.4. What if only a trusted copy from 08:35 exists?

The data loss interval would be 25 minutes, exceeding the 15-minute RPO. Do not edit t0 or pick a different file timestamp to report compliance.

Assess ability to reconstruct data from trusted sources, business impact, and continuity options. If transitioning to a limited service level under a separate decision, report that level clearly; do not use it to conclude the entire original recovery contract passed.

If the contract's readiness criteria include unmet data targets, record insufficient conditions to complete recovery under that contract.

## 10. Returning the service without reopening the incident

### Shifting traffic partially

Reopening can proceed by functional group, user group, or defined traffic share. Each step needs success signals, observation window, and stop conditions.

For instance, one step reopening read functionality must not automatically start data-writing workers. Decision scope must track components and side effects.

### Heightened monitoring

Signals should tie to the incident and requirements:

- Anomalous logins, permission usage, or secret usage.
- Out-of-scope configuration and data changes.
- Discrepancies among invoice states, export files, and queues.
- Duplicate tasks or integrations.
- Missing audit events, ingestion latency, or source data loss.
- Business errors, availability, and processing duration.

Absence of alerts does not prove no issues remain if observation sources are not yet confirmed operating.

### Stopping or rolling back

When discrepancies appear, responses can be restricting a function, isolating a component, holding traffic at current levels, or returning to incident coordination. Pre-define decision makers and data impact.

Rollback must not be understood simply as running an old snapshot again. Once the new environment accepts writes, reverting to an old source can lose transactions or reintroduce compromised state. Plans must handle data and permissions on both sides.

### Closing recovery with clear criteria

Closure criteria should cover service state, data scope, security controls, monitoring outcomes, residual risks, operational handoff owners, and items to watch.

Recovery does not regain confidentiality of externally copied data. If the incident potentially exposed data, investigation, impact management, and related obligations continue per appropriate scope even after the service operates again.

## 11. Testing recovery capabilities before they are needed

An untested plan can miss time needed to acquire access, missing keys, inaccessible docs, or out-of-scope dependencies.

Verification levels can be combined:

| Level | What it checks | Limits |
| --- | --- | --- |
| Tabletop | Decisions, roles, order, and difficult scenarios | Does not prove actual restore, timing, or data |
| Data restore test | Backup readability and consistency in scope | May lack business dependencies |
| Integrated drill | Identities, keys, data, networking, apps, and audits | Must record differences from target environment |
| Controlled service failover | Ability to shift traffic and operate under conditions | Does not automatically represent every incident type |
| Failure scenario test | Response when source, key, permission, or dependency fails | Covers only designed scenarios |

Frequency and scope should follow criticality, architectural changes, and incident experience. After impactful changes like changing backup stores, IdP, key management, or queues, assess what must be re-verified.

### Scenarios to consider

- Latest backup is unusable or lacks sufficient trust basis.
- Primary key management system is unavailable.
- Normal IdP or admin channels are affected.
- Revoked permissions reappear after restore.
- Queues and databases sit at different data milestones.
- Audits fail to receive events in the recovery environment.
- Old nodes return after write authority shifted.
- Docs or artifact sources depend on the disrupted environment itself.

Each scenario needs expected outcomes and stop points, not merely the goal "test if it runs."

### Test criteria must include forbidden behaviors

Examples:

- Properly authorized users execute business operations on restored data.
- Users from the wrong organization cannot read another organization's data.
- Revoked credentials do not work again.
- Workers do not cause duplicate side effects in defined cases.
- Emergency mode does not expand permissions out of scope and expires per criteria.
- When mandatory security conditions are missing, traffic transition is blocked or restricted per policy.

Running only valid business cases does not prove post-recovery protections remain accurate.

### Representativeness of measurements

If testing on small data, faster networks, or skipping many dependencies, record limitations clearly before using results to support RTO/RPO.

Do not multiply one file's restore time by file count and call that service recovery time. Access steps, decryption, data checks, reconciliation, and traffic shifting can dominate.

## 12. Evidence for recovery requirements

A recovery or drill record should retain:

1. Incident or drill ID, scope, and scenario.
2. Versions of requirements, criteria, and playbooks used.
3. Catalog of services, dependencies, and execution order.
4. Recovery source, data milestone, and selection basis.
5. Related artifacts, configurations, policies, and permission states.
6. Timeline including t0, key steps, t_data, and t_ready.
7. Results of data, business, authentication, permission, and audit checks.
8. Deviations, residual risks, reopening decision, and limitations.
9. Post-reopening monitoring results and closure conditions.
10. Remediation items, owners, and re-verification cases.

Example internal summary:

~~~text
Recovery record: REC-RUN-042
Scope: invoice export service and listed access paths
Scenario: data tampered and worker credentials exposed
Requirements: REC-01 ... REC-08, agreed version

Service interruption: 09:00
Recovered consistent data point: 08:50
Restore job completed: 09:50
Security and business readiness confirmed: 10:45

Observed recovery time: 1 hour 45 minutes
Observed data-loss interval: 10 minutes
RTO target: 2 hours
RPO target: 15 minutes

Evidence: references to timeline, tests, configs, and audits
Limitations: unassessed scopes or remaining assumptions
Decision: authorized party, timestamp, reopening scope
Follow-up: items to handle and closure criteria
~~~

This is an information template, not a report that this scenario was executed on a real system.

Keep proper evidence of data sources and how milestones were determined; a manually filled timeline does not by itself prove events occurred that way.

Secrets, tokens, and recovery keys must not appear intact in shared reports. Use safe references to appropriately permissioned sources. Also protect logs and incident data when copied to recovery environments.

## 13. Responsibilities and communication in recovery

| Role | Illustrative responsibility |
| --- | --- |
| Incident coordinator | Hold scope, priority, phase-transition decisions, and team coordination |
| Service / business owner | Define impact, minimum functions, and readiness criteria |
| Infrastructure / recovery team | Build environments, execute steps, and record timeline |
| Identity and security team | Confirm permissions, secrets, controls, and threat-related conditions |
| Data owner | Assess consistency, data milestones, and business reconciliation |
| Observability / operations team | Confirm audits, monitoring, and handling capability for discrepancies |
| Authorized decision maker | Accept reopening scope and residual risk within delegated limits |
| Communications and obligations lead | Align content, audience, timing, and notification basis |

Names and assignments vary by organization. Crucially, do not let the person executing restore infer they hold full authority to reopen business operations or accept data loss.

Status updates must distinguish "restore finished," "verification finished," "serving limited scope," and "recovery complete." An overly early "restored" notice can cause other teams to resend traffic or run unauthorized tasks.

If contractual or regulatory notification obligations apply, responsible roles must determine what applies. Do not use an unconfirmed generic deadline in place of reviewing incident scope.

## 14. Post-recovery: turning lessons into requirements

Improvement goals aim to fix evidence-backed gaps, not merely edit document wording.

Examples:

| Observation | Requirement or change to consider |
| --- | --- |
| Long delay obtaining backup read rights | Specify and drill emergency access paths, owners, and controls |
| Keys depended on affected infrastructure | Add key access or recovery capability with security constraints |
| Old permissions resurrected | Add permission-state reconciliation and post-restore testing |
| Queue replayed completed operations | Add reconciliation, business keys, and controlled replay cases |
| Audits worked only in primary environment | Include observability in recovery readiness criteria |
| Trusted copy too old for RPO | Review data strategy, retention, and impact-detection mechanisms |
| Unclear who may reopen functions | Clarify authorities, phase-transition criteria, and decision bounds |

Each item needs an owner, risk-based priority, implementation milestone, and verification method. Requirement changes must be versioned and linked to corresponding incident lessons.

Do not alter RTO/RPO targets merely to report the previous drill passed. If targets must change due to impact or real capability, that is a new decision with grounds and authority.

## 15. Common design errors

| Error | Consequence | Adjustment |
| --- | --- | --- |
| Treating backup success as recovery pass | Unknown whether data and business work | Test restoration and check full criteria |
| Measuring only restore time | Omits preparation, verification, and traffic shifting | Measure per service contract milestones |
| Picking newest copy without assessment | May reintroduce compromised state | Identify source, milestone, and trust basis |
| Checking checksums only | Misses bad data existing prior to backup | Combine source, content, and business checks |
| Rotating or destroying keys without dependency check | Loses ability to decrypt needed backups | Order transitions and verify access rights |
| Restoring old identity snapshots | Revoked permissions or sessions may resurrect | Reconcile against current authoritative state |
| Starting workers immediately after database | Replays operations or sends bad data | Reconcile queues and state sources before running |
| Reopening before audits work | Lacks ability to notice re-intrusion or discrepancies | Verify end-to-end observability before sensitive scope |
| Rolling back solely by changing service address | May lose new data or create dual write sources | Prepare data and permission conditions on both sides |
| Announcing recovery complete too early | Teams use service outside permitted scope | Communicate accurate status levels and conditions |

## 16. Recovery specification practice

For a hypothetical invoicing service, build a requirement set covering business scope, RTO/RPO, data sources, dependencies, emergency access, secrets, audits, and reopening criteria.

Design a drill where the newest backup lacks sufficient trust and an old snapshot contains revoked permissions. Define measurement milestones, reconciliation sources, allowed and denied cases, recovery order, queue handling, and evidence to retain.

Then add a scenario where the primary keystore or IdP is unavailable. The plan must show how to maintain controls, which parts cannot recover to target, and decisions needed, rather than bypassing security conditions.

A recovery event must leave evidence of the level to which the service returned, how far data was restored, which controls were verified, and which risks remain monitored. That evidence must feed back into requirements, architecture, playbooks, and tests for subsequent operations.
