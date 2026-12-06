# Evaluating Total Cost, Complexity, and Vendor Lock-In Risks

When choosing a container orchestration platform, an infrastructure pricing sheet only shows part of the cost. One platform may have low server bills yet require many operations engineers; another may reduce administration effort yet charge per request, traffic volume, or proprietary services. A sound decision examines total cost of ownership, lifecycle complexity, and the ability to switch when needs change together.

Within the scope of DEVOPS_ORCHESTRATION_FUNDAMENTALS, common choices include self-managed Kubernetes on VMs or bare-metal servers, provider-managed Kubernetes, and PaaS or serverless application platforms. All of these options can run containerized workloads, yet they divide responsibility, control, and costs differently.

## Learning Objectives

After this lesson, learners can:

- Build a Total Cost of Ownership (TCO) model for a platform over a defined time horizon.
- Identify technical, operational, and organizational complexity arising during deployment, scaling, and incident response.
- Analyze vendor lock-in points and estimate cost, time, and risk when exiting a platform.
- Compare options under consistent assumptions and make an evidence-based decision.

## 1. Three Dimensions to Evaluate Together

**Total cost** answers how many resources a platform consumes across its full usage lifespan. **Complexity** indicates how much knowledge, process, and tooling the team must maintain to run the platform safely. **Vendor lock-in** indicates how difficult it will be for the organization to switch providers, move to another platform, or self-operate.

These three dimensions are closely intertwined. Managed services can shrink the list of tasks you operate yourself, while raising service fees and reliance on proprietary APIs. Self-management can increase control and component choice, while making the organization own upgrades, security, availability, and on-call operations. No option is universally cheapest or simplest for every workload.

When evaluating, separate two categories of conditions:

- **Mandatory requirements:** data storage location, compliance regulations, security requirements, availability, latency, network connectivity, or technical constraints the platform must satisfy. Options failing mandatory requirements must be removed from consideration.
- **Trade-off criteria:** TCO, autonomy, deployment speed, complexity, scalability, and exit cost. These criteria are compared among the remaining compliant options.

## 2. Evaluating Total Cost of Ownership

TCO is the sum of direct and indirect costs to onboard, operate, modify, and retire a platform over a given timeframe. Use the same horizon for every option—typically 3 to 5 years—and explicitly record assumptions on load, number of environments, availability targets, data growth, and staffing.

A general model:

```text
TCO = Initial setup cost
    + Recurring infrastructure and service costs
    + Operational staffing cost
    + Security, observability, and integration costs
    + Change, training, and migration costs
    + Platform exit cost
    - Identifiable salvage/recovery value
```

Not every organization can convert every factor into exact monetary figures. When figures are unavailable, document estimates, ranges, and who is responsible for validating them. Do not use false precision to mask uncertain assumptions.

### 2.1. Cost Items Frequently Overlooked

| Cost category | Items to include |
|---|---|
| Compute | CPU, RAM, GPU, spare nodes, idle resources, and capacity reserved for upgrades |
| Storage | Volumes, snapshots, backups, multi-zone replicas, IOPS, growth over time, and retrieval fees |
| Networking | Load balancers, public IPs, NAT, cross-region links, internet egress traffic, and cross-zone traffic |
| Platform | Control-plane fees, cluster management fees, licenses, registries, service meshes, or add-on features |
| Staffing | Design, implementation, on-call rotations, upgrades, patching, incident handling, cost optimization, and capacity management |
| Security and observability | IAM, secret management, image scanning, audit logs, metrics, tracing, log retention, and alerting tools |
| Integrations | CI/CD, DNS, identity systems, ticketing, backups, data systems, and internal tools |
| Transition | Training, rewriting pipelines, data migration, compatibility testing, and parallel-run periods |
| Platform exit | Data export, replacing APIs, workload migration, contract termination, and maintaining systems during transition |

Staffing is often a substantial expense easily hidden in existing budgets. If a team spends two days every week upgrading clusters and handling incidents, that time remains a platform cost even though it never appears on a cloud invoice. Also include the opportunity cost of engineers spending time on operations rather than product development.

### 2.2. Standardizing Assumptions Before Comparing

A fair comparison requires all options to serve the same workloads at the same service level. Before building a table, align on:

- Number of services, clusters, and environments such as development, staging, and production.
- Average load, peak load, growth rate, and expected resource utilization.
- SLO, RTO, RPO targets, replica counts, and multi-zone deployment requirements.
- Data volume, log retention periods, backups, and outbound network traffic.
- Support scope, on-call hours, compliance requirements, and responsibility splits between application and platform teams.
- TCO horizon, assumed price inflation, and labor cost conversion rates.

