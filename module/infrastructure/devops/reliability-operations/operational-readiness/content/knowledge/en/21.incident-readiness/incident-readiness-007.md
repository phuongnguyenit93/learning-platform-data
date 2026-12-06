# Checking Conditions to Mobilize Dependent Teams and Vendors

A production incident may surface in your team's service while its root cause or remediation sits inside a dependency operated by another team or external vendor. For example, an internal API sees timeouts because a shared database is overloaded; logins fail due to an identity provider; checkout breaks because of a payment gateway; or multiple services lose connectivity due to DNS, networking, or a cloud region issue. If a team only has a list of dependency names without knowing who owns them, how to contact them, what support entitlements apply, and what information to send, investigation stalls right as impact grows.

In DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, the ability to mobilize dependent teams and vendors is part of incident readiness. Before putting a service into production, teams must know which dependencies affect business journeys, who owns each layer, when to page internal teams or vendors, what support tiers have been purchased, and how to coordinate when issues fall outside on-call control. An Operational Readiness Review (ORR) must verify these conditions via dependency maps, contact matrices, support entitlements, runbooks, incident evidence, and drill outcomes.

The goal is ensuring on-call responders can engage the right owner early, deliver actionable technical context, and continue coordinating the service while the dependency owner or vendor investigates their layer.

## 1. When to mobilize dependent teams or vendors?

Not every application error warrants paging a dependency owner. Mobilize external or partner groups when evidence or a reasonable hypothesis shows a component outside your team's control may be causing impact, or when remediation requires access/expertise your team lacks.

Common scenarios:

- Multiple services simultaneously experience errors against a shared database, cache, message broker, or API.
- DNS lookups, TLS handshakes, routing, or network connectivity fail across multiple workloads.
- An identity provider fails to issue tokens, authenticates slowly, or changes policies unexpectedly.
- Payment gateways, shipping providers, or SaaS integrations return errors, timeouts, or quota failures.
- Cloud control planes, storage, load balancers, or managed databases show degradation.
- Consumer lag spikes due to broker, partition, or subscription issues.
- Backups, replication, or restores depend on an external system.
- A vendor issues a maintenance notice, security advisory, or incident affecting the service.
- Remediation requires access, configuration changes, or actions restricted to the dependency owner/vendor.

### Escalation indicators

| Indicator | Recommended action |
|---|---|
| Errors appear simultaneously across services sharing a dependency | Mobilize dependency owner and assess blast radius |
| Application health looks fine while dependency calls fail | Page dependency owner with request IDs and timestamps |
| Latency/errors start alongside a vendor change or maintenance | Open vendor case; check status/maintenance notices |
| DNS, certificate, route, or network failures span hosts | Mobilize network/platform owner; vendor if their infrastructure |
| Provider quota/rate limit or account restriction errors | Engage integration owner and vendor support per entitlement |
| IAM, account, database, or cloud changes exceed on-call authority | Engage authorized approvers/executors |
| Severe impact or multiple teams involved | Activate incident commander and parallel workstreams |

Do not wait for absolute proof of root cause before engaging specialists. Open a dependency investigation workstream while the service team continues checking the application. Log hypotheses and current evidence clearly so possibilities are not mistaken for conclusions.

## 2. Distinguishing internal dependencies, shared dependencies, and vendors

Ownership and support mechanisms differ by dependency type. Internal dependencies coordinate via service catalogs and on-call schedules; vendors require support contracts, account references, case IDs, and dedicated escalation workflows.

| Dependency type | Examples | Primary contact typically needed |
|---|---|---|
| Internal, same team | Modules, workers, or databases managed by the same service team | Service owner/on-call |
| Internal, other team | Shared databases, identity platforms, networking, messaging | Dependency owner and specialist on-call |
| Shared platform | Kubernetes, cloud landing zones, observability, secrets platforms | Platform/SRE on-call |
| Managed service provider | Cloud databases, object storage, CDN, DNS | Cloud/platform owner and vendor support |
| External SaaS/API | Identity SaaS, payment gateways, email, fraud providers | Integration owner and vendor support |
| Business partner | Logistics, banks, payment processors, or data providers | Business/domain owner and partner contact |

One dependency may span multiple ownership layers. For example, with a managed database: the service team owns schemas, queries, and connection pools; the platform team owns networking and cloud configuration; the cloud provider owns the managed control plane and contracted infrastructure. During an incident, route questions and evidence to the matching layer.

