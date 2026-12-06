# Comparing Self-Management Levels, Observability, and Team Requirements

## Lesson Objectives

In a container orchestration system, platform choice determines how far a team can customize and control the stack, which components they must stay on call for, and whether they have enough data to explain incidents. A suitable platform must satisfy workload requirements while matching the organization's real operational capacity.

After this lesson, learners can:

- Distinguish self-managed Kubernetes, managed Kubernetes, serverless container platforms, and internal developer platforms.
- Identify remaining operational responsibilities on the team's side when using each platform type.
- Evaluate observability across metrics, logs, traces, events, and visibility into system layers.
- Match workload requirements against team skills, on-call workflows, and staffing resources.
- Justify platform choices based on total cost, risk, level of control, and long-term evolution.

## 1. Three Axes to Evaluate

### Level of Self-Management

The level of self-management reflects the share of work an organization must design, deploy, update, secure, and recover itself. Greater control typically brings greater operational responsibility. Conversely, managed services can reduce work on the control plane or servers, yet the team remains responsible for applications, data, access configuration, resource limits, and how workloads interact with the platform.

Therefore, do not ask only "should we use Kubernetes or not?". Ask specifically who manages the API server, etcd, nodes, networking, storage, versions, certificates, backups, and extension components. Provider service scope can vary across products and service tiers.

### Observability

Observability is the ability to infer a system's internal state from the data it emits. A dashboard filled with charts is not necessarily enough. When a request slows down or a Pod restarts repeatedly, the team must trace the problem across the application, workload, node, network, storage, and relevant orchestration components.

Observability depends on at least four factors:

- **Data coverage:** whether metrics, logs, traces, and events exist across required layers.
- **Granularity:** whether data carries enough labels, timestamps, identifiers, and context to isolate issues.
- **Access rights:** whether the team can view control-plane, node, audit, and platform data or only application-level figures.
- **Actionability:** whether alerts tie to SLOs, runbooks, and owners rather than simply generating noise.

### Team Requirements

Operational capability is not just engineer headcount. You must account for Kubernetes and Linux skills, networking, storage, security, automation, observability, change management, on-call rotations, and out-of-hours incident handling. A platform demanding heavy control without clear ownership can introduce more risk than technical benefit.

## 2. Common Platform Models

### Self-Managed Kubernetes

The team deploys and operates most or all of the Kubernetes cluster, typically on organization-managed physical servers or virtual machines. The team can choose versions, control-plane configuration, CNI, CSI, network policies, storage mechanisms, and observability tooling as needed.

In return, the organization owns control-plane availability, etcd, certificates, upgrades, patching, node security, backups and recovery, as well as networking and storage integration. This model fits when deep control is needed, infrastructure or data sovereignty constraints exist, and the team has sufficient capacity for continuous operations.

### Managed Kubernetes

The cloud provider manages part of the cluster, typically covering the control plane and availability of certain platform components. The team still manages workloads, access controls, network and storage configuration, security policies, resource limits, add-ons, and upgrade workflows within the selected service scope.

Different products may manage nodes differently. Some provide customer-configured node groups; others offer automated modes managing most workload-execution infrastructure. Read the responsibility matrix and service terms carefully instead of assuming "managed" means the provider owns the entire cluster.

This model typically balances access to Kubernetes APIs and ecosystem against reducing control-plane operational burden. It fits teams that need Kubernetes without building the entire orchestration infrastructure layer themselves.

### Managed or Serverless Container Platforms

Users deploy containers or applications through a higher-level abstraction interface. The provider typically manages servers, schedulers, and most infrastructure lifecycles. Teams focus on images, application configuration, resources, service connectivity, identity, and deployment policies.

This model reduces the number of components operated directly and can suit stateless services, fluctuating loads, or workloads needing no deep node access. In return, users have less control over low-level configuration. Capabilities such as running node-wide daemons, customizing CNI, host access, certain volume types, or specialized workloads may be restricted.

Observability typically centers on service-level logs, metrics, and status. If deep diagnostics at the node or control-plane layer are needed, verify whether the platform exposes that data.

### Internal Developer Platform

An internal developer platform (IDP) is a layer of internal tools and workflows helping development teams create, deploy, and operate services along standardized paths. An IDP may provide project templates, service catalogs, environment provisioning, deployments, access control, observability, and cost tracking.

