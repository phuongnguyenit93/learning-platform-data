# Inventorying Service Providers, Products, and Support Contacts

A production service typically depends on multiple external organizations and products: cloud providers, DNS, CDNs, identity providers, payment gateways, email/SMS, observability SaaS, managed databases, commercial libraries, ticketing platforms, or network connectivity providers. When a dependency degrades, the operations team needs to know exactly which services are affected, which support contract applies, who the internal owner is, which channel to use to contact the provider, and what reference identifiers must be provided to receive support.

If a vendor list is merely a table of company names, it is insufficient during an incident. An operational inventory must link the vendor to specific products/services, the capabilities used by the system, active integrations, criticality levels, shared data, contracts and entitlements, internal owners, support contacts, escalation paths, and fallback procedures when the dependency is unavailable.

In an Operational Readiness Review (ORR), this inventory helps confirm that external dependencies have been identified and assigned accountable owners. The lessons in module `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS` focus on service operability before production: from ownership, SLI/SLO, capacity, alerting, and runbooks to incident response and handover. Vendor inventorying must produce auditable, maintained, and actionable evidence for on-call responders.

## 1. Distinguishing vendor, product, service, and integration

These concepts are related but should not be collapsed into a single name field.

- **Vendor / supplier:** the organization providing products, services, infrastructure, or support.
- **Product:** the specific product or platform purchased, leased, or used by the organization.
- **Service:** the capability provided by the product to the system, such as DNS resolution, object storage, identity federation, or payment authorization.
- **Integration:** how the application connects and exchanges data with that service, such as REST API, webhook, private link, agent, SDK, or message connector.
- **Subprocessor / subcontractor:** a third party used by the vendor to process data or deliver part of the service.
- **Partner:** an organization collaborating to deliver a journey or service, which may not be a standard buyer-seller relationship.

One vendor can provide multiple products; one product can provide multiple services; one service can be integrated in multiple ways across multiple environments. Conversely, one internal service can depend on multiple vendors.

For example, a cloud provider may provide compute, managed database, object storage, key management, and DNS. An inventory that only records "Cloud Provider A" will not show which region the production database runs in, where backups are stored, or which team to contact when key management fails.

### Relationship model

~~~mermaid
flowchart TD
    V[Vendor / Supplier] --> P1[Product: Cloud Platform]
    V --> P2[Product: Support Plan]
    P1 --> S1[Service: Managed Database]
    P1 --> S2[Service: Object Storage]
    P1 --> S3[Service: Key Management]
    S1 --> I1[Integration: Private endpoint]
    S2 --> I2[Integration: SDK / API]
    S3 --> I3[Integration: KMS API]
    I1 --> A[Production Service]
    I2 --> A
    I3 --> A
    V --> C[Contract / Support Entitlement]
    C --> H[Support and Escalation Contacts]
~~~

The inventory should store these relationships using stable IDs so that queries can trace from an internal service to vendors, or from a vendor to all affected services.

## 2. Defining the scope to inventory

Do not inventory only vendors with direct contracts. A dependency can be introduced into the system through another team, marketplace, cloud account, SaaS subscription, library, or subcontractor.

Common discovery sources include:

- Procurement, vendor management, and contract registries.
- Finance/AP, purchase orders, invoices, and renewal calendars.
- Cloud accounts, subscriptions, marketplaces, and billing exports.
- CMDB, service catalog, architecture diagrams, and dependency maps.
- Source repositories, package manifests, lockfiles, SDKs, and license scanners.
- Network egress, DNS, certificates, API gateways, and firewall inventories.
- Secret managers, identity federations, and service account registries.
- CI/CD pipelines, deployment manifests, Terraform/module registries, and runtime agents.
- Data flow maps, privacy assessments, DPAs, and subprocessor lists.
- On-call runbooks, incident records, and historical support tickets.
- Product, engineering, security, legal, procurement, and business owners.

### Classification by relationship

Distinguish between:

1. Direct vendors under contract with the organization.
2. Vendors engaged by another vendor as subprocessors.
3. Open-source projects or maintainers providing dependencies without a support contract.
4. Marketplace publishers or resellers.
5. Partners operating part of a workflow.
6. Providers managed by another business unit on which your service depends.

An open-source library does not necessarily have a "support contact" like a SaaS vendor. The inventory still needs to record the maintainer/project, release source, version, license, security advisory channel, and internal owner.

### Criteria for inclusion in the inventory

