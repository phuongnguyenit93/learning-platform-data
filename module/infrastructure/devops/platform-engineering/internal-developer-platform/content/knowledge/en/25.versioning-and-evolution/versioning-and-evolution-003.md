# Distinguishing Platform Updates from Application Updates Using the Platform

## 1. Why Distinguish Two Update Lifecycles?

An **Internal Developer Platform (IDP)** helps developers self-create services, provision resources, and deploy through standardized paths. To enable this, the organization operates many shared components: self-service APIs, service catalogs, template registries, control planes, runtime profiles, Kubernetes/VM/managed runtimes, networking, storage, identity, policies, and observability. Meanwhile, product teams continuously release their own applications on top of those capabilities.

Both types of changes often happen simultaneously, yet they have **different release units, owners, testing, blast radii, and recovery paths**:

- **Platform update:** changes a component or capability owned by the Platform Team and provided to many workloads—such as upgrading a cluster, node image, CNI, gateway controller, runtime API, policy bundle, provider adapter, or portal.
- **Application update:** changes a service/workload owned by a product team—such as code, images, business configuration, API behavior, database migrations, event producers/consumers, or feature flags.

For instance, the Platform Team upgrades the Kubernetes version and node image for security patching; that same week, the Checkout team releases `orders-api` with a fulfillment region selection feature. Both changes can trigger pod restarts, shift traffic, affect database connections, or surface compatibility issues. If they are bundled into a single change without clear ownership, when an outage occurs it is hard to know who has authority to halt the rollout, who is responsible for recovery, and which state has changed.

A change can **build, test, and deploy successfully** yet still cause disruption because versions coexist for a period of time. Rolling deployments, client caches, queue retention, batch jobs, and regional rollouts make this mixed state normal.

**Platform updates alter the environment and capabilities that applications rely on; application updates alter product and workload behavior.** The two lifecycles can be coordinated when dependencies exist, but each lifecycle must have clear ownership, versioning, validation, and recovery plans.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish platform releases from application releases by owner, artifact, scope, and impact.
2. Identify control plane, shared runtime, tenant configuration, and workload-owned changes.
3. Design release trains, compatibility matrices, and dependency contracts.
4. Classify platform changes and application changes by risk and blast radius.
5. Build pipelines, approvals, rollouts, and health gates suited to each change type.
6. Coordinate when an application needs a new capability or a platform update alters runtime behavior.
7. Choose appropriately scoped rollback/roll-forward actions while protecting data, traffic, and credentials.
8. Measure platform and application update quality without conflating SLOs or ownership.

## 2. Two Release Types Have Different Goals and Owners

| Criterion | Platform update | Application update |
| --- | --- | --- |
| Goal | Maintain/upgrade shared capabilities | Change functionality and operation of a service |
| Primary owner | Platform Product/Engineering/Ops | Application/Service Owner |
| Consumers | Multiple teams and workloads | End users and dependent services |
| Artifacts | Cluster bundles, controllers, APIs, policies, adapters, runtime profiles | App images, source revisions, configs, schemas, feature flags |
| Scope | Cluster, region, tenant cohort, or platform capability | A single service, worker, job, or related service group |
| Validation | Provider compatibility, integration, policy, shared SLOs | Unit/integration/contract tests, business SLIs, app SLOs |
| Rollout | Cluster/zone/tenant/capability cohort | Service/region/traffic cohort |
| Recovery | Platform rollback/roll-forward, failover, or provider recovery | App rollback/roll-forward, flags, data compensation |
| Communication | Platform consumers and on-call | Service users, dependent teams, business stakeholders |
| Success | Capability stable, supported matrix accurate | Features work, service SLOs and business outcomes met |

This table is a reference model. An organization may have separate Runtime Platform, Network Platform, Database Platform, SRE, and Security Engineering teams. What matters is identifying **who owns the artifact and operational decisions**, rather than relying solely on team names.

### Examples

- Upgrading a CNI version is a platform change because it alters the shared network data plane.
- Changing the timeout for calling the inventory API in `orders-api` is an application change.
- Upgrading a runtime profile so all HTTP workloads get a new termination grace period is a platform capability release; each service moving to that profile can be an application/tenant adoption change.
- Modifying a template so new projects use a new SDK is a template/platform product update; upgrading the SDK in an existing repository is an application repository change.
- Upgrading a managed database engine coordinated by the Data Platform is a data platform change; altering a service's schemas and queries is an application/data consumer change.

## 3. The Platform Is a Product; Applications Are Consumers with Ownership

The Platform Team provides an internal product with contracts and support boundaries. Application Teams consume capabilities under those contracts and own the business outcomes of their services.

### What the Platform Team Owns

- Self-service APIs, portal, CLI integration, and service catalog capabilities.
- Runtime control plane, controllers, operators, and provider adapters.
- Shared clusters, node pools, runtime infrastructure, and base images.
- CNI, DNS, gateway, ingress, storage drivers, and shared identity integrations.
- Admission, policy bundles, quotas, guardrails, and audit pipelines.
- Shared telemetry collectors/backends and platform dashboards.
- Golden paths, template registries, and runtime profiles.
- Platform SLOs, upgrade cadence, maintenance, capacity, and recovery.

### What the Application Team Owns

- Source code, build logic, and application artifacts.
- Business API/event semantics and behavior.
- Application configuration, feature flags, and dependency bindings.
- Database schemas/data migrations that the service is responsible for.
- Readiness/liveness/startup probes, graceful shutdown, and idempotency.
- Application SLIs/SLOs, dashboards, alerts, and runbooks.
- Consumer compatibility, rollout strategy, and app-specific rollbacks.
- On-call and business correctness within the service scope.

