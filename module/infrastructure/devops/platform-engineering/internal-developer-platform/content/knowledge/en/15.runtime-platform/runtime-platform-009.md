# Defining Runtime Platform Operations vs. Development Team Responsibilities

## 1. Why Separate Operational Responsibilities?

An **Internal Developer Platform (IDP)** enables developers to scaffold services, provision resources, and deploy via golden paths. When workloads run on Kubernetes, VMs, managed containers, or serverless runtimes, multiple groups contribute to one shared outcome: applications must serve users, data must stay secure, resources must suffice, networks must flow, and the platform must keep upgrading.

Without explicit agreements on **who owns what**, incidents ping-pong between teams. Developers assume clusters, DNS, or gateways belong to the platform; platform assumes apps have broken readiness, connection leaks, or ignored shutdown signals; Security only gets paged after an incident hits; and on-call responders do not know who holds authority to execute recovery steps.

Consider three workloads:

- `orders-api`: HTTP API handling orders.
- `payment-events-worker`: consumer processing payment events, depending on a broker and database.
- `daily-reconciliation`: scheduled job reconciling data per business period.

The Platform Team operates clusters, node pools, CNI, DNS, gateways, admission, identity integration, and telemetry pipelines. Team Checkout owns code, images, business config, health handlers, dependency behavior, and API/worker SLOs. Finance owns reconciliation logic and job output correctness. When the gateway stops routing, Platform investigates and restores the shared capability. When a new app release drives 5xx errors, the Service Owner investigates code/config with Platform checking runtime metrics if needed. When worker scaling exhausts DB connections, both teams collaborate alongside the database owner.

**A good responsibility boundary does not build walls between teams. It clarifies who owns outcomes, who operates mechanisms, who approves changes, and how everyone coordinates across layers during incidents.**

### Learning objectives

After this lesson, you will be able to:

1. Distinguish responsibilities of the platform team, application/service owners, SRE, security, and managed runtime providers.
2. Design ownership models, RACI matrices, service contracts, and support boundaries.
3. Clarify ownership across cluster lifecycle, workload runtimes, security, capacity, networking, observability, and data.
4. Establish SLOs, on-call routing, incident escalation, and cross-layer incident coordination.
5. Manage changes/releases, patching, backup/restore, disaster recovery, and exceptions.
6. Organize shared responsibility models across Kubernetes, VMs, and managed services.
7. Measure platform operational effectiveness, toil, developer experience, and ownership clarity.

## 2. The Platform Is an Internal Product, Not Just a Cluster-Keeping Team

An IDP should run as **an internal product with users, contracts, and measurable outcomes**. Developers are consumers; the platform team is the product/engineering owner of platform capabilities; Security and SRE act as stakeholders or owners of specific controls; the organization sets risk appetite and budgets.

### What does the platform team deliver?

- **Golden paths:** templates, runtime profiles, deployment workflows, and self-service APIs.
- **Shared runtime capabilities:** cluster/VM pools, schedulers, networking, DNS, ingress/gateways, storage, workload identity.
- **Policy enforcement:** admission, baseline RBAC, quotas, approved images, secret integration, auditing.
- **Developer experience:** service catalog, docs, previews/diffs, operation statuses, and support routes.
- **Operational foundations:** telemetry, platform SLOs, incident response, upgrades, capacity planning, and recovery.
- **Compatibility contracts:** supported versions, capability matrices, deprecations, and migration guidance.

### The platform team does not automatically own every app behavior

A platform can guarantee a workload gets scheduled with requested resources, yet cannot guarantee the app's SQL queries are efficient. It provides readiness probe mechanisms, yet the Service Owner must implement the endpoint properly. It provides queue bindings, yet the app owner owns idempotency and side-effect correctness.

**The platform owns capability provisioning and operations per contract; the Service Owner owns how the app uses those capabilities and its business outcomes.**

## 3. Ownership Map by Operational Layer

| Layer | Example assets/capabilities | Typical primary owner | Consumer |
| --- | --- | --- | --- |
| Application/business | Code, business rules, API/event contracts, feature flags | Service Owner | Users, other services |
| Workload runtime | Images, Deployment/Job intent, resource overrides, health/shutdown | Service Owner within supported profiles | Runtime platform |
| Tenant/environment | Namespaces, quotas, team bindings, environment policies | Platform/Tenant Operations | Single team and its workloads |
| Shared runtime | Clusters, nodes, schedulers, CNI, DNS, gateways, CSI | Platform Operations | Multiple tenants |
| Security controls | Org policies, identity trust, admission, audit, vulnerability rules | Security + Platform per control | Entire organization |
| Data services | Databases, brokers, object stores, backups, retention | Data/service owner; provider per model | Application workloads |
| Observability | App instrumentation, collectors, telemetry backends, alert routing | Shared ownership | Developers, SRE, platform |
| Cloud/provider | Regions, accounts, service quotas, managed control planes | Cloud/platform owner and provider | Platform and app teams |

This is a **reference model**. Organizations may have dedicated Database Platform, Network Platform, Developer Productivity, SRE, or Security Engineering groups. What matters is that every capability has a published owner and consumers know the support path.

### Never confuse team names with granular ownership

For a gateway, the Network Team may operate the component, Platform manage integration, Security define policy, and Service Owners handle API-level auth. Separate **component ownership, policy ownership, and consumer behavior**.

## 4. Three Types of Responsibility: Outcomes, Mechanisms, and Decision Authority

Every activity should answer three questions:

1. **Outcome owner:** who is ultimately accountable for the result? E.g., Service Owner is accountable for orders completing accurately.
2. **Capability operator:** who operates the underlying mechanism? E.g., Platform Team operates gateways and clusters.
3. **Decision authority:** who approves changes or risks? E.g., Security approves public exposure exceptions; Platform approves node maintenance; Service Owner approves business releases.