Lower unit prices do not guarantee lower TCO. For instance, cheap nodes may require running spare headroom for fault tolerance; cheap storage may carry high retrieval fees; a per-request service may look cheap at current load yet climb sharply as traffic grows. Model at least three scenarios: baseline load, growth load, and peak load or unexpected spikes.

### 2.3. Three-Year TCO Calculation Example

Suppose a team needs to run containerized services with identical load, backup requirements, and availability targets. The team is evaluating three options: self-managed Kubernetes, managed Kubernetes, and PaaS. The table below uses illustrative numbers to show how to structure the model; units are millions of VND over three years, not provider pricing.

| 3-year line item | Self-managed Kubernetes | Managed Kubernetes | PaaS |
|---|---:|---:|---:|
| Compute, storage, and networking | 600 | 600 | 480 |
| Licenses, management fees, or platform fees | 90 | 150 | 300 |
| Internal operational staffing | 720 | 360 | 240 |
| Security, observability, and integrations | 180 | 150 | 120 |
| Initial migration and training | 120 | 90 | 60 |
| Estimated platform exit cost | 60 | 120 | 240 |
| **Estimated TCO** | **1,770** | **1,470** | **1,440** |

In this example, PaaS has the lowest estimated TCO, yet is only 30 million VND lower than managed Kubernetes over three years. That small difference likely falls within estimation error. PaaS also carries a higher exit cost because it may use proprietary APIs, data services, and deployment mechanisms. Self-managed Kubernetes carries higher staffing cost because the team owns more control-plane components and the cluster lifecycle.

Do not conclude from this table that PaaS is always best. If the team has Kubernetes operational skills, needs deep customization, or wants control over workloads, managed Kubernetes can be a balanced choice. If applications are simple, fast time-to-market matters, and deep infrastructure control is unneeded, PaaS may deliver value exceeding the TCO gap. If compliance or architecture mandates self-management, self-managed Kubernetes may be viable despite higher cost.

### 2.4. Measuring Cost Against Workload Value

Platform-wide TCO helps with budgeting, yet does not reveal which workloads consume the most resources. Add unit economics metrics:

- Cost per request or per thousand successful requests.
- Cost per completed business transaction.
- Cost per environment hour or per user group.
- Cost per GB of data stored and backed up per month.
- Cost per workload meeting its SLO.

Unit metrics must accompany service quality. Cutting costs by reducing replicas, skipping backups, or shortening log retention can degrade reliability. The goal is lowering cost for the same service level, or clearly understanding the incremental cost of achieving higher service levels.

## 3. Evaluating Complexity

Complexity is not just the box count in an architecture diagram. It reflects the amount of knowledge, manual steps, coordination, and decisions the team must sustain to keep the system stable.

### 3.1. Four Sources of Complexity

**Technical complexity** covers abstraction layers, APIs, workload types, networking, storage, identity mechanisms, and integrations. A cluster packed with CRDs, admission controllers, service meshes, and operators can solve specialized problems, while also increasing the number of components to understand and upgrade.

**Operational complexity** covers installation, upgrades, security patching, backups, recovery, capacity management, incident response, observability, and on-call rotations. Ask who is accountable when a node disconnects, the control plane fails, a certificate expires, or a new release changes behavior.

**Organizational complexity** emerges when multiple teams co-own the platform. Unclear boundaries leave application teams waiting on infrastructure teams, while infrastructure teams lack visibility into workload impacts. Define self-service boundaries, change workflows, support tiers, and on-call ownership.

**Development and delivery complexity** covers the time developers spend provisioning environments, shipping releases, reading logs, rolling back versions, and reproducing incidents. A powerful platform requiring many manual steps can slow down every team using it.

### 3.2. Questions to Assess Complexity

| Topic | Evaluation question |
|---|---|
| Skills | Does the team already have experience with this platform and tooling? How much training is needed? |
| Operations | To what degree can installation, upgrades, backups, and recovery be automated? |
| Incidents | Are metrics, logs, traces, and access permissions sufficient to find root causes? |
| Integrations | How many external systems must connect, and who maintains each connection? |
| Development | How long does it take a new developer to deploy a service safely? |
| Scale | Does growing the number of clusters, regions, or teams increase process complexity exponentially? |
| Governance | Who approves changes, manages permissions, and owns incidents? |

You can score each criterion on a 1–5 scale, where 1 is low complexity and 5 is very high complexity. Scores are meaningful only alongside evidence—such as manual step counts, upgrade durations, integrated system counts, or on-call hours. Avoid scoring from gut feelings that a platform is "easy to use." When putting this score into a matrix where higher is better, invert the scale via `favorability score = 6 - complexity score`.

## 4. Analyzing Vendor Lock-In Risks

Vendor lock-in occurs when the cost, time, or risk to leave a platform rises sharply because applications, data, workflows, or skills have become tightly coupled to platform-specific characteristics.