### Never transfer full incident ownership to the dependency owner

The owning service team remains accountable for user journeys, SLIs/SLOs, workarounds, status updates, and operational decisions within its scope. Dependency owners or vendors investigate their component. Opening a support case does not automatically hand off incident ownership.

## 3. Building a dependency inventory before production

A dependency inventory lists components outside the service's direct ownership boundary that can affect its operation. It must drive routing and decisions, not serve merely as an architecture diagram.

Information to maintain per dependency:

- Canonical name and dependency type.
- Which services/functions consume it.
- Internal accountable owner and on-call group.
- Vendor/provider, product, and account or tenant reference if applicable.
- Relevant environments, regions, and endpoints.
- Criticality to business journeys.
- Failure modes and detection signals.
- Timeout, retry, circuit breaker, quota, and capacity assumptions.
- Data classification or granted privileges.
- Support plan, support hours, and escalation entitlements.
- Primary contact, backup contact, and emergency channel.
- Links to runbooks, dashboards, status pages, and contracts.
- Verified workarounds, failovers, or degraded modes.
- Last verification date and accountable maintainer.

### Identifying critical dependencies

Not every library or API requires vendor escalation paths. Prioritize dependencies with one or more traits:

- Single point required to complete a core business journey.
- No fallback or alternative path exists.
- Capable of losing, corrupting, or exposing data.
- Holds high privileges or sits across a critical trust boundary.
- Shared by many services, creating a wide blast radius.
- Long recovery time or dependent on vendor support.
- Quotas, SLAs, or maintenance windows affecting SLOs.

### Separating runtime and operational dependencies

Runtime dependencies sit directly on request or job paths—such as databases, brokers, DNS, and payment APIs. Operational dependencies support operations—such as identity consoles, CI/CD, secret managers, observability, paging providers, or backup control planes. Operational dependencies may sit off the request path, yet if they fail, teams lose the ability to deploy, observe, or respond to incidents.

## 4. Dependency maps and blast radius

A dependency map shows what a service calls or relies upon, via which protocols, in which direction, and whether fallbacks exist. It helps the IC determine which teams to mobilize and which other services might suffer cascading impact.

~~~mermaid
flowchart LR
    U[Users / Clients] --> G[API Gateway]
    G --> S[Order Service]
    S --> D[(Managed Database)]
    S --> Q[Message Broker]
    Q --> W[Fulfillment Worker]
    S --> I[Identity Provider]
    S --> P[Payment Provider]
    D --> C[Cloud Platform]
    Q --> C
    P --> V[Vendor Support]
    I --> V
    C --> CV[Cloud Provider Support]
~~~

This diagram illustrates relationship types. Real dependency maps must include owners, regions, criticality, timeouts, fallbacks, and support contacts. A diagram showing only boxes and arrows without operational metadata is insufficient for incident routing.

### Blast radius questions

- If this dependency stops completely, which services are affected?
- Is impact limited to one region/tenant/operation or all traffic?
- Do other dependencies share the same provider or failure domain?
- Would failover hit the same control plane or network?
- Can the service stay in read-only or degraded mode?
- Can queues buffer backlogs while the dependency is down?
- When the dependency recovers, will backlogs or retries trigger a load spike?
- Will any data require reconciliation once connectivity returns?

### Shared dependencies

A shared dependency can disrupt multiple services simultaneously. Identify the shared owner, incident coordination mechanism, and how to prevent multiple teams from sending conflicting requests to the same vendor. For broad incidents, designate one internal point of contact to aggregate impact alongside individual service workstreams.

## 5. Defining layered ownership and accountability

Every dependency needs an internal accountable owner even when a vendor operates the product. The internal owner maintains contacts, understands contract terms, knows system limits, and coordinates during incidents.

| Role | Responsibility |
|---|---|
| Service owner | Assess service impact, decide degraded modes, retain incident ownership |
| Dependency owner | Diagnose internal components, supply status and remediation plans |
| Platform/cloud owner | Coordinate platforms, accounts, networking, IAM, and provider relationships |
| Vendor/partner manager | Manage contracts, support entitlements, renewals, and escalation contacts |
| Incident commander | Coordinate parallel workstreams, severity, timeline, and decisions |
| Technical lead | Synthesize technical hypotheses, assign investigations, evaluate evidence |
| Business/domain owner | Assess business impact, workarounds, and disruption acceptance |
| Security/data owner | Assess data, access, privacy, integrity, and related obligations |

