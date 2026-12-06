# Recording Residual Risk When Teams Do Not Control Dependencies

A production service rarely runs independently. Applications rely on cloud providers, DNS, identity providers, payment gateways, SaaS tools, data providers, notification platforms, libraries, or operations teams running shared systems. A service team can design timeouts, retries, caches, circuit breakers, and fallbacks, yet cannot directly control when a provider suffers an outage, its restoration sequence, platform changes, or the behavior of other customers sharing the same infrastructure.

Risk that persists after controls have been applied is called residual risk. Teams must explicitly document this risk, assess its impact on services and users, identify an authorized risk acceptor, set review deadlines, and monitor conditions that reopen the decision. Writing a single line such as "vendor dependency" or "SLA guaranteed by provider" does not prove operational readiness.

Within module `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS`, documenting residual risk is part of the production launch decision. Service Owners must understand dependencies, SLIs/SLOs, capacity, alerting, runbooks, and incident response. Operational Readiness Review (ORR) must examine both mitigations and uneliminated risks, supporting evidence, accountable owners, and time-bounded acceptance decisions. Recording a risk does not automatically permit it to remain; it must pass proper governance authority and organizational readiness criteria.

## 1. Understanding dependency risk and residual risk

Dependency risk arises when a critical service capability sits outside the owning team's direct control. Dependencies can be external vendors, shared internal platforms, services owned by other teams, or chains of subcontractors.

### 1.1. Common dependency categories

| Category | Examples | What service teams typically do not fully control |
|---|---|---|
| Cloud and infrastructure | Compute, storage, managed databases, networking, regions | Platform outages, maintenance schedules, quotas, recovery order, service changes |
| Identity and security | SSO, MFA, KMS, certificate authorities, secrets managers | Availability, auth policies, key services, recovery procedures |
| Network and naming | ISPs, DNS providers, CDNs, WAFs, certificate validation | Routing, propagation, global outages, control planes |
| Transactions and payments | Payment gateways, banking APIs, fraud providers | Transaction declines, latency, quotas, settlements, and disputes |
| SaaS and operational platforms | Ticketing, monitoring, paging, CI/CD, source control | Tenant outages, API limits, data exports, feature changes |
| External data | Data feeds, geocoding, market data, address validation | Freshness, accuracy, completeness, and data usage rights |
| Contractors and support | Managed services, support providers, on-call specialists | Staffing capacity, response times, on-call schedules, knowledge retention |
| Software and supply chain | Open-source packages, vendor agents, runtimes, container images | Vulnerabilities, end-of-life, maintainer availability, provenance |

### 1.2. Distinguishing dependency, risk, issue, and residual risk

- **Dependency:** a component or external party required by the service to perform a function.
- **Risk:** the possibility of an uncertain event occurring that impacts objectives.
- **Issue:** an event already occurring or an existing non-compliant condition requiring remediation.
- **Inherent risk:** the level of risk before accounting for specific controls.
- **Residual risk:** the remaining risk after evaluating existing controls and their proven effectiveness.

Example: a payment gateway is a dependency. The gateway failing during peak hours is a risk. The gateway currently returning 20% timeouts is an issue. After adding circuit breakers, bounded retries, and a secondary payment option, there remains a possibility that both gateways fail simultaneously or the backup lacks capacity; that is residual risk.

Never use a risk register to mask a known issue. If a mandatory control is currently broken, log a separate issue with an owner and remediation plan, and assess the service's residual risk while that issue persists.

### 1.3. Risk assessment lifecycle

~~~mermaid
flowchart TD
    A[Identify dependency] --> B[Describe risk scenario]
    B --> C[Assess inherent risk]
    C --> D[Identify and test controls]
    D --> E[Assess residual risk]
    E --> F{Within risk appetite?}
    F -->|No| G[Mitigate, avoid or escalate]
    F -->|Yes, with authority| H[Accept with guardrails and expiry]
    G --> I[Track actions and reassess]
    H --> I
    I --> J[Monitor triggers and review]
~~~

This process does not stop after filling out a risk register. Reassess risks whenever dependencies, workloads, controls, or business impacts change.

## 2. Identifying dependencies and criticality to the service

Not every vendor introduces the same level of risk. An email service may tolerate delayed notifications; a payment provider outage can halt all transactions; an identity provider outage can lock out both users and operations responders.

### 2.1. Building a dependency inventory

For each dependency, record:

- Service, vendor, or owning team name.
- Consumed capabilities and associated business flows.
- Required endpoints, regions, tenants, accounts, or integration IDs.
- Criticality level and service tier.
- Internal owner, backup owner, and vendor contacts/escalation paths.
- SLAs/SLOs, support plans, quotas, and maintenance windows.
- Data classification, transmitted/received data, and processing locations.
- Failure modes, known limits, and second-order dependencies.
- Current timeouts, retries, rate limits, circuit breakers, and fallbacks.
- Alternatives, switchover times, and failback criteria.
- Most recent assessment date and supporting evidence.

