# Separating Application Configuration from Shared Cluster Operations Configuration

## 1. Problem: One Application Changes—Why Can the Whole Cluster Be Affected?

In an **Internal Developer Platform (IDP)**, the platform team builds golden paths so developers can scaffold services, provision resources, and deploy under consistent guardrails. When a system has only a few workloads, letting each application's chart bundle its Deployment, DNS, ingress controller, network policies, logging agent, and node pool settings may look convenient. Yet this quickly creates **blurred ownership boundaries**.

Suppose the Checkout team manages `orders-api`, an HTTP API running in a shared Kubernetes cluster. A developer wants to raise the memory limit and adjust `/readyz`. However, the application's Helm chart also includes a shared `ClusterRole`, gateway settings, logging collectors, and cluster-wide defaults. A single run of the application deployment pipeline can overwrite rules other teams rely on.

Three notable consequences follow:

1. **Larger blast radius than necessary:** changing one workload setting can impact the whole environment.
2. **Overly broad execution permissions:** the application pipeline needs cluster-admin or equivalent rights to install shared resources.
3. **Hard governance and recovery:** nobody knows which team has authority over a field, which revision is the source of truth, or which rollback will break other services.

**Core principle:** separate configuration by **blast radius, ownership, and change lifecycle**, not merely by YAML file extensions. Applications own business decisions and runtime parameters within supported contracts; the platform owns shared infrastructure operations, mandatory policies, and contract enforcement.

### Learning objectives

After this lesson, you will be able to:

- Distinguish application configuration, workload/runtime configuration, tenant configuration, and cluster/platform configuration.
- Build an ownership, update-permission, source-of-truth, validation, and rollback matrix for each configuration layer.
- Design project templates, self-service APIs, and GitOps repositories for developer self-service without requiring cluster-admin.
- Understand Kubernetes namespace-scoped/cluster-scoped boundaries, RBAC, admission, NetworkPolicy, quotas, secrets, and shared resources.
- Decouple application release cycles from upgrades to CNI, DNS, gateways, autoscalers, and observability stacks.
- Detect drift, handle concurrent changes, and verify observed state without wiping valid customizations.
- Measure impact on reliability, security, and developer experience.

## 2. Four Configuration Layers That Should Be Modeled Separately

A mature IDP typically manages **four layers** rather than just "app YAML" and "cluster YAML":

| Layer | Examples | Decision owner | Blast radius |
| --- | --- | --- | --- |
| **Application/business** | Feature flags, client timeouts, API routes, business rules, app log levels | Service Owner | Service/consumer behavior |
| **Workload runtime** | Image digest, CPU/memory requests, min/max replicas, health, shutdown, secret refs | Service Owner within platform-supported profile | Workload and declared dependencies |
| **Tenant/environment** | Namespace/project, ResourceQuota, RBAC mappings, network egress bindings, deploy allowances | Platform + team owner per contract | One team/environment or workload group |
| **Shared platform/cluster operations** | CNI, CoreDNS, Gateway controller, admission, node pools, shared cert issuers, telemetry collectors | Authoritative Platform/Security/SRE | Multiple teams, namespaces, potentially the entire cluster |

This is a **responsibility classification**, not a claim that every namespace-scoped resource belongs to the application team. A `ConfigMap` inside a namespace may hold platform-managed settings; conversely, a service's endpoint request may be reconciled by the platform into a route on a shared controller.

### Commonly confused resources

- `Service`, `Deployment`, or `HTTPRoute` can be **workload** resources even when scaffolded from a platform template.
- `NetworkPolicy` can hold both platform-owned baseline isolation rules and platform-approved app-specific egress rules.
- `ResourceQuota` usually belongs to **tenant policy**; application pipelines should not edit it just because it sits inside their namespace.
- `ClusterRole`, `CustomResourceDefinition`, node configs, and cluster-scoped webhooks are **platform capabilities**, never updated by an arbitrary project chart.
- A `ConfigMap` may hold non-sensitive data that still impacts apps immediately; resource kind alone does not determine edit rights.

**The goal is a granular ownership map by resource, field, or capability**, rather than a crude rule like "anything inside a namespace can be edited freely by developers."

## 3. Three Boundaries: Decision, Execution, and Incident Responsibility

Clean configuration separation must distinguish:

1. **Decision ownership:** who decides the value? For example, developers pick memory within range; Security decides whether privileged workloads are allowed.
2. **Execution ownership:** who holds credentials/automation to apply it? Developers may request a private route, while the gateway controller programs the dataplane.
3. **Operational ownership:** who maintains and fixes it when broken? App teams own readiness logic; the platform team owns shared DNS/gateways/controllers.

Someone authorized to submit a **request** does not need—and must not hold—tokens to mutate the entire underlying infrastructure directly.

### Reference responsibility matrix

| Surface | Application Team | Platform Team | Security/Policy | Change path |
| --- | --- | --- | --- | --- |
| Application feature flags | Picks/tests | Provides config delivery if needed | Sets sensitive bounds | App repo/config service |
| Image and rollout intent | Builds, selects revision, approves deploy | Provides CD/GitOps controller | Image/provenance policy | App pipeline + workload contract |
| CPU/memory, bounded scaling | Proposes/tunes | Supplies profiles and quotas | Safety constraints | Validated self-service/PR |
| Namespace/resource quotas | Requests capacity | Manages tenant boundaries | Environment rules | Platform tenant API/policy |
| Service DNS/ingress | Declares hostname, path, consumers | Manages gateway/issuer & route reconciliation | Approves public exposure | Endpoint intent |
| CNI/CoreDNS/gateway controllers | Consumes capability | Installs/upgrades/operates | Reviews security risks | Platform infrastructure repo |
| Cluster RBAC/admission | No direct edits | Provides enforcement | Owns policy requirements | Platform/security change process |
| App logs/traces | Instruments, owns business SLIs | Shared collectors/backends & default agents | Retention/redaction policies | App + platform contracts |
| Incidents | Investigates code/service behavior | Investigates shared cluster dependencies | Supports policy incidents | Runbooks and escalation |

**This table is a suggested split; actual accountable owners must be published by the organization.** One team may hold multiple roles while preserving strict permission boundaries in automation.

## 4. Architecture Overview: Two Independent Lifecycles Connected by a Shared Contract

~~~mermaid
flowchart TD
    D[Developer / Application Team] --> A[Application source + WorkloadIntent]
    A --> C[Application CI: test, build, artifact]
    C --> G[App deployment desired state]
    P[Platform Team] --> I[Platform infra/config source]
    I --> O[Platform GitOps / Infrastructure controllers]
    O --> S[Shared runtime: DNS, CNI, gateway, nodes, admission]
    G --> V[Validation + auth + workload policy]
    S --> V
    V --> W[Namespace workload resources]
    W --> R[Observed health / logs / metrics]
    S --> R
    R --> K[Service catalog + status links]
    E[Self-service API / runtime profiles] --> V
    E --> G
~~~

The diagram highlights: **the platform establishes capabilities**, while **applications declare needs** to consume them. Both sides meet at the contract/schema/policy boundary and observed state—never needing shared deploy privileges or the same sync pipeline for everything.

### Two distinct promises

- **Application delivery contract:** given a valid image/config, the system deploys the right workload, identity, route, and health within supported bounds.
- **Platform capability contract:** for shared services like DNS, CNI, ingress, and telemetry, the platform operates published versions, capacity, policies, compatibility, and incident response.

