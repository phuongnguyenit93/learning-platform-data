# Defining Boundaries with Tool-Specific Deep-Dive Implementation Guides

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish a solution-selection guide from a tool-specific implementation guide.
2. Identify the right questions, readers, decisions, and level of detail for each document type in an Internal Developer Platform (IDP) program.
3. Separate problem to solve, required capabilities, target architecture, product selection, and deployment configuration into linked decision layers.
4. Translate developer/platform requirements into a capability map and verifiable evaluation criteria.
5. Compare build, buy, adopt, and compose; avoid picking tools before understanding the problem statement.
6. Build a scorecard with mandatory criteria, weights, evidence, risks, and trade-offs.
7. Design a proof of concept (PoC) to reduce technical and operational uncertainty before committing.
8. Record decisions using an Architecture Decision Record (ADR), documenting alternatives, assumptions, consequences, and review triggers.
9. Evaluate total cost of ownership, integration, security, portability, lock-in, migration, and exit strategies.
10. Organize a knowledge base into solution-selection guides, reference architectures, tool-specific implementation guides, and operational runbooks.
11. Maintain traceability from needs, decisions, tools, configurations, and operations to measured outcomes.
12. Recognize when to update a decision or move a portion of content into a deep-dive implementation guide.

## 1. Context: when a solution-selection doc turns into a tool installation guide

A platform team is designing an IDP for multiple development teams. They need a service catalog, templates, self-service provisioning, deployment workflows, policy enforcement, and observability. The document is titled "IDP Solution Selection", yet most of its content is instructions for installing a catalog product: creating namespaces, configuring Helm values, declaring plugins, setting up a database, and editing YAML files.

Readers who want to know which architecture to choose still have no answers. They do not know:
- Which problem is being prioritized?
- Which capabilities are mandatory and which can wait?
- Should they use an integrated IDP platform or compose multiple tools?
- Is the catalog tool the control plane or merely a developer portal?
- Does provisioning use existing IaC or a new orchestration layer?
- Which criteria determined the product choice?
- If the product proves unsuitable after a year, which parts can be replaced?
- Why is the chosen option better than the alternatives?
- What conditions govern the decision and when should it be re-evaluated?

Conversely, engineers needing to deploy the already-approved product have to wade through a long document on weighted scorecards, build-versus-buy, and vendor lock-in before finding connection settings. Two distinct needs have been mixed into one document.

A solution-selection document answers: **which problem do we need to solve, what capabilities do we need, what options exist, which option do we choose, and why?** A tool implementation guide answers: **given the selected tool and version, how do we configure, integrate, test, and operate it?**

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, separating these two layers helps organizations make evidence-based decisions, avoid dependency on product names or tutorials, and help implementation teams locate exact technical instructions once a decision is approved.

> **Principle:** A solution-selection document describes problems, capabilities, architecture, alternatives, criteria, and rationale. A tool-specific guide describes concrete deployment steps, configs, commands, manifests, troubleshooting, and operations for the chosen version.

## 2. Two document types answering two sets of questions

### 2.1. Solution-selection guide

A solution-selection document helps decision makers and technical stakeholders decide:
- Problem statement and desired outcomes.
- Users/personas and workflows to support.
- Functional/non-functional requirements.
- Capability map and boundaries.
- Architecture options.
- Product/tool alternatives.
- Build/buy/adopt/compose trade-offs.
- Evaluation criteria and evidence.
- Recommendation, assumptions, and risks.
- Migration, lifecycle, and exit considerations.
- Decision owner, approvals, and review triggers.

The content must be detailed enough for readers to understand decision logic and challenge assumptions. It does not need to contain every installation command.

### 2.2. Tool-specific implementation guide

A tool implementation guide serves engineers who already know the approved choice and must execute:
- Prerequisites and supported versions.
- Concrete architecture/deployment topology.
- Installation and configuration.
- Authentication, authorization, and secrets setup.
- Integrations with APIs, catalogs, CI/CD, IaC, policy engines, or observability.
- Sample manifests/configurations.
- Tests, validation, and acceptance checks.
- Upgrades, backups, restores, and rollbacks.
- Troubleshooting and known limitations.
- Ownership, support, and operational runbooks.

This document must specify versions, environments, and deployment assumptions. Commands or configs need context to prevent blind copying into unsuitable environments.

### 2.3. Direct comparison

| Aspect | Solution-selection guide | Tool-specific implementation guide |
|---|---|---|
| Question | What to choose, and why? | How to implement the approved choice? |
| Timing | Before or during the decision | After a sufficiently stable decision |
| Readers | Architects, platform leads, security, procurement, engineering managers, technical stakeholders | Platform engineers, SREs, integrators, operators |
| Unit of analysis | Problem, capability, architecture option, product alternative | Product/version, component, configuration, deployment |
| Core content | Requirements, options, scorecard, ADR, risks | Prerequisites, steps, configs, tests, operations |
| Level of detail | Sufficient to evaluate trade-offs | Sufficient to deploy and operate |
| Evidence | Benchmarks, PoCs, references, risk analysis | Test outputs, deployment evidence, validation |
| Updated when | Needs, constraints, architecture, or market shift | Versions, configs, APIs, or procedures change |
| Outcome | Decision and rationale | System deployed per contract |
| Common mistake | Choosing a product before defining the problem | Listing commands without versions/assumptions |

### 2.4. One document does not need to contain everything

A solution guide can link to:
- Reference architecture.
- ADRs and decision logs.
- Vendor/product evaluations.
- PoC reports.
- Tool-specific installation guides.
- Integration guides.
- Security configuration guides.
- Operations/runbooks.
- Migration/exit guides.

Linking is part of document design. Do not copy verbatim technical guides into a solution guide; duplication causes copies to drift out of sync quickly.

## 3. Content boundaries: from problem to operations

An IDP decision spans multiple layers. Distinguishing layers clarifies which content belongs in solution selection and which requires dedicated deep-dive guides.

### 3.1. Problem layer

Describes pain points, affected people, and desired results:
- Developers spend days creating a service.
- Provisioning relies on tickets and manual steps.
- Each team has divergent pipelines and policies.
- Ownership/resource metadata is inconsistent.
- Production deployments lack guardrails.
- The platform team spends capacity supporting repetitive tasks.

A problem statement should not bake in a tool or solution name. For instance, "need to deploy Backstage" is a solution proposal; "developers cannot find service owners, runbooks, and dependencies" is a problem statement.

### 3.2. Capability layer