### 2.2. Mapping dependency chains and failure domains

An integration can rely on multiple layers invisible to direct inspection. For example:

~~~mermaid
flowchart LR
    U[User] --> S[Checkout service]
    S --> P[Payment API]
    P --> I[Vendor identity]
    P --> N[Vendor network / DNS]
    P --> B[Banking network]
    S --> O[Internal observability]
    O --> X[External SaaS]
~~~

If two different vendors share a cloud region, DNS provider, or identity platform, they may not be independent during major outages. Contracting with two vendors does not automatically create two isolated failure domains.

### 2.3. Determining criticality per business flow

Evaluate dependencies using these questions:

- If the dependency is lost for 5 minutes, 1 hour, or 1 day, what can users no longer do?
- Can the service continue in degraded mode?
- Can work be queued and processed later?
- Can data become lost, duplicated, corrupted, or stale?
- Are payments, safety, security, privacy, or contractual obligations impacted?
- Can the team keep operating if the management tooling for the dependency itself fails?
- Can the service switch to an alternative within RTO?

A dependency can be critical for one journey without being critical for the whole service. Document specific blast radius rather than attaching a generic "critical vendor" label.

### 2.4. Distinguishing direct and indirect dependencies

Direct dependencies are invoked or operated by the application. Indirect dependencies sit further down the vendor's processing chain—such as cloud providers, DNS, identity, subprocessors, data centers, or certificate authorities. Where full dependency-chain visibility is lacking, record uncertainty explicitly and request appropriate disclosures or evidence from the vendor.

Never assume a vendor's silence on sub-dependencies means none exist. Lack of supply-chain visibility is itself a risk to record.

## 3. Writing assessable risk statements

A strong risk statement describes cause, event, and impact so readers understand what can go wrong, why, and the resulting service impact.

### 3.1. Cause-event-impact structure

~~~text
Because of [cause or condition],
[uncertain event] may occur,
leading to [impact on users, service, or organization].
~~~

Example:

"Because the payment provider is the sole processor for certain card types and the service team does not control provider restoration timelines, the provider may suffer an outage during peak transaction hours, leading to failed checkouts, rapid error budget burn, and lost revenue."

Another example:

"Because paging relies on a single SaaS platform whose login path uses the same primary identity provider, an identity provider outage may prevent on-call responders from receiving or acknowledging pages, leading to delayed incident detection and response."

### 3.2. Avoiding overly vague descriptions

Statements like "vendor may fail," "SaaS is unstable," or "third-party dependency risk" drive no concrete action. Clarify:

- Which vendor capability is used.
- Specific conditions or failure modes.
- Affected scope and user cohorts.
- Meaningful durations or thresholds.
- Which controls mitigate it.
- Which aspects remain outside team control.

### 3.3. Separating technical risk from business risk

A timeout is rarely the end impact. Translate technical failures into meaningful consequences:

| Failure mode | Technical effect | Service/business impact |
|---|---|---|
| Payment API timeout | Requests stall and retry | Transactions fail or end in indeterminate payment states |
| DNS provider outage | Hostnames fail to resolve | Users and workloads cannot connect to endpoints |
| SaaS monitoring outage | Dashboards/alerts unavailable | Delayed on-call detection; prolonged incidents |
| Stale vendor data feed | Data updates lag | Business decisions made on outdated data |
| Cloud region disruption | Resources unavailable | Partial or total loss of serving capacity |
| Delayed support response | Lacking specialist assistance | RTO may breach targets |

### 3.4. Linking risks to SLIs/SLOs and RTO/RPO

For each risk scenario, identify affected metrics or targets:

- User journey availability and success rates.
- Latency or end-to-end business completion time.
- Error budget burn rates.
- Queue age, backlogs, and data freshness.
- RTO/RPO and dependency recovery duration.
- Rate of transactions needing manual reconciliation.
- Time to detect, acknowledge, and escalate incidents.

Do not tie every risk to one generic SLO. A payment provider outage can hurt payment success rates while website availability remains green.

## 4. Assessing likelihood, impact, and uncertainty

Risk assessment should avoid false precision. Apply consistent organizational methodology, state assumptions explicitly, and separate known facts from unknowns.

### 4.1. Assessing likelihood

Likelihood may consider:

- Vendor incident and outage history.
- Platform maintenance and change frequency.
- Verified public incidents or advisories.
- Maturity of vendor controls and DR practices.
- Complexity, depth, and number of failure domains in the dependency chain.
- Frequency of hitting quotas/rate limits or capacity ceilings.
- Rate of API, schema, certificate, or authentication changes.
- Frequency and outcomes of internal testing.
- Time elapsed since the last test and evidence gaps.

