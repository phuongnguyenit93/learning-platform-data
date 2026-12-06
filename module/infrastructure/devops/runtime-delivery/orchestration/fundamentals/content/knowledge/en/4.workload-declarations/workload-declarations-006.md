# Scoping Resources by Team, Project, or Namespace

## Why Do Resources Need to Be Scoped?

A Kubernetes cluster can serve multiple development teams, multiple products, and multiple environments. If all workloads are deployed in a single shared scope, controlling who can modify which resources, how much CPU and memory each team may consume, or which project incurred specific costs becomes difficult.

Kubernetes provides **Namespace** to divide namespaced resources into logical scopes. In practice, organizations typically map a namespace or a group of namespaces to a team, project, application, or environment such as development, staging, and production. They then combine namespaces with **ResourceQuota**, **LimitRange**, RBAC, and other policies to manage resource consumption and access permissions.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, scoping by team, project, or namespace helps learners understand how to place workloads into the right management domain, cap consumption, and keep a shared cluster orderly.

## Namespace Is a Logical Scope in Kubernetes

A Namespace creates a naming scope for many types of Kubernetes objects. For example, two different namespaces can both contain a Deployment named **api** without conflicting:

- Namespace **payments-dev** has Deployment **api** for the development environment.
- Namespace **payments-prod** has Deployment **api** serving production.

Examples of resources commonly created inside a namespace include Pod, Deployment, ReplicaSet, Service, ConfigMap, Secret, Job, PersistentVolumeClaim, Role, and RoleBinding. When operating on these resources, operators can specify the namespace with the **-n** or **--namespace** option.

Not every Kubernetes resource belongs to a namespace. Node, Namespace, PersistentVolume, StorageClass, CustomResourceDefinition, ClusterRole, and ClusterRoleBinding are examples of cluster-scoped resources. A ResourceQuota within a namespace does not directly limit the number of nodes or these cluster-scoped resources.

~~~mermaid
flowchart TB
    Cluster[Kubernetes Cluster]
    Cluster --> NS1[Namespace: payments-dev]
    Cluster --> NS2[Namespace: payments-prod]
    Cluster --> NS3[Namespace: analytics]
    NS1 --> W1[Deployment / Pod / Service]
    NS1 --> Q1[ResourceQuota and LimitRange]
    NS2 --> W2[Deployment / Pod / Service]
    NS2 --> Q2[ResourceQuota and LimitRange]
    NS3 --> W3[Job / Pod / PVC]
    NS3 --> Q3[ResourceQuota and LimitRange]
    Cluster --> Shared[Cluster-scoped resources<br/>Node / StorageClass / ClusterRole]
~~~

Namespace helps organize and manage resources by scope. It does not create a separate physical cluster, does not partition CPU or memory into isolated hardware, and does not by itself guarantee complete security isolation between teams.

## Mapping Teams, Projects, and Environments to Namespaces

Standard Kubernetes does not have a universal Project or Team object shared across all organizations. Namespace is the native mechanism internal platforms commonly use to represent a management scope. Some Kubernetes distributions introduce their own Project concept, but that implementation depends on the platform.

There are multiple ways to organize namespaces. For instance, a payments project can use one namespace for its entire lifecycle or split by environment:

| Organization Pattern | Example | Suitable When |
| --- | --- | --- |
| One namespace per project | **payments** | The project shares the same operations team, policies, and trust level |
| One namespace per project and environment | **payments-dev**, **payments-staging**, **payments-prod** | Environments require different permissions, quotas, configurations, or lifecycles |
| One namespace per team and environment | **team-a-dev**, **team-a-prod** | A team owns multiple applications and shares governance policies |
| Shared functional namespaces | **observability**, **platform-tools** | Platform components are centrally managed |

There is no single right namespace layout for every cluster. When choosing boundaries, consider ownership, trust boundaries, resource policies, deployment lifecycles, and operational needs. Separating production from development is usually helpful because access permissions, priorities, and resource levels differ between the two environments. Conversely, creating a separate namespace for every Pod or short-lived run can increase administrative overhead without proportional benefit.

Labels can be used to record additional organizational metadata:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: payments-prod
  labels:
    team: payments
    project: payments-platform
    environment: production
    cost-center: finance-042
~~~

Labels such as **team**, **project**, **environment**, and **cost-center** support lookup, cost reporting, and automated policy enforcement. Labels do not automatically create quotas, grant permissions, or block network traffic. The corresponding mechanisms must be configured separately.