Include a dependency in the inventory when it has one or more of the following characteristics:

- Called in production runtime or control plane.
- Can affect availability, integrity, confidentiality, or recovery.
- Processes or stores organizational/user data.
- Holds credentials, network trust, or environment access.
- Has a contract, license, support entitlement, or renewal obligation.
- Requires vendor involvement during investigation or recovery.
- Can cause disruption upon expiration, API changes, or end of support.

Do not omit a "small" dependency just because of low traffic. A DNS, certificate, or identity provider can have a very large blast radius.

## 3. Assigning internal owners for each relationship

Each record needs an owner responsible for maintaining information and coordinating when issues arise. The vendor account may be managed by Procurement, the integration owned by a service team, and the data governed by a Data Owner. Record roles separately rather than assuming one person manages everything.

### Commonly required roles

| Role | Responsibility |
|---|---|
| Business owner | Business purpose, business value, priority, and continue/exit decisions |
| Service owner | Impact on internal service, dependency mapping, and readiness |
| Technical integration owner | API, SDK, configuration, credentials, versions, and connection operations |
| Vendor relationship owner | Commercial relationship, periodic reviews, renewals, and governance escalation |
| Procurement / contract owner | POs, contracts, terms, entitlements, and timelines |
| Security owner | Due diligence, security contacts, incident notifications, and control reviews |
| Privacy / data owner | Shared data, processing purpose, DPA, and subprocessors |
| Finance owner | Billing, cost quotas, invoices, and budgets |
| Primary support contact | Internal point of contact handling vendor cases |
| Backup owner | Alternate person when the primary owner is unavailable |

One individual may hold multiple roles in a small organization, but each responsibility must still be explicitly assigned. For critical dependencies, a backup owner and after-hours coverage are required.

### Owners must be able to execute their responsibilities

Do not list a generic group such as "Engineering" or "IT" without an accountable queue, role, or individual. If the owner is a role/group, document how to locate the person currently holding that role, such as via the service catalog or on-call schedule. Verify that the assigned owner can access the necessary contracts, portals, and documentation.

## 4. Ranking vendor and dependency criticality

Criticality should reflect impact on the service, not merely contract value or vendor size.

Possible classifications:

- **Critical:** loss of the dependency can halt core service operations, cause data loss, or prevent recovery.
- **High:** degradation of the dependency significantly impacts an important function or multiple tenants.
- **Medium:** there is impact, but a workaround or alternative capability exists within an acceptable timeframe.
- **Low:** limited impact; resolution can be deferred without significantly affecting operational objectives.

### Evaluation dimensions

- Which services/features depend on the vendor?
- How many tenants, regions, transactions, or workflows are affected?
- Is the dependency on the critical path or used only for auxiliary tasks?
- Does losing the dependency break authentication, data writes, payments, or recovery?
- Is there a fallback, cache, alternate provider, or manual procedure?
- How long can disruption be tolerated?
- Can data or traffic be shifted to another provider?
- Does the vendor have a single region, single account, or single support channel?
- Are there specific contractual constraints or data regulations?

### Do not rate solely by vendor brand

A large vendor can still offer a product tier with no SLA or after-hours support. A small provider can operate a critical component with production access. Assess by specific product/service instance, region, support plan, and integration.

## 5. Recording services, products, and environments in use

Each record must clearly describe what the organization uses and where. A commercial brand name alone is not enough for an on-call responder to identify the affected dependency.

Recommended fields:

- Vendor ID and legal/trading name.
- Product ID, product name, and edition/tier.
- Service/capability consumed.
- Subscription/account/tenant reference (do not store secrets).
- Environment: production, staging, development, or shared.
- Region, zone, endpoint class, and residency location if applicable.
- Dependent internal services/components.
- Technical integration owner and business owner.
- Start date, review date, and lifecycle status.
- Version/API version/SDK version if operationally significant.
- Support plan, contract ID, and entitlement reference.
- Criticality and dependency classification.

Do not store API keys, passwords, private keys, refresh tokens, or sensitive contract text in an open inventory table. Store reference IDs and links to controlled repositories.

### Distinguishing product tier and support tier

Product edition and support plan can be two separate attributes. For example, a subscription might use an enterprise product while purchasing only standard support; or use a basic product tier with premium support. Record them separately to avoid assuming an expensive license equates to emergency response times.

## 6. Inventorying support contacts and escalation paths

