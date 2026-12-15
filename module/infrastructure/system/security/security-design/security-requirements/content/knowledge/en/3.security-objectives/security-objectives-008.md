# Resilience

## 1. Resilience protects the ability to continue serving

A system may run stably under normal conditions yet lose service capability when a dependency stops responding, queues spike rapidly, an account is compromised, or data is corrupted. Restarting a process does not solve all of these scenarios.

**Resilience** is the ability to prepare for, withstand impacts, maintain essential functions at an acceptable level, recover in a controlled manner, and adapt after incidents.

In a security context, the system must also uphold critical protective properties under stress. Continuing to return data by skipping permission checks does not meet safe resilience objectives. Recovering quickly while using tampered data or re-granting revoked permissions also fails the objective.

Resilience requirements must answer:

- Which functions must be prioritized when resources degrade?
- Which types of incidents or attack behaviors must the system withstand?
- Which functions may degrade in quality or be temporarily suspended?
- Which security boundaries must still hold?
- When is a request confirmed as accepted?
- What degree of data loss and disruption is acceptable?
- What evidence confirms recovery is safe enough to resume service?

After this lesson, learners can translate resilience objectives into requirements for authentication, authorization, data, logging, and recovery; linking them to risks, architecture, and verification criteria.

## 2. Distinguishing resilience from related concepts

| Concept | Focus | Example | Limits to understand |
|---|---|---|---|
| Availability | Can functions be used when needed? | Users can open support requests | A general availability percentage does not fully describe behavior under attack |
| Reliability | System performs functions properly under defined conditions and intervals | Request-processing jobs complete steadily | Abnormal scenarios and intentional behaviors must be added |
| Redundancy | Alternative components exist | Two API servers | Both can still fail together due to shared config, accounts, or dependencies |
| Backup | Data copies exist per policy | Database backups | Does not prove recoverability or that backups lack corrupted data |
| Disaster recovery | Restoring functions and data after major disruption | Moving service to a recovery environment | Must coordinate with detection, containment, access permissions, and data checks |
| Resilience | Preparing, withstanding impact, serving within bounds, recovering, and adapting | Pausing secondary notices, durably accepting requests, restoring service with verification | Scenarios, service levels, and security limits must be explicitly defined |

Redundancy and backup measures contribute to resilience. They must be selected according to incident models and threat models, rather than relying solely on server counts.

For example, synchronous data replication can replicate an unauthorized deletion very quickly. Redundancy handles hardware faults yet does not automatically protect against a single destructive action propagating to all replicas.

## 3. Starting from essential functions and business impact

### 3.1. Identifying journeys to protect

The unit of analysis should be specific functions or business journeys. The phrase "the system must always work" does not say what needs recovering first.

Consider a multi-organization support portal comprising:

- Login and access permission determination.
- Viewing support requests within an organization.
- Accepting new requests and issuing receipt IDs.
- Background processing, assignment, and status updates.
- Storing file attachments.
- Sending notifications.
- Audit recording and data recovery.

Sending notifications may tolerate delay in certain situations. Accepting new requests may continue while assignment jobs pause, provided requests are persisted durably and backlogs remain within limits. Viewing another organization's data must still be denied.

### 3.2. Defining minimum service levels

The minimum service level is the set of functions along with quality and protections required in degraded mode. Example:

> Authenticated and authorized users can still view their organization's requests and submit new requests within defined load limits. New requests must be durably stored prior to confirming acceptance. Notifications and automatic assignment may be processed with delay. Authorization and auditing for in-scope operations remain maintained.

Descriptions must state target actors, functions, load conditions, time limits, and parts allowed to lag. If a function cannot run safely, clear denial or suspension behavior is needed.

### 3.3. Classifying impact and priority

| Function | Impact if disrupted | Illustrative degradation capability |
|---|---|---|
| View support requests | Users lack handling info | May serve data at an approved consistency point, with still-valid access permissions |
| Accept new requests | Demand goes unrecorded | Accept into durable storage while capacity to handle backlog remains |
| Admin permission changes | Permission decisions may err under dependency failure | Pause if safe conditions cannot be verified |
| Auto-assignment | Increased wait time | Queue or switch to controlled manual workflow |
| Send notifications | Users receive updates late | Bounded retries and display status inside app |
| Mandatory audit logging | Loss of traceability | Use durable records per design; halt related operations if policy can no longer be met |

