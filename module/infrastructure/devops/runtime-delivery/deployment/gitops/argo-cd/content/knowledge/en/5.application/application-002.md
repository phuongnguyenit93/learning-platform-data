# Declaring Project and Application Permission Boundaries

The `spec.project` field binds an Application to an AppProject. This is a critical part of the delivery boundary: which sources an application can pull configuration from, which clusters/namespaces it can deploy to, which resource types it can use, and which identities can operate on it through Argo CD.

AppProjects must be designed alongside Git permissions, Argo CD RBAC, and Kubernetes RBAC. Placing an application into an appropriately named project is only the organizational step; the active fields and policies determine the actual effective scope.

This lesson belongs to the **Application** chapter. After this lesson, you will be able to:

- Declare an Application referencing the right AppProject.
- Restrict repositories, destinations, and resource kinds.
- Create project roles for viewing or syncing within a specific scope.
- Distinguish project policies from connection credentials and Kubernetes permissions.
- Check the paths through which governance configuration can be modified.
- Evaluate changing projects or expanding permissions in a reviewable way.

## 1. How Do Application and AppProject Relate?

Application:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-api-dev
  namespace: argocd
spec:
  project: orders-dev
  source:
    repoURL: https://git.example.com/teams/orders-runtime.git
    targetRevision: main
    path: apps/orders-api/overlays/dev
  destination:
    server: https://kubernetes.default.svc
    namespace: orders-dev
~~~

Addresses in this lesson are illustrative and must be replaced with real data. The example places the Application in the standard management namespace `argocd` and the workload in `orders-dev`.

`spec.project: orders-dev` references the AppProject with that name. A project is not created just because an Application writes its name. It must exist and be configured appropriately before the application can be processed as intended.

### Three Easily Confused Names

| Value | Meaning |
|---|---|
| `metadata.namespace: argocd` | Where the Application object is stored in the example |
| `spec.project: orders-dev` | The project to which the Application belongs |
| `spec.destination.namespace: orders-dev` | The target workload namespace |

A project and a namespace can share the same name by convention, but they are neither the same object nor the same permission layer.

## 2. Permission Boundaries Have Multiple Layers

~~~mermaid
flowchart TD
    Git["Git permissions: who edits the source"]
    Identity["Human or automation identity"]
    ArgoRBAC["Argo CD RBAC: who can operate"]
    Project["AppProject: sources, destinations, resource types"]
    Credentials["Credentials and connection path"]
    Kube["Kubernetes RBAC and admission"]
    Result["Resource accepted"]
    Git --> Project
    Identity --> ArgoRBAC
    ArgoRBAC --> Project
    Project --> Credentials
    Credentials --> Kube
    Kube --> Result
~~~

The diagram represents an evaluation model, not the exact step-by-step check order of every API call.

| Layer | Question |
|---|---|
| Git | Who can introduce changes into the source that Argo CD trusts? |
| Argo CD RBAC | Is the caller allowed to view, sync, modify, or delete the Application? |
| AppProject | Are the source, destination, and resource types permitted? |
| Connection | Can the system read the source and reach the cluster? |
| Kubernetes | Does the executing identity have permissions, and does the request pass admission? |

A project permitting a cluster does not automatically create cluster credentials. Someone with sync permission does not automatically have direct kubectl access. A controller having broad cluster permissions does not mean every application should get an overly permissive project.

Effective permissions must be evaluated across all relevant layers.

## 3. Designing Projects Around Work Scope

Projects can be organized by team, by environment, or by a specific deployment domain.

| Organizational approach | When helpful | Considerations |
|---|---|---|
| By team | Multiple applications share owners and scope | Dev/prod may require different permission gates |
| By team and environment | Need to separate production permissions and destinations | Increases project count and repeated configuration |
| By shared platform | Managing ingress, operators, or cluster resources | Elevated privileges need a dedicated governance owner |
| By application domain | Multiple components released within one scope | Avoid bundling permissions not actually needed together |

