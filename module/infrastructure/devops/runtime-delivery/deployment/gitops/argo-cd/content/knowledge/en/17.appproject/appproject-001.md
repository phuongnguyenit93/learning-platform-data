# The Role of AppProject in Organizing and Restricting Applications

When Argo CD serves multiple teams, a YAML-valid Application is not necessarily permitted to pull from any source, deploy to any cluster, or create every type of resource. There needs to be a place to express the scope within which a group of applications is allowed to operate.

**An AppProject is the logical grouping and policy-defining unit for Applications in Argo CD.** It helps organize responsibilities by team or environment while restricting deployment sources, deployment destinations, resource types, and operation permissions on the applications belonging to the project.

This lesson belongs to the **AppProject** chapter of the **DEVOPS_ARGO_CD** module. The goal is to understand the role of projects in GitOps, design reviewable scopes, and practice with an Application allowed to operate within a narrow scope.

## 1. Why is a shared policy layer needed?

Suppose one Argo CD instance serves three teams:

| Team | Typical need | Scope it should not have by default |
|---|---|---|
| Catalog | Deploy APIs and configs in staging | Modify CRDs or control plane configuration |
| Billing | Release applications in its own namespace | Deploy into Catalog's namespace |
| Platform | Provide shared APIs/controllers | Have every product team modify platform resources |

Merely naming Applications after a team does not create these boundaries. A label like `team=catalog` does not decide which repositories or destinations are permitted either.

AppProject turns part of the organizational agreement into configuration enforced by Argo CD. When reviewing an Application, operators can check it against the project scope instead of reading each application as a completely separate exception.

### Organization and control go together

A useful project typically answers:

```text
Who is responsible for this group of applications?
Which sources are trusted for deployment?
Which clusters/namespaces are permitted deployment targets?
Which resource types belong to the team's responsibility?
Who can view, sync, or modify applications through Argo CD?
```

If a project merely has a nice name while every source, destination, and permission is a wildcard, it may still provide organizational grouping, but its practical restriction capability is very broad.

## 2. Relationship between AppProject and Application

Every Application belongs to a project. An Application selects its project via `spec.project`; if not specified, it uses `default`. This relationship is described in the Projects documentation. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

Example:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-api-staging
  namespace: argocd
spec:
  project: catalog-staging
  source:
    repoURL: https://git.example.com/commerce/catalog-config.git
    targetRevision: main
    path: environments/staging
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-staging
```

Read the example across three different objects:

| Value | Meaning in the example |
|---|---|
| metadata.namespace: argocd | Namespace containing the Application CR |
| spec.project: catalog-staging | AppProject applying the policy |
| destination.namespace: catalog-staging | Target namespace for workloads as declared |

The project name and target namespace may be identical by convention. They remain two distinct concepts.

### A project can contain multiple Applications

```mermaid
flowchart LR
    P[AppProject catalog-staging] --> A[Application catalog-api-staging]
    P --> B[Application catalog-worker-staging]
    P --> C[Application catalog-ui-staging]
    A --> N[Permitted namespace/cluster scope]
    B --> N
    C --> N
```

A project is not an additional manifest source automatically merged into each application. Each Application still declares its own source, destination, and sync policy; those choices must fall within the project's policy.

### A project does not own workloads in the ownerReference sense

Do not use the AppProject name to infer the Kubernetes `ownerReference` of a Deployment, Pod, or ConfigMap. Resource tracking, Kubernetes controllers, and lifecycle behavior when deleting an Application are separate mechanisms to read about individually.

Assigning an Application to a project selects policies; it does not replace resource controller relationships and is not a resource backup.

## 3. Four groups of questions when reading a project

| Policy group | Practical question | Common related fields |
|---|---|---|
| Sources | Which sources can the app fetch manifests/charts from? | sourceRepos |
| Destinations | Which clusters/namespaces can the app deploy to? | destinations |
| Resources | Which object types are allowed or blocked? | Resource whitelist/blacklist fields |
| People and automation | Who can do what with the app via Argo CD? | roles and related RBAC policies |

In addition, a project can carry policies such as sync windows, orphaned resource monitoring, or other related configurations. Treat them as supplementary decisions; a project does not need to enable every feature to be useful.

The API structure defines AppProject as a group of applications with controls over where to deploy, what to deploy, and access/operation permissions. [AppProject API implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/pkg/apis/application/v1alpha1/app_project_types.go).

### Choose scope based on shared responsibility

Applications in the same project should have relatively consistent restrictions and responsibilities. If staging and production for the same team have different trusted sources, destinations, and approvers, splitting projects by environment can make policies easier to understand.

If every Application is placed in its own project with identical policies, maintenance overhead may increase without adding useful boundaries. Use permission and operational needs to decide, rather than merely mirroring the Git directory structure.

## 4. Source restrictions: being allowed to use a repo does not mean having credentials

Example project snippet:

```yaml
spec:
  sourceRepos:
    - https://git.example.com/commerce/catalog-config.git
