# Distinguishing the Argo CD Cluster from Target Application Clusters

## Lesson Objectives

After this lesson, you will be able to identify where Argo CD components run and where workloads live; read `destination` in an `Application` accurately; distinguish kubeconfig contexts, registered cluster names, and API addresses; and explain connectivity, authorization, and outage impacts in a multi-cluster model.

This lesson belongs to the **Architecture** chapter of the `DEVOPS_ARGO_CD` module. Understanding both cluster roles helps apply GitOps in the right place, avoiding placing `Application`s in the wrong cluster or assuming applications must run wherever Argo CD is installed.

## 1. Two Roles Can Share One Cluster or Reside in Separate Clusters

**The Argo CD cluster** is the Kubernetes cluster running the components of an Argo CD instance: API server, repository server, application controller, and additional configured components. In this lesson, it is called the **management cluster**.

**The application deployment cluster** is the cluster selected as an `Application`'s destination, hosting workload resources such as `Deployment`, `Service`, `ConfigMap`, or `Rollout`. In this lesson, it is called the **target cluster**.

| Question | Management Cluster | Target Cluster |
| --- | --- | --- |
| Where do Argo CD Pods run? | Yes, for the instance in question | Not required |
| Where do `Application`s reside by default? | In the Argo CD management namespace | Not needed just because it is a target |
| Where do app `Deployment`s reside? | Yes if also selected as a destination | Yes, per destination |
| What role does it play? | Operates the delivery and reconciliation layer | Runs and manages Kubernetes workloads |

One cluster can hold both roles simultaneously. For instance, a learning environment with a single cluster runs Argo CD in namespace `argocd` and apps in namespace `catalog-dev`. In another system, Argo CD runs in `management`, while apps run in `prod-east` and `prod-west`.