Defines what the platform must do, without deciding products yet:
- Discover services and owners.
- Bootstrap repositories/services.
- Provision resources from templates.
- Expose self-service APIs.
- Enforce policies.
- Orchestrate deployments.
- Observe service health.
- Manage ownership/lifecycles.
- Measure developer experience.

Capabilities can be categorized as must-have, should-have, later, and out-of-scope.

### 3.3. Architecture layer

Defines components and interactions:
- Developer portal/experience layer.
- Service catalog/metadata store.
- Template/scaffolding service.
- API gateway/self-service API.
- Workflow orchestration/control plane.
- IaC/provider adapters.
- Identity/policy/security services.
- CI/CD and deployment controllers.
- Observability and feedback loops.

The architecture layer describes responsibilities, boundaries, interfaces, trust zones, and data flows. A reference architecture can be drawn before committing to a product.

### 3.4. Product/tool layer

Evaluates products or groups of products that can fulfill capabilities and architecture:
- Open-source platforms.
- Commercial SaaS/self-hosted products.
- Existing internal platforms.
- Cloud-native managed services.
- Composable sets of specialized tools.
- Custom implementations.

Only at this layer do you compare vendors, ecosystems, licenses, support, roadmaps, maturity, integrations, and TCO.

### 3.5. Implementation layer

Concrete instructions for the approved choice:
- Supported versions and topologies.
- Installation/deployment.
- Configuration schemas.
- Integration credentials.
- API/plugin setup.
- Networking, DNS, TLS, and storage.
- Policy wiring.
- Testing and rollout.
- Upgrades/backups/restores.

### 3.6. Operations layer

Runbooks and operating guides describing:
- SLOs, alerts, and dashboards.
- On-call/escalation.
- Backups/restores/DR.
- Capacity/cost.
- Upgrades/patches.
- Incident response.
- Access reviews.
- Lifecycle/deprecation.

### 3.7. Layering diagram

~~~mermaid
flowchart TD
    P["Problem and outcomes"] --> C["Required capabilities"]
    C --> A["Reference architecture and boundaries"]
    A --> S["Solution and product selection"]
    S --> D["Decision record and approval"]
    D --> I["Tool-specific implementation guides"]
    I --> O["Operations and runbooks"]
    O --> M["Measurements and feedback"]
    M --> P
~~~

Solution-selection docs focus on problems, capabilities, architecture options, alternatives, and decisions. Tool docs dive into implementation/operations of individual components.

## 4. Questions to ask before picking tools

### 4.1. Who are the users and which workflows need improving?

List personas:
- Developers creating new services.
- Developers provisioning databases or workspaces.
- Team maintainers managing components.
- SREs operating workloads.
- Security engineers managing policies.
- Platform engineers maintaining the control plane.
- Engineering managers tracking adoption/costs.

For each persona, describe triggers, inputs, steps, wait times, handoffs, failure modes, and outcomes. Never treat a "nice portal" as a proxy for developer experience if workflows still require tickets or manual intervention.

### 4.2. Is the problem statement measurable?

Examples:
- Time from repository request to deployable service is currently 3 days.
- 60% of provisioning requests require manual intervention.
- 25% of service catalog entries lack owners or runbooks.
- Platform support spends 40% of capacity handling routine requests.
- Production deployments follow inconsistent processes.

These figures are illustrative only. Real baselines must come from telemetry, tickets, interviews, or workflow observation.

### 4.3. Desired outcomes

Outcomes should be measurable:
- Reduce time-to-first-service.
- Increase self-service completion rate.
- Reduce manual handoffs.
- Increase catalog ownership coverage.
- Reduce provisioning failure/recovery time.
- Reduce policy drift.
- Increase developer satisfaction.
- Reduce platform toil without increasing incident/security risk.

### 4.4. Constraints and non-goals

Explicitly record:
- Allowed clouds/providers and regions.
- Identity/SSO standards.
- Existing CI/CD and IaC.
- Data residency/classification.
- Regulatory/security requirements.
- Network restrictions.
- Skills/team capacity.
- Budget/licensing.
- Migration deadlines.
- Availability/DR requirements.
- Existing contracts and platform dependencies.

Non-goals matter just as much. For instance, the MVP only standardizes service creation and catalog discovery; it does not yet replace the deployment controller or deliver a multi-cloud abstraction.

## 5. Capability map before product shortlist

### 5.1. Example capability map for an IDP

| Capability | User outcome | Requirements to verify |
|---|---|---|
| Service discovery | Find services, owners, docs | Search, ownership, metadata freshness |
| Scaffolding | Create services to standard | Templates, parameters, repo integration |
| Provisioning | Self-service resource creation | Workflows, provider support, idempotency |
| Deployment | Ship along golden paths | CI/CD integration, promotions, rollbacks |
| Policy | Consistent guardrails | RBAC/ABAC, policy-as-code, audit |
| Secrets | Workloads access credentials safely | Identity, bindings, rotation, access logs |
| Observability | Understand health and troubleshoot | Logs, metrics, traces, SLO integration |
| Lifecycle | Transfer/decommission services | Ownership, inventory, cleanup |
| Measurement | Measure platform value | Adoption, lead time, success, satisfaction |

### 5.2. Capability maturity

Not every capability is needed on day one:
- **Level 0 – Manual:** tickets, ad-hoc scripts.
- **Level 1 – Repeatable:** documented processes with owners.
- **Level 2 – Self-service:** developers execute standard workflows themselves.
- **Level 3 – Guarded automation:** automated policies, approvals, and audits.
- **Level 4 – Measured optimization:** feedback, SLOs, costs, and adoption continuously optimized.

A maturity model is a discussion tool, not a mandatory grading scale for every organization.

### 5.3. Classifying requirements

- **Must-have:** absence disqualifies the option.
- **Should-have:** high value, yet bounded workarounds are acceptable.
- **Could-have:** helpful if cost is reasonable.
- **Out-of-scope:** outside the current decision.

Avoid labeling every desire as must-have. An unprioritized list stops scorecards from distinguishing trade-offs.

### 5.4. Capability gaps

Mark capabilities already present in existing systems, capabilities that can be extended, capabilities needing a new product, and capabilities not worth building. Reusing existing capabilities generally lowers cost and migration risk.

## 6. Choosing among build, buy, adopt, and compose

### 6.1. Build

Develop capabilities in-house when:
- Workflows or domain differentiation are genuinely specialized.
- No product satisfies critical constraints.
- The organization has capacity to maintain them long-term.
- Benefits of control/differentiation exceed lifecycle costs.

The risk is owning security patching, upgrades, API compatibility, on-call, documentation, and the roadmap yourself. Low initial cost does not mean low TCO.

### 6.2. Buy