RACI can distinguish Responsible, Accountable, Consulted, and Informed roles. Each dependency should have one accountable owner; never list multiple teams as "owner" with nobody maintaining contacts and runbooks.

## 6. Preparing contact matrices for dependencies and vendors

Contact matrices must work off-hours and under incident pressure. A generic support email address may suffice for routine inquiries, not for a SEV-1 outage.

Minimum fields:

- Dependency/provider name and product.
- Internal accountable owner.
- Primary specialist/on-call and backup.
- Vendor support portal and account/contract reference.
- Support tier or entitlement.
- Support hours, timezone, and holiday coverage.
- Mapping from internal severity to vendor severity.
- Emergency phone/hotline or incident bridge procedure.
- Escalation manager, customer success, or technical account contact if included.
- Contractual or support-plan response targets.
- Case opening steps and required data.
- Last verification date and verifier.

### Testing contacts in practice

- Authorized accounts can log into the support portal.
- Test cases can be opened or case-opening permissions verified.
- Hotlines actually ring through and prompt appropriate verification.
- On-call staff know which account/tenant ID to select.
- Support entitlement is active and unexpired.
- Backup contacts can take over seamlessly.
- Vendor recognizes which services/accounts are production-critical if required by contract.

Never store vendor portal passwords or API tokens inside a contact matrix. Link to a secret manager or controlled access procedure instead.

## 7. Understanding support contracts, SLAs, and entitlements

Support contracts govern what level of help the organization can demand. Product SLAs typically cover availability targets or service credits; support response targets govern how fast the vendor responds to a case. These two commitments are distinct.

### Details to verify

- Active product/plan/tier.
- Covered accounts, subscriptions, or tenants.
- 24x7 vs. business-hours coverage.
- Severity definitions and response targets.
- Case opening channels per severity.
- Conditions for using emergency hotlines.
- Named support contacts or technical account managers.
- Rules on region, data residency, and sharing logs.
- Support paths for security incidents and vulnerabilities.
- Escalation paths when vendors miss response targets.
- Maintenance notifications and incident status processes.
- Contract expiration, renewals, and service credit claims.

### Do not confuse response time with resolution time

A vendor may commit to an initial response window without promising full restoration in that same timeframe. Operations teams must plan around realistic capabilities, workarounds, and recovery objectives—never promise customers the vendor will resolve the outage within the response SLA.

### Mapping internal and vendor severities

Vendors may use P1/P2/P3, Critical/High, or Business Impact levels. Maintain an approved mapping so on-call staff do not select the wrong severity when opening cases.

| Internal severity | Typical impact | Vendor level to consider |
|---|---|---|
| SEV-1 | Production core path down or severe data/security impact | Highest/emergency support per entitlement |
| SEV-2 | Important functionality degraded, limited workarounds | High/urgent support |
| SEV-3 | Scoped impact, workaround available | Standard priority per policy |
| SEV-4 | Non-urgent question or minor issue | Normal support queue |

This mapping is illustrative only. Use the exact taxonomy and entitlements stated in each provider's contract.

## 8. Triggers for vendor escalation

Define escalation triggers beforehand rather than leaving on-call staff to guess mid-incident.

Candidate triggers:

- Dependency errors exceed thresholds over a defined window.
- Multiple customers, services, or regions are affected.
- Indicators point to managed service or control-plane failures.
- Internal troubleshooting has ruled out common application causes.
- Vendor backend telemetry or restricted actions are required.
- Data integrity, security, or privacy impact is present.
- Vendor status page confirms a related incident, yet an account-specific case is needed.
- Internal workarounds are unavailable or RTO is at risk.

### Do not wait too long to open a case

For SEV-1 incidents, open a case early in parallel with internal investigation once reasonable evidence exists. Do not wait until every log is collected; append evidence across subsequent updates. For SEV-3/SEV-4 issues without spreading risk, standard support workflows may suffice.

### When to invoke management or executive escalation?

- Vendor misses support response targets.
- Incident exceeds acceptable internal recovery time.
- Decisions are needed from the vendor regarding regions, data recovery, or security containment.
- Multiple customers or services are severely impacted.
- Case bounces between queues or lacks a technical owner.
- Legal, privacy, or customer commitments require executive alignment.

Executive escalation never replaces the technical case. Always keep the case ID and technical workstream active so management decisions rest on facts.

## 9. Preparing an evidence packet for dependency owners/vendors

Information sent to vendors must help them reproduce or trace requests in their systems without leaking secrets or unnecessary data.