One team can operate a component without deciding how consumers use it. Conversely, an application team owns an API's SLO without holding permissions to edit cluster-wide CNI.

### Example

When `orders-api` cannot reach `inventory-api`:

- Service Owner checks URL/binding, timeouts, credentials, retry behavior, and app logs.
- Platform Network checks DNS, routes, egress policies, gateways, or meshes.
- Inventory Owner checks service health and consumer permissions.
- Security/Identity checks workload identity, audiences, and policies when authorization failures appear.

**Never bounce tickets based on guesses.** Use request IDs, timestamps, DNS/network checks, traces, and provider statuses to isolate the failing layer while an incident lead drives recovery.

## 5. RACI: Turning Responsibilities into Concrete Decisions

RACI clarifies who is **Responsible** (does the work), **Accountable** (holds final accountability), **Consulted** (provides input), and **Informed** (kept updated). Every activity needs one unambiguous accountable owner; when multiple groups share accountability, decisions stall.

### Reference RACI

| Activity | Service Owner | Platform Ops | Security | SRE/Incident | Cloud Provider |
| --- | --- | --- | --- | --- | --- |
| Code and business logic | A/R | I | C | C | I |
| App image/build pipeline | A/R | C | C | I | I |
| Runtime profiles/golden paths | C | A/R | C | C | I |
| Cluster/node lifecycle | I | A/R | C | C | R/C per service |
| CNI/DNS/gateway integration | C | A/R | C | C | C/R per service |
| Workload identity policy | R/C | R | A | I | C |
| App authorization | A/R | C | C | I | I |
| Namespace/team quotas | C | A/R | C | C | C |
| App SLOs | A/R | C | I | C | I |
| Platform SLOs | I | A/R | C | C | C |
| App incidents | A/R | C/R support | C | R coordinates if needed | C |
| Shared platform incidents | C | A/R | C | R coordinates if needed | R/C |
| Business data backups | A/R or Data Owner | C | C | C | C/R per contract |
| Cluster backup/restore | I | A/R | C | C | C/R per service |
| Public exposure exception | R requests | R implements | A | C | I/C |

RACI letters here are examples; **an activity may have several Responsible parties yet only one Accountable owner**. The Cloud Provider's role depends on the actual shared responsibility model and service agreement.

### RACI does not replace a service contract

RACI defines who participates in decisions; the contract defines capabilities, inputs/outputs, SLOs, support hours, escalations, and limits. Maintain both alongside the catalog and runbooks rather than burying them in a static document.

## 6. Service Contract Between Platform Team and Application Team

A **runtime service contract** is a two-way commitment.

### Platform commits to

- Which runtime profiles/capabilities are supported in which environments/providers.
- Which APIs/templates are available and how they are versioned.
- How workload identities, network bindings, DNS, storage, and observability are provisioned.
- Resource bounds, quotas, supported scaling, startup/shutdown semantics.
- Platform SLOs, maintenance windows, incident communications, and support routes.
- Supported versions, deprecation windows, and migration paths.
- How to view desired/observed state, logs, metrics, audits, and operation history.

### Application Team commits to

- Delivering artifacts with valid provenance complying with security policy.
- Declaring accurate owners, dependencies, data classifications, and workload intents.
- Implementing proper health, graceful shutdown, timeouts, retries, and idempotency.
- Choosing resource/scaling profiles within bounds and tracking usage/cost.
- Defining service SLIs/SLOs, business health, and runbooks.
- Managing code/config/data migrations and consumer compatibility.
- Staffing on-call or support matching service criticality and org agreements.

### Contract summary example

~~~yaml
# Illustrative internal contract schema, not a Kubernetes API
apiVersion: idp.example/v1
kind: RuntimeServiceContract
metadata:
  serviceRef: component:default/orders-api
  ownerRef: group:default/team-checkout
spec:
  platform:
    runtimeProfile: http-standard@3.2.0
    supportRoute: platform-runtime
    platformSloRef: runtime-control-plane-slo
    supportedEnvironments: [dev, staging, production]
  application:
    serviceSloRef: orders-api-prod-slo
    healthContract:
      readinessPath: /readyz
      livenessPath: /healthz
      gracefulTermination: required
    dependencies:
      - component:default/inventory-api
      - database:checkout-prod/orders
  operations:
    serviceRunbookRef: runbook:checkout/orders-api
    escalationPolicyRef: oncall:team-checkout
~~~

References must resolve to authoritative systems/documents. Never let developers freely supply `supportRoute` or `ownerRef` to alter real authority; the catalog/identity service must verify them.

## 7. Platform Capability Catalog and Support Boundaries

Developers need to know which capabilities are supported **before** picking a runtime. A strong capability catalog records:

- Capability ID and version.
- Owning team and support contact.
- Supported workload kinds and environments.
- Provider/region/cluster compatibility.
- Inputs, defaults, overrides, and hard guardrails.
- SLO/availability targets and maintenance windows.
- Security classifications and data constraints.
- Dependencies and known limitations.
- Deprecation dates/support windows.
- Runbooks, dashboards, and migration guidance.

### Example capability statuses

| Status | Meaning | Action |
| --- | --- | --- |
| `SUPPORTED` | Has owner, contract, tests, and support | Use via golden path |
| `LIMITED` | Supported only for certain workloads/environments | Check capability matrix |
| `PREVIEW` | Experimental with limitations | Not default for production |
| `DEPRECATED` | Replacement and retirement schedule published | Plan migration |
| `UNSUPPORTED` | No operational commitment | Never assume support |
| `UNKNOWN` | Status unverified | Do not treat as ready |

**Being able to create a resource does not mean the capability is supported.** A developer might manage to spin up a custom DaemonSet, yet without platform ownership, security review, upgrade compatibility, and runbooks, it does not automatically become a supported runtime path.

## 8. Shared Responsibility When Using Kubernetes