```

This expresses which repository is permitted for Applications belonging to the project. It does not create the repository, grant Git read permissions, or register credentials for a private repository.

Separate two questions when encountering a source error:

```text
Does the project allow using this source?
Can Argo CD connect to and read that source?
```

A repository with valid credentials can still fall outside the project's policy. Conversely, a source already in the allow-list can still fail authentication, certificate, URL, or revision checks.

### Source policy does not replace content review processes

A trusted repository can contain many paths and many changes over time. `sourceRepos` is not a per-directory CODEOWNERS mechanism or a branch pull-request approval policy.

When an application group uses Helm/Kustomize, dependencies or remote bases must also be reviewed. The security documentation notes that the repository allow-list restricts the initial repository; manifest generation tools may reference additional repositories. [Git & Helm repository security](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/#remote-bases-and-helm-chart-dependencies).

Therefore, a team with write access to a trusted source can also change what gets rendered. Project policies and Git workflows need to be designed together.

## 5. Destination restrictions: cluster and namespace must be read together

Example:

```yaml
spec:
  destinations:
    - server: https://kubernetes.default.svc
      namespace: catalog-staging
```

The intent is to permit the corresponding scope in the example. The in-cluster URL refers to the cluster where this Argo CD installation runs; for a different target cluster, use the identifier registered and verified in the actual environment.

Do not assume that because the namespace name `catalog-staging` is the same across two clusters, those two destinations are equivalent. When reviewing, record both the cluster and the namespace.

### Destination policy does not provision the environment

Permitting a destination does not automatically:

- Register the cluster or create cluster access credentials.
- Create the target namespace.
- Grant Kubernetes permissions to the identity Argo CD uses.
- Install CRDs/operators required by the application.

Those steps belong to platform provisioning workflows or an appropriate management source. If a namespace must be created via an Application, both the creation mechanism and permissions for the corresponding cluster-scoped resource must be evaluated.

### Manifest namespaces must also be checked

`destination.namespace` is not a command to rewrite every namespace explicitly declared in manifests. Do not look at one Application field and ignore the rendered YAML.

The current controller checks the group/kind and namespace of resources when evaluating sync permissions. Manifests targeting a different namespace must be evaluated against the corresponding destination policy. [Sync permission validation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/controller/sync.go).

### When the environment uses project-scoped clusters

Determining the effective scope may require reading cluster configurations attached to the project as well. The current documentation describes destinations implicitly added when evaluating project-scoped clusters; the `namespaces` field on the cluster configuration is also relevant.

Therefore, in environments using that feature, do not conclude the full scope from a single snapshot of `spec.destinations`. Verify the behavior for the exact version and all related configuration sources. [Project scoped Repositories and Clusters](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#project-scoped-repositories-and-clusters).

## 6. Restricting resource types and platform responsibility

An application might only need Deployment, Service, and ConfigMap. It does not necessarily need to modify CRDs, ClusterRoles, or Namespaces itself.

Distinguish two groups:

| Resource group | Examples | Review question |
|---|---|---|
| Namespaced | Deployment, Service, ConfigMap, Secret | Is the team responsible for managing this object type? |
| Cluster-scoped | CRD, ClusterRole, Namespace | Which source decides cluster-wide configuration? |

Namespace is a cluster-scoped resource even though it contains many namespaced resources. Do not classify Namespace as namespaced merely because its name is the deployment target's name.

Kubernetes uses namespaces to scope resources that support namespacing; some object types do not sit within that scope. [Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/).

### Choose a sufficient allow-list

For example, an application project can permit only the needed types and disallow cluster-scoped resources. If a new Helm chart generates an additional ServiceAccount or Job, review why that type is needed and update the policy with an appropriate scope.

Do not change it to `group: "*", kind: "*"` immediately upon hitting the first error. A resource type error sometimes indicates that a chart is pulling in unintended platform responsibilities.

Field names and declaration examples are in the [Project Specification Reference](https://argo-cd.readthedocs.io/en/stable/operator-manual/project-specification/). When combining allow/deny rules or using newer fields, verify the exact schema and rules of the actual version.

### Allowing a kind does not replace field policies

Allowing Deployment does not restrict every container, volume, or service account property that a Deployment can use. Requirements around Pod content, networking, or runtime permissions require appropriate Kubernetes policies.

A project is an Argo CD-level restriction layer. It does not replace admission policies, quotas, NetworkPolicies, or the platform's workload isolation model.

## 7. User permissions and controller permissions are two layers

Suppose an engineer is permitted to sync an app in the Catalog project. For the operation to succeed, distinguish:

| Layer | Question |
|---|---|
| Argo CD RBAC | Is the user/automation identity allowed to request this operation? |
| AppProject policy | Are the Application and resources within the scope permitted by the project? |
| Kubernetes authorization | Does the identity executing the API call have permissions on the target resource? |
| Kubernetes admission and API | Is the resource content accepted? |

Having permission to click Sync does not guarantee the API will allow creating a Deployment. Having broad cluster credentials does not automatically grant a user permission to modify a project through Argo CD either.

### Example of a view-and-sync-only role

Snippet added to a project that already has source/destination/resource policies:

```yaml
spec:
  roles:
    - name: deployer
      description: View and sync Catalog staging applications
      policies:
        - p, proj:catalog-staging:deployer, applications, get, catalog-staging/*, allow
        - p, proj:catalog-staging:deployer, applications, sync, catalog-staging/*, allow
      groups:
        - org:catalog-engineers
```

This is an example of operation scope; it does not configure SSO or create groups by itself. The `groups` values must match actual claims and identity configuration.

Read the total effective permissions, including the default policy and other role/global policies. A narrow project role does not automatically narrow broad permissions that a user already holds from elsewhere. [RBAC Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/).

### Who can modify the boundary itself?

Someone allowed to sync an Application should not necessarily be allowed to modify the AppProject. If a team can open destinations to production or add any resource kind without review, the newly designed boundaries can be altered right at the source.

Identify the owner of the AppProject source, the review process for permission changes, and direct Kubernetes access to the control plane. Do not review only UI button permissions.

## 8. The default project and control plane scope

`default` is convenient for initial experimentation, but its initial configuration is broad. When organizing multiple teams, inventory the applications using it and migrate them to appropriately scoped projects; do not narrow it en masse without knowing the impact.

Helpful inventory questions:

```text
Which Applications are in default, including those without spec.project declared?
Which sources do they pull from and which clusters/namespaces do they target?
What resource types are actually rendered?
Which accounts or automations are operating on them?
```

### Targeting the Argo CD namespace carries high privilege

The control plane namespace contains objects that can affect the configuration and permissions of the delivery system. The declarative setup documentation notes that projects able to deploy into the Argo CD namespace have administrative-level privileges; sources and access permissions must be controlled accordingly. [Declarative Setup — Projects](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#projects).

Therefore, a regular application project should not be opened to `argocd` just to bypass a configuration error or let a chart install something whose responsibility has not yet been classified.

If the platform manages Argo CD with GitOps, dedicate an administrative source/project with clear ownership. Do not mix that self-management path into product release projects just because they share an instance.

## 9. The Application's namespace is not the destination namespace

In the common pattern shown in the examples, the Application CR and AppProject reside in the `argocd` control plane namespace; workloads target application namespaces.

Argo CD also has a feature for Applications in other namespaces. When using this feature, both the namespace scope enabled system-wide and the project's `sourceNamespaces` must be checked.

```yaml
spec:
  sourceNamespaces:
    - catalog-apps
```

The snippet above specifies where Application CRs may be placed under that feature's configuration. It does not let workloads deploy into `catalog-apps`, nor is it an alias for `sourceRepos`.

The documentation also describes compatibility handling for Applications in the control plane namespace; do not rely on `sourceNamespaces` as the sole boundary for self-service from the management namespace itself. [Applications in any namespace](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-any-namespace/).

### Read the three axes independently

```text
sourceRepos        → source of application content
sourceNamespaces   → where Application CRs reside under the corresponding feature
destinations       → where workloads are permitted to deploy
```

Having the word "source" in the name does not mean the two fields control the same asset.

## 10. Lab: a small project for a ConfigMap

The lab uses a pre-provisioned target namespace `appproject-lab`. Do not modify production projects or the `default` policy to practice.

Assumptions:

- Argo CD runs in the `argocd` namespace on the same cluster as the lab namespace.
- The lab repository is readable by Argo CD.
- The practitioner has permissions to create the lab project/Application through an appropriate workflow.
- No global project or project-scoped cluster adds unexpected scope to the lab project.
- The Application does not enable automated sync; denial checks are performed in a controlled manner.

### 10.1. Declare a narrowly scoped project

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: appproject-lab
  namespace: argocd
spec:
  description: Practice restricting an Application to one source and one namespace
  sourceRepos:
    - https://git.example.com/training/argo-labs.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: appproject-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Replace the repository with a real address. This configuration serves only the ConfigMap lab; the target namespace is pre-provisioned so no Namespace needs to be created by the Application.

Place the AppProject into the appropriate management source and apply it following the lab workflow. Read it back:

```bash
argocd proj get appproject-lab
kubectl get appproject appproject-lab -n argocd -o yaml
```

The CLI provides a command to inspect project details. [argocd proj get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_proj_get/).

Verify the repo URL, server, namespace, and resource type list against the reviewed source. Simply seeing the project name in the UI is not enough to confirm the policy.

### 10.2. Declare a valid source

In the `labs/appproject-basics` path of the lab repository:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: appproject-demo
  namespace: appproject-lab
data:
  message: deployed-with-project-boundaries
```

Commit/push the source. Declare the Application:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: appproject-demo
  namespace: argocd
spec:
  project: appproject-lab
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/appproject-basics
  destination:
    server: https://kubernetes.default.svc
    namespace: appproject-lab
```

Replace the URL consistently with the project. Create the Application through the authorized workflow, read desired/diff, then sync:

```bash
argocd app get appproject-demo --refresh
argocd app diff appproject-demo
argocd app sync appproject-demo
kubectl get configmap appproject-demo -n appproject-lab -o yaml
```

Record the operation result and the existence of the ConfigMap. Having the actual resource in the right namespace is different evidence from simply having the Application CR created successfully.

### 10.3. Test a source outside the policy

On the lab Application, prepare a reviewed change: change `repoURL` to another lab URL not listed in `sourceRepos`. Change only one factor, keeping the project and other fields intact for easy analysis.

Do not add the source to the project immediately upon seeing the error. Refresh and read the Application/conditions:

```bash
argocd app get appproject-demo --refresh
kubectl get application appproject-demo -n argocd -o yaml
```

The expectation to verify is that Argo CD does not allow the Application to use a source outside the project scope. Save the actual message; distinguish it from a repository connectivity or authentication error.

After recording it, restore the valid `repoURL` in the proper Application source. Confirm the policy error is cleared before moving to the next scenario.

### 10.4. Test a destination namespace outside the policy

Change only `spec.destination.namespace` of the lab Application to another lab namespace not permitted by the project. Do not use a production or control plane namespace as a test target.

Refresh, read the condition/message, then restore the valid configuration. Do not attempt to sync to create resources outside the permitted scope in this exercise.

The source ConfigMap still declares the original namespace. This detail reminds us that both the Application destination and the namespace inside manifests must be reviewed. If you want to practice checking the manifest namespace separately, create an independent lab scenario, change only that field, and keep other factors fixed.

### 10.5. Test a resource type outside the allow-list

Restore the Application to the valid source/destination. In the lab source, add a structurally valid test Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: appproject-denied-demo
  namespace: appproject-lab
spec:
  selector:
    app: appproject-demo
  ports:
    - port: 80
      targetPort: 8080
```

The lab project only permits ConfigMap. Review the rendered manifests and request a sync within the lab scope to observe the resource type check. Record the resource result/message and verify that the test Service was not created by this blocked operation.

This is not a networking test; the selector does not need a backing workload. The goal is to distinguish a schema-valid Service from a Service permitted by the project.

Remove the test Service from the source, commit/push, and restore the exercise state to the original ConfigMap. Do not open a wildcard to turn a denial scenario into a success.

### 10.6. Lab result record

| Scenario | Evidence to record |
|---|---|
| Permitted repo, destination, and ConfigMap | Live project, Application, operation, and actual ConfigMap |
| Repo outside policy | Condition/message clearly indicating the corresponding source issue |
| Destination outside policy | Condition/message and no unintended deployment operation |
| Service outside allow-list | Resource result and API confirmation that the Service was not created |
| Restore valid configuration | Restored source, reconciled Application, and ConfigMap with expected content |

If the result differs from expectations, keep the logs/messages and check the version, effective policy, global project, project-scoped clusters, or whatever source is overwriting the configuration. Do not repeat the operation with broader credentials just to bypass the root cause.

Upon completing the lab, clean up only the lab objects created by the exercise following the appropriate lifecycle workflow. A pre-provisioned namespace does not automatically become an asset you are allowed to delete alongside a ConfigMap.

## 11. Organizing projects by team, environment, and platform

There is no single project layout for every organization. The following questions can guide boundary selection:

| Design question | Consequences to consider |
|---|---|
| Do two teams have different trusted sources? | Separate source policies and review owners |
| Do staging and production have different operators? | Separate projects/roles or corresponding policy scopes |
| Does one team manage both cluster resources and apps? | Clarify the platform path and the product path |
| Do multiple apps share the same permission scope? | Use a shared project to avoid pointless policy duplication |
| Is one app a significant exception? | Define a dedicated policy or an intentional exception workflow |

Example of one way to split:

```text
platform-core       → CRDs/operators and platform-managed infrastructure
catalog-staging     → Catalog applications in staging
catalog-production  → Catalog applications in production
billing-staging     → Billing applications in staging
billing-production  → Billing applications in production
```

Names are just conventions. Actual restriction lies in source, destination, resource policies, and true effective permissions.

### Different projects can still contend for the same resource

If two projects both permit the same destination and two Applications render the same object identity, being in different projects does not automatically partition ownership of that object.

A single management source must be established for shared resources and their consumers. AppProject helps organize scope, while resource tracking, ownership design, and conflict checks address those related problems.

### Use a simple responsibility profile

For each project, record at minimum the responsible team, policy management source, source/destination scope, required resource types, and the process for changing scope.

This profile helps newcomers understand why the project is restricted that way. It also helps distinguish a configuration error from a new permission expansion request that needs review.

## 12. Changing a project changes effective permissions

An edit to `destinations` or an allow-list can affect many Applications at once. Before narrowing, inventory the apps relying on the scope about to be removed. Before expanding, identify the exact need and which sources will receive the new permissions.

A reviewable sequence:

1. State which Application or group of apps needs a behavior change.
2. Inspect the live project and the actual policy source.
3. Inventory the relevant sources, destinations, and rendered resources.
4. Make a small change, noting its impact on existing apps as well.
5. Test in an appropriate lab/staging scope and read the actual messages.
6. Apply via the source, then re-verify effective policies and operation results.

### Changing spec.project is not migrating workloads

Moving an Application from project A to B changes the policy applied to that Application. It does not automatically move a Deployment to a new namespace or copy data to another cluster.

The new project must allow the required sources, destinations, and resource types. When roles, project-scoped repositories/clusters, or automation are involved, check them against the new project. If you also want to change where workloads deploy, plan the resource/data migration separately.

### Narrowing does not automatically undo what has already been deployed

A new policy may cause subsequent reconciliation/operations to be rejected or handled differently. Do not treat removing a destination from a project as a plan to clean up all resources deployed there.

Revoking permissions and reclaiming assets are two decisions that must be coordinated but verified separately. Inspect the live state and remaining management capability before concluding a lifecycle change is complete.

## 13. Investigate errors at the right layer

| Observation | First investigation question |
|---|---|
| App references a non-existent project | Is `spec.project` spelled right, on the right instance, and has the project been created? |
| Repo not permitted | Does the source URL match the effective policy? |
| Repo permitted but fetch fails | Are credentials, certificates, URL, and revision valid? |
| Destination not permitted | Are cluster/namespace within scope, and are project-scoped/global configs involved? |
| Resource kind blocked | What additional kinds do rendered manifests produce, and who owns them? |
| Sync denied for user | Check Argo CD RBAC and total effective permissions |
| Controller receives Forbidden from API | Check the Kubernetes identity and permissions executing the operation |
| Target namespace does not exist | Has the namespace provisioning process or creation mechanism been prepared? |
| Project edited then reverted | Which GitOps/Helm/operator source owns the policy? |
| App in another namespace not processed | Check the Applications-in-any-namespace feature and `sourceNamespaces` |

Start from the specific message on the Application/operation. Do not turn every error into "project lacks permissions" and open up all sources, destinations, and resource kinds.

When reading configurations, use targeted commands:

```bash
argocd proj get catalog-staging
argocd app get catalog-api-staging --refresh --show-operation
kubectl get appproject catalog-staging -n argocd -o yaml
kubectl get application catalog-api-staging -n argocd -o yaml
```

Compare against the same instance, the right control plane cluster, and the same point in time. An unapplied Git file does not necessarily reflect the policy the controller is currently using.

## 14. Expected outcomes

You should be able to explain which project an Application belongs to, which sources/destinations/resource types that project allows, and who can request related operations through Argo CD.

A clear AppProject connects organizational agreements with observable boundaries in the system. When managed declaratively from a source, with clear ownership and verified through both allowed and denied cases, it enables multiple teams to share Argo CD while keeping deployment scopes understandable and reviewable.