Purchase commercial products or managed services when:
- Capabilities are common and create no unique advantage.
- Support, SLAs, compliance evidence, or time-to-value are needed.
- The organization accepts subscriptions and vendor dependencies.
- The product meets integration and exit requirements.

Evaluate licensing metrics, user/seat/resource pricing, growth tiers, data exports, support response, renewals, termination, and price escalation.

### 6.3. Adopt

Adopting an open-source project or existing solution:
- Check maintainer/community activity.
- Release cadence and security response.
- Licensing and dependency obligations.
- Compatibility with current architecture.
- Enterprise support options.
- Upgrade/migration complexity.
- Operational burden of self-hosting.

Open source does not mean free; operational and expertise costs still apply.

### 6.4. Compose

Combine multiple specialized tools when strong solutions already exist for each capability:
- Portal/catalog for discovery.
- IaC engine for provisioning.
- Workflow orchestrator for multi-step processes.
- CI/CD system for builds/releases.
- Policy engine for guardrails.
- Secrets platform for credential lifecycles.
- Observability stack for telemetry.

Composing is flexible yet expands integration surface, ownership, data synchronization, and incident boundaries. Define systems of record and contracts between components.

### 6.5. Comparison

| Approach | Time-to-value | Control | TCO risk | Best fit |
|---|---|---|---|---|
| Build | Can be slow | High | Maintenance burden | Domain-specific capabilities |
| Buy | Usually fast | Per product contract | License/vendor cost | Common capabilities needing support |
| Adopt | Depends on maturity | High if self-hosted | Upgrade/operations burden | Open ecosystem fit |
| Compose | Individual capabilities can be fast | Distributed | Integration/coordination cost | Diverse existing toolchain |

Do not pick based solely on labels like "open source", "enterprise", or "all-in-one." Pick based on outcomes, constraints, evidence, and lifecycle accountability.

## 7. Building a product shortlist at the right level

### 7.1. Compare by category first

If the need is service discovery, the shortlist might include:
- Extending the current catalog.
- Using a developer portal with a catalog.
- Using an internal service registry.
- Building a domain-specific catalog.

If the need is resource provisioning:
- Extending current IaC workflows.
- Using a control plane/provider abstraction.
- Using a specialized provisioning product.
- Building a bounded orchestration layer.

These are categories/options, not recommendations for a specific vendor.

### 7.2. Avoid comparing products in different roles

A portal/catalog is not equivalent to a provisioning engine. A CI/CD tool does not automatically replace a policy engine. An IaC tool does not by default provide developer experience or a service ownership registry. A workflow engine is not by default the source of truth for resource inventory.

When two products belong to different categories, compare how they complement each other in the architecture instead of ranking them side by side as direct substitutes.

### 7.3. Capability fit matrix

| Capability | Option A | Option B | Existing system | Gap/Integration |
|---|---|---|---|---|
| Catalog | Native | Plugin | CMDB/repo | Sync owners/dependencies |
| Scaffolding | Template service | Portal plugin | Repo generator | Auth/repo permissions |
| Provisioning | Native workflow | IaC integration | Existing pipelines | State and idempotency |
| Deployment | Built-in | External controller | CI/CD | Promotion contract |
| Policy | Native | External policy engine | IAM controls | Decision enforcement |
| Observability | Built-in links | Telemetry integration | Existing stack | Context propagation |

Fill in with concrete evidence and versions. Never write a generic "supported" without knowing limits, editions, or plugin compatibility.

## 8. Building evaluation criteria and scorecards

### 8.1. Criteria must derive from requirements

Every criterion should answer:
- Which requirement is being evaluated?
- Why does it matter?
- What evidence proves it?
- What is the pass/fail threshold?
- Who is accountable for evaluating it?
- What dependencies or assumptions exist?

For example, "easy to use" is too vague. Replace with "a developer can create a service from a template and receive a repository/pipeline in under 15 minutes without platform engineer intervention." Specific thresholds must be grounded in the organization's baseline and goals.

### 8.2. Sample criteria for an IDP

| Category | Criteria | Evidence to collect |
|---|---|---|
| Developer experience | Workflow completion, UX, docs | Usability tests, time-on-task |
| Capability fit | Catalog, templates, provisioning, deployment | Feature tests against requirements |
| Architecture | Extensibility, APIs, boundaries | Architecture review, integration PoC |
| Security | Identity, RBAC, audit, secrets | Threat model, security tests |
| Reliability | HA, backups, recovery, SLOs | Failure tests, vendor SLAs |
| Integration | CI/CD, IaC, cloud, observability | End-to-end PoC |
| Operations | Upgrades, support, troubleshooting | Runbook review, ops exercises |
| Scale | Users, services, events, providers | Load/scale tests |
| Governance | Policy, approvals, data residency | Policy and compliance reviews |
| Economics | Licenses, hosting, people, migration | TCO model |
| Ecosystem | Community, plugins, roadmap | Maintainer/vendor evidence |
| Exit/portability | Export, APIs, data migration | Exit scenario PoC |

### 8.3. Must-have gates before weighted scores

A product failing mandatory security, data residency, or integration constraints should not be "rescued" by high UX scores. Use gates:
- Must-have requirements pass.
- Legal/license approval.
- Security/privacy approval.
- Architecture compatibility.
- Minimum operational support.
- Budget ceiling.
- Acceptable exit/export feasibility.

Apply weighted scoring only to options passing gates, or record conditional approvals clearly.

### 8.4. Weighted score

Example formula:

~~~text
Weighted score(option) =
  sum(weight_i * normalized_score(option, criterion_i))
  / sum(weight_i)
~~~

Each criterion can be scored 1 to 5, where:
- 1: does not meet or requires major workarounds.
- 2: partially meets, high risk.
- 3: meets basic requirements.
- 4: meets well, clear evidence.
- 5: exceeds requirements with strong evidence.

Scores are a tool to structure discussion, not an absolute objective measurement.

### 8.5. Scorecard example

Suppose the organization is selecting how to deliver the catalog capability. Weights and scores below are illustrative only:

| Criterion | Weight | Option A | Option B | Existing system |
|---|---:|---:|---:|---:|
| Catalog fit | 20 | 5 | 4 | 3 |
| Integration | 20 | 4 | 3 | 5 |
| Operations | 15 | 3 | 4 | 5 |
| Security/governance | 15 | 4 | 4 | 3 |
| Developer experience | 15 | 4 | 5 | 3 |
| TCO | 10 | 3 | 4 | 5 |
| Exit/portability | 5 | 4 | 3 | 5 |

Scores require evidence and confidence. Do not award a "5" simply because a vendor demo looked good. A high-scoring option carrying severe risks or unverified assumptions still needs conditions before deciding.