These choices must be agreed upon by business, data, and operations owners. Degraded modes must be designed upfront so the team does not improvise policies during an incident.

## 4. Choosing incident scenarios and threat models

### 4.1. Scenarios must be specific

A requirement like "withstand all attacks" does not define a verifiable scope. Choose scenarios with clear impacts and conditions:

- An application process or node stops running.
- Background jobs stop processing for a period of time.
- Identity provider or notification service is unresponsive.
- An organization sends request volume exceeding agreed usage limits.
- Logging pipeline is interrupted or buffer storage is nearly full.
- Application account is compromised.
- Data is deleted, encrypted without authorization, or silently altered.
- Loss of primary environment, requiring recovery in another environment.

For each scenario, document starting points, impacted components, actor privileges, duration, and dependencies remaining operational.

### 4.2. Fault domains and privilege domains must be examined together

A **fault domain** is a group of components that can be affected together by one cause, such as power, deployment zone, identity service, or shared config.

A **privilege domain** represents the scope an identity can impact. Two backup stores in separate locations can still be deleted together if one account holds admin permissions over both.

The team must ask:

- Do standby copies depend on the same admin account?
- Does the recovery environment reuse secrets that might have been compromised?
- Are bad configs deployed simultaneously to all replicas?
- Does isolating one component also sever the admin channel needed for recovery?
- Does the monitoring pipeline share dependencies with the system it monitors?

Labels like "different environment" or "redundant" must be confirmed through design, permissions, and drills.

## 5. Translating objectives into meaningful metrics

### 5.1. Setting recovery times by functional scope

**RTO — Recovery Time Objective** is the target time to restore service to an agreed operational level. Start milestone, end milestone, and checks verifying restored functions must be specified.

Example:

> For the primary environment loss scenario, within 30 minutes of the recorded disruption milestone, the support portal must restore the minimum service level comprising viewing and accepting requests, with authentication, authorization, and auditing per policy. Full restoration of secondary jobs has a separate target of 2 hours.

When the application finishes starting is not necessarily the end milestone. In-scope journeys, data, and security conditions must be verified.

### 5.2. Setting data-loss limits per scenario

**RPO — Recovery Point Objective** is the acceptable data-loss limit, typically expressed as the time interval between the recoverable data point and the disruption point.

For example, setting RPO to at most 5 minutes for primary environment loss while backup data integrity remains intact.

Data corruption scenarios require separate analysis. If the newest backup already contains bad data, the clean point may be much older. Teams must report the unconfirmed data interval and reconciliation methods, rather than using a recent yet corrupted backup to claim RPO was met.

If business requires zero loss of confirmed requests in a scenario, write that as a separate requirement and design data durability matched to that fault domain. An RPO allowing 5 minutes of loss does not imply a guarantee against losing accepted data.

### 5.3. Measuring detection, backlog, and safe recovery

| Metric | What to define |
|---|---|
| Time to detect | From which signal or behavior until which alert is generated |
| Time to acknowledge/engage | From alert until an accountable person or process starts handling |
| Recovery time | Which functions, measurement milestones, and safety criteria |
| Backlog job age | From intake until processing or reaching a defined state |
| Acceptance success rate | Valid request types, input load, and dependency conditions |
| Data-loss limit | Scenario, verified data point, and reconciliation method |
| Drill coverage | Which scenarios, permissions, and journeys were actually verified |

When using averages, state the calculation method and still track individual incidents. A low average time can mask a severe unrecovered scenario.

### 5.4. Numbers must accompany test conditions

Example intake requirement:

> During a scenario where background jobs halt for 5 minutes, with up to 20 new requests per second, payload size at most 256 KiB, and listed dependencies operational, the API must durably accept requests within provisioned capacity. The p95 latency of accepted valid requests must not exceed 3 seconds.

Also specify initial capacity, load-shedding thresholds, error measurement, and behavior when intake capacity runs out. Large attachments require separate verification tests if outside this scope.

