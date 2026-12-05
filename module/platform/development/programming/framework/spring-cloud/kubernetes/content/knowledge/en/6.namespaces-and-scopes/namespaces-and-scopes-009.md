# Designing Access Boundaries for Multiple Application Teams

When multiple teams share a Kubernetes cluster, a namespace is more than just a way to organize resources. It is part of naming boundaries, access permissions, network policies, quotas, ownership, and operations. If every team shares a single namespace or every workload is granted a broad ClusterRole, a configuration mistake in one application can impact many other teams.

A good boundary design must answer:

- Which team owns the workload and resources?
- Which applications are allowed to call which applications?
- Which namespaces can service discovery see?
- Which ServiceAccount is permitted to read or modify the Kubernetes API?
- What resource limits and network policies does each namespace have?
- At what level do Spring Cloud Kubernetes integrations need permissions?
- When one team experiences an outage or credentials are leaked, where does the blast radius stop?

This lesson belongs to the **Namespaces and Scopes** chapter of the **SPRING_CLOUD_KUBERNETES** module. The goal is to design namespaces for multiple application teams, separate permissions and traffic, restrict cross-namespace discovery, combine RBAC with NetworkPolicies/Quotas, and keep Spring Cloud Kubernetes integrations strictly within what is actually needed.

## 1. Namespace is a logical boundary, not the sole security boundary

Namespaces help organize resources and establish scopes for names and certain policies:

- Services, ConfigMaps, Secrets, Deployments, and Pods are namespaced.
- Roles and RoleBindings are namespace-scoped.
- ResourceQuotas and LimitRanges normally apply per namespace.
- NetworkPolicies can select Pods and namespaces.
- Service DNS usually includes the namespace name.
- Auditing and ownership can be tied to a namespace.

However, a namespace does not automatically block all traffic or all API access. A ClusterRoleBinding can grant permissions to a ServiceAccount across multiple namespaces. NetworkPolicy must be enabled and configured to restrict traffic. Nodes, cluster-level resources, admission policies, and platform controllers sit outside typical namespace scope.

You can visualize the boundary layers as:

~~~text
Cluster
  |
  +--> Namespace ownership
  |       |
  |       +--> RBAC
  |       +--> ResourceQuota / LimitRange
  |       +--> NetworkPolicy
  |       +--> Service discovery scope
  |
  +--> Cluster-level platform controls
          |
          +--> Nodes, CRD, admission, DNS, API server
~~~

Do not treat a namespace as an "impenetrable wall." Combine multiple layers, because each layer blocks a different kind of access.

## 2. Choosing a namespace strategy

There are several ways to partition namespaces:

| Strategy | Example | Fits when | Risks |
| --- | --- | --- | --- |
| By team | team-orders, team-billing | Teams own independent lifecycles | Shared services require cross-namespace design |
| By environment | dev, staging, production | Clear environment separation is desired | Multiple teams touch the same namespace |
| By application | orders, billing, catalog | Each application has its own policies | Increases namespace count and operational overhead |
| By team + environment | orders-prod, orders-staging | Both ownership and environment separation are needed | Naming conventions, quotas, and policies become more complex |
| Shared namespace | shared-platform | A few platform services are truly shared | Easily becomes a broad-permission zone with unclear accountability |

No single layout fits every organization. Decisions should be based on:

- Ownership boundaries.
- Data and compliance boundaries.
- Degree of independence for rollouts/rollbacks.
- Network policies.
- Quotas and cost.
- How permissions are granted to teams.
- Cross-namespace discovery and call requirements.
- Auditing, backup, and cleanup capabilities.

If production and development share the same namespace, an experimental Role or NetworkPolicy could affect production workloads. If all production teams share one namespace, granting least-privilege permissions by ownership becomes difficult.

An easy-to-explain model is team + environment:

~~~text
orders-dev
orders-staging
orders-prod

billing-dev
billing-staging
billing-prod
~~~

Actual names should follow platform conventions. What matters is that ownership, environment, and applicable policies can be inferred from the namespace.

## 3. A namespace should not hold workloads without shared ownership

Within a namespace, components typically share:

- DNS search context.
- Certain quotas.
- Default policies.
- Permissions granted to ServiceAccounts.
- Rollout and observability workflows.
- Resource visibility in dashboards.

Placing multiple teams' workloads in the same namespace can lead to:

- Resource name collisions.
- Accidental references to the wrong ConfigMap/Secret.
- Overly broad RoleBindings.
- Hard-to-express NetworkPolicies.
- Quotas that do not reflect accountability.
- One team deleting or modifying another team's resources.
- Logs and metrics whose ownership is hard to distinguish.

If a shared namespace must be used for a shared platform, clearly separate ServiceAccounts, labels, RoleBindings, and resource naming conventions. Do not use the default ServiceAccount for every workload.

## 4. Labels and annotations for ownership

Labels support selectors, policies, and queries. A label set might include:

~~~yaml
metadata:
  labels:
    app.kubernetes.io/name: order-api
    app.kubernetes.io/part-of: commerce
    app.kubernetes.io/managed-by: platform
    app.kubernetes.io/owner: team-orders
    app.kubernetes.io/environment: production
~~~

Distinguish:

- Labels are used to select Pods, query, or apply policies.
- Annotations hold metadata not directly used as standard selectors.
- The namespace name is the primary scope; namespace labels can support NetworkPolicies or inventory.
- Do not put Secrets or tokens in labels/annotations because they can appear in APIs and logs.

Deployment selectors should stay stable and exclude per-release labels if changing them would break ownership tracking. Service selectors must match only the application's Pods, not an entire team's workloads via a shared team label.

A good label convention helps answer:

- Which team owns the Pod?
- Which application is it?
- Which environment is it?
- Is it a production workload?
- Which policies apply?
- Which Services is it allowed to call?

## 5. ServiceAccount as workload identity

Each workload should use a dedicated ServiceAccount or a clearly scoped ServiceAccount:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-api
  namespace: orders-prod
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: orders-prod
spec:
  template:
    spec:
      serviceAccountName: order-api
      containers:
        - name: order-api
          image: registry.example.com/commerce/order-api:1.0.0
~~~

Do not use the default ServiceAccount for all applications. If one Pod is compromised, the default account's token may carry unclear permissions added over time by multiple people.

If the application only calls Services via DNS and receives ConfigMaps/Secrets via env or volumes, you can disable token automounting:

~~~yaml
spec:
  automountServiceAccountToken: false
~~~

If Spring Cloud Kubernetes reads the Kubernetes API directly, the token or corresponding authentication mechanism must be provided. In that case, the ServiceAccount needs an appropriate Role and should not reuse another team's token.

A ServiceAccount does not represent a team in the human sense. It represents the workload runtime. Developer, CI/CD, and runtime permissions should be separated even within the same namespace.

## 6. Namespaced and cluster-wide RBAC

RBAC has two primary scopes:

| Type | Scope | When to use |
| --- | --- | --- |
| Role | Single namespace | Workload reads resources within its own namespace |
| RoleBinding | Binds Role inside a namespace | Assigns a Role to a ServiceAccount/user/group |
| ClusterRole | Cluster or non-namespaced resources | Platform controllers or reusable permission sets |
| ClusterRoleBinding | Binds ClusterRole at cluster scope | Only when needed and reviewed |

