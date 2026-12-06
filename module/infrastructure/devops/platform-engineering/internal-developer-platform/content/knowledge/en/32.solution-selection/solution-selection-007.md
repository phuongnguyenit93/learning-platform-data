# Checking Integration, Upgrade, Support, and Vendor Dependency Costs

Selecting a solution for an Internal Developer Platform (IDP) should not be based solely on license or subscription price. A platform with a low purchase price can still become expensive if it requires heavy custom connectors, difficult upgrades, inadequate incident support, or deep reliance on proprietary APIs and formats. Conversely, a service with higher recurring fees may reduce operational time, shorten time-to-capability, and shift part of the infrastructure responsibility to the vendor.

Solution evaluation must calculate Total Cost of Ownership (TCO) across the entire lifecycle, including initial implementation, integration, operations, upgrades, support, security, training, scaling, and exiting the solution. At the same time, assess vendor dependency risks, data portability, workflow mobility, and control when the contract ends.

In an IDP, typical integrations include the service catalog, source control, CI/CD, cloud providers, Kubernetes, identity providers, secrets, observability, incident management, cost management, and policy engines. Every connection carries its own development and maintenance costs. Therefore, examine both individual adapter costs and the operational cost of the entire integration chain.

## 1. Solution evaluation scope

Before comparing costs, clarify the scope at which the solution is being evaluated:

- Complete IDP or developer portal.
- Service catalog and ownership registry.
- Workflow orchestration and self-service API.
- Template/GitOps/CI/CD integration.
- Policy-as-code and governance.
- Secrets, identity, and certificate integration.
- Observability and developer experience analytics.
- A single capability such as database provisioning or service creation.

Do not compare two products as if they offer identical scope when one includes a workflow engine, policy, and support while the other provides only a portal. Build a capability map marking native features, features requiring add-ons, and parts the organization must build itself.

### 1.1. Defining usage context

Explicitly record:

- Number of teams, services, developers, and environments.
- Expected number of workflows and requests.
- Cloud, Kubernetes, and source control currently in use.
- Systems to be integrated over 12–36 months.
- Availability, latency, RTO/RPO, and data residency requirements.
- Number of regions, tenants, and trust domains.
- Audit, security, and compliance requirements.
- Desired autonomy level for the platform team and service teams.

A solution may suit 20 services yet fail when managing 2,000 services, multiple regions, and multiple policy domains. Forecasting scale prevents choosing based on small trial pricing.

### 1.2. Classifying capabilities

For each capability, mark one of these states:

| State | Meaning |
|---|---|
| Native | Built into the product and vendor-supported |
| Configurable | Requires configuration without custom code |
| Extension | Uses plugins, SDKs, or extensions with clear contracts |
| Custom integration | Organization must write and maintain itself |
| External dependency | Depends on another product or service |
| Not supported | Cannot satisfy the requirement |

This classification is a key input to TCO. A feature advertised as supported that actually requires a custom adapter can create major long-term costs.

## 2. Lifecycle Total Cost of Ownership

TCO should include direct costs, internal labor costs, and estimable risk costs.

A simple model:

\[
TCO_T = C_{initial} + \sum_{y=1}^{T}(C_{license,y}+C_{infra,y}+C_{integration,y}+C_{upgrade,y}+C_{support,y}+C_{operation,y}+C_{exit\_reserve,y})
\]

Where:

- \(C_{initial}\): discovery, procurement, implementation, migration, and initial integration.
- \(C_{license}\): licenses, subscriptions, seats, usage, or feature add-ons.
- \(C_{infra}\): compute, databases, storage, network, backups, and telemetry.
- \(C_{integration}\): maintaining connectors, adapters, mappings, and API contracts.
- \(C_{upgrade}\): preparing, testing, and deploying new versions.
- \(C_{support}\): premium support, managed services, or support contracts.
- \(C_{operation}\): platform staffing, on-call, security, training, and incident handling.
- \(C_{exit\_reserve}\): expected costs for exporting, migrating, or replacing the solution.

This is a composite model. Avoid double-counting labor if person-days are already included in another line item. Clearly distinguish cash outlays, opportunity costs, and risk estimates.

### 2.1. One-time vs recurring costs