An IDP does not necessarily replace Kubernetes or a container platform. It can sit atop self-managed Kubernetes, managed Kubernetes, or multiple environments. An IDP's value lies in reducing divergence across teams and enabling developer self-service within safe guardrails. However, building and maintaining an IDP requires a platform engineering team with clear accountability; if internal workflows grow overly complex, the IDP itself can become a new operational burden.

### High-Level Comparison

| Model | Organization's self-management level | Typical observability | Required team capabilities |
|---|---|---|---|
| Self-managed Kubernetes | High; organization owns nearly the entire cluster and infrastructure integrations | Deep observability possible if full telemetry is deployed and maintained; gaps easily arise without investment | Kubernetes, Linux, networking, storage, security, automation, and on-call operations |
| Managed Kubernetes | Moderate; provider manages part of control plane or nodes depending on service | Usually has built-in platform telemetry; control-plane and node visibility depend on provider | Operating workloads, IAM, networking, storage, upgrades, and troubleshooting on Kubernetes |
| Managed container/serverless | Lower at infrastructure layer; provider handles most servers and orchestration | Usually good at service and application level; low-level data may be limited | Packaging apps, configuration, security, service connectivity, and application observability |
| Internal IDP | Depends on underlying platform; organization defines developer experience and rules | Can unify data across systems if properly designed and integrated | Platform engineering team, internal product thinking, automation, and supporting user teams |

This table describes general tendencies. Specific services can differ significantly depending on configuration, service tier, access permissions, and organizational deployment.

## 3. Clarifying Operational Responsibilities

When comparing platforms, list components and specify who is responsible for designing, changing, monitoring, and recovering each. Example:

| Item | Self-managed Kubernetes | Managed Kubernetes | Managed container/serverless |
|---|---|---|---|
| Control plane and cluster state store | Organization deploys, monitors, backs up, and recovers | Provider typically manages part or all of control plane per service | Provider typically manages; customers have little or no direct access |
| Nodes and container runtime | Organization provisions, patches, upgrades, and replaces | Managed by customer, provider, or shared | Usually provider-managed |
| Networking and storage | Organization selects, integrates, and operates CNI, CSI, related infra | Provider supplies base services; customer configures and manages workload usage | Uses platform-supported networking/storage interfaces; lower customizability |
| Workloads and application data | Application team responsible | Application team responsible | Application team responsible |
| Identity, authorization, and policies | Organization designs and operates end-to-end | Shared between provider IAM and in-cluster permissions | Uses service-provided identity and policy mechanisms |
| Telemetry and incident response | Organization builds pipelines and runs full-stack on-call | Shared data and responsibilities along service boundaries | Focuses on apps and service-provided observability interfaces |

Your actual matrix must rely on provider documentation and service agreements. For each item, record the executor, approver, alert destination, support hours, and recovery steps. If no owner can be identified for a component, that is an operational gap to address before onboarding critical workloads.

## 4. Evaluating Observability

A container orchestration system has multiple layers. Telemetry must correlate across these layers so operations teams find root causes rather than seeing only final symptoms.

| Data type | Question it answers | Examples in container environments |
|---|---|---|
| Metrics | How are resources or services changing? | Node/Pod CPU and memory, restart counts, request latency, error rates, queues, volume usage |
| Logs | What did a component record at a point in time? | Application logs, runtime logs, system component logs, audit logs if provided |
| Traces | Which components did a request traverse and where did it slow down? | Time spent at gateway, service, database, or dependent service calls |
| Events | What actions or events did the orchestrator perform or record? | Unschedulable Pod, image pull failure, probe failure, volume mount error |

For Kubernetes, examine at least the following layers:

1. **Application:** request rate, error rate, latency, dependency status, and per-request traces.
2. **Workload:** Deployment/StatefulSet status, desired vs. actual replicas, rollouts, restarts, probes, and autoscaling.
3. **Node and runtime:** CPU, memory, disk utilization, node conditions, resource pressure, and runtime errors.
4. **Networking and storage:** DNS errors, connectivity, latency, packet loss where available, volume status, capacity, and mount errors.
5. **Control plane and security:** API health, scheduling errors, audits, config changes, and access permissions; visibility depends on the service model.

OpenTelemetry can standardize emitting and shipping application telemetry; Prometheus and Grafana are common examples for metrics collection and visualization. These are implementation choices, not mandatory prerequisites. Choose tools based on integration, storage cost, access permissions, security requirements, and team maintainability.

Before accepting a platform, walk through these scenarios:

- When latency increases, can you tell whether the request slowed in the application, network, storage, or a dependent service?
- When a Pod fails to run, can you find the cause from events, scheduling, images, resources, or volumes?
- When a node disconnects, does the team receive an alert and identify affected workloads?
- Can a deployment be correlated with changes in errors, latency, and resource utilization?
- Who receives alerts, where are runbooks located, and is required data available during incident response?

If you only have application-level dashboards without enough data to distinguish application bugs from platform failures, observability does not yet meet operational requirements.

## 5. Matching Against Team Capabilities

Evaluate current capabilities against actual work required, rather than choosing a platform by name recognition or popularity.

| Capability | Self-managed Kubernetes | Managed Kubernetes | Managed container/serverless |
|---|---|---|---|
| Linux, runtime, and node administration | Deep and frequent need | Enough to diagnose workloads/nodes within granted access | Mainly understanding runtime limits and app configuration |
| Networking and storage | Ability to design, integrate, and debug across layers | Configuring networking, volumes, and handling customer responsibilities | Understanding connectivity models, storage, and service limits |
| Kubernetes and scheduling | Deep understanding of control plane, scheduler, and add-ons | Understanding APIs, workloads, scheduling, and service cluster management | May not need Kubernetes directly; understand platform deployment model |
| Security and authorization | Organization owns end-to-end design | Combining provider IAM with in-cluster permissions | Managing service identities, secrets, configs, and policies |
| Observability and incident on-call | Building pipelines and runbooks for full stack | Observing both provider boundaries and workloads | Application telemetry, service limit checks, and provider support workflows |

Beyond technical skills, inspect the ownership model:

- Are there owners for the platform and owners for each service?
- Are on-call schedules, incident intake channels, runbooks, and escalation paths established?
- Are time and budget allocated for upgrades, patching, recovery drills, and alert tuning?
- If a key engineer goes on leave or leaves the team, can someone else take over?
- Can development teams self-deploy via standard pipelines without manual requests for every change?

A small team can still operate critical workloads on managed Kubernetes if responsibilities are clearly bounded, the service offers adequate support, and on-call processes are realistic. Conversely, serverless services do not automatically solve application design, security, data, or incident handling challenges.

## 6. Decision Framework

Start from workload requirements, then evaluate candidate platforms against the same criteria set. Common criteria include:

| Criterion | Questions to answer |
|---|---|
| Level of control | Are node access, custom networking, storage drivers, schedulers, CRDs, or node-level daemons required? |
| Infrastructure and data constraints | Must workloads run on-premises, in private networks, air-gapped environments, or specific data regions? |
| Observability | Can data across required layers be viewed, exported to existing telemetry systems, and retained long enough? |
| Reliability | Are availability, recovery, backup, disaster recovery, and support response requirements met? |
| Team capability | Are skills, on-call staff, processes, and time sufficient to operate remaining responsibilities? |
| Development velocity | Can developers spin up environments, deploy, and roll back repeatably? |
| Total cost | What is total cost across infrastructure, licenses, telemetry, support, staffing, on-call, and opportunity cost? |
| Adaptability | Can workloads and data move if requirements or providers change? |

You can score each option from 1–5, where 1 is poor fit and 5 is strong fit. Assign criterion weights per workload priority, then compute:

`Option score = sum (criterion weight × platform fulfillment score)`

Scores clarify assumptions and enforce consistent comparison, yet do not replace mandatory constraints. For example, if data must stay in a specific region, a platform failing that requirement must be eliminated regardless of a high total score elsewhere. Also record the evidence behind each score: service docs, tests, quotes, drill results, or verified team skills.

A practical selection process can follow these steps:

1. **Describe workloads:** application types, data state, load levels, scaling profiles, latency needs, availability, and external dependencies.
2. **Define mandatory constraints:** data residency, security requirements, infrastructure access, specialized workload support, and budget caps.
3. **Build a responsibility matrix:** define who manages each component and who responds when it fails.
4. **Verify observability:** deploy a representative service, inject controlled faults, and confirm the team can diagnose root causes from actual telemetry.
5. **Practice operations:** test rollouts, rollbacks, autoscaling, node losses, volume errors, quota exhaustion, and incident recovery within platform-supported bounds.
6. **Calculate total cost:** include build effort, maintenance, on-call, support, telemetry storage, and migration costs.
7. **Record the decision:** state the chosen option, rejected options, assumptions, risks, owners, and review triggers.

## 7. Choosing a Platform by Scenario