The Application Team can roll back `orders-api` without rolling back CoreDNS; the Platform Team can canary-upgrade telemetry collectors without pushing commits to every application repository.

## 5. Separate by Blast Radius, Not Just Directory or Namespace

A namespace is a helpful administrative scope, yet **is not by itself an absolute security boundary**. A Pod with host-level privileges, an overly broad RoleBinding, or a misconfigured NetworkPolicy can reach beyond intended scope. Kubernetes also contains many cluster-scoped resources and shared node/network mechanics.

### Classification by blast radius

| Scope | Example change | Who must review? |
| --- | --- | --- |
| Single process | Log level or single-instance feature flag | App owner and app tests |
| Single workload | CPU limit, health path, Deployment image | App owner + platform validation |
| Single namespace/team | Shared quota, default network policy | Platform tenant operator + team owner |
| Single cluster | Admission webhook, CoreDNS, CNI, node plugin | Platform change process with broad testing |
| Multi-cluster/organization | Root certificate trust, global DNS zones, org policies | Platform/Security with rollout and incident plans |

**Governance rule:** the wider the blast radius, the stronger the separation needed in repositories, change reviews, credentials, and rollout steps. A CNI change must never be triggered accidentally just because a developer updated an HTTP service chart.

## 6. Defining Sources of Truth for Each Configuration Layer

"Config in Git" is a good start, but insufficient. You must specify **which Git repo**, **which path**, **which controller**, and **which fields** are authorized for reconciliation.

### Reference repository layout

~~~text
# Logical layout; organizations are not required to match these exact repo names.
application repository (team-checkout)
  source/
  tests/
  app-config/
  workload-intent/
  docs/

application delivery repository or platform-managed deploy branch
  workloads/
    dev/
    staging/
    production/

platform configuration repository
  clusters/
    cluster-a/
      networking/
      dns/
      gateway-controller/
      node-pools/
      observability/
      admission-policies/
  tenants/
    team-checkout/
      quotas/
      identity-bindings/
      namespace-baselines/
  profiles/
    runtime/
    endpoint/
    scaling/
~~~

These directories represent **responsibility scopes**; real implementations may split repositories differently. What matters is that application pipelines **cannot arbitrarily modify** `clusters/...` during app deploys. Team needs like quota increases go through a **self-service API** or owner-approved PR against the platform source, not by granting teams cluster-admin.

### Do not rely solely on Git permissions

Git branch protection secures source review, yet cannot guarantee runtime safety if the CD service account holds excessive privileges. Pair it with **scoped credentials**, admission/policy checks, secret management, and target-environment reconciliation.

## 7. Separate File Format from Responsibility Type

Common anti-patterns include:

- An app's `values.yaml` sets `clusterRole.create=true` and `installCni=true`, allowing every app deploy to alter cluster permissions.
- A monolithic GitOps Application manages both `orders-api` Deployment and CoreDNS/node autoscalers; syncing the app risks deleting shared resources.
- All teams edit one shared gateway `ConfigMap` because "all config lives in YAML."
- A developer supplies `serviceAccountName: cluster-admin` in a self-service form.
- The platform updates shared logging agents by committing PRs into every app repo, blocking teams and obscuring running versions.

**Filenames do not create security boundaries.** A Helm chart can emit cluster-scoped resources; a namespace-scoped resource can hold critical policy. Enforce boundaries against **rendered manifests, permissions, and field ownership**.

### Checklist when encountering a new resource

1. How many workloads/teams depend on this resource?
2. Who has authority over its lifecycle?
3. If deleted/rolled back, which services break?
4. From which source can it be reconstructed?
5. Who may apply changes, and do other controllers write to it?
6. What appears in audits and the service catalog if it drifts?

## 8. Application Config Contract: Business Semantics Owned by the Team

Applications should manage values tied to their own logic: feature toggles, dependency timeouts, log levels, business retry rules, API settings, and application parameters.

### Example application declaration

~~~yaml
# app-config.yaml - app-defined schema
apiVersion: app.example/v1
kind: ApplicationConfig
service: orders-api
settings:
  paymentClientTimeoutMs: 1500
  featureFlags:
    useNewValidation: false
  logLevel: info
dependencies:
  inventoryServiceRef: component:default/inventory-api
  ordersDatabaseRef: database:checkout-prod/orders
~~~

Fields carry meaning **only within the application contract**. `paymentClientTimeoutMs` is Checkout's decision based on SLOs and retry budgets. `inventoryServiceRef` and `ordersDatabaseRef` are **references**; they do not automatically grant network or database access. Backends, secret managers, and network control planes must authorize the corresponding bindings.

### Handling dynamic configuration

- Some values load at process startup and require a rollout/restart.
- Certain feature flags update dynamically via a config service.
- Settings affecting business correctness need validation, auditing, and rollback semantics.
- Delivery may use files, environment variables, or remote config, provided propagation delay, caching, failure behavior, and rollback are documented.
- Never turn secrets or mandatory security policies into feature flags developers can switch off.

**The Application Team owns value semantics; the platform owns reliable delivery mechanisms.**

## 9. Workload Intent: Developers Request Runtime Capabilities, Not Cluster Administration

Alongside application config, developers configure **how the program runs**: image, port, health contract, resource profiles, replicas, secret references, endpoint exposure, and observability.

### Provider-neutral WorkloadIntent example

~~~yaml
# Illustrative IDP schema, NOT a built-in Kubernetes CRD.
apiVersion: idp.example/v1
kind: WorkloadIntent
metadata:
  name: orders-api
  ownerRef: group:default/team-checkout
spec:
  environment: production
  workloadType: onlineService
  artifact:
    imageRef: registry.example.internal/checkout/orders-api
    digest: "sha256:REPLACE_WITH_REAL_DIGEST"
  runtime:
    profileRef: http-standard@3.2.0
    port: 8080
    resources:
      memoryLimit: 1Gi
    scaling:
      minReplicas: 2
      maxReplicas: 8
    health:
      readinessPath: /readyz
      livenessPath: /healthz
    lifecycle:
      terminationGraceSeconds: 60
  access:
    exposureProfileRef: org-private-http@2.1.0
    dependencyBindings:
      - component:default/inventory-api
  observability:
    profileRef: standard-http
~~~

**What matters most is what is ABSENT**: no `clusterAdminRole`, `cniConfig`, `nodePoolCredentials`, `rawAdmissionWebhook`, or `helmExtraClusterResources`. Users declare requirements; the runtime control plane picks providers and enforces guardrails.

### A schema-valid manifest is not an authorized request

`ownerRef` may be syntactically valid while the caller does not belong to that team. `dependencyBindings` may point to real resources whose owner has not granted access. `maxReplicas=8` may fit the profile while team quota falls short. The self-service API must validate identity, scope, policies, and provider capabilities **before** side effects and **re-verify** at apply time.

## 10. Platform Cluster Configuration: Separate Versions and Owners

Platform configuration covers components shared across many workloads:

| Group | Provided capability | Owner and upgrade path |
| --- | --- | --- |
| Network dataplane | CNI, policy enforcement, pod/service routing | Platform networking |
| DNS | Cluster DNS, private zones, forwarding | Platform/network |
| Gateway/ingress | Listeners, routing controllers, certs/issuers | Platform edge/network |
| Nodes & capacity | Node images, pools, autoscalers, taints, upgrades | Platform infrastructure |
| Admission & RBAC | Namespace guardrails, authorization, constraints | Platform/security |
| Observability | Metrics/logs/traces pipelines, collectors, alert substrate | Platform/SRE |
| Storage primitives | CSI/storage classes/volume policies | Platform storage |
| Workload identity | OIDC federation, service account integration, secrets | Platform/security |
| Cluster lifecycle | Control plane/version upgrades, control service backup/DR | Platform infrastructure |

**Shared components may live outside Kubernetes**, such as cloud DNS, IAM, private gateways, or managed databases. Separating ownership remains vital even without in-cluster YAML.

### Illustrative platform-owned config

~~~yaml
# platform-cluster-policy.yaml: internal DSL, not a standard policy engine
apiVersion: platform.example/v1
kind: ClusterCapabilityBundle
metadata:
  name: cluster-a-shared-runtime
  ownerRef: group:default/platform-team
spec:
  clusterRef: cluster-a
  capabilities:
    dnsProfileRef: cluster-dns@5
    networkProfileRef: restricted-cni@4
    gatewayControllerRef: internal-gateway@3
    telemetryCollectorRef: otel-platform@6
    workloadIdentityRef: workload-oidc@2
  guards:
    allowPrivilegedWorkloads: false
    requireApprovedImage: true
    enforceOwnerQuota: true
~~~

Do not apply this directly with `kubectl apply`; it illustrates a **versioned contract** maintained by the platform. Real deployments need dedicated APIs/IaC/controllers and validation confirming capabilities exist on the cluster.

## 11. Tenant Configuration: An Intermediate Layer Not to Be Overlooked

Certain settings are neither app-specific nor global to every namespace. They belong to **tenant/team/environment**: namespace creation, resource quotas, RoleBindings, default egress, workload identity trust, and budgets.

### Why a tenant layer is needed

One team may run five services in the same environment. If every service chart creates `ResourceQuota` and namespace RBAC, deployments overwrite each other. If all quotas live inside global cluster config, self-service quota bumps for one team require editing global cluster config. Separating **tenant configuration** lets the platform delegate rights and bounds at the right scope.

| Decision | Requester | Enforcer | Scope |
| --- | --- | --- | --- |
| Create namespace/team project | Team owner | Tenant provisioner | Team + environment |
| Raise CPU request quota | Team owner with justification | Authorized capacity/tenant controller | Namespace/team |
| Register workload identity binding | Service/team owner | Identity provisioner | Workload and resource bindings |
| Open egress to approved dependency | Service Owner | Network policy controller | App/namespace per profile |
| Alter namespace default-deny | Not an arbitrary app choice | Platform/security | Namespace baseline |
| Update cluster-wide CNI | Not app self-service | Platform ops | Cluster |

### A namespace is a scope, not proof of full ownership

Kubernetes RBAC can let a service account update Deployments in a namespace without letting it edit RoleBindings, another team's Secrets, or baseline NetworkPolicies. Define granular permissions. **Never grant `*` across all namespace resources** merely because a team "owns the namespace"; that invites privilege escalation and guardrail bypasses.

## 12. RBAC, Service Accounts, and Least Privilege at Enforcement Points

Configuration boundaries cannot rest on portal warnings alone. Application pipeline permissions must suffice for **approved workload deployments**, never for mutating the shared cluster control plane.

### Separating identities

- **Requester identity:** the SSO user requesting a deploy; used for authorization.
- **Workload identity:** the running app's identity; scoped solely to granted dependencies.
- **Application deploy identity:** controller/CI deploying workloads scoped to approved resources and namespaces.
- **Tenant provisioner identity:** creates namespaces/quotas/bindings within scope.
- **Platform operator identity:** applies CNI, DNS, node pool, admission, or shared controller changes.
- **Break-glass identity:** tightly controlled, audited, time-bound emergency access; never the default deploy token.

### Narrowly scoped deployer Role example

~~~yaml
# Reference example: review carefully before applying.
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-api-deployer
  namespace: checkout-prod
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    resourceNames: ["orders-api"]
    verbs: ["get", "patch", "update"]
  - apiGroups: [""]
    resources: ["services"]
    resourceNames: ["orders-api"]
    verbs: ["get", "patch", "update"]
~~~

This is **one piece of an RBAC design**, not a complete deploy pipeline: `create` with `resourceNames` has special API authorization limits and may require a provisioner for initial creation; controllers may need read access to namespaces/ReplicaSets/Events for status; update/patch alone can still break deployments without admission policies. Separate initial creation, updates, status reads, and rollbacks around your real model.

**Never grant `ClusterRoleBinding cluster-admin` to application pipelines** to work around deploy errors. If an action requires namespace or route privileges, expose a scoped, validated API/automation instead.

## 13. Admission, Policy-as-Code, and Multi-Layer Validation

A golden path can emit safe initial manifests, yet developers or other automation may alter YAML later. Mandatory controls must live **at enforcement points**.

~~~mermaid
sequenceDiagram
    participant D as Developer
    participant A as Self-service API
    participant P as Identity / Policy
    participant G as Workload GitOps Controller
    participant K as Kubernetes / Runtime Provider
    participant O as Observability
    D->>A: Submit WorkloadIntent + override
    A->>P: Validate owner, profile, quota, bindings
    P-->>A: Decision + policy version
    A->>G: Approved desired workload revision
    G->>K: Apply with scoped identity
    K->>K: Admission, quota, RBAC, provider checks
    K-->>G: Resource IDs + admission/result
    G->>O: Observe rollout, health and config revision
    O-->>A: Ready, partial failure or denied
    A-->>D: Actual status + remediation
~~~

### Complementary validation layers

| Layer | Strength | Limitation |
| --- | --- | --- |
| Portal/form | Guides users to valid paths, explains | Easily bypassed; not a security boundary |
| Repo schema/lint | Early feedback on types, enums, ranges | Unaware of live quotas and provider state |
| CI policy | Checks artifacts, manifests, provenance | Can go stale by apply time |
| Self-service API | Requester/owner auth, quotas, intent validation | Does not replace provider RBAC/admission |
| Admission/provider | Blocks actual created/mutated objects | Unaware of full business logic |
| Reconciler/observer | Detects drift and verifies observed state | Has latency; needs clear permissions/logs |

Someone submitting `ownerRef=team-platform` must not gain higher quota merely because the field parses. Nor can a cluster-admin GitOps controller assume "CI passed" if abused to apply unverified resources.

## 14. ConfigMap, Secret, and Mechanisms for Injecting Config into Processes

Non-sensitive configuration can enter via environment variables, mounted files, or remote config services. Still, clarify **who edits it**, **when changes take effect**, and **whether apps must restart**.

### Application-owned ConfigMap example

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-api-app-settings
  namespace: checkout-prod
  labels:
    app.kubernetes.io/name: orders-api
data:
  LOG_LEVEL: "info"
  PAYMENT_TIMEOUT_MS: "1500"
  INVENTORY_SERVICE_REF: "component:default/inventory-api"
~~~

An application team can manage values via a protected source repo. However, **ConfigMaps are not for secrets**, and whether a ConfigMap mounts via `subPath` or loads into environment variables changes update semantics. Environment variables typically require pod restarts/rollouts to pick up new values; volume mounts update with propagation delay and require app reloading; never assume every ConfigMap edit reloads apps instantaneously.