| Cost | One-time | Recurring |
|---|---:|---:|
| Discovery and solution design | Yes | Upon major expansion |
| Procurement and legal review | Yes | Renewals/renegotiations |
| Initial integration | Yes | Connector maintenance |
| Data migration | Yes | Sync and reconciliation |
| Initial training | Yes | Onboarding new hires |
| License/subscription | Possibly | Yes |
| Infrastructure | Initial setup | Yes |
| Upgrade testing | Possibly | Per release |
| Support contract | Setup | Yes |
| Security assessment | Initial | Periodic/on change |
| Exit/migration | Upon leaving solution | Reserved or incurred |

### 2.2. Calculating labor costs

Labor costs are frequently overlooked because they are spread across multiple teams. Calculate from actual or estimated effort:

\[
C_{labor} = \sum_i(PersonDays_i \times FullyLoadedCostPerDay_i)
\]

Fully loaded cost can include salary, benefits, management overhead, and institutional overhead per the organization's financial methodology. If sharing staff unit rates is not permitted, compare person-days and capacity consumed instead of converting to currency.

### 2.3. Opportunity cost

A connector requiring 30 person-days to build can delay a Golden Path or security improvement. This cost does not always appear on invoices, yet directly affects the roadmap.

Record separately:

- Platform engineer time.
- Service owner participation time.
- Security, legal, and procurement review time.
- Time spent waiting on vendor support.
- Cost of diverting effort from other roadmap items.

### 2.4. Time horizons

Model at least three horizons:

- 12 months: suitable for pilots and implementation costs.
- 36 months: suitable for typical investment decisions.
- 60 months: useful when solutions have high migration costs or long lifecycles.

If contract terms, support lifecycles, or amortization periods differ, normalize the comparison horizon.

## 3. Integration costs

Integration is often the biggest differentiator among IDP solutions. Even a platform with many pre-built connectors requires evaluating their quality, depth, and maintainability.

### 3.1. Discovery and mapping costs

Before connecting APIs, understand:

- Source and target systems.
- Entity mapping: teams, services, repositories, environments, resources.
- Source of truth for each field.
- Identity and authorization mappings.
- Event semantics and consistency.
- Error models, quotas, and retry behavior.
- Data classification and retention.

Faulty mapping can create duplicate services, wrong ownership, or misassigned permissions. Data verification often costs more than writing the HTTP client.

### 3.2. Connector costs

For each connector, estimate:

- Installation and configuration.
- Authentication, token rotation, and workload identity.
- API client, SDK, or plugin development.
- Schema mapping and version compatibility.
- Pagination, rate limiting, and retries.
- Webhook/event handling and deduplication.
- Reconciliation and drift detection.
- Observability, alerting, and audit.
- Contract tests, sandboxes, and test data.
- Documentation and support runbooks.

### 3.3. Integration work by system

| System | Typical tasks required |
|---|---|
| Source control | Repository discovery, team mapping, webhooks, permissions, and branch protection |
| CI/CD | Pipeline trigger/status, artifact references, approvals, and deployment events |
| Cloud provider | Account/project mapping, IAM, quotas, resource inventory, and lifecycle |
| Kubernetes | Cluster registration, namespaces, workload ownership, GitOps, and RBAC |
| Identity provider | SSO, group sync, role mapping, service identity, and token lifecycle |
| Secrets manager | Secret references, policies, rotation, certificates, and audit |
| Observability | Service labels, dashboards, alerts, traces, and retention |
| Incident management | On-call, service ownership, incident links, and escalation |
| Cost management | Resource tags, allocation, budgets, and billing exports |
| Policy engine | Policy bundles, evaluation APIs, decision logs, and exception workflows |

### 3.4. Connector maintenance costs

A connector's work does not end when it runs the first time. It must be updated when:

- Providers change APIs or SDKs.
- OAuth scopes or IAM permissions change.
- Webhook payloads change.
- Quotas or rate limits change.
- Providers add regions or resource types.
- Identity groups or org structures change.
- The platform upgrades its runtime or plugin APIs.

Measure annual change frequency, average effort per change, and time to detect failures. A small connector that breaks frequently can cost more than a larger, stable connector.

### 3.5. Shared integration layer

If multiple capabilities connect to the same provider, an integration layer or canonical model can reduce duplication. However, an abstraction layer also carries development cost and can obscure provider-specific features.

