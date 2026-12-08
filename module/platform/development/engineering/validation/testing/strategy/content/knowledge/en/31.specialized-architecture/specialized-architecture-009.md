# Defining Evidence for Cloud Platforms with Provider-Managed Components

## Lesson objectives

Cloud platforms typically rely on numerous provider-operated components, such as managed databases, message queues, object storage, identity providers, load balancers, backup services, and observability platforms. Development and testing teams do not directly control the source code, operating system, or internal operations of these services. Consequently, quality verification cannot rely solely on inspecting application code or asking the provider to promise the service is secure and available.

Within **VALIDATION_TESTING_STRATEGY**, appropriate evidence must be identified to demonstrate that requirements and risks tied to cloud platforms are controlled. Evidence can originate from provider assurance documentation and reports, customer-side configurations and logs, integration test results, operational metrics, recovery drills, and incident records. Teams must understand which evidence proves provider responsibilities, which proves customer configuration and usage, and which aspects cannot be directly observed.

After this lesson, learners will be able to:

- Explain the shared responsibility model between cloud providers and customers.
- Identify responsibility boundaries per managed service and configuration mode.
- Translate requirements, risks, and controls into evidence questions.
- Select and evaluate provider assurance documents, certifications, audit reports, and notices.
- Gather customer-side evidence from configurations, audit logs, metrics, traces, and test runs.
- Design behavioral tests for managed databases, storage, queues, identity, and other managed services.
- Evaluate freshness, scope, authenticity, and limitations of each piece of evidence.
- Build a traceability matrix mapping evidence, owners, frequencies, and acceptance criteria.
- Handle evidence gaps, service changes, and provider-side incidents.

## 1. Why define evidence for managed components?

Managed services relieve teams of operating hardware, operating systems, and underlying platform software. However, provider operational responsibility does not mean security, availability, data integrity, and recovery requirements are automatically fulfilled.

Examples:

- The provider operates the database service, yet the customer can still misconfigure access permissions, network exposure, encryption keys, or backup retention.
- The provider maintains object storage, yet the customer must configure policies, bucket permissions, replication, and handling of deleted data.
- The provider supplies a highly available message queue, yet the application can still misprocess duplicate messages, lose ordering, or retry improperly.
- The provider runs the identity service, yet the customer must configure federation, role mapping, session policies, and permission revocation workflows.
- The provider publishes an SLA, yet the application may still fail recovery-time targets or break on regional outages.

Without explicit evidence definitions, teams risk:

- Misusing broad provider certifications to overstate assurance for a specific service or setup.
- Failing to prove their active tenant, region, or service tier falls inside assurance scope.
- Overlooking customer-owned configuration responsibilities.
- Lacking proof of how the application handles timeouts, retries, failovers, or inconsistent data.
- Missing service changes, quota limits, or deprecation notices.
- Failing to prove backups can restore or data replicas remain accessible when needed.
- Lacking trustworthy records during audits, incident reviews, or release evaluations.

The objective is not collecting as many documents as possible. The objective is obtaining evidence that is relevant, trustworthy, current, and directly linked to the requirement or risk under control.

## 2. The shared responsibility model

In cloud environments, responsibilities are divided between the provider and the customer. Boundaries shift depending on service type, configuration, and contract.

### 2.1. Responsibility layers

Consider the following layers:

- **Physical infrastructure:** data centers, power, cooling, hardware, and physical security controls.
- **Virtualization and cloud networking:** hypervisors, control planes, foundational networks, and isolation mechanisms operated by the provider.
- **Managed services:** database engines, object storage, queues, identity, caches, or analytics services.
- **Service configuration:** permissions, network policies, encryption, retention, replication, backups, and quotas.
- **Customer applications and data:** business logic, application-level authorization, data, error handling, and integrations.
- **Operations and governance:** monitoring, incident response, change management, access reviews, recovery, and release decisions.

Some responsibilities sit entirely with the provider; some are shared; some belong strictly to the customer. Do not apply a generic matrix across every service without checking service-specific documentation.

### 2.2. IaaS, PaaS, and managed services

Responsibility boundaries shift by service model:

| Model | Provider typically manages | Customer typically manages |
|---|---|---|
| IaaS | Data centers, hardware, virtualization, and parts of foundational networking | Guest OS, patching, runtime, applications, data, identity, and workload network configuration |
| PaaS | Infrastructure, host OS or base runtime, and service platform per contract | Application code, data, permissions, service configuration, and integrations |
| Managed service | Operating a specialized service such as database, queue, or storage | Schemas, data, permissions, endpoints, encryption options, backup policies, and application behavior |
| SaaS | Application and most of the operational platform | Users, roles, input/output data, tenant configuration, integrations, and usage |

These descriptions are general baselines. Exact boundaries must be confirmed against the specific service, region, version, tier, and active terms.

### 2.3. Per-service responsibility matrix

For each managed service, documentation should record:

- Which components the provider operates.
- Which settings the customer can and must manage.
- Which controls are jointly executed.
- Which evidence the provider supplies.
- Which evidence the customer must generate independently.
- Who owns risk evaluation and acceptance.
- Which limitations cannot be directly verified.

Example managed database:

| Topic | Provider | Customer |
|---|---|---|
| Hardware and host replacement | Operates physical hardware | Monitors service health and application impact |
| Database engine patching | Provides patch schedules and mechanisms per service | Selects maintenance windows where supported, checks compatibility, and verifies post-patch |
| Database access | Secures control plane and service IAM features | Configures principals, roles, network access, and schema/data permissions |
| Backups | Provides backup capability per tier | Configures retention, point-in-time recovery, tests restores, and retains evidence |
| Encryption | Supplies encryption capabilities | Selects keys, policies, rotation, and verifies key access permissions |
| Availability | Maintains infrastructure per service architecture | Chooses HA configuration, tests failover, and designs application retries/recovery |

## 3. Translating requirements and risks into evidence questions

Start from requirements and risks rather than from a pile of provider PDFs. Translate each requirement into concrete questions answerable by one or more evidence sources.

### 3.1. Common requirement categories

- Physical and infrastructure security.
- Identity and access management.
- Tenant and network isolation.
- Encryption in transit and at rest.
- Key and secret management.
- Data protection, retention, and deletion.
- Backup, restore, and disaster recovery.
- Availability, durability, and scalability.
- Logging, monitoring, and auditability.
- Vulnerability management, patching, and changes.
- Incident response and incident notification.
- Data residency, privacy, and compliance obligations.

### 3.2. Example mapping from requirements to evidence

| Requirement | Evidence question | Potential evidence sources |
|---|---|---|
| Data is encrypted at rest | Is encryption enabled for the service and data type in use? Who manages keys? | Provider docs, encryption settings, key policies, audit logs |
| Only authorized workloads access the database | Which principals and network paths hold connection permission? | IAM policy exports, security group/firewall configs, connection audit logs, negative tests |
| Data can be recovered | Are backups created and restorable within required timeframes? | Backup configs, restore exercises, recovery time records, data reconciliation evidence |
| Service stays available | Which availability targets apply and how has the customer configured HA? | SLA, service status history, HA config, application SLIs/SLOs |
| Incidents can be investigated | Are audit logs, request IDs, and retention periods sufficient? | Logging config, sample audit events, retention settings, incident drills |
| Provider changes are controlled | How does the team receive notices and evaluate impact? | Change notifications, release notes, review records, regression test reports |

### 3.3. Linking evidence to the risk register

An evidence record should reference:

- Requirement ID or control ID.
- Risk ID and controlled consequences.
- Specific service and component.
- Applicable environment, region, and tier.
- Accountable evaluator/owner.
- Collection date and validity period.
- Acceptance criteria.
- Gaps and residual risks.

One assurance report may support multiple controls, yet it must specify exactly which sections substantiate which requirements. Avoid attaching one generic document to every risk merely to tick an evidence checkbox.

## 4. Types of provider evidence

Cloud providers supply diverse assurance documents and data. Each proves a distinct aspect and carries its own limitations.

### 4.1. Certifications and audit reports

Examples include:

- Information security management standard certifications.
- Independent service control reports.
- Security or privacy assessment reports.
- Industry- or region-specific compliance reports.
- Periodic independent audit reports.
- Attestations confirming evaluated system and service scopes.

When reviewing these, verify:

- The exact legal entity or provider unit audited.
- Which services, regions, and deployment models sit in scope.
- Report timeframe and audit period end date.
- Exceptions, findings, or qualifications.
- Complementary controls that customers must implement themselves.
- Scope of subcontractors or subprocessors.
- Whether the report is full text or an executive summary.
- Remediation of findings after the audit period.

