# Choosing a Shared Argo CD or Multiple Instances by Trust Boundaries

A single shared Argo CD instance can serve multiple teams when the teams accept the same platform governance domain and have clear permissions through AppProject, RBAC, and Kubernetes permissions. Multiple instances are appropriate when you need to separate control plane administrative permissions, credentials, rendering tools, upgrade cycles, or blast radius between domains that cannot share trust in a single installation.

The unit of decision is not necessarily “one team,” “one cluster,” or “one Application.” It is **the trust and operational boundary**: who is allowed to affect each other's configuration, credentials, and deployment capabilities; which incidents are acceptable to impact simultaneously; and who is responsible for recovery.

This lesson establishes selection criteria, points out boundaries that are not created by namespaces alone, and then walks through designing for multiple teams without deploying additional control planes.

## 1. Start with permissions that can affect one another

An Argo CD installation handles multiple deployment-related components: users/groups, Applications, AppProjects, repositories, rendered outputs, cluster credentials, and controllers. Two teams sharing an installation may have separate API permissions while still depending on the same administrators and components.

Ask specific questions:

| Question | Why does it matter? |
|---|---|
| Who can modify `argocd-cm`, `argocd-rbac-cm`, AppProjects, or Argo CD workloads? | These permissions can alter the behavior and deployment scope of the entire installation |
| Who manages repository/cluster credentials? | Credentials determine the sources and destinations the system can actually access |
| Who can install a Config Management Plugin or change rendering tools? | This changes executable code/tools in the manifest generation pipeline |
| Who has write access to trusted repositories? | Git content can become changes in the cluster |
| Who reads logs, backups, and operational data? | Operational data boundaries must also match team requirements |
| Which applications are allowed to be affected by an upgrade failure or resource exhaustion? | Defines the blast radius that needs isolation |

A trust boundary does not imply that teams have malicious intent. A team may be trusted to modify their own applications while not being allowed to change another team's deployment policy or plugins. Or two teams may trust the same platform team, yet require independent upgrades or recovery.

