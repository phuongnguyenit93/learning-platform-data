# Rollback and recovery

A system change may be properly approved, tested, and deployed yet still cause failures in the live environment. An application may suffer severe errors, performance may degrade, data may be written incorrectly, or an integrated component may stop working. In such cases, the organization must restore the service to a stable state and protect data while preserving the ability to investigate root causes. Two capabilities commonly used are **rollback** and **recovery**.

**Rollback** returns a deployed change or component to its previous version or configuration when that prior state remains safe and suitable. **Recovery** is the process of restoring a system, data, or service to an acceptable operating state following an incident or disruption. Recovery may include rollback, restoring from backups, failing over to a standby environment, rebuilding components, or fixing forward (**roll forward**).

In change governance, rollback and recovery must be prepared prior to deployment. Plans must specify trigger conditions, authorized decision-makers, execution sequence, potentially affected data, fallback options, and how to verify service stability. An unprepared rollback can lose newly created data, reintroduce patched vulnerabilities, or break compatibility with dependent systems.

This lesson focuses on designing, approving, executing, and testing rollback and recovery plans within information security risk governance. Content applies to applications, infrastructure, configurations, data, cloud services, and operationally impactful changes.

## Learning Objectives

After completing this lesson, learners will be able to:

- Distinguish rollback, recovery, restore, and roll forward.
- Determine when to roll back, recover, or roll forward.
- Design rollback and recovery plans tied to change scope and risk.
- Assess impacts on data, transactions, integrations, and consistency.
- Apply RTO, RPO, and suitable recovery objectives.
- Define trigger conditions, roles, authority, and communication channels.
- Execute decision, operation, verification, and event-closure workflows.
- Test recovery options, retain evidence, and improve after exercises or incidents.

## 1. Concepts of rollback and recovery

### 1.1. Rollback

Rollback reverts a modified component to its prior version or configuration. Examples:

- Redeploying the previous application version when a new release causes errors.
- Restoring prior network configurations after a change breaks connectivity.
- Disabling a new feature via a feature flag.
- Shifting traffic back to the old server cluster in a blue-green model.
- Reverting an access policy change that granted overly broad privileges.

Rollback is typically effective when the change is reversible, the prior state still exists, and related components remain compatible. However, rollback is not always safe. If the new version altered data structures, created transactions, or changed protocols, the old version may fail to read or process the new state properly.

### 1.2. Recovery

Recovery aims to restore a service or data after operational status degrades or is lost. Scope can extend beyond a single change:

- Restoring data from backups or consistent replicas.
- Failing over services to a standby region or cluster.
- Rebuilding servers or environments from baseline configurations.
- Restoring necessary keys, certificates, and configurations.
- Restoring connections with vendors or dependent systems.
- Resuming business operations after handling an information security incident.

Recovery does not necessarily return every component to its exact old state. The objective is reaching a secure, intact state meeting operational needs within defined limits. After recovery, the organization may deploy a new fix rather than reverting to the previous version.

### 1.3. Restore and roll forward

**Restore** returns data or a system to a saved recovery point, such as a backup or snapshot. Restore is typically one technique within a recovery plan.

**Roll forward** deploys a new fix or change to bring the system to a working state while retaining valid newly generated data where possible. This approach fits when rolling back would lose data, break compatibility, or reintroduce an old issue.

| Concept | Objective | Example |
|---|---|---|
| Rollback | Reverse a specific change | Revert application to previous version |
| Recovery | Restore service or data to an acceptable state | Fail over to standby region and resume operations |
| Restore | Recover from a selected saved point | Restore database from backup |
| Roll forward | Fix current state with a new change | Deploy a compatible patch to fix a bug without discarding valid transactions |

Concepts can be combined. For instance, recovering a service might combine failing over to a standby environment, restoring data, and rolling the application forward to a verified fix.

### 1.4. Rollback does not equal full recovery

Reverting an application version does not automatically revert databases, queues, configurations, access permissions, or integrated systems' states. A transaction already sent to a payment processor or an email already dispatched externally cannot be recalled by redeploying old code.

Therefore, plans must specify precisely which objects roll back, which require separate recovery, and which states are irreversible. Never describe redeploying an old version as though the entire system returned to its original state.