A corporate certification does not automatically prove every service, region, or setup used by a customer lies within scope.

### 4.2. Service architecture and security documentation

This documentation may describe:

- Logical architecture and service boundaries.
- Tenant isolation models.
- Encryption, key management, and network protections.
- HA, replication, and failover mechanisms.
- Backup, restore, and retention behavior.
- Identity integration and access controls.
- Logging, monitoring, and auditing capabilities.
- Limits, quotas, and availability zones.

Architecture documentation clarifies how a service is designed, yet does not prove the customer's tenant configuration is correct. Pair it with actual configuration evidence.

### 4.3. SLAs and service commitments

SLAs generally describe service commitments under specified terms, scopes, and calculation methods. Inspect:

- Which services and tiers are covered.
- Definitions of downtime and availability.
- Measurement windows and formulas.
- Exclusions.
- Conditions the customer must satisfy.
- Service credit claim procedures.
- Whether the SLA commits to recovery, durability, or availability only.

An SLA is not equivalent to an internal SLO and does not guarantee an end-to-end application meets its targets. A service can satisfy its SLA while the customer application fails due to misconfiguration, dependencies, or retry bugs.

### 4.4. Operational and change documentation

Additional evidence may include:

- Service health dashboards and incident histories.
- Release notes and deprecation notices.
- Maintenance schedules and patch notices.
- Migration guides.
- Quotas and limits documentation.
- Incident reports or post-incident summaries.
- API, SDK, or behavioral change notices.
- Support docs and provider tickets.

Evaluate these materials against current dates and exact active services. Online docs can update without keeping historical versions; save dated snapshots when traceability is required.

## 5. Evaluating scope and trustworthiness of provider evidence

Not every document displaying a logo or standard name fits the requirement being proved. Evaluate evidence across multiple dimensions.

### 5.1. Scope verification

- Exact service name.
- Included regions or locations.
- Active service tier, edition, or features.
- Deployment model.
- Organizational or legal entity scope.
- Involved subprocessors.
- Data types and use cases.
- Evaluated timeframe.

If a service runs in a region excluded from a report, conclusions from another region cannot automatically be transferred.

### 5.2. Timing and freshness checks

Record:

- Document publication date.
- Assessment or reporting period.
- Certification expiration date, if any.
- Date the provider last updated the document.
- Date the team downloaded or verified it.
- Changes occurring after the document date.

A report whose evaluation period ended months ago may still remain useful, provided no material changes occurred and supplemental evidence covers the interim gap.

### 5.3. Checking evidence types

| Type | What it can substantiate | What it does not prove alone |
|---|---|---|
| Certification | Management system or control scope evaluated against a standard | Customer account is configured accurately |
| Audit report | Control design/operation within a specific period and scope | Customer implemented all required controls |
| SLA | Service commitment under defined terms and conditions | End-to-end application meets SLOs |
| Service architecture | How the service is designed and constrained | Live deployment config is free of errors |
| Service status | Provider-reported service condition | Every customer request succeeded |
| Release notes | Announced changes | Zero impact outside documented items |
| Support tickets | Provider acknowledged and handled a specific issue | Root cause is eliminated across all regions |

### 5.4. Reading exceptions and complementary user entity controls

Assurance reports often list controls the customer must execute. For example, a provider may supply encryption capabilities while requiring the customer to turn them on, manage keys, and restrict permissions. These are commonly framed as complementary user entity controls.

Never skip exceptions or assumptions. If a report states customer controls are necessary, obtain internal evidence showing those controls are implemented and operating.

### 5.5. Classifying evaluation outcomes

Consider:

- **Sufficient:** evidence matches scope, remains valid, and supports the requirement.
- **Partially sufficient:** supports part of the requirement; missing scope or supplemental evidence.
- **Out of scope:** document does not cover the relevant service or region.
- **Stale:** outdated or no longer reflects current state.
- **Inconclusive:** insufficient information to evaluate.
- **Not available:** provider does not supply the required evidence type.

Every status needs a rationale, owner, and next action. Never treat “Not available” as passing.

## 6. Customer-side evidence

Providers cannot prove on the customer's behalf that accounts, networks, data, and applications are properly configured. Teams must collect evidence from their own environments and processes.

### 6.1. Configuration evidence

May include:

- Infrastructure-as-code and plan/apply outputs.
- Service configuration exports.
- IAM policies and role bindings.
- Network security rules, routes, and private endpoints.
- Encryption settings and key policies.
- Backup retention, replication, and lifecycle rules.
- Audit logging configuration.
- Quotas, autoscaling, and service limits.
- Public access and data-sharing policies.

Save snapshots with timestamps, environments, controlled account/project IDs, and configuration commits. Intended configuration in code does not prove actual deployed state; verify live settings or drift.

### 6.2. Audit and operational evidence

- Audit events for permission or configuration changes.
- Deployment logs and change records.
- Access reviews and approvals.
- Backup job statuses.
- Restore exercise outcomes.
- Failover events and recovery timings.
- Metrics, logs, traces, and alert histories.
- Incident records and postmortems.
- Evidence of handling provider notices.

Track sources, clock synchronization, retention, and access controls. Missing logging or expired data constitutes an evidence gap to document.

### 6.3. Process control evidence

- Reviews and approvals for infrastructure changes.
- Provisioning and revocation workflows.
- Periodic configuration checks.
- Access recertification.
- Vulnerability handling procedures.
- Runbooks and drills.
- Vendor risk assessment records.
- Contracts, security addenda, and incident notification procedures.

Written policies prove only that rules exist on paper. Operational proof requires sample execution records, logs, or check results.

## 7. Behavioral testing of managed services

Provider documentation does not replace testing how the application uses the service. Test observable behaviors at service boundaries.

### 7.1. Managed databases

Objectives may include:

- Connecting with least-privilege identity and permissions.
- Accurate queries and transactions under normal conditions.
- Behavior when connections time out or pools exhaust.
- Retries and handling of transient errors.
- Backups and point-in-time restores.
- Migrations and schema compatibility.
- HA/failover within permitted bounds.
- Encryption and key access permissions.
- Audit events for critical accesses or changes.

Record instance/tier type, engine version, region, HA configuration, backup retention, and connection limits. Do not run destructive tests against production services without dedicated plans and approvals.

### 7.2. Object storage

Verify:

- Buckets/containers are not unintentionally public.
- IAM and policies restrict access to exact principals.
- Encryption and key access.
- Versioning, retention, and lifecycle rules.
- Uploads/downloads and large object handling.
- Multipart uploads and interrupted transfers.
- Replication and accessibility of replicas.
- Deletions, recovery, and retention locks if applicable.
- Audit logs for sensitive actions.

Distinguish successfully uploading an object from being able to recover it after deletion or regional failure. Those goals need separate evidence.

### 7.3. Message queues and event services

Verify:

- Publish/consume adherence to contracts.
- Acknowledgements and redelivery.
- Duplicate delivery and idempotent processing.
- Ordering within guaranteed bounds.
- Retries, dead-letter queues, and poison messages.
- Consumer lag and back-pressure.
- Quotas, retention, and message expiration.
- Handling when the broker is transiently unavailable.

Never assume every managed queue delivers end-to-end exactly once. Read the service guarantees and confirm the application handles duplicates, ordering, and retries per the actual model.

### 7.4. Identity and access services

Verify:

- Authentication and federation.
- Role mapping and per-tenant permissions.
- Token lifetime, audience, issuer, and rotation.
- Session or permission revocation.
- MFA or mandatory policies.
- Audit logs for role changes and logins.
- Behavior when the identity provider is unavailable.
- Permissions of workload identities and service accounts.

Provider evidence regarding IAM features does not prove customer policies are configured accurately. Combine policy exports, negative tests, and audit events.

### 7.5. Managed caches, search, and analytics

Depending on the service, check:

- Cache eviction, TTL, and invalidation.
- Behavior on cache misses or unavailability.
- Search index consistency and reindexing.
- Data ingestion delay and duplicates.
- Query limits, quotas, and throttling.
- Backups/snapshots and restores.
- Access control and encryption.
- Recovery when nodes or partitions shift.

Base targets on provider-published guarantees and application risk. Avoid applying generic assumptions across every managed product.

## 8. Security and privacy evidence

Managed services offer numerous security controls, yet teams must verify how they are configured and used within the specific architecture.

### 8.1. Identity and access permissions

Evidence may include:

- Role/policy exports.
- Lists of principals and service identities.
- Access reviews and approvals.
- Audit logs for granting, modifying, and revoking access.
- Negative tests proving unauthorized access is denied.
- Evidence of least privilege usage.
- Checks on privileged and break-glass accounts.