### Shared Ownership Does Not Mean Ambiguous Ownership

Take telemetry as an example:
- App teams instrument code, define business metrics, redaction, and SLOs.
- The Platform Team operates collectors, ingestion, backend availability, and access control.
- Both collaborate when traces are missing: determining whether the issue lies in instrumentation or the pipeline.

A capability can have multiple contributors, yet each decision needs a single accountable owner. The platform does not automatically bear responsibility for an app's business correctness; likewise, app teams do not manually modify shared clusters to fix errors.

## 4. Map of Change Layers in an IDP

An IDP can be divided into the following layers to classify changes:

| Layer | Components | Common change types | Typical owner |
| --- | --- | --- | --- |
| Developer experience | Portal, CLI, docs, service catalog | UI/API client, catalog UX | Developer Platform |
| Control plane | Self-service API, workflow engine, controllers | API, reconcile logic, operation lifecycle | Platform Engineering |
| Policy/governance | Admission, RBAC, quota, security policy | Rules, exceptions, enforcement modes | Platform + Security |
| Runtime substrate | Clusters, VM pools, nodes, schedulers | Kubernetes/OS/runtime upgrades | Platform Operations |
| Shared services | DNS, gateway, storage, identity, telemetry | Shared service upgrades/configs | Domain Platform |
| Runtime profile | HTTP, worker, job, stateful profiles | Defaults, limits, lifecycle semantics | Runtime Platform |
| Tenant layer | Namespaces, team bindings, env overlays | Tenant configs, quota assignments | Platform/Tenant Ops |
| Application | APIs, workers, scheduled jobs, frontends | Code/images/configs/schemas | Service Owner |
| Data/dependency | Databases, brokers, external APIs | Engine upgrades vs. schema/query changes | Data Owner + Service Owner |

This classification helps answer three questions:
1. Which artifact is changing?
2. Who has authority and accountability for that artifact?
3. Which consumers are affected during the change?

A single change may touch multiple layers. For example, the platform provides a new `terminationGraceSeconds` field in a runtime profile, after which individual services update their shutdown handlers to leverage it. These are two related changes, not a single artifact.

## 5. Control Plane vs. Workload Data Plane

Distinguishing the control plane from the workload/data plane clarifies where a change occurs.

### Control Plane

The control plane receives desired intent, validates policies, creates operations, reconciles resources, and reports desired/observed status. Examples:
- Portal and self-service API.
- Workflow engine and reconciliation controllers.
- Service catalog integrations.
- Admission/policy evaluation.
- Provider adapters.
- Runtime profile resolvers.

A platform control-plane update can change API semantics, reconcile behavior, or error handling. You must test API compatibility, operation idempotency, retries, state transitions, auditing, and provider integrations.

### Workload/Data Plane

This is where requests, messages, batch jobs, and data are actually processed:
- App processes/pods/VMs.
- Gateway data plane, network routes, and storage I/O.
- Database/broker client connections.
- Runtime scheduling and autoscaling.
- App logs/metrics/traces.

A platform update in the data plane, such as a node image or CNI, can directly impact workloads even if the app has not changed. An application update can create new traffic or resource profiles, placing different load on the shared data plane.

**Not all platform updates only affect the control plane.** Upgrading nodes, CNI, gateways, or CSI can trigger workload restarts, disconnects, or performance shifts.

## 6. Classifying Platform Updates by Scope

| Platform change group | Examples | Potential impact |
| --- | --- | --- |
| Product/API | Portal, CLI backend, self-service API | Developer workflows and automation |
| Controller/operator | Reconcile logic, CRDs, scheduler integration | Desired/observed state and resource lifecycle |
| Cluster/runtime | Kubernetes version, node OS, container runtime | Scheduling, restarts, API compatibility |
| Network/edge | CNI, DNS, gateway, mesh, load balancer | Connectivity, TLS, routing, latency |
| Storage/data service | CSI, storage classes, managed database engines | I/O, mounts, durability, failover |
| Identity/security | Workload identity, certificates, admission policies | Authentication, authorization, deploy eligibility |
| Observability | Collectors, agents, metrics/log backends | Telemetry freshness and alerting |
| Runtime profile | Resource defaults, probes, scaling, shutdown | Workload behavior |
| Template/tooling | Template engine, generators, docs, CLI | New projects and migration workflows |
| Provider adapter | Cloud API mappings, serverless adapters | Provisioning behavior / provider capabilities |

Each type has its own blast radius and rollback semantics. For instance, rolling back the portal frontend can be relatively simple; CNI or CRD/storage migrations may require rolling forward under vendor/platform contracts.

## 7. Classifying Application Updates by Scope

| App change group | Examples | What to control |
| --- | --- | --- |
| Code/business logic | Pricing changes, checkout flows | Business correctness, tests |
| API contract | Adding fields, changing endpoints | Consumer compatibility |
| Event contract | Producer/consumer schemas | Replay, retention, ordering |
| Application config | Timeouts, replicas, feature flags | Defaults, secrets, environments |
| Runtime consumption | Switching profiles, resource requests | Capability support and quotas |
| Database | Schemas, indexes, queries, backfills | Data compatibility, locks, recovery |
| Dependencies | SDKs, libraries, external APIs | Versions, vulnerabilities, behavior |
| Deployment artifact | Image digests, buildpacks, base images | Provenance, signatures, runtime compatibility |
| App observability | Instrumentation, alerts, SLIs | Cardinality, privacy, SLOs |
| Scheduled work | Crons, batch algorithms, checkpoints | Duplicates, deadlines, idempotency |

