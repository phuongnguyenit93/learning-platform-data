# Distinguishing release readiness, production readiness, and operational readiness

Before a service enters production, the team must answer three distinct questions:

- **Release readiness:** Does the upcoming version or change meet quality standards and can it be deployed as planned?
- **Production readiness:** Do the production environment and actual runtime configuration meet requirements to host this service or version?
- **Operational readiness:** Can the team monitor, support, handle incidents, and sustain the service safely after deployment?

The three states are related, yet do not substitute for one another. A release may pass testing while the production environment lacks sufficient capacity. The environment may be fully provisioned while lacking on-call responders, alerts, or runbooks to handle incidents. Consequently, the decision to bring a service into production must examine the change, the runtime platform, and operational capability together.

In this lesson, the three terms are separated along the scopes above to keep assessments clear. Some organizations use *production readiness* in a broad sense that includes operational capability. When applying these concepts, teams must align on internal definitions and criteria to avoid omissions or duplicate checks.

## 1. Release readiness: the version can be released safely

Release readiness focuses on **a specific version, change, or rollout**. The main question is whether the content about to be released satisfies functional, quality, and change-process requirements.

Commonly checked items include:

- **Scope and acceptance criteria:** the change is clearly described; requirements, completion criteria, and limits are confirmed.
- **Quality:** risk-appropriate testing is complete; severe bugs are resolved or have documented risk acceptance decisions.
- **Release integrity:** artifacts are built from the right commit and pipeline; version, checksum, or build provenance is traceable; release configuration is controlled.
- **Compatibility:** the change is compatible with APIs, data schemas, clients, and dependent services within the blast radius.
- **Security and compliance:** mandatory checks are complete; vulnerabilities or exceptions are evaluated per organizational policy.
- **Deployment plan:** rollout sequence, feature flags, halt conditions, verification steps, and rollback methods are defined.
- **Change communication:** release notes, affected teams, and release timing have been communicated per procedure.

Evidence can include CI/CD results, test reports, security scan results, change approval records, artifact metadata, release notes, and rollout plans. A green pipeline status is a useful signal, yet it only proves the steps configured in the pipeline ran successfully; it does not automatically prove every release criterion is met.

For example: version `2.3.0` of the orders API passed regression testing, contract testing, and security scanning. The artifact is versioned, has release notes, and includes a phased rollout plan by user cohort. The team can conclude the version is **release ready** if other mandatory criteria also pass.

## 2. Production readiness: production can handle real load

Production readiness focuses on **the deployment target and actual runtime conditions**. The main question is whether production infrastructure, configuration, data, connectivity, and limits are ready to run the service under expected load and conditions.

Commonly evaluated items include:

- **Infrastructure and configuration:** compute, storage, network, DNS, load balancers, containers, or runtime platforms are provisioned as designed; production configuration is isolated from other environments.
- **Secrets and access management:** secrets, certificates, service accounts, and access permissions are granted via controlled mechanisms; no reliance on personal credentials or sample values.
- **Connectivity and dependencies:** databases, message brokers, caches, external services, and required endpoints are reachable from production; timeouts, retries, connection pools, and connection limits are configured appropriately.
- **Data and migrations:** schemas, seed data, migrations, and backward compatibility have been rehearsed in an equivalent environment; handling plans exist if migrations fail.
- **System capacity:** load or capacity testing reflects expected traffic, peak load, and behavior when dependencies are slow or unavailable; resource limits leave suitable headroom.
- **Deployment safety:** the pipeline can deploy to the target environment; health checks, smoke tests, rollouts, and rollbacks are verified; state-changing data operations have matching recovery plans.
- **Platform prerequisites:** network policies, firewalls, certificates, encryption, logging, and mandatory protective configurations are applied.

Evidence may include deployed infrastructure configs, load test results, migration rehearsal logs, smoke test outcomes, connectivity confirmations, permission checks, and rollback test results. If tests ran only on a staging environment with vastly different configuration or capacity from production, that evidence may be insufficient to conclude production is ready.

For example: the orders API is release ready, yet the production database has not been checked for connection limits, migrations have not been rehearsed with representative data, and cluster quotas are insufficient for peak load. In that case, the version may achieve release readiness while **not yet achieving production readiness**.