Namespaces in Kubernetes form a flat structure. If an organization has a hierarchy of company → division → project → environment, Kubernetes does not automatically inherit quotas or permissions from a parent namespace because there is no native parent–child relationship between namespaces. Platforms can model hierarchy using labels, naming conventions, management tools, or specialized extensions. When an aggregate budget is needed for a project spanning multiple namespaces, a higher-level governance mechanism is required to aggregate usage and apply policies per namespace.

## ResourceQuota: Limiting Total Usage Within a Namespace

**ResourceQuota** sets aggregate limits on counted resources within a namespace. When a user or controller creates or updates an object that exceeds the quota, the API server can reject the request. This mechanism prevents one team from creating too many Pods, requesting excessive CPU or memory, or consuming too much storage capacity in a shared cluster.

ResourceQuota can manage two main categories:

- **Compute resource quotas:** total CPU and memory requests and limits; Pod count; and certain other compute resources.
- **Object count and storage quotas:** number of Services, ConfigMaps, Secrets, PVCs, object counts by API type, and total storage capacity requested via PVCs.

For example, a production namespace can be capped at 30 Pods, 12 cores of total CPU requests, 24 GiB of total memory requests, 24 cores of total CPU limits, 48 GiB of total memory limits, and 500 GiB of total requested PVC storage.

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: payments-prod-quota
  namespace: payments-prod
spec:
  hard:
    pods: "30"
    requests.cpu: "12"
    requests.memory: 24Gi
    limits.cpu: "24"
    limits.memory: 48Gi
    persistentvolumeclaims: "10"
    requests.storage: 500Gi
    services: "20"
    configmaps: "50"
    secrets: "60"
~~~

The **hard** field defines maximum thresholds. Kubernetes tracks consumed amounts in the **used** field of the ResourceQuota status. A quota takes effect only within the namespace containing that ResourceQuota object. For example, a quota in **payments-prod** does not automatically constrain resources in **payments-dev**.

### How Are Requests and Limits Counted?

CPU and memory in a quota are generally counted by summing the requests and limits of containers in Pods. Requests represent the resources a workload asks for so the scheduler can calculate Pod placement on nodes. Limits set container-level usage caps under Kubernetes and runtime enforcement.

Distinguish three concepts:

- **ResourceQuota** caps total declared resources or object counts within a namespace.
- **LimitRange** sets defaults and bounds for each individual container, Pod, or PVC in a namespace.
- **Scheduler** checks whether a node has sufficient suitable resources to run a Pod.

Quotas do not create extra CPU or memory, nor do they guarantee that nodes can satisfy all permitted requests. A namespace can still have remaining quota while Pods stay Pending because no node has enough capacity or meets scheduling constraints. Conversely, the cluster may have spare physical capacity while a namespace has exhausted its quota, causing new Pod creation requests to be rejected.

When a ResourceQuota specifies **requests.cpu** or **requests.memory**, new containers must declare corresponding requests so the API server can account for usage. Similarly, when a quota specifies **limits.cpu** or **limits.memory**, containers must declare corresponding limits. A LimitRange can supply default values so Pod authors do not have to repeat this configuration in every manifest.

### Object Count Quotas

Beyond CPU and memory, object count quotas help control the creation of excessive objects. For example, capping Pod counts reduces the risk of a team accidentally creating thousands of Pods; capping PVCs and `requests.storage` helps control storage provisioning requests.

Object counts can be limited by resource name:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: object-count-quota
  namespace: payments-dev
spec:
  hard:
    count/jobs.batch: "40"
    count/cronjobs.batch: "10"
    count/deployments.apps: "25"
    count/services: "30"
    count/secrets: "80"
~~~

Resource names in object count quotas use the corresponding API resource form. Before applying, verify that the API resource exists in the cluster and that the syntax matches the running Kubernetes version.

## LimitRange: Setting Defaults and Bounds for Individual Workloads

ResourceQuota controls total namespace usage. However, without per-container rules, a Pod could declare requests that are too low, limits that are too high, or omit required resource fields. **LimitRange** adds an enforcement layer at the individual object level.

LimitRange can:

- Set default requests and limits when a manifest omits them.
- Set minimum and maximum values for CPU or memory.
- Cap the ratio between limit and request.
- Set capacity ranges for PVCs in the namespace.

The following example applies to containers in the **payments-dev** namespace:

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: container-defaults
  namespace: payments-dev