An application release is not just an image change. A config change can raise concurrency, expose endpoints, or alter retry behavior; a schema migration can carry a larger blast radius than a code release.

## 8. One Release Train or Two Release Trains?

Typically, you should have **two release trains that can be coordinated**:

- The platform release train is responsible for upgrading shared capabilities, provider compatibility, security, capacity, and maintenance.
- The application release train is responsible for delivering business changes to users in line with service SLOs and dependency contracts.

The two trains do not need identical fixed schedules. The platform may ship patches frequently, run cluster upgrades during maintenance windows, and deploy emergency policies based on risk. App teams may deploy multiple times a day or on product release cadences.

### When Is Synchronization Needed?

- An app requires a new API/runtime capability not yet supported by the platform.
- The platform is retiring an API/field/profile that an app still uses.
- A Kubernetes/provider upgrade deprecates an API or changes behavior.
- Identity/certificate rotation requires both client and server to transition.
- A shared database/broker engine upgrade affects protocols.
- A new platform policy blocks an app's artifact/config.
- A data migration depends on a new app version.

### When Can They Stay Independent?

- An app fixes business logic without relying on new platform capabilities.
- The platform patches the portal/docs without changing workload runtime contracts.
- An app upgrades internal dependencies without changing interfaces or runtime requirements.
- The platform adds node pool capacity without altering workload contracts or requiring downtime.

Independence does not mean zero communication. A catalog/compatibility matrix is needed so teams know current capabilities and upcoming changes.

## 9. Release Contract for Platform Capabilities

Every platform capability should publish:
- Capability ID/version/digest and owner.
- Supported providers, regions, clusters, and workload kinds.
- API/CRD/runtime profile/policy dependencies.
- Inputs, defaults, limits, and behavior.
- Platform SLOs, support hours, and maintenance windows.
- Compatibility/deprecation policies.
- Upgrade order, health gates, and recovery paths.
- Consumer inventory and migration guidance.
- Release notes, known limitations, and escalation routes.

### Illustrative Capability Manifest

~~~yaml
apiVersion: idp.example/v1
kind: PlatformCapabilityRelease
metadata:
  name: http-runtime
  version: 4.0.0
  ownerRef: group:default/runtime-platform
spec:
  workloadApi: workload-api/v2
  profile: http-standard@4.0.0
  providerAdapters:
    kubernetes: ">=5.0.0 <6.0.0"
  supportedKubernetes: ">=1.30 <1.33"
  policyBundle: runtime-guardrails@6.1.0
  lifecycle:
    status: SUPPORTED
    supportWindow: "12 months"
  rollout:
    strategy: cluster-canary
    healthGateRef: runtime-platform-gates
~~~

This schema is illustrative. The registry must validate version constraints and store content digests, tested provider matrices, and release evidence.

## 10. Release Contract for Application Services

Service Owners should declare:
- Service identity, owner, business criticality.
- Source revision, image digest, and build provenance.
- API/event/schema versions.
- Runtime profile and supported environments.
- Config revision, secret references, and feature flags.
- Dependencies, data classification, and access requirements.
- SLIs/SLOs, health checks, shutdown behavior.
- Rollout strategy, health gates, and rollback/roll-forward.
- Runbooks, on-call, and migration plans.

### Illustrative Application Release Record

~~~yaml
apiVersion: idp.example/v1
kind: ApplicationRelease
metadata:
  serviceRef: component:default/orders-api
  ownerRef: group:default/team-checkout
spec:
  sourceRevision: 8f2d9a1
  image: registry.example/orders-api@sha256:IMAGE_DIGEST
  contracts:
    api: orders-api/v2
    eventsProduced:
      - OrderCreated/v5
    databaseSchema: orders-db/rev-19
  runtime:
    profileRef: http-standard@4.0.0
    environment: production
  rollout:
    strategy: canary
    cohort: 5
    healthGateRef: orders-api-prod-gates
~~~

These fields illustrate release metadata. The application pipeline must validate owner, image digest, schema, profile, and policy before promotion.

## 11. Compatibility Matrix Between Platform and Applications

An application release is valid only if the runtime/provider capability it requires is currently supported. Conversely, a platform release must account for existing workload versions and contracts.

| Application requirement | Required platform evidence | Decision |
| --- | --- | --- |
| Workload API v2 | Control plane supports v2 and facade/migration for v1 | Allow deploy/migrate |
| Runtime profile 4.x | Cluster/provider adapter supports corresponding capability | Promote by environment |
| GPU workload | Node pool, quota, driver, and policy | Deploy only on supported clusters |
| New workload identity audience | Identity integration/trust policy | Coordinated change |
| New Gateway API feature | Controller/version and listener support | Canary route first |
| New CSI snapshot behavior | Driver/provider support and restore test | Data owner sign-off |
| New policy bundle | Audit findings and exception path | Enforce by cohort |
| App image using new runtime | Node/container runtime compatibility | Test on canary nodes |

### Compatibility Is Not Just Version Ranges

A profile may be supported on Kubernetes 1.31 in cluster A but not in cluster B due to differences in CNI, CSI, region quotas, or policies. Compatibility matrices must include environment, provider, and capability—not just major versions.

## 12. Change Classification and Risk Assessment

Classify a change before choosing a workflow.

| Class | Characteristics | Examples | Controls |
| --- | --- | --- | --- |
| Low | Narrow scope, backward-compatible, easily reversible | Docs, portal copy, app log field | Automated tests, normal release |
| Medium | Single service/capability, has dependencies | Additive app API, runtime profile patch | Contract tests, staged rollout |
| High | Shared component, stateful, many consumers | CNI, gateway, DB engine, policy enforcement | Change review, canary, maintenance, rollback plan |
| Emergency | Urgent security/availability risk | Revoke compromised key, urgent CVE patch | Incident/Security authority, audit, rapid comms |