Inspect both control-plane and data-plane permissions. Someone lacking permission to change config may still hold permission to read data, or vice versa.

### 8.2. Encryption and key management

Verify:

- Encryption at rest and in transit.
- Key types and owners.
- Key policies, grants, and rotation.
- Procedures to revoke or disable keys.
- Behavior when keys become unavailable.
- Audit logs of key usage.
- Scope of services and data types encrypted.

Do not rely merely on statements that “the service supports encryption.” Obtain evidence that encryption is enabled, appropriate keys are used, and the application creates no uncontrolled access paths.

### 8.3. Data residency, retention, and deletion

Confirm:

- Hosting regions for primary data and replicas.
- Where backups or logs may reside.
- Involved subprocessors.
- Retention periods and lifecycle policies.
- Data deletion workflows and completion timelines.
- How data inside snapshots, backups, and replicas is handled.
- Notification obligations if storage locations change.

Setting a region on the primary workload does not prove all replicas, logs, and backups stay in that region. Consult service docs and exact terms.

### 8.4. Vulnerability management and patching

Providers may patch underlying platform layers, yet customers remain responsible for runtimes, libraries, configurations, and application components within their scope. Record:

- What the provider patches.
- How maintenance or vulnerability advisories arrive.
- Remediation timelines and SLAs if any.
- Whether customers can choose maintenance windows.
- How versions are verified post-patch.
- Compatibility tests and rollback plans.
- Components remaining under customer responsibility.

Never conclude managed services require no vulnerability reviews solely because the provider manages the OS.

## 9. Availability, durability, and recovery evidence

Availability of a managed service does not guarantee the end-to-end application stays available. Evaluate both provider commitments and the customer system's fault handling.

### 9.1. Availability

Evidence may include:

- SLAs and service commitments.
- Service health histories.
- Customer-side availability metrics.
- Error rates, timeouts, and dependency latency.
- HA and failover configurations.
- Verification of retries, circuit breakers, and graceful degradation.
- Smoke test results post-failover.

Define availability around user experience or transactions, not merely service control-plane status.

### 9.2. Durability and integrity

For data, distinguish:

- Provider storage durability commitment.
- Application writing accurate data.
- Preventing duplicate or corrupt writes.
- Replica consistency per service tier.
- Restorability of backups.
- User accessibility to data after recovery.

Provider durability evidence does not replace customer business reconciliation or restore exercises.

### 9.3. Backup and restore

An evidence plan should include:

- Backup policies and retention.
- Job status and completion rates.
- Scope of databases, buckets, or volumes.
- Snapshot IDs and creation timestamps.
- Restore results into a safe environment.
- Measured actual recovery duration.
- Reconciliation of record counts, checksums, or business invariants.
- Permissions and executor identity.
- Discovered errors or limitations.

A “backup succeeded” status alone does not prove restores succeed. Test recovery periodically against RPO/RTO and risk targets.

### 9.4. Failover and disaster recovery

Clarify:

- Multi-zone or multi-region architecture.
- Scope of replicated components.
- Target RPO/RTO.
- Failover trigger mechanisms.
- Dependencies on identity, DNS, networking, and keys.
- Potential data loss or lag.
- Application verification post-failover.
- Failback and resynchronization procedures.
- Decision authority and communication plans.

An architecture marketed as multi-region does not prove failover works properly. Rehearsals and measured outcomes are necessary.

## 10. Safe testing and evidence collection

Managed services often run on infrastructure shared with other customers. Testing must respect service limits and avoid unintended blast radius.

### 10.1. Classifying test activities

- **Configuration verification:** checking settings, policies, and service states.
- **Functional integration:** verifying application behavior across service APIs.
- **Negative/security testing:** confirming unauthorized access is rejected.
- **Resilience testing:** testing timeouts, retries, failover, and dependency loss.
- **Performance testing:** measuring latency, throughput, quotas, and throttling.
- **Recovery testing:** restoring backups, reconciling data, and verifying RPO/RTO.

### 10.2. Controls before testing

Before activities that generate load or disruption:

- Confirm scope and environment.
- Review terms and acceptable-use policies.
- Check quotas, rate limits, and costs.
- Use synthetic or approved datasets.
- Schedule a test window with an on-duty owner.
- Prepare rollback and emergency stop procedures.
- Notify dependent teams.
- Capture pre-test baselines.