Error rates and rejected request counts must be reported alongside latency. Measuring only fast successful requests produces results not reflecting actual service levels.

All numbers in this lesson's examples are illustrative choices and must be replaced with business-appropriate targets.

## 6. Designing explicit operational states

```mermaid
stateDiagram-v2
    [*] --> NORMAL
    NORMAL --> DEGRADED: Disruption or overload detected
    NORMAL --> CONTAINED: Intrusion risk detected
    DEGRADED --> CONTAINED: Signs requiring isolation appear
    DEGRADED --> VALIDATING: Root cause addressed
    CONTAINED --> RECOVERING: Recovery plan selected
    RECOVERING --> VALIDATING: Restored in controlled environment
    VALIDATING --> NORMAL: Functional and security criteria met
    VALIDATING --> RECOVERING: Verification failed
```

- **NORMAL:** serving per normal objectives.
- **DEGRADED:** reducing functions or quality per policy.
- **CONTAINED:** isolating affected scope to limit damage.
- **RECOVERING:** restoring data, components, and configurations.
- **VALIDATING:** verifying prior to returning to full service.

Not every incident must pass through every state. What matters is having entry criteria, exit criteria, authorized transition roles, and per-function behavior.

For example, when the notification service fails, the support portal may enter DEGRADED. When an application account is found abused to modify data, automatically shifting all traffic to a replica holding the same permissions may be insufficient; isolation and handling of related identities must be considered.

## 7. Specifying security requirements under functional degradation

### 7.1. Authentication and authorization remain effective

**RES-AUTH-01:** When identity or permission-policy dependencies are disrupted, each action must apply approved permission-validity policies. Do not auto-grant permissions merely because dependencies cannot be checked.

It can be specified that:

- Permission-changing actions or privileged access require fresh verification per policy, otherwise pause.
- Some read actions may use verified sessions or permission data within a finite lifetime, if that risk is accepted.
- When permission data expires or the organization cannot be identified, requests are denied.
- Emergency access uses prepared mechanisms with dedicated scope, duration, authority, and auditing.

**Acceptance criteria:** test unresponsive dependencies, expired permissions, revoked permissions, and privileged actions; no cases bypass validity policies.

**Evidence:** action matrix by operational mode, session or cache configs, and dependency-failure test results.

### 7.2. Isolating organizations under overload

**RES-LIMIT-01:** Out-of-policy load from one organization must not exhaust resources allocated to other organizations in defined scenarios. Limiting mechanisms must cover relevant resources such as connections, background jobs, and storage capacity.

**Acceptance criteria:** generate excessive load from A while measuring B's valid journeys against chosen targets; confirm data and permissions remain isolated.

**Evidence:** limit configs, test loads, latencies, errors, queue depths, and per-organization resource usage.

Limiting only at the intake interface may be insufficient if expensive jobs already entered queues or data stores.

### 7.3. Durable intake and transparent state

**RES-DATA-01:** The system must confirm request intake only after required data is durably persisted per the stated scenario guarantees. Responses must distinguish intake from completed processing.

**Acceptance criteria:**

- After process failures within fault-tolerance scope, confirmed requests remain queryable by status.
- If not persisted per chosen guarantees, the system does not return intake success confirmation.
- When responses are lost after persisting data, clients can resend or query by contract ID.
- Repeated requests do not create duplicate business side effects.
- No "completed" status exists when work is merely queued.

**Evidence:** lost-response tests, process stops, restarts, and request-ID reconciliations.

Durability guarantees must state fault domains. Surviving one process failure does not automatically prove surviving loss of the entire data store.

### 7.4. Bounded queues and retries

**RES-QUEUE-01:** Backlogged jobs and retry counts must have configured limits, with expiration, failure handling, and alerting policies. When safe intake capacity is exhausted, the system applies published rejection or degradation behaviors.

**Acceptance criteria:**

- Unresponsive dependencies do not cause unbounded growth in jobs or connections.
- Retries do not create duplicate side effects or exceed defined time budgets.
- Unprocessable jobs transition to trackable states.
- When dependencies return, backlog processing rate does not crash the newly recovered component.