Kubernetes supplies APIs and controller primitives; the organization still decides who manages control planes, nodes, networking, storage, policies, and workloads. With managed Kubernetes, providers manage parts of the control plane per contract while customers still own much of the data plane and configuration.

| Component | Platform/Cluster Operator | Application Team |
| --- | --- | --- |
| Control plane version/availability | Schedules upgrades, tracks provider/control plane | Tracks API compatibility of their manifests/operators |
| Node OS/image/runtime | Patches, drains, replaces, manages capacity | Builds apps tolerant of restarts/reschedules |
| Scheduler/resource policy | Configures clusters, quotas, priorities | Declares sensible resource requests/limits |
| CNI/network dataplane | Installs, upgrades, enforces policies | Declares dependencies/exposure via contract |
| CoreDNS/private DNS | Operates resolvers/forwarding | Uses proper service names/bindings |
| Gateway/Ingress controller | Operates listeners/dataplane/cert integrations | Declares routes, hosts, auth requirements |
| Storage/CSI | Provides classes, drivers, lifecycle controls | Chooses durability/backup rules and manages data |
| Admission/RBAC baseline | Enforces guardrails and identities | Complies with policies; avoids bypasses |
| Deployment | Provides GitOps/control plane | Manages artifacts/configs/releases |
| App health | Provides probe mechanics/telemetry | Implements endpoints and business SLIs |

### Namespace access is not cluster ownership

A team authorized to create Deployments in a namespace may not modify CoreDNS, CNI, CRDs, admission webhooks, node pools, or ClusterRoleBindings. Enforce boundaries through RBAC, admission, and scoped identities; docs/templates merely help developers navigate them.

### Platforms must provide readiness evidence

Before declaring a cluster `READY`, collect evidence covering control plane/node health, CNI/DNS, storage, admission, telemetry, and representative workload tests—never rely solely on the API server responding.

## 9. Shared Responsibility on VMs and Managed Runtimes

Not all workloads run on Kubernetes. Operational boundaries must adapt to the real runtime.

| Surface | VM/self-managed | Managed app/container/function |
| --- | --- | --- |
| OS/kernel patching | Platform/infra team | Provider usually manages host; customer manages runtime/app dependencies per service |
| Guest images/agents | Platform or image owner | Often inaccessible |
| Process supervisors | Platform sets standard; app implements lifecycle | Provider manages process lifecycle; app follows supported signals/contracts |
| Network/firewalls | Network/infra team | Provider networking + customer VPC/identity settings |
| Scaling | VM scale groups/automation | Provider scaling controls per capability |
| Scale-to-zero | Usually requires custom start/stop automation | Depends on service and workload type |
| TLS/endpoints | LB/certificate service owner | Provider endpoint/cert features + customer domain/policy |
| Observability | Agents + app instrumentation | Native provider telemetry + app instrumentation |
| Backups | VM/data owner per data type | Provider backup feature + customer retention/restore config |
| Availability | Infrastructure and app combined | Provider SLA does not cover full application SLO |

**Read the exact provider agreement.** A managed service may manage the control plane without guaranteeing code, data correctness, access policies, region configurations, or restore tests. "Serverless" never means nobody has operational responsibilities.

## 10. Shared Platform Lifecycle: Design, Release, Operate, and Retire

Platform components share a product lifecycle:

1. **Intake:** identify consumers, problem, requirements, and blast radius.
2. **Design:** capability contract, security model, ownership, SLOs, and provider dependencies.
3. **Build/integrate:** IaC/controllers/operators, APIs, docs, and observability.
4. **Validate:** functional, compatibility, performance, failure, and policy tests.
5. **Canary:** validate inside limited sandboxes/clusters/cohorts.
6. **Release:** publish versions, support matrices, migrations, and rollback/roll-forward plans.
7. **Operate:** capacity, incidents, patching, upgrades, and service reviews.
8. **Deprecate:** inventory consumers, notify, provide migration windows and exceptions.
9. **Retire:** confirm zero remaining consumers, handle data/resources cleanly, revoke credentials, and update the catalog.

### Never upgrade the platform by editing a file and hoping for the best

A CNI, gateway controller, or CoreDNS change can affect hundreds of workloads. Run compatibility tests with representative applications, establish maintenance/communication plans, canary rollouts, rollback/roll-forward procedures, and on-call owners. Small platform edits often carry a wider blast radius than application releases.

## 11. Cluster Lifecycle Management and Maintenance Windows

Platform Operations maintains clusters or runtime fleets per contract:

- Control plane and Kubernetes version support windows.
- Node OS/image/kernel/container runtime patching.
- Node replacements, drains, and disruption budgets.
- Cluster autoscaler/node pool capacity.
- CNI, DNS, CSI, gateway, admission, and observability upgrades.
- Certificate rotation, identity integrations, and secret delivery infrastructure.
- Capacity/region/provider quotas and resource exhaustion.
- Platform configuration/state backups and restores per design.
- Inventory, vulnerability response, and configuration drift.

### What a maintenance plan needs

| Field | Content |
| --- | --- |
| Scope | Cluster, node pool, region, shared component |
| Reason | Security patch, EOL, bug fix, capacity, feature |
| Affected consumers | Workloads/teams/capabilities |
| Compatibility | Version constraints, deprecated APIs, CRDs |
| Window | Time, time zone, freeze constraints |
| Execution | Canary, batch sizes, drain strategy |
| Health gates | Control plane, node readiness, DNS, network, app SLIs |
| Rollback/roll-forward | Triggers and decision makers |
| Communication | Advance notice, status updates, completion |
| Evidence | Change records, logs, observed versions |

Maintenance windows do not excuse application teams from readiness, graceful termination, or redundancy. The platform provides schedules and semantics; app teams build workloads tolerant of contracted disruptions.

## 12. Application Lifecycle and Service Owner Responsibilities

Service Owners hold end-to-end responsibility across the service lifecycle, beyond merging code:

- Identify business owners, consumers, data classifications, and criticality.
- Select supported templates/runtime profiles.
- Build code, tests, artifact provenance, and dependency contracts.
- Declare workload intents, resources, scaling, endpoints, and identity bindings.
- Implement readiness/liveness/startup and graceful shutdown.
- Define SLIs/SLOs, alerts, dashboards, and runbooks.
- Manage config/feature flags, schema/event compatibility, and data migrations.
- Monitor runtime, costs, vulnerabilities, and deprecated capabilities.
- Staff on-call/escalation and execute post-incident corrective actions.
- Decommission services, endpoints, secrets, data, and resources cleanly.

### Running on the platform does not shift app accountability

If an app leaks memory, the app owner investigates heaps/caches/leaks and selects an appropriate profile. The platform supplies metrics/capacity and policies rather than endlessly raising limits. If an app ignores `SIGTERM`, the platform offers lifecycle contracts and examples while the app team implements and tests it.

## 13. On-Call: Who Gets Paged for What?

A multi-layer system requires support routing anchored on **service ownership and fault domains**, never a single catch-all inbox.

| Alert | Primary responder | Escalation |
| --- | --- | --- |
| Orders API errors spike post-release | Checkout on-call | Platform if runtime/gateway evidence appears |
| CoreDNS resolution fails across namespaces | Platform DNS/network on-call | Cloud/provider or network team |
| Pods Pending due to team quota | Tenant/platform support + service owner | Capacity approver |
| Node pool fails to scale for Pending pods | Platform infrastructure | Cloud provider |
| Worker DLQ spikes after code release | Checkout worker owner | Broker/platform if dependency errors occur |
| Widespread gateway cert expiration | Platform edge/certificate owner | Security/CA/provider |
| Workload identity token denied | Service owner checks request; identity platform/security | Resource owner/policy |
| Telemetry collector ingestion drops widely | Observability platform | Provider/backend |
| Database saturation from consumer burst | Data service owner + app owner | Platform capacity if runtime constraints apply |

### On-call contract

Publish clearly:
- Coverage hours and criticality tiers.
- Response/acknowledgement targets by severity.
- Escalation order and backup contacts.
- Alert routing, paging rules, and deduplication.
- Runbooks and necessary access permissions.
- Maintenance/hand-offs and incident communications.
- Out-of-scope items and how to reassign to the right owner.

Never page on every warning. Alerts must tie to user impact, SLOs, risk, or required operator action.

## 14. Incident Management: One Incident Can Span Multiple Owners

During incidents, prioritize **restoring service and limiting impact**; ownership boundaries must never become an excuse to wait.

### Incident roles

- **Incident Commander (IC):** coordinates, prioritizes, drives decisions and communications.
- **Technical Lead:** leads technical triage, tracks hypotheses/evidence, and directs recovery.
- **Service Owner:** brings app/domain context, checks business correctness, and decides app-specific rollbacks.
- **Platform Operator:** handles shared runtimes, networking, capacity, identity, or controllers.
- **Communications Lead:** updates stakeholders when warranted.
- **Scribe:** logs timeline, actions, decisions, and evidence.

In smaller incidents, one person can cover several roles. In major incidents, separate roles so the coordinator is not simultaneously executing every command.

### Incident workflow

~~~mermaid
flowchart TD
    A[Alert / user report] --> B[Declare severity and impact]
    B --> C[Assign IC and technical lead]
    C --> D[Establish timeline and affected services]
    D --> E[Separate app, platform, dependency, security fault domains]
    E --> F[Choose mitigation with owner and rollback condition]
    F --> G[Restore service and verify business outcome]
    G --> H[Monitor recovery and communicate]
    H --> I[Post-incident review and corrective actions]
~~~

### Do not wait for full root cause before mitigating

Roll back releases or shift traffic to curb impact while continuing investigation, provided actions are safe and owned. For stateful data, check schemas/side effects before rolling back. The Incident Commander coordinates; production execution still respects organizational break-glass/approval rules.

## 15. Evidence-Based Fault Domain Classification

| Fault domain | Indicators | Primary investigator |
| --- | --- | --- |
| Application | Failures isolated to one service/revision, exceptions, or new config | Service Owner |
| Workload runtime | Pod OOMs, probe failures, resource requests/limits, stuck rollouts | App + Platform runtime |
| Tenant policy | Quotas, RBAC, namespace bindings | Platform tenant operations |
| Shared cluster | DNS/CNI/scheduler/node/CSI errors across many workloads | Platform Operations |
| Edge/network | Gateways, load balancers, TLS, routing | Platform edge/network |
| Identity/security | Tokens, workload identities, certificates, admission denials | Security/Identity + Platform |
| Dependency/data | DBs, brokers, storage, third-party services | Dependency owner + consumer |
| Observability | Collectors, metrics backends, log/trace pipelines | Observability platform |
| Provider/region | Regional outages, service quotas, managed control planes | Cloud/provider liaison + Platform |

A single incident can cross multiple fault domains. For instance, a CNI upgrade makes database connections flaky, triggering worker retries that overload the database. Root cause may be the network rollout, secondary impact the app's retry storm, and recovery requires both owners.

### Minimum diagnostic evidence

- Timestamps, environment, region/cluster, and affected service refs.
- Release/deployment revisions and platform capability versions.
- Appropriately redacted request/trace correlation IDs.
- Pod/node/controller/provider events.
- DNS/network/TLS/auth checks from the right vantage point.
- Application SLIs and dependency metrics.
- Recent changes and operation IDs.

Never assign a fault domain simply because a team "owns" a component; ground triage in evidence.

## 16. Security Ownership: Control Design and Secure Usage

Security is shared responsibility, yet **not everyone holds the same permissions**.