## 2. When are rollback or recovery needed?

The decision depends on impact severity, nature of the change, reversibility, and operational goals. A minor bug might be handled by toggling off a feature; an error blocking service access may warrant rollback or failover; data corruption may require a dedicated recovery procedure.

### 2.1. Signals to consider rollback

- Error rates exceed defined thresholds post-deployment.
- Service fails performance or availability targets.
- Users cannot complete critical transactions.
- A vulnerability or configuration significantly increasing exposure is discovered.
- Integrations with dependent systems break compatibility.
- Data is written or processed erroneously under new logic.
- Security alerts show the change produces anomalous behavior.
- Mandatory controls are disabled or inoperable.

### 2.2. Signals to trigger recovery

- Service or data can no longer operate.
- Primary environment becomes unusable.
- Data is corrupted, deleted, or inconsistent.
- A security incident requires isolating or rebuilding the environment.
- A vendor or infrastructure region becomes unable to provide service.
- Needed backups or configurations are affected.
- Rollback fails or fails to restore service stability.
- Disruption exceeds the organization's tolerable timeframe.

### 2.3. Not every error calls for rollback

Before deciding, triage the issue:

- If a defect affects only one feature and can be safely disabled, a feature flag may provide rapid mitigation.
- If the new release is faulty yet data remains compatible with the old release, application rollback may fit.
- If data structures changed incompatibly, evaluate roll forward or controlled data conversion first.
- If indicators of compromise exist, isolate and preserve evidence before recovering.
- If the fault originates with an external vendor or infrastructure, rolling back internal code may not resolve the cause.

Base decisions on live facts and safety objectives. Do not automatically roll back solely on an alert if doing so could corrupt data or reopen a remediated vulnerability.

## 3. Recovery objectives: RTO, RPO, and service levels

Recovery plans must align with business needs. Recovery objectives establish how fast the organization must recover and how much data loss is tolerable.

### 3.1. RTO

**Recovery Time Objective (RTO)** is the target duration to restore a service or operation following disruption. RTO must reflect business impact and technical feasibility.

For example, an internal lookup portal can tolerate a longer RTO than a critical transaction processor. RTO is not just server boot time; include detection, decision-making, failover, verification, reopening to users, and backlog processing.

### 3.2. RPO

**Recovery Point Objective (RPO)** is the maximum acceptable data loss, expressed as the time interval of data requiring recovery prior to the disruption point.

For example, with a 15-minute RPO, backup or replication mechanisms must support recovering data with loss not exceeding this target under defined conditions. RPO does not mean every backup automatically meets it; verify backup frequency, replication lag, consistency, and restorability.

### 3.3. Related objectives

- **MTPD/MAO:** maximum tolerable period of disruption before impact becomes unacceptable, per organizational definition.
- **WRT (Work Recovery Time):** time required to clear backlogged work after systems return online.
- **Service level objective:** service targets during normal operations or post-recovery.
- **Recovery capacity:** processing throughput the recovery environment can sustain.

RTO must fit within tolerable disruption limits while accounting for work recovery time. Services may reopen before the entire backlog clears, provided the organization controls queues and unsynchronized data.

### 3.4. Illustrative target-setting example

| Service | Impact of Disruption | Illustrative RTO | Illustrative RPO |
|---|---|---|---|
| Internal portal | Employees temporarily unable to access documents | 8 hours | 4 hours |
| Customer management system | Support and sales operations disrupted | 2 hours | 30 minutes |
| Critical transaction processing | Direct impact on customer transactions and obligations | 30 minutes | 5 minutes |

Figures merely illustrate how targets are expressed. Each organization must determine RTO and RPO from business impact analysis, legal/contractual requirements, architecture, and cost.

## 4. Designing a rollback plan

A rollback plan must be concrete enough for accountable personnel to know what will be reversed, how to execute, stop conditions, and verification methods. A statement like "if errors occur, revert to old version" is not an actionable plan.

### 4.1. Required plan elements