spec:
  limits:
    - type: Container
      default:
        cpu: "500m"
        memory: 512Mi
      defaultRequest:
        cpu: "100m"
        memory: 128Mi
      min:
        cpu: 50m
        memory: 64Mi
      max:
        cpu: "2"
        memory: 2Gi
      maxLimitRequestRatio:
        cpu: "4"
        memory: "2"
~~~

With this configuration, containers that omit resource specs receive default requests and limits. Containers declaring values below min, above max, or exceeding the limit/request ratio are rejected during admission checks. Design default values to fit workload characteristics; overly high defaults can quickly exhaust namespace quota or make it difficult for the scheduler to find matching nodes.

LimitRange is not an autoscaling mechanism and does not adjust resources dynamically with load. It validates and applies policies when objects are created or updated.

## Combining ResourceQuota and LimitRange

Both mechanisms address two different levels. ResourceQuota answers "How much can the namespace use in total?" LimitRange answers "How much can an individual container, Pod, or PVC request, and what are its defaults?"

For example, the platform team sets a ResourceQuota for **payments-dev** of up to 8 CPU requests and 16 GiB memory requests. A LimitRange gives each container defaults of 100m CPU and 128Mi memory, with maximums of 2 CPU and 2Gi memory. Then:

1. A manifest creating a container without requests/limits can be populated with default values from LimitRange.
2. The API server checks LimitRange minimum, maximum, and ratio bounds.
3. The API server checks whether total namespace requests/limits would exceed ResourceQuota.
4. If any policy is violated, the object creation or update request is rejected with an error message.
5. If accepted, the scheduler still has to find a node satisfying the requests and scheduling constraints.

The diagram below illustrates where these policies sit in the workload creation flow:

~~~mermaid
flowchart TD
    Manifest[Pod / workload manifest] --> API[API server]
    API --> Auth[Authentication and authorization]
    Auth --> Admission[Admission and policy checks]
    Admission --> LR[LimitRange<br/>defaults and min/max]
    LR --> RQ[ResourceQuota<br/>total namespace usage]
    RQ -->|Valid| Store[(Persist object)]
    RQ -->|Exceeds limit| Reject[Reject request]
    Store --> Controller[Controller creates Pod]
    Controller --> Scheduler[Scheduler selects node]
~~~

Exact execution ordering of admission plugins may depend on cluster configuration. The diagram focuses on the role of these policies: objects must pass admission and quota checks before being accepted, after which controllers and the scheduler continue processing the workload.

## RBAC: Determining Which Team Manages Which Namespace

Quotas cap consumption, but do not specify who is allowed to create or delete resources. Kubernetes uses **Role**, **RoleBinding**, **ClusterRole**, and **ClusterRoleBinding** to control API access permissions.

A Role defines the set of actions permitted within a namespace, such as viewing Pods, creating Deployments, or reading logs. A RoleBinding binds a Role or ClusterRole to a user, group, or ServiceAccount within a namespace. Thus, a RoleBinding in **payments-dev** grants permissions only within that namespace. Cluster-wide permissions require a different mechanism and must be granted cautiously.

For example, binding a built-in ClusterRole named **view** to the **payments-developers** group in the **payments-dev** namespace:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: payments-developers-view
  namespace: payments-dev
subjects:
  - kind: Group
    name: payments-developers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: ClusterRole
  name: view
  apiGroup: rbac.authorization.k8s.io
~~~

The **view** permission fits routine observation needs without allowing workload modifications. If a team needs to deploy, the platform can create a Role with the exact permissions required or grant permissions through a CI/CD workflow. Never grant cluster-admin permissions just so a team can manage applications in its own namespace.

Verify permissions using **kubectl auth can-i** under the appropriate identity. For example:

~~~bash
kubectl auth can-i create deployments -n payments-dev
kubectl auth can-i delete pods -n payments-prod
kubectl get rolebindings -n payments-dev
kubectl describe rolebinding payments-developers-view -n payments-dev
~~~

## Namespaces Alone Do Not Create a Complete Security Boundary

Namespaces are useful for partitioning names, quotas, and RoleBinding scopes, but they do not replace all security layers. Teams sharing a cluster still require proper access controls, networking, workload identities, and admission policies.

A governance model typically combines:

- **RBAC** to restrict who can read or modify resources through the Kubernetes API.
- **NetworkPolicy** to restrict which Pods can communicate with other Pods or endpoints, if the network plugin supports it.
- **Pod Security Admission** or admission policies to control Pod configuration, such as elevated privileges, host namespaces, or container capabilities.
- **Secret management** to control read access to sensitive data and how stored data is encrypted.
- **ResourceQuota and LimitRange** to control consumption and resource configuration.