Risk depends on blast radius, statefulness, reversibility, observability, consumer diversity, and recovery time. An application release can be High risk if it runs a destructive DB migration; a platform portal patch can be Low risk if it leaves API/runtime contracts untouched.

### What a Change Record Should Include

- Change ID and owner.
- Change type: platform/application/coordinated.
- Artifact/source/target versions.
- Affected services, tenants, clusters, and regions.
- Dependency/compatibility evidence.
- Risk class and user impact.
- Rollout/maintenance window.
- Health gates and stop conditions.
- Rollback/roll-forward/compensation.
- Communication and incident contacts.
- Validation results and completion evidence.

## 13. Platform Release Pipeline

A platform pipeline should verify **shared usability and cross-consumer impact**.

### Steps

1. Source review and artifact build with provenance.
2. Unit tests for APIs/controllers/adapters/policies.
3. Schema/CRD/API compatibility diffs.
4. Provider conformance tests.
5. Security scanning, signing, and SBOM.
6. Integration tests with representative clusters/runtimes.
7. Upgrade tests from currently supported versions.
8. Workload compatibility tests: HTTP, worker, job, stateful.
9. Sandbox/canary cluster rollout.
10. Platform SLO/health gates.
11. Release notes, compatibility matrix, and migration docs.
12. Progressive rollout and observed-state verification.

### What to Test?

- Controller reconcile success and idempotency.
- CRD conversion/webhook compatibility.
- Admission latency/deny behavior.
- DNS, CNI, gateway, TLS, and identity.
- CSI attach/mount/snapshot/restore.
- Node drain, disruption budgets, and autoscaling.
- Telemetry ingestion/freshness.
- Self-service API and operation lifecycle.
- Existing workloads on old profiles.
- Rollback/roll-forward after state changes.

A platform pipeline should include representative workload fixtures, rather than testing components only in isolation.

## 14. Application Release Pipeline

An application pipeline focuses on **code, data, business behavior, and service-level reliability**.

### Steps

1. Source review and unit tests.
2. Dependency/security scanning.
3. Image build and provenance/attestation.
4. API/event/database contract tests.
5. Integration tests with dependencies.
6. Config validation and secret-reference checks.
7. Runtime profile/capability validation.
8. Staging/production-like tests.
9. Migration precheck/backfill plan if applicable.
10. Canary/rolling/blue-green rollout.
11. Application SLIs/SLOs and business gates.
12. Release record, catalog update, and post-release observation.

### Pipelines Should Not Own Platform Internals

An app pipeline can request a runtime profile and check capabilities; it should not upgrade shared CNIs, CRDs, node images, or cluster-admin resources just to "make the deployment pass." Changes to shared infrastructure belong to platform owners and their corresponding release workflows.

## 15. Rolling Out Platform Updates

Platform rollouts typically select units by cluster, node pool, zone, region, tenant, or capability cohort.

### Example Cluster Upgrade

~~~mermaid
flowchart TD
    A[Inventory clusters and workloads] --> B[Check provider/API compatibility]
    B --> C[Upgrade sandbox cluster]
    C --> D[Run representative workload tests]
    D --> E[Canary one production cluster]
    E --> F{Platform and app health pass?}
    F -->|Yes| G[Expand cluster cohorts]
    F -->|No| H[Pause and recover]
    G --> I[Verify all observed versions]
    I --> J[Publish completion and support matrix]
~~~

### Health Gates

- Control plane/API availability.
- Node readiness, scheduling, and autoscaler.
- DNS resolution, CNI connectivity, and gateway routes.
- Storage attach/mount and data integrity.
- Workload identity and certificate validation.
- Representative app success/latency.
- Worker lag and job completion.
- Telemetry freshness and alert delivery.
- Platform operation success and error rate.

Do not just check that the cluster is `Ready`. Verify representative workloads and business paths.

## 16. Rolling Out Application Updates

Application rollouts typically select units by service revision, tenant, region, traffic percentage, or consumer cohort.

### Example Canary

~~~mermaid
flowchart TD
    A[Build and validate app artifact] --> B[Deploy to staging]
    B --> C[Verify contracts and migrations]
    C --> D[Deploy canary cohort]
    D --> E[Measure app and business SLI]
    E --> F{Gates pass?}
    F -->|Yes| G[Increase traffic gradually]
    F -->|No| H[Pause, disable flag or recover]
    G --> I[Complete rollout]
    I --> J[Update service catalog and release record]
~~~

### Health Gates

- Request success/latency by revision.
- Business outcomes and data correctness.
- Dependency errors/latency.
- Queue age, retries, and DLQs.
- Readiness, restarts, OOMs, and saturation.
- Security/auth failures.
- Feature flag cohort metrics.
- Cost/concurrency changes.

If an app deploy overloads a shared dependency, coordinate with the Data/Platform Owner, while the Service Owner retains the business rollback decision.

## 17. Coordinated Changes: When Platform and Application Must Release Together

Some changes cannot be performed independently. For example:
- The platform adds workload API v2; the app template starts generating v2 manifests.
- The platform upgrades the gateway controller to support a new route feature; the app declares the new route.
- The identity platform changes the issuer; the app updates token audiences/claims.
- The runtime profile changes shutdown semantics; the app updates its signal handler.
- The data platform upgrades the broker protocol; app producers/consumers must upgrade client libraries.

### A Coordinated Release Plan