| Element | Content |
|---|---|
| Change scope | Applications, services, configurations, infrastructure, data, or integrations |
| Pre-change state | Known versions, configs, artifacts, schema, and dependencies |
| Trigger conditions | Metrics, errors, events, or decisions initiating rollback |
| Decision-maker | Role holding authority to trigger |
| Implementer | Deployment, operations, or vendor team |
| Execution sequence | Steps and dependency order |
| Data protection | How to preserve valid data created post-change |
| Access control | Required privileges, approvers, and logging methods |
| Fallback plan | Option if rollback fails |
| Verification | Service, data, security, and integration checks |
| Communication | Contacts, channels, and required notifications |
| Evidence | Execution logs, versions, timestamps, and outcomes |

### 4.2. Capturing pre-change state

Before deploying, capture details sufficient to recreate or revert to the prior state:

- Application version and build ID.
- Tested and approved artifacts.
- Configurations, parameters, environment variables, and feature flags.
- Schema version and database migration state.
- Infrastructure-as-code versions and related settings.
- Lists of integrations, endpoints, and dependencies.
- Required permissions, service accounts, and certificates.
- Appropriate snapshots or backups when data changes occur.

Store these details in version- and access-controlled locations. Do not rely on deployer memory or unverified artifact sources.

### 4.3. Trigger conditions

Conditions must be measurable or clearly defined, for example:

- Transaction error rate exceeds threshold over a set window.
- Service fails health checks or critical functional checks.
- Unauthorized access linked to the change appears.
- Data discrepancies exceed automated handling limits.
- Critical integration fails to recover within set time.
- Service owner or incident commander decides to trigger.

Thresholds must be set prior to deployment and suit the service. Overly sensitive thresholds trigger unnecessary rollbacks; overly lax ones prolong service while damage grows.

### 4.4. Rollback sequence

A general sequence may include:

1. Confirm the event and affected scope.
2. Notify the change owner or incident commander.
3. Halt or throttle traffic into the faulty component if needed.
4. Preserve logs, data, and forensic evidence.
5. Verify data state and compatibility with the prior version.
6. Execute rollback in strict dependency order.
7. Check health, functions, access rights, and integrations.
8. Gradually reopen traffic if feasible.
9. Monitor post-rollback metrics.
10. Record outcomes, affected data, and next steps.

Exact order depends on architecture. For instance, workers may need stopping before rolling back the app so queues stop processing data under new logic.

## 5. Designing a recovery plan

A recovery plan must specify how to restore services and data when the current state is unusable or rollback is insufficient. It must account for every component required for the service to operate in practice, not merely servers or apps.

### 5.1. Recovery scope

Identify components:

- Applications, APIs, and background services.
- Databases, files, queues, and caches.
- Infrastructure, network, and DNS configurations.
- Identities, access permissions, keys, and certificates.
- Monitoring, logging, and alerting systems.
- Internal and vendor integrations.
- Business processes, operators, and support contacts.
- Operational runbooks and response procedures.

A service can start yet remain unrecovered if encryption keys, service accounts, network configs, or vendor connections are missing.

### 5.2. Selecting recovery strategies

| Strategy | Description | Characteristics |
|---|---|---|
| Backup and restore | Restore from backup copies | Potentially lower cost; recovery time depends on volume and process |
| Snapshot/point-in-time recovery | Recover to a specific timestamp | Useful for data; requires checking consistency and recovery point |
| Replication/failover | Switch to replica or standby environment | Can be faster, but requires controlling errors replicated to standby |
| Rebuild from code | Recreate infrastructure and apps from golden configs | Aids consistency; needs securely retrievable artifacts and secrets |
| Alternate site/region | Shift service to another location or region | Suits critical services; depends on data and network readiness |
| Manual workaround | Use temporary manual processes | Sustains limited operations; requires error controls and reconciliation |

Multiple strategies can be combined—for instance, rebuilding infrastructure from code, restoring the database to a recovery point, and switching DNS to the standby environment.

### 5.3. Selecting a trustworthy recovery point

Evaluate recovery points on:

- Creation timestamp and data scope.
- Integrity and readability.
- Consistency across databases, files, and queues.
- Freedom from malware infection or tampering.
- Retrievability of required keys and configurations.
- Retention period and access permissions.
- Ability to meet RPO.

If an incident shows signs of compromise, do not automatically restore from the latest backup without assessing whether that copy was affected. Coordinate with response teams to select a clean recovery point, preserve evidence, and prevent reinfection.

### 5.4. Recovery sequence