## 3. Operational readiness: the team can sustain the service post-deployment

Operational readiness focuses on **the service throughout its active lifetime and the accountable team**. The main question is whether accountable responders can recognize when the service slows down, errors out, overloads, or loses a dependency, understand the severity of impact, and act following agreed procedures.

This is a combined capability of people, processes, and tools. A service can start cleanly in production yet remain unready for operations if nobody is accountable, no useful alerts exist, or data cannot be recovered.

### Ownership and support

Each service needs an explicitly identified technical owner and operations team. Handover information should specify:

- Service name, scope of responsibility, criticality, and key dependencies.
- Owning team, contacts, on-call schedule, and escalation channels.
- Boundaries of responsibility between the service team, platform team, vendors, and support teams.
- Processes for request intake, incident triage, and handoff when incidents exceed the on-call team's authority.

Listing an individual's name in documentation is insufficient to prove ownership. Designated people and teams must know their responsibilities, hold needed access permissions, and be able to receive alerts or support requests.

### SLIs, SLOs, and service targets

Teams must define signals reflecting user experience and corresponding service targets:

- **SLI (Service Level Indicator)** is a metric measuring an aspect of the service, such as successful request rate, latency, or availability.
- **SLO (Service Level Objective)** is the target an SLI must achieve over a defined time period.
- **Error budget** is the allowable deviation when the service falls short of its SLO within the evaluation window; it helps teams balance velocity of change with reliability.

SLIs require clear measurement definitions, data sources, and consistent calculations. SLOs should reflect the service level users need and the risk level the organization accepts. An SLO number written in a document without reliable measurement data does not yet form an operational baseline.

### Monitoring and alerting

Dashboards help teams observe trends and investigate. Alerts draw attention when action is needed. These two functions are related but distinct.

An operational monitoring suite should display at least key signals such as traffic, errors, latency, and resource utilization, while monitoring dependencies capable of disrupting the service. Alerts must:

- Tie to symptoms or risks meaningful to users or SLOs.
- Use appropriate thresholds, evaluation windows, and priority levels.
- Route to the right team or on-call shift, with escalation mechanisms if unacknowledged.
- Include remediation instructions or links to runbooks.
- Be tested to confirm signals are detected, routed, and received properly.

Too many noisy alerts cause on-call responders to ignore critical ones. Conversely, having dashboards without alerts for severe symptoms can prolong outages before detection.

### Runbooks and incident response

Runbooks describe how to handle a specific operational scenario. Content should help on-call responders identify symptoms, assess impact, gather information, execute safe actions, verify results, and escalate when needed.

A useful runbook typically contains:

1. Symptoms or alerts triggering use of the runbook.
2. Impact scope and initial checks.
3. Commands, dashboards, logs, or queries to use, along with required access permissions.
4. Remediation actions, halt conditions, and risks of each action.
5. How to verify the service has recovered.
6. Individuals or teams to contact if the situation goes beyond the instructions.

Teams also need an incident response process: severity classification, appointing an incident commander when appropriate, technical coordination, stakeholder updates, timeline logging, and post-incident reviews. A runbook that has never been tested or relies on permissions the on-call shift lacks is weak evidence of readiness.

### Recovery, capacity, and continuity

Operational readiness also encompasses the ability to recover when incidents occur:

- Backups are executed, monitored, and have clear retention policies.
- Restores have been tested; the team knows actual recovery times and data loss limits.
- RTO (Recovery Time Objective) and RPO (Recovery Point Objective) are defined per service needs and supported by suitable drill evidence.
- Scenarios such as zone loss, dependency outage, or data corruption are evaluated according to service criticality.
- Capacity, growth trends, quotas, and resource exhaustion thresholds are monitored; plans exist when nearing limits.
- Support, maintenance, change management, and operational costs have owners.

Backup documentation does not prove data can be restored. A successful restore in a test environment with equivalent data and configuration provides far more reliable evidence.

## 4. How do the three types of readiness relate?