Evaluate:

- How many consumers use the connector?
- Does the schema cover real use cases?
- Can it be extended without forking core?
- Are provider-specific capabilities preserved?
- Who owns and supports the integration layer?

## 4. Evaluating integration quality

Do not merely ask "does a connector exist?". Verify suitability for real workloads.

### 4.1. Functional coverage

Verify whether the connector supports:

- Read/list/create/update/delete as required.
- Async operations and status polling.
- Idempotency.
- Webhooks or events.
- Pagination and filtering.
- Quotas and rate limits.
- Resource tagging/ownership.
- Audit and detailed errors.
- API version selection.

### 4.2. Operational behavior

Test scenarios:

- Provider timeout after commit.
- 429 with `Retry-After`.
- Sustained 5xx responses.
- Expired tokens.
- Revoked permissions.
- Duplicate or out-of-order events.
- Expired pagination cursors.
- Provider outages or unavailable regions.

### 4.3. Integration ownership

Contracts must clarify who is accountable when a connector breaks:

- Vendor fixes native connectors.
- Platform team fixes internal adapters.
- Upstream provider changes APIs.
- Security team changes policies or credentials.
- Service owner fixes metadata or permissions.

Without clear ownership, incidents bounce between teams and lengthen recovery times.

## 5. Upgrade and compatibility costs

Upgrade costs include work by both the vendor and the organization. Do not count only the time to run an installer or bump a version number.

### 5.1. Upgrade lifecycle

An upgrade cycle typically involves:

1. Reading release notes and security advisories.
2. Assessing breaking changes and deprecated APIs.
3. Checking the compatibility matrix.
4. Upgrading test environments.
5. Running integration, contract, regression, and security tests.
6. Testing backups/restores and migrations.
7. Rolling out via canary or waves.
8. Monitoring health and rolling back if needed.
9. Updating runbooks, documentation, and training.

Each step consumes effort and time. If a vendor ships continuously without LTS or compatibility windows, the organization may have to upgrade more often than planned.

### 5.2. Version compatibility

Evaluate compatibility across:

- IDP core and plugins/extensions.
- Portal and backend APIs.
- Workflow engine and provider adapters.
- Policy engine and policy bundles.
- Kubernetes versions and controllers.
- CI/CD runners and reusable actions.
- Database schemas and migration tools.
- SDKs and provider API versions.

A solution with a large plugin ecosystem yet weak compatibility can turn upgrades into recurring integration projects.

### 5.3. Breaking changes and deprecation

Ask the vendor:

- Is semantic versioning or a release channel model used?
- Are API versioning and deprecation policies in place?
- How long are older versions supported?
- Are migration guides and automated migration tools provided?
- Can two versions run side by side?
- Are compatibility tests or conformance suites available?
- Are security fixes backported to LTS releases?

### 5.4. Database and state migrations

Upgrades can alter schemas, queue formats, or workflow states. Know:

- Are migrations reversible?
- Are backups restore-tested?
- Can binaries roll back after migrating the database?
- Is downtime required?
- Does the upgrade support rolling or blue-green deployments?
- Can tenants or regions be upgraded individually?

If migrations are irreversible, rollback plans may require restoring snapshots or rolling forward fixes. Include these costs and risks in the evaluation.

### 5.5. Upgrade cadence

Estimate:

\[
C_{upgrade,annual} = N_{upgrade} \times (Effort_{test}+Effort_{migration}+Effort_{rollout}+Effort_{recovery})
\]

Do not rely solely on vendor-published release counts. Estimate how often the organization must actually upgrade due to security policies and support lifecycles.

## 6. Support models and support costs

Support can come from vendors, communities, system integrators, or internal platform teams. Models differ in response times, escalation, expertise, and accountability.

### 6.1. Support tiers and forms

| Model | Pros | Limitations |
|---|---|---|
| Community support | Low direct cost, abundant public experience | No SLA, response times unguaranteed |
| Standard vendor support | Formal ticketing and escalation | Response/coverage may be limited |
| Premium support | Better SLAs, faster escalation, possible technical account manager | High fees |
| Managed service | Vendor operates part or all | Requires access control and service dependency |
| Internal support | Understands organizational context and customizable | Requires staffing, on-call, and knowledge retention |
| System integrator | Can assist complex deployments | Depends on contracts and partner capability |