Never run stress, chaos, or failover tests on production services without explicit approval and impact controls.

### 10.3. Preserving reproducible results

Each test run should record:

- Test ID and objective.
- Service, region, tier, and account/project scope.
- Build, commit, and artifact.
- Environment and configuration.
- Timestamp and workload.
- Dataset or seed.
- Results, logs, traces, and metrics.
- Provider evidence if applicable.
- Owner, reviewer, and limitations.
- Resulting defects or incidents.

## 11. Reviewing provider changes and notices

Managed services can change versions, APIs, behavior, quotas, regional availability, or maintenance schedules without direct customer deployment. Teams need a process to monitor and evaluate impact.

### 11.1. Types of changes to monitor

- Deprecations or end-of-life notices.
- API, SDK, or protocol changes.
- Changes to security defaults.
- Patches, maintenance, and engine upgrades.
- Quota, rate limit, or pricing tier shifts.
- SLA or service commitment revisions.
- Region/zone launches or retirements.
- Subprocessor or data residency changes.
- Incidents and security advisories.
- Logging, metric, or audit event changes.

### 11.2. Notice-handling workflow

1. Receive notices via official channels.
2. Identify affected services, regions, tiers, and workloads.
3. Link to relevant requirements, risks, and tests.
4. Assess timing and impact severity.
5. Assign technical owner and decision maker.
6. Plan testing, migration, or configuration updates.
7. Gather pre- and post-change evidence.
8. Update docs, runbooks, and risk records.
9. Monitor once changes take effect.

### 11.3. Never treat a provider notice as completed verification

Notices indicate planned or enacted provider changes. Customers still must verify their own applications, integrations, data, and configurations. If a change does not impact a workload, document the assessment rationale rather than silently ignoring the notice.

## 12. Evidence management matrix

A matrix links requirements to evidence sources, owners, frequencies, and evaluation criteria.

### 12.1. Matrix template

~~~text
Evidence ID:
Requirement / Control ID:
Risk ID:
Cloud service / component:
Provider or customer evidence:
Evidence description:
Source / system:
Scope (account, region, tier, environment):
Date collected / period covered:
Freshness / expiry:
Owner:
Reviewer / approver:
Acceptance criteria:
Result:
Known limitations / gaps:
Related test / build / incident:
Storage location / access classification:
Next review date:
~~~

### 12.2. Matrix examples

| Requirement/risk | Service | Provider evidence | Customer evidence | Owner |
|---|---|---|---|---|
| Database accessible only by authorized workloads | Managed database | IAM/network capability docs and assurance scope | IAM exports, network rules, audit events, negative integration tests | Platform Owner and Data Owner |
| Data is encrypted | Object storage | Encryption and key service documentation | Bucket configuration, key policies, audit logs, access tests | Security Owner |
| Data recoverable within RTO | Database | Backup/restore capability, service commitment | Restore exercise, actual duration, data reconciliation | Database/Service Owner |
| Messages handled safely on redelivery | Managed queue | Delivery semantics, retention, and quota docs | Duplicate delivery tests, idempotency tests, DLQ evidence | Application Owner |
| Permission changes can be investigated | Identity service | Audit capability and log retention options | Audit config, sample events, access review records | Identity Owner |
| Service operates per commitments | Cloud platform | SLA and service health reports | Customer SLIs, incident history, and dependency dashboards | SRE/Service Owner |

One row may require multiple pieces of evidence. Mark an item passing only when all relevant conditions hold or an exception has been approved by authorized personnel.

## 13. Assessing evidence gaps

Not every risk can be verified directly. Certain internal provider operations can only be evaluated via assurance reports, contracts, or indirect evidence.

### 13.1. Types of gaps

- Provider does not disclose internal details.
- Assurance report omits the active region or tier.
- Document is expired or lacks a current edition.
- Customer-side logs are missing for investigable events.
- Backups show success yet have never been restored.
- SLAs exist yet end-to-end SLIs are unmeasured.
- Failover cannot be tested due to service limits or cost.
- Control ownership is unclear.
- Provider notices lack impact assessments.
- Evidence is stored yet irretrievable or inaccessible due to permissions.

### 13.2. Addressing gaps

Options include:

- Requesting formal documentation or confirmations from the provider.
- Adding evidence from customer-side configs and audit logs.
- Designing behavioral tests at service boundaries.
- Strengthening monitoring and alerting.
- Executing restore or failover exercises in suitable environments.
- Selecting services or tiers offering stronger assurance.
- Narrowing usage scope or adding compensating controls.
- Recording residual risk and obtaining authorized acceptance.