**Evidence:** extended outage and dependency recovery tests, attempt counts, job ages, and resource utilization.

### 7.5. Logging continues supporting investigation

**RES-LOG-01:** Mandatory audit events must be durably stored per design even when the central log pipeline is disrupted. Buffer capacity, retention time, alerts, and behavior upon exhausting storage capacity must be defined.

**Acceptance criteria:**

- Privileged changes and critical operations remain traceable during pipeline-loss scenarios.
- Buffered data is protected against unauthorized access, edits, or deletion.
- Post-recovery forwarding can recognize duplicate events.
- Do not log tokens, passwords, or full sensitive content merely for diagnostics.
- When mandatory events cannot be stored, constrained operations follow the chosen policy.

**Evidence:** events before, during, and after disruption; access permissions; capacity and forwarding checks.

Do not apply the exact same behavior to all logs. Distinguish mandatory audit events from diagnostic data that may be sampled or reduced in collection volume per policy.

## 8. Illustrative architecture to implement requirements

```mermaid
flowchart LR
    U["Users"]
    I["Identity and policy service"]
    N["Notification service"]
    M["Central log store"]

    subgraph PRIMARY["Primary serving environment"]
        A["API with load and timeout limits"]
        D[("Durable requests and pending records")]
        Q["Bounded job channel"]
        W["Processing jobs"]
        L["Durable audit records"]
    end

    subgraph RECOVERY["Controlled recovery domain"]
        B[("Protected backup store")]
        R["Recovery and verification environment"]
    end

    U --> A
    A <-->|"Verify per policy"| I
    A -->|"Persist before confirming"| D
    D -->|"Dispatch jobs per design"| Q
    Q --> W
    W --> D
    W -->|"Secondary tasks may lag"| N
    A --> L
    W --> L
    L -->|"Tracked forwarding"| M
    D -->|"Backup per policy"| B
    B --> R
```

The diagram illustrates only responsibility relationships. Describe file data, keys, configurations, and other dependencies as well if required to restore functions.

One implementation approach persists the request and pending-forwarding job record in the same local transaction, then dispatches work to the processing channel after commit. If chosen, manage backlogs, duplicate forwarding, and state consistency.

Putting backup storage in a separate box does not automatically create isolation. Check access permissions, deletion capabilities, identity dependencies, keys, and the impact of a compromised account.

### 8.1. Timeouts and retry budgets

Every dependency call needs finite timeouts. Total processing duration must account for wait times and retries across multiple layers.

Retries can help with transient faults, yet require attempt caps, appropriate backoff intervals, and jitter across clients to avoid synchronized retry storms. Retried actions must include mechanisms preventing duplicate business side effects.

If APIs, libraries, and jobs all retry independently without coordination, call volume can spike sharply when a dependency is struggling.

### 8.2. Temporarily pausing calls to failing dependencies

A mechanism can pause calls to a dependency after a failure threshold, wait an interval, and probe recovery in a controlled manner. This helps protect caller resources and avoids generating futile load.

Specify which alternative data or functions may be served meanwhile. Do not use a network-fault mitigation mechanism to inadvertently bypass authentication, skip authorization, or return stale data outside policy.

### 8.3. Isolating resources and protecting reserve capacity

Queues, worker pools, or quotas can be separated by job type and organization to limit overload propagation.

Capacity reserved for administration, monitoring, and recovery must also be considered. If user jobs consume all resources, the team may lose observability or remediation channels.

## 9. Recovering after security incidents

### 9.1. Contain before bringing data back

For pure operational faults, failing over to a replica may suit. With signs of intrusion, teams must also assess impacted accounts, code, configs, and data scope.

The recovery procedure must specify:

1. How to identify and bound incident scope.
2. Who is authorized to contain, restore, and authorize reopening service.
3. Evidence that must be preserved for investigation.
4. How to select data and components with trustworthy provenance.
5. How to handle potentially compromised credentials.
6. Checks prior to reconnecting serving environments.

Credential rotation must follow assessed impact scope and dependency order. Copying old configurations verbatim from backups can reintroduce permissions or credentials no longer accepted.

### 9.2. Verifying data and controls