| Control | Security/Platform | Application Team |
| --- | --- | --- |
| Org security baseline | Defines and enforces | Complies |
| Image provenance/signatures | Trust policies, registry controls | Builds artifacts via approved pipelines |
| Runtime security context | Admission/profile defaults | Keeps images/apps compatible |
| Workload identity | Federation, role boundaries, audits | Declares needs; never self-grants rights |
| Secrets | Secret manager, encryption, rotation | Uses references; never logs values |
| Network segmentation | CNI/gateway/egress policies | Declares dependencies/consumers |
| Application authz | Advises on standards/identity integrations | Implements business authorization |
| Vulnerability remediation | Scanners/policies, exception governance | Upgrades dependencies/code within SLA |
| Auditing | Central audit pipelines/retention | Logs meaningful app actions |

### Shared responsibility does not mean "Security handles all security"

The platform can provide non-root defaults and admission policies, yet an app can still harbor SQL injection, broken access control, or PII in logs. Application teams must threat-model their features and patch code flaws. Security designs policies and guides risk assessments; it cannot review every line of code for owners.

### Exceptions must expire

Any service granted special permissions requires scope, rationale, approver, compensating controls, expiry, and review date. Never let an annotation or label in an app repo act as a permanent policy bypass.

## 17. Capacity and Cost Ownership

The Platform Team typically owns **shared infrastructure capacity** and quota systems; Application Teams own **sensible resource consumption and workload/dependency costs** within org rules.

### Responsibility split

- Platform: cluster/node pools, provider quotas, capacity forecasts, reservations, fair sharing, and cluster overhead.
- Service Owner: resource requests/limits, replicas, concurrency, retention, query/connection efficiency, and workload optimization.
- FinOps/Finance: cost allocation, budgets, chargeback/showback, and unit economics.
- Data/Dependency Owner: database/broker/storage tiers, connection/rate limits, and shared dependency costs.

### Never confuse quotas with budgets

Kubernetes `ResourceQuota` limits API-level resource requests/counts; it is not a cloud invoice and does not reserve nodes. Budget alerts also do not automatically stop runtime scaling. An IDP can combine quotas, policies, budget notifications, and approvals while describing each mechanism separately.

### Useful unit metrics

- Cost per successful API request or business transaction.
- Cost per processed message.
- Cost per completed scheduled period.
- Idle capacity / underutilized request ratio.
- Shared platform overhead per tenant.
- Egress/storage/observability cost per service/team.

Never bill an entire shared cluster's cost to one team simply because their pods emit high log volume. Maintain transparent, explainable allocation models.

## 18. Observability Ownership: Apps Emit Signals, Platform Operates Collection Pipelines

Application Teams own **instrumentation and signal semantics**; the Platform Team owns **telemetry pipelines and shared backends** per contract.

### App team duties

- Emit structured logs, metrics, and traces with service identity.
- Propagate trace context across HTTP/message boundaries.
- Define SLIs/SLOs and business metrics.
- Redact secrets/PII/customer payloads per policy.
- Set actionable alerts tied to runbooks and owners.
- Keep cardinality and retention appropriate.

### Platform team duties

- Supply SDK guidance, collectors/agents, and export paths.
- Manage ingestion capacity, availability, retention, and access controls.
- Monitor dropped telemetry, queue backlogs, and exporter errors.
- Maintain organizational schemas/semantic conventions.
- Provide base dashboards and onboarding guidance.
- Announce collector breaking changes and compatibility windows.

### When telemetry vanishes

If one app stops emitting traces because instrumentation was removed, the Service Owner investigates. If multiple namespaces lose metrics after a collector upgrade, Platform Observability investigates. During a backend provider outage, Platform/provider liaisons handle recovery while apps keep suitable fallback logging/alerts.

**Missing telemetry does not mean a healthy workload.** Health aggregators need freshness/unknown states, and the platform must monitor its own observability pipeline.

## 19. Data Ownership, Backups, and Restores

Data accountability is easy to overlook. The platform can provide CSI/storage classes, encryption integration, backup controllers, or managed database bindings; however, **business owners decide what data needs protection and verify correctness after restores**.

| Task | Data/Application Owner | Platform/Provider |
| --- | --- | --- |
| Data classification | A/R | C |
| Business RPO/RTO | A/R | C |
| Choosing retention/backup tiers | A/C | R supplies capability |
| Configuring backup policies | R/C | A/R per service |
| Storage encryption/drivers | C | A/R |
| Restore orchestration | R validates data | R executes infra/provider ops |
| Post-restore business reconciliation | A/R | C |
| Legal retention/deletion | A/R per policy | R provides enforcement/evidence |

A successful database backup does not prove the application can recover. Run **restore drills**, check consistency, replay/reconcile, and obtain business sign-off. Even with managed databases guaranteeing snapshots/replication under SLAs, customers still own retention settings, permissions, regions, and restore verification.

## 20. Disaster Recovery: Platform and Applications Share Recovery

DR is more than "the cluster has backups." Separate four dimensions:

- **Platform recovery:** rebuilding clusters/control plane integrations, identity, DNS, networking, secrets, observability, and runtime profiles.
- **Application recovery:** deploying artifacts/configs, restoring data, replaying events, verifying dependencies and business state.
- **Regional/provider recovery:** coordinating quotas, routing, certificates, data residency, and failovers.
- **Organizational recovery:** prioritizing services, communications, access, and business acceptance.

### Agree on RPO/RTO upfront

- **RPO (Recovery Point Objective):** maximum acceptable data loss measured in time/business terms.
- **RTO (Recovery Time Objective):** target time to restore the service/business capability.
- **Service recovery:** the API accepts requests again.
- **Business recovery:** transactions, event backlogs, and data consistency are restored.

An API returning 200 in a failover region while its event backlog sits unprocessed has not completed business recovery.

### DR tests need owners

| Test | Platform | Service/Data Owner |
| --- | --- | --- |
| Recreate cluster/runtime | Leads | Validates workload compatibility |
| Restore DNS/gateway/identity | Leads | Verifies endpoints/auth |
| Restore DB/object store | Supports/provider orchestration | Validates data/business state |
| Replay queues/events | Broker capability | Validates idempotency/ordering |
| Rebuild observability | Leads | Verifies SLI dashboards/alerts |
| End-to-end business test | Supports | Accountable sign-off |