### 6.2. Reading SLAs accurately

Distinguish:

- Response time: time for the vendor to acknowledge a ticket.
- Update cadence: frequency of progress updates.
- Workaround time: time to provide a temporary workaround.
- Resolution time: time to fully fix the issue.
- Availability SLA: service uptime commitment.
- Support coverage: support hours, languages, and timezones.

A one-hour response does not mean an incident is resolved in one hour. Confirm whether SLAs cover failures caused by custom integrations, third-party plugins, or customer configurations.

### 6.3. Severity and escalation

Map vendor severity definitions to actual IDP impact:

- Critical: unable to provision or manage production resources, security threat, or widespread outage.
- High: key capability degraded with no reasonable workaround.
- Medium: functionality impacted yet a workaround exists.
- Low: minor defects, questions, or enhancement requests.

Ensure escalation contacts, incident bridges, status pages, and out-of-hours update mechanisms exist if the platform serves production.

### 6.4. Shared responsibility

For managed services, clarify where vendor accountability ends:

- Infrastructure and control plane.
- Backups and disaster recovery.
- Patching and vulnerability response.
- Connectors and integration runtimes.
- Data protection and encryption.
- Incident communication.
- Customer configurations and custom code.

Any responsibility omitted from the contract typically falls back onto the internal team.

### 6.5. Internal support costs

Include in TCO:

- Platform on-call.
- SRE/operations.
- Security reviews.
- Support ticket triage.
- Incident coordination with vendors.
- Training and knowledge transfer.
- Time spent waiting on vendors during incidents.

If the vendor lacks out-of-hours support while the IDP runs 24/7, the organization needs internal bridging or workaround capabilities.

## 7. Vendor dependency and vendor lock-in

Vendor dependency is not just using proprietary products. It emerges when data, workflows, identities, automation, or operational skills become tightly coupled to a single vendor.

### 7.1. Forms of dependency

- **API dependency:** workflows call proprietary APIs and depend on proprietary semantics.
- **Data dependency:** catalog, audit, or state stored in hard-to-export formats.
- **Workflow dependency:** provisioning logic defined in a non-portable DSL.
- **Identity dependency:** permissions and roles tied to a proprietary identity model.
- **Extension dependency:** custom code bound to a proprietary SDK/plugin runtime.
- **Infrastructure dependency:** solution runs only on one cloud or region.
- **Operational dependency:** only the vendor has access or skills to fix the system.
- **Commercial dependency:** fees increase per seat, usage, or module after deep adoption.

### 7.2. Signs of increasing lock-in

- No complete export API.
- Unable to extract raw data or audit history.
- No way to migrate workflow definitions.
- Custom extensions lack source code or rights for continued use.
- Identity mappings cannot move to another system.
- High data egress or API export fees.
- No transition period after contract termination.
- Operational documentation exists only inside the vendor portal.
- Organization lacks access to required backups or encryption keys.

### 7.3. Lock-in is not always bad

A managed service can deliver high value through deep integration, automation, and strong support. The objective is not eliminating every dependency, but understanding which dependencies are accepted, their cost, and how to recover if commercial terms change.

## 8. Portability and open standards

Portability is the ability to move workloads, data, configurations, or processes to another environment with controllable effort and risk.

### 8.1. Portability layers

| Layer | Verification questions |
|---|---|
| Data | Can it be exported completely in a readable format? |
| API | Are API contracts versioned and documented? |
| Workflow | Can logic move to another engine? |
| Policy | Which language or model do policies use? |
| Identity | Can roles and principals map to another IdP? |
| Infrastructure | Do resource definitions use standard IaC? |
| Observability | Do logs/metrics/traces export via standards? |
| Extension | Can plugins build and run outside the vendor runtime? |
| Operations | Can runbooks, backups, and audits be self-managed? |

### 8.2. Standards and open interfaces

Prefer APIs with clear contracts, OpenAPI, or versioned schemas; OIDC/OAuth2 for identity; Kubernetes APIs and OCI for containers; OpenTelemetry for telemetry; Terraform-compatible providers or standard IaC where appropriate.

Open standards lower integration costs and widen choices, yet do not guarantee complete portability. Vendors may extend standards with proprietary fields or semantics. Test real exports/imports.

### 8.3. Adapters and abstraction layers