Never turn “cannot test” into “pass.” Document confidence levels and explicit gap decisions.

### 13.3. Distinguishing indirect and direct evidence

For example, provider docs stating backups are encrypted provide evidence of provider capability or control. Tenant backup configs show the customer enabled the feature. A restore test provides direct evidence that specific data recovers under tested conditions.

Evidence types complement one another, yet never fully substitute for each other.

## 14. Managing evidence lifecycle and integrity

Evidence can be sensitive, expire, or lose links over time. Manage it as an owned asset with a defined lifecycle.

### 14.1. Collection and storage

Each piece of evidence needs:

- Unique ID.
- Official source or collection system.
- Collection date and collector.
- Covered scope and period.
- Version or digest if available.
- Description of generation and any transformations.
- Access permissions and classification.
- Retention period and review date.
- Links to requirements, risks, and services.

### 14.2. Protecting sensitive information

Provider reports, cloud logs, and configs may contain restricted information. Enforce:

- Storage in approved repositories.
- Least-privilege access restrictions.
- Exclusion of secrets, tokens, or private keys from evidence.
- Masking personal data when unnecessary.
- Tracking downloads or sharing if policy mandates.
- Revoking access when users no longer require it.
- Deletion or archiving per retention policy.

### 14.3. Versioning and change trails

When provider documents update, avoid overwriting prior versions still needed for audits or historical decisions. Preserve versions, download dates, and effective periods. For configs, maintain links to commits or snapshots to confirm which exact state was evaluated.

Complex forensic ceremonies are unnecessary for every document. Control rigor should match sensitivity, risk, and compliance obligations.

## 15. Responsibilities and evidence governance

Evidence collection requires clear ownership. Providers supply materials, yet the customer remains responsible for assessing suitability against its architecture and risks.

### 15.1. Common roles

- **Cloud service owner:** accountable for selecting, configuring, and using the service.
- **Platform/SRE owner:** manages infrastructure, networking, observability, and recovery.
- **Security owner:** evaluates assurance, identity, encryption, and security evidence.
- **Data owner:** manages classification, residency, retention, and data recovery.
- **Application owner:** verifies behavior, integrations, and error handling.
- **QA/Test owner:** designs tests, collects outcomes, and links evidence.
- **Vendor/procurement owner:** manages contracts, SLAs, notices, and support channels.
- **Risk/compliance owner:** evaluates controls, gaps, and risk acceptance.
- **Release owner:** uses evidence and risk posture to make release decisions.

### 15.2. Illustrative RACI

| Activity | Cloud/Platform Owner | Security | Data Owner | QA/Test | Vendor Owner | Release/Risk Owner |
|---|---|---|---|---|---|---|
| Define services and scope | A/R | C | C | C | C | I |
| Collect assurance reports | C | C | I | I | A/R | I |
| Evaluate certification scope | C | A/R | C | I | R | I |
| Verify cloud configuration | A/R | C | C | C | I | I |
| Integration behavior testing | C | C | C | A/R | I | I |
| Backup/restore testing | R | C | A/R | C | I | I |
| Assess gaps and risks | C | R | R | C | C | A |
| Approve exceptions | C | C | C | C | I | A/R |
| Periodic evidence review | R | R | R | R | R | A or delegate |

Adapt the matrix to the organization and designate one accountable individual per decision. Where activities involve multiple technical owners, assign a coordinator.

### 15.3. Review cadence

Review triggers can follow:

- Periodic schedules, such as quarterly or per audit cycle.
- Major releases or architectural changes.
- Provider updates to SLAs, certifications, or service scopes.
- Region, tier, or service type migrations.
- Incidents, security advisories, or outages.
- Changes in data classification or compliance rules.
- Expired or irretrievable evidence.

Cadence should match risk levels and change velocity. Never assume a certification collected once stays valid indefinitely.

## 16. Comprehensive example: application using managed database, object storage, and queue

A cloud-hosted SaaS platform relies on three managed services:

- Database storing accounts and transactions.
- Object storage storing documents.
- Queue handling asynchronous tasks.

The team identifies key risks: unauthorized access, data loss, duplicate message processing, and service disruption.

### 16.1. Provider evidence