The lesson example chooses `orders-dev` to restrict Orders applications in the dev environment. A production project can use separate repositories/destinations/roles if organizational design requires it.

Avoid lumping every application into one broad project merely because they all run on the same cluster.

### Inspecting the `default` Project

Argo CD ships with a `default` project. Its initial configuration is typically very broad to help get started, but a running instance may have been modified by administrators.

Using dedicated projects with explicit sources and destinations makes intent easier to audit. Before modifying `default`, inventory the Applications currently depending on it to avoid unintended bulk changes across applications outside your scope.

## 4. Declaring a Narrowly Scoped AppProject

Example for application workloads that do not manage cluster-scoped resources:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: orders-dev
  namespace: argocd
spec:
  description: Deliver Orders applications in the dev environment
  sourceRepos:
    - https://git.example.com/teams/orders-runtime.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: orders-dev
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: apps
      kind: Deployment
    - group: ""
      kind: Service
    - group: ""
      kind: ConfigMap
~~~

This example assumes the namespace has been pre-provisioned by the platform team. Expected output resources are Deployment, Service, and ConfigMap. Helm/Kustomize may generate other kinds, so check rendered output before applying the project.

Fields restricting sources, destinations, and resource kinds are described in the AppProject reference. Use the API group only; do not include the version in the `group` field. [Project Specification Reference](https://argo-cd.readthedocs.io/en/stable/operator-manual/project-specification/)

### Core API Group

Service and ConfigMap belong to the core API group, so use:

~~~yaml
group: ""
~~~

Deployment belongs to the `apps` group. Do not write `group: apps/v1` in resource kind rules.

### Kind Restrictions Do Not Replace Content Checks

Allowing Deployment does not guarantee that the Pod template meets all security policies. Allowing ConfigMap does not mean the contents of every ConfigMap are appropriate.

Detailed requirements on images, container privileges, ServiceAccounts, host access, or contents must be enforced using appropriate Kubernetes policies and mechanisms.

## 5. `sourceRepos`: Which Sources Are Trusted?

In the example, only one repository is permitted. This is an allowlist of configuration sources, not credentials.

Evaluate:

- Does the URL used by the Application match an allowed source?
- Does it use the same HTTPS/SSH scheme and required suffix?
- Does the repository have write access and review controls?
- Are there external dependencies that the rendering tool will fetch?
- For multi-source Applications, is each source within scope?

### A Repository Does Not Equal Isolated Directory Permissions

`sourceRepos` restricts repositories. It does not substitute for per-path authorization within the same repository.

If one repo contains dev, prod, and governance configuration, evaluate who can edit an Application's source/path/revision, who can write to each part of Git, and what the project can deploy. Simply renaming a directory does not create permission isolation.

### Dependencies Must Also Be Understood

A Kustomize base or Helm dependency can reference another source. A project allowing the entry repository does not by itself account for the full dependency chain and rendered content.

Teams should pin and review dependencies according to their model. Especially when tools or plugins are used at render time, trusted sources have broader impact than a single YAML file.

### Do Not Default to Wildcards to Fix Errors

If an Application is rejected due to a different source URL, first verify the exact URL and needed scope. Opening up all repositories can undermine the boundary the project was created to maintain.

When using allow/deny rules, verify the actual matching behavior. Do not guess wildcard behavior based on another tool's globbing rules.

## 6. `destinations`: Where Can Deployments Go?

A destination in the example consists of:

~~~yaml
server: https://kubernetes.default.svc
namespace: orders-dev
~~~

It permits the scope of the same cluster where Argo CD runs using the corresponding in-cluster address and the selected namespace.

For external clusters, use the destination identifier registered and recognized by the instance. Do not arbitrarily copy a URL from your laptop's kubeconfig if Argo CD lacks the corresponding connectivity path.

### Workload Namespace vs. Application Namespace

Destination namespace restricts where workloads are deployed. It is not the list of namespaces allowed to hold Applications.

If an organization enables Applications in any namespace, AppProject's `sourceNamespaces` along with system-wide configuration determine which namespaces may use the project. This feature must be explicitly enabled; changing `metadata.namespace` on an Application alone is not enough. [Applications in any namespace](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-any-namespace/)

### Resources with Explicitly Declared Namespaces

Workload manifests may contain `metadata.namespace`. Verify that it aligns with the intended deployment scope.

Do not assume destination namespace will automatically override every namespace explicitly rendered by Helm/Kustomize. Review the entire rendered output and verify all namespaces are within the allowed scope.

### Avoid Unintended Administrative Destinations

The Argo CD namespace holds configurations capable of controlling the delivery system itself. The declarative setup documentation treats projects able to deploy into the Argo CD namespace as highly privileged administrative scope, requiring corresponding restrictions on users and source write access. [Declarative Setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/)

Therefore, a project for Orders workloads should not casually add `argocd` as a destination just to deploy some ConfigMap. Keep administration of the delivery platform separate from application release permissions.

## 7. Restricting Resource Kinds

### Namespaced Resources

Kinds like Deployment, Service, and ConfigMap are namespaced. Allowlists and denylists can be designed using AppProject capabilities.

When using a whitelist, if chart output also includes Secret, Job, Ingress, or ServiceAccount, evaluate and intentionally permit them if genuinely needed.

Do not add resource kinds just because a sync was rejected without understanding what that resource is generated to do.

### Cluster-Scoped Resources

Namespace, ClusterRole, CRD, and many other resources are cluster-scoped. In the example, an empty cluster whitelist indicates the project is not meant to manage them.

An application needing a CRD typically coordinates with a platform process to install the appropriate schema. Needing to use a custom resource does not implicitly grant every app team permission to upgrade CRDs.

### Permissions Affect Resource Tree Visibility

In versions exhibiting the behavior described in current documentation, `namespaceResourceWhitelist` also filters child resource GroupKinds displayed in the Application tree. If only Deployment and Service are allowed, ReplicaSets/Pods may not appear even though Kubernetes created them.

When visibility of child resources is needed, evaluate the added kinds alongside their permission implications; verify against the exact running version's behavior. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/)

Not seeing Pods in the tree is not sufficient to conclude the cluster has no Pods. Use appropriate Kubernetes read permissions to verify.

### Projects Do Not Replace Namespace Isolation

AppProject does not configure quotas, NetworkPolicies, Pod Security, or runtime boundaries. Treat it as one delivery control layer in a defense-in-depth design.

## 8. Project Roles: Who Can Operate on Applications?

Source–destination–resource-kind restricts **what an application can deploy**. Roles restrict **what identities can do through Argo CD**.

Roles can be added under `spec.roles`:

~~~yaml
roles:
  - name: reader
    description: View Orders dev applications
    groups:
      - org:orders-developers
    policies:
      - p, proj:orders-dev:reader, applications, get, orders-dev/*, allow

  - name: releaser
    description: View and sync orders-api-dev
    groups:
      - org:orders-dev-releasers
    policies:
      - p, proj:orders-dev:releaser, applications, get, orders-dev/orders-api-dev, allow
      - p, proj:orders-dev:releaser, applications, sync, orders-dev/orders-api-dev, allow
~~~

This is an illustrative snippet added to the sample project. Group names are illustrative and must match real identity claims.

Project role policies use the subject format `proj:<project-name>:<role-name>`. When Applications live in the standard management namespace, the application object takes the form `<project>/<application>`. Other Application namespace models require the corresponding format. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/)

### Meaning of the Example

| Identity | Permissions declared in the example |
|---|---|
| Developers group | View Applications in project `orders-dev` |
| Releasers group | View and sync only `orders-api-dev` |
| Project administrators | Manage the project according to assigned administrative RBAC, not implicitly granted by the snippet above |

The policies above do not grant permission to change source/destination, delete Applications, administer clusters, or exec into workloads. Final effective permissions may still be broader if the user receives other roles elsewhere.

### Sync Is an Impactful Permission

Someone with sync permission can trigger execution of whatever configuration the Application points to. Therefore, they must know which source and revision are approved.

Git merge permissions also matter: if auto-sync is enabled, a change merged into the source can lead to a deployment without anyone calling the sync API.

### Do Not Create Tokens If the Workflow Does Not Need One

Project roles can issue tokens for automation under supported models. If CI only opens pull requests and auto-sync runs after merge, CI does not necessarily need an Argo CD token.

If a token is required, assign appropriate scope and expiration, and document its owner and revocation process. Never store token values inside project YAML or commit them alongside policies.

## 9. Verifying Effective RBAC

RBAC can come from system-wide configuration, project roles, group mappings, and the default policy. A narrow allow rule does not remove broad permissions an identity already receives elsewhere.

Argo CD notes that `policy.default` sets the baseline permissions every authenticated user receives; default permissions must fit the instance's requirements. [RBAC Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/)

### Confirm the Right Identity

~~~powershell
argocd account get-user-info
~~~

Compare the received groups against those declared. A plausible-looking group string in YAML has no effect if the identity provider does not emit the matching claim.

### Check Expected Permissions

Example using the releaser identity:

~~~powershell
argocd account can-i get applications orders-dev/orders-api-dev
argocd account can-i sync applications orders-dev/orders-api-dev
argocd account can-i delete applications orders-dev/orders-api-dev
argocd account can-i sync applications orders-prod/orders-api-prod
~~~

Under the sample role design with no extra permissions, the first two are permitted; the latter two are denied.

Do not use an admin account to verify boundaries for regular users. Admin results show admin privileges, not proof that the policy restricts the developers group.

### Observe Governance Data

~~~powershell
argocd proj get orders-dev
argocd app get orders-api-dev
~~~

Read the actual source, destination, policy, and error conditions. These commands require corresponding permissions; an identity not being able to view project configuration may itself be part of the governance model.

## 10. Project Allows It, Yet Kubernetes Still Rejects It

Example:

1. The project permits Deployments in namespace `orders-dev`.
2. The caller has permission to sync the Application.
3. Argo CD attempts to apply the Deployment.
4. Kubernetes returns Forbidden because the controller's credential lacks the needed permission.

This is not evidence that AppProject is being ignored. Project and Kubernetes RBAC are answering two different questions.

Similarly, a source permitted by the project can still hit TLS errors or missing Git credentials. A valid destination can still be unreachable over the network.

### Error Triage Table

| Message or stage | Layer to check first |
|---|---|
| Insufficient permission to call sync | Argo CD RBAC of the user or token |
| Project does not exist | AppProject definition and reference |
| Source repository not permitted | `sourceRepos` and effective source |
| Destination not permitted | Cluster/namespace and `destinations` rules |
| Resource kind not permitted | Whitelist/blacklist and rendered output |
| Repository authentication failed | Credentials and source connectivity |
| Kubernetes Forbidden on apply | Controller credentials and cluster RBAC |
| Admission rejects resource | Cluster content policies |
| Edited project and values reverted | Git/ApplicationSet source or project management mechanism |

Do not open a project to all sources and destinations to work around an expired credential. Fixing the right layer preserves the designed boundaries.

## 11. Protecting Permission to Modify Projects and Governance Sources

Anyone allowed to edit an AppProject can affect:

- Which application repositories are trusted.
- Which namespaces/clusters can be deployed to.
- Which resource kinds can be created.
- Roles and policies inside the project.
- Which identities receive those permissions.

Therefore, project administration is an administrative privilege that must be explicitly assigned. It should not be an accidental byproduct when a team only needs to update container images.

### Two Change Paths Must Be Reviewed Together

| Path | What to control |
|---|---|
| Via Argo CD UI/CLI/API | RBAC create/update/delete on the corresponding objects |
| Via Kubernetes API or governance Git | Kubernetes RBAC, Git write access, and applying controller |

Someone lacking Argo CD permission to update a project but holding Kubernetes permission to edit AppProjects still has another change path. Likewise, being able to merge to the governance repository trusted by the controller can alter policies.

### ApplicationSet Must Control Its Generator Sources

If an Application's project is templated from ApplicationSet data, anyone who can edit the generator source data can influence which project is selected.

The ApplicationSet security documentation emphasizes controlling permissions to edit both the ApplicationSet resource and generator data sources, especially when the `project` field is templated. [ApplicationSet Security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/)

An auditable design is to keep `project` fixed in the template when teams are only meant to self-serve application values within that scope.

## 12. Changing an Application's Project

Moving from `orders-dev` to another project changes the governance boundary, not just a label.

Before moving, evaluate:

- Does the new project allow the current source?
- Are the destination and resource kinds still valid?
- Who is affected by the old and new roles?
- Do project-scoped credentials change access availability?
- Do sync windows or policies apply differently?
- Is the Application managed by an ApplicationSet or parent Application?
- Is there an operation or incident currently in progress?

Changing project does not automatically move workloads to another namespace or cluster. Destination fields must still be read separately.

For a lasting change, update the authoritative source defining the Application. A live edit may be reverted by an upstream management mechanism.

### Expanding Permissions for a Specific Change

Suppose a new chart version adds a Job. Instead of opening up all namespaced resources:

1. Inspect the rendered Job and its purpose.
2. Check its image, permissions, ServiceAccount, and lifecycle.
3. Confirm the project genuinely needs to permit Jobs.
4. Add the exact rule through review.
5. Check affected identities and applications.
6. Deploy and monitor the result.

Adding one rule can affect multiple Applications in the same project. Review scope must match that impact.

## 13. Designing Boundary Tests

Do not test only allowed cases. Write down cases that must be rejected beforehand and observe them in a practice environment.

| Case | Expectation under the sample project |
|---|---|
| Valid source, Deployment into `orders-dev` | Valid if other layers are satisfied |
| Repository outside allowlist | Rejected by the project |
| Workload into `orders-prod` namespace | Rejected by destination rules |
| Creating a ClusterRole | Not allowed by the sample project |
| Chart generates a Secret without a matching rule | Must be caught at resource kind check |
| Reader requests sync | Not granted by the sample role |
| Releaser syncs `orders-api-dev` | Granted by the sample role if no other blocking condition exists |
| Releaser edits AppProject | Not granted by the sample role snippet |

Exercise results must reflect actual effective permissions. If an identity still inherits a system-wide role, record it and adjust the design before concluding the boundary meets requirements.

### Schema Validation Alone Is Not Enough

A schema-valid AppProject manifest does not prove policies match intent. Similarly, a Kubernetes dry-run does not replace testing Argo CD API permissions and Application source/destination rules.

Use representative identities, actual rendered output, and appropriate positive/negative test cases. There is no need to deploy privileged resources onto a real cluster just to prove a rule rejects them.

## 14. Practice: Declaring and Handing Over a Project

Perform this in a dedicated dev project or assigned environment.

1. List the expected Applications and user groups.
2. Choose repositories, destinations, and resource kinds based on actual needs.
3. Declare the AppProject using the agreed management source.
4. Declare `spec.project` on the Application appropriately.
5. Render the source to verify resource kinds and namespaces.
6. Add read/sync roles with real identity groups matching the assigned scope.
7. Use representative accounts to verify both permitted and denied actions.
8. Verify source credentials and Kubernetes permissions separately.
9. Record failure cases under the proper layer.
10. Hand over ownership and the process for expanding permissions.

Handover information template:

~~~text
Project:
Project admin person/team:
Project definition source:

Trusted repositories:
Destinations:
Allowed resource kinds:
Application namespaces if extended feature is used:

Read-only groups:
Sync-enabled groups:
Related automation/tokens if any:

Kubernetes credentials and scope:
Relevant Git permissions:
Permitted/denied checks performed:
Conditions for expanding or revoking permissions:
~~~

Do not include secrets or tokens in the template. Results should explain both sides: within what scope an Application is allowed to deploy, and which identities are authorized to request those actions.