An adapter layer can mask provider differences, yet abstractions must not block access to unique features. Good designs usually feature:

- Canonical interfaces for shared capabilities.
- Extension points for provider-specific features.
- Versioned adapter contracts.
- Conformance tests.
- Transparent error mapping.
- Mechanisms to access external IDs and native resources.

### 8.4. Data export tests

Do not just ask the vendor "can we export?". Actually run:

1. Export the service catalog and ownership.
2. Export workflow definitions and version history.
3. Export policy bundles and decision records.
4. Export audit logs and metadata.
5. Export resource references and integration configurations.
6. Check encoding, schemas, pagination, and completeness.
7. Import into an independent environment.
8. Measure effort and non-transferable fields.

## 9. Exit strategy and replaceability

An exit strategy must be prepared at solution selection time, not when a contract nears expiration.

### 9.1. Exit plan

An exit plan should specify:

- Data to export and formats.
- Workflows to migrate or rewrite.
- Credentials, tokens, and certificates to revoke.
- DNS, endpoints, and webhooks to switch.
- Resource ownership to transfer.
- Audit/retention obligations.
- Support during the transition period.
- Read-only or parallel-run window.
- Criteria confirming migration completion.

### 9.2. Exit costs

Exit costs can include:

- Data extraction and transformation.
- Writing new adapters or workflows.
- Rebuilding catalog and policies.
- Reissuing identities and secrets.
- Migration, testing, and parallel operation.
- Training and documentation.
- Contract termination and data egress.
- Decommissioning and secure deletion.

### 9.3. Contractual exit rights

Contracts should clarify:

- Data ownership.
- Export rights and turnaround times.
- Data formats and completeness.
- Egress/export fees.
- Transition support.
- Post-termination read-only access period.
- Retention and deletion certificates.
- Continued rights to custom extensions or source code.
- Advance notice if the vendor discontinues the product or significantly alters pricing.

### 9.4. Exit rehearsals

For high-criticality solutions, run an exit rehearsal on a non-production dataset or environment. Measure duration, manual steps, data loss, and non-portable capabilities. Results provide concrete lock-in evidence.

## 10. Licensing and pricing models

Pricing models can heavily affect costs as the IDP scales.

Common pricing dimensions:

- Per developer seat.
- Per managed service or resource.
- Per workflow/API call count.
- Per cluster, node, or environment.
- Per usage or compute.
- Per module/feature tier.
- Per support tier.
- Per tenant or organization.

### 10.1. Cost curves

Assess costs at current scale, 2x, and 5x. A per-seat model may be cheap initially yet escalate sharply as developers grow. An API-call model can climb alongside automation maturity.

### 10.2. Hidden charges

Clarify:

- Are premium connectors billed separately?
- Are non-production environments priced like production?
- Are there API overage or burst charges?
- Are there fees for audit retention, backups, or exports?
- Are there data egress or cross-region transfer fees?
- Are there minimum commitments or auto-renewals?
- Does support cover out-of-hours incidents?
- Are there charges for additional tenants, sandboxes, or DR instances?

### 10.3. Pricing scenarios

Request vendor quotes across scenarios:

- Small-team pilot.
- Organization-wide rollout.
- Doubling services and developers.
- Usage surge from self-service automation.
- Running an extra DR/secondary region.
- Keeping two versions parallel during migration.

## 11. Support risk and vendor health

A solution may be technically strong yet depend on a vendor whose support capacity or financial stability is mismatched.

Evaluate:

- Product roadmap and investment levels.
- Release frequency and quality.
- Security advisories and vulnerability response.
- Support staffing and timezone coverage.
- Reference customers at comparable scale.
- Partner ecosystem.
- Product lifecycle and end-of-life policies.
- Track record maintaining backward compatibility.
- Ownership changes or product strategy shifts.

Do not rely exclusively on sales pitches. Request official documentation, reference calls, and test the support process by filing tickets during the PoC.

### 11.1. Community health

For open-source solutions, evaluate:

- Active maintainer count.
- Release and security fix cadence.
- Bus factor.
- Issue/PR response times.
- Governance model.
- License and contributor agreements.
- Ability to fork and self-maintain if the project stalls.

Open source does not mean zero vendor dependency. A project with few maintainers or proprietary plugins still creates substantial dependency.