- Assurance reports covering active services and regions.
- Database documentation on HA, backups, and encryption.
- Object storage docs on durability, versioning, and lifecycle.
- Queue docs on delivery semantics, retention, and dead-lettering.
- SLAs and service health histories.
- Maintenance, deprecation, and security advisories.

The team verifies reporting periods, service scopes, tiers, and complementary customer controls.

### 16.2. Customer-side evidence

- Infrastructure-as-code and config snapshots.
- IAM policies, network rules, and key policies.
- Backup retention and restore exercise outcomes.
- Object access policies and negative tests denying public access.
- Queue consumer tests covering duplicates, retries, and dead-lettering.
- Audit logs and traces with correlation IDs.
- Availability, latency, error rate, and consumer lag metrics.
- Incident records and failover rehearsal outcomes.

### 16.3. Verification and decision

The team links every artifact to requirements and risks. If the provider offers backup capabilities yet customer restore tests have not run, recovery status stays partially evaluated. If the queue offers at-least-once delivery, the application must prove idempotent handling. If the SLA holds while end-to-end app metrics breach thresholds, the release must still be judged against product SLOs and risks.

When gaps appear, owners schedule follow-up evidence or mitigations. The release owner authorizes proceeding only once mandatory gates pass or authorized exceptions are approved.

## 17. Common pitfalls

- **Using broad certifications to assume all services are safe:** overlooks scope, region, tier, and audit period.
- **Assuming the provider handles everything:** misses customer-owned configuration, identity, data, and app logic.
- **Saving only the SLA:** omits measuring end-to-end availability and behavior.
- **Trusting backup success statuses:** fails to prove restore and data integrity.
- **Assuming queues are exactly-once:** skips tests for duplicates, retries, and idempotency.
- **Treating architecture docs as config proof:** capability does not mean enabled or configured right.
- **Ignoring customer controls in audit reports:** leaves internal evidence missing.
- **Skipping service scope checks:** documentation fails to cover the exact active service.
- **Using stale documents:** misses service changes and audit windows.
- **Checking only the control plane:** omits verifying data-plane and application behavior.
- **Running uncontrolled destructive tests:** affects shared infrastructure or drives unexpected cost.
- **Storing evidence untied to builds and regions:** prevents reproducing decisions.
- **Treating gaps as passing:** masks unverified risks.
- **Lacking evidence owners:** materials expire or shift with nobody updating them.

## 18. Checklist for defining evidence for managed components

- [ ] Inventoried managed services, regions, tiers, and intended uses.
- [ ] Defined provider/customer responsibility boundaries per service.
- [ ] Translated requirements and risks into concrete evidence questions.
- [ ] Verified assurance reports and certifications match scope, period, and legal entity.
- [ ] Evaluated exceptions and complementary customer controls.
- [ ] Distinguished SLAs from internal SLOs and end-to-end availability.
- [ ] Collected actual customer-side configuration evidence.
- [ ] Verified IAM, networking, encryption, keys, and logging.
- [ ] Addressed data protection, retention, deletion, and residency.
- [ ] Paired backups with restore evidence and reconciled outcomes.
- [ ] Tested HA/failover/DR within permitted scope.
- [ ] Created appropriate tests for databases, storage, queues, identity, and dependencies.
- [ ] Addressed retries, duplicates, ordering, timeouts, and quotas.
- [ ] Assigned owners to evaluate provider notices and service changes.
- [ ] Tagged evidence with sources, dates, scopes, versions, owners, and storage locations.
- [ ] Protected sensitive data and secrets.
- [ ] Documented gaps, limitations, and residual risks explicitly.
- [ ] Built traceability matrix linking requirements, risks, tests, and releases.
- [ ] Established review cadence and refresh triggers.
- [ ] Grounded release decisions in evidence and authorized risk acceptance.

## Conclusion

Defining evidence for cloud platforms with managed components requires understanding shared responsibilities and combining both provider and customer evidence. Assurance reports, certifications, SLAs, and architecture docs help evaluate provider capabilities and commitments within explicit scopes; configurations, audit logs, metrics, integration tests, restore exercises, and operational records prove how customers deploy and consume services. Check every piece of evidence for scope, freshness, source, reliability, and limits. When evidence connects to requirements, risks, services, regions, builds, and owners, teams surface gaps, govern changes, and base release decisions on sound evidence rather than assuming managed services satisfy all requirements automatically.