An evidence packet should include:

- Incident ID, support case ID, and severity.
- Provider product, account/tenant reference, and region.
- Resource ID, endpoint, or service identifier.
- Start time, detection time, and timezone (prefer UTC).
- Request/correlation IDs, trace IDs, or provider transaction references.
- Error codes, status codes, and redacted messages.
- Latency/error rates, retry counts, timeouts, and throughput.
- Expected behavior vs. observed behavior.
- Affected scope: services, tenants, regions, request types.
- Recent changes: deployments, configs, certificates, policies, or provider updates.
- Probe results across different networks/failure domains.
- Workarounds attempted, outcomes, and risks.
- Specific questions for the vendor to verify.
- Internal contact and next update schedule.

### Evidence quality

- Use UTC timestamps synchronized across systems.
- Record queries/filters and time windows for reproducibility.
- Retain raw evidence internally with proper access controls.
- Share redacted versions only via approved vendor channels.
- Exclude passwords, tokens, private keys, session cookies, and full payloads unless required.
- Clearly separate internal metrics from provider-supplied metrics.
- Distinguish confirmed facts from hypotheses.

An initial packet can be concise and expanded iteratively. Never delay opening a critical case just to polish a lengthy report.

## 10. Process for opening and managing vendor cases

### Before opening a case

1. Confirm provider, product, account, and region.
2. Check status pages and maintenance notices.
3. Determine impact and severity using the approved mapping.
4. Check support entitlements and emergency channels.
5. Assemble a minimum evidence packet.
6. Assign an internal case owner.

### When opening a case

1. Select the right account and support plan.
2. Pick severity matching actual impact—do not inflate severity just for faster handling.
3. Describe expected vs. observed behavior and timestamps.
4. Attach redacted evidence.
5. Log the case ID in the incident record.
6. Request scope confirmation, a technical owner, and next update time.

### While the vendor investigates

- Log each update and who provided it.
- Ask for hypotheses, evidence, and next actions.
- Run requested internal tests only after assessing blast radius.
- Update impact and severity if conditions shift.
- Track response targets and escalation timers.
- Maintain workarounds, SLI monitoring, and stakeholder updates.
- Never apply high-risk changes solely from verbal advice without required internal approvals.

### When the vendor proposes a workaround

Verify:

- Which endpoints, regions, tenants, or data are affected?
- Does it alter durability, consistency, security, or privacy?
- Are there time limits or side effects?
- Can it be safely reverted?
- Who implements and monitors it?
- What conditions allow removing it?

Log the decision and internal approver. A vendor recommendation does not replace organizational change approval.

## 11. Shared responsibility and support boundaries

With managed services or SaaS, the provider operates part of the infrastructure and platform; the customer still owns configurations, identity, data, network paths, client behavior, and integration logic. Understand this boundary prior to incidents.

Example with a managed database:

| Layer | Typical owner | Evidence to inspect |
|---|---|---|
| Queries, schemas, transaction logic | Service/data team | Query plans, locks, application traces |
| Connection pools, retries, timeouts | Service team | Pool metrics, retry patterns, timeouts |
| Subnets, security groups, DNS, routing | Platform/network team | Network flows, routes, policies |
| Customer-configured DB parameters | Platform/database owner | Parameter changes, config revisions |
| Managed hosts/control plane | Cloud provider | Provider telemetry, support cases |
| Backup policy and restore testing | Potentially shared between customer and provider | Backup configs, restore evidence, contract |

Never assume the provider manages backups, encryption keys, or restores just because a database is labeled "managed." Verify contracts and actual configurations.

### Boundaries to document in runbooks

- Which components are operated by the organization?
- Which components are operated by the vendor?
- Who can view logs/metrics at each layer?
- Who can execute failovers, restores, or revocations?
- Which actions require vendor support?
- Which data is permitted to be shared externally?
- If the vendor cannot restore service, what options does the organization have?

## 12. Coordinating multi-dependency incidents

Incidents can hit multiple dependencies simultaneously or cascade from one shared dependency. Structure workstreams to prevent duplicate, conflicting cases.

### Coordination model

- Incident commander holds severity, timeline, and overall decisions.
- Service technical lead owns hypotheses on service behavior.
- Each dependency has a technical liaison/owner.
- An internal vendor case owner tracks support cases and updates the bridge.
- Communications lead synthesizes impact for support and business teams.
- Scribe logs decisions, evidence, and actions.