Never treat "never failed yet" as zero likelihood. It may simply reflect short observation windows, untested failure modes, or incomplete vendor incident disclosures.

### 4.2. Assessing impact

| Dimension | Question |
|---|---|
| Users | How many users, tenants, or journeys are affected? |
| Availability | Does it breach internal SLOs or external SLAs? |
| Latency | Does completion time exceed business limits? |
| Data | Can data be lost, duplicated, corrupted, stale, or exposed? |
| Security/privacy | Are identities, access, secrets, or personal data affected? |
| Financial | Are transactions lost, or do recovery costs or SLA credits apply? |
| Compliance/contract | Are notification, retention, or contractual duties affected? |
| Operations | Can the team detect, investigate, and recover within RTO? |
| Reputation | Does it erode user trust or partner relationships? |

### 4.3. Using defined rating scales

If the organization uses a likelihood/impact matrix, apply approved definitions and thresholds. Illustrative example:

| Level | Likelihood | Impact |
|---|---|---|
| 1 - Low | Rare in the current context and assessment horizon | Minor impact; workarounds exist; service objectives unaffected |
| 2 - Medium | Plausible or similar signals observed | Limited subset of users/journeys impacted |
| 3 - High | Precedented or recurring conditions exist | Key SLOs may breach; recovery requires multi-team coordination |
| 4 - Very High | Actively occurring, frequent, or highly probable | Widespread impact; critical data/safety/obligations at risk |

Do not adopt this sample table if your organization maintains a different risk matrix. Never sum or multiply scores mechanically without policy guidance. When severe dimensions such as safety or data loss are implicated, follow dedicated escalation rules even if arithmetic scores appear low.

### 4.4. Recording uncertainty and evidence gaps

Every assessment should document:

- Data sources and collection dates.
- Time horizon covered by the data.
- Source reliability and limitations.
- Assumptions regarding capacity, support, and recovery.
- Undisclosed or unverified vendor details.
- Untested or partially tested controls.
- How uncertainty could shift the risk rating.

If you do not know whether a vendor restores service in 4 hours or 4 days, never log a 4-hour RTO simply because the contract commits to a 4-hour support response. Response time does not equal service restoration time.

## 5. Evaluating existing controls and real effectiveness

Controls reduce likelihood, impact, or detection/recovery times. Evaluate both design intent and whether controls actually work under real conditions.

### 5.1. Control categories

| Category | Purpose | Examples |
|---|---|---|
| Preventive | Prevent or lower event probability | Quotas, validation, least privilege, network segmentation, change reviews |
| Detective | Detect events early | Synthetic checks, SLI alerts, vendor status feeds, audit logs |
| Responsive | Limit impact when events occur | Circuit breakers, rate limits, failover, degraded modes, traffic shifting |
| Recovery | Restore service state | Restores, replays, reconciliation, alternate providers, manual procedures |
| Governance | Ensure ownership and proper decisions | Contract reviews, risk acceptance, escalation, periodic reassessment |

### 5.2. Technical controls for vendor outages

Depending on dependency type, consider:

- Bounded timeouts aligned with business deadlines.
- Bounded retries with exponential backoff and jitter.
- Circuit breakers to prevent failure amplification.
- Bulkheads and concurrency caps to protect internal resources.
- Queues and deferred processing for deferrable work.
- Idempotency and reconciliation when transaction outcomes are uncertain.
- Caches or stale-read modes when business rules allow.
- Tested secondary providers or alternate routes.
- Graceful degradation with clear user messaging.
- Monitoring independent of the monitored vendor itself.

Never enable infinite retries or automatic failover without understanding semantics. Switching to a second provider can cause duplicate transactions, differing fraud checks, schema mismatches, or ordering violations.

### 5.3. Contractual and operational controls

Verify:

- Availability SLAs, support response targets, and service credits.
- Maintenance notices and change notifications.
- Incident communication and status updates.
- RTO/RPO or recovery commitments if specified.
- Data export, retention, deletion, and exit assistance.
- Security incident notifications and audit evidence.
- Subprocessor disclosures and supply-chain change rules.
- Quotas, rate limits, and limit increase processes.
- Audit rights, assurance reports, and certification scope.

Contracts and service credits offset some commercial exposure, but never restore services, recover data, or rebuild user trust. Never treat SLAs as technical controls substituting for fallbacks and recovery tests.

### 5.4. Assessing control effectiveness

For each control, record:

- Owner and operational procedure.
- Protected scope.
- Activation criteria.
- Design evidence.
- Most recent test evidence.
- Observed results, defects, and discovered limits.
- Review cadence.
- Dependencies of the control itself.

For instance, "has secondary payment provider" is insufficient. Confirm credentials exist, routing can switch, the secondary holds sufficient quota/capacity, transaction data is compatible, when it was last tested, and who holds activation authority.