## 12. Technical risks of depending on plugins and extensions

Plugin ecosystems shorten integration timelines while raising supply chain and compatibility risks.

Verify:

- Are plugins vendor-supported?
- Are source code and licenses clear?
- Are artifacts signed with clear provenance?
- Do plugins have isolated permission scopes?
- Can plugins run sandboxed?
- Is there a compatibility matrix by core version?
- Are there test suites and regular release cadences?
- Can a plugin be replaced without migrating all state?

### 12.1. Plugin blast radius

A plugin holding platform admin privileges can affect every tenant. Evaluate sandboxing, least privilege, secret isolation, network egress, and audit.

### 12.2. Plugin upgrade costs

Separately estimate time to test and fix plugins when platform core changes APIs. If plugins are community-maintained, the organization may need to fork or patch them itself.

## 13. Operational responsibility allocation

Costs depend on how much work the organization must operate in-house.

| Activity | Self-hosted | Managed service | Needs verification |
|---|---|---|---|
| Control plane infrastructure | Internal | Vendor | Who handles capacity and patching? |
| Database backups | Internal | Possibly vendor | Who tests restores? |
| Upgrades | Internal | Possibly vendor | Are there maintenance windows and opt-outs? |
| Connectors | Internal or vendor | Often shared | Who fixes when APIs change? |
| Policy configuration | Internal | Internal | Who owns decisions? |
| Security response | Shared | Shared | Notification and remediation SLAs? |
| DR | Internal | Per service tier | RTO/RPO and testing accountability? |
| Incident support | Internal/vendor | Vendor + internal | Severity and escalation? |

Managed services do not absolve the customer from identity, policy, data classification, access, and configuration duties. Document a shared responsibility matrix.

## 14. Hard gates and scoring criteria

Do not let weighted scores offset a mandatory requirement. First establish hard gates:

- Meets mandatory security and compliance requirements.
- Appropriate data residency and encryption.
- Supports identity model and least privilege.
- Required backup/restore and availability.
- Minimum policy-compliant data export.
- Contract permits required usage and exit.
- Support coverage matches criticality.

Solutions failing a hard gate are disqualified or require approved compensating architecture.

### 14.1. Weighted scoring

After hard gates, score the remaining criteria:

| Criterion | Reference weight |
|---|---:|
| Functional fit and developer experience | 20% |
| Integration effort and connector quality | 20% |
| Upgradeability and compatibility | 15% |
| Support and operational model | 15% |
| Portability and vendor dependency | 15% |
| 3–5 year TCO | 15% |

A 1–5 scale can be interpreted as:

- 1: Does not meet or requires massive effort.
- 2: Partially meets, requires extensive workarounds.
- 3: Meets core requirements with known limits.
- 4: Meets well, effort and risk are controllable.
- 5: Fully meets, backed by PoC evidence and clear support contract.

Total score:

\[
Score = \frac{\sum_i Weight_i \times Rating_i}{\sum_i Weight_i}
\]

Document evidence for every score. Never score high based solely on demos or roadmap promises.

### 14.2. Risk register

Each risk needs:

- Description and root cause.
- Likelihood and impact.
- Owner.
- Mitigation.
- Residual risk.
- Trigger or warning indicator.
- Estimated remediation cost.

Vendor lock-in may be acceptable when benefits are clear and an exit plan exists, yet residual risks must be accepted by authorized leadership.

## 15. Proof of Concept to verify costs

The PoC must simulate real work, not merely showcase UI.

### 15.1. Selecting representative use cases

An IDP PoC might include:

1. Logging in via enterprise identity.
2. Creating a service from a template.
3. Source control integration.
4. Provisioning a resource via cloud API.
5. Creating or binding a secret.
6. Running a deployment workflow.
7. Writing to the service catalog and ownership.
8. Sending telemetry and audit.
9. Applying policies and approvals.
10. Exporting data and workflows.

### 15.2. Measuring actual effort

Record person-days by role: platform engineer, security, SRE, service owner, vendor engineer, and procurement. Record wait times, back-and-forth iterations, and bugs requiring workarounds.

### 15.3. Testing upgrades

Attempt a version upgrade in the PoC or sandbox:

- Are release notes clear?
- Are there breaking changes?
- Are plugins compatible?
- Are there data migrations?
- Is there downtime?
- Does rollback work?