Support contacts must enable operators to open cases and escalate support both during business hours and after hours.

Required information:

- Official support portal URL or case submission channel.
- Support phone/bridge or emergency channel if included in the contract.
- Customer/account/contract reference to provide.
- Support plan and scope of support.
- Operating hours, timezone, and applicable holidays.
- Severity mapping between the organization and the vendor.
- Response targets per contract/plan.
- Escalation rules when response targets are missed.
- Technical account manager or customer success contact if available.
- Security incident contact and privacy notification channel.
- Maintenance/status page and incident subscriptions.
- Procedure for securely providing diagnostic bundles.
- Internal owner receiving and tracking vendor cases.

### Do not store only a name and email

A useful contact record must include role, scope, channel, operating hours, last verified timestamp, and backup contact. Storing only an individual vendor employee's name risks obsolescence if they leave or lack authority to handle incidents.

### Distinguishing contact types

| Contact type | When to use |
|---|---|
| General support | Product questions and routine issues |
| Technical support / escalation engineer | Deep investigation, integration errors, or service degradation |
| Account / relationship manager | Contracts, entitlements, reviews, and governance coordination |
| Emergency support | Severe incidents according to the support plan |
| Security incident contact | Data exposure, credential compromise, vulnerabilities, or breaches |
| Privacy / DPO contact | Requests or events involving personal data |
| Billing / procurement | Invoices, renewals, quotas, and commercial terms |
| Internal backup contact | When the primary owner is unavailable or after hours |

Do not expose personal contact details more broadly than necessary. Use role mailboxes or portals where appropriate and follow contact retention policies.

## 7. Verifying support entitlements and service commitments

Do not rely on sales pitches or marketing pages to determine support rights. Verify active contracts, order forms, support plans, and effective terms.

### Support entitlement

Record:

- Supported products/tenants/accounts.
- Support tier and effective term.
- Permitted severity levels for opening cases.
- Response targets by severity.
- 24x7 coverage versus business-hours-only coverage.
- Supported regions/languages.
- Case opening channels and authentication requirements.
- Case count limits or scope boundaries.
- Escalation conditions.
- Whether entitlement includes security response or incident assistance.

### SLA, SLO, and response targets

Distinguish between:

- **Vendor SLA:** contractual commitment, which may include availability, service credits, or response times.
- **Vendor SLO:** operational objective published or measured internally by the vendor; may not be a contractual obligation.
- **Support response target:** time committed by the vendor to respond to a case, not necessarily time to resolve.
- **Internal SLO:** the service objective the organization provides to its users.
- **RTO/RPO:** recovery time objective and acceptable data loss threshold if applicable.

A vendor responding to a case within one hour does not mean your service will recover within one hour. ORR must account for the remaining time needed by the internal team to triage, execute workarounds, wait on the vendor, and verify recovery.

### Verifying evidence terms

Store the contract ID, order form version, effective date, renewal date, and link to the access-controlled contract document. Record exact relevant clauses or section references rather than copying the entire contract into the inventory. For critical commitments, request Procurement/Legal confirmation if any ambiguity exists.

## 8. Mapping integrations and technical dependencies

The inventory must connect the vendor to how the system actually uses the service. A vendor may be called directly from the backend, through a gateway, agent, SDK, or intermediary service.

### Integration details

- Internal service/component calling the vendor.
- Vendor product/service/endpoint.
- Protocol: HTTPS, gRPC, webhook, SFTP, private link, message broker, or agent.
- API/SDK/agent version.
- Authentication mechanism and credential storage location.
- Network path, DNS, certificates, and egress dependencies.
- Request/response direction and event flow.
- Timeout, retry, rate limit, and circuit breaker policies.
- Quota, concurrency, and throughput limits.
- Data classification and shared data fields.
- Region/residency and encryption requirements.
- Observability signals, correlation IDs, and vendor request references.
- Fallback, degradation mode, and recovery procedures.

### Dependency map

For critical services, represent both direct and indirect relationships. For example:

Order API -> Payment Adapter -> API Gateway -> Payment Provider -> Acquirer

If the Payment Provider depends on another identity service or cloud region, understand that dependency if it affects responses. You do not need to map every piece of the vendor's internal infrastructure; capture enough information to identify failure points and appropriate escalation paths.

### Distinguishing runtime and management dependencies