### 8.6. Sensitivity analysis

Test shifting weights:
- If security increases from 15% to 25%, which options swap places?
- If integration costs double, which options remain viable?
- If developer headcount triples, does the licensing model swing TCO sharply?
- If the organization must self-host, how does operational burden shift?

If outcomes shift dramatically from minor weight adjustments, the decision is sensitive to assumptions. Gather stronger evidence or log the decision risk.

### 8.7. Confidence is not score

Alongside scores, record confidence:
- High: verified via PoC or cross-checked reference.
- Medium: official documentation and stakeholder evidence align.
- Low: vendor claims, assumptions, or unverified demos.

High-scoring options with low confidence require a PoC/validation before commitment.

## 9. Proof of concept to reduce uncertainty

### 9.1. A PoC must test hypotheses

A PoC is not a trial installation proving a tool starts up. Each PoC needs:
- Hypothesis.
- Requirement/decision risk.
- Scenario.
- Test data/environment.
- Success criteria.
- Failure criteria.
- Timebox.
- Owner.
- Evidence.
- Decision consequence.

Example: "The workflow engine can provision a database through the provider adapter, keep operations idempotent across response timeouts, and recover after a worker restart."

### 9.2. Select PoCs by risk

Prioritize testing:
- Integration with current CI/CD and IaC.
- Identity propagation and policy enforcement.
- Resource provisioning and cleanup.
- Failures/retries/idempotency.
- Scale and latency.
- Data export/portability.
- Upgrades/backups/restores.
- Developer workflow usability.

No need to PoC every feature. Test assumptions capable of changing the decision.

### 9.3. PoC test matrix

| Scenario | Expected result | Evidence |
|---|---|---|
| Create service from template | Repo, pipeline, and catalog entry accurate | Workflow trace |
| Provision resource | Resource has right owner/scope | Provider inventory |
| Retry after timeout | No duplicate side effects | Operation/resource IDs |
| Unauthorized request | Denied and audited | Decision log |
| Provider unavailable | Bounded retries/recovery | Attempt timeline |
| Worker restart | Resumes from durable state | State revision |
| Upgrade plugin/API | Contract stays compatible | Regression suite |
| Export catalog data | Metadata remains reusable | Export/import report |

### 9.4. PoC differs from production pilot

A PoC answers technical questions within a small scope. A pilot runs real workloads with owners and support, testing usability, operating model, reliability, and adoption under realistic conditions. Do not equate passing a PoC with production readiness.

### 9.5. When to stop a PoC

Stop if:
- Must-haves fail.
- Security boundaries cannot be satisfied.
- Integration demands a major rewrite beyond budget.
- TCO breaches thresholds.
- Critical assumptions are disproven.
- The PoC cannot produce evidence within its timebox.

Do not extend a PoC indefinitely due to sunk costs or demo investments.

## 10. Architecture Decision Record (ADR)

### 10.1. Why ADRs are needed

An ADR captures the decision and rationale so others understand:
- Context and problem.
- Decision drivers.
- Alternatives considered.
- Chosen decision.
- Trade-offs and consequences.
- Assumptions/risks.
- Evidence.
- Owner and date.
- Review triggers.

A good ADR prevents re-litigating decisions from scratch when teams or stakeholders change.

### 10.2. ADR template

~~~markdown
# ADR-012: Choose how to deliver the service catalog

- Status: Accepted
- Date: YYYY-MM-DD
- Decision owner: Platform Architecture Group

## Context
Developers need to find services, owners, dependencies, and operational docs.
The current catalog is scattered across repositories and spreadsheets.

## Decision drivers
- Search and ownership metadata.
- Integration with repositories and identity.
- Extensibility.
- Security and audit.
- Operating cost.

## Options considered
- Extend existing catalog.
- Adopt developer portal/catalog product.
- Build a focused internal catalog.

## Decision
[Chosen option and applicability scope]

## Evidence
[PoC report, scorecard, stakeholder feedback]

## Consequences
[Benefits, limitations, migration, ownership]

## Risks and assumptions
[Open risks and mitigations]

## Review trigger
[Conditions or timeframe to re-evaluate]
~~~

### 10.3. An ADR is not an installation manual

An ADR records only the decision and rationale. Installation instructions, configs, and troubleshooting link out to tool-specific guides. If an ADR contains hundreds of lines of Helm values or step-by-step plugin installs, it has strayed beyond its purpose.

### 10.4. Decision statuses

Can use:
- Proposed: under discussion.
- Accepted: approved.
- Rejected: considered and not selected.
- Superseded: replaced by another decision.
- Deprecated: no longer recommended for new choices.

Statuses must reflect reality. Never delete old ADRs when changing decisions; keep history and link to the superseding ADR.

## 11. Total Cost of Ownership and lifecycle economics

### 11.1. TCO goes far beyond licensing

TCO can include:
- Subscriptions/licenses.
- Compute, storage, network, and managed services.
- Hosting/cluster capacity.
- Integration and customization.
- Migration and data conversion.
- Security reviews/compliance.
- Training/onboarding.
- Operations, on-call, and incidents.
- Upgrades/patches/compatibility.
- Support/vendor services.
- Exit/export and replacement.
- Opportunity cost of engineering capacity.

### 11.2. Cost model over time

Separate:
- One-time implementation costs.
- Recurring infrastructure/licenses.
- People costs.
- Variable costs per developer/service/resource.
- Growth tiers and price escalations.
- Migration/exit costs.

Calculate over 3 years or an interval aligned with contracts/lifecycles. Use low/base/high scenarios and state assumptions.

### 11.3. Illustrative TCO example

| Cost category | Year 1 | Year 2 | Year 3 |
|---|---:|---:|---:|
| License/hosting | 100 | 120 | 145 |
| Integration/engineering | 180 | 60 | 50 |
| Operations/support | 70 | 85 | 95 |
| Migration/training | 50 | 15 | 15 |
| Exit reserve | 0 | 0 | 40 |
| **Total** | **400** | **280** | **345** |

Assumed unit is thousands of USD. This is an arithmetic example, not a quote or estimate for Rental App.

### 11.4. Cost per outcome

If the platform cuts onboarding time or manual provisioning, estimate cost per onboarded service, cost per successful provision, cost per active developer, or cost per supported service. These indicators are meaningful when paired with quality, failure, and support demand.

### 11.5. Hidden costs

- Plugins needing internal maintenance.
- API changes breaking integrations.
- Vendor support gated behind higher tiers.
- License metrics scaling with catalog entities, users, or executions.
- Self-hosting needing on-call and security patching.
- Difficult data exports or proprietary formats.
- Upgrades demanding manual migrations.
- Multiple tools creating extra incident boundaries.