### 15.4. Testing support

Submit a ticket with a realistic scenario; measure acknowledgment time, response quality, escalation ability, and system understanding. Never judge support solely from presales sessions.

### 15.5. Testing exit

Export catalog, workflows, policies, and audit. Try importing into an isolated environment or porting a workflow to another implementation. Record what cannot transfer and the effort required.

## 16. Illustrative three-year TCO model

Suppose an organization evaluates two IDP options. The numbers below illustrate modeling mechanics only, not market quotes.

Unit: million VND. Assume fully loaded labor cost is 8 million VND/person-day.

| Line item | Option A: self-hosted | Option B: managed |
|---|---:|---:|
| Initial integration | 90 days × 8 = 720 | 55 days × 8 = 440 |
| Annual license/subscription | 0 | 1,050 |
| Annual infrastructure | 420 | 150 |
| Annual platform operations/on-call | 35 days × 8 = 280 | 12 days × 8 = 96 |
| Annual connector/integration maintenance | 30 days × 8 = 240 | 15 days × 8 = 120 |
| Annual upgrade effort | 20 days × 8 = 160 | 8 days × 8 = 64 |
| Annual premium support | 180 | 80 |
| Annual egress/other service fees | 60 | 140 |

Calculating three-year costs:

\[
TCO_A = 720 + 3(420+280+240+160+180+60)=4,740
\]

\[
TCO_B = 440 + 3(1,050+150+96+120+64+80+140)=5,540
\]

Under these assumptions, Option A has a direct TCO 800 million VND lower over three years. Option B consumes 50 fewer person-days per year for operations, maintenance, and upgrades. If platform team capacity is a critical bottleneck, the opportunity value of freed engineering time could flip the decision.

### 16.1. Modeling risk costs

Estimate separately:

- Potential downtime during upgrades.
- Incident costs from broken connectors.
- Migration costs when vendors alter APIs.
- Exit costs if contracts terminate.
- Costs of lacking out-of-hours support.

Do not fold a falsely precise risk figure into TCO. Use low/base/high scenarios or sensitivity analysis.

### 16.2. Sensitivity analysis

Test changing:

- Developer count doubles.
- Connector count grows 50%.
- Vendor raises prices 15%.
- Upgrade frequency doubles.
- Support contract upgrades to premium.
- Data egress increases when adding regions.

If rankings swap when a small assumption shifts, the decision requires further evidence or protective contractual terms.

## 17. Example: evaluating connectors for a service catalog

Suppose the IDP must integrate the service catalog with source control, cloud inventory, and incident management.

One solution has a native connector for source control, yet lacks ownership sync from incident management. The platform team must write an adapter, map team IDs, and maintain webhooks. The PoC reveals:

- The source control connector supports repository and team discovery.
- The cloud inventory connector reads only certain resource types.
- The incident adapter requires custom mapping.
- API quotas require caching and periodic reconciliation.
- Provider webhooks can duplicate and arrive out of order.
- Connector upgrades depend on the core platform version.

Costs go beyond the days spent writing the adapter. Account for test harnesses, event deduplication, observability, on-call, API changes, and drift handling time.

### 17.1. Decision

The solution may be accepted if:

- Custom adapters have owners and contract tests.
- Provider APIs have versioning/deprecation policies.
- Quotas suffice for projected scale.
- Data export and service identity mappings are clear.
- Vendor support confirms accountability boundaries.
- TCO includes adapter maintenance and upgrades.

If unmet, choose another solution or decouple an independent integration layer to lower dependency.

## 18. Questions to ask vendors

### Integration

- Which connectors are native and which are partner-maintained?
- Are APIs, SDKs, and schemas versioned?
- Are pagination, rate limits, idempotency, and webhook replay supported?
- Can custom adapters run outside the vendor runtime?
- Who fixes connectors when upstream APIs change?

### Upgrades

- What are the release cadence and LTS policy?
- How long is the API deprecation window?
- Where is the plugin compatibility matrix?
- Are automated migrations and rollbacks provided?
- Can security-sensitive upgrades be deferred?

### Support

- What is support coverage by timezone and severity?
- What are response times, update cadences, and resolution commitments?
- Is out-of-hours incident support included?
- Are custom code and integrations within support scope?
- Are there an escalation manager and reference customers?