| Aspect | Release readiness | Production readiness | Operational readiness |
|---|---|---|---|
| Subject of assessment | Version or change | Production environment and runtime conditions | Service, team, and operational processes |
| Core question | Can this change be released? | Can production handle real load? | Can the service be sustained and recovered? |
| Focus | Quality, testing, artifacts, approvals, rollout | Infrastructure, config, data, connectivity, capacity, deployment | Ownership, SLIs/SLOs, alerts, runbooks, on-call, incidents, recovery |
| Typical evidence | CI/CD, test reports, scans, release plan | Load tests, configs, migration rehearsal, smoke tests | Dashboards, alert tests, on-call schedule, runbook tests, restore drills |
| Time scope | A single release or rollout | A deployment target or production config | Operational lifecycle and changes affecting it |

The three readiness types can be prepared in parallel and must jointly satisfy mandatory criteria before a go-live decision. Some evidence serves multiple gates: for instance, a rollback plan relates to both release and deployment; system health alerts relate to both production conditions and operational capability. Teams should reuse evidence where appropriate, while clarifying which question each piece of evidence answers.

```mermaid
flowchart TD
    A[Version or change] --> B{Release ready?}
    C[Production environment and config] --> D{Production ready?}
    E[Team and operational capability] --> F{Operationally ready?}
    B --> G[Go-live decision]
    D --> G
    F --> G
    G -->|Mandatory criteria met| H[Deploy and roll out]
    G -->|Blockers remain| I[Remediate and re-evaluate]
    I --> B
    I --> D
    I --> F
    H --> J[Smoke test and post-deploy monitoring]
    J --> K[Handover and operate by SLIs/SLOs]
```

The three states should not be treated as a simple additive score. A critical blocker at any gate can make deployment unsafe, even if the other two gates passed.

## 5. Conducting an Operational Readiness Review (ORR)

An Operational Readiness Review is a structured session or process to determine whether a service meets sufficient operational conditions. ORR relies on verifiable evidence, accountable owners, and recorded decisions. A meeting has value only when participants inspect data and verify criteria; presenting slides or ticking checklists without evidence is insufficient to prove readiness.

### When is an ORR needed?

ORR is typically appropriate before:

- Putting a new service or a critical capability into production.
- Transferring a service to an operations team or changing ownership.
- Changing architecture, dependencies, deployment regions, or criticality in ways that alter operational risk.
- Significantly scaling traffic, customers, or support scope.
- Introducing a change that may affect monitoring, response, or recovery capabilities.
- Re-evaluating after a severe incident or after uncovering operational gaps.

The depth of an ORR should match the service's criticality and risk. A low-impact internal service can use a lighter process than a user-facing service with high availability requirements.

### Preparing evidence

The service owner compiles a traceable body of information, minimally covering:

| Evidence group | Content to inspect | Evaluation question |
|---|---|---|
| Overview and ownership | Purpose, architecture, dependencies, service tier, owner, on-call team | Who is accountable and what is the scope of responsibility? |
| SLIs/SLOs | Metric definitions, targets, measurement windows, dashboards, and data sources | Does the team know how well the service meets user needs? |
| Monitoring and alerts | Dashboards, alert thresholds, routing, escalation, alert test results | Are critical incidents detected and routed to the right people? |
| Runbooks and incidents | Troubleshooting guides, contact channels, escalation processes, drill results | Can on-call responders act safely when an incident happens? |
| Capacity and dependencies | Load test results, quotas, limits, behavior when dependencies fail | Can the service sustain expected load and degrade gracefully? |
| Backup and recovery | Backup policy, restore results, RTO/RPO, DR plan | Can the service and data recover within committed limits? |
| Security and access | Operational permissions, secrets, audits, vulnerabilities, compliance requirements | Do operators hold proper access and does the service control security risks? |
| Support and handover | Support channels, docs, maintenance windows, vendors, costs | Can involved teams practically support the service? |

Each piece of evidence should state its source, update timestamp, environment scope, and verifier. Test results from months ago or from a different configuration may no longer represent the current state. When evidence is missing, document the gap and risk; do not automatically mark it as passed.

### Executing the review

Participants vary by service, typically including the service owner, development engineers, SRE or Operations, Platform, Security, Support, and the change decision-maker. During the review:

1. Confirm scope, criticality, owners, and the changes being evaluated.
2. Check each criterion against concrete evidence; ask how results are verified in production.
3. Walk through likely failure scenarios, impact levels, detection, remediation, and recovery.
4. Classify gaps by risk severity, identifying blockers and temporary controls if any.
5. Record decisions, risk accepters, follow-up actions, and completion conditions.