### When multiple services are affected

Use a shared coordination channel for a shared dependency outage. Each service submits impact summaries in a common format. The shared dependency owner or platform team consolidates updates, avoiding conflicting inquiries to the vendor.

### Distinguishing parent and child incidents

A shared provider outage can be tracked as a parent incident, with individual services holding child incidents or workstreams. Link IDs across records so ownership stays intact. Close child incidents once individual services recover and reconcile; the parent incident may remain open until the provider confirms root cause or follow-ups.

## 13. Workarounds, failovers, and degraded modes

When a dependency fails, teams must know what service level can still run. Options include failing over regions, queueing requests, disabling secondary features, switching to read-only, or failing over to a backup provider.

### Pre-activation checks

- Is the fallback truly independent of the failing dependency?
- Does it share the same account, network, DNS, identity, or control plane?
- Is data between primary and secondary fresh and consistent enough?
- Is there split-brain or duplicate-write risk?
- Does fallback capacity/quota handle the load?
- Can traffic shift over and fail back safely?
- Need we notify customers or business owners?
- Which functional or data limits must be stated explicitly?

### Failover is not always safe

Failover can overload remaining regions, route traffic to stale data, or create write conflicts. Runbooks and decision gates must be tested beforehand. Never fail over to a backup endpoint merely because a vendor suggests it if that endpoint has not been verified in your architecture and internal policy.

### Degraded modes

Degraded mode is an intentional state reducing non-core features to preserve critical paths. Examples:

- Allow reads while pausing writes.
- Accept requests into a durable queue without immediate processing.
- Disable non-critical recommendations or analytics.
- Route payments through an approved backup processor.
- Pause exports/reporting while preserving transaction sources.

Each degraded mode needs defined customer behavior, data storage location, maximum duration, exit criteria, and post-recovery reconciliation steps.

## 14. Monitoring status pages and provider notices

Status pages confirm vendor-acknowledged incidents, yet often miss impact specific to one account, region, or feature. Pair provider status with internal telemetry and support cases.

Check:

- Do the product/component and region match what you use?
- Does the stated start time match internal observations?
- What impact and workarounds does the vendor describe?
- Is status investigating, identified, monitoring, or resolved?
- Are related maintenance or change notices active?
- Were account-specific alerts sent via email/portal?
- Does your support case contain more detail than the public status page?

Never assume internal services have recovered solely because a vendor status page flips to resolved. Verify real requests, SLIs, and service data integrity.

## 15. Security and sharing boundaries with vendors

Incidents involve personal data, customer records, credentials, payloads, or security specifics. External sharing must follow data classification and contractual bounds.

Before sending evidence:

- Confirm allowed sharing under contracts and policy.
- Redact tokens, passwords, private keys, cookies, and authorization headers.
- Strip unnecessary PII or payloads.
- Use approved support portals/channels.
- Restrict access to cases and attachments.
- Log what was shared and when.
- If a data breach is suspected, engage security/privacy owners before sending more data.

Never ask vendors to send secrets or other customers' data for troubleshooting. When vendors need samples, supply anonymized or synthetic data whenever possible.

## 16. When vendors are unresponsive or unable to resolve

Support cases can stall, route in circles, or lack workarounds. Teams need fallback plans independent of vendor timelines.

When response targets are breached:

1. Check case status and last update time.
2. Contact emergency channels per support plan.
3. Request an escalation manager or technical account manager.
4. Document impact and support SLA breach duration.
5. Activate approved workarounds/failovers if needed.
6. Inform business owners and incident leadership of uncertainty.
7. Evaluate operating modes while the vendor remains unresolved.

If a vendor confirms inability to recover within acceptable bounds, the IC and service owner must evaluate degraded modes, failover, queueing, integration rollback, or feature suspension. Business owners authorize business-impact trade-offs within their authority.

### Contractual escalation and vendor management

Post-incident, log actual response times, update quality, access to specialists, and contract adherence. Vendor managers may hold service reviews, require corrective actions, or adjust support tiers. That is management follow-up, never a substitute for immediate technical remediation.

## 17. Closing vendor cases and post-incident review

Do not close a case just because the vendor status page reads resolved or a support engineer declares the issue over. Verify the internal service and retain outcomes.

Closure conditions:

- Dependency responses/health recovered.
- Service SLIs and business journeys stable across an observation window.
- Queues/backlogs cleared or have explicit plans.
- Data consistency and reconciliation completed if required.
- Workarounds removed or converted into approved permanent changes.
- Vendor supplied an incident summary/RCA if entitled.
- Case ID, timeline, and actions saved in the incident record.
- Follow-ups assigned owners and deadlines.

### Dependency post-incident questions

- Which layer held the root cause?
- Did internal monitoring detect it early enough?
- Were dependency maps and contacts accurate?
- Did the support plan cover 24x7 needs?
- Did the evidence packet give the vendor enough to investigate?
- Did workarounds/failovers behave as expected?
- Must timeouts, retries, circuit breakers, or quotas change?
- Is provider redundancy or looser coupling needed?
- Are customer or regulatory communications triggered?

## 18. Rehearsing dependency and vendor mobilization

A paper contact matrix does not prove on-call staff can open cases or reach specialists. Rehearse periodically within safe boundaries.

### Drill scenarios

| Scenario | Test method | Outcome to verify |
|---|---|---|
| Shared database latency | Simulated metrics/alerts or tabletop | Correct DB owner paged, evidence supplied |
| Identity provider outage | Tabletop or sandbox test | Security/identity owner and fallback login path identified |
| Payment provider timeout | Sandbox/synthetic failure | Vendor case, retry policy, and degraded mode work |
| Cloud region degradation | Bounded game day | Platform owner, provider support, and failover decision triggered |
| Vendor portal unavailable | Tabletop/controlled test | Hotline or fallback channel known and usable |
| Support entitlement expired | Contract/record audit | Detected and assigned owner to fix before production |
| Multi-service impact | Incident simulation | Incident commander and shared coordination established |
| Unresponsive vendor | Timed tabletop | Escalation manager and workaround activated |
| Data integrity concern | Tabletop with data owner | Security/data owner engaged and reconciliation planned |
| Shift handoff | Simulated open case handoff | Incoming responder knows case ID, impact, next update, owner |

### Pass criteria

- On-call identifies the right dependency and owner.
- Primary/backup contacts work.
- Support entitlements and emergency channels are verified.
- Cases open under the right severity and account.
- Evidence packets contain zero secrets or unauthorized data.
- Vendor/dependency workstreams have internal owners.
- Incident commander retains coordination and service ownership.
- Workarounds/failovers enforce guardrails and exit criteria.
- Handoffs preserve context and next actions.
- Drill outputs produce actions with owners and deadlines.

When live vendor drills are infeasible, run tabletops and verify support portal access and contractual contacts. Document exercise limitations explicitly.

## 19. Runbook for mobilizing dependency owners

### On signs of dependency failure

1. Identify service, environment, dependency, and start time.
2. Inspect metrics, traces, error codes, and request/correlation IDs.
3. Assess scope: services, regions, tenants, and business journeys.
4. Look up internal owner from the dependency inventory.
5. Page primary specialist; if unresponsive, follow secondary/escalation path.
6. Open a workstream with specific questions and evidence to verify.
7. Log hypotheses, findings, and decisions in the incident record.

### When vendor engagement is needed

1. Confirm product, account, region, and support entitlement.
2. Check status page/maintenance notices.
3. Choose severity using impact and approved mapping.
4. Prepare a redacted evidence packet.
5. Open the case via the proper channel and log the case ID.
6. Request a technical owner, next update time, and escalation contact.
7. Track response targets and escalate if breached.
8. Maintain workarounds, monitoring, and stakeholder updates.

### When the vendor suggests a workaround

1. Evaluate security, data, consistency, and capacity impacts.
2. Define scope, duration, and rollback plan.
3. Obtain internal change approval per policy.
4. Roll out via canary/limited scope when applicable.
5. Monitor SLIs and dependency behavior.
6. Document workaround removal criteria.

### Upon resolution

1. Verify dependency and service stability.
2. Reconcile backlogs/data if applicable.
3. Remove or formalize temporary workarounds.
4. Record vendor case summary and timeline.
5. Assign post-incident actions with owners and deadlines.
6. Update dependency maps, contacts, or support records if changed.

## 20. Example: managed database degradation affecting multiple services

Three production services simultaneously experience rising timeouts against a shared managed database cluster. API latency and error rates climb; consumer lag grows. Each service team sees local failures, yet the shared dependency is likely implicated.

**Coordination:** The Incident Commander opens a shared incident and assigns the platform/database owner as dependency workstream lead. Each service submits an impact summary listing endpoints, timestamps, redacted request IDs, and affected transaction counts.