1. Identify dependencies and owners for each artifact.
2. Publish target versions and compatibility windows.
3. The platform provides the capability/API first in dev/staging.
4. App teams update code/configs/contracts in staging.
5. Run mixed-version tests.
6. Upgrade a platform canary cohort.
7. Deploy the app canary into the supported cohort.
8. Observe platform SLOs and application SLIs.
9. Expand in dependency order.
10. Retire the old capability/contract after consumer verification.

### Dependency Graph

~~~mermaid
flowchart LR
    P[Platform API v2] --> A[Provider adapter v5]
    A --> R[Runtime profile v4]
    R --> T[Application template v3]
    T --> S[Service release using new intent]
    S --> O[Observed workload state]
~~~

The actual order depends on implementation. The goal is to prevent apps from requesting a capability before providers/adapters support it, and to avoid retiring old APIs before consumer migrations finish.

## 18. Runtime Profile Updates and Application Adoption

Runtime profiles are usually published by the platform team, but each workload decides when to adopt them.

### Platform Profile Release

- Changes defaults/limits/lifecycle behavior.
- Publishes supported providers/environments.
- Includes a new version and migration notes.
- Verifies old profiles still run during the support window.
- Includes health gates and observed state.

### Application Adoption

- Review diffs and impact.
- Check resources, probes, shutdown, scaling, and networking.
- Test in dev/staging.
- Update the profile reference in the workload intent.
- Roll out according to service strategy.
- Monitor SLOs/usage and revert if needed.

### Do Not Silently Alter `stable` Aliases

If workloads reference `stable`, the platform can change behavior without teams realizing it. For production, pin or lock profile versions; if using dynamic channels, materialize resolved versions in operation/release records with clear notification/approval semantics.

## 19. Template Updates and Application Repository Updates

Templates are platform products for new projects. Generated repositories become assets of the application team.

| Activity | Owner | Impact |
| --- | --- | --- |
| Modify template source | Developer Platform | Newly created projects |
| Publish template version | Developer Platform | Template catalog/registry |
| Change template engine | Developer Platform | Generator behavior and compatibility |
| Upgrade generated CI workflow in existing repo | Application Owner after migration PR | Single repository/service |
| Upgrade SDK/dependencies in app | Application Owner | App artifact/runtime |
| Upgrade template-generated metadata | Coordinated | Catalog/API/runtime contract |

### Template Migration Workflow

- The platform publishes a new template version and changelog.
- The catalog locates generated projects using old versions.
- Migration tools preview diffs while preserving customizations.
- App teams review/merge PRs.
- Pipelines validate builds, security, runtime, and deployments.
- The catalog records the migrated version and observed state.

**A template release does not automatically upgrade all generated repositories.** An explicit migration with an owner and testing is required.

## 20. Policy Updates and Application Remediation

Policy bundles are owned by Platform/Security; updating an application to comply with a policy is usually done by the Service Owner.

### Example: New Policy Requiring Signed Images

Platform/Security:
- Publish rule, scope, and enforcement date.
- Run audit mode to find unsigned images.
- Provide reason codes and instructions to obtain attestations.
- Provide an exception process/expiry.
- Canary enforcement and monitor deny rates.

Application Team:
- Build via a trusted pipeline.
- Publish image digest/signature/provenance.
- Update deployment references.
- Validate staging and production.
- Handle exceptions if valid justification exists.

### Policy Enforcement Is Not an App Release

A policy can block deployments without changing app code. However, remediation may require a new app release to update the base image or pipeline. Both changes must be linked in change records and consumer inventories.

## 21. Node Images, Base Images, and Container Images: Three Distinct Updates

Three concepts are often conflated:

- **Node image:** OS/kernel/agents/container runtime on worker nodes; managed by Platform Operations.
- **Base image:** foundation image that app builds inherit from; usually published by Platform or Security, selected and rebuilt by app teams.
- **Application image:** artifact containing the service's code and dependencies; owned by the Application Team.

### Ownership Matrix

| Update | Release owner | Consumer action |
| --- | --- | --- |
| Node OS/kernel patch | Platform/Infra | Apps must tolerate rescheduling/restarts |
| Container runtime upgrade | Platform | Verify runtime behavior and image compatibility |
| New approved base image | Platform/Security | Apps rebuild/test/publish new images |
| App dependency patch | Application Team | Build/test/deploy app artifact |
| App code release | Application Team | Canary and verify business behavior |

The platform can provide hardened base images, but app teams still must rebuild to pick up patches if libraries are copied into the application artifact. Upgrading the node image does not automatically patch libraries inside container images.

## 22. Managed Providers: Distinguishing Provider Maintenance from Platform/App Changes

Managed Kubernetes, databases, queues, or serverless platforms may automatically update certain components. Customers still need to determine which parts the provider manages under SLA and which parts the organization must control.

| Change | Provider | Internal Platform/Data Team | Application Team |
| --- | --- | --- | --- |
| Managed control plane patch | Executes per offering | Monitors window/compatibility | Checks API compatibility |
| Worker node image | Depends on mode/ownership | Coordinates node pools if customer-managed | Tolerates restarts/rescheduling |
| Managed DB engine patch | Executed by provider | Coordinates maintenance/backup evidence | Checks drivers/queries/connections |
| Managed broker protocol | Provider operates service | Checks bindings/quotas/monitoring | Checks client compatibility |
| Serverless host patch | Provider | Manages configs/identity/integrations | App adheres to runtime contract |
| App image release | Does not own | Provides runtime/policy | Builds and deploys |