### 5.5. Avoiding double-counting control effectiveness

Two controls may share an underlying platform and lack true independence. For example, two alert channels relying on one identity provider or two DNS providers hosted in one cloud region. When assessing residual risk, check whether controls share common failure modes.

## 6. Identifying and describing residual risk

Residual risk reflects the assessment after accounting for verified, active controls. It must clearly state what cannot be eliminated or reduced further right now.

### 6.1. Common reasons risk persists

- The team does not own infrastructure or control vendor behavior.
- No compatible alternative provider exists.
- Switching providers takes weeks or months.
- Vendors withhold full failure domain or subprocessor details.
- Contracts lack adequate RTO/RPO commitments.
- Fallbacks exist without enough capacity for peak traffic.
- Data or transactions cannot shift safely between providers.
- Manual procedures operate only during business hours.
- Backup tooling still depends on primary identity, DNS, or networks.
- Cost, time, or migration risk makes further controls infeasible currently.

### 6.2. Residual risk statement template

~~~text
Risk ID:
Service / journey:
Dependency / vendor:
Risk owner:

Cause:
Event:
Impact:

Inherent risk:
Controls in place:
Control evidence and test date:
Control limitations:
Residual risk:
Likelihood / impact / uncertainty:
Affected SLI/SLO, RTO/RPO:

Treatment decision:
Acceptance authority:
Acceptance rationale:
Conditions / guardrails:
Expiry / review date:
Trigger for reassessment:
Action owner and due date:
Evidence links:
~~~

### 6.3. Complete residual risk example

**Risk ID:** VND-PAY-014  
**Dependency:** Primary payment provider for specific payment methods.  
**Cause:** The team does not control provider infrastructure, restoration schedules, or capacity. The secondary provider lacks support for all transaction types.  
**Event:** Primary provider suffers an outage during peak business hours.  
**Impact:** A subset of users cannot complete payments; checkout availability SLI degrades; indeterminate transactions require reconciliation.

**Controls in place:** deadline-aligned timeouts, bounded retries for eligible errors, circuit breaker, alerts on payment success rates, queueing for deferrable tasks, secondary provider for compatible transaction cohorts, and routing runbook.

**Control evidence:** fault-injection tests in staging; provider failover tests for supported transactions; per-provider dashboards; owner-reviewed runbook.

**Limitations:** Secondary provider does not support certain recurring payments or refunds. No control over primary provider restoration duration. Full peak traffic failover remains untested.

**Residual risk:** During prolonged primary provider outages, a subset of transactions will still fail or require manual processing; some transactions require reconciliation prior to retry.

**Treatment decision:** Time-bounded acceptance scoped to defined payment methods, conditioned on active alerting, user messaging, reconciliation, and bounded traffic shifting to the secondary provider.

**Owner/authority:** Payment Service Owner owns the risk; authorized approver per risk policy grants acceptance.  
**Review trigger:** SLO changes, traffic growth, vendor API changes, major incidents, or secondary provider scope expansion.  
**Expiry:** Review date recorded in the risk register; acceptance lapses if overdue without re-approval.

This example does not imply acceptance in any specific organization; it demonstrates the evidence required for authorized risk decisions.

## 7. Selecting a risk treatment option

After assessing residual risk, choose a treatment. "Accept" is only one option and requires proper authority.

### 7.1. Four primary treatment options

| Option | When appropriate | Example |
|---|---|---|
| Avoid | The risky activity or dependency can be eliminated | Dropping an API that fails data requirements |
| Mitigate/reduce | Controls can lower likelihood or impact | Adding timeouts, fallbacks, quotas, monitoring, or DR tests |
| Transfer/share | Partial consequences or obligations shift via contract/insurance | Service credits, support agreements, liability clauses |
| Accept | Residual risk sits within appetite and authorized approvers agree | Accepting bounded downtime with degraded modes and review dates |

Transferring/sharing never absolves the Service Owner of operational responsibility. Indemnity clauses cannot replace protecting users, restoring service, or safeguarding data.

### 7.2. When not to accept

Never accept risk solely because:

- The vendor claims "no major incidents."
- The contract includes service credits.
- Go-live is imminent with no time left.
- Accountability is unassigned.
- Impact or data scope remains unestimated.
- Key controls remain untested.
- The risk violates policies, laws, contracts, or safety thresholds.
- The proposer is self-approving beyond their authority.

When vital details are missing, demand evidence, restrict rollout scope, delay the capability, or escalate to the risk authority.

### 7.3. Binding acceptance to guardrails

Risk acceptance should specify concrete guardrails:

- Caps on traffic, tenants, regions, or features.
- Feature flags to disable the integration.
- SLI/alert thresholds and paging recipients.
- Maximum duration in degraded mode.
- Manual fallbacks with confirmed capacity and staffing.
- Reconciliation and data validation procedures.
- Rollout stop or rollback criteria.
- User or stakeholder notifications.
- Triggers reopening decisions when vendor status shifts.

Guardrails need measurable checks and owners. Phrases like "monitor closely" are too vague.

## 8. Ownership and acceptance authority

Vendors cannot hold accountability for your service. Dependency risks require internal owners even when root causes are completely external.

### 8.1. Roles

| Role | Responsibility |
|---|---|
| Service Owner | Owns service impact, SLIs/SLOs, and treatment plans |
| Dependency/Vendor Owner | Manages vendor relationship, technical specs, support paths, and vendor changes |
| Risk Owner | Tracks risk statements, controls, actions, triggers, and reviews |
| Security/Privacy/Compliance | Evaluates domain risks and applicable obligations |
| Procurement/Legal | Supports contracts, terms, exit clauses, and commercial liability |
| SRE/Operations | Evaluates detection, response, degraded modes, and recovery |
| Risk Authority | Accepts residual risk within defined governance authority |
| ORR Chair/Review Board | Consolidates evidence and issues readiness recommendations per governance |

One individual may hold multiple roles on small services, but separate proposer, accountable owner, and approver roles whenever policy demands independence.

### 8.2. Authority by risk level

Organizations must define who can accept each risk tier. For instance, a Service Owner might accept low operational risk within appetite, whereas high risks involving data, security, or customer obligations might require a CISO, DPO, business executive, or risk committee. This illustrates a governance model rather than a universal delegation rule.

Never infer approval authority from job titles or technical permissions. Follow your organization's active policy and delegation matrix.

### 8.3. Acceptance must be time-bounded

Every acceptance decision requires:

- Start date and expiration/review date.
- Covered services, environments, tenants, and features.
- Approved risk statement and residual rating.
- Acceptance rationale and alternatives considered.
- Mandatory guardrails and conditions.
- Tracking owner and notification recipients.
- Triggers invalidating acceptance or forcing reassessment.

Never grant "accepted indefinitely." Upon expiration, risks must undergo re-evaluation; status never extends automatically simply because no one updated the record.

## 9. Building an operational risk register

A risk register structures tracking from discovery through closure, mitigation, or acceptance—it should not be a static spreadsheet filled out once before launch.

### 9.1. Recommended fields

| Field | Purpose |
|---|---|
| Risk ID | Stable identifier |
| Title | Concise risk name |
| Service/journey | Impacted scope |
| Dependency/vendor | Platform or third party involved |
| Risk statement | Cause-event-impact |
| Inherent rating | Pre-control rating |
| Existing controls | Active controls |
| Evidence | Links, dates, and test outcomes |
| Residual rating | Post-control rating |
| Uncertainty | Information gaps and assumptions |
| Treatment | Avoid, mitigate, transfer/share, or accept |
| Risk owner | Internal accountable tracker |
| Acceptance authority | Authorized approver |
| Guardrails | Conditions and limits |
| Action/deadline | Remaining tasks and due dates |
| Review/expiry | Reassessment or expiration date |
| Reassessment trigger | Events reopening review |
| Status | Open, treating, accepted, expired, closed |

### 9.2. YAML risk register example

~~~yaml
risks:
  - id: VND-OBS-003
    title: "Loss of SaaS paging channel"
    service: "checkout"
    dependency: "external-paging-platform"
    statement:
      cause: "Paging relies on one SaaS platform and a shared identity provider"
      event: "Pages fail to send or acknowledge during an outage"
      impact: "Delayed on-call detection, extending mitigation time"
    inherent:
      likelihood: high
      impact: high
    controls:
      - "Synthetic alert delivery test"
      - "Secondary contact tree"
      - "Offline escalation list"
    evidence:
      last_test: "2026-10-15"
      result: "Secondary contact tree passed"
    residual:
      likelihood: medium
      impact: high
      uncertainty: "Simultaneous SaaS and IdP outage not yet tested"
    treatment: mitigate
    owner: "operations-owner"
    action:
      description: "Drill simultaneous loss of paging SaaS and primary IdP"
      due_date: "2027-01-15"
    review_date: "2027-01-20"
    status: treating
~~~

Sample values illustrate structure only. Never copy dates, ratings, or owner names into real risk registers without verification.

### 9.3. Avoiding data errors in risk registers

- One risk ID should represent one trackable risk scenario.
- Avoid sharing one risk ID across services with differing impacts and owners without a clear parent/child structure.
- Separate action items from risk statements.
- Never mark a risk closed merely because a mitigation ticket was created.
- Never mark accepted without authority sign-off and expiration.
- Retain revision history for ratings and acceptances.
- Link evidence to accessible, versioned sources.
- Periodically verify risk owners remain valid after org changes.