Schedule DR drills with explicit scopes and appropriate data. Never trigger destructive production restores without a plan, approvals, and a recovery path.

## 21. Change Management and Release Coordination

Application releases and platform releases need **separate cadences and gates**, while sharing compatibility info.

### Application changes

- Source review, build, artifact evidence.
- Unit/integration/contract tests.
- Config/schema/data migrations.
- Staging/production promotions.
- Canary/health gates.
- App rollback/roll-forward.

### Platform changes

- Capability/consumer inventories.
- Provider/Kubernetes/CNI/DNS/gateway compatibility.
- Security/capacity/operational risk reviews.
- Lab/sandbox and representative workload tests.
- Canary by cluster/zone/tenant.
- Maintenance/communication windows.
- Platform rollback/roll-forward and post-change verification.

### Coordinated changes

A Kubernetes version upgrade may deprecate an API used by an app chart. Platform publishes compatibility matrices and transition windows; app owners update manifests within the window. Conversely, an app release needing a new Gateway API feature waits until Platform confirms controller support before promoting.

**Never lock every app release behind a single global maintenance calendar when no dependency exists.** Link only genuinely coupled changes in change records.

## 22. Versioning and Deprecation of Platform Capabilities

Platform capabilities need versions, owners, and support windows. Service Owners must know:

- Which capability and version they run today.
- Newer versions, behavior shifts, and breaking fields.
- Supported runtime/provider/environment matrices.
- Deprecation/end-of-support dates.
- Migration guides and test fixtures.
- Exception workflows if a service cannot upgrade immediately.
- Who helps when an upgrade breaks.

### Example deprecation plan

| Milestone | Platform action | Application Team action |
| --- | --- | --- |
| Announcement | Publish replacement/version, impact inventory | Review and classify workloads |
| Early support | Run old and new versions side-by-side | Trial migration in dev |
| Migration window | Provide tools/tests/docs | Upgrade staging and production by cohort |
| Deadline | Alert lagging consumers | Request time-bound exception if needed |
| End of support | Block new deployments / retire per plan | Finish migrations |
| Retirement | Revoke unused resources/credentials cleanly | Confirm zero remaining consumers |

Never alter behavior silently under the same version. Critical vulnerabilities may require emergency changes under incident/security authority, still backed by audits and proper notices.

## 23. Exceptions and Escalation: When Needs Exceed the Golden Path

An app may need GPUs, host integration, custom egress, kernel features, or an uncataloged storage class. The platform should not blindly reject every unique need; offer a **responsible assessment process**.

### What an exception request should include

- Service ref, owner, and environment.
- Technical/business need, workload profile, and dependencies.
- Requested capability/permission/resource and scope.
- Data classification and threat/risk assessment.
- Capacity/cost impact.
- Test evidence, runbook, and support owner.
- Compensating controls.
- Approver, policy version, expiry, and review date.
- Plan to return to the golden path or productize the capability.

### Possible outcomes

1. Approve a scoped, time-bound exception.
2. Select another supported profile.
3. Build a new capability after prototyping and product review.
4. Request application architecture changes.
5. Reject with clear policy/risk rationale.

**Repeated exceptions often indicate a missing golden-path capability.** The Platform Product Owner should track demand and decide when to productize instead of maintaining endless manual workflows.

## 24. Support Model: L0 to L3 by Resolution Capability

A tiered support model keeps the platform team from fielding every basic question.

| Tier | Who/what | Examples | Outcome |
| --- | --- | --- | --- |
| L0 | Docs, portal, automated diagnostics | How-tos, error reason codes, capability catalog | Developer self-resolves |
| L1 | Team support/service owner or dev enablement | Template usage, app config, basic deploys | Fixed within app scope |
| L2 | Platform domain team | Runtime profiles, quotas, DNS, gateways, telemetry | Resolves platform capability |
| L3 | Specialists/providers/security | CNI bugs, cloud regional outages, identity trust, managed services | Deep fixes/escalations |

Some organizations staff SREs directly in L1/L2 or skip rigid tiers. A support model only works when **tickets carry real routing, response targets, escalations, and knowledge bases**, not just tier labels.

### Error messages are part of the support model

Instead of `Deployment failed`, return:
- `TEAM_QUOTA_INSUFFICIENT`: remaining quota and how to request more.
- `IMAGE_SIGNATURE_REJECTED`: failed policy rule and evidence link.
- `GATEWAY_ROUTE_NOT_ACCEPTED`: route condition and listener owner.
- `WORKLOAD_IDENTITY_DENIED`: binding/audience to verify.
- `PLATFORM_CAPABILITY_UNAVAILABLE`: unsupported provider/region.
- `APPLICATION_READINESS_FAILED`: app endpoint/logs and suggested fixes.

Never leak secrets, internal admin details, or out-of-scope policy info to unauthorized requesters.

## 25. Platform SLOs vs. Application SLOs

Platform and applications have distinct yet interdependent SLOs.

| SLO | Owner | Example SLI |
| --- | --- | --- |
| Self-service API availability | Platform product | Success rate of validate/plan/apply APIs |
| Provisioning latency | Platform operations | Time until resources reach verified/ready |
| Runtime control plane health | Platform | Controller reconcile success, queue age |
| DNS resolution | Platform network | Success/latency from resolver vantages |
| Gateway availability | Platform edge | Listener/route availability, 5xx rate |
| Application availability | Service Owner | Request success/latency |
| Worker completion | Service Owner | Oldest age, processing success, DLQs |
| Business correctness | Business/Service Owner | Transaction accuracy, reconciliation outcomes |
| Telemetry ingestion | Observability platform | Dropped data, ingestion delay |
| Restore capability | Platform + Data Owner | Restore drill success, RPO/RTO evidence |