### Reference secrets, never copy secret values

~~~yaml
env:
  - name: PAYMENT_TIMEOUT_MS
    valueFrom:
      configMapKeyRef:
        name: orders-api-app-settings
        key: PAYMENT_TIMEOUT_MS
  - name: PAYMENT_API_TOKEN
    valueFrom:
      secretKeyRef:
        name: orders-api-payment-credentials
        key: token
~~~

This illustrates the Kubernetes **referencing mechanism**; securing it still requires encryption at rest, RBAC, rotation, secret managers/controllers, and auditing. Secrets must never appear in Git, logs/plans, or catalogs. Where workload identity federation applies, prefer avoiding long-lived static tokens.

### Never let apps own shared secret stores and IAM policies

Application Teams may request "workload A needs to read secret B," yet authorization must involve **the workload owner**, **the data/secret owner**, and **policy**. App teams must never grant themselves read access to every secret in a namespace by editing RoleBindings.

## 15. Sample Deployment: App Owns Workload, Platform Retains Control Plane

Below is a partial namespace-scoped application manifest. **This is an educational example**, insufficient on its own for production deployment.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: checkout-prod
  labels:
    app.kubernetes.io/name: orders-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: orders-api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: orders-api
    spec:
      serviceAccountName: orders-api-runtime
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: registry.example.internal/checkout/orders-api@sha256:REPLACE_WITH_VERIFIED_DIGEST
          ports:
            - name: http
              containerPort: 8080
          envFrom:
            - configMapRef:
                name: orders-api-app-settings
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              memory: 768Mi
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            failureThreshold: 24
            periodSeconds: 5
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
          securityContext:
            runAsNonRoot: true
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
~~~

Here `serviceAccountName` **merely references** an identity provisioned by a trusted mechanism. The application chart needs no permission to create cluster-level OIDC federation or IAM roles. `runAsNonRoot` requires a compatible image; probes need real endpoints; digests must be valid. When HPA manages `replicas`, establish clear **field ownership** so GitOps does not overwrite the autoscaler repeatedly.

### What does the platform provision beforehand?

- Namespace `checkout-prod` with owner, quotas, and RBAC boundaries.
- Approved service account and identity bindings.
- Default network isolation alongside dependency bindings.
- Runtime controllers, DNS, gateways, admission, observability, and node capacity.
- Profiles/schemas/limits used by the deployer to validate workloads.

There is no reason for `orders-api` Deployment YAML to recreate any of those shared services.

## 16. Networking: Separate Connectivity Requests from Shared CNI/DNS Config

An app may need private ingress and connectivity to `inventory-api`. That is **workload intent**. Installing CNI, altering cluster DNS forwarding, or swapping gateway controllers are not application changes.

### Two types of decisions

| Workload intent | Platform-managed mechanism |
| --- | --- |
| "Let `orders-api` call `inventory-api` over HTTPS" | Policies/gateways/DNS manage identity, routes, and egress |
| "Let a partner call `/v1/orders`" | External exposure approval, ingress gateway, TLS issuer, rate limits |
| "Worker reads queue `payment-events`" | Bindings, identity, broker network connectivity |
| "API runs on port 8080" | Service routing, LB/controllers, and namespace isolation |
| "Service needs internal metrics scraping" | Scrape/collector policies, RBAC, telemetry backend |

Never let clients submit raw namespace-wide `NetworkPolicy` objects or edit CoreDNS ConfigMaps to reach a domain. If the organization supports FQDN-based egress, expose a reviewed **egress binding/connector**; standard Kubernetes NetworkPolicy itself has no FQDN field.

### An incident-prone workaround

If developers cannot reach `inventory-api` due to misconfigured DNS resolvers, never inject `hostAliases` or `/etc/hosts` entries into pods as a "standard fix." That masks platform bugs, creates drift, and breaks whenever endpoints move. The platform team must fix root causes inside managed DNS/discovery.

## 17. Identity and TLS: Application Requests, Platform Provisions and Operates

A service may require mTLS, secrets, or tokens to call dependencies. However, **issuance, rotation, and trust roots** are shared capabilities.

### Principles

- Application Teams own business requirements and authorization rules.
- Platform/Security own issuers, workload identity trust, rotation policies, and issuance rights.
- Dependency connections rely on **approved bindings**, never arbitrary IAM roles.
- Secret managers and token brokers keep audit logs; plaintext credentials stay out of manifests.
- Certificate rotation must be tested against app/client trust stores before changing shared roots.
- A CA/root trust change can affect hundreds of services, warranting dedicated releases and compatibility windows.

### Layered resolution example

~~~text
Application intent:
  needs: call inventory-api with service identity
  scope: production, group team-checkout

Platform resolve:
  caller authorization + dependency owner approval
  -> workload identity orders-api-prod
  -> scoped audience/permission
  -> TLS trust profile + network path
  -> audited binding and provider resources

Runtime:
  application receives short-lived credential/identity
  application calls inventory-api with authorization
~~~

Never assume a "valid" certificate proves business authorization. mTLS authenticates an identity within a trust model; app/API policies still decide what that identity is allowed to do.

## 18. Observability: Apps Emit Signals, Platform Operates Collection Pipelines

Application teams need logs, metrics, and traces to track request latency, worker lag, or job deadlines. Yet each app must not deploy its own cluster-wide `DaemonSet` collector with node permissions and arbitrary export configs.

### Shared responsibilities

| App Team | Platform Team |
| --- | --- |
| Instruments business-meaningful spans/metrics | Provides SDK guidance, collector/backend availability |
| Sets service names, trace context, and approved attributes | Standardizes telemetry metadata, routing, and retention |
| Builds business SLIs/SLOs, alerts, and runbooks | Supplies default dashboards, platform SLIs, alert substrates |
| Redacts sensitive payloads before logging | Enforces retention, RBAC, pipeline filtering, and storage policies |
| Investigates app, downstream, and code bugs | Investigates collectors, ingestion, and shared telemetry outages |

Adding an app metric should not require editing a collector DaemonSet. Upgrading collectors or swapping exporter endpoints should be tested independently from app deployments. Telemetry has propagation delay; the catalog must surface `observedAt` and never equate "missing metrics" with a dead app.

### Avoid unbounded metric labels

Never put user emails, order IDs, request IDs, raw URL paths, or secrets into metric labels due to cardinality explosion and data leaks. App owners pick bounded-cardinality attributes while the platform enforces observability defaults within supported limits.

## 19. Capacity, Quotas, and Autoscaling: Bounded Shared Responsibility

Application Teams pick approved resource profiles, min/max replicas, and scaling triggers. The Platform Team owns node pools, quotas, scheduler/autoscaler configurations, and multi-tenant fairness.

### Fields to separate

| Application tuning | Platform constraint/mechanism | Risk if conflated |
| --- | --- | --- |
| `cpuRequest=500m` | Quotas and node allocatable capacity | Pending pods, overcommit |
| `memoryLimit=1Gi` | LimitRange, policy, node pressure | OOMs or capacity exhaustion |
| `maxReplicas=8` | Team quotas, node capacity, service SLOs | Scaling ceilings above real capacity |
| Worker backlog scaling | Broker metric adapters, permissions | Bad scaling or leaked broker permissions |
| Batch parallelism | Namespace/job quotas, priorities | Starvation and downstream overload |
| Production capacity reservation | Cluster capacity allocators, approvals | Confusing quotas with guaranteed capacity |