A general sequence:

1. Activate the plan and designate the commander.
2. Identify affected services, data, and scope.
3. Isolate components capable of causing continued harm.
4. Preserve evidence and determine a safe state for recovery.
5. Select an appropriate recovery point and strategy.
6. Restore required infrastructure, identities, configurations, and keys.
7. Restore data in dependency order.
8. Verify integrity, consistency, and access permissions.
9. Run functional and integration testing.
10. Reopen services incrementally and monitor.
11. Reconcile transactions, queues, and backlogged work.
12. Record outcomes, notify stakeholders, and transition back to normal operations.

Not every incident follows the exact same sequence. Commanders must adapt to root cause, architecture, and impact, recording any material deviations.

## 6. Data risks during rollback and recovery

Data is typically the hardest part to reverse. Applications can redeploy within minutes, yet committed transactions, synced data, or messages dispatched to external systems may not revert via the same action.

### 6.1. Database migrations

Schema changes can render legacy application versions incompatible. For example, a new version renames columns, drops fields, or changes data encoding. Rolling back the application without addressing schema can cause errors or misinterpretation of data.

A risk-reducing strategy uses backward-compatible changes:

1. Add new fields or structures that old versions can safely ignore.
2. Deploy an application capable of reading both old and new structures.
3. Migrate data incrementally and verify.
4. Switch write paths to the new structure when ready.
5. Drop old structures only once no versions or components depend on them.

This pattern is commonly called expand-and-contract. It does not eliminate all risk, but reduces reliance on immediate schema reversal.

### 6.2. Post-deployment transactions and data

Before rolling back, identify data created or modified since deployment:

- New database transactions.
- Messages enqueued.
- Events sent to external systems.
- Exported files or reports.
- State changes in integrated systems.
- User-updated records.

Reconciliation, event replay, compensating transactions, or manual handling may be needed. Do not wipe out all new data just to revert to an old snapshot if those transactions are valid and already created external effects.

### 6.3. Consistent recovery

In distributed systems, components may recover to slightly different timestamps. Determine:

- Recovery ordering across databases, queues, and services.
- How to detect dropped or duplicate events.
- Idempotency or duplicate-processing safeguards.
- How to reconcile state between internal and external systems.
- How to handle in-flight or ambiguous transactions.

A service returning online with inconsistent transaction state still causes business harm. Therefore, recovery verification must include data checks and reconciliations, not merely homepage checks or health checks.

### 6.4. Protecting data and backups

Backups must be protected from unauthorized access, modification, or simultaneous deletion alongside the primary system. Depending on risk, use isolated copies, immutable storage, separate permissions, encryption, and integrity checks. Keys needed for restoration must also be securely managed with emergency retrieval procedures.

A successful backup job does not prove successful restoration. Conduct periodic restore tests, verify data, and measure actual timings.

## 7. Deciding between rollback and roll forward

Choosing the wrong path can worsen damage. Decisions must weigh reversibility, compatibility, newly created data, root cause, and prior-state safety.

### 7.1. Decision matrix

| Condition | Option to Consider |
|---|---|
| Prior version is safe, compatible, and data has no incompatible changes | Rollback |
| Only one feature fails and can be disabled independently | Disable feature flag or narrow scope |
| Prior version cannot read the new schema | Roll forward or controlled data conversion |
| Data written erroneously can be pinpointed and corrected accurately | Remediate data/roll forward with reconciliation |
| Primary system is unusable | Recover via standby environment or restore |
| Signs of compromise or tampering exist | Isolate, preserve evidence, find clean point, then recover |
| Cause lies with an external vendor | Activate fallback, coordinate with vendor, and assess integration |

### 7.2. Questions before deciding

- Is the defect directly tied to the just-deployed change?
- Can the faulty component be isolated without impacting other services?
- Is the previous version still safe and supported?
- Is current data compatible with the prior version?
- Are there irreversible external transactions or events?
- Would rollback reintroduce a vulnerability or insecure configuration?
- Does recovery have a trustworthy recovery point meeting RPO?
- Does execution time meet RTO?
- Is evidence preservation or legal consultation needed?

### 7.3. Decisions can change