Do not treat a provider SLA as a guarantee of your application SLO. A provider can complete maintenance within its contract, yet connection resets still require app retries/idempotency and platform alerting.

### Provider Change Notices

The Platform/Cloud Owner should track:
- Scheduled maintenance.
- API/feature deprecations.
- Region/service quota changes.
- Runtime version support.
- Network/identity behavior changes.
- Provider incident advisories.
- Backup/restore and DR semantics.

If a provider update is automatic and cannot be deferred, ensure compatibility tests, maintenance notifications, recovery routes, and service owner contacts are ready.

## 23. Release Calendars and Maintenance Windows

A shared release calendar surfaces dependencies, but it should not turn every application release into a dependency on platform maintenance.

### Platform Calendar

- Cluster upgrade windows.
- Node/OS patch windows.
- Shared service changes.
- Policy enforcement deadlines.
- API/CRD deprecations.
- Certificate/identity rotations.
- Provider maintenance.
- DR/restore exercises.

### Application Calendar

- Product launches and high-traffic events.
- Database migrations.
- API/event contract sunsets.
- Feature flag rollouts.
- Client/partner release dependencies.
- Freeze windows and batch deadlines.

### Coordinated Calendar Entries

Link change IDs, owners, affected service refs, dependencies, expected impact, rollout windows, and communications. Without tight coupling, app teams can still release independently during maintenance periods if risk policy permits.

## 24. Approvals and Change Authority

Approvals should follow **change type, risk, and blast radius**, rather than mechanically labeling a change as platform or app.

| Change | Typical decision maker | Consulted |
| --- | --- | --- |
| Additive platform API release | Platform Product/Engineering Owner | Consumer representatives |
| Cluster/node upgrade | Platform Operations Owner | SRE, Security, app owners |
| Policy enforcement | Security/Policy Owner | Platform, affected app teams |
| App feature release | Service Owner/Product Owner | SRE/QA based on risk |
| Destructive DB migration | Data Owner + Service Owner | Security/Compliance as needed |
| Identity trust/key rotation | Identity/Security Owner | Platform and app consumers |
| Emergency shared outage fix | Incident Commander / authorized operator | Platform, Security, affected service owners |
| Provider maintenance response | Cloud/Platform Owner | Data/app owners |

An approval does not replace validation. Approvers need to see diffs, consumer impacts, tests, rollout plans, and recovery evidence.

## 25. Rolling Back Platform Updates

Platform rollbacks can be complex due to shared state and multiple consumers.

### Examples

- Portal UI: roll back frontend version if API contracts remain compatible.
- Controller: rolling back the image may not suffice if CRD/object schemas changed.
- Kubernetes control plane: downgrades may not be supported.
- CNI: rollback may require node/pod restarts or provider-specific actions.
- CSI/storage: data/volume metadata may not be backward-compatible.
- Policy: rolling back a rule may reopen security risks.
- Identity key rotation: never restore trust for a compromised key.

### What a Platform Recovery Plan Needs

- Supported rollback/roll-forward direction.
- Component dependency order.
- State/schema migration constraints.
- Affected cluster/tenant inventory.
- Provider support and escalation.
- Health gates and stop conditions.
- Communication and incident roles.
- Post-recovery evidence.

Never assume every platform update has a rollback button. Some changes only support roll-forward or restore via a vendor runbook.

## 26. Rolling Back Application Updates

Application rollbacks usually revert app artifacts/configs to a previous revision, but you must still account for data and external side effects.

### Checks Before Rollback

- Can old code read the new database state?
- Have new events already been published?
- Have cache/session formats changed?
- Have consumers already relied on new API response/request behavior?
- Did the migration include destructive steps?
- Have external payment/email/fulfillment side effects already occurred?
- Can a feature flag be disabled to restore behavior?

### Choosing an Option

- Roll back image/config if the old version is state-compatible.
- Disable the feature flag if new behavior is isolated.
- Roll forward if schema/state cannot safely downgrade.
- Run compensating actions for side effects that already occurred.
- Pause rollout and isolate the cohort if impact is unclear.

The Service Owner is responsible for app rollbacks; the Platform assists when runtime/provider capabilities are the cause or shared infrastructure actions are needed.

## 27. Incidents: Identifying the Fault Domain Without Blame-Shifting

An incident may originate from a platform update yet surface through app SLIs; or originate from an app update that overloads a shared dependency.

### Example Scenario

The platform upgrades the CNI on a cluster. Following the change, several namespaces experience DNS timeouts; `orders-api` 5xx errors rise; workers retry heavily and database connections spike. You must separate:
- Platform network/DNS: routes, resolvers, policies, data plane.
- Application: retry storms, timeouts, connection pool behavior.
- Dependency: database saturation.
- Observability: is the telemetry pipeline accurately reflecting the situation?

### Incident Response

1. Assign an Incident Commander and technical lead.
2. Record timelines of platform releases, app releases, and user impact.
3. Identify affected clusters, services, cohorts, and revisions.
4. Gather DNS/network, pod, gateway, trace, database, and provider evidence.
5. Select mitigation with an owner, stop conditions, and rollback scope.
6. Verify service SLIs and business outcomes after recovery.
7. Record corrective actions for each layer.

Do not roll back both the app and the CNI simultaneously without understanding state, unless emergency mitigation requires it and the IC accepts the trade-off. Preserve evidence so root-cause investigation is not lost.

## 28. Observability: Separating Platform Health from Application Health