**Quotas are not automatic capacity reservations.** Kubernetes `ResourceQuota` rejects new resource creation past limits without guaranteeing enough nodes exist to run every pod HPA might ask for. The platform should report requested/allowed/available/observed separately.

### Never let applications edit the node autoscaler

A team raising `maxReplicas` should not directly edit node autoscaler flags or cloud instance group sizes. They may request capacity, while the platform decides how to provision it aligned with cluster SLOs, budgets, topology, and neighboring teams.

## 20. GitOps: Two Sync Flows and Separate Permissions

A common pattern separates **platform GitOps** from **application GitOps**.

~~~mermaid
flowchart TD
    PR1[Platform change PR] --> REV1[Platform/Security review]
    REV1 --> SYNC1[Platform GitOps Controller]
    SYNC1 --> SHARED[CNI, DNS, Gateway, admission, telemetry, nodes]
    PR2[App change PR] --> REV2[Team review + contract/policy checks]
    REV2 --> SYNC2[Application GitOps Controller]
    SYNC2 --> APP[Scoped Deployment, Service, ConfigMap]
    SHARED --> APP
    APP --> OBS[Observed status + catalog]
    SHARED --> OBS
~~~

Both controllers might use the same GitOps product while maintaining distinct **AppProjects, service accounts, destinations, repository allowlists, and policies**. Critically, app deployments must never become a backdoor for applying arbitrary cluster-scoped resources.

### Controller responsibilities

- **Platform sync:** updates shared capabilities with compatibility tests, canaries/maintenance windows, and explicit rollbacks.
- **Application sync:** updates schema-validated artifacts/configs/workloads scoped to namespaces with policy/runtime readback.
- **Tenant sync:** optionally forms a third stream for namespaces, quotas, and RBAC/identity mappings so app pipelines avoid excessive privileges.

### Anti-pattern: one sync managing the entire cluster

If an app-team-managed GitOps Application includes `clusters/cluster-a/**` or uses chart hooks to create arbitrary ClusterRoles, broad GitOps permissions bypass review. Enforce destination/resource allowlists, RBAC, and admission; separating repositories alone is insufficient if both share one admin token.

## 21. Field Ownership: One Field Must Not Have Two Competing Controllers

When app manifests, HPA, rollout controllers, and mutating platform webhooks all touch the same field, state oscillates.

### Field ownership matrix

| Field/resource | Source-of-truth owner | Exceptions / notes |
| --- | --- | --- |
| App image digest | Application delivery revision | Approved artifacts only |
| App runtime env/config refs | App workload intent | Secret values stay outside app repos |
| Deployment resources | Workload profile + valid app overrides | Admission may deny |
| Deployment replicas with HPA active | HPA via scale subresource | Configure GitOps to avoid continuous overwrites |
| HPA bounds and signals | Approved scaling intent | Provider/controller support required |
| Namespace quotas | Tenant/capacity controller | Apps request via API |
| Default-deny network baseline | Platform/security | Apps cannot remove |
| Per-app egress bindings | Network capability controller | Apps declare dependencies |
| CoreDNS/CNI config | Platform controller | No direct app overrides |
| Telemetry collectors | Platform controller | Apps only configure supported instrumentation |

Kubernetes **Server-Side Apply** tracks managed fields across field managers, yet **does not replace authorization/policy**. Never blindly "force conflicts" to beat another controller without understanding boundaries. Design source of truth clearly before picking sync tools.

### Valid runtime adjustments should not be "reverted" as drift

HPA raising `currentReplicas` from 2 to 6 is normal operation, not misconfigured app drift. If the app repo declares `minReplicas=2` and `maxReplicas=8`, GitOps should manage the HPA spec rather than resetting Deployment replicas every sync cycle.

## 22. Validation and Preview: Every Request Needs an Explainable Plan

Developers can adjust memory, health, or endpoint profiles; prior to apply, the portal should compute a **resolved plan**:

| Field | Example | Purpose |
| --- | --- | --- |
| Requester/owner | Authorized user, `team-checkout` | Prevents owner spoofing |
| App config revision | `app-rev-24` | Reproduces behavior |
| Workload profile | `http-standard@3.2.0` | Supported defaults/ranges |
| Cluster capabilities | `cluster-a-capabilities@6` | Confirms required provider features exist |
| Source of truth | App GitOps revision | Identifies authoritative writer |
| Override diff | Memory 768Mi → 1Gi | Clarifies change scope |
| Policy decision | ALLOW/DENY/APPROVAL_REQUIRED | Specific permissions and rules |
| Expected side effects | Deployment rolling restart; CNI untouched | Eliminates surprises |
| Quota/cost preview | Projected usage range | Prevents budget overruns |
| Validation | Schema + quota + env + provider | Goes beyond YAML parsing |

### Illustrative JSON plan

~~~json
{
  "planId": "plan-orders-612",
  "serviceRef": "component:default/orders-api",
  "environment": "production",
  "source": {
    "appRevision": "app-rev-24",
    "runtimeProfile": "http-standard@3.2.0",
    "clusterCapabilityRevision": "cluster-a-cap-6"
  },
  "changes": [
    {
      "field": "runtime.resources.memoryLimit",
      "from": "768Mi",
      "to": "1Gi",
      "owner": "application-runtime",
      "effect": "rolling-update"
    }
  ],
  "outOfScope": [
    "cluster.network.cni",
    "cluster.dns.coreDns",
    "cluster.admission"
  ],
  "policyDecision": "ALLOW",
  "status": "PREVIEW_ONLY"
}
~~~

This is an **illustrative internal schema**. `PREVIEW_ONLY` does not mean the cluster changed; `ALLOW` relies on state that can expire, so the backend must re-evaluate at Apply. Never ignore provider errors simply because the plan succeeded.

## 23. Self-Service API: Turning App Requests into Controlled Operations

An API may support operations like:

~~~text
POST /v1/workloads/validate
POST /v1/workloads/plan
POST /v1/workloads/apply
GET  /v1/workload-operations/{operationId}

POST /v1/tenants/quota-requests
GET  /v1/platform-capabilities/{clusterRef}
~~~

These endpoints are **examples**, not mandatory or pre-built APIs. Permission models differ across groups:

- **Workload operations** update images/configs/scaling for a team-managed workload.
- **Tenant/capacity requests** request shared-limit increases via capacity approvers.
- **Platform capability queries** list profiles/versions and bounds, **never granting permission to edit CoreDNS/CNI** simply by allowing reads.

### Safe Apply workflow

1. Authenticate caller and verify actual workload/tenant edit rights.
2. Resolve immutable workload/owner identities and profile versions.
3. Validate all fields, block unknown passthroughs, and check cross-field constraints.
4. Check quotas, downstream bindings, provider capabilities, and policies.
5. Enforce expected revisions/idempotency keys to prevent races and replays.
6. Persist operation + plan before side effects; keep action identities separate.
7. Apply via narrowly scoped GitOps/APIs; provider/admission run secondary checks.
8. Read back live resources, readiness, health, config revisions, and audit trails.
9. Return READY or PARTIAL_FAILURE/BLOCKED with resource IDs and remediation.