During execution, new information may show the initial plan no longer fits. For example, rollback starts and reveals the schema changed incompatibly. Pause at a safe point, reassess, and switch to roll forward or another recovery method. Never push ahead solely because the initial plan was approved.

## 8. Rollback across deployment models

Architecture and deployment practices heavily shape rollback capability.

### 8.1. Version-based deployment

When replacing versions, store legacy artifacts, matching configurations, and reversion steps. Identify background services or shared components that may cause compatibility differences.

### 8.2. Blue-green deployment

Blue-green maintains two near-identical environments: one serves traffic while the other receives the new release. Once verified, traffic shifts to the new environment; on error, traffic shifts back to the old environment.

The advantage is fast application cutover. However, data may be shared or synchronized between environments. If the new version already wrote data in a new format, shifting traffic back can still break. Design for data compatibility and control traffic cutover.

### 8.3. Canary deployment

Canary deploys the new release to a small percentage of users or traffic before broad rollout. If metrics and feedback meet criteria, scope expands gradually; otherwise, halt expansion or shift traffic back to the stable release.

Canary catches issues early yet does not replace recovery planning. Pick suitable test cohorts, protect data, set thresholds, and prevent test users from generating data incompatible with the stable version.

### 8.4. Feature flags

Feature flags toggle functionality without redeploying the entire application, offering rapid mitigation when new features break. Manage flag toggle permissions, logging, safe defaults, and retirement of temporary flags to avoid unmanageable configuration sprawl.

### 8.5. Infrastructure as Code

When infrastructure is managed as code, environments can be rebuilt or reverted to known configs. However, manage live state, secrets, stateful data resources, and irreversible operations. Reapplying old code does not automatically restore data or clean up externally provisioned resources.

## 9. Roles, authority, and communication

Rollback and recovery frequently unfold under time pressure. Define roles and authority upfront to prevent prolonged debate or uncontrolled actions.

### 9.1. Key roles

- **Change owner:** accountable for the change, scope, plan, and success criteria.
- **Incident commander or recovery lead:** coordinates incident decisions, sets priorities, and maintains situational awareness.
- **Service owner:** confirms business impact, service levels, and reopening conditions.
- **Operations/technical team:** executes rollback, restore, failover, and technical verification.
- **Information security:** evaluates security impact, isolation, evidence preservation, and control verification.
- **Data owner:** confirms integrity, reconciliation, and acceptance of data recovery outcomes.
- **Vendor:** supports recovery of service portions under their contractual responsibility.
- **Approver:** decides activation or approves exceptions per authority.
- **Communications/customer relations:** notifies stakeholders per procedure.

### 9.2. Segregation of duties

The operator executing steps may differ from the approver. For critical systems, enforce two-person confirmation or emergency approval rules per policy. Privileged access used during recovery must be granted under control, time-bounded, and logged.

When emergencies preclude normal approval workflows, organizations need pre-approved emergency mechanisms specifying activators, privilege scope, and post-action review.

### 9.3. Communication channels

Plans must keep updated contact rosters, fallback channels, and notification rules. If internal email or directories fail, teams still need ways to reach commanders, vendors, and leadership. Share sensitive incident details only over approved channels.

## 10. Rollback and recovery governance process

The process must connect with change management, incident management, business continuity, and configuration management.

### 10.1. Pre-deployment

1. Assess risk and determine service criticality.
2. Define rollback and recovery conditions.
3. Save required versions, configs, artifacts, and data states.
4. Verify backups and restorability.
5. Identify dependencies, execution order, and compatibility limits.
6. Assign decision-maker, implementer, and verifier.
7. Prepare communication channels, emergency privileges, and fallback options.
8. Approve the plan alongside the change.

### 10.2. When activation is needed

1. Record the event and verify signals.
2. Assess scope, severity, and impact.
3. Protect users, data, and services; isolate when required.
4. Consult the commander and relevant owners.
5. Choose rollback, roll forward, restore, or failover.
6. Approve per authority or emergency mechanism.
7. Execute in sequence and log every step.
8. Verify technical, data, security, and business dimensions.
9. Decide to reopen, keep restricted, or remain isolated.

### 10.3. Post-recovery