| Signal | Platform owner | Application owner |
| --- | --- | --- |
| Self-service API availability | Platform | Consumer reports errors/request context |
| Controller reconcile queue | Platform | Supplies valid desired intent |
| Node readiness/capacity | Platform | Declares reasonable resources |
| DNS/CNI/gateway | Network/Platform | Uses correct endpoints/bindings |
| Pod readiness implementation | Runtime mechanism | App endpoint semantics |
| Request success/latency | Shared telemetry | Service Owner owns SLO |
| Business correctness | Supports telemetry | Business/Service Owner |
| Collector ingestion | Observability Platform | Instrumentation/export config |
| Queue backlog | Broker Platform + Service Owner | Consumer processing |
| DB engine health | Data Platform | Query/connection behavior |

### Required Correlation

Each release should attach:
- Platform release ID/capability version.
- App release ID/image digest.
- Environment/cluster/region.
- Runtime profile/policy version.
- Operation ID and change record.

This lets dashboards compare workload behavior before and after platform updates and app updates. Do not put high-cardinality or sensitive data into metric labels.

## 29. SLOs and Success Criteria for Each Update Type

### Platform SLOs

- Self-service API availability.
- Provisioning/reconcile success and latency.
- Cluster/control plane availability.
- DNS/gateway/network success.
- Identity/secret integration.
- Telemetry ingestion freshness.
- Upgrade/maintenance success.
- Platform incident blast radius.

### Application SLOs

- Request availability and latency.
- Worker processing success / oldest message age.
- Scheduled job completion/deadlines.
- Business transaction correctness.
- Dependency availability/latency.
- Data freshness/consistency.
- User-visible error rate.

### Coordinated Success

A platform update may meet its platform SLO yet an application still fails because it cannot tolerate connection resets. An app update may pass unit/integration tests yet generate load exceeding shared cluster capacity. Therefore, measure both individual SLOs and end-to-end outcomes; owners retain their respective accountabilities.

## 30. Deprecation and Lifecycle Management

Platform capabilities and application contracts can have different retirement schedules.

### Platform Deprecation

- Old APIs/CRDs/profiles/policies/adapters are marked deprecated.
- The catalog identifies consumers and owners.
- The platform provides replacements, migration docs, and support windows.
- App teams upgrade manifests/configs/templates as planned.
- The platform tracks adoption and exceptions.
- Capabilities are retired once consumer inventory/evidence passes.

### Application Deprecation

- Old service/API/event versions are marked.
- Service Owners notify consumers.
- Consumer teams switch to the new contract.
- Data/job/partner dependencies are verified.
- Old producers/endpoints are stopped.
- Schemas/routes/fields are removed after retention and recovery windows.

### Do Not Retire a Platform Capability While Apps Still Depend on It

The platform can end support per security/EOL deadlines, but it needs a consumer inventory and migration path. For severe risks, earlier blocking may be necessary; this requires exception governance, escalation, and communication.

## 31. Ownership Matrix for Coordinated Changes

| Task | Platform Team | Application Team | Security/Data/SRE |
| --- | --- | --- | --- |
| Publish runtime/API capability | A/R | C | Security C |
| Declare app requirements | C | A/R | Data/Security C |
| Compatibility matrix | A/R | R (confirms consumers) | C |
| Build app artifact | I/C | A/R | Security C |
| Upgrade cluster/provider | A/R | I/C | SRE C, provider C/R |
| Migrate app schema | C | A/R or Data Owner | Data A/R |
| Update policy | A/R with Security | C/remediate | Security A |
| App rollout/canary | C (supports) | A/R | SRE C |
| Platform canary | A/R | C/validate workloads | SRE C |
| Incident coordination | R by fault domain | R by fault domain | IC A |
| Final service acceptance | C | A/R | Business/Data C |
| Capability retirement | A/R | R (migrate consumers) | Security/Data C |

Actual RACI requires a single Accountable owner for each decision. The table above illustrates common roles; it does not replace organization-specific ownership.

## 32. Practical Example: Upgrading Cluster and Releasing Checkout Feature in the Same Week

**Context:** The Platform Team wants to upgrade the cluster from Kubernetes 1.30 to 1.31, updating node images and the gateway controller. The Checkout team wants to release `orders-api` with API v2, adding `fulfillmentRegion` and increasing worker concurrency.

### Step 1 — Separate Change Records

Platform change:
- Cluster/provider versions.
- Node pools and gateway controller.
- Supported APIs/CRDs.
- Maintenance window and cluster canary.

Application change:
- Image digest / API v2.
- Database/event schema migration.
- Runtime profile/concurrency.
- Business canary and rollback.

### Step 2 — Dependency Analysis

The new gateway controller requires a new API route version; app v2 wants to use the new route field. Higher worker concurrency increases database connections. Cluster upgrade node drains may restart workers while queues have a backlog.

### Step 3 — Sequencing

1. Platform tests the gateway controller on sandbox/cluster canary.
2. Publish capability and compatibility matrix.
3. Checkout tests API v2/route in staging.
4. Checkout verifies worker drain/idempotency and DB connection budget.
5. Platform upgrades one production cohort.
6. Checkout deploys the app canary into the supported cohort.
7. Observe gateway 5xx, API latency, DB saturation, worker lag, and business correctness.
8. Expand each rollout according to health gates.

### Step 4 — Stop Conditions

- Platform: gateway route acceptance fails, DNS/network errors, or node readiness misses targets.
- Checkout: request success/latency degrades, misrouted orders, worker DLQs, or DB connection saturation.
- Coordinated: telemetry is stale/unknown or cohort impact cannot be isolated.

### Step 5 — Recovery

If the gateway controller causes widespread errors, Platform halts the cluster cohort and follows its recovery contract. If app v2 causes business behavior bugs, Checkout disables the feature flag or rolls back the app if data-compatible. If both interact, the IC coordinates mitigation while keeping the two change records linked.