Include hidden costs as assumptions/risks in the scorecard rather than discovering them post-signature.

## 12. Integration architecture and systems of record

### 12.1. Establishing systems of record

For each data type, select the authoritative source:
- Service ownership: team directory/catalog governance.
- Repository: source control system.
- Deployment state: deployment controller/CI/CD.
- Resource desired state: IaC/state store or control plane.
- Actual resource state: provider inventory.
- Identity: identity provider.
- Policy: policy repository/engine.
- Cost: billing/FinOps source.

The portal can aggregate and present data yet does not need to own all state. Avoid allowing two systems to edit the same field without conflict/ownership rules.

### 12.2. Integration contracts

Record:
- APIs/events/schemas.
- Authentication and authorization.
- Data ownership.
- Sync direction.
- Freshness/consistency.
- Retries/idempotency.
- Rate limits.
- Version compatibility.
- Error handling.
- Observability/correlation.
- Decommissioning behavior.

### 12.3. Event-driven integration

If the catalog receives events from CI/CD or providers:
- Identify event owner and schema.
- Enforce versions and stable identifiers.
- Deduplicate and handle out-of-order delivery.
- Provide replay/reconciliation.
- Prevent event consumers from accidentally becoming sources of truth.
- Document eventual consistency windows.

### 12.4. Integration complexity is real cost

Assess the number of adapters, custom plugins, sync jobs, credentials, network paths, event contracts, and owning teams required. A product packed with native features that fails to integrate with existing identity or IaC can cost more than a leaner solution using existing contracts.

## 13. Security, privacy, and compliance in selection

### 13.1. Security gates

Evaluate:
- Authentication federation and SSO.
- Authorization model and scoped permissions.
- Tenant/team isolation.
- Workload identity.
- Secrets management.
- Encryption at rest/in transit.
- Audit log integrity/retention.
- Vulnerability/patch processes.
- Software supply chain/provenance.
- Backup/restore security.
- Data residency and data exports.
- Admin access and support access.

### 13.2. Threat model by boundary

Map trust boundaries:
- Developer browser → portal.
- Portal → API/control plane.
- Control plane → provider adapters.
- CI identity → deployment controller.
- Workload → secret broker.
- Product/vendor control plane → customer data.
- Tenant/team boundaries.

Assess privilege escalation, confused deputy, token leakage, cross-tenant access, supply-chain compromise, and malicious/misconfigured plugins.

### 13.3. Compliance evidence

When compliance must be proven, require specific evidence:
- Audit capabilities.
- Access reviews.
- Data processing/location.
- Retention/deletion.
- Incident notification terms.
- Vendor assurance documents.
- Change management.
- Vulnerability disclosure and remediation.
- Backup/DR evidence.

Never accept a "compliant" checkbox without clarifying scope, edition, region, and shared-control responsibilities.

### 13.4. Vendor shared responsibility

Clarify to what extent the vendor handles infrastructure, availability, patching, and backups, and how the customer handles configuration, identity, data, access, integrations, and application behavior. Managed services do not eliminate customer responsibility.

## 14. Portability, lock-in, and exit strategy

### 14.1. Lock-in extends beyond licensing

Lock-in can stem from:
- Proprietary metadata schemas.
- Workflow DSLs.
- Plugin APIs.
- Resource state formats.
- Vendor-specific identity models.
- Custom annotations and labels.
- Proprietary event formats.
- SaaS-only data stores.
- Contractual data export limits.
- Team skills tied solely to one tool.

### 14.2. Evaluating replaceability by boundary

You do not have to replace the entire IDP at once. Verify:
- Can the portal change while catalog data stays intact?
- Can the workflow engine be swapped if operation contracts stay stable?
- Are provider adapters decoupled from the vendor control plane?
- Is policy logic stored in source control?
- Can IaC state be exported/recovered?
- Does service metadata use a neutral schema?
- Does the CI/CD interface have a clear contract?

### 14.3. Exit tests

An exit scenario should simulate:
1. Exporting catalog/metadata.
2. Exporting policies/configurations.
3. Retaining repositories, templates, and workflow definitions.
4. Establishing resource state and ownership.
5. Migrating secrets via secure rotation/rebinding.
6. Rebuilding integrations on an alternative.
7. Validating data completeness and behavior.
8. Decommissioning vendor resources.
9. Revoking credentials/access.
10. Verifying no hidden dependencies remain.

### 14.4. Portability trade-off

## 15. Migration, rollout, and decommissioning

### 15.1. Solution selection includes the transition path

A strong choice on paper can fail without a migration path. A solution guide must describe:
- Which existing systems will be kept, replaced, or integrated.
- Migration scope and sequence.
- Data/metadata to migrate.
- Compatibility windows.
- Parallel runs or dual-writes if needed.
- Cutover criteria.
- Rollback/exit conditions.
- Service/team owners.
- Operational support during migration.

### 15.2. Incremental adoption

For an IDP, capabilities can roll out incrementally:
1. Service catalog and ownership metadata.
2. Templates/scaffolding.
3. Development workspace provisioning.
4. Standard CI/CD integration.
5. Policy enforcement and production promotion.
6. Observability/SLO integration.
7. Lifecycle, cost, and decommission automation.

Ordering depends on pain points and dependencies. You do not have to replace the entire toolchain before developers see value.

### 15.3. Pilot and rollout gates

Pilots should involve voluntary domain/service owners, suitable workloads with small blast radii, success/guardrail metrics, support coverage, rollback plans, feedback loops, and exit criteria. Expand when workflows pass reliability, support, and security thresholds—not simply because a demo succeeded.

### 15.4. Decommissioning legacy

When replacing a tool:
- Inventory integrations and consumers.
- Halt new onboarding onto legacy.
- Migrate data and configurations.
- Reconcile state.
- Revoke credentials.
- Remove network access.
- Retire jobs/webhooks/plugins.
- Archive audit/evidence per retention.
- Confirm costs/resources have stopped.
- Update catalog, docs, and ADRs.

Never delete a legacy service before confirming no hidden dependencies remain.

## 16. Documentation taxonomy for an IDP program

### 16.1. Document types