- **Runtime dependency:** unavailability can affect requests, transactions, or background jobs.
- **Management/control-plane dependency:** affects provisioning, deployment, policies, or resource management, though current workloads may not stop immediately.
- **Operational dependency:** affects paging, monitoring, support, or recovery.
- **Data processing dependency:** stores, transforms, or processes data.
- **Build-time dependency:** package registry, artifact repository, license server, or build service required for releases.

A vendor outside the request path can still be critical when deploying hotfixes or restoring systems.

## 9. Inventorying vendor data and access permissions

Providers may receive, store, process, or access data via APIs, support sessions, diagnostic bundles, remote access, or telemetry. Clearly document what data crosses organizational boundaries.

### Data flows to record

- Data categories and sharing purpose.
- Data controller/processor roles where applicable by contract/law.
- Data classification and whether personal/sensitive data is included.
- Data source and destination.
- Storage/processing region and cross-border transfers if relevant.
- Retention/deletion policy.
- Encryption in transit/at rest.
- Subprocessors and data sharing chains.
- Vendor support access paths.
- Authentication, approval, and audit mechanisms.
- Data return/deletion process upon service termination.

Do not record raw payloads or personal data in the inventory. Use data categories and link to controlled data flows/assessments.

### Vendor access

If the vendor has access to environments or data:

- Identify principals, roles, and resource scopes.
- Use time-bound access and policy-compliant approvals.
- Prefer monitored sessions and short-lived credentials.
- Log audit trails for remote support activities.
- Ensure immediate revocation mechanisms when access is no longer needed.
- Avoid untraceable shared accounts.
- Define emergency procedures and post-access reviews.

Support entitlement does not automatically grant production access. Every remote session must comply with internal access policies.

## 10. Assessing vendor security and reliability

Vendor reliability does not rest solely on certificates or due diligence questionnaires. Identify controls relevant to how your service uses the product.

Aspects to consider:

- Security assurance and certifications matching the service scope.
- Vulnerability disclosure and patch/notification processes.
- Contractual security incident notification window.
- Identity, MFA, privileged access, and support access controls.
- Encryption, key management, and data isolation.
- Logging, audit access, and ability to provide evidence.
- Subprocessor governance and change notifications.
- Backup, disaster recovery, and resilience testing.
- Availability history, maintenance, and incident transparency.
- Data retention, deletion, and exit assistance.
- Business continuity and financial/operational viability for critical vendors.

Record the assessment date, evidence source, scope, and approver. A certification may not cover the specific product tier, region, or subprocessor the organization uses.

### Do not treat security assessment as a one-time event

Reassess when the vendor changes ownership, products, regions, subprocessors, data processing, support tiers, or experiences a significant security incident. Critical vendors require review on an organizationally defined cadence and upon triggers.

## 11. Identifying maintenance, status pages, and change notifications

Vendor maintenance or API changes can cause impact even without a service incident. Operators must know where to monitor and how to assess impact.

Record:

- Official status page and component subscriptions.
- Maintenance calendar or notification channels.
- Contractual maintenance notice period.
- API deprecation and end-of-life notice channels.
- Security advisory feeds.
- Certificate/endpoint change notices.
- Quota/rate limit change notices.
- Planned region migrations or data residency changes.
- Internal owner receiving notices and assessing impact.
- How integrations, runbooks, and change calendars are updated.

Do not subscribe to status pages using only personal accounts. Use organization-owned distribution lists or monitoring integrations to avoid losing notifications when employees leave.

## 12. Inventorying quotas, capacity, and usage limits

An integration may work well under low load but fail when exceeding quotas or concurrency limits. The inventory should point to key capacity details.

Record:

- Request/transaction quotas over time windows.
- Rate limits and burst limits.
- Concurrent connection/session limits.
- Storage, bandwidth, or message size limits.
- API pagination and batch sizes.
- Timeouts, maximum payloads, and retention.
- Region/zone capacity constraints.
- Cost thresholds and billing alerts.
- Quota increase request procedures.
- Contacts for emergency quota handling.

Do not store outdated capacity numbers without a verification date. Record the source and timestamp, especially when vendors vary quotas by plan or region.

### Capacity headroom

Compare forecasted demand against confirmed quotas and limits. Account for peaks, retry amplification, batch/replay workloads, and incident recovery traffic. When a dependency outage resolves, backlog draining can generate bursts larger than normal traffic.

## 13. Defining fallback and continuity options

For critical dependencies, establish how the system will operate if the vendor is unavailable or cannot support in time.

Options may include:

- Graceful degradation: disable secondary features while keeping core flows running.
- Queue/buffer: store work for later processing, with limits and expiry.
- Cache or read-only mode: serve existing data during temporary provider failures.
- Alternate provider: route traffic or data to another vendor.
- Manual operation: controlled manual procedures for short durations.
- Fail closed / fail open: decide based on the risk profile of the function.
- Recovery/restore: restore from backups or exports.
- Feature flag/circuit breaker: limit calls when a dependency degrades.

The inventory must link to runbooks and document fallback activation conditions, owners, limits, and failback procedures. Do not record "has backup provider" unless failover has been tested or data/configuration compatibility verified.

### Single-vendor concentration

If multiple critical services depend on the same provider, an outage can impact multiple flows simultaneously. Record concentration risk at the organizational level, not just per service. Evaluate fallback independence: a backup provider may still share DNS, identity, or cloud regions with the primary.

## 14. Opening cases and coordinating with vendors

Vendor support runbooks must guide operators from issue identification until the vendor case is linked to the internal incident.

Before opening a case, prepare:

- Vendor/product/service and account reference.
- Contract/support entitlement and severity mapping.
- Internal incident ID and business impact statement.
- Timestamp, timezone, region, and affected components.
- Error codes, vendor request/reference IDs, and safe correlation IDs.
- Steps already attempted and results.
- Redacted evidence links.
- Specific questions or actions requested from the vendor.
- Internal contact and next update time.

### Opening and tracking a case

1. Identify the support channel matching the severity and entitlement.
2. Open the case using an organization-owned account.
3. Record the vendor case ID in the incident record.
4. Confirm vendor acknowledgement and accepted severity.
5. Record the response target and escalation milestones.
6. Request a technical owner/vendor engineer when needed.
7. Track updates and make internal decisions; do not wait for the vendor if safe internal mitigations exist.
8. If the vendor misses the response target, use the escalation path.
9. Record outcomes, vendor-provided root cause, and information limitations.
10. Cross-check service metrics and business outcomes before closing.

A vendor may report "service operational" while a specific integration still fails due to credentials, quotas, DNS, or configuration. Cross-verify evidence from both sides.

## 15. Managing vendor changes and lifecycle

Vendors and products follow a lifecycle: evaluation, onboarding, production use, renewal, upgrade, migration, and exit. The inventory must reflect the current state.

Events requiring updates:

- Product or API version changes.
- Support plan/entitlement upgrades or downgrades.
- Contract renewals, expirations, or term amendments.
- Vendor ownership or subprocessor changes.
- Region, endpoint, certificate, or network path changes.
- Credential/access method changes.
- Service deprecation or end-of-life.
- Vendor incidents affecting integrations.
- Internal service migrations to another provider or decommissioning.

### Renewals and expirations

Set reminders ahead of renewal, certificate, license, domain, support plan, and commitment milestones. Losing entitlement can prevent opening high-severity cases or continuing legal product usage. Record renewal decision-makers and budget reviewers.

### Exit and decommission

When retiring a vendor:

- Identify remaining dependent services/consumers.
- Migrate or export data according to plan.
- Revoke service accounts, API keys, certificates, and remote access.
- Remove obsolete webhooks, DNS entries, firewall rules, and integration configs.
- Confirm data return/deletion per contract.
- Check billing, licenses, and auto-renewals.
- Update architecture/dependency maps and runbooks.
- Archive decommission evidence and owner sign-off.

Do not mark a vendor inactive solely because invoices stopped; unremoved credentials or runtime calls may still exist.

## 16. Designing the vendor inventory structure

The inventory can live in a CMDB, service catalog, vendor management platform, or version-controlled repository. The tool matters less than completeness, ownership, queryability, and update processes.

### Entities to separate

- `vendor`: legal entity/provider and commercial relationship.
- `product`: product, edition, and subscription.
- `service`: specific capability consumed.
- `integration`: how an internal component connects to the service.
- `contract`: contract, entitlement, and effective dates.
- `contact`: role/contact channels and verification timestamps.
- `dependency`: relationship between internal and external services.
- `data_flow`: data categories and sharing purpose.
- `risk`: criticality, concentration, and continuity concerns.
- `evidence`: documents, links, check dates, and approvers.

Separating entities allows one vendor to support multiple integrations without duplicating contract/contact details across every record. However, for small systems, a consolidated record can work provided IDs and relationships remain clear.

### Example YAML record