- Reconcile data and transactions.
- Confirm actual RTO/RPO and service levels.
- Monitor for recurring errors or signs of compromise.
- Communicate status to stakeholders.
- Preserve records, logs, and evidence.
- Identify root causes and preventive actions.
- Update configurations, documentation, and recovery plans.
- Conduct a post-incident or post-change review.

<CodeBlock language="mermaid" editable>
flowchart TD
    A["Detect error or disruption"] --> B["Verify and assess impact"]
    B --> C["Protect service, data, and evidence"]
    C --> D{"Select option"}
    D -->|Reversible change| E["Rollback"]
    D -->|Fix current state| F["Roll forward"]
    D -->|Data or service loss| G["Recovery / Restore / Failover"]
    E --> H["Technical and data verification"]
    F --> H
    G --> H
    H --> I{"Recovery targets met?"}
    I -->|Yes| J["Reopen and monitor"]
    I -->|No| K["Reassess and pick another option"]
    K --> D
    J --> L["Reconcile, report, and improve"]
</CodeBlock>

## 11. Verification after rollback or recovery

Never conclude success merely because a deployment or restore command returned a zero exit code. Verify operating state, data, and information security controls.

### 11.1. Technical verification

- Components run the expected version and configuration.
- Health checks and critical functional checks pass.
- Integrations and dependencies operate.
- Queues and background jobs process properly.
- Performance and error rates return within acceptable limits.
- Monitoring, logging, and alerts function.

### 11.2. Data verification

- Data is readable with no corruption signs.
- Transactions within the impacted window are reconciled.
- No dropped or duplicate events exceed permitted levels.
- Cross-system consistency is confirmed.
- Access permissions and data integrity are checked.
- Transactions needing reprocessing have assigned owners.

### 11.3. Information security verification

- Recovery did not reintroduce previously fixed vulnerabilities.
- Accounts, keys, and certificates were not exposed or misused.
- Emergency privileges are revoked upon completion.
- Security settings and monitoring controls are restored.
- If compromise occurred, the environment was vetted per response procedures.
- Forensic evidence is preserved.

### 11.4. Business verification

Business owners must confirm critical transactions and processes can resume. For instance, payment systems reconcile transaction states with partners; HR systems verify profile updates made during outage were not lost.

## 12. Testing and rehearsing recovery plans

Untested plans often harbor false assumptions: backups fail to restore, emergency accounts expired, assigned leads left the company, or failover takes longer than targeted.

### 12.1. Testing formats

- **Tabletop exercise:** roles walk through scenarios around a table, testing decisions, communication, and responsibilities.
- **Walkthrough:** step through the plan to verify executors understand the sequence.
- **Component test:** test backups, data restore, failover, or configs individually.
- **Technical recovery test:** execute recovery inside a test or isolated environment.
- **Failover exercise:** test shifting services to a standby environment within approved scope.
- **End-to-end exercise:** simulate or execute the full workflow from detection through recovery and business verification.

### 12.2. Designing a test exercise

A test exercise should specify:

- Objectives and assumptions.
- In-scope services, data, and environments.
- Scenario and starting conditions.
- Participants and roles.
- Risks of the test activity itself.
- Stop or revert-to-safe-state conditions.
- Metrics to measure, including time and integrity.
- Evidence storage and finding handling.

Do not run failover or restore exercises in production without approval, impact assessment, and proper safeguards.

### 12.3. Evaluating results

Compare actual recovery duration against RTO, recovered data against RPO, and check whether assigned staff can execute steps. Record:

- Unclear steps or single-person dependencies.
- Unreachable accounts, keys, or permissions.
- Incomplete or inconsistent backups.
- Unmet vendor dependencies.
- Recovery duration exceeding targets.
- Missing security controls in the standby environment.
- Undefined post-recovery reconciliation tasks.

Every finding needs an owner, deadline, and post-remediation verification evidence. Update plans based on exercise findings.

## 13. Evidence and records to retain

Records demonstrate the organization prepared, approved, executed, and verified rollback or recovery, while supporting root-cause investigation and improvement.