**RES-REC-01:** Before resuming service, the system must verify data, business relationships, and security controls belonging to the service level being restored.

Criteria may include:

- Organizations' data remains isolated.
- Relationships among requests, states, and jobs are consistent.
- Revoked permissions do not automatically reactivate due to restoring older copies.
- Service accounts and access keys align with current policies.
- Required logging and alerting pipelines operate.
- Backlogged jobs are identified, retried, or reconciled per procedure.
- Essential journeys meet agreed load and quality levels.

**Evidence:** recovery reports, data checks, permission tests, and business journey outcomes.

### 9.3. Do not equate restored data with complete data

If restoring to an earlier point, some requests users previously saw may be absent. Identify the unconfirmed interval, publish appropriate status, and establish reconciliation procedures using receipt IDs or permitted evidence sources.

If a notification was sent externally prior to the incident, rolling back the database does not recall that notification. External side effects must be reconciled separately before replaying jobs.

## 10. Verifying resilience with bounded scenarios

### 10.1. Illustrative verification matrix

| Scenario | What to observe | Security properties to preserve |
|---|---|---|
| Stop one API process | In-flight requests, retries, and continued service | No loss of permission context or out-of-policy duplicate data |
| Stop background jobs | Durable intake, queue length, and job age | Never report completion prior to processing |
| Notification service fails | Retry bounds and impact on core functions | No data exposure via error messages |
| Identity system unresponsive | Session policy, active permissions, and paused actions | Do not auto-open permissions when unverifiable |
| One organization generates over-quota load | Other organizations' resources and denial responses | Data isolation and fairness per policy |
| Loss of central log pipeline | Buffering, alerts, forwarding, and deduplication | Protection of events and secrets |
| Loss of primary environment | RTO milestone, RPO point, and restored service level | Access permissions, data, and auditing confirmed |
| Backup contains tampered data | Detection capability and selecting suitable point | Do not serve unverified data |
| Application account abused | Impact scope and backup protection capability | Application permissions do not implicitly allow deleting all evidence |
| Post-recovery backlog processing | Processing rate, states, and duplicate side effects | Do not re-execute actions outside policy |

Tests require scope, stop conditions, observations, and proper rollback plans. For drills capable of affecting live services, organizations must apply corresponding operational procedures and authorities.

Verifying corrupted data can use test data and isolated environments. The goal is testing detection and recovery capabilities under designed scenarios.

### 10.2. How to document an RTO measurement scenario

```text
ID: TEST-RES-REC-01
Scenario: Primary environment lost; recovery store unaffected.

Conditions:
- Test dataset containing multiple organizations and job states exists.
- Timestamped marker data exists to determine the recovery point.
- Personnel and procedures owning recovery exist.
- Pre-defined minimum service level and measurement start milestone.

Execution:
1. Record disruption milestone per scenario rules.
2. Execute recovery procedure in the chosen environment.
3. Verify required data and dependencies.
4. Verify authentication, authorization, and logging.
5. Run request viewing and intake journeys.
6. Record milestone meeting all minimum criteria.
7. Measure full recovery objective and backlog handling separately.

Evidence:
- Timeline and decisions.
- Recovered data point.
- Data and permission check results.
- Journey and load results.
- Discrepancies, backlogged jobs, and handlers.
```

A drill measuring only server startup time is insufficient to conclude the service's RTO is met. Nor extrapolate from one scenario's results that all data-loss or intrusion types have been verified.

## 11. Tracing risks, requirements, and architectural decisions

| Risk | Requirement | Architectural decision to clarify | Evidence |
|---|---|---|---|
| Permission dependency failure opens access | RES-AUTH-01 | Session policy, permission data, and per-action behavior | Dependency-failure and permission-revocation tests |
| One organization consumes all resources | RES-LIMIT-01 | Limits, isolation, and job prioritization | Per-organization load tests |
| Loss of confirmed requests within fault scope | RES-DATA-01 | Durable persistence point and receipt method | Process-stop and lost-response tests |
| Retries cause overload or duplicate effects | RES-QUEUE-01 | Retry budget, state, and idempotency mechanism | Outage and dependency-recovery tests |
| Evidence lost during incident | RES-LOG-01 | Durable records, permissions, and buffer limits | Logging checks before, during, and after failure |
| Restoring service with wrong data or permissions | RES-REC-01 | Recovery domain, checks, and reopen conditions | Drills with functional and security verification |