Dependency is not inherently bad. A managed database service can save substantial effort on backups, upgrades, and high availability. What matters is whether the organization understands the value gained, switching costs, and contingency plans if commercial or technical conditions change.

### 4.1. Common Forms of Lock-In

1. **APIs and control plane:** workloads rely on CRDs, operators, schedulers, autoscalers, or extensions exclusive to one platform.
2. **Data services:** applications depend on proprietary APIs for databases, message queues, object storage, caches, or analytics services.
3. **Identity and security:** access relies on proprietary IAM, secret managers, network policies, or specialized encryption mechanisms.
4. **Deployment and automation:** pipelines, templates, policies, IaC setups, or release workflows call provider-specific APIs directly.
5. **Observability and operations:** dashboards, alerts, log formats, tracing, or admin consoles are hard to export and reuse elsewhere.
6. **Data and gravity:** large datasets, backups, replicas, and egress traffic inflate migration time or cost.
7. **Commercial and ecosystem:** long-term contracts, committed spend, licenses, quotas, deployment regions, and support availability.

### 4.2. Assessing Exit Capability

For each dependency point, document:

- Which component depends on it and which workloads are affected.
- Whether standard alternatives exist for the API, data format, or protocol.
- Whether full data export and integrity verification are possible.
- How much configuration, pipeline, and integration code must be rewritten.
- Parallel-run duration, acceptable downtime, and cutover sequence.
- Egress fees, remaining license commitments, migration support, and staffing needed.
- Who owns the exit plan and what evidence demonstrates feasibility.

Maintain a dependency register with fields: component, provider, dependency type, criticality, fallback option, estimated exit cost, and owner. Classify workload impact: low if replaceable via standard configuration; medium if adapters or pipelines must change; high if application logic must change or large data volumes must move.

### 4.3. Portability Does Not Come from Containers Alone

Packaging an application as an OCI image enables moving images across compatible runtimes, yet does not guarantee the entire application moves easily. Applications can still depend on load balancers, storage classes, DNS, IAM, databases, queues, secret managers, or proprietary provider APIs.

Common ways to reduce lock-in include:

- Using standard Kubernetes APIs and image formats when they meet requirements.
- Placing adapter layers around proprietary services so business logic does not call provider APIs directly everywhere.
- Managing infrastructure as code and storing configurations in version control.
- Preferring protocols and data formats that can be exported, imported, and verified independently.
- Standardizing telemetry with common interfaces such as OpenTelemetry where appropriate.
- Maintaining backups restorable in another environment, and testing restore procedures.
- Recording migration procedures and exit cost estimates in contracts or architecture records.

Do not pursue absolute portability at any cost. Avoiding every specialized service can force the team to build and operate too many components in-house. Explicitly decide where to accept dependency because service value exceeds projected exit cost, and where to preserve high substitutability due to major business risk.

## 5. Comparison and Decision Process

Use the following process for a platform selection decision:

1. **Define workloads and constraints.** Describe applications, data, load, SLOs, compliance needs, current skills, and lifespan.
2. **Shortlist viable options.** E.g., self-managed Kubernetes, managed Kubernetes, and PaaS. Eliminate options failing mandatory requirements.
3. **Standardize assumptions.** Apply identical horizon, load, environment counts, availability targets, backup policies, and support scope.
4. **Model TCO.** Separate upfront, recurring, staffing, integration, change, and exit costs. Model low, baseline, and high load scenarios.
5. **Assess complexity.** Score skills, operations, incidents, integrations, development, and governance; document evidence for each score.
6. **Map dependencies.** Identify proprietary APIs and services, data export costs, rewrite scope, and transition timelines.
7. **Test representative workloads.** Verify commit-to-production flow, scaling, observability, backups, restores, and redeploying to another environment if needed.
8. **Record decision and review triggers.** State selection rationale, key assumptions, accepted risks, owners, and signals triggering re-evaluation.

### 5.1. Weighted Evaluation Matrix

For options passing mandatory requirements, teams can use a scoring matrix to clarify priorities. The illustrative weights below are a starting point; adjust them to organizational goals.

| Criterion | Illustrative weight | Key question |
|---|---:|---|
| TCO over evaluation horizon | 30% | What is total cost and sensitivity to load, staffing, and egress traffic? |
| Operational complexity | 25% | Can the team deploy, upgrade, observe, and recover reliably? |
| Lock-in and exit cost | 20% | Can workloads and data move within an acceptable timeframe? |
| Security and reliability | 15% | Does the platform meet control, backup, recovery, and SLO needs? |
| Fit and extensibility | 10% | Does the platform support architecture, skills, and growth plans? |

Score 1–5 and define score direction clearly. For TCO, 5 can represent low cost with low variance; for complexity, 5 represents ease of operations; for lock-in, 5 represents easy replacement and low exit cost. Total score can be computed as the weighted sum of criterion scores.