The review should pose realistic scenario questions: if latency spikes, who receives the alert? If the database becomes unavailable, how does the team assess impact and recover? If a rollout raises error rates, what conditions trigger halting or rolling back? If the on-call engineer cannot resolve it, where does escalation go?

### Recording the decision

An ORR can conclude with one of three decision types:

- **Ready / Go:** mandatory criteria pass; evidence is sufficiently reliable; owners and operational procedures are confirmed.
- **Ready with actions / Conditional go:** only acceptable-risk gaps remain, backed by mitigations, accountable owners, due dates, and an authorized risk accepter. Conditions must be clearly documented and tracked until closed.
- **Not ready / No-go:** blockers remain that could cause unacceptable impact, critical owners or evidence are missing, or there is no way to detect and handle severe scenarios.

Conditional go should not be used to bypass foundational conditions such as lacking an accountable team, lacking an alert path for severe incidents, lacking a recovery plan for critical data, or having unacceptable security risks. Specific blocker criteria must align with the organization's criticality levels and risk appetite.

The decision record should note the review date, scope, participants, reviewed evidence, per-criterion results, accepted risks, open actions, owners, completion deadlines, and re-review triggers. Decisions need appropriate validity periods: major changes in architecture, traffic, dependencies, or ownership can invalidate prior evaluations.

## 6. Example: deploying an orders API to production

A team is preparing to release a new version of an orders API. They evaluate across the three perspectives:

| Gate | Initial evidence | Initial outcome |
|---|---|---|
| Release readiness | Regression and contract tests pass; versioned artifact exists; rollout and rollback plans approved | Pass |
| Production readiness | Production config exists, but migrations have not been rehearsed with representative data and connection limits are untested at peak load | Fail |
| Operational readiness | Basic dashboards exist, but alerts are untested; on-call schedule and database-failure runbook are unconfirmed | Fail |

This outcome shows the release is ready in terms of change quality, yet the go-live decision must wait. The team rehearses migrations, runs load tests with realistic connection limits, verifies quotas, and tests rollback procedures. Simultaneously, they finalize the on-call schedule, route alerts to the right on-call rotation, test alerts, and drill the database troubleshooting runbook.

In the follow-up ORR, the team presents test results and drill evidence for review. If mandatory criteria pass, they record a Go decision with accountable owners, deploy in phases, run smoke tests, and monitor SLIs/SLOs post-deployment. If a critical criterion remains unmet, the decision must stay No-go or consider Conditional go only when mitigations are approved by an authorized person.

## 7. Common mistakes

- **A green pipeline means the service is ready:** pipelines only prove configured steps passed; they do not verify the production environment, ownership, or response procedures.
- **Returning HTTP 200 means production-ready:** a simple health check proves neither capacity under load, data correctness, nor recoverability.
- **Having dashboards means having observability:** dashboards do not replace actionable alerts, routing, escalation, and runbooks.
- **Having a runbook means incidents can be handled:** guides must be current, accessible, and tested by those who will use them directly.
- **Having backups means data can be restored:** only restore results prove data and recovery workflows function under tested conditions.
- **Passing ORR once means never reviewing again:** readiness changes as architecture, load, dependencies, ownership, or risk levels change.
- **Every service must share the same checklist:** criteria must match each service's criticality, user impact, compliance requirements, and recovery capability.

## 8. Self-check questions before a go-live decision

Before proposing deployment, teams can use these questions for a quick check:

1. Does this version have traceable test results, artifacts, approvals, and a rollout/rollback plan?
2. Does production have sufficient resources, configuration, permissions, connectivity, and data; have critical limits been verified?
3. Who owns the service, who is on call, and how do alerts reach the right person?
4. Does the team have measurable SLIs/SLOs, dashboards, tested alerts, and runbooks for severe scenarios?
5. Has the team proven backup/restore capability, recovery, and handling when dependencies fail?
6. What residual risks remain, who accepts them, and what are the mitigations and closure deadlines?

If an important question cannot yet be answered with evidence, that is a gap requiring clarification in the review. Deployment decisions should reflect actual risk and the team's ability to detect, handle, and recover when the service runs into trouble.