### Do not add SLOs mechanically

If the gateway hits 99.9% availability and the app hits 99.9%, end-to-end availability is not automatically 99.9%; topology, redundancy, correlated failures, and semantics matter. A service chaining multiple dependencies often achieves lower end-to-end reliability than any single piece. Measure end-to-end from consumers and use dependency SLOs to diagnose.

### Error budgets and actions

Service Owners slow risky releases when their error budget burns down; Platform adjusts maintenance/canaries when platform error budgets dip. Coordinate policies organization-wide so platform maintenance does not blow app SLOs and risky app deploys do not destabilize clusters.

## 26. Handover: From Workload Creation to Production Operations

A project template should not just scaffold a repo and stop. Entering production requires an informed handover.

### Handover checklist

- Service identity, owner, and escalation route.
- Artifact provenance and deployment pipeline.
- Runtime profile, resource/scaling limits, and environment.
- Dependency bindings, data classification, and access.
- Health/readiness/shutdown contract.
- SLIs/SLOs, alert thresholds, and dashboards.
- Runbook, rollback, and data recovery plan.
- Security review, vulnerability status, and exception expiries.
- Backup/restore ownership and evidence.
- Maintenance/deprecation notification channels.
- Cost allocation and usage reviews.

### Handover is not sign-and-forget

Update ownership whenever teams reorganize, repos transfer, dependencies switch owners, or criticality shifts. The catalog must validate owner refs and flag orphan services. A service lacking an owner/on-call rotation is an operational hazard even while pods look healthy.

## 27. Self-Service Does Not Eliminate Support—It Changes Support

In a mature IDP, low-value tickets like "create namespace," "grant hostname," or "add deploy access" drop. Support shifts toward higher-value questions: which profile fits, why a policy denied a plan, why a rollout stalled, how to optimize cost, and how to handle dependency failures.

### UX to provide

- Previews/diffs explaining defaults and overrides.
- Operation statuses and resource IDs.
- Logs/events/metrics linked to service identity.
- Error reason codes and remediation steps.
- Owners, support routes, and escalations.
- Capability/version matrices.
- Cost/quota visibility.
- Runbooks and known limitations.

**Self-service does not mean "developers are on their own for every error."** Platform still operates published APIs, controllers, docs, policies, and capabilities. Developers still own code, business behavior, and proper capability usage.

## 28. Managed Providers: Ground Boundaries in Actual Contracts

When adopting managed Kubernetes, databases, queues, or serverless runtimes, shared responsibility shifts by service and configuration.

### Managed Kubernetes example

The provider may manage control plane availability/patching under SLA while customers manage:
- Node pools/worker images depending on offering.
- CNI, policies, and network integration per mode.
- Workload RBAC, namespaces, admission, and runtime security.
- Cluster add-ons and compatibility.
- Application artifacts, secrets, data, and SLOs.
- Quotas, regions, identities, backups, and restore configurations.

### Managed database example

The provider may run hosts and replication engines; customers still must:
- Pick tiers, regions, network exposure, and authentication.
- Configure backups/retention/point-in-time recovery.
- Manage schemas, queries, indexes, connection pooling, and data lifecycles.
- Test restores and verify business consistency.
- Monitor quotas, latency, and costs.

### Serverless/functions example

The provider manages host scaling infrastructure, yet application teams manage code, event semantics, retries/idempotency, concurrency limits, secrets, data access, and business SLOs. The platform provides templates, policies, identity, and telemetry integration.

**Never reuse one generic shared-responsibility chart across all services.** Document exactly which controls the provider owns, which the customer owns, and where evidence/SLAs reside.

## 29. Measuring Operating Model Effectiveness

An effective ownership model tracks both reliability and developer experience.

| Metric | Meaning | Improvement signal |
| --- | --- | --- |
| Time to first production-ready service | From template to handover | Golden paths cut toil |
| Self-service completion rate | % of ops finishing without manual admin | APIs/profiles cover needs |
| Misrouted support tickets | Tickets bounced to wrong team | Clearer ownership/docs |
| Mean time to identify fault domain | Time to pinpoint app/platform/dependency | Better observability & incident model |
| Mean time to restore | Recovery time by severity | Effective runbooks/escalations |
| Platform incident blast radius | Tenants/workloads hit per incident | Stronger isolation/canaries |
| App incidents from unsupported config | Failures from breaking contracts | Better validation/capability UX |
| Change failure rate | Changes causing rollbacks/incidents | Stronger tests/rollouts/compatibility |
| Platform upgrade lead time | From capability release to migration | Effective deprecation process |
| Exception age | How long open exceptions linger | Golden paths absorb demand |
| Toil hours per team | Repetitive low-value manual work | Better automation |
| Ownership coverage | Workloads with owner/on-call/runbooks | Fewer orphan services |
| SLO attainment | Platform and services hitting targets | Accountable reliability |
| Developer satisfaction | Clarity of self-service and support | Stronger DX |

Never optimize a single metric in isolation. Cutting tickets by shutting down support channels hurts DX; cutting provisioning time by dropping policy checks spikes incidents. Pair metrics with interviews and post-incident reviews.

## 30. Anti-Patterns in Separating Responsibilities

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Platform "owns everything" | Platform becomes a bottleneck and blamed for app bugs | Clear app ownership/SLOs |
| Developers "own everything" | Shared capabilities lack operators/support | Platform service contracts |
| One cluster-admin token for all pipelines | Huge blast radius and privilege escalation | Scoped identities/controllers |
| Ticket ping-pong | Higher MTTR, missing incident lead | Fault-domain evidence + IC |
| Unowned dependencies | Nobody decides during outages | Catalog ownership/contracts |
| Every alert pages platform | Alert fatigue | SLO-driven routing |
| Permanent exceptions | Policy drift | Expirations/reviews/compensating controls |
| Upgrading shared components without consumer inventory | Widespread regressions | Dependency graphs/canaries |
| Using "managed" to skip restore tests | Unable to recover business data | Shared responsibility/restore drills |
| Stale catalog owners | Alerts miss real responders | Owner validation/orphan detection |
| Generic runbook links | Responders lack actionable steps | Service-specific runbooks |
| Coupled platform/app releases | Wrong-scope rollbacks | Independent lifecycles |
| Blaming before collecting evidence | Slow recovery, poor culture | Timelines, signals, blameless reviews |