```text
Total score = Σ (criterion score × criterion weight)

Example: TCO 4 × 30%
       + Operations 3 × 25%
       + Platform exit 2 × 20%
       + Security and reliability 4 × 15%
       + Fit 4 × 10%
       = 3.35 / 5
```

Total scores must never obscure critical risks. An option with a high average score that fails mandatory data residency or RPO requirements remains unsuitable. Present scores alongside assumptions, data confidence, and non-quantifiable risks.

### 5.2. Testing via Proof of Concept

A Proof of Concept (PoC) should test a representative workload, not just an overly trivial sample app. A useful PoC can perform:

- Deploying the app through the pipeline and recreating the environment from source.
- Increasing load, scaling replicas or nodes, then measuring response times and costs.
- Simulating node loss, network failures, or a failing dependency.
- Collecting metrics, logs, and traces; testing incident root-cause investigation.
- Backing up and restoring data, confirming actual RPO and RTO.
- Exporting required configurations and data, and testing deployment in the intended target environment.

Record execution time, manual steps, encountered errors, support needed, and incurred charges. PoC results serve as evidence to calibrate the TCO model and complexity scores.

## 6. Illustrative Scenario

A product group has eight containerized services, a small platform team, and seasonal scaling demands. The group needs fast delivery while maintaining backups, centralized observability, and service recovery. All three options meet minimum technical requirements.

Three-year modeling shows PaaS has the lowest TCO, though only slightly below managed Kubernetes. The group discovers several PaaS services use proprietary data APIs; exiting the platform would require migrating data and rewriting integrations. Self-managed Kubernetes preserves higher control, yet the team lacks sufficient on-call capacity and time for control-plane upgrades.

The group may choose managed Kubernetes if it needs the Kubernetes API, wants control over workload packaging and deployment, and wants to reduce control-plane administration. It may choose PaaS if launch speed takes priority, applications fit the platform model, and estimated exit costs are acceptable. Self-managed Kubernetes should only be chosen when extra control solves a specific requirement critical enough to justify operational costs.

The decision must include review triggers—for example, when PaaS costs cross an agreed threshold, proprietary data services become a bottleneck, workloads must run in another environment, or the team builds sufficient Kubernetes operational capability.

## 7. Common Mistakes

- **Comparing only compute prices.** This omits staffing, networking, storage, observability, backups, and data transfer fees.
- **Using inconsistent load assumptions.** An option running fewer replicas or lacking redundancy looks cheaper while delivering lower service levels.
- **Treating engineering time as free.** On-call duties, upgrades, and incident response still consume budget and engineering capacity.
- **Equating containers with portability.** Images may be portable while data, IAM, networking, and platform services remain coupled.
- **Scoring without evidence.** Scores lacking assumptions and clear criteria easily turn into subjective opinions.
- **Ignoring exit costs.** A platform cheap at startup can generate major switching costs later.
- **Optimizing for a single workload.** Platforms must be evaluated across the real workload portfolio and growth needs.
- **Trying to avoid all dependencies.** Building every component in-house can raise cost and complexity beyond the value portability provides.

## 8. Conclusion

Platform selection is a decision about total cost and responsibility over the full lifecycle. TCO must include infrastructure, services, staffing, security, integrations, transitions, and platform exit. Complexity must be tested against actual tasks the team must execute. Lock-in risk must be described per API, service, data store, and workflow that could hinder migration.

A sound decision states which workloads are supported, which assumptions apply, which risks are accepted, and when to revisit. Cost models, evaluation matrices, and PoCs turn platform selection into a verifiable, updatable decision.

## 9. Self-Check Questions

1. Why does low compute pricing not equal low TCO?
2. List three indirect costs often overlooked when comparing self-managed Kubernetes and managed Kubernetes.
3. Why is using OCI images insufficient to guarantee an application can move to another provider?
4. When can an organization reasonably accept lock-in to a provider's proprietary data service?
5. If two options have nearly equal TCO, which factors can decide the choice?

## 10. Hands-On Exercise

Pick a containerized workload your team operates or a hypothetical application. Compare three deployment options: self-managed Kubernetes, managed Kubernetes, and PaaS.

1. Describe load, environment counts, SLOs, backups, network traffic, and evaluation horizon.
2. Build a three-year TCO table, citing data sources and assumptions for each line item.
3. Score complexity across technical, operational, organizational, and developer experience dimensions; provide evidence for each score.
4. List at least five dependency points and estimate the method, time, and cost to replace them.
5. Create a weighted matrix, define mandatory constraints, and write a brief decision record stating the chosen option, rationale, accepted risks, and review triggers.

When presenting results, explain decision sensitivity: if load doubles, staffing costs rise, or the provider changes prices, does the conclusion still hold?