## 10. Managing vendor assurance and evidence

Vendors provide SLA reports, status pages, audit reports, certifications, penetration test summaries, or business continuity statements. Each carries distinct scope and limits.

### 10.1. Evidence types

| Evidence | Supports assessing | Does not prove alone |
|---|---|---|
| SLA/service reports | Reported availability and credit thresholds | Actual RTO or recoverability for your specific tenant |
| Status pages/incident history | Incident states and disclosures | Completeness of all incidents or root causes |
| SOC/assurance reports | Control design/operation within report scope | Every tenant config or service-specific requirement |
| ISO/certifications | Management system within certification scope | Zero outages or universal control effectiveness |
| Penetration test summaries | Point-in-time scoped security findings | Absence of other bugs or operational risks |
| DR test summaries | Vendor tested selected recovery scenarios | Your integration's RTO/RPO or failover readiness |
| Support plans | Channels, hours, and response tiers | Service restoration time |
| Architecture/security questionnaires | Vendor-attested claims | Accuracy without independent verification |

### 10.2. Evaluating evidence scope and currency

Upon receiving evidence, document:

- Issuing body and confirming party.
- Covered services, regions, products, and subprocessors.
- Reporting period and effective dates.
- Tested controls and exceptions.
- Audit opinions or qualifications.
- Out-of-scope service components.
- Changes occurring since the report date.

An outdated assurance report or one excluding your active region cannot serve as sufficient evidence for current dependencies.

### 10.3. Tracking vendor changes

Monitor these triggers:

- Vendor notices of API, schema, endpoint, or authentication changes.
- Region, subprocessor, or data residency changes.
- SLA, support tier, quota, or pricing updates.
- Maintenance schedule or deprecation updates.
- Severe or recurring incidents.
- Expiring certifications or narrowed assurance scope.
- Ownership, financial stability, or product strategy shifts threatening continuity.
- Product retirements or end-of-life notices.

Not every commercial change becomes a technical incident. Assess whether the shift alters dependency assumptions, controls, or exit plans.

## 11. Fallbacks, exit strategies, and reducing dependency

Residual risk drops when the organization can sustain service if a vendor fails or exits the market—provided alternatives are realistic, sized for load, data-compatible, and owned.

### 11.1. Fallback tiers

- **Graceful degradation:** disable or throttle vendor-dependent capabilities.
- **Queue and defer:** safely buffer work for later execution.
- **Cache/stale mode:** serve recent data where business permits while displaying freshness.
- **Alternate provider:** route traffic to another vendor.
- **Manual operation:** execute manually within strict time and capacity bounds.
- **Exit/migration:** move data, configs, and workloads to another solution.

### 11.2. Validating alternatives

For alternate providers, verify:

- Functional and API compatibility.
- Portability of data, tokens, idempotency, and transaction states.
- Quota/capacity sufficient for peak loads.
- Readiness of credentials, DNS, certificates, and routing.
- Absence of shared failure domains with the primary vendor.
- Whether contract, consent, or customer notification updates are needed.
- Whether switchover and failback fit within RTO.
- Whether parallel runs or shadow traffic are safe.

### 11.3. Exit plans

An exit plan should specify:

- Activation triggers, decision-makers, and authority.
- Data export formats, APIs, and export limits.
- Data mapping, reconciliation, and completeness checks.
- Secret, key, certificate, and credential rotations.
- DNS, routing, integration endpoint, and client updates.
- Migration, parallel runs, cutover, and rollback.
- Contractual and policy-compliant data deletion/retention.
- Costs, timelines, staffing, and vendor assistance.
- Post-migration verification that SLIs/SLOs hold.

Never treat "can export CSV" as a complete exit plan. Prove exports preserve completeness and schemas, import cleanly elsewhere, and pass business validation.

### 11.4. Concentration risk

Multiple services often depend on the same cloud provider, identity provider, DNS provider, or SaaS tool. A single outage can disrupt numerous flows at once.

Evaluate:

- Share of critical workloads tied to the same vendor.
- Co-located dependencies sharing regions/accounts/tenants.
- Feasibility of switching providers.
- Migration cost and timeline.
- Vendor support bandwidth when many customers fail simultaneously.

Multi-vendor reduces concentration risk only when paths are genuinely independent and the team can operate both reliably.

## 12. Monitoring residual risk in operations

Risk acceptance does not end monitoring duties. Risk owners must watch triggers, enforce guardrails, and reopen reviews whenever assumptions break.

### 12.1. Signals to monitor

- Vendor availability, latency, error rates, and quotas.
- Actual vendor response and restoration times.
- Counts of fallback, degraded-mode, or manual interventions.
- Failed, duplicated, unknown-outcome, or reconciliation-pending transactions.
- Queue age, backlogs, and data freshness.
- Certificate/credential expirations and auth failures.
- Vendor statuses, incident advisories, and maintenance notices.
- Overdue or stalled support cases.
- DR/failover test outcomes and open remediation actions.