If the provider created the Deployment before catalog registration timed out, **do not create a duplicate Deployment** on retry. Reconcile via provider IDs and the operation ledger; never delete adopted data/resources just because catalog registration failed.

## 24. Config Precedence and Environments: Bounding Overrides to Scope

Inputs can arrive from template defaults, app repos, runtime profiles, environment overlays, policies, and providers. Without defined precedence and owners, staging/production may receive unintended values.

### An illustrative precedence chain

1. **Application schema/defaults:** business semantics.
2. **Runtime profile defaults:** standard execution by workload kind.
3. **Valid application overrides:** explicit values within supported ranges.
4. **Environment constraints:** quotas, exposure, residency, and runtime availability.
5. **Security/policy:** can **deny** changes; never silently rewrite intent into a different setting.
6. **Provider capability:** never assume a field took effect if the adapter lacks support.
7. **Observed state:** read back to confirm what is actually running.

**Policies are guardrails, not "a final override that silently alters inputs and reports success."** If an app asks for unauthorized public ingress, return an error or approval workflow instead of silently flipping to internal while claiming the request succeeded.

### Environments need real boundaries

- Separate dev/staging/production namespaces/accounts/credentials/quotas aligned with risk.
- Appending an environment suffix to a name alone creates zero isolation.
- Production may share runtime profile semantics while enforcing tighter bounds and approvals.
- Staging should resemble production closely enough to test rollouts, health, and policy behavior, without reusing production secrets.
- Sensitive data requires approved environments/regions; never let an app override data residency.

## 25. Upgrading Platform Capabilities Does Not Auto-Upgrade App Versions

The platform can upgrade CoreDNS, gateway controllers, CNI, CSI, autoscalers, admission, or collectors. These follow **separate lifecycles** from application releases.

| Change | Owner | Test scope | Potential impact |
| --- | --- | --- | --- |
| New app image | Service Owner | App/contract/rollout tests | Request errors, behavior, message compatibility |
| App health config | Service Owner | Probes/drain/smoke tests | Single workload availability |
| Namespace quota | Platform tenant/capacity | Capacity/fairness | Pending pods for one team |
| CoreDNS upgrade | Platform DNS | DNS/latency/cross-namespace | Resolution across many workloads |
| CNI upgrade | Platform network | NetworkPolicy/routing/MTU | Cluster-wide pod connectivity |
| Gateway controller upgrade | Platform edge | Host/path/TLS/routing | Multiple public/private APIs |
| Collector upgrade | Platform SRE | Telemetry compatibility/retention | Broad log/trace/metric drops |
| Admission policy change | Platform/Security | Allow/deny regressions | Workload deployments blocked |
| Node image upgrade | Platform infra | App compatibility, drains, capacity | Pod rescheduling/disruptions |

**A CNI upgrade PR must not force every team to rewrite app manifests on the same day** when platform compatibility contracts hold. Conversely, if an app depends on unsupported behavior, give notice, migration paths, and tests ahead of breaking changes.

### Independent versioning

- Project template version: code/manifests generated at initialization.
- Application config schema version: syntax/semantics of app parameters.
- Runtime profile version: defaults and extension points.
- Cluster capability bundle version: shared controllers and policies.
- Provider adapter version: intent-to-runtime mapping.
- Workload desired revision and observed revision: what is declared vs. running.

Never claim "we upgraded the template so every older project now has upgraded CNI/health/identity." Those components have separate owners and lifecycles.

## 26. Rollouts and Rollbacks for Shared Config: Never Treat Like a Single App Release

A shared cluster change like CoreDNS or a gateway controller can disrupt many services. Match testing and recovery capabilities to the blast radius.

### Recommended rollout flow

1. **Inventory consumers:** who relies on DNS/gateways/admission/collectors and which profile versions are active?
2. **Assess compatibility:** API schemas, CRDs, RBAC, config deprecations, behavioral shifts, and required node/runtime versions.
3. **Run tests:** lab/sandbox, smoke tests across sample online/worker/batch workloads, negative policy tests.
4. **Canary by cluster/zone/node pool:** bound failure scope, watching error budgets and telemetry.
5. **Approve:** owners and on-call operators sign off with rollback/roll-forward plans ready.
6. **Phased rollout:** health gates on shared controllers and representative consumers.
7. **Post-rollout monitoring:** DNS failures, ingress errors, pod readiness, events, telemetry ingestion.
8. **Update catalog/capability registry:** new version and live status.
9. **Migrate lagging consumers:** time-boxed transitions rather than ignoring breaking changes.

### Rollback is not always reverting YAML

A CRD/schema migration, storage controller upgrade, certificate trust root rotation, or network dataplane swap may render older state incompatible. Prepare backup/restore or roll-forward plans tailored to the system; never assume `git revert` restores every state.

### Independent app rollbacks

When `orders-api` deploys a bad revision, the app team can roll back its digest/flags/config within **workload scope**, leaving platform controllers untouched. That is one of the practical payoffs of separating lifecycles.

## 27. Drift: Which Config Diverged and Who Fixes It?

**Configuration drift** is not merely two differing YAML files. It is divergence among intent, source of truth, desired resources, and observed runtime—or changes applied outside supported paths.

### Classifying drift

| Case | Actionable drift? | Owner |
| --- | --- | --- |
| HPA scales replicas from 2 to 6 under load | No, if within policy | Scaler/Workload Owner per contract |
| App selects valid 1Gi memory, differing from 768Mi default | No | Service Owner |
| Git desired is 1Gi, observed provider still 768Mi | Possibly reconciliation/rollout lag or failure | App delivery + platform |
| Developer edits CoreDNS via cluster-admin outside pipeline | Yes, boundary violation | Platform/Security incident |
| Platform upgrades shared gateway to approved revision | No | Platform |
| Namespace quota overwritten by an app chart | Yes, ownership conflict | Tenant/platform controller |
| Active collector config differs from approved version | Yes | Platform/SRE |
| Provider adds documented default field | Often benign; check semantics | Platform adapter |

### Resolution workflow

1. Identify **source of truth and field owner** before intervening.
2. Inspect revisions/timestamps of desired and observed state.
3. Confirm controllers are healthy and reconcile permissions remain valid.
4. Distinguish approved changes from manual console mutations.
5. Never run force-reconcile to wipe stateful resources or erase valid app customizations.
6. Notify owners with reason codes, blast radius, and recovery options.
7. Record audit entries and update the catalog from verified checks.

## 28. Incidents: Separating App Root Causes from Shared Platform Causes

A shared component fault can masquerade as an app bug: 503 APIs, database timeouts, unready pods, or rising worker lag. Clear ownership speeds up **investigating the right layer**.

### Quick triage table

| Symptom | App-local indicators | Shared-platform indicators |
| --- | --- | --- |
| Only `orders-api` fails post-deploy | New image/config revision, app logs | Worth checking, yet likely app-scoped |
| Multiple namespaces hit `NXDOMAIN` | Single invalid service name | CoreDNS/forwarding/zones/networking |
| Multiple services return 502/503 together | Single backend readiness fails | Gateway/controller/TLS/routing |
| Only new pods denied | Resource/profile or image policy | New admission policy/cluster release |
| Metrics vanish across many services | Per-app instrumentation change | Shared collector/ingestion/backend |
| Worker lag spikes post-deploy | Message handler code, broker binding | Shared broker network/identity/metrics |
| Widespread Pending pods | Single team's quota | Node capacity, cloud quotas, scheduler plugins |