### Small Team, Stateless Workloads, Minimal Customization

A team primarily building APIs and workers without a dedicated platform operations group can prioritize a managed container service or managed Kubernetes with a simplified operational scope. The team invests its time in application quality, security, telemetry, and release pipelines. Before selecting, verify limits on execution duration, network connectivity, storage, autoscaling, and background task handling.

### Workloads Requiring Kubernetes APIs and Customization

If the system needs CRDs, operators, DaemonSets, fine-grained network policies, or deep integration with the Kubernetes ecosystem, managed Kubernetes is usually a sensible starting point. Self-managed Kubernetes may fit when deep infrastructure control is needed, environments are unsupported by cloud providers, or specialized network/data requirements exist. Self-management is only sustainable with dedicated owners for the control plane, nodes, backups, upgrades, and incident on-call.

### Multiple Development Teams Deploying Services Together

When multiple teams share one or more clusters, coordination costs and workflow divergence grow rapidly. An organization can build an IDP to standardize catalogs, deployment templates, authorization, policies, logging, metrics, environment provisioning, and cost tracking. Start with repetitive, clearly needed workflows; then measure lead time from request to provisioned environment, deployment success rates, and manual steps eliminated.

### On-Premises or Connectivity-Restricted Environments

If workloads must run in private data centers, isolated networks, or air-gapped environments, the organization may need self-managed Kubernetes or a vendor-supported on-premises deployment solution. Evaluate patch delivery, image registries, backups, monitoring, technical support, and recovery when external services are unreachable. High control must come with a long-term staffing and operations plan.

## 8. Decision Example

Suppose a team has five software engineers, no dedicated SRE team, and operates one API and one task-processing worker. Load varies by time of day, applications need no direct node access, and the team requires logs, metrics, and latency alerting.

The team can compare three options:

| Option | Benefits in this scenario | Questions/risks to check |
|---|---|---|
| Self-managed Kubernetes | High control, deep customization | Does the team have time to manage control plane, nodes, networking, storage, upgrades, and incident on-call? |
| Managed Kubernetes | Retains Kubernetes model, reduces control-plane work | Which node layers remain team-managed? Are there enough people to operate clusters and add-ons? |
| Managed container/serverless | Reduces infra work, suits APIs and workers if supported | Are limits on duration, background tasks, scale-to-zero, networking, storage, and telemetry acceptable? |

Given these assumptions, the team should pilot a managed container service first because workloads do not need node-level control and the team lacks dedicated cluster operators. This is a hypothesis to test: run the API and worker, generate traffic spikes, check scaling speed, monitor errors and latency, test rollbacks, verify log/metric retrieval, and calculate costs under real load. If testing shows platform limits hinder workload requirements, the team can move to managed Kubernetes.

If the organization later grows to multiple teams requiring deployment standardization and forms a platform engineering group, an IDP can be layered atop the chosen platform. That step does not need to happen upfront; base it on observed repetition of needs and coordination overhead.

## 9. Common Mistakes

- **Equating managed with zero operations:** providers manage certain layers, while workloads, identity, configuration, quotas, security, and recovery procedures still need owners.
- **Comparing solely by infrastructure pricing:** omitting engineering time, on-call, telemetry costs, support, and upgrade effort skews total cost.
- **Treating dashboards as enough:** charts without context, alerts, and runbooks do not help teams find root causes or recover quickly.
- **Choosing self-managed solely to avoid vendor lock-in:** self-operating also creates lock-in to internal knowledge, processes, and custom tooling.
- **Building an IDP too early:** with only a few services and unrepeatable workflows, an internal platform layer can slow development down.
- **Not drilling failures:** a platform tested only on the happy path has not proven its handling of node, network, volume, or dependency failures.

## 10. Self-Check

1. Does a managed Kubernetes service always mean the provider owns worker nodes and add-ons? Why must you inspect the responsibility matrix?
2. When a Pod restarts repeatedly while CPU and memory metrics remain normal, which telemetry types can help locate the root cause?
3. What options should a team without dedicated cluster operators evaluate if it still needs CRDs and operators?
4. Why must staffing, incident on-call, and telemetry storage costs be included in total platform cost?
5. In what scenarios can an IDP create clear value for multiple development teams?

When answering, connect each option to concrete workloads, operational responsibilities, observable data, and who responds during incidents. A sound decision explains both why a platform was selected and which responsibilities the organization commits to owning after deployment.