### 12.2. Reassessment triggers

Examples:

- Vendor incidents exceeding defined thresholds.
- Dependency-driven service SLO breaches.
- Reduced quotas or peak usage nearing limits.
- Secondary providers falling short on capacity.
- Vendor changes to regions, subprocessors, or authentication.
- Contract/SLA or support tier changes.
- Expiring assurance evidence or newly disclosed exceptions.
- Overdue mitigation actions.
- Imminent risk acceptance expiration.
- Incidents proving impact or likelihood exceeds original assumptions.

### 12.3. Alerting and escalation

Link risk registers to automated alerts/runbooks wherever measurable. Sustained API latency spikes can fire technical alerts; approaching acceptance expirations can generate reminders for owners and risk authorities. An expiring acceptance should not page on-call, yet it must reach an accountable owner before lapse.

When a trigger fires, the risk owner must:

1. Verify the signal and affected scope.
2. Notify the Service Owner and related owners.
3. Engage approved guardrails or fallbacks.
4. Update risk statements/ratings if assumptions shifted.
5. Escalate if risk breaches appetite or invalidates acceptance.
6. Record evidence and updated decisions.

## 13. Example: accepting risk on a monitoring SaaS

Suppose a service relies on a SaaS platform for metrics, dashboards, and paging. The team lacks control over SaaS infrastructure, and logins rely on a shared external identity provider.

### 13.1. Risk statement

Because metrics, alert routing, and dashboards depend on a single SaaS platform whose login path relies on an external identity provider, an outage at either the SaaS or IdP may blind on-call dashboards and block paging, delaying detection and extending incident mitigation.

### 13.2. Controls in place

- Synthetic heartbeat validating alert delivery paths.
- Secondary routing of critical alerts to an independent paging/contact channel.
- Offline contact trees and runbooks stored in controlled repositories.
- Key metrics mirrored via an independent collection path.
- On-call drills opening incident bridges via fallback channels.

### 13.3. Residual risk remaining

- Not all dashboards and logs have independent replicas.
- Some responders still need the primary IdP to access cloud consoles.
- Backup paging channels support limited alert types and escalation rules.
- Simultaneous outage of the SaaS, IdP, and primary network remains untested.

### 13.4. Sample decision and guardrails

The risk owner proposes time-bounded acceptance provided:

- Critical pages are verified reaching responders over an independent route.
- Offline contact packs remain current and protected.
- Service Owners can verify health via independent synthetic and control-plane signals.
- Emergency access has been tested per policy.
- Acceptance carries explicit authority, expiry, and triggers.

If any condition fails, keep the risk in `treating` status rather than claiming controls are complete. Go-live decisions must follow organizational risk appetite and readiness gates.

## 14. Example: vendor data feed without freshness guarantees

A business decision service consumes a vendor data feed. The vendor can keep returning HTTP 200 even when underlying data goes stale.

### 14.1. Risk statement

Because the team does not control the vendor's data generation and publishing pipeline, feeds may turn stale or drop records without transport errors, leading the service to make decisions on outdated data.

### 14.2. Controls

- Validate timestamps, sequence numbers, and completeness.
- Track freshness SLIs and alert on data age.
- Flag stale data and block automated decisions requiring fresh inputs.
- Serve cached data only for business-approved flows.
- Provide manual review or alternate data sources for critical operations.
- Reconcile whenever the vendor replays data.

### 14.3. Residual risk

Even with freshness alerts active, a vendor could emit bad data carrying fresh timestamps. Completeness and anomaly checks lower risk without proving every payload is accurate. The business owner must specify tolerable data classes, discrepancy thresholds, and automation stop conditions.

## 15. Incorporating residual risk into Operational Readiness Review

ORR must inspect risks by service and journey, not just by vendor list. One vendor may power multiple integrations with distinct criticalities; one risk may span several services. Connect the risk register to SLIs/SLOs, alerting, runbooks, DR, and go-live decisions.

### 15.1. ORR questions

- Which critical dependencies sit outside the team's control?
- Are failure modes documented using cause-event-impact?
- Are inherent and residual risks clearly separated?
- Which controls are implemented versus actually tested?
- Does vendor evidence match exact products, regions, timeframes, and scope?
- Are shared failure domains or concentration risks present?
- Can fallbacks handle peak loads while preserving data consistency?
- Do integration RTOs/RPOs align with service targets?
- Who owns each risk and who holds acceptance authority?
- Do acceptances include rationale, guardrails, expirations, and reassessment triggers?
- How are risks exceeding appetite or unready mandatory controls handled?
- Are exit plans feasible and tested appropriately?

### 15.2. Evidence to review