**One symptom does not replace evidence.** Root cause demands logs/traces, events, provider state, app/platform rollout timestamps, and negative checks.

### Splitting first response

- Service Owner: checks app revision, config, readiness, dependency calls, business SLIs.
- Platform On-call: checks CNI/DNS, gateways, nodes, quotas/admission, shared telemetry.
- Security/Identity: checks permissions, certificates, authn/authz, policy denials, compromised credentials.
- Incident Commander/SRE (if present): coordinates blast-radius containment, recovery, and communications.

When the shared cluster is degraded, discourage teams from "fixing" it by editing CoreDNS, opening egress, or disabling mTLS in app repos.

## 29. How Self-Service Handles Requests for New Shared Capabilities

Separating ownership does not mean developers **cannot request** new features. It means requests flow through **APIs and workflows owned by the right team**.

### Example need

A developer reports: "`orders-api` needs to reach a partner over private egress using dynamic DNS." If current profiles lack an appropriate connector, follow this path:

1. Capture requirement details: destination, protocol, data classification, latency, quotas, owner, and expected traffic.
2. Check existing capabilities and why they fall short.
3. Route through product intake for platform/network/Security to assess an **egress capability**.
4. Prototype in sandbox with policy/cost reviews and failure tests.
5. Publish a versioned capability and schema-validated binding API.
6. Developer picks the new binding in `WorkloadIntent`, **never touching CNI/CoreDNS directly**.
7. Track adoption and support incidents to evaluate graduating the capability into standard golden paths.

### Three-tier self-service model

| Tier | Examples | Usage |
| --- | --- | --- |
| Preset | Internal HTTP endpoint / standard logging | Pick profile; automated deployment |
| Supported override | Memory in bounds, approved dependency binding | Validated and applied |
| Exception/new capability | Custom network driver, GPU pool, special egress | Reviewed, tested, versioned, time-bound if needed |

**The aim is not turning every request into a ticket**, but keeping shared changes owned while turning recurring, proven needs into self-service extension points.

## 30. Service Catalog Integration: Describing Both Services and Capabilities

The service catalog is more than a repo directory. In an IDP, it should answer: which service uses which runtime profile, in which environments, and which shared platform capabilities can affect it.

### Suggested metadata

~~~yaml
# Conceptual example; not a mandatory Backstage schema.
serviceRef: component:default/orders-api
ownerRef: group:default/team-checkout
environment: production
application:
  sourceRevision: app-rev-24
  imageDigest: "sha256:EXAMPLE_DIGEST"
runtime:
  workloadProfile: http-standard@3.2.0
  clusterRef: cluster-a
  desiredRevision: workload-rev-52
  observedRevision: workload-rev-52
  lastObservedAt: "2026-12-01T09:00:00Z"
platformCapabilities:
  network: restricted-cni@4
  dns: cluster-dns@5
  gateway: internal-gateway@3
  telemetry: otel-platform@6
links:
  runbookRef: runbook:checkout/orders-api
  dashboardRef: dashboard:orders-api-prod
~~~

**Never copy secrets, sensitive endpoints, or out-of-scope metadata** into the catalog. References are illustrative; real systems need proper schemas, links to authoritative sources, and observation timestamps to avoid stale views.

### Operational payoff

When planning an upgrade of `cluster-dns@5`, the platform can query affected workloads/regions and pick representative canary consumers. When an app team wants to upgrade `http-standard`, they see their active version and migration path clearly instead of grepping cluster manifests manually.

## 31. Testing Permission Separation and Blocking Shared Resource Edits

Tests must prove **an app delivery pipeline can complete all valid work while failing on out-of-scope mutations**.

### Test matrix

| Scenario | Expected result |
| --- | --- |
| Edit approved app feature flag | App config updates per contract; CNI untouched |
| Update valid image digest | Correct revision deploys; admission passes |
| Raise memory in bounds with quota | Plan/rollout succeeds and observed matches |
| Exceed team quota | Denied with reason; quota untouched |
| App chart attempts creating ClusterRoleBinding | Denied by CI/policy/admission/provider |
| App chart attempts editing CoreDNS ConfigMap | Denied by deployer RBAC and flagged in platform audit |
| App chart requests privileged host mount | Blocked by admission/policy |
| App attempts reading another team's secret | Denied by workload identity/RBAC |
| App attempts replacing baseline NetworkPolicy | Denied by RBAC/field ownership or policy |
| Platform upgrades gateway controller | Representative app HTTP traffic tests pass |
| Platform updates DNS forwarding | DNS tests pass across namespaces/network views |
| Collector upgrade fails | Rollback/roll-forward available and telemetry gap alerts fire |
| HPA scales replicas | GitOps does not reset to fixed count |
| Concurrent PRs edit same field | Conflict/re-plan; no silent overwrite |
| Preview passes, provider policy changes before apply | Re-evaluated and denied if needed |
| CD apply times out after creating resources | Reconciles by provider ID; no duplicates |
| App rollout fails while platform is stable | App rolls back independently; shared capabilities untouched |
| Cluster upgrade breaks compatibility | Platform rollout pauses/canary fails; consumers notified |

### BDD: application cannot mutate cluster-wide DNS

~~~text
Given: app deploy identity is scoped to orders-api in checkout-prod
And:   CoreDNS is managed by a separate platform GitOps/controller
When:  the app pipeline attempts applying edits to the CoreDNS ConfigMap
Then:  provider authorization or policy rejects it
And:   current CoreDNS configuration stays intact
And:   operation/audit logs actor, target, and denial reason
And:   the app pipeline returns an actionable remediation message
~~~

### BDD: app config changes while shared platform stays untouched

~~~text
Given: orders-api uses profile http-standard@3.2.0
And:   cluster network/dns/gateway capabilities are approved
When:  the Service Owner raises memoryLimit from 768Mi to 1Gi within bounds
Then:  the self-service API validates owner, quota, and profile
And:   the resolved plan mutates only workload-scoped resources
And:   platform-owned CNI, CoreDNS, and gateway controllers stay untouched
And:   observed Deployment revision and memory limit update post-rollout
~~~

### BDD: platform upgrades gateway without editing app sources

~~~text
Given: multiple online services rely on internal-gateway@3
And:   the platform maintains a compatibility contract and canary environment
When:  the platform rolls out internal-gateway@4
Then:  route/TLS/auth/smoke tests pass across representative workloads
And:   app image revisions are not unnecessarily modified
And:   any regression halts rollout and triggers the recovery plan
And:   catalog capability versions update to reflect observed state
~~~

Run tests in scoped sandboxes or dedicated test environments. Never attempt privilege escalation or shared-controller edits in production just to "prove" guardrails hold.

## 32. Case Study: `orders-api` Tunes Application Settings Without Impacting the Cluster

**Context:** the Platform Team operates `cluster-a` with CNI, CoreDNS, gateway, node autoscaler, and OpenTelemetry collectors managed by platform GitOps. Team Checkout owns `orders-api` and `payment-events-worker`; Finance owns `daily-reconciliation`. Teams use project templates and the self-service runtime API.

### Step 1 — Developer wants more memory and a business timeout change