~~~yaml
vendor:
  id: VND-PAY-001
  name: Example Payment Provider
  legal_entity_ref: "contract-store://contracts/payments/master-agreement"
  relationship_owner: payments-vendor-owner
  status: active

product:
  id: PRD-PAY-API
  name: Payment API
  edition: enterprise
  subscription_ref: "vendor-portal://accounts/payment-prod"

service:
  id: EXT-PAY-AUTH
  capability: payment-authorization
  criticality: critical
  environments:
    - production
    - staging
  regions:
    - region-a

integration:
  id: INT-ORDER-PAYMENT
  internal_service: order-service
  technical_owner: payments-platform
  protocol: HTTPS REST
  api_version: v3
  authentication: workload-identity
  credential_ref: "secret-manager://payments/provider-prod"
  timeout_seconds: 3
  retry_policy_ref: "runbook://payment-retry-policy"

support:
  plan: premium-24x7
  portal_ref: "vendor-portal://support"
  emergency_channel_ref: "contact-registry://payment-emergency"
  internal_case_owner: payments-oncall
  entitlement_ref: "contract://support-entitlement-2026"
  last_verified: "2026-11-20"

data:
  categories:
    - payment-reference
    - transaction-status
  sensitive_data: true
  data_flow_ref: "data-catalog://payment-provider-flow"

continuity:
  fallback_mode: "queue-and-reconcile"
  runbook_ref: "runbook://payment-provider-outage"
  last_exercise: "2026-10-15"

review:
  owner: payments-service-owner
  last_reviewed: "2026-11-20"
  next_review_due: "2027-02-20"
~~~

This is an illustrative example. Do not place real credentials, secrets, personal data, or portal URLs containing tokens in the record. References must point to controlled stores with appropriate permissions.

## 17. Verifying inventory accuracy and currency

An inventory is only useful if the data is accurate and up to date. Both records and actual contact paths must be verified.

### Verification workflow

1. Identify internal owners and request confirmation of active vendors/products/services.
2. Reconcile subscriptions/accounts against portals or contract sources.
3. Verify services/environments/regions and actual integrations.
4. Verify support tiers, entitlements, and response targets from active contracts.
5. Test opening the support portal or verify access using organizational accounts.
6. Verify contact roles and escalation channels via the vendor portal or account owner.
7. Check status pages, maintenance subscriptions, and security advisory channels.
8. Reconcile data flows, subprocessors, and access models with security/privacy owners.
9. Confirm runbooks, fallbacks, and dependency maps remain accurate.
10. Record the date, source, verifier, and any discovered changes.

Do not open fake emergency cases solely to test contacts. Verify entitlements via portals, account teams, or non-disruptive test cases per vendor procedures. If emergency channels cannot be tested directly, document the limitation and obtain alternative evidence.

### Data status

Possible statuses:

- `verified`: confirmed against a trusted source within the review cadence.
- `needs-review`: due for review or triggered for reconfirmation.
- `unverified`: lacking sufficient evidence.
- `stale`: overdue or no longer matching reality.
- `retired`: relationship ended and decommissioning confirmed.

Never treat `verified` as permanent. Contacts, support plans, and endpoints can change.

## 18. Protecting vendor information and inventory data

The inventory may contain sensitive details on topology, contracts, support entitlements, account IDs, security contacts, and data processing. Not everyone needs access to every field.

Appropriate controls:

- Role-based access control (RBAC) across procurement, service owners, support, security, and finance.
- Separating widely shareable metadata from restricted contract and security evidence.
- Never storing secrets or credentials in the inventory.
- Linking to protected document repositories instead of copying files.
- Auditing changes to owners, support contacts, entitlements, and criticality.
- Restricting exports and sharing of vendor contacts/data flows by purpose.
- Maintaining backups and version history to recover from erroneous edits.
- Applying retention/deletion policies to contact and contract references.
- Reviewing access rights when personnel change roles or leave the organization.

Do not place security investigation details, customer payloads, or undisclosed vulnerability details in the general vendor list. Use restricted incident records per policy.

## 19. Inventory quality metrics and alerts

Measure inventory completeness and currency. Metrics should help identify gaps rather than encourage superficial data entry.

Reference metrics:

- Percentage of critical vendors/services with an assigned internal owner.
- Percentage of production dependencies with a technical owner and backup.
- Percentage of critical vendors with verified support entitlements.
- Percentage of records with emergency contacts and escalation paths.
- Percentage of contacts verified within cadence.
- Number of contracts/support plans nearing expiration.
- Number of integrations using APIs/SDKs approaching end-of-life.
- Number of critical dependencies lacking a fallback or recovery runbook.
- Percentage of data flows with current security/privacy reviews.
- Number of stale/unverified records by criticality.
- Number of vendor cases lacking an internal owner or incident link.
- Percentage of corrective actions from vendor reviews closed on time.

### Trigger-based alerts

Configure reminders/alerts when:

- Contracts or support entitlements approach expiration.
- Emergency contacts cannot be verified.
- Vendors announce maintenance or incidents on consumed components.
- APIs/SDKs approach deprecation.
- Subprocessors or data residency change.
- Integration certificates, domains, or credentials approach expiration.
- Quotas approach limits or costs exceed thresholds.
- Vendors fail to respond within escalation targets.
- Critical records become overdue for review.

Alerts must route to the appropriate owner and create tasks with deadlines. Do not page on-call for every renewal reminder; base severity on operational impact and remaining lead time.

## 20. Example: inventorying a payment provider for Order Service

Order Service uses a payment provider to authorize transactions, receive webhooks, and query status upon timeout. Current records contain only the vendor name and an email address of a former engineer who implemented the integration. When the payment API slows down, on-call does not know which account has premium support, cannot locate the emergency portal, and does not know which region sends webhooks.

### Identified gaps

- Missing product edition and subscription reference.
- Unverified support plan; the listed contact email is inactive.
- No internal vendor case owner.
- Webhook integration unlinked from data flow and secret references.
- Runbook lacks the required vendor request IDs.
- No reconciliation rule for indeterminate timeout outcomes.
- Fallback queue never exercised alongside payment reconciliation.

### How to complete the inventory

1. Payments Service Owner confirms the product/service and production account.
2. Procurement checks the contract, support entitlement, and renewal date.
3. Technical owner records API version, webhook endpoint, region, auth method, and credential reference.
4. Security/Privacy confirms data categories, encryption, access, and retention.
5. Vendor relationship owner verifies the support portal, emergency channel, and escalation targets.
6. On-call owner links the runbook, vendor case template, and reconciliation procedure.
7. Team checks status page subscriptions and API deprecation notices.
8. Team rehearses a timeout case, opens a vendor case via the organizational account, and verifies required details.
9. Record evidence, verification date, and owner for the next review.

### Expected outcome

When an incident occurs, operators can trace from Order Service to the Payment API, production account, support entitlement, vendor case channel, internal owner, and runbook. On-call knows which reference IDs can be shared, what data must be redacted, how to keep transactions in a safe state, and how to reconcile once the provider recovers.

## 21. Common mistakes in managing vendor inventories

- **Recording only the company name:** fails to identify the specific product, service, account, and integration in use.
- **One generic owner per vendor:** nobody takes technical accountability for individual integrations.
- **Storing only personal emails:** contacts may leave or lack incident support authority.
- **Not checking the support tier:** assuming 24x7 support when entitlement only covers business hours.
- **Confusing response time with resolution time:** a response commitment is not a recovery commitment.
- **Omitting region/account:** makes identifying the right service instance difficult when opening a case.
- **Ignoring subprocessors:** blind spots in the data processing chain.
- **Not mapping data flows:** unknown what data is shared or where it is stored.
- **Storing credentials in the inventory:** turns a reference document into an insecure secret store.
- **Omitting API/SDK versions:** missing deprecations and breaking changes.
- **Not checking quotas:** integrations risk throttling under load increases.
- **Lacking fallbacks:** vendor outages directly halt the critical path.
- **Assuming the status page is sufficient:** general status may not reflect specific accounts or regions.
- **Not verifying emergency contacts:** information exists only on paper.
- **Not updating after renewals/migrations:** stale records distort operational decisions.
- **Not decommissioning old permissions:** retired integrations leave lingering credentials and network access.
- **Not documenting evidence limitations:** ORR assumes a dependency is verified when it has not been tested.

## 22. Evidence required in Operational Readiness Review

ORR must confirm that external dependencies are identified, owned, and have contact/response procedures aligned with their criticality.