| Record | Content |
|---|---|
| Rollback plan | Scope, prior version, triggers, sequence, and fallback |
| Recovery plan | Services, data, RTO/RPO, recovery points, and dependency order |
| Change approval | Approver, scope, and timestamp |
| Backups/snapshots | Timestamp, scope, integrity, and access permissions |
| Deployment logs | Artifacts, configs, timestamps, and executors |
| Rollback/recovery logs | Steps, commands or actions, results, and incidents arisen |
| Verification results | Technical, data, security, and business checks |
| Decision log | Rationale for chosen option, approvers, and exceptions |
| Exercise report | Scenario, timing results, findings, and actions |
| Post-incident report | Root cause, impact, lessons, and preventive measures |

Evidence needs source, timestamp, creator, and scope. Logs may hold sensitive details; restrict access, protect integrity, and retain per organizational schedules.

## 14. Metrics for tracking rollback and recovery capability

Metrics tell the organization whether options meet needs and improve over time.

| Metric | Meaning | Note |
|---|---|---|
| Detection-to-decision time | Speed of triage and activation | Separate detection, verification, and approval times |
| Actual rollback duration | Ability to revert to stable state | Record explicit start and end points |
| Actual RTO | Service recovery time | Compare against approved target |
| Actual RPO | Potential data loss interval | Measure from last consistent data point |
| Recovery test pass rate | Plan reliability | Define pass criteria and scope |
| Backup restore-tested rate | Verification of recoverability | Do not rely solely on backup job status |
| Overdue exercise findings | Unresolved gaps | Track severity and impact |
| Rate of systems with updated plans | Documentation coverage | Verify realism and currency |

Do not optimize a single metric in isolation. For instance, cutting rollback time by skipping data reconciliation increases risk. Evaluate metrics alongside recovery quality and safety levels.

## 15. Practical example: rolling back an application release

An organization deploys a new release of its customer management application. After opening to all users, profile-save error rates climb and update requests stall. Legacy data remains readable, though the new version added an optional field to the schema.

### 15.1. Initial assessment

Operations confirms errors began post-deployment and checks:

- Application version and release timestamp.
- Error rates by feature and user cohort.
- Database state and executed migrations.
- Update queues and incomplete transactions.
- Integrations with external services.
- Compatibility of the prior version with the new schema.

### 15.2. Selecting the option

If the prior version ignores the new field and does not rely on new logic, application rollback may fit. If the schema changed in a way the prior version cannot handle, roll forward with a patch or perform controlled data conversion.

Prior to acting, identify written-but-incomplete requests, save queue state, and preserve logs. Authorized leaders approve the option, deployment executes, and data teams verify consistency.

### 15.3. Verification

After rollback or fix:

- Verify running version and configuration.
- Test creating, reading, and updating profiles.
- Reconcile stalled requests.
- Check queues for duplicate processing.
- Confirm logs and alerts remain functional.
- Monitor error rates and performance over the defined window.

If data was partially written under new logic, determine how to convert or correct records before declaring recovery complete.

### 15.4. Improvement

After the event, review why testing missed the defect, whether canary could have contained blast radius, whether migrations were backward-compatible, and whether the rollback plan covered queues. Feed improvement actions into change management.

## 16. Practical example: recovery after a data incident

A document storage service discovers data in one storage region became unreadable after a configuration mistake. Operations pauses write jobs to avoid worsening the state. Responders determine integrity and incident origin must be checked prior to restoration.

A workflow may include:

1. Isolate the affected storage region and preserve logs.
2. Determine the last trustworthy data timestamp.
3. Inspect backups and replicas in another region.
4. Verify copies do not carry the misconfiguration or corrupted data.
5. Restore into an isolated environment.
6. Verify integrity, access permissions, and data readability.
7. Cross-check file lists and metadata against independent sources if available.
8. Transition the service to recovered state incrementally.
9. Verify users and apps access strictly intended scope.
10. Continue monitoring and process data generated during outage.

If the incident shows signs of unauthorized access or tampering, do not merely restore data and reopen service. Remediate root cause, revoke affected credentials, verify privileges, and ensure the recovered environment holds no known weaknesses.

## 17. Common errors