## 31. Comprehensive Scenario: Checkout Cross-Layer Incident

**Context:** `orders-api` just rolled out a new release. Soon after, 5xx rates climb, worker lag rises, and some consumers cannot resolve `inventory-api`. The cluster runs a shared DNS/gateway stack.

### Step 1 — Declare incident and coordinate

Checkout on-call confirms user impact; an Incident Commander is assigned. Teams resist rolling back all platform components blindly. The timeline logs release ID, deployment revision, affected routes, and error onset time.

### Step 2 — Split hypotheses by fault domain

- App: changed timeouts, DNS clients, retries, or connection pooling?
- Runtime: pod readiness, resource pressure, rollout state?
- Platform network/DNS: resolvers, policies, gateways?
- Dependency: `inventory-api` or database failing?
- Identity: token/audience/authorization changes?

### Step 3 — Gather evidence

Traces show partial request timeouts calling inventory; pod events show zero OOMs; DNS queries fail from one namespace yet succeed from another. That points toward resolver/zone scope or egress rather than conclusively blaming app or platform alone.

### Step 4 — Coordinate recovery

Platform DNS/network inspects recent shared changes and routes. Checkout checks app config/resolver settings, timeouts, and retry storms. Inventory Owner confirms service health. The IC coordinates mitigation while preventing worker concurrency increases against an already saturated DB.

### Step 5 — Recover and verify

After fixing scoped DNS policy/forwarding, synthetic checks pass across consumer namespaces; API errors drop; worker oldest message age returns to target; business checks verify orders commit cleanly. Catalog updates observed capability versions and release states.

### Step 6 — Post-incident review

Corrective actions:
- Platform adds cross-namespace DNS tests and pre-rollout canaries.
- Checkout adds bounded retries, dependency timeouts, and health diagnostics.
- Inventory owner updates dependency contracts/consumer tests.
- Catalog adds accurate ownership and dependency links.
- On-call routing updates so DNS/network alerts reach the right team directly.

**The goal is not finding a team to blame.** It is reducing recurrence by fixing contracts, tests, and operations at the right layers.

## 32. Operating Model Acceptance Checklist

### Ownership and contracts

- [ ] Every application/service defines owner, business criticality, SLOs, on-call, and runbooks.
- [ ] Every platform capability defines owner, version, support route, SLO, and compatibility matrix.
- [ ] Decision, execution, and operational ownership clearly separated.
- [ ] RACI across key activities names one clear accountable owner.
- [ ] Runtime service contracts define inputs/outputs, bounds, support, and deprecation.
- [ ] Tenant, shared platform, application, and data ownership kept distinct.

### Runtime and security

- [ ] App deploy identities stay narrowly scoped; no default cluster-admin.
- [ ] Platform operates shared CNI/DNS/gateway/admission/node/telemetry components.
- [ ] App teams own code, artifacts, business configs, health, and dependency behavior.
- [ ] Security controls enforce policies and exception expirations.
- [ ] Managed provider responsibilities documented per real service contract.
- [ ] Backup/restore, RPO/RTO, and business validation assigned clear owners.

### Incidents and changes

- [ ] On-call routing, severities, IC/technical leads, and escalation paths defined.
- [ ] Incident diagnostics separate app/runtime/platform/dependency/security layers.
- [ ] Shared platform changes carry consumer inventories, canaries, and recovery plans.
- [ ] App releases enforce health gates, rollback/roll-forward, and data compatibility.
- [ ] Platform capability deprecations include notices, support windows, and migrations.
- [ ] DR/restore exercises and post-incident corrective actions occur regularly.

### Developer experience and metrics

- [ ] Portal/catalog displays owners, capabilities, statuses, runbooks, and observed versions.
- [ ] Self-service errors include reason codes/remediation and support routes.
- [ ] Track misrouted tickets, MTTR, toil, exceptions, and DX feedback.
- [ ] Platform and app SLOs measured separately and end-to-end where needed.
- [ ] Orphan services and expired exceptions detected automatically.
- [ ] Product feedback loop promotes recurring demands into golden paths.

### Self-study questions

1. Is the platform team responsible for `orders-api` business correctness simply because it runs on their cluster?
2. Who owns fixing an app's broken readiness endpoint when the gateway and cluster are healthy?
3. A managed Kubernetes provider operates the control plane; which duties remain with the customer?
4. When multiple services lose DNS right after a platform change, who coordinates the incident and what evidence is gathered?
5. Why must RACI distinguish Responsible from Accountable?
6. Can a production exception ever remain valid indefinitely? What metadata is mandatory?
7. Who verifies business data consistency after a database restore finishes?
8. Why do platform capabilities require support windows and migration paths?
9. When a telemetry collector breaks, what do the app team and platform team each verify?
10. How do you distinguish quota exhaustion from a provider capacity shortage?

**Conclusion:** defining runtime platform operations versus development team responsibilities lets an IDP scale without turning the platform team into a bottleneck or abandoning developers to manage shared infrastructure alone. The platform owns capabilities, policies, capacity, and shared component operations; Service Owners own code, application config, data, health, and business outcomes; Security, SRE, data owners, and providers engage per explicit controls and contracts. When ownership, service contracts, on-call, incident response, versioning, and observability anchor directly into the service catalog and self-service workflows, every team knows what it decides, where it executes, and how to collaborate to keep services safe and reliable.