| Evidence group | What to review | Review question |
|---|---|---|
| Vendor inventory | Vendor, product, service, account, environment, region, and status | Do we know exactly which external services are in use? |
| Ownership | Business owner, service owner, technical owner, and backup | Who is accountable when a dependency has an issue? |
| Dependency map | Internal service, integration, endpoint, and critical path | Can blast radius be determined? |
| Support entitlement | Contract ID, support tier, severity, response targets, and expiry | Can cases be opened at the right support level when needed? |
| Contact/escalation | Portal, emergency channel, security contact, operating hours, and backup | Can on-call reach the right contact after hours? |
| Data/access | Data flow, classification, subprocessors, remote access, and audit | What data does the vendor receive or access, and how? |
| Security assurance | Assessments, notification terms, vulnerability, and continuity evidence | Have key controls been reviewed? |
| Capacity/limits | Quotas, rate limits, concurrency, cost, and escalation | Does the dependency have sufficient headroom for load and recovery? |
| Resilience | Fallbacks, degraded modes, alternate providers, and runbooks | Is there a plan when the vendor is unavailable? |
| Lifecycle | Renewals, maintenance, API deprecations, EOL, and exit | Are there triggers and owners to handle changes? |
| Verification | Contact tests, portal access, evidence sources, and last verified date | Is the information current and tested? |
| Open risks | Gaps, actions, owners, due dates, and risk acceptance | Are residual risks assigned to an accountable owner? |

Evidence may include the vendor register, dependency diagrams, contract/support entitlement references, contact verification records, data flow assessments, security reviews, quota evidence, runbooks, fallback tests, and action registers. Commercial or security documents must be linked via access-controlled repositories; do not place secrets or customer data in the ORR pack.

### Pre-go-live review questions

- Are all critical-path vendors/products/services included in the inventory?
- Are vendors, products, services, integrations, and subprocessors clearly distinguished?
- Does each dependency have an appropriate business owner, technical owner, and backup?
- Are active accounts, environments, regions, and API/SDK versions known?
- Is criticality based on actual impact and fallback capability?
- Are support entitlements, operating hours, and severity response targets verified from current sources?
- Do primary/backup contacts, emergency channels, and escalation paths work?
- Can on-call open vendor cases using an organization-owned account?
- Have data flows, data classification, residency, and vendor access been reviewed?
- Do quotas, rate limits, capacity, and cost limits have adequate headroom?
- Are status pages, maintenance notices, and deprecation notices tracked by team owners?
- Do fallbacks, reconciliation, and exit/decommission procedures have runbooks and evidence?
- Does the inventory include verification dates, sources, statuses, and review schedules?
- Do Critical/High gaps have owners, deadlines, and valid risk acceptance decisions?

## 23. Pre-go-live vendor inventory checklist

1. Have direct vendors, subprocessors, marketplaces, SaaS, libraries, and indirect dependencies been identified?
2. Does each record clearly identify the vendor, product, service, integration, and account reference?
3. Are dependent internal services, environments, regions, and critical paths identified?
4. Are business owner, service owner, technical owner, vendor relationship owner, and backup assigned?
5. Does criticality consider impact, workarounds, concentration, and recovery dependencies?
6. Are contracts, support tiers, entitlements, severity mappings, and renewal dates verified?
7. Are support portals, emergency channels, primary/backup contacts, and security contacts current?
8. Are operating hours, timezones, response targets, and escalation paths clear?
9. Are API/SDK/agent versions, protocols, auth, network paths, and credential references documented?
10. Have data flows, data categories, residency, subprocessors, retention, and vendor access been reviewed?
11. Do security assurance, incident notification, and continuity evidence have sources and assessment dates?
12. Have quotas, rate limits, concurrency, storage, costs, and headroom been checked?
13. Do status pages, maintenance, security advisories, and deprecation notices have assigned owners tracking them?
14. Are fallbacks, degraded modes, alternate providers, reconciliation, and runbooks defined?
15. Have contacts/entitlements/portals been verified by responsible owners?
16. Does the inventory have versioning, auditing, access control, and a review schedule?
17. Are credentials and sensitive documents kept in dedicated vaults rather than open inventories?
18. Does exit/decommissioning include procedures to revoke access, credentials, data, and billing?
19. Do remaining gaps have owners, deadlines, acceptance criteria, and risk approvers?

Inventorying service providers, products, and support contacts enables the organization to understand external dependencies and its ability to obtain assistance during production incidents. When each dependency has an owner, integration map, entitlement, verified contacts, data/access boundaries, capacity limits, and continuity options, ORR has the evidence needed to evaluate whether the service can be operated and supported safely after go-live.