One namespace can be accessed by multiple teams if RoleBindings grant them access; conversely, one team can hold permissions across multiple namespaces. Therefore, organizational boundaries and actual permissions must be expressed through explicit policies rather than relying on namespace names alone.

## Monitoring Quotas and Investigating Limit Errors

Operators can inspect ResourceQuotas and LimitRanges with these commands:

~~~bash
kubectl get namespaces
kubectl get resourcequota -n payments-dev
kubectl describe resourcequota -n payments-dev
kubectl get limitrange -n payments-dev
kubectl describe limitrange -n payments-dev
kubectl get pods -n payments-dev
kubectl describe pod <pod-name> -n payments-dev
~~~

When a Pod creation request is rejected due to quota, the message usually states which resource exceeded its limit, the currently used amount, and the configured hard limit. For example, if the `requests.cpu` quota is 8 CPUs and used is 7.8 CPUs, a new Pod requesting another 500m CPU will exceed the quota. Operators can review requests, scale down unnecessary replicas, remove completed/stale objects, or request a quota adjustment through the governance process.

Do not resolve errors by arbitrarily raising quotas. First determine which workloads are driving usage—whether due to oversized requests, autoscaling replica spikes, concurrent Jobs, or uncleaned legacy resources. Then compare against cluster capacity and team budgets.

Common symptoms:

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Pod creation rejected with quota exceeded message | Total requests, limits, or Pod count exceeds hard limit | Check ResourceQuota, used values, and workload resource configuration |
| Pod Pending even though namespace has quota left | Nodes lack capacity or scheduling constraints are unsatisfied | Check events, requests, node affinity, taints, and node status |
| Container rejected by LimitRange | Requests/limits missing required values, below min, above max, or ratio violation | Check LimitRange and container resource declarations |
| PVC creation rejected | PVC count quota exhausted or total `requests.storage` exceeded | Check storage quota, existing PVCs, and StorageClass |
| A team cannot view or update resources | RBAC does not grant the required actions in the namespace | Check RoleBindings and run `kubectl auth can-i` |

## Multi-Team Management Example in One Cluster

Suppose a company cluster serves three teams: Payments, Analytics, and Platform. The Platform team operates the control plane, nodes, monitoring system, and shared services. Payments has two environments, dev and prod; Analytics runs scheduled data-processing Jobs.

One way to organize this is:

| Team or Project | Namespace | Illustrative Policy |
| --- | --- | --- |
| Payments development | **payments-dev** | Moderate quota, allowing the dev team to create workloads and experiment |
| Payments production | **payments-prod** | Planned quota, restricted write access, rollouts via CI/CD |
| Analytics | **analytics** | Quota capping Pod counts and CPU/memory so Jobs do not exhaust the cluster |
| Platform | **observability**, **platform-tools** | Admin access controlled by platform team, with dedicated quotas for agents and shared services |

The platform attaches team, project, and environment labels to each namespace; creates appropriate ResourceQuotas and LimitRanges; configures RoleBindings per team; and applies NetworkPolicies and Pod policies per security requirements. Dashboards can aggregate quotas and actual consumption by namespace, then group by label to report to projects or cost centers.

If Payments needs a combined budget across dev and prod, two separate ResourceQuotas do not automatically roll up into a parent quota. The governance system must track total usage across both namespaces and adjust each quota when budgets change. This is a critical point when translating from a "one project, one budget" mental model to actual implementation across independent namespaces.

## Principles for Choosing Scopes

When designing resource scopes for a shared cluster, start from how the organization owns operations:

1. Identify who owns the application and who is responsible during incidents.
2. Separate namespaces when permissions, environments, quotas, or lifecycles must be managed independently.
3. Use consistent labels to represent teams, projects, environments, and cost centers.
4. Set ResourceQuotas aligned with budgets and cluster capacity; set LimitRanges to standardize individual workload requests.
5. Grant permissions via RoleBindings in each namespace following least privilege.
6. Add NetworkPolicies and admission policies when communication or workload configurations need isolation.
7. Monitor usage, alert when approaching quota limits, and periodically review unused namespaces.

Namespaces establish logical management boundaries; ResourceQuota and LimitRange set resource usage rules; RBAC decides who can act; network and security policies control other risks. Combining these mechanisms properly enables multiple teams and projects to share a cluster while maintaining clear limits, ownership, and observability.