| Item | Evidence | Readiness question |
|---|---|---|
| Dependency inventory | Vendors, integrations, owners, and criticality | Do we know whom the service relies on and where? |
| Dependency map | Chains, subprocessors, and failure domains | Are there shared failure points or concentration traps? |
| Risk statements | Cause-event-impact, scope, and assumptions | Are risks concrete and tied to user impact? |
| Risk assessments | Likelihood, impact, uncertainty, and rationale | Are ratings justified and policy-consistent? |
| Control evidence | Configs, test results, incident history, runbooks | Do controls work and have they been tested? |
| Vendor assurance | SLAs, assurance reports, DR summaries, support plans | Is evidence properly scoped and current? |
| Residual risk | Risk register, owners, ratings, and limitations | Are uncontrollable gaps described honestly? |
| Acceptance | Approvers, rationale, dates, expirations, and guardrails | Authorized properly and time-bounded? |
| Fallback/exit | Alternate providers, degraded modes, exports, and tests | Can we sustain or leave the dependency realistically? |
| Monitoring | SLIs, vendor signals, alerts, and reassessment triggers | Will we detect broken assumptions or guardrails? |
| Action tracking | Owners, due dates, statuses, and closure evidence | Are open gaps actively managed? |

### 15.3. Readiness checklist

- [ ] Critical dependencies and relevant vendors/subprocessors are inventoried.
- [ ] Every dependency has an internal owner and escalation path.
- [ ] Failure modes and impacts follow cause-event-impact structure.
- [ ] Inherent risk and residual risk are assessed separately.
- [ ] Likelihood, impact, uncertainty, and evidence sources are documented.
- [ ] Existing controls carry owners, scopes, and test results.
- [ ] SLAs are distinguished from RTO/RPO and actual restoration capability.
- [ ] Shared failure domains and concentration risks are evaluated.
- [ ] Fallbacks/degraded modes define capacity, data semantics, and runbooks.
- [ ] Risk registers include risk IDs, owners, actions, statuses, and review dates.
- [ ] Acceptances carry proper authority, rationale, guardrails, and expirations.
- [ ] Reassessment triggers are defined.
- [ ] Exit strategies and data portability are evaluated for critical dependencies.
- [ ] ORR includes evidence for risks exceeding appetite or incomplete controls.
- [ ] Open risks carry explicit governance-compliant go-live decisions.

If risk exceeds appetite, lacks an owner, lacks authorized acceptance, or breaks a mandatory control, ORR must log a blocker and escalate to proper authority. Never let a low aggregate score mask a severe data, security, or safety risk.

## 16. Common mistakes

- **Writing only "vendor dependency":** hides which events and impacts need management. Write cause-event-impact risk statements.
- **Treating SLAs as outage immunity:** SLAs set thresholds and commercial remedies. Fallbacks, alerts, and recovery tests are still essential.
- **Confusing response time with restoration time:** fast support replies do not equate to fast service recovery. Track each target separately.
- **Relying solely on certifications:** certifications have bounded scopes and dates. Inspect relevant products, regions, controls, and exceptions.
- **Calling a dependency redundant because two vendors exist:** both may share cloud, DNS, or identity layers. Inspect failure domains.
- **Counting untested controls as effective:** existing configs do not prove outage behavior. Require test evidence.
- **Lacking internal risk owners:** vendors cannot own your service readiness decisions. Assign internal owners.
- **Indefinite acceptances:** assumptions and vendors evolve while unreviewed approvals go stale. Enforce expirations and triggers.
- **Self-approval beyond authority:** breaks governance controls. Follow delegation/risk authority matrices.
- **Omitting guardrails:** acceptances fail to bound runtime behavior when risks materialize. Attach measurable conditions and actions.
- **Under-provisioned fallbacks:** shifting to secondary providers can trigger cascading outages. Load-test and verify quotas.
- **Ignoring data consistency:** retries or failovers can create duplicates or corrupt state. Design idempotency and reconciliation.
- **Overlooking subprocessors:** indirect dependencies introduce hidden failure domains. Record uncertainty and request vendor assurance.
- **Updating risk registers only before go-live:** vendor postures and controls drift over time. Review periodically and on triggers.
- **Closing risks when mitigation tickets open:** tickets do not prove working controls. Close only upon verified evidence.
- **Lacking exit plans:** services get trapped when pricing, products, or risks shift. Plan data exports, migrations, and cutovers.

Recording residual risk clarifies where service teams lack direct control and enables informed decisions to continue, narrow scope, add controls, or grant time-bounded acceptance. When risk statements tie to user impact, controls carry evidence, owners and authorities are explicit, and guardrails and triggers remain active, vendor risk becomes a manageable part of production operations. ORR can then ground readiness decisions in risk registers, test results, and exit/fallback evidence rather than assuming providers will always perform as hoped.