Example where the orders-prod application only reads its own ConfigMap:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: order-config-reader
  namespace: orders-prod
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["order-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: order-config-reader
  namespace: orders-prod
subjects:
  - kind: ServiceAccount
    name: order-api
    namespace: orders-prod
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: order-config-reader
~~~

If the client needs list/watch on ConfigMaps, resourceNames and verbs must be redesigned around the actual requests made. If the application only needs one key injected via a volume, do not grant API read permissions just because the source resource is a ConfigMap.

A ClusterRole is not bad when used for a platform controller that genuinely needs multiple namespaces, provided it has justification, narrow resources/verbs, auditing, and a review process. Do not use a ClusterRoleBinding merely to work around a 403 error in a specific workload.

## 7. In-namespace and cross-namespace discovery

An application can call a Service in its own namespace via DNS:

~~~text
http://catalog-api
~~~

Calling a Service in another namespace requires a namespaced hostname:

~~~text
http://catalog-api.catalog-prod
~~~

The DNS name locates the Service, yet NetworkPolicy can still block traffic. If using DiscoveryClient directly, the API resource scope must also be decided:

- Read Services only in the current namespace.
- Read Services/EndpointSlices across an allowed list of namespaces.
- Read cluster-wide via a ClusterRole.
- Call a Discovery Server that enforces its own filters and authorization.

If the application does not need a list of instances, DNS usually reduces permissions and dependencies. If a discovery abstraction is needed, include the namespace in cache keys and response context:

~~~text
orders-prod/catalog-api
catalog-prod/catalog-api
~~~

Do not pick the first instance if the same serviceId can exist in multiple namespaces. The caller must know the namespace, or the Discovery Server must return the full identity.

## 8. NetworkPolicy as the traffic boundary

RBAC controls Kubernetes API requests. NetworkPolicy controls Pod traffic. The two layers do not replace each other.

Example default-deny ingress policy in a namespace:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: orders-prod
spec:
  podSelector: {}
  policyTypes:
    - Ingress
~~~

Allowing catalog-api to receive traffic from order-api in the source namespace:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-order-to-catalog
  namespace: catalog-prod
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: catalog-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: orders-prod
          podSelector:
            matchLabels:
              app.kubernetes.io/name: order-api
      ports:
        - protocol: TCP
          port: 8080
~~~

Support details for namespace labels and behavior depend on the CNI/cluster. Verify against the actual policy engine. When combining namespaceSelector and podSelector within the same `from` item, the condition is typically evaluated as a logical AND requiring a Pod to satisfy both selectors; review the syntax carefully.

Egress to the Kubernetes API and egress to business Services should be treated as two separate requirements. An application might need API access without needing to call every namespace. An application might call the catalog Service without needing the Kubernetes API.

## 9. Namespace labels and policy governance

Platforms can attach labels to namespaces for shared policies:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: orders-prod
  labels:
    owner: team-orders
    environment: production
    network-zone: application
    policy-tier: restricted
~~~

Namespace labels can be used in NetworkPolicies or admission policies. Do not allow teams to freely edit policy-determining labels if they have permission to patch namespaces. Namespace label ownership should be managed by the platform or an admission controller.

If a label selector forms part of a security boundary, protect the source that creates/edits namespaces. A typo or wrong label can cause policies to allow or block traffic unexpectedly.

## 10. ResourceQuota and LimitRange

Namespace boundaries apply to resources as well as permissions. ResourceQuota caps total resources or object counts:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: orders-prod-quota
  namespace: orders-prod
spec:
  hard:
    requests.cpu: "4"
    requests.memory: 8Gi
    limits.cpu: "8"
    limits.memory: 16Gi
    pods: "40"
    services: "20"
    secrets: "50"
    configmaps: "50"
~~~

LimitRange sets defaults or bounds per container:

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: orders-prod-limits
  namespace: orders-prod
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 100m
        memory: 256Mi
      default:
        cpu: 500m
        memory: 512Mi
      max:
        cpu: "2"
        memory: 4Gi
~~~

Quotas and limits affect Spring Cloud Kubernetes indirectly:

- A rollout creating new Pods can be rejected by quota.
- Watcher/Discovery Server require their own requests/limits.
- Scaling replicas to handle cache or API load can exceed quota.
- Unschedulable Pods change readiness and discovery state.
- Quotas on Secrets/ConfigMaps can cause new configuration deployments to fail.

Do not treat quotas as a permission boundary. A quota does not prevent a Pod from reading a Secret if RBAC allows it; it only limits resource consumption/object count.

## 11. Secrets and data across teams

Namespaced Secrets are normally read within their own namespace. One team should not read another team's Secrets just because both applications share a cluster.

Principles:

- Create Secrets in the namespace that owns the data.
- Grant get Secret to the exact ServiceAccount that needs it.
- Do not use a ClusterRole to read all Secrets if only one namespace is needed.
- Do not share credentials by copying Secrets into many namespaces when a better secret-management mechanism exists.
- Do not place Secrets in labels, annotations, logs, or discovery responses.
- Separate business Secrets from Secrets used for the Kubernetes API.
- Audit who reads Secrets and from which workloads.

If an application in orders-prod needs to call catalog-prod, credentials for the catalog API should be designed by the catalog owner/platform. Do not grant permission to read all catalog-prod Secrets just to obtain one token.

## 12. ConfigMaps and config discovery by ownership

ConfigMaps are not as sensitive as Secrets, yet can still hold policies, endpoints, or feature flags that affect business behavior. Do not let every team patch ConfigMaps in a shared namespace.

A Spring workload can receive a ConfigMap via:

- env/configMapKeyRef.
- volume mount.
- Spring Cloud Kubernetes API reads.
- Configuration Watcher refresh signals.

Each approach has different scope and permissions. If using env/volume, the application may not need get ConfigMap. If using the API or watcher, grant Roles to the right workload.

A shared Configuration Watcher serving multiple namespaces needs:

- A namespace allowlist.
- Resource and label filters.
- A dedicated ServiceAccount.
- Minimal list/watch permissions.
- Authorization when sending signals to applications.
- Safeguards against sending refreshes to the wrong namespace.
- Observability to see which replicas have applied updates.

Do not give a watcher cluster-wide permissions simply to receive one ConfigMap from two namespaces. Partition watchers by zone or use appropriate filters/Roles.

## 13. Namespaces and Spring Cloud service discovery

Spring Cloud Kubernetes discovery can provide an abstraction for services/instances, yet namespace scope must be defined per integration and release train. Questions to answer:

1. Does the discovery client call the Kubernetes API directly or use a Discovery Server?
2. Which resources are read: Service, Endpoints, EndpointSlice, or others?
3. Is the namespace taken from properties, Pod metadata, or the client default?
4. Is there label filtering?
5. Do cache keys include the namespace?
6. Is it performing cluster-wide list/watch?
7. Is RBAC needed on the application or on the Discovery Server?
8. When discovery returns cross-namespace instances, is the caller permitted to make the network calls?

If only Service DNS is needed, do not add DiscoveryClient to every application. If DiscoveryClient is needed within a namespace, a namespaced Role is usually the starting point. If multiple namespaces are needed, consider a Discovery Server or platform abstraction rather than granting ClusterRoles to dozens of workloads.

Discovery does not grant network permissions. Seeing an instance via the API does not mean NetworkPolicy permits TCP traffic to the Pod or Service. Both layers must be checked separately.

## 14. Cross-namespace service contract

If multiple teams need to call a shared Service, publish a contract:

| Component | Example |
| --- | --- |
| Target namespace | catalog-prod |
| Service name | catalog-api |
| Port name | http |
| DNS | catalog-api.catalog-prod |
| Protocol | HTTPS or internal HTTP per policy |
| Authentication | mTLS, token, or workload identity |
| Network source | namespace/team allowlist |
| SLO/readiness | Conditions for receiving traffic |
| Owner | team-catalog |
| Change policy | Versioning and deprecation |

A clear contract keeps callers from reading the Kubernetes API just to guess endpoints. The Service owner can swap Pods, nodes, and EndpointSlices while keeping the Service contract stable.

If using a gateway/facade, callers invoke the gateway contract rather than discovering every backend. This reduces cross-namespace visibility while adding a hop and dependency. Base the decision on latency, ownership, and security requirements.

## 15. Admission policies and guardrails

The platform can use admission policies to enforce:

- Workloads must carry an owner label.
- Do not use the default ServiceAccount.
- Do not mount Secrets from outside the namespace.
- Images must come from approved registries.
- Production namespaces must define resource requests/limits.
- Pods must have appropriate readiness/liveness probes.
- Production namespaces must have a default-deny NetworkPolicy.
- Roles must not grant sensitive verbs/resources outside an allowlist.
- ClusterRoleBindings must require approval.

Admission policies add guardrails, yet do not replace application design. If a policy rejects a Deployment, errors can occur before Spring even starts. Surface policy errors in pipelines and preflight checks so teams know how to fix them.

Do not build policies on top of a label that teams can freely change themselves if that label governs permissions. Namespace and label ownership must be clear.

## 16. Diagnosing errors across multiple namespaces

Suppose order-api in orders-prod cannot call catalog-api in catalog-prod:

1. Does the hostname use catalog-api.catalog-prod?
2. Does the Service exist in the target namespace?
3. Does the Service have ready endpoints?
4. Does the NetworkPolicy in the target namespace allow the source namespace?
5. Does the egress policy in orders-prod allow the destination?
6. Are the Service port/targetPort values correct?
7. Does the target application require request authentication?
8. If using DiscoveryClient, does API RBAC allow viewing catalog-prod?
9. If using a Discovery Server, does the server enforce the right filters/authorization?
10. Are DNS, routing, and CNI functioning?

Differentiation table:

| Symptom | Possibility |
| --- | --- |
| DNS does not resolve | Name/namespace/DNS policy |
| DNS resolves, TCP timeout | NetworkPolicy, routing, CNI, firewall |
| TCP connects, HTTP 503 | Service has no endpoints or proxy issue |
| API discovery 403 | ServiceAccount RBAC |
| Service call 403 | Target application auth, not necessarily Kubernetes RBAC |
| Resource not found | Wrong namespace/group/version/name |
| Pod pending | Quota, LimitRange, scheduler, or resource requests |
| Watcher sends wrong refresh | Watcher scope/filter/identity |

An HTTP 403 from a business API and an HTTP 403 from the Kubernetes API can mean very different things. Safely log endpoints and request paths to see which layer returned the response.

## 17. Shared namespace for platform services

Certain services such as ingress controllers, observability agents, or a shared discovery server may run in a platform namespace. When team applications call them:

- The Service contract must be explicit.
- NetworkPolicy allows specific callers.
- The shared service's API auth distinguishes callers.
- The shared service's ServiceAccount should not be reused by team applications.
- Platform ConfigMaps/Secrets are not automatically readable by every namespace.
- Quotas must allocate enough capacity for shared workloads.
- Shared service rollouts must have a canary/maintenance plan.

A shared namespace should not become a dumping ground for workloads "with nowhere else to go." Every resource needs an owner, policy, and lifecycle. If a shared service needs to read resources across multiple namespaces, it is a platform controller with specialized permissions—not a reason to grant ClusterRoles to every application.

## 18. Reference deployment model for a team

A production namespace for the orders team might contain:

~~~text
Namespace: orders-prod
  |
  +--> order-api Deployment
  +--> order-api ServiceAccount
  +--> order-settings ConfigMap
  +--> order-credentials Secret
  +--> order-api Service
  +--> namespaced Role/RoleBinding
  +--> ResourceQuota / LimitRange
  +--> default-deny NetworkPolicy
  +--> allow policies to approved dependencies
~~~

The application only calls catalog-api.catalog-prod via the network contract. If the discovery API is not needed, order-api has no permission to read catalog-prod Services. If the ConfigMap API is needed inside orders-prod, the Role is scoped strictly to the required resources.

This model keeps ownership clear: the orders team manages resources in orders-prod; the catalog team manages catalog-prod; the platform manages namespace labels, admission, DNS, baseline quotas, and cross-namespace policies.

## 19. Multi-team boundary checklist

Before deploying workloads to the cluster, verify:

- Namespaces reflect ownership and environment.
- Workloads do not use the default ServiceAccount.
- Each workload with API permissions has a dedicated ServiceAccount.
- Namespaced Roles are preferred whenever sufficient.
- ClusterRoles/ClusterRoleBindings have clear justification and owners.
- ConfigMaps/Secrets are readable only by workloads that require them.
- Service DNS and cross-namespace contracts are clearly published.
- DiscoveryClient sees only necessary namespaces/resources.
- Cache keys distinguish namespace and Service name.
- Default-deny and allow NetworkPolicy rules are tested in practice.
- Quotas/LimitRanges do not block valid rollouts.
- Pods have resource requests/limits and readiness probes.
- Namespace labels cannot be arbitrarily altered by workload teams.
- Admission policies produce actionable error messages.
- Shared platform services have separate auth and network policies.
- Logs/metrics include owner/namespace without leaking Secrets.
- There is a defined process when a team needs cross-namespace access.
- Auditing and rollback exist for Role, NetworkPolicy, and quota changes.

## 20. Self-check

1. Why is a namespace not a complete security boundary by itself?
2. When should namespaces be partitioned by team, environment, or team + environment?
3. Why should each workload have its own ServiceAccount?
4. How do Role and ClusterRole differ in a multi-team design?
5. Which two types of access do NetworkPolicy and RBAC control?
6. If an application only calls Services cross-namespace via DNS, is DiscoveryClient needed?
7. Why must a discovery cache distinguish namespaces?
8. Does quota replace authorization?
9. Which guardrails does a Configuration Watcher shared across multiple namespaces need?
10. Why does an HTTP 403 from a business API not necessarily mean Kubernetes RBAC is misconfigured?
11. What ownership rules should a shared namespace enforce?
12. What evidence shows that access boundaries between two teams are working properly?

Multi-team application design requires multiple coordinated boundary layers: namespaces for ownership and naming, ServiceAccounts/RBAC for the Kubernetes API, NetworkPolicies for traffic, quotas for resources, and admission plus auditing for guardrails. With Spring Cloud Kubernetes, start with DNS and Services when sufficient; only enable cross-namespace discovery, the ConfigMap/Secret API, or watchers when there is an explicit contract, least-privilege permissions, and verifiable test evidence.