**Internal investigation:** The database owner checks connection counts, query latency, locks, and parameter changes. The platform team inspects network paths, DNS, and cloud resource events. Service teams review connection pools, retries, and recent deployments.

**Vendor escalation:** Given signs of managed database control-plane or host degradation, the platform owner opens an emergency case under support entitlement. The case supplies account/cluster references, region, UTC timestamps, request IDs, metrics, and internal check results. The incident record tracks the case ID and next update time.

**Mitigation:** Teams lower consumer concurrency to protect the database and apply backpressure on non-core requests. Failover is considered only after verifying replica lag, write consistency, and target region capacity.

**Recovery:** The vendor confirms a platform component recovered. Internal teams inspect query latency, API SLIs, consumer lag, and pending data. Backlogs drain at controlled rates; reconciliation verifies unknown operations.

**Closure:** The Incident Commander steps down severity once SLIs stabilize. The vendor case, internal timeline, evidence, and follow-ups are linked. The platform owner updates runbooks and re-drills failover paths.

This shows that while the vendor operates managed infrastructure, service teams still own retry controls, connection pools, backlogs, and customer impact. Opening a case never replaces managing the end-to-end service.

## 21. Sample dependency record

~~~yaml
dependency:
  name: "managed-orders-database"
  type: "managed-database"
  criticality: "critical"
  services:
    - "order-api"
    - "fulfillment-worker"
  internal:
    accountable_owner: "Database Platform"
    primary_oncall: "[on-call schedule reference]"
    secondary_oncall: "[backup schedule reference]"
    runbook: "[internal runbook reference]"
  provider:
    name: "[provider]"
    product: "[product and plan]"
    account_reference: "[account/tenant ID reference]"
    region: "[region]"
    support_tier: "[support entitlement]"
    emergency_contact: "[restricted contact reference]"
    support_portal: "[approved portal reference]"
  operations:
    failure_signals:
      - "connection timeout"
      - "replication lag"
      - "query latency"
    fallback: "[verified fallback or none]"
    data_classification: "[classification]"
  validation:
    contact_last_verified: "[date]"
    entitlement_last_verified: "[date]"
    exercise_reference: "[exercise ID]"
~~~

## 22. Sample vendor escalation record

~~~yaml
vendor_escalation:
  incident_id: "INC-2026-118"
  case_id: "[provider case ID]"
  provider: "[provider and product]"
  account_reference: "[account/tenant reference]"
  severity:
    internal: "SEV-1"
    provider: "[provider severity]"
    mapping_reference: "[approved mapping]"
  impact:
    services:
      - "order-api"
      - "fulfillment-worker"
    regions:
      - "[affected region]"
    started_at: "[UTC timestamp]"
    summary: "[redacted impact summary]"
  evidence:
    request_ids: "[restricted reference]"
    error_samples: "[redacted report]"
    metrics: "[dashboard snapshot reference]"
    recent_changes: "[change references]"
  coordination:
    internal_case_owner: "[name or role]"
    incident_commander: "[role]"
    vendor_technical_owner: "[vendor contact]"
    next_update_due: "[UTC timestamp]"
  actions:
    workaround: "[approved action]"
    stop_conditions: "[guardrails]"
    status: "open"
~~~

Both templates illustrate structure only. Never place passwords, tokens, private keys, personal data, or sensitive payloads in shared records; use access-controlled references.

## 23. Evidence required in Operational Readiness Review

ORR must confirm teams can identify, mobilize, and coordinate dependency owners and vendors during incidents.

| Topic | Evidence to inspect | Evaluation question |
|---|---|---|
| Dependency inventory | List of dependencies, service consumers, criticality, and owners | Do we know everything the service depends on? |
| Dependency map | Runtime/operational dependency diagram and failure domains | Are blast radius and shared failure points understood? |
| Ownership | Accountable owners, primary/secondary, escalation managers | Who coordinates each dependency? |
| Contact matrix | Hotlines, portals, support contacts, timezones, verification dates | Can on-call reach help off-hours? |
| Support entitlement | Contracts, support tiers, hours, response targets | Are entitlements active and adequate? |
| Severity mapping | Internal/vendor severity matrix | Do cases open at the right impact level? |
| Evidence packet | Templates, request IDs, timestamps, metrics, redaction rules | Can teams provide useful, safe context? |
| Shared responsibility | Customer/provider boundaries and action permissions | Who owns each layer? |
| Workarounds/failovers | Runbooks, capacity, consistency, stop conditions | Are verified options ready if a vendor stays down? |
| Incident coordination | IC, workstreams, case owners, communication plans | Can multiple teams coordinate without losing ownership? |
| Security/privacy | Data sharing policy and restricted support channels | Is shared evidence properly controlled? |
| Vendor escalation | Case workflows, emergency channels, escalation contacts | Can vendors be escalated effectively? |
| Exercises | Tabletop/game day/contact test results | Have contacts, entitlements, and workflows been tested? |
| Closure/follow-up | Vendor summaries, reconciliation, action owners | Are recovery and post-incident improvements verified? |