Kubernetes describes multi-tenancy as a spectrum of isolation levels, combining control plane and data plane controls as needed; there is no single “multi-tenant” label that guarantees all forms of isolation. [Kubernetes: Multi-tenancy](https://kubernetes.io/docs/concepts/security/multi-tenancy/).

## 2. The shared single-instance model

```mermaid
flowchart TD
    P[Platform team administers control plane] --> A[Shared Argo CD]
    G1[Team Alpha and Alpha repository] --> A
    G2[Team Beta and Beta repository] --> A
    A --> J1[AppProject Alpha]
    A --> J2[AppProject Beta]
    J1 --> N1[Allowed Alpha destination]
    J2 --> N2[Allowed Beta destination]
```

The Argo CD installation documentation describes a multi-tenant installation as one that typically serves multiple development teams and is maintained by a platform team. Users access the API server via the UI or CLI. [Argo CD: Installation](https://argo-cd.readthedocs.io/en/stable/operator-manual/installation/).

### Potential operational benefits

- A single place to configure SSO, RBAC, observability, and support processes.
- A single set of standards for upgrades, backups, rendering configuration, and cluster connections.
- Application teams focus on manifests and operations within their assigned scope.
- Separation can be modeled via AppProjects without duplicating the entire system for each team.

These benefits hold when the platform team can genuinely manage the installation lifecycle centrally. If every team still edits all shared system configurations themselves, the model no longer maintains the responsibility boundaries shown in the diagram.

### What remains shared

Teams depend on the same Argo CD administrative permissions, the same upgrade process, and at least part of the controller/repo-server/API/cache capacity. A slow-rendering repository or a high volume of changes can put operational pressure on the installation; proper sizing, monitoring, and controls are needed.

AppProject and RBAC restrict valid actions through Argo CD; they do not turn each project into an independent process, credential store, or cluster control plane.

## 3. Required layers when sharing an instance

### 3.1. AppProject restricts sources, destinations, and resource types

Each team needs an explicit scope of repositories, destination clusters/namespaces, and resource types. Project roles and global RBAC govern who can view, sync, or modify the corresponding Argo CD objects. [Argo CD: Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

Do not treat a project with `sourceRepos: ['*']`, wildcard destinations, and wildcard cluster resources as proof that teams are separated. Different project names do not create a boundary if the policy inside remains wide open.

### 3.2. Control plane namespace belongs to the platform governance domain

Permission to deploy into the namespace hosting Argo CD can allow affecting the configuration/permissions of the system itself. The declarative setup documentation warns that a project able to deploy into the Argo CD namespace carries very high administrative privilege. [Argo CD: Declarative Setup — Projects](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#projects).

Therefore, do not treat letting application teams write arbitrary Applications/AppProjects/Secrets directly in the control plane namespace as a neutral self-service approach. You must design permissions for creating/editing Applications and selecting projects, rather than only restricting sync permissions afterward.

### 3.3. If Applications need to reside in team namespaces

Applications in any namespace supports an alternative declarative model, but you must configure the namespaces watched by the installation and the appropriate AppProject `sourceNamespaces`. Distinguish the namespace holding the Application from the workload's destination namespace, and use RBAC identifiers matching this model. [Argo CD: Applications in any namespace](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-any-namespace/).

That feature does not automatically split the installation into independent control planes. AppProject remains a critical governance point, and permission to modify system-level configuration still needs to stay within the trust domain.

### 3.4. Kubernetes RBAC and workload policies remain necessary

An AppProject allowlist does not replace Kubernetes credentials, Roles/RoleBindings, admission controls, network policies, or workload resource quotas. In particular, permission to create a Deployment allows specifying a Pod template; if you want to restrict sensitive Pod configurations, you need appropriate content policies in the target cluster.

You can use narrowly scoped credentials or impersonation, depending on version capabilities, to control the deployment principal. However, if a single control plane and its administrators are still trusted to manage everything, it remains a shared governance domain. [Argo CD: Application Sync using impersonation](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-sync-using-impersonation/).

## 4. The multi-instance model

```mermaid
flowchart LR
    subgraph T1[Internal trust domain]
        P1[Admin group 1] --> A1[Argo CD 1]
        A1 --> D1[Credentials and destinations 1]
    end
    subgraph T2[Separate trust domain]
        P2[Admin group 2] --> A2[Argo CD 2]
        A2 --> D2[Credentials and destinations 2]
    end
```

Splitting instances allows designing components separately, such as:

- Administrators and control plane access permissions.
- Repository/cluster credentials and their rotation/revocation processes.
- Plugins, rendering tool images, and system configuration.
- Upgrade schedules, version testing, and rollback plans.
- Compute resources, observability, backups, and on-call incident procedures.

These boundaries only exist if the actual deployment also separates them properly. Creating two Argo CD namespaces and attaching the same cluster-admin credentials to both does not make write access to destinations independent under a least-privilege goal.

### Common ways to split

| Split approach | Appropriate when | What to verify |
|---|---|---|
| By production and non-production | Deployment permissions, system changes, and blast radius must be separated by environment | Ensure test instances do not unintentionally retain write credentials to production |
| By governance/partner domain | Groups need to self-administer a control plane within their own scope | Are Kubernetes permissions of the instances and control cluster admins truly separated? |
| By cluster or region | Operational, connectivity, or failure requirements need regional independence | Do shared Git/IdP/backups remain correlated points of failure? |
| By rendering tool or special configuration | One domain needs plugins/versions another domain does not accept | Do repo-server and related secret sources also need separation? |
| Hybrid | Most teams share a platform, while certain domains have special requirements | Are there clear criteria for placing a team/application into each domain? |

You do not need one instance per Application simply because they have different names. Conversely, two small teams may still need separation if they cannot share administrative permissions and credentials.

## 5. What multiple instances do not automatically isolate

### 5.1. The Kubernetes host cluster still has shared administrative control

Two installations in two namespaces on the same cluster can partially separate namespace permissions and compute resources. However, the Kubernetes API server, CRDs, certain cluster-scoped resources, nodes, and cluster administrators may still be shared infrastructure.

If the requirement is isolation between mutually untrusted parties at the control plane or data plane level, cluster/runtime isolation must also be evaluated. Do not claim a separate Argo CD namespace satisfies all such requirements. [Kubernetes: Multi-tenancy](https://kubernetes.io/docs/concepts/security/multi-tenancy/).

### 5.2. CRDs and cluster-scoped resources need clear ownership

Argo CD CRDs are cluster-level objects. Multiple instances in the same Kubernetes cluster do not each get a per-namespace CRD schema for the same API. A process is needed to manage CRDs and version compatibility during upgrades.

Argo CD documentation provides `namespace-install.yaml` for cases where an installation only needs namespace permissions and deploys using provided credentials; this bundle does not include CRDs, which must be managed separately. [Argo CD: Namespace installation](https://argo-cd.readthedocs.io/en/stable/operator-manual/installation/#non-high-availability).

Do not apply multiple manifest bundles with overlapping cluster-scoped names without checking ownership. Beyond CRDs, check ClusterRoles, ClusterRoleBindings, or related components of the chosen installation method. Having a single platform owner responsible for shared resources is usually easier to operate than two instances trying to reconcile them simultaneously.

### 5.3. Credentials and destinations can still overlap

If two instances have write permissions to the same resource, a misconfiguration on one side can still affect the other. You must designate a single primary managing owner for each resource identity: cluster, group/kind, namespace, and name.

`installationID` helps distinguish tracking when multiple Argo CD instances manage a shared cluster. It is not Kubernetes RBAC, not a distributed lock, and does not prevent two desired sources from writing to the same object. [Argo CD: Resource Tracking — Installation ID](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/#installation-id).

### 5.4. Shared dependencies can cause correlated failures

The Git provider, IdP, registry, DNS, network, backup system, or upgrade automation may still be shared. Automation that updates every instance simultaneously can cause outages at the same time even if Pods/namespaces are separate.

You must separate rollout schedules and verification workflows when the goal is to reduce correlated impact, not merely duplicate configurations.

## 6. Repositories and plugins are part of the trust model

Anyone with write access to a repository trusted by Argo CD can affect the deployed manifests. Chart sources, remote bases, and dependencies must also be understood; an initial repo allowlist does not replace reviewing the entire rendering chain. The Argo CD security documentation explains the implications of Git write permissions and running configuration management tools. [Argo CD: Git & Helm Repositories](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/#git--helm-repositories).

A Config Management Plugin is a special trust point. Plugins execute tools during manifest generation and can be configured with additional data/access capabilities. Administrators must select appropriate plugins and usage scopes. [Argo CD: Config Management Plugins](https://argo-cd.readthedocs.io/en/stable/operator-manual/config-management-plugins/).

Implications for architecture selection:

- If all teams use platform-managed rendering tools and accept that level of trust, a shared instance has a clear operational basis.
- If a partner needs to replace images/plugins themselves or introduce arbitrary executable code into rendering, that requirement differs from editing application YAML; you should evaluate a separate control plane domain and corresponding Kubernetes boundaries.
- Splitting a repository by directory alone does not create a runtime sandbox per directory.

You do not need to assume every repository contains secrets. You need to know what data the tools and installation actually process, who can modify the tools, and then decide the appropriate trust scope.

## 7. HA, sharding, and instance count solve different problems

| Measure | Primary goal | Does not automatically create |
|---|---|---|
| Multiple replicas/HA | Availability of a single installation and its components | Independent governance domains per team |
| Controller sharding | Distributing cluster/controller management workload | Per-tenant admin permissions/credentials |
| Increasing repo-server/controller resources | Processing capacity | Authorization policies and new access controls |
| Multiple instances with separate config/permissions | Partial separation of governance, credentials, and operations | Infrastructure isolation if relying on shared admin/runtime/cluster |

The HA documentation describes availability, repo-server scaling, and controller distribution. Those features should be chosen based on load and SLOs, not used as proof that teams have separate trust boundaries. [Argo CD: High Availability](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/).

Similarly, do not choose to split instances just because you hit a slow rendering queue before understanding the cause. If the issue is sizing or a workload causing pressure, it can be addressed at the appropriate capacity/scope layer. If the issue is that a team needs to self-manage plugins without affecting other teams, adding replicas does not solve that permission requirement.

## 8. Decision matrix

This is a technical evaluation framework, not a scoring formula. A mandatory trust boundary requirement should not be traded off for operational savings.

| Criterion | Shared instance is justified when | Lean toward multiple instance domains when |
|---|---|---|
| System governance | Teams trust the same platform owner | Parties do not accept sharing control plane admins |
| Credentials | Teams accept platform-managed shared access with controlled scope | Credential access/revocation and governance must be separated |
| Git and rendering | Sources are governed, tools are platform-controlled | Parties swap plugins/runtimes themselves or have different source trust levels |
| Upgrades | A single schedule and compatible standard set can be used | Independent testing/pausing/upgrading per domain is needed |
| Blast radius | A single delivery incident affecting the shared app set is acceptable | Impact between critical domains must be contained |
| Observability/backup | Teams share trust in operational data access and management | Configuration/operational data must be governed in a separate domain |
| Scale | Platform can operate centralized capacity | Load/network scope or operations require intentional management splitting |
| Operational staffing | A team exists to maintain the shared platform and policies | Sufficient standardization/automation exists to sustain multiple installations long-term |

A sound conclusion looks like:

```text
Choose a shared instance for internal teams Alpha/Beta because they trust the same platform admin,
do not need to modify plugins, and accept a shared upgrade schedule.
Separate production for domain Gamma due to requirements for separate admin permissions and credentials.
Conditions still to be met: Kubernetes permissions, repo ownership, backups, and cross-checks.
```

Do not conclude simply with “the company has many teams” or “every cluster should have one Argo CD.” Those statements do not identify who must be isolated from whom and for which capabilities.

## 9. Design exercise for two teams

This exercise does not require installing another Argo CD instance. The deliverable is an architecture decision record with assumptions, a diagram, minimal policies, and a verification plan.

### 9.1. Input scenario

- Alpha and Beta are two internal teams that both trust the platform team to administer GitOps.
- Each team has its own repository and workload namespace on a shared application cluster.
- Teams can modify manifests and sync their own Applications; platform retains configuration permissions for the control plane and AppProjects.
- Both use platform-provided Helm/Kustomize and do not install plugins themselves.
- They accept a shared upgrade schedule but want early detection of abnormal load from a team.

Given these assumptions, a shared instance is a justified option to test. This is a conclusion from the scenario, not a claim that every two-team setup should share an instance.

### 9.2. Fill in the boundary table

| Capability | Alpha | Beta | Platform |
|---|---|---|---|
| Edit Alpha workload manifests | Yes | No | Per chosen governance process |
| Edit Beta workload manifests | No | Yes | Per chosen governance process |
| Sync Alpha Applications | Yes | No | Appropriate support permissions |
| Sync Beta Applications | No | Yes | Appropriate support permissions |
| Edit AppProject/global RBAC/plugins | No | No | Yes |
| Manage installation cluster/repository credentials | Cannot self-edit control plane | Cannot self-edit control plane | Yes |
| Create shared cluster-scoped resources | Via platform process | Via platform process | Clear ownership |

If an actual row differs from the table, state it explicitly before designing policies. For example, “Alpha can self-manage cluster credentials” creates significantly different governance requirements than “Alpha can sync an Application.”

### 9.3. Example AppProject for a shared instance

These are illustrative manifests for the design exercise; do not apply them blindly to a live system. Applications in the control plane namespace are managed by platform/bootstrap; teams interact via the Argo CD API and repositories within their granted scope.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: alpha
  namespace: argocd
spec:
  description: "Alpha workload delivery under a shared platform"
  sourceRepos:
    - https://git.example.com/alpha/app-config.git
  destinations:
    - server: https://kube-apps.example.com
      namespace: alpha-apps
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
    - group: ""
      kind: Service
    - group: apps
      kind: Deployment
    - group: apps
      kind: ReplicaSet
    - group: ""
      kind: Pod
  clusterResourceWhitelist: []
  roles:
    - name: deployer
      groups:
        - org:alpha:developers
      policies:
        - p, proj:alpha:deployer, applications, get, alpha/*, allow
        - p, proj:alpha:deployer, applications, sync, alpha/*, allow
```

Project Beta has the same structure, but the repository, destination namespace, role subject, and group must be scoped to Beta:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: beta
  namespace: argocd
spec:
  description: "Beta workload delivery under a shared platform"
  sourceRepos:
    - https://git.example.com/beta/app-config.git
  destinations:
    - server: https://kube-apps.example.com
      namespace: beta-apps
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
    - group: ""
      kind: Service
    - group: apps
      kind: Deployment
    - group: apps
      kind: ReplicaSet
    - group: ""
      kind: Pod
  clusterResourceWhitelist: []
  roles:
    - name: deployer
      groups:
        - org:beta:developers
      policies:
        - p, proj:beta:deployer, applications, get, beta/*, allow
        - p, proj:beta:deployer, applications, sync, beta/*, allow
```

The namespaces are pre-provisioned by the platform. Teams are not yet allowed to create Namespaces, RBAC, or CRDs; if a chart requires additional kinds, they must be added based on verified need. Do not open wildcards to cover a manifest missing from the table.

Two YAML files are not enough to prove isolation: you must also check global/default policies, actual group memberships, destination credentials, Kubernetes policies, write access to bootstrap sources, and any other write paths. A broad global role can still grant cross-team access even when a project role looks narrow.

### 9.4. Build a permission verification matrix

In a prepared lab environment, use real sessions for each group and read/permission checks; do not attempt resource deletion as a test.

Example for an Alpha user, when Applications reside in the default management namespace:

```bash
ARGO_CONTEXT=training-shared-argocd

argocd account get-user-info --argocd-context "$ARGO_CONTEXT"

argocd account can-i get applications alpha/demo \
  --argocd-context "$ARGO_CONTEXT"

argocd account can-i sync applications alpha/demo \
  --argocd-context "$ARGO_CONTEXT"

argocd account can-i sync applications beta/demo \
  --argocd-context "$ARGO_CONTEXT"

argocd account can-i delete applications alpha/demo \
  --argocd-context "$ARGO_CONTEXT"
```

Under the minimal design, Alpha can get/sync Alpha, cannot sync Beta, and cannot delete Applications. Repeat correspondingly for Beta. If the tester is an admin or belongs to another broad group, the results do not represent the tenant being evaluated.

Additional verification cases:

| Case | Design expectation |
|---|---|
| Alpha uses Beta repo | Project rejects out-of-scope source |
| Alpha deploys to beta-apps | Project rejects out-of-scope destination |
| Alpha manages ClusterRole | Blocked by project/resource policy and appropriate cluster permissions |
| Alpha modifies AppProject/global config | No tenant permissions for this action |
| Alpha pipeline | Has permissions only for its own Application set |
| A rendering source causes high load | Observable signals and handling procedures exist, not left unchecked |

Any write tests must use harmless fixtures in an isolated environment, with a clear cleanup plan. For this design exercise, documenting the inputs, control layers, and evidence to collect is sufficient; do not send invalid manifests to production to prove limits.

### 9.5. Requirement change: Beta becomes a self-managed partner domain

Suppose Beta needs to:

- Install their own plugins/rendering images.
- Choose their own Argo CD upgrade timing.
- Manage their credentials and operational data in a separate domain.
- Have no ability to affect Alpha's control plane or destinations.

The initial responsibility table no longer fits. One option is to separate Argo CD Beta, Beta credentials, and Beta administrative permissions; then evaluate whether a shared host cluster can be used or if further cluster/runtime separation is needed based on the actual trust level.

Do not simply rename the Beta AppProject and claim the new requirements are met. Plugin and control plane admin requirements go beyond ordinary workload sync permissions.

### 9.6. Write a brief decision record

Result template:

```text
Objective to achieve:
Trust domains and trusted administrators:
Who must not affect whose configuration/credentials:
Chosen option and alternatives considered:
Where control plane, repo-server, and credentials reside:
Relevant AppProject/RBAC/Kubernetes policies:
Cluster-scoped resources with designated owners:
Remaining shared dependencies:
Acceptable blast radius:
Upgrade, backup, and recovery approach:
Allowed/denied test cases to verify:
Conditions that require revisiting this decision:
```

A valuable decision record also states what is not isolated. For example, two instances on the same host cluster still trust the host cluster administrator; that can be a valid assumption if accepted and explicitly recorded.

## 10. Operating multiple instances as an owned system

Splitting instances increases the number of places where configuration must be kept accurate. Prepare at least:

| Item | What to standardize |
|---|---|
| Inventory | Instance, owner, version, managed clusters, destinations, and installation ID |
| Configuration | Git sources, RBAC/project standards, plugins, and exception handling |
| Credentials | Issuance scope, storage location, rotation, and revocation |
| Upgrades | Pre-testing, CRD compatibility if shared, domain-by-domain rollout |
| Observability | Login/render/reconcile/sync failures and processing capacity |
| Backup/restore | Configurations and data needing recovery, access permissions, and restore drills |
| Ownership boundaries | Single owner for cluster-scoped resources and each workload set |
| Incident on-call | Who handles which part, escalation paths when failures cross boundaries |

Do not let “multiple instances” turn into “multiple installations nobody upgrades.” Without repeatable operations, a hybrid model with a few clearly separated domains may be more practical than splitting for every small team.

When two instances access the same cluster, use an appropriate tracking/installation ID and verify they do not declare the same resource. Restrict credentials to the necessary scope rather than relying on promises that parties will not use permissions they possess.

## 11. Migrating from shared to multiple instances

Architectural migration needs to preserve workloads and avoid two writers reconciling the same resource. A principled plan:

1. Inventory Applications, direct/dependent resources, credentials, and the legacy Application generation source.
2. Prepare the target instance with appropriate policies, rendering tools, and destination permissions.
3. Compare rendered outputs to preserve identity and functional configuration on initial adoption.
4. Stop the old write source for the target scope; handle parent ApplicationSets/Applications if present.
5. Retain resources when terminating the old management objects as planned, avoiding unintended cascading/pruning.
6. Hand over management to the receiving instance in a controlled manner and verify UID, tracking, data, and serving status.
7. Retire old credentials/permissions once handover is verified while retaining an appropriate recovery plan.

Do not simultaneously migrate instances, perform major chart upgrades, and change workload namespaces if those changes can be separated. A resource having the same name after migration is not enough to prove it was not deleted and recreated; UID and serving checks provide additional evidence.

Multiple instances do not fix a handover lacking clear ownership. If the old source still recreates the Application or retains sync rights over the same resource, adding an installation ID alone does not resolve overlapping management.

## 12. Misconceptions to avoid

| Misconception | More accurate view |
|---|---|
| Having two AppProjects means two completely independent security domains | They still share the control plane/admins and part of the processing infrastructure |
| Having two Argo CD namespaces provides absolute isolation | Host cluster, CRDs, nodes, admins, and destination permissions may still be shared |
| HA is per-tenant multi-instance | HA addresses availability of one installation, not dividing trust permissions |
| Split purely by number of teams | Must evaluate permissions, credentials, plugins, upgrade schedules, and blast radius |
| Same cluster mandates one Argo CD | Multiple instances are possible if ownership/permissions/shared resources are designed |
| Different clusters always require multiple Argo CDs | One instance can manage multiple destinations; the decision also depends on trust/operational domains |
| Switching instances immediately stops workloads | A delivery/control plane outage does not automatically stop running Pods; new deployments and reconciliation are affected depending on specific conditions |
| Tenants only need UI restrictions | Must also evaluate API permissions, direct Kubernetes access, and Git/bootstrap sources |

## 13. Check your understanding

**1. Can two teams that trust the same platform admin, tools, and upgrade schedule share an Argo CD instance?**

Yes, with appropriate AppProject/RBAC, credentials, and Kubernetes policy layers, accompanied by cross-permission verification and shared capacity operations.

**2. A team needs to modify repo-server plugins themselves without affecting other teams. Is a separate AppProject enough?**

Not enough to conclude so. Tool/control plane modification permissions must be treated as a separate trust boundary, typically leading to evaluating a separate instance/runtime.

**3. Why can two instances using the same cluster-admin credentials still affect each other's workloads?**

Because effective API permissions remain broad. Separating processes does not narrow the write capabilities of credentials.

**4. Why do multiple instances on the same cluster need a CRD plan?**

Because cluster-level CRDs are shared for the same API, rather than isolated per instance namespace.

**5. Does sharding replace domain-based administrative permission separation?**

No. It serves work distribution; admin permissions, configuration, and credentials must be designed separately.

**6. What signs indicate a shared-instance decision should be revisited?**

Changes in admin/credential boundaries, adding self-managed executable tools for one party, requirements for independent upgrades/recovery, or an unacceptable blast radius.

The choice should be based on which capabilities need separation and which dependencies are acceptable to share. A well-governed instance can serve multiple internal teams; multiple instances only create meaningful boundaries when permissions, credentials, tools, and operational responsibilities are separated toward the same goal.