| Error | Consequence | Mitigation |
|---|---|---|
| Writing only "revert to old version" | Lacks sequence, accountable owner, or conditions | Write step-by-step, dependency-aware plans |
| Not saving old artifacts/configs | Cannot reconstruct prior state | Store approved versions and configs |
| Ignoring data migrations | Prior version may be incompatible | Design compatible migrations and test rollback |
| Restoring latest backup unverified | May restore corrupted or compromised data | Verify integrity and select a clean point |
| Checking only health checks | Service runs while data is wrong | Verify technical, data, and business aspects |
| Not reconciling transactions | Lost or duplicated data | Define reconciliation window and process |
| Never testing recovery | Plans may fail when needed | Conduct exercises and periodic restore tests |
| Unmanaged emergency privileges | Heightens privileged account abuse risk | Grant bounded privileges, log, and revoke post-event |
| Rollback reintroduces old flaws | System reverts to insecure state | Security-check prior versions and apply compensating controls |
| Not updating docs post-exercise | Plans keep wrong assumptions | Assign owners and deadlines to findings |
| No fallback communication channel | Coordination slows during primary outage | Maintain protected contact lists and backup channels |
| Closing incident once service runs | Misses backlogged data and root cause | Define completion criteria and post-incident review |

## 18. Rollback and recovery checklist

Before the change:

- Are service scope and criticality defined?
- Are pre-change versions, artifacts, configs, and states saved?
- Are rollback/recovery trigger conditions clear?
- Were data and schema compatibility assessed?
- Are backups verified and retrievable?
- Are RTO, RPO, and approval authorities defined?
- Is there a fallback if rollback fails?

During execution:

- Are scope confirmed and necessary evidence preserved?
- Are a commander and action logger designated?
- Is dependency sequence respected?
- Are emergency privileges controlled and logged?
- Are stop conditions set if data or services behave unexpectedly?

After recovery:

- Did the service pass technical and functional checks?
- Is data intact and consistent?
- Are transactions and queues reconciled?
- Are security controls and monitoring operating?
- Were actual RTO/RPO recorded?
- Have users and business owners confirmed?
- Are evidence and improvement actions saved?

## 19. Self-check

### Question 1

A new application version causes errors after running a database schema migration. Why might simply rolling back the application be unsafe?

**Hint:** the old version may fail to read the new schema or misinterpret data. Assess compatibility, written data, reversibility, and roll-forward options when rollback is unsafe.

### Question 2

Daily backups finish successfully. Is that enough to prove the organization meets RPO and can recover?

**Hint:** not enough. Check data timestamps, replication lag, consistency, integrity, and restore test results. Measure RPO against actual recoverable data points.

### Question 3

After an incident showing signs of compromise, why avoid restoring immediately from the newest backup?

**Hint:** the latest backup may already contain modified data, malware, or compromised configurations. Preserve evidence, find a trustworthy recovery point, and fix root cause before reopening service.

### Question 4

A service runs again after failover, yet transaction data between two systems mismatches. Is recovery complete?

**Hint:** no. Reconcile, resolve missing or duplicate transactions, verify consistency, and obtain business owner confirmation before closing the event.

### Practical exercise

Choose a hypothetical service such as a customer app, HR system, transaction database, or storage platform. Build a rollback and recovery plan:

| Item | Requirement |
|---|---|
| Scope | Identify applications, data, infrastructure, and dependencies |
| Objectives | Propose RTO, RPO, and business rationale |
| Triggers | Specify at least three signals or thresholds |
| Rollback | Define prior state, sequence, and compatibility conditions |
| Recovery | Select backup/restore, failover, rebuild, or combined approach |
| Data | Describe protection, restoration, and transaction reconciliation |
| Roles | Assign commander, executor, verifier, and approver |
| Verification | Specify technical, data, security, and business checks |
| Testing | Design an exercise and pass criteria |
| Evidence | List records to retain and protection methods |

After drafting the plan, simulate a scenario where rollback fails due to incompatible data. Define a safe stop point and alternative option. Another reader should be able to read the plan and understand who decides, what to do, how outcomes are verified, and when services can reopen.

## Key takeaways

Rollback returns a change to its prior state when that state remains safe and compatible; recovery restores a service or data to an acceptable operating state. Restore, failover, and roll forward are techniques that can be combined within recovery. Plans must align with risk, RTO, RPO, data, dependencies, roles, authority, and evidence. Before rolling back, assess migrations, transactions, and reintroducing old vulnerabilities; before recovering, verify a trustworthy recovery point. Close events only once service, data, security, and business dimensions are verified and lessons feed into improvement actions.