### Step 6 — Completion

- Platform verifies observed cluster/gateway versions and platform SLOs.
- Checkout verifies app revision, data migration, API usage, and business SLIs.
- Catalog updates desired/observed capabilities and service releases.
- Post-change review documents dependency tests to add.

## 33. Anti-Patterns When Mixing Platform and Application Updates

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Platform team deploys app code for service owners | Ambiguous business ownership | Service Owners manage app releases |
| App pipeline upgrades shared CNI/CRDs itself | Blast radius exceeds app authority | Platform release workflow |
| Combining cluster upgrade and DB migration in one change | Hard to isolate root cause/rollback | Separate change records, dependency links |
| Every app waits for platform releases | Platform becomes a bottleneck | Compatibility contracts and independent trains |
| Platform update without consumer inventory | Old workloads break | Catalog/runtime inventory |
| App update without checking runtime capability | Deploy fails or misbehaves | Preflight capability negotiation |
| Treating template updates as app migrations | Customizations overwritten | Explicit generated-project migrations |
| Treating node patches as base-image patches | App libraries remain unpatched | Distinguish node/base/app images |
| Ignoring managed provider maintenance | Unexpected restarts/connection resets | Provider notices and resilience tests |
| Rolling back platform and app simultaneously | Loss of evidence, skewed state | Recovery scoped by fault domain |
| One aggregate dashboard for all releases | Canary failures masked | Version/cohort correlation |
| No owner for coordinated changes | Missed dependencies | Named change coordinator/owners |

## 34. Metrics for Evaluating the Two Release Trains

| Metric | Platform update | Application update |
| --- | --- | --- |
| Change failure rate | Upgrades causing platform incidents | Releases causing app incidents |
| Rollout duration | Cluster/capability cohort | Service/traffic cohort |
| Rollback/roll-forward rate | Platform recovery frequency | App recovery frequency |
| Compatibility test escape | Workload/provider regressions | Consumer/data regressions |
| Consumer migration lead time | Adoption of new capabilities | Adoption of API/schema/app releases |
| Blast radius | Tenants/clusters/workloads affected | Users/services/dependencies affected |
| SLO impact | Platform SLO burn | Application SLO burn |
| Maintenance toil | Ops hours per platform release | Team hours per app release |
| Version drift | Cluster/capability divergence | App/profile/config divergence |
| Change coordination overhead | Cross-team dependency effort | Consumer/partner migration effort |

Measuring separately helps pinpoint whether bottlenecks belong to the platform product, app engineering, or coordination. Do not incentivize lower change failure rates by delaying all changes; the goal is frequent changes with controlled risk.

## 35. Pre-Update Checklist

### Classification and Ownership

- [ ] Identify whether the change is platform, application, or coordinated.
- [ ] Record artifact/source/target versions and immutable digests.
- [ ] Assign an accountable owner, executor, and approver.
- [ ] Identify affected consumers, services, tenants, clusters, and regions.
- [ ] Link dependent change records.

### Compatibility and Validation

- [ ] Check provider/runtime/API/schema compatibility.
- [ ] Verify old/new versions coexist within the rollout window.
- [ ] Test representative HTTP, worker, job, and stateful workloads.
- [ ] Check data migrations, queue retention, identity, networking, and secrets.
- [ ] Define health gates, stop conditions, and telemetry freshness.
- [ ] Ensure staging/sandbox is production-like enough for the failure modes being tested.

### Rollout and Recovery

- [ ] Choose cohorts matching the blast radius.
- [ ] Have a maintenance/communication plan if shared capabilities are affected.
- [ ] Test app graceful shutdown/drain and idempotency.
- [ ] Define rollback/roll-forward/compensation upfront.
- [ ] Have provider escalation and on-call contacts ready.
- [ ] Verify observed state after rollout.

### Post-Update

- [ ] Platform SLOs and app SLIs meet targets.
- [ ] Business outcomes and data correctness are confirmed.
- [ ] Catalog updates desired/observed versions.
- [ ] Deprecations/adoption/exceptions are tracked.
- [ ] Release notes, runbooks, and support matrices are updated.
- [ ] Post-change review documents lessons and action owners.

### Self-Check Questions

1. What is the core difference between a platform update and an application update?
2. Why does upgrading a node image not automatically patch libraries inside an application image?
3. When a new runtime profile is published, who decides which workloads adopt it?
4. Why should platform releases and application releases have separate release trains?
5. When do two releases require a coordinated rollout?
6. An application release spikes database connections right after a CNI upgrade; who needs to join the incident and why?
7. Why does managed provider maintenance still require application resilience tests?
8. Who is responsible for upgrading a repository generated from an old template?
9. Why is cluster `Ready` insufficient to prove a platform upgrade succeeded?
10. When rolling back a platform component is unsupported, what recovery path should be prepared?
11. How do you determine when a platform capability can be retired?
12. What metadata needs to link a platform release to an app release for incident investigation?

**Conclusion:** Distinguishing platform updates from application updates enables the IDP to evolve in an orderly way while keeping ownership clear. The Platform Team is responsible for releasing, verifying, and operating shared capabilities; the Application Team is responsible for service code, config, data, business behavior, and adoption; and Security, Data, SRE, and providers participate according to controls and dependencies. The two release trains should stay independent when contracts are stable, coordinate when dependencies exist, and share consumer inventories, compatibility matrices, health gates, observed-state evidence, and recovery plans. When every change has a concrete owner, scope, version, and success criteria, the organization can upgrade the platform frequently while shipping application features with minimal disruption to developers and end users.