### Dependency and exit

- What data is exportable and in what formats?
- Can workflows, policies, audit, and history be exported?
- Are there egress or termination fees?
- How long is read-only access retained post-termination?
- Can the vendor certify secure deletion?
- Who owns custom extensions and source code?
- If the vendor discontinues the product, how does transition support work?

## 19. Anti-patterns when selecting solutions

- **Comparing licenses only:** ignoring integration, upgrades, support, and operational staffing.
- **Trusting connector lists:** failing to verify functional coverage and ownership.
- **Treating custom integrations as free:** ignoring tests, on-call, and API drift.
- **Ignoring upgrade history:** missing real upgrade effort.
- **Equating response SLA with resolution SLA:** misaligned support expectations.
- **Skipping support testing in PoC:** discovering poor support quality only after signing.
- **Assuming managed services need no SRE:** customers still own policies, identity, and config.
- **Assuming open source has zero lock-in:** ignoring maintainers, plugins, and operational expertise.
- **Not testing data export:** discovering non-portable formats only when trying to leave.
- **Using weighted scores to bypass hard gates:** high total scores cannot excuse compliance violations.
- **Forecasting at pilot scale:** costs shift dramatically as services and workflows grow.
- **Skipping exit rehearsals:** failing to know real transition time and cost.

## 20. Solution evaluation checklist

Before selecting an IDP or capability platform, confirm:

- [ ] Scope and capability map of each option are clear.
- [ ] 3–5 year TCO includes one-time and recurring costs.
- [ ] Labor effort is recorded by role and person-days.
- [ ] Connectors are classified as native/configurable/custom.
- [ ] Connector maintenance and API drift costs are included.
- [ ] Functional coverage is verified via PoC.
- [ ] Compatibility matrix and deprecation policies are clear.
- [ ] Upgrades, migrations, backups, and rollbacks are tested.
- [ ] Support SLAs distinguish response, updates, and resolution.
- [ ] Shared responsibility matrix has owners.
- [ ] Community/vendor health and product lifecycle are evaluated.
- [ ] Licensing and hidden charges are checked across scale scenarios.
- [ ] Data, workflows, policies, and audit exports are tested.
- [ ] Portability is evaluated across every layer.
- [ ] Exit rights and transition support are written into contracts.
- [ ] Vendor dependencies have risk owners and mitigations.
- [ ] Hard gates are evaluated before weighted scoring.
- [ ] Risk register includes residual risks and triggers.
- [ ] PoC covers integration, upgrades, support, and exit.
- [ ] Decision record documents assumptions, evidence, and review date.

## 21. Roadmap for running the selection process

1. **Define requirements:** capabilities, scale, security, availability, and operating model.
2. **Build capability map:** distinguish native, configurable, extension, and custom.
3. **Collect pricing:** request quotes for pilot, rollout, growth, and DR.
4. **Estimate TCO:** integration, maintenance, upgrades, support, operations, and exit.
5. **Evaluate hard gates:** security, compliance, residency, identity, export, and SLA.
6. **Run representative PoC:** integrate source control, cloud, identity, secrets, catalog, and workflows.
7. **Test upgrades:** check migrations, compatibility, and rollbacks.
8. **Test support:** file tickets and measure escalation quality.
9. **Test portability/exit:** export data and port a sample workflow.
10. **Score and sensitivity:** weighted scoring, scenarios, and risk register.
11. **Negotiate contracts:** pricing, support, data ownership, exit, and product lifecycle.
12. **Review periodically:** update TCO, dependencies, and exit readiness each cycle.

## 22. Conclusion

Selecting an IDP solution must be grounded in full lifecycle costs and risks. Integration costs include discovery, mapping, connectors, testing, and maintenance; upgrade costs include compatibility, migration, rollout, and recovery; support costs include vendor contracts as well as internal operational capacity. Vendor dependency must be assessed across APIs, data, workflows, identity, extensions, infrastructure, and contractual exit rights.

A sound decision combines hard gates, 3–5 year TCO, realistic PoCs, support validation, upgrade rehearsals, and exit tests. When an organization knows clearly what the vendor owns, what the platform team maintains, and how data/workflows can move, a solution's benefits are weighed alongside long-term costs and required autonomy.