Each requirement needs an implementation owner and a business-objective validator. Some requirements span multiple teams; coordination duties must be explicit rather than vaguely stating "operations team."

Evidence must tie to code version, config, test data, environment, and scenario model. Changing identity providers, storage mechanisms, or recovery permissions may require re-evaluating previous results.

## 12. Maintaining resilience in the development lifecycle

### 12.1. During analysis and design

Identify essential journeys, impacts, scenarios, and service levels before choosing redundancy controls. Threat models must cover admin privileges, backup data, and shared dependencies.

Objectives lacking numbers or verifiable evidence must be logged as open issues with assigned owners.

### 12.2. During implementation and testing

Incorporate requirements for dependency failures, retries, idempotency, durable storage, and auditing into development work. Review both code and actual configurations.

Repeatable tests can be automated. Drills requiring human coordination, recovery, or data evaluation still require appropriate scenarios and evidence.

### 12.3. During release and operations

Before release, confirm limit configs, permissions, alert channels, backups, and incident responders. Runbooks—operational action guides—must suffice for assigned personnel to execute under pressure.

Monitor signals such as job age, buffer capacity, dependency errors, and drill status. An alert is useful only when it has a responder and expected actions.

### 12.4. Post-incident and upon changes

Extract concrete changes from incidents:

- Which assumptions were wrong or untested?
- Which objectives were missed and what was the impact?
- Which controls were bypassed in degraded mode?
- Which procedures lacked permissions, data, or contact info?
- Which requirements, designs, and verification scenarios must be updated?

Adding deployment zones, changing vendors, modifying data-retention policies, or expanding privileges all require re-evaluating resilience scope. Resilience levels must be maintained alongside system changes.

## 13. Common mistakes

| Mistake | Consequence | How to fix |
|---|---|---|
| Writing "must never go down" | Cannot determine passing bar or cost | Choose scenarios, functions, timings, and data limits |
| Only increasing application replicas | Still fail together due to shared permissions or dependencies | Analyze fault domains and privilege domains |
| Skipping permission checks on dependency error | Maintains access while violating data protection | Specify degraded modes per action |
| Infinite retries | Grows backlogs and prevents dependency recovery | Bound time, attempts, load, and duplicate effects |
| Confirming before data is durable enough | Users believe requests were accepted while data is lost | Tie receipts to defined durable persistence points |
| Using newest backup despite bad data | Fast recovery yet brings corruption back | Verify integrity and select appropriate point |
| Measuring only startup time | Claims recovery while permissions, data, or logging are unready | Measure journeys alongside security conditions |
| Using one RPO for all scenarios | Hides corruption risk and late detection | Separate serving-loss scenarios from integrity-loss scenarios |
| Having plans without drills | Unaware of missing keys, permissions, or dependencies | Conduct bounded drills and keep evidence |
| Processing backlogs immediately at max speed | Crashes newly recovered systems | Throttle rate and monitor reopening phase |

## 14. Practice exercise

A service allows customers to submit report-export requests. The API records requests, background jobs generate files, an external service sends notifications, and users download files via permission checks. The system has separate log storage and recovery environments.

Perform the following:

1. Define normal service levels and minimum service levels when degraded.
2. Choose three scenarios: background job halt, identity dependency failure, and data corruption.
3. Set timing, data, and load targets for each scenario; explain applicable scope.
4. Write requirements for authentication, authorization, durable intake, logging, and recovery.
5. State handling when backlogs exceed limits and when permissions cannot be verified.
6. Write acceptance criteria for resending after lost responses and recovering incomplete jobs.
7. Identify one shared dependency or shared privilege capable of defeating redundancy.
8. Describe evidence required to authorize resuming service and how to update requirements after drills.

Specifications must be clear enough for developers to know failure behaviors, testers to measure pass levels, and operators to know mode-transition, recovery, and service-reopening conditions.