### Minimum readiness criteria

Before service handover, demonstrate:

- Critical and operational dependencies are inventoried.
- Every dependency has an internal accountable owner.
- Dependency maps show consuming services, regions, and failure domains.
- Primary/secondary contacts and escalation paths are verified.
- Vendor accounts, support tiers, hours, and emergency channels are active.
- Internal severities map to vendor severities.
- Evidence packets and redaction rules exist.
- Shared responsibility boundaries are understood.
- Workarounds/failovers define triggers and have been appropriately tested.
- Incident commander and vendor case owner roles are assigned.
- Procedures exist when vendors are unresponsive or unable to fix.
- Security/privacy owners engage when sharing restricted evidence or data.
- Drills tested contacts, entitlements, routing, and handoffs.
- Vendor cases close based on service validation and follow-ups.

If a critical dependency lacks an owner or off-hours contact, incident readiness is incomplete. Record the gap, assign an owner, and define risk mitigations before production.

## 24. Common mistakes

**Listing only the vendor's name.** Responders lack account IDs, tiers, hotlines, or case workflows. Maintain a contact matrix and verify it periodically.

**Assuming the vendor owns everything in a managed service.** Configs, identity, networking, client retries, and data usually stay customer-owned. Document shared responsibility.

**Waiting for confirmed root cause before opening a case.** In severe incidents, open cases in parallel and supplement evidence iteratively.

**Opening cases without an impact summary.** Vendors struggle to route or reproduce. Include account, region, timestamps, request IDs, and expected/observed behavior.

**Using internal severity without mapping.** Vendors may misclassify urgency. Apply the approved contract mapping.

**Sending secrets or sensitive payloads to vendors.** Creates new data exposure risks. Redact and use approved channels.

**Waiting passively on the vendor while the service degrades.** Internal owners must still manage workarounds, SLIs, backlogs, and customer impact.

**Failing over without checking consistency/capacity.** Risks split-brain, stale reads, or overloading standby regions. Test beforehand and set guardrails.

**No fallback when support portals fail.** Prepare contractual hotlines or backup channels.

**Multiple services opening separate cases for the same incident.** Produces conflicting details. Use one coordination owner for shared dependencies.

**Closing cases based solely on status pages.** Verify service SLIs, data integrity, and backlogs before closing.

**Letting contacts/entitlements go stale.** Contracts, personnel, and accounts change. Assign an owner and verification schedule.

## 25. Review completion checklist

Before ORR signs off on dependency and vendor mobilization readiness, verify:

- Dependency inventory covers critical runtime and operational dependencies.
- Each dependency lists consuming services, criticality, and accountable owner.
- Dependency map highlights shared dependencies and failure domains.
- Primary, secondary, specialist, and escalation manager contacts are valid.
- Vendor accounts, support tiers, hours, and entitlements are active.
- Emergency hotlines/portals and fallback channels are verified.
- Internal/vendor severity mappings are documented.
- Evidence packets cover timestamps, accounts, regions, request IDs, and redaction.
- Shared responsibility and layer-by-layer permissions are defined.
- Workarounds, degraded modes, and failovers include guardrails, capacity, and exit criteria.
- Incident commander and internal vendor case owner are defined.
- Procedures exist for slow or unable-to-recover vendors.
- Security/privacy controls govern all externally shared evidence.
- Contact, case-opening, escalation, handoff, and fallback drills passed.
- Closure requires service validation, reconciliation, and follow-ups.
- All remaining gaps have owners, deadlines, and authorized risk acceptances.

Mobilizing dependency owners and vendors takes more than a phone list. It requires clear responsibility boundaries, knowing when to engage, active support entitlements, safe evidence sharing, and continuous internal ownership throughout the incident. When these conditions are checked before production and rehearsed regularly, teams coordinate faster, cut wait times, and keep service recovery under control.