Checkout edits `PAYMENT_TIMEOUT_MS` in app config and requests `memoryLimit=1Gi` via `WorkloadIntent`. These sit in distinct layers: business timeouts are app-defined; runtime memory is bounded by profile and quota.

**Expected outcome:** the app runs the new revision/config post-rollout; the Platform Team touches neither CoreDNS nor node pools.

### Step 2 — API builds a plan with clear provenance

The resolver pulls app config, `http-standard@3.2.0`, tenant quota, identity, and `cluster-a` capability bundle. The plan displays changed fields, source revisions, rollout effects, and SLO tests. If quota runs short, the API explains why and points to quota requests rather than elevating app tokens.

### Step 3 — GitOps deploys workload with narrow privileges

Application GitOps applies only `Deployment`/`ConfigMap` and approved scoped resources. Admission verifies images, security context, and resource policies; workload identity and network bindings stay platform-managed.

**Lesson:** full self-service works smoothly without granting cluster-admin to team Checkout.

### Step 4 — Observation and rollback

Dashboards reflect the new memory limit, observed revision, and post-rollout errors/latency. If app timeout behavior breaks, roll back the app revision without touching gateways/controllers. If the Deployment never receives the update due to GitOps reconciliation failure, Platform investigates the delivery layer using the operation ID.

### Step 5 — Uncommon DNS requirement

Checkout requests private DNS forwarding to a partner domain. This **stops being pure app config** if it touches shared DNS infrastructure. Platform evaluates egress/DNS capabilities, security, ownership, caching, and failover, builds a connector or new profile, and lets Checkout declare a dependency binding—never letting teams edit the CoreDNS ConfigMap directly.

### Step 6 — Platform upgrades CoreDNS

Platform upgrades CoreDNS with representative DNS tests for APIs, workers, and jobs, monitoring resolution errors and error budgets. Checkout needs no image rebuild just for a CoreDNS patch, though notices go out if any app depended on out-of-contract DNS behavior.

### Case study decision matrix

| Request | Handling path | Final decision maker |
| --- | --- | --- |
| Edit `PAYMENT_TIMEOUT_MS` | Application config PR | Checkout |
| Raise memory in bounds | Runtime override API/PR | Checkout, policy-checked |
| Raise team quota | Tenant capacity request | Platform/capacity approver |
| Migrate approved private hostname | Endpoint intent | App requests; platform controller applies |
| Edit shared CoreDNS forwarding | Platform change/capability intake | Platform networking |
| Upgrade gateway controller | Platform release | Platform/SRE |
| Disable admission security policy | Never via app overrides | Security/policy process |

## 33. Measuring Developer Experience and Separation Effectiveness

A sound design delivers **less toil without sacrificing control**.

| Metric | Meaning |
| --- | --- |
| Time from app config PR to verified deployment | Is the developer feedback loop fast? |
| % of app deploys without platform admin intervention | Practical self-service autonomy |
| Unauthorized shared-resource mutation attempts | Are app pipelines attempting privilege bypasses? |
| Shared-platform incident blast radius | How many workloads are hit by cluster changes? |
| Quota request/approval lead time | Are tenant capabilities becoming bottlenecks? |
| Configuration drift age | Are desired/observed mismatches resolved quickly? |
| Profile adoption vs. unsupported overrides | Do golden paths meet real needs? |
| App rollback independence | Can one app recover without touching shared components? |
| Platform upgrade compatibility failures | Quality of compatibility contracts and canaries |
| Mean time to identify fault domain | Faster separation of app faults vs. DNS/CNI/gateway faults? |
| Developer satisfaction/support tickets | Are ownership and error messages clear? |
| Audit completeness | Who changed what, in which scope, and how was it applied? |

Keep metric labels bounded to profile version, workload kind, environment, provider, and reason code; avoid user emails, request IDs, random resource IDs, raw tokens, or sensitive data as high-cardinality labels. Store details in access-controlled audit logs with retention policies.

### Interpreting signals

If developers constantly ask to edit cluster DNS to reach services, the platform likely lacks **supported dependency bindings**. If an App CI pipeline still needs cluster-admin to deploy, automation boundaries are broken. If every collector upgrade forces edits across hundreds of app repositories, shared capabilities and app instrumentation are too tightly coupled.

## 34. Checklist for Designing IDP Configuration Boundaries

### Classification and ownership

- [ ] App config, workload runtime config, tenant config, and shared platform config clearly separated.
- [ ] Each layer defines decision owner, execution owner, support route, and blast radius.
- [ ] Project templates emit only needed app/workload fields or capability references.
- [ ] Runtime profiles, approved bindings, and extension points replace raw cluster-admin pass-throughs.
- [ ] Independent versioning for app schemas, runtime profiles, platform capabilities, and observed revisions.

### Permissions and security

- [ ] App deploy identities cannot mutate shared CNI/CoreDNS/admission/nodes/cluster roles.
- [ ] Tenant quotas/RoleBindings and workload identities provisioned by authoritative mechanisms.
- [ ] Backend validates real callers/owners, quotas, schemas, policies, and provider capabilities.
- [ ] Admission/RBAC/providers block unsafe or out-of-scope manifests even when bypassing the portal.
- [ ] Secret values stay out of repos/logs/catalogs; rotation and authorized references exist.
- [ ] Network egress/ingress requested via bindings/profiles; platform retains shared controllers.

### GitOps and operations

- [ ] Application and platform changes use separate sources of truth, sync privileges, and reviews.
- [ ] HPA/GitOps and controllers avoid conflicting ownership over the same fields.
- [ ] Previews highlight in-scope/out-of-scope changes, costs, policies, and rollout effects.
- [ ] Apply enforces expected revisions, idempotency, auditing, and provider readback.
- [ ] Catalog surfaces app/cluster capability versions, desired/observed state, owners, and links.
- [ ] Tests cover isolated app deploys, platform upgrade canaries, and negative policy tests.
- [ ] Shared changes maintain compatibility, blast-radius, and rollback/roll-forward plans.
- [ ] Runbooks clearly separate app incidents from shared cluster incidents.

### Self-study questions

1. Why is a `ConfigMap` inside an application namespace not necessarily owned by the app team?
2. Why must a Deployment-updating pipeline never hold rights to edit a `ClusterRoleBinding`?
3. When needing access to a new API, what should be modeled as a dependency binding instead of editing CNI/CoreDNS?
4. Is HPA scaling replicas from 2 to 6 considered drift? Which field owners must be defined?
5. If the platform upgrades a gateway and APIs return 503, how do app and platform investigation duties differ?
6. When app config updates in a ConfigMap, when is a restart/reload required to take effect?
7. Why should changing a team's quota never live inside a single service's chart?
8. Are two separate GitOps repos for app and platform secure enough if both use a cluster-admin token?
9. Why is rotating a root CA a platform release with a compatibility plan rather than an app feature flag?
10. What proves developers actually received a new configuration: merged PR, desired state, or observed state?

**Conclusion:** separating application configuration from shared cluster operations configuration is a **product and authority boundary** within an Internal Developer Platform. Developers manage business logic, artifacts, and runtime overrides within supported bounds; the platform team manages clusters, security, shared infrastructure, and contracted capabilities. GitOps, self-service APIs, the service catalog, policies, identity, and observability must all reflect that split. Once in place, an application release no longer threatens cluster stability, and the platform can upgrade shared infrastructure independently without sacrificing developer autonomy or reliability.