| Document type | Purpose | Core content | Owner |
|---|---|---|---|
| Problem brief | Describe the problem | Personas, pain points, outcomes, baselines | Product/engineering lead |
| Solution-selection guide | Compare options | Requirements, capabilities, options, scorecard, recommendation | Solution/Platform architect |
| Reference architecture | Describe target architecture | Components, boundaries, flows, trust zones | Architecture owner |
| ADR | Record decisions | Context, alternatives, decision, consequences | Decision owner |
| PoC report | Technical evidence | Hypotheses, tests, results, limitations | PoC owner |
| Tool implementation guide | Implementation instructions | Versions, prerequisites, configs, integrations, validation | Tool/component owner |
| Integration guide | Connect systems | APIs/events, identity, data flows, retries | Integration owner |
| Security guide | Configure controls | Identity, policy, secrets, audit, threat mitigation | Security/platform owner |
| Operations runbook | Handle operations | SLOs, alerts, backups, restores, incidents | Service owner |
| Migration/exit guide | Transition or exit tools | Exports, mappings, cutover, rollbacks, decommissioning | Migration owner |

### 16.2. One document can reference many others

A solution-selection guide should link clearly to ADRs, PoC reports, reference architectures, and implementation guides. Links must state their purpose and version applicability; never drop an unexplained list of URLs.

### 16.3. Document ownership

Every document needs an owner/team, audience, purpose, status, last-reviewed date, product/version/architecture applicability, source of truth, related ADRs/guides, and review triggers. Without owners, content turns stale and nobody takes responsibility when instructions fail.

### 16.4. Source of truth

Avoid copying identical configs/version matrices across multiple places. Pick one authoritative location and link or derive from it. If repetition is needed for reader context, keep summaries short and state the authoritative update source.

## 17. When does content belong in a tool-specific implementation guide?

### 17.1. Signs content has crossed out of solution selection

Move content to an implementation guide when it primarily answers:
- Where to install a specific version?
- Which namespaces/service accounts to create?
- Which Helm chart or Terraform module to use?
- What specific environment variables/values are needed?
- How to configure a plugin or provider adapter?
- How to set up certificates, DNS, ingress, and storage?
- Which migration/upgrade commands to run?
- How to troubleshoot product-specific errors?

### 17.2. Signs content still belongs in solution selection

Keep content in the solution guide if it answers:
- Why is this capability needed?
- At which boundary should this capability live?
- Should we use an existing platform or a new product?
- On what trade-offs do two architectures differ?
- Which criteria are must-haves?
- Does the product meet security/scale/operability needs?
- Why choose option A over B?
- Which risks and assumptions must be accepted?
- When should the decision be revisited?

### 17.3. One topic can appear in both places at different depths

Example: identity integration:
- Solution guide: requirements for SSO, workload identity, scoped authorization, audit, and trust boundaries; comparing how options satisfy them.
- Implementation guide: configuring OIDC issuer, client, audience, callbacks, group mappings, token refresh, and test cases on a specific product/version.
- Operations runbook: handling certificate expiry, issuer outages, role sync lag, and credential rotation.

You do not need to strip shared topics entirely from implementation guides; avoid duplicating identical details and stay true to each document's purpose.

### 17.4. Decision-to-implementation handoff

Once a solution is approved, create a handoff package:
- Accepted ADR and scope.
- Selected product/component/version policy.
- Reference architecture.
- Capability-to-component mapping.
- Security and reliability requirements.
- Integration contracts.
- PoC evidence and known limitations.
- Rollout sequence.
- Open risks/assumptions.
- Owners for each implementation guide.
- Acceptance criteria.

This bridges architecture decisions and engineering execution.

## 18. Traceability from requirement to operations

### 18.1. Traceability chain

Every critical requirement should trace: Problem ID, user outcome, requirement/capability, architecture component, product/option, ADR decision, implementation guide, test/acceptance evidence, SLO/operational owner, and KPI/outcome measurement.

### 18.2. Sample traceability matrix

| Requirement | Capability | Decision/ADR | Implementation guide | Evidence |
|---|---|---|---|---|
| Developers find service owners | Catalog discovery | ADR-012 | Catalog integration guide | Search/ownership test |
| Create self-service workspaces | Provisioning | ADR-018 | Provisioning adapter guide | Provision/retry test |
| Guardrailed production deployments | Deployment policy | ADR-021 | Deployment policy guide | Deny/approval test |
| Workloads read scoped secrets | Secret binding | ADR-024 | Workload identity guide | Access boundary test |
| Monitor service reliability | Observability | ADR-027 | Telemetry integration guide | SLO/dashboard check |

IDs and titles are illustrative. Organizations must use consistent identifiers across repositories/knowledge bases.

### 18.3. Checking coverage

Look for requirements lacking architecture components; components lacking owners; product features untraceable to requirements; ADRs lacking evidence; implementation guides missing versions; production capabilities lacking runbooks/SLOs; tests failing to prove must-have requirements; and KPIs failing to measure stated outcomes.

Traceability catches features added simply because a vendor included them rather than to solve actual needs.

## 19. Review, versioning, and decision governance

### 19.1. Reviewing upon meaningful changes

Review the solution guide when:
- Problems/outcomes change.
- Requirements or compliance constraints change.
- Product major versions alter capabilities/APIs.
- Vendors change pricing/support/roadmaps.
- PoC or production evidence disproves assumptions.
- Integration architecture changes.
- Incidents expose unassessed risks.
- Contracts/exit conditions change.

Do not edit the solution guide for every patch version if decision drivers remain unaffected; update the corresponding implementation guide instead.

### 19.2. Versioning by decision state

Track revisions, status, decision dates, owners, and superseding ADRs. When a decision changes, record what changed, new evidence, new alternatives, consequences/migrations, affected services/teams, and how the prior decision was superseded.

### 19.3. Quantifiable review triggers

Examples:
- Active developers exceed license tier thresholds.
- Provisioning success drops below targets across multiple periods.
- Vendor support stops meeting severity commitments.
- Product drops support for mandatory versions/APIs.
- TCO breaches budget thresholds.
- Security findings cannot be remediated within deadlines.
- Exit/export tests fail.
- Custom integration burden exceeds maintenance thresholds.

Thresholds must be set by the organization based on risk rather than copied from sample numbers.

### 19.4. Do not turn old decisions into immutable laws

An ADR records a decision made within a point-in-time context. When context shifts, superseding it may be necessary. Preserve historical rationale to understand why the old choice made sense at the time.

## 20. Content quality and editorial checklists

### 20.1. Solution-selection guide checklist