Argo CD supports multi-cluster management; each `Application` specifies its destination cluster and namespace. [Argo CD Overview](https://argo-cd.readthedocs.io/en/stable/).

## 2. Centralized Model Viewed from Resources

```mermaid
flowchart LR
    GIT[Config Git] --> REPO
    USER[Operator] --> UI
    subgraph M[Management cluster]
        UI[Argo CD API server]
        REPO[Repo-server]
        CTRL[Application controller]
        APP[Application CR]
        UI --> APP
        APP --> CTRL
        REPO --> CTRL
    end
    subgraph E[Cluster prod-east]
        APIE[Kubernetes API]
        WE[App Deployment and Service]
        APIE --> WE
    end
    subgraph W[Cluster prod-west]
        APIW[Kubernetes API]
        WW[App Deployment and Service]
        APIW --> WW
    end
    CTRL -->|Observe and sync| APIE
    CTRL -->|Observe and sync| APIW
```

This is the common hub-and-spoke direct connection model: the application controller in the management cluster communicates with the Kubernetes API of target clusters. Kubernetes controllers at each target continue running their workloads. `repo-server` generates desired manifests, while the controller handles reconciliation and sync coordination. [Argo CD Architecture](https://argo-cd.readthedocs.io/en/stable/operator-manual/architecture/).

In this model, target clusters do not need another Argo CD instance installed just to be managed by the central instance. However, if manifests require extension APIs such as `Rollout`, the target cluster must have the corresponding CRD and controller; having them on the management cluster does not automatically make those APIs exist on the target cluster.

An `Application` living in the management cluster also does not mean the resources it delivers must reside in the same cluster. Management objects and managed objects can live on two independent Kubernetes APIs.

## 3. Do Not Confuse Four Types of Names and Addresses

| Information | Where Does It Belong? | Example |
| --- | --- | --- |
| Kubeconfig context | Kubernetes client configuration on a machine or active environment | `prod-east-admin` |
| Cluster name in Argo CD | Cluster record inside an Argo CD instance | `prod-east` |
| Kubernetes API server URL | Cluster API endpoint | `https://k8s.prod-east.example.com` |
| Namespace | Resource scope inside a cluster | `catalog-prod` |

A kubeconfig context binds cluster, user, and namespace info for tools like `kubectl`. One cluster can be accessed via multiple contexts using different accounts. Context names are not attributes automatically present on every machine. [Organizing Cluster Access Using kubeconfig](https://kubernetes.io/docs/concepts/configuration/organize-cluster-access-kubeconfig/).

A cluster name in Argo CD also does not have to match a kubeconfig context name. For instance, an administrator uses context `prod-east-admin` to register a cluster under the name `prod-east`; `Application`s then reference that Argo CD record or its matching server URL.

Another URL pair must also be kept distinct:

```text
https://argocd.platform.example.com → Argo CD API/UI
https://k8s.prod-east.example.com   → Target cluster Kubernetes API
```

Logging in with the `argocd` CLI to the Argo CD API does not change `kubectl`'s current context. Switching `kubectl` contexts does not change the `destination` of an `Application` stored in Argo CD.

## 4. Same Cluster: Meaning of kubernetes.default.svc

When deploying into the same cluster where Argo CD runs, you can use the in-cluster address:

```yaml
destination:
  server: https://kubernetes.default.svc
  namespace: catalog-dev
```

This is the Kubernetes API address used for the Argo CD instance's own local cluster. It does not mean "whichever cluster is currently selected on your laptop." Argo CD's getting-started guide uses this address when deploying within the same cluster. [Registering a Cluster and In-Cluster Deployment](https://argo-cd.readthedocs.io/en/stable/getting_started/).

Example `Application`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-dev
  namespace: argocd
spec:
  project: catalog-team
  source:
    repoURL: https://git.example.com/platform/catalog-deploy.git
    targetRevision: main
    path: environments/dev
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-dev
  syncPolicy: {}
```

The example assumes a real repository replaces the sample URL, `AppProject` `catalog-team` allows the source/destination, the target namespace exists, and required permissions are configured.

There are two namespaces with two distinct roles:

- `metadata.namespace: argocd` is where the example `Application` object lives.
- `destination.namespace: catalog-dev` is the target namespace for workloads.

The destination namespace provides the namespace for namespaced resources whose manifests do not declare one explicitly. It does not convert cluster-scoped resources into namespaced resources or override every namespace already specified in manifests. [Application Reference](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

Installing Argo CD in namespace `argocd` also does not mean every application should be placed in that namespace. Where the management layer runs and where workloads run must be chosen according to permissions and operational structure.

## 5. Different Cluster: Application Requires a Registered Destination

For a central Argo CD instance to manage an external cluster, it needs connection details and an appropriate authentication mechanism. Argo CD stores cluster configurations as Kubernetes `Secret`s in the management namespace, containing identity, server, and access settings per auth method. [Declarative Setup for Clusters](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/).

Once `prod-east` is properly registered, `destination` can reference it by name:

```yaml
destination:
  name: prod-east
  namespace: catalog-prod
```

Or reference it by its corresponding server URL:

```yaml
destination:
  server: https://k8s.prod-east.example.com
  namespace: catalog-prod
```

These are alternative ways to specify destination. Do not set both `name` and `server` for the same destination. The `name` used must be the name registered in the Argo CD instance, not automatically your local machine's context name. [Destination in Application](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

Example showing differences compared to the dev `Application`:

```yaml
metadata:
  name: catalog-prod-east
  namespace: argocd
spec:
  project: catalog-team
  source:
    repoURL: https://git.example.com/platform/catalog-deploy.git
    targetRevision: main
    path: environments/prod
  destination:
    name: prod-east
    namespace: catalog-prod
  syncPolicy: {}
```

This is a snippet illustrating source/destination relationships, not a complete resource with `apiVersion` and `kind`. The `Application` remains stored in the management cluster; the `Deployment` for `catalog-prod-east` will be created in cluster `prod-east` upon successful sync.

Registering a cluster does not automatically copy applications or create `Application`s for every repository. An `ApplicationSet` using a Cluster generator can automatically generate `Application`s from the cluster list if configured; that is a separate automation layer.

## 6. Registering a Cluster Is Configuring Access Permissions

Two common inspection commands before designing connectivity:

```bash
kubectl config get-contexts
argocd cluster list
```

The first shows contexts available to the Kubernetes client; the second shows clusters currently known to the Argo CD instance. Both lists serve two different configuration systems.

One CLI registration form looks like:

```bash
argocd cluster add prod-east-admin --name prod-east
```

This is a configuration-modifying command, not a read-only command. Following the default workflow documented in the getting-started guide, the command can create an `argocd-manager` `ServiceAccount` and bind administrative permissions in the cluster selected by the context. Design permissions carefully before using it in production systems. [cluster add Behavior](https://argo-cd.readthedocs.io/en/stable/getting_started/), [Command Reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_add/).

Declarative configuration or platform-integrated authentication methods can be used instead of the same token pattern everywhere. Regardless of approach, determine:

- Which API endpoint will Argo CD connect to from its environment?
- Which identity is used on the target cluster?
- Which resources can that identity read and modify?
- How are credentials or trust managed, rotated, and revoked?

Admin permissions used during registration and long-lived runtime permissions must be reviewed per operational model. Do not assume Argo CD must have full write permissions across every cluster simply because the tool supports multi-cluster management.

## 7. Network Connectivity Has Multiple Independent Paths

| Connection Path | Purpose | Potential Impact on Failure |
| --- | --- | --- |
| User → Argo CD API | UI/CLI, management operations | Users cannot log in or invoke operations |
| Repo-server → Git/chart/dependencies | Fetch sources, generate manifests | Cannot produce desired state |
| Controller → Target Kubernetes API | Observe and sync | Cannot read or update target resources |
| Kubelet at target → container registry | Pull Pod images | Manifests apply, but Pods cannot pull images |
| Workload → dependent systems | Application functionality | App may run yet fail to serve properly |

Successful connectivity from a laptop to the `prod-east` API does not prove the controller `Pod` in the management cluster can reach that API. A private endpoint, a loopback address in kubeconfig, or a VPN route present only on the user's machine can cause this discrepancy.

Similarly, workload image-pull permissions are not replaced by Argo CD's Git read credentials. Both credential types belong to separate usage paths.

GitOps is often called pull-based because the agent fetches desired state from the source. In this centralized topology, the controller must still actively connect out to target clusters' Kubernetes APIs to reconcile and sync. Consider both the config-fetching direction and the API-management direction when designing firewalls and networking.

## 8. Authorization Layers Must All Permit the Action

For a user to deploy a workload, multiple conditions must simultaneously hold:

1. The user or automation has permission to invoke the action in Argo CD.
2. `AppProject` permits the source, destination, and resource kinds.
3. The cluster configuration permits the managed scope.
4. The identity Argo CD uses is authorized by Kubernetes RBAC at the destination.
5. Other controls on the target API accept the resources.

`AppProject` can restrict clusters/namespaces and resource kinds. This is an Argo CD-level policy; it does not automatically create `RoleBinding`s on external clusters. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

For example, `AppProject` allows `catalog-prod` on `prod-east`, yet Argo CD's `ServiceAccount` lacks permission to create `ConfigMap`s there. The `Application` can still hit permission errors during sync. Conversely, if cluster credentials are overly broad while `AppProject` disallows the destination, actions via the `Application` remain restricted by the project.

Because the management cluster holds information enabling access to target clusters, access to Argo CD's configuration namespace and credentials carries implications across the entire managed fleet. [External Cluster Credentials and Cluster RBAC](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/).

## 9. Choosing a Topology by Operational Boundaries

| Topology | Advantage | Design Considerations |
| --- | --- | --- |
| Argo CD and workloads on same cluster | Simple for small setups, fewer external connections | Management layer resources and permissions share app environment |
| One Argo CD managing multiple clusters | Centralized observability and CD config | Connections to many APIs, permission blast radius, central outage impact |
| Dedicated instance per cluster or group | Isolates management scope and permissions per environment | Managing multiple instances, shared config, and upgrade processes |
| Hybrid by region or trust tier | Flexible per ops teams and networks | Clearly define which instance owns each `Application`/resource |

This table is a design analysis, not a requirement to separate clusters in all cases. Weigh cluster count, network requirements, permissions, `Application` volume, and recovery capabilities.

If two instances are both authorized to manage the same resource, define ownership explicitly to prevent them from overwriting each other. Pointing to the same Git repository does not automatically make instances coordinate safely.

Separating the management cluster from production isolates certain operational boundaries, but does not automatically make Argo CD highly available. Pods, storage, dependencies, networking, and recovery procedures for the management layer still require separate design.

## 10. What Happens When One Side Fails?

### Management Cluster or Argo CD Fails

Workloads already deployed on target clusters continue to be managed by Kubernetes there. If Argo CD controllers stop running, changes requiring them will not be reconciled or synced during that outage. Also distinguish an unreachable UI from all controllers being down.

For example, production keeps serving normally yet receives no new releases because central Argo CD is down. During recovery, verify sources and policies before automated loops resume processing pending changes.

### Target Cluster Is Unreachable

Argo CD may stay healthy and read Git, yet fail to observe or sync properly to that target cluster. Other target clusters with independent connectivity do not necessarily suffer the same error. Stale status in the UI should not be used as proof that current resources match the last observation.

### Git or Render Source Is Unreachable

Both clusters may be healthy while fetching new desired state is blocked. Separate configuration source health from cluster API health and application health.

Argo CD recovery covers appropriate management configuration and data; backing up application data on target clusters is a separate responsibility. Git does not inherently hold all credentials or runtime data. [Disaster Recovery](https://argo-cd.readthedocs.io/en/stable/operator-manual/disaster_recovery/).

## 11. Verifying Where an Application Is Managed

Assume illustrative contexts `management-admin` and `prod-east-admin`. You can trace both sides with read-only commands:

```bash
# Inspect the Application in the management cluster
kubectl --context management-admin -n argocd get application catalog-prod-east -o yaml

# View info currently used by Argo CD
argocd app get catalog-prod-east
argocd cluster list

# Inspect workloads in the target cluster
kubectl --context prod-east-admin -n catalog-prod get deployment catalog-api
kubectl --context prod-east-admin -n catalog-prod get pods,services
```

Names are examples; select real contexts. When reading the `Application`, focus on `metadata.namespace`, `spec.destination`, and source/revision. When reading workloads, verify the right target context and namespace.

| Symptom | Useful Deduction |
| --- | --- |
| `Application` not found on `prod-east` | May be normal because the `Application` resides in the management cluster |
| `Deployment` not found in namespace `argocd` | Check `destination`; do not assume the workload is undeployed |
| Used context name as `destination.name` and failed | Verify the registered cluster name in Argo CD |
| Switched `kubectl` context, yet `Application` deploys to old target | The `destination` stored on the `Application` has not changed |
| Sync to external cluster times out | Check network path from Argo CD to target API |
| `Pod` reports `ImagePullBackOff` after sync | Check image/registry access from the target cluster |

Removing a cluster record from Argo CD does not destroy the Kubernetes cluster. Changing cluster registration can also affect `ApplicationSet`s using cluster lists, so account for `Application` and workload lifecycles when designing cluster onboarding/offboarding procedures. [Cluster Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-management/).

## 12. Topology Analysis Exercise

An Argo CD instance runs in cluster `management`, namespace `argocd`. `Application` `catalog-prod-east` has destination `prod-east`, namespace `catalog-prod`. The operator's workstation currently selects context `prod-west-admin`.

1. In this lesson's model, which cluster hosts the `Application` CR?
2. Where is the application's `Deployment` expected to reside?
3. Does the current workstation context automatically shift the `Application` to `prod-west`?
4. Which component needs connectivity to the `prod-east` API for Argo CD to reconcile?
5. If `management` experiences an outage, are running `catalog` Pods automatically deleted?
6. If destination is changed to `https://kubernetes.default.svc`, which side becomes the deployment target for this instance?

Hints: the `Application` lives in `management`; the workload lives in `prod-east`/`catalog-prod`; client context and destination are separate configurations; the controller needs connectivity and appropriate permissions; losing the CD layer does not auto-delete workloads; the internal address points to the cluster running that Argo CD instance in this model.

When reading any Argo CD design, clearly establish **where the instance runs, where Applications are stored, which cluster is the destination, and which identity accesses the target**. These four facts connect architecture, networking, and permissions to real deployment behavior.