- [ ] Problem statement does not pre-lock a vendor.
- [ ] Personas and workflows have evidence.
- [ ] Outcomes have baselines/targets.
- [ ] Requirements are prioritized.
- [ ] Constraints and non-goals are stated.
- [ ] Capability map is clear.
- [ ] Architecture boundaries are explained.
- [ ] Alternatives are diverse and share identical scope.
- [ ] Must-have gates are separated from weighted scoring.
- [ ] Scorecard includes evidence and confidence.
- [ ] Trade-offs, assumptions, and risks are clear.
- [ ] TCO includes people/operations/migration/exit.
- [ ] Security/compliance reviews have owners.
- [ ] PoC tests critical hypotheses.
- [ ] Recommendation includes rationale.
- [ ] ADR/decision owner/review triggers are recorded.
- [ ] Migration/rollout/exit plans exist.
- [ ] Links point to implementation guides for the right components/versions.
- [ ] Document does not morph into an installation tutorial.

### 20.2. Tool-specific guide checklist

- [ ] States product, version, and support status.
- [ ] States audience, scope, and prerequisites.
- [ ] States architecture/topology.
- [ ] Provides reproducible installation/config steps.
- [ ] States identity, secrets, and network assumptions.
- [ ] Provides safe sample configs/manifests.
- [ ] Provides tests/validation and expected outputs.
- [ ] Provides rollback/upgrade/backup/restore.
- [ ] Provides troubleshooting and known limitations.
- [ ] Provides owner, support, and review date.
- [ ] Links back to ADR/solution decision.
- [ ] Does not unilaterally make architectural decisions contradicting the ADR.

### 20.3. Link and version applicability checklist

Every link must clarify:
- What question does the target document answer?
- To which product/version does it apply?
- Is it proposed or accepted?
- Which owner maintains it?
- Is there a superseded guide?

When a product version changes, determine which guides require updates and whether the solution decision is impacted.

## 21. Anti-patterns when selecting solutions and writing docs

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Selection doc starts with install commands | Fails to explain why it was chosen | Problem/capabilities/options first |
| Picking a vendor then writing requirements | Confirmation bias | Independent problem statement |
| Comparing products across different categories | Meaningless scorecards | Compare same layer or by integration |
| Scoring without evidence | False precision | Confidence and PoCs |
| Marking all requirements must-have | Zero trade-off clarity | Prioritize must/should/could |
| Ignoring existing tools | Raises costs and fragmentation | Inventory current capabilities |
| Counting licenses only | Incomplete TCO | People, ops, integration, exit |
| PoC turning into production project | Sunk costs and scope creep | Timebox and stop criteria |
| ADR recording only the outcome | Missing rationale | Context/options/consequences |
| Guide mixing configs of multiple versions | Copying wrong settings | Version-specific guides |
| Duplicating tutorials across files | Stale, out-of-sync content | Linking and sources of truth |
| Missing owners/review dates | Outdated docs | Document lifecycle |
| Missing exit strategy | Unmanaged lock-in | Exit tests and portability |
| Unreviewed decisions | Outdated solutions | Triggers and evidence reviews |

### 21.1. Signs solution selection has gone off track

- Readers ask "why use this tool?" yet find only installation steps.
- Scorecards do not trace to requirements.
- PoCs prove only happy paths.
- TCO omits operations.
- Nobody owns the ADR.
- No criteria exist to re-evaluate.
- Tool-specific guides become a dumping ground for unapproved architecture decisions.

## 22. KPIs for evaluating decision and documentation quality

| KPI | Suggested definition | Meaning |
|---|---|---|
| **Requirement traceability coverage** | Must-have requirements with decision/component/test evidence / total must-haves | Decision completeness |
| **Decision lead time** | From accepted problem brief to decision | Decision speed |
| **PoC hypothesis pass rate** | Hypotheses passing with evidence / hypotheses tested | Evidence quality |
| **Decision reversal rate** | Decisions superseded due to flawed assumptions/evidence in period | Decision quality signal |
| **Implementation rework due to unclear decision** | Rework caused by missing rationale/scope | Handoff quality |
| **Guide freshness** | Guides accurate for version/owner/review window / guides in scope | Documentation health |
| **Broken reference rate** | Unresolved links/ADR references / checked references | Knowledge integrity |
| **TCO forecast variance** | Actual lifecycle cost vs estimate | Economic model quality |
| **PoC-to-production conversion** | PoCs selected and reaching pilot/production / completed PoCs | Validation relevance |
| **Must-have gate coverage** | Critical constraints with pass/fail evidence / critical constraints | Risk control |
| **Exit test coverage** | Critical data/config/resources with tested exit procedures / critical items | Portability readiness |
| **Duplicate content rate** | Duplicated guide instructions needing maintenance / total guide content | Documentation maintainability |

Do not optimize decision reversal rate by avoiding changes. Superseding a decision when new evidence emerges can be a sign of healthy governance. Read KPIs alongside context, risk, and learning.

## 23. Roadmap for building a solution-selection practice

1. **Standardize problem briefs:** outcomes, personas, baselines, constraints, and non-goals.
2. **Build capability maps:** separate requirements from product features.
3. **Inventory current state:** toolchains, integrations, ownership, and contracts.
4. **Define options:** build/buy/adopt/compose at identical scope.
5. **Set gates and criteria:** must-haves, weights, evidence, and confidence.
6. **Execute timeboxed PoCs:** test critical risks.
7. **Review architecture/security/operations:** confirm boundaries and accountability.
8. **Calculate TCO/lifecycle:** include people, migration, and exit.
9. **Record ADRs:** decisions, alternatives, consequences, and triggers.
10. **Create handoff packages:** reference architectures and implementation ownership.
11. **Write tool-specific guides:** for approved products/versions.
12. **Pilot and measure outcomes:** reliability, adoption, costs, and developer feedback.
13. **Review periodically/by trigger:** supersede decisions when context changes.

### 23.1. MVP for a single capability

Start with one capability such as the service catalog:
- One-page problem brief.
- 5–8 prioritized requirements.
- Inventory of current solutions.
- 2–3 architecture/product options at the same scope.
- Must-have gates.
- Evidence-backed weighted scorecard.
- PoC for identity, metadata sync, and search.
- ADR with rationale and review triggers.
- One reference architecture.
- One implementation guide for the approved choice.
- One operational owner and review date.

A strong MVP enables stakeholders to decide and engineers to start implementing without guessing rationale.

## 24. Case exercise: choosing how to build an IDP service catalog

**Context:** Rental App has multiple development teams and is standardizing an Internal Developer Platform. Developers need to find services, owners, repositories, dependencies, runbooks, and deployment status. Metadata currently resides across repositories, spreadsheets, and several internal systems. The organization has existing SSO, CI/CD, and observability. Some teams want to adopt a developer portal with a catalog; another group wants to extend the current CMDB; another proposes building a service registry in-house.

Current state:
- The catalog lacks a unified source of truth.
- Owner metadata is missing and stale.
- Teams manually maintain dashboard/runbook links.
- Identity/group mapping is inconsistent.
- CI/CD and repositories do not sync component metadata.
- Custom plugins/entities are needed for specialized domains.
- Nobody is designated to operate the catalog or review data quality.
- No exit plan exists if changing products.
- One proposal already contains a portal installation tutorial without any decision record.

### Practical requirements

1. **Problem statement:** write the problem without mentioning vendors.
2. **Personas/workflows:** identify what developers, service owners, SREs, and platform engineers look up.
3. **Outcomes:** pick baselines/targets for ownership coverage, search success, and metadata freshness.
4. **Capability map:** list catalog, ownership, discovery, integrations, lifecycle, and audit.
5. **Options:** compare extending CMDB, adopting a portal/catalog product, and building a focused registry.
6. **Must-have gates:** SSO, access controls, API/export, metadata ownership, and support.
7. **Scorecard:** set weights for capability fit, integration, operations, security, DX, TCO, and exit.
8. **PoC:** test syncing repositories, team directory, CI/CD status, and observability links.
9. **Architecture:** assign systems of record for owners, repos, deployments, and docs.
10. **Security:** test tenant/team visibility, admin roles, and audit.
11. **TCO:** include hosting/licensing, integration, maintenance, migration, and exit.
12. **ADR:** document the chosen option, alternatives, rationale, limitations, and review triggers.
13. **Handoff:** identify implementation guides needed for the product/version.
14. **Pilot:** onboard one domain and measure adoption/data quality.
15. **Exit:** simulate exporting metadata and moving to another catalog.

### Suggested solution approach

The problem statement should center on developers being unable to find reliable service ownership and operational context. The capability map must separate discovery, metadata ownership, integration, lifecycle, and governance. Do not treat the portal/catalog as the authoritative source for all attributes; define owners and systems of record for teams, repositories, deployments, and runtimes.

Shortlist three options in the same category and check must-haves before scoring. The PoC should test identity, group mapping, sync, stale data, plugins/APIs, and exports. If the selected product is solely a portal, provisioning and deployment can remain in existing systems; the architecture must illustrate that boundary.

The ADR captures rationale and known limitations. Only after the decision is approved should implementation guides detail versions, deployment topology, plugins/configs, identity integration, validation, and upgrades. Pilot with one domain involving service owners and feedback. Evaluate exit via exportable data that re-imports while preserving ownership relationships.

### Evaluation criteria

| Criterion | Passing standard |
|---|---|
| Problem | Does not lock into a vendor prior to analysis |
| Capability | Separates discovery/ownership/integration/lifecycle |
| Options | Compares alternatives at identical scope |
| Evidence | PoC verifies critical assumptions |
| Architecture | Sources of truth and boundaries are clear |
| Security | Identity, authorization, audit have tests |
| Economics | Includes lifecycle TCO and exit costs |
| Decision | ADR includes rationale and consequences |
| Handoff | Implementation guides are clearly assigned |
| Outcome | Pilot has baselines and success metrics |

## 25. Self-check questions

1. What questions does a solution-selection guide answer?
2. What questions does a tool-specific implementation guide answer?
3. Why should a solution guide not open with installation commands?
4. How does a problem statement differ from a solution proposal?
5. How do the problem, capability, architecture, product, implementation, and operations layers differ?
6. Why should a capability map be built before a product shortlist?
7. How does a must-have gate differ from a weighted score?
8. What trade-offs distinguish build, buy, adopt, and compose?
9. Why are products within the same category easier to compare?
10. What evidence and confidence does a scorecard require?
11. What does sensitivity analysis help uncover?
12. Which hypotheses should a PoC test first?
13. How does a PoC differ from a production pilot?
14. How should an ADR capture context, alternatives, and consequences?
15. Why should an ADR not contain an installation manual?
16. What costs must TCO include beyond licensing?
17. How should systems of record be defined?
18. Which attributes must an integration contract specify?
19. What evidence do security/compliance gates require?
20. How can lock-in hide in schemas, workflows, and operating models?
21. What should an exit test verify?
22. When should content move to a tool-specific guide?
23. How do you avoid duplicate content and broken references?
24. How does a traceability matrix uncover requirement gaps?
25. Which triggers require reviewing or superseding an ADR?

## Reference Glossary

| Term | Meaning |
|---|---|
| **Solution selection** | Process of evaluating and choosing an option to solve a problem |
| **Implementation guide** | Documentation for deploying/configuring a specific product or component |
| **Problem statement** | Description of the problem and affected people |
| **Capability map** | Map of capabilities the system must provide |
| **Reference architecture** | Reference design describing components and boundaries |
| **Build vs buy** | Comparing in-house development against buying/renting a solution |
| **Adopt** | Using an existing solution, typically open source or internal |
| **Compose** | Combining multiple tools into one solution |
| **Scorecard** | Table of criteria and evaluation scores across alternatives |
| **Must-have gate** | Mandatory condition for an option to remain under consideration |
| **PoC** | Proof of concept testing technical hypotheses |
| **Pilot** | Trialing a solution with real users/workloads within bounded scope |
| **ADR** | Architecture Decision Record documenting architectural decisions |
| **TCO** | Total Cost of Ownership across the full lifecycle |
| **System of record** | Authoritative data source for a given type of information |
| **Vendor lock-in** | Dependency on a product/vendor making replacement difficult or costly |
| **Portability** | Ability to move data/configs/workloads to another environment |
| **Exit strategy** | Plan to leave a product and transition to another option |
| **Traceability** | Ability to trace from requirement to decision, implementation, and evidence |
| **Decision driver** | Criterion exerting major influence over a decision |
| **Review trigger** | Condition prompting re-evaluation of a decision |
| **Deprecation** | Notice ending recommendation or support for a version/capability |
| **Handoff package** | Set of materials transferring a decision to the implementation team |
| **Documentation taxonomy** | System for classifying and organizing document types |

## Conclusion

**Defining boundaries with tool-specific deep-dive implementation guides** enables an IDP program to make decisions grounded in problems, capabilities, architecture, evidence, and lifecycle. A solution-selection guide explains why an option fits, which alternatives were weighed, and which trade-offs were accepted. A tool-specific implementation guide instructs engineers on deploying, integrating, testing, and operating the approved product/version.

The two document types connect via ADRs, reference architectures, PoC evidence, and traceability matrices. When requirements or architecture shift, review the decision; when product versions or configs change, update the implementation guide. For **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, clear boundaries prevent picking tools around tutorials, cut duplicate content, clarify ownership, and ensure developers have both the rationale behind choices and concrete instructions to deploy them accurately.
