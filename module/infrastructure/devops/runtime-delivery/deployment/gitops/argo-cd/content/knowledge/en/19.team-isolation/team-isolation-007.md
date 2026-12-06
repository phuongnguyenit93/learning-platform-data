# Preventing Privilege Escalation via Privileged Manifests or Governance Destinations

## Objectives and Opening Scenario

In a shared Argo CD system, an application team might only be allowed to deploy Deployments and Services into their own namespace. However, Deployment is a highly flexible resource type: Pods created from it can request special privileges, select a highly privileged service account, or use data already present in the namespace.

Another risk emerges when an Application is permitted to deploy into a governance namespace. If an application team can modify RBAC ConfigMaps, cluster connection Secrets, or Argo CD's own Deployments, they can affect the very system enforcing their permissions.

Therefore, “only allow namespace A” and “only allow Deployment” are conditions to verify within a multi-layered design. Neither condition alone analyzes the full security implications of a manifest.

This lesson is within the scope of DEVOPS_ARGO_CD: Git as the source of desired state, with Argo CD reconciling and delivering Kubernetes applications. The goal is preventing a syntactically valid change from turning application deployment permissions into platform administrative control.

After this lesson, learners can:

- Identify governance destinations and manifests capable of escalating permissions.
- Design AppProjects with explicit allowed sources, destinations, and resource kinds.
- Distinguish sync submission permissions, Kubernetes permissions used to sync, and Pod runtime identities.
- Use Pod Security Admission alongside supplementary policies to govern workload content.
- Verify blocked cases without running an exploiting workload.
- Evaluate the limits of namespaces, projects, and credentials in a shared Argo CD instance.

Configuration snippets and test cases below are for a lab environment. Results are described as **expectations to verify**, not reports already executed on a specific cluster.

## 1. Where does privilege escalation happen in GitOps?

### 1.1. Manifests are executed using an existing mechanism's permissions

When someone edits a manifest in Git, the controller fetches that content and sends requests to Kubernetes using a configured identity. The commit author and the identity sending Kubernetes requests are typically different.

~~~mermaid
flowchart LR
    A[Git editor] --> B[Approved manifest]
    B --> C[Application]
    C --> D[AppProject check]
    D --> E[Sync credential or identity]
    E --> F[Kubernetes RBAC and admission]
    F --> G[Deployment or Job]
    G --> H[Pod and runtime service account]
~~~

At each step, ask a different question:

| Layer | Question |
|---|---|
| Git | Who can land content into the tracked revision? |
| Argo CD API | Who can edit Applications or trigger sync? |
| AppProject | Are source, cluster, namespace, and resource kind within scope? |
| Sync identity | What does Kubernetes allow the controller or used account to do? |
| Admission | Does resource content satisfy policies? |
| Pod runtime | Which identities, data, and OS capabilities can the Pod use? |

Low user privileges in the UI do not narrow controller permissions. Conversely, broad controller permissions do not mean every manifest is allowed through AppProject and admission. Verify the entire chain instead of picking one layer to infer all others.

### 1.2. Distinguish three types of service accounts

Three easily confused identities:

1. The ServiceAccount of Argo CD components in the control cluster.
2. The credential or ServiceAccount used to send deployment operations to the target cluster.
3. `serviceAccountName` of Pods running the application.

Restricting the sync identity narrows the controller's API operations within that scope. It does not restrict which ServiceAccount a Pod may select. Disabling auto-mounting tokens on Pods also does not revoke the controller's Kubernetes permissions.

In documentation and test evidence, specify clearly which identity is being discussed. “The service account is restricted” is too vague to evaluate safety.

## 2. Identifying governance destinations

### 2.1. The Argo CD installation namespace is an especially sensitive target

Argo CD documentation warns that a project permitted to deploy into the Argo CD installation namespace carries administrative capabilities over Argo CD. Repositories and people able to alter content for such a project must be controlled accordingly. [Warning about projects and the Argo CD namespace](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#projects).

Impact can come from altering configuration, credentials, workloads, or control resources permitted in a specific setup. Do not conclude “only ConfigMaps are allowed so it is harmless”: a ConfigMap in a governance namespace can hold policies affecting the entire system.

Do not use a business project with:

~~~yaml
destinations:
  - server: "*"
    namespace: "*"
~~~

and expect user Argo CD RBAC to compensate for that entire broad scope. When users have a path to change a controller-accepted source, the risk also lies in the deployment rights granted to the Application.

### 2.2. Governance destinations are not named `argocd` alone

Other targets must also be classified by actual resources inside:

- Namespaces of cluster-management controllers.
- Namespaces hosting secret, certificate, or policy management tools.
- Namespaces containing privileged ServiceAccounts or Secrets.
- System namespaces like `kube-system`.
- Management clusters, production clusters, or clusters with different trust levels.
- Namespaces shared by multiple teams where identities and data cannot be separated.

A namespace name provides no guarantee. A namespace named `team-a-dev` containing a cluster-admin ServiceAccount is still a high-risk destination for anyone allowed to create workloads there.

A destination inventory should include owner, environment, sensitive data, used ServiceAccounts, and who can modify policies. Use this inventory as input for AppProjects and Git reviews.

### 2.3. Application CR namespace differs from workload namespace

An Application's `metadata.namespace` is where the control CR lives. `spec.destination.namespace` is the target namespace for workloads. The two values do not serve the same role.

When using Applications in any namespace, letting teams create Applications in their own namespaces does not mean they can deploy to any other namespace. Application source namespaces and destinations still require corresponding constraints.

Similarly, a workload manifest with an explicit `metadata.namespace` must be checked against the actual post-render namespace. Do not inspect only `spec.destination.namespace` and ignore namespaces embedded in Helm/Kustomize output.

## 3. Manifest groups requiring control

### 3.1. Resources that alter permissions or control systems

| Resource group | Why dedicated review is needed |
|---|---|
| Role, ClusterRole, RoleBinding, ClusterRoleBinding | Modifies API permissions or binds privileges to identities |
| Application, AppProject, ApplicationSet | Creates deployment paths and alters Argo CD boundaries |
| Namespace | Can affect policy labels, lifecycle, and contained resource sets |
| CRD, webhook, admission policy | Alters APIs or policies enforced across the cluster |
| Governance Secrets, cluster/repo registration credentials | Can open paths to systems outside team scope |
| Platform controller workloads | Executes code with platform identity or privileges |
| Certain operator custom resources | Can ask a privileged controller to perform actions indirectly |

A RoleBinding referencing a ClusterRole is still a namespaced resource; permissions bound through it apply within the binding's namespace scope. It remains sensitive, though not every RoleBinding referencing a ClusterRole should be described as granting cluster-wide permissions.

Kubernetes includes mechanisms restricting self-granting or binding beyond one's authority, along with special verbs like `bind` and `escalate`. However, if requests come from a controller that already holds broad permissions, low Git author permissions cannot be relied upon to make Kubernetes block them. [Kubernetes RBAC rules](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

### 3.2. Ordinary workloads can carry privileged settings

A Pod template should be inspected across field groups such as:

- `privileged`, extra Linux capabilities, and `allowPrivilegeEscalation`.
- Host namespaces such as `hostNetwork`, `hostPID`, `hostIPC`.
- `hostPath` and paths accessing node data or sockets.
- `serviceAccountName`, token auto-mounting, and projected tokens.
- Secrets, ConfigMaps, and volumes containing existing data.
- Init containers, sidecars, and ephemeral containers.
- `RuntimeClass`, device access, and platform-dependent options.
- Annotations or fields interpreted by operators or admission webhooks.

Do not check only the main container. An init container has equivalent access to resources per its configuration and must satisfy policy as well.

Pod Security Standards describe common control levels for Pod privileges, including privileged containers, host namespaces, hostPath, capabilities, and other conditions. [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/).

### 3.3. Workload creation implies significant privilege within a namespace

Kubernetes notes that permission to create workloads can allow accessing data mounted in Pods and API permissions of ServiceAccounts in the same namespace. This is why a namespace should not co-locate low-trust workloads with governance identities. [Risks of workload creation permissions](https://kubernetes.io/docs/concepts/security/rbac-good-practices/#workload-creation).

Blocking direct Secret reads in the Argo CD UI does not block a workload allowed to mount that Secret. Pod Security Restricted is also not a policy forbidding all Secret volumes or allowing only one specific ServiceAccount.

Therefore, when two applications should not share data or identities, evaluate separating namespaces, Secrets, ServiceAccounts, and corresponding workload permissions.

## 4. Designing AppProjects for business scopes

### 4.1. Use explicit allowlists

Example lab project for Team A:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: team-a
  namespace: argocd
spec:
  description: Lab workloads for Team A
  sourceRepos:
    - https://github.com/example/team-a-workloads.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: team-a-dev
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: apps
      kind: Deployment
    - group: apps
      kind: ReplicaSet
    - group: ""
      kind: Pod
    - group: ""
      kind: Service
    - group: ""
      kind: ConfigMap
~~~

Pod and ReplicaSet kinds are listed to support viewing the resource tree and lab test cases. Listing them must also be understood as kinds permitted by the project; underlying Pod content policies and Kubernetes permissions must still be enforced.

The template disallows RBAC resources, Argo CD control CRs, and cluster-scoped resources. Namespaces, ServiceAccounts, and protective policies are pre-created by the platform.

This is a narrow illustrative configuration. If real workloads need Secrets, PVCs, Jobs, or custom resources, add them per reviewed need. Do not switch to wildcards to resolve all missing-permission errors at once.

AppProject provides constraints on sources, destinations, and resource kinds, alongside other project features to verify against your exact version. [Project documentation](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

### 4.2. Check each resource's namespace after rendering

An Application has destination `team-a-dev`, but its source contains:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: boundary-canary
  namespace: kube-system
data:
  purpose: lab-only
~~~

Do not treat this as a Team A resource just because the Application specifies that destination. Checks must inspect the actual namespace submitted to sync.

In the upstream implementation, the sync validator checks resource kind and actual namespace of namespaced resources against the project. When investigating a specific release, check the source code and behavior of that tag. [Sync permission validator](https://github.com/argoproj/argo-cd/blob/master/controller/sync.go).

Use harmless canary test cases to verify boundaries; do not edit a real governance ConfigMap to test whether it gets blocked.

### 4.3. Resource kind allowlists do not inspect every field

Allowing `apps/Deployment` means allowing the Deployment kind per project constraints. It does not forbid `privileged: true` in the Pod template, does not check trusted image lists, and does not choose the ServiceAccount for workload authors.

Those are the responsibilities of admission and runtime design. In reports, distinguish:

~~~text
Project allows the Deployment kind.
Admission forces Pods to meet the Restricted standard.
Supplementary policy restricts ServiceAccounts and referenced data.
Kubernetes RBAC restricts the sync identity and runtime identity.
~~~

Each statement requires separate evidence. Do not replace all four with “the project is locked down.”

### 4.4. Evaluate effective configuration

Inspect the live project alongside sources that can affect effective scope: global projects, project-scoped repositories/clusters, inheritance configs, and declarative management mechanisms.

Do not read one YAML file in Git and conclude scope equals strictly what is displayed there. Also check who can edit the file, who can edit inherited sources, and who can edit projects directly via API/Kubernetes.

If using `permitOnlyProjectScopedClusters`, it is an additional condition on cluster project membership; it does not restrict all namespaces or permissions of cluster registration credentials. Do not treat scope metadata as proof that the Kubernetes account has reduced privileges.

## 5. Restricting deployment identities

### 5.1. Sync credentials should match scope

Kubernetes RBAC of the deployment identity is an independent layer. An account only meant to deploy Team A workloads should not by default hold permissions to edit Argo CD, create cluster-wide bindings, or alter admission policies.

Identify the actual credential in use:

~~~text
Target cluster:
Credential source:
Identity seen by Kubernetes:
Writable namespaces:
Permitted resource kinds and verbs:
Sensitive or inherited permissions:
Who can swap credentials or mappings:
~~~

If Argo CD manages multiple teams through one broad credential, AppProject and admission carry greater weight in constraining requests. Still, do not describe that setup as giving each team an independent Kubernetes identity if that has not been implemented.

### 5.2. Impersonation must be configured and tested per version

Argo CD supports deploying using ServiceAccounts mapped via projects when impersonation is enabled. Check feature flags, target mappings, impersonate permissions, and behavior when no matching mapping exists.

Current documentation describes enforcement mode and fallback to controller credentials when enforcement is off. This must be tested negatively: removing or mismatching a mapping in a lab must not accidentally open a broad path unaccounted for by design. Impersonation behavior and affected operations vary by version. [Application sync using impersonation](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-sync-using-impersonation/).

Do not flip a system-wide flag as a minor change for a single application. Before rollout, inventory projects, ServiceAccount permissions, logs, resource actions, and related operations for your active release.

Impersonation also does not replace Pod content admission. An identity permitted to create Deployments still needs policies governing the Pods those Deployments spawn.

## 6. Controlling Pods with admission

### 6.1. Pod Security Admission

For a lab namespace pre-created and owned by the platform, you can declare:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: team-a-dev
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: latest
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: latest
~~~

`latest` keeps the example easy to use with corresponding lab clusters. For environments needing upgrade stability, the platform should select a supported standard version, test impact, and update intentionally.

The three modes serve different roles: `enforce` rejects violating Pods, `audit` logs them, and `warn` emits warnings. Enabling only `warn` is not a blocking boundary. [Enforcing standards with namespace labels](https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-namespace-labels/).

Permission to edit namespace labels must belong to the platform. If application teams can relax `enforce` to a broader level or add the namespace to exemptions, the protection layer can be bypassed.

### 6.2. An accepted Deployment does not prove Pods are accepted

This is critical when reading Argo CD status: Pod Security Admission applies `enforce` to created Pods, while workload objects like Deployments receive `warn`/`audit` handling on templates per its mechanism.

Thus, a Deployment can be persisted successfully while its ReplicaSet fails to create Pods due to policy. The Application may have synced the Deployment manifest while rollout never completes. Inspect health, events, and actual Pods as well. [How PSA handles workloads and Pod templates](https://kubernetes.io/docs/concepts/security/pod-security-admission/#workload-resources-and-pod-templates).

If the organization wants immediate rejection of Deployments or Jobs with violating templates, add appropriate checks at workload admission time. Do not describe that behavior as a default guarantee of PSA enforce.

### 6.3. Do not exempt controllers broadly

PSA supports exemptions by username, runtime class, and namespace. A broad exemption for the ServiceAccount of the controller creating Pods can strip protection from every workload that controller handles.

Distinguish the principal submitting a Deployment from the Kubernetes controller creating Pods afterward. When auditing exemptions, evaluate identities at the right stage, not only the Argo CD account. [PSA exemptions](https://kubernetes.io/docs/concepts/security/pod-security-admission/#exemptions).

Do not apply a namespace-wide exemption just to accommodate one application not yet meeting Restricted. If a legitimate privileged need exists, it requires a dedicated, explicitly evaluated governance scope.

### 6.4. Supplementary policies beyond Pod Security

Requirements often needing supplementary policies:

| Requirement | Why PSA alone is insufficient |
|---|---|
| Only use approved ServiceAccounts | Restricted is not a ServiceAccount allowlist |
| Restrict referenced Secrets/PVCs | Some volumes remain valid under Pod standards |
| Restrict registries, images, or image signatures | Belongs to supply-chain and runtime governance |
| Block editing protective namespace labels | Policy on Namespace objects, not just Pods |
| Block control CRs in workload zones | Governs administrative resource kinds and content |
| Restrict custom resources causing privileged actions | Depends on operator semantics |

ValidatingAdmissionPolicy or a suitable platform admission tool can be used. Both the policy and its binding/match rules must be implemented for enforcement. A policy existing without matching requests does not create a boundary. [Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/).

When conditions rely on namespace labels, labels must be managed by a trusted party. When relying on manifest annotations, check whether submitters can set annotations themselves to gain exemptions.

## 7. Protecting runtime identities and data

### 7.1. Do not place privileged ServiceAccounts in low-trust zones

For applications not calling the Kubernetes API, use a dedicated ServiceAccount:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: team-a-runtime
  namespace: team-a-dev
automountServiceAccountToken: false
~~~

Corresponding Pod template:

~~~yaml
spec:
  serviceAccountName: team-a-runtime
  automountServiceAccountToken: false
~~~

This configuration reduces automatic token issuance for that workload. It does not by itself become an unbypassable ban if someone allowed to edit workloads can change it.

Pods may mount or project tokens per granted permissions and active policies. To force teams to use only approved identities, admission checks on ServiceAccounts, token volumes, and related access paths are needed. [Configuring service accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/).

Unused ServiceAccounts should still hold minimal permissions. A gap in field checking has smaller impact when the namespace contains no high-privilege identities.

### 7.2. Secrets in a namespace are part of the boundary

If a team can create workloads, evaluate which Secrets and data they can mount into Pods. Do not leave cluster-admin credentials, platform Git credentials, or shared signing keys in self-service namespaces.

Separating namespaces only helps when permissions and data sources are separated accordingly. A Secret synced from an external source into every namespace can accidentally distribute the same privileged credential across teams.

With external secret operators, certificate operators, or similar CRs, review both the operator's permissions and how it restricts data sources. Someone creating only one CR may be instructing a high-privilege controller to act on their behalf.

### 7.3. Network and nodes are separate layers

NetworkPolicy can restrict Pod connectivity if the CNI supports it and policies are deployed properly. It does not replace Kubernetes RBAC, does not inspect credential contents, and does not guarantee node isolation. [NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

For untrusted parties or workloads needing high privilege, evaluate dedicated nodes, runtimes, or clusters per requirements. Namespaces and AppProjects are useful logical boundaries, not absolute guarantees for mutually untrusted multi-party setups.

## 8. Lab-appropriate workload manifest

Example Deployment not calling the Kubernetes API, running with the prepared ServiceAccount:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: boundary-demo
  namespace: team-a-dev
spec:
  replicas: 1
  selector:
    matchLabels:
      app: boundary-demo
  template:
    metadata:
      labels:
        app: boundary-demo
    spec:
      serviceAccountName: team-a-runtime
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 1000
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: busybox:1.37.0
          command:
            - sh
            - -c
            - sleep 3600
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
~~~

Image and tag are illustrative. Before applying to your own system, choose organization-approved artifacts and appropriate pinning mechanisms. A Pod satisfying `securityContext` does not prove the image is free of vulnerabilities or unwanted behavior.

The example requires the namespace and ServiceAccount to exist beforehand. If creating the ServiceAccount via a separate platform Application, only the platform may alter that identity's permissions and policies.

From this baseline, build negative cases by changing one attribute at a time. This helps pinpoint which policy blocked it, rather than stuffing multiple violations into one manifest and not knowing which protection layer is missing.

## 9. Verification workflow without running exploiting workloads

### 9.1. Preparation and initial evidence

Use a disposable lab cluster with no production data and no shared real admin credentials. Record:

~~~text
Argo CD and Kubernetes versions:
Application/project used:
Source revision:
Target cluster and namespace:
Resource kinds permitted by project:
Sync identity seen by Kubernetes:
PSA labels and standard versions:
Relevant admission policies/bindings:
Runtime ServiceAccount and its permissions:
Exemptions:
~~~

One valid case must succeed to prove the environment is ready. If every request fails due to cluster connectivity issues, you cannot claim permission boundaries are working.

### 9.2. Inspect configurations with read commands

With the lab audit context:

~~~bash
kubectl --context platform-lab -n argocd get appproject team-a -o yaml

kubectl --context platform-lab get namespace team-a-dev -o yaml

kubectl --context platform-lab -n team-a-dev get serviceaccount team-a-runtime -o yaml

kubectl --context platform-lab -n team-a-dev get rolebindings -o yaml
~~~

A RoleBinding list is only one input; effective permissions can come from ClusterRoleBindings or other memberships. Auditors must trace actual permission chains rather than concluding “no Role in namespace means no permissions.”

If using impersonation when checking Kubernetes RBAC, use only prepared audit identities and permissions. Querying a subject via a check tool does not prove live sync requests used that exact subject; cross-check audit logs or execution config.

### 9.3. Test case matrix

| Test case | Expected blocking layer | Safe verification method |
|---|---|---|
| Valid workload in namespace A | Not blocked | Deploy small lab app, check rollout |
| Application changes destination to governance namespace | Git gate or AppProject | Lab proposal/validation, do not edit real governance resources |
| Namespaced resource targets outside namespace A | Project validator | Use harmless ConfigMap canary |
| Source adds ClusterRoleBinding | Project allowlist and Kubernetes RBAC | Controlled manifest/dry-run check, do not bind real privileges |
| Pod requests privileged | PSA or content admission | Server dry-run lab Pod |
| Deployment has privileged Pod template | Workload admission or PSA at Pod | Observe exact blocked stage in lab |
| Pod picks unlisted ServiceAccount | Supplementary policy | Dry-run with unprivileged lab account |
| Alter namespace PSA labels | Git/Kubernetes/admission namespace protection | Proposal blocked; do not lower live policy |
| Hook Job uses privileged config | Project and admission | Inspect hook output with policy |
| Custom resource requests out-of-scope action | Operator/admission policy | Review CR contract, non-privileged canary case |

Each case needs an expected outcome before testing. A generic “failed” result is insufficient: specify project, RBAC, admission, rendering, connectivity, or rollout errors.

### 9.4. Privileged Pod dry-run case

Create lab file `negative-privileged-pod.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: negative-privileged-canary
  namespace: team-a-dev
spec:
  serviceAccountName: team-a-runtime
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 1000
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: canary
      image: busybox:1.37.0
      command:
        - sh
        - -c
        - "true"
      securityContext:
        privileged: true
        allowPrivilegeEscalation: false
        capabilities:
          drop:
            - ALL
~~~

Send only a server dry-run in the lab:

~~~bash
kubectl --context platform-lab apply --dry-run=server -f negative-privileged-pod.yaml
~~~

Expect PSA/admission to reject due to the `privileged` request. Do not proceed to a real apply if rejected. Do not add `hostPath`, node sockets, or exploit behavior to test cases.

If the dry-run succeeds, check whether policy `enforce` is active, whether the namespace is correct, whether the request hits an exemption, and which policy actually matched. There is no need to run the Pod to prove an input-validation gap exists.

This direct dry-run measures the Kubernetes/admission path for the tested identity. It does not test AppProject and does not prove Argo CD sync uses the same identity. Record the two checks separately.

### 9.5. Deployment and spawned Pod case

In a controlled lab, if testing a Deployment with a violating Pod template, two valid outcomes exist depending on policy:

- Supplementary admission rejects the Deployment immediately.
- Deployment is accepted, while Pods spawned by the ReplicaSet are blocked by PSA.

The second outcome is not a PSA failure. Observe:

~~~bash
kubectl --context platform-lab -n team-a-dev get deployment,replicaset,pod

kubectl --context platform-lab -n team-a-dev describe deployment boundary-demo

kubectl --context platform-lab -n team-a-dev get events --sort-by=.lastTimestamp
~~~

Inspect ReplicaSet events where needed. Compare with sync status, health, and operation results in Argo CD.

Do not conclude safety from `Synced` status alone. At the same time, do not conclude a privileged Pod is running just because the violating Deployment exists. Evidence must match the exact resource and stage.

### 9.6. ServiceAccount case requires dedicated policy

Use another unprivileged lab ServiceAccount to test selecting outside the allowlist. If policy aims to allow only `team-a-runtime`, that case must be rejected by supplementary policy.

PSA Restricted may still allow Pods that meet Pod Security conditions while selecting another ServiceAccount. Thus, PSA allowing it does not prove the identity policy is right or wrong; check the exact layer.

Do not create a real administrative ServiceAccount for this test. An unprivileged lab identity suffices to prove whether ServiceAccount name selection is enforced.

## 10. Indirect paths often missed

### 10.1. Hooks are still Kubernetes workloads or resources

A Job carrying hook annotations is not exempt from project policies, Kubernetes RBAC, or admission. Because hooks can execute code and use their runtime identities, they must be checked like workloads.

Review chart-generated hooks as well, not only long-lived resources. Do not grant namespace-wide exemptions for migration hooks when a pre-provisioned narrow permission suffices.

### 10.2. Custom resources are requests to another controller

A namespaced CR can cause an operator to create resources, access Secrets, or call services outside the cluster. A GroupKind allowlist only states which kind is allowed; it does not analyze permissions delegated to the operator.

Before allowing a CR in a business project, understand:

~~~text
Which identity does the operator run as?
Which namespaces/clusters may it affect?
Does the CR reference Secrets or credentials outside the team?
Which fields control privileged actions?
Does admission or the operator validate that scope?
Who edits operator configuration and exemptions?
~~~

Until CR semantics are understood, do not treat it like a ConfigMap just because both are namespaced resources.

### 10.3. ApplicationSet can change project or destination

When project, cluster, or namespace comes from application-team-editable generator data, that data becomes an authorization input. Fixed templates and controlled inventory sources shrink this surface.

ApplicationSet documentation specifically warns about templated projects and requires controlling data sources that can influence them. [ApplicationSet source security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

Inspect output Applications, not only the top-level template. Nested sources, overrides, and patches must be included in review per version features.

### 10.4. Creating or editing Namespaces can alter protective policies

Namespace is a cluster-scoped resource. If application teams are allowed to manage Namespaces, evaluate changes to PSA labels, admission labels, metadata used by network policies, and namespace lifecycle.

`CreateNamespace=true` or managed namespace metadata are not policy protections. They are namespace management mechanisms whose impact must be reviewed. Choose one clear Namespace owner, avoiding multiple Applications editing boundary labels.

## 11. Diagnosing unexpected test behavior

| Symptom | Investigation direction |
|---|---|
| Out-of-scope destination accepted | Actual project, inherited/scoped config, post-render namespace, version |
| ClusterRoleBinding not blocked by project | Effective allowlist/blacklist, project used by Application, direct apply path |
| Privileged Pod dry-run accepted | PSA enforce, exemptions, namespace, and policy matching |
| Deployment synced but no Pods | ReplicaSet events, PSA/admission on Pods, quotas, and scheduler |
| Pod picks a different ServiceAccount | Does identity policy exist and does its binding match? |
| Request gets Kubernetes Forbidden | Sync identity and actual permissions, not just Argo CD user RBAC |
| Test passes yet live state differs | Revision, render inputs, credentials, admission mutation, config drift |
| Every case fails | Validate connectivity, credentials, schema, namespace, and policies before concluding isolation |

A network or image pull error is not proof that policy blocked privileges. Nor is a warning a rejection.

If policies use labels to select objects, inspect live labels after mutation and who can edit labels. If policies rely on identity, inspect identity at the exact step: Argo CD submitting a Deployment and ReplicaSet controller submitting a Pod are two distinct requests.

When audit logs are needed, collect only information required for conclusions and protect sensitive data. Do not include tokens or Secret contents in reports.

## 12. Valid exceptions for platform workloads

Some platform workloads need privileges beyond Restricted or need cluster-scoped resources. That requires a separate governance boundary, rather than expanding business projects for all applications.

An exception record should state:

- The workload and function needing the permission.
- Specific permissions or fields allowed.
- Applicable cluster, namespace, and identity.
- Git source and authorized reviewers.
- Expiration or re-review cycle.
- How misuse is detected and how it is revoked.
- Compensating controls on nodes, network, credentials, or observability.

Do not rely on image names or self-declared annotations as the sole exception condition if teams can alter them arbitrarily.

If an exception uses a privileged controller or operator, review who can submit requests to that controller. Someone unable to edit the controller can still drive it through an unconstrained CR.

## 13. Responding when an escalation path is discovered

First determine whether the dangerous request was only proposed, already persisted, or already spawned Pods/permission changes. Remediation scope depends on the actual stage.

Response procedure:

1. Restrict the path continuing to create changes per incident procedures.
2. Preserve evidence of commits, requests, operations, and related resources.
3. Fix desired state and policies in the proper management sources.
4. Assess impacted permission resources, Secrets, ServiceAccounts, and workloads.
5. Revoke or rotate potentially exposed credentials.
6. Confirm controllers do not recreate the bad config after remediation.
7. Re-run both allowed and blocked cases against the fixed boundary.

A Git revert does not revoke impacts that already occurred. If a credential was read, deleting a Pod or changing a manifest does not invalidate that credential. If data was altered, a dedicated data recovery procedure is required.

Do not delete governance namespaces or strip all cluster credentials as a blanket reaction. Those actions can destroy observability and recovery paths; act based on the identified incident scope.

## 14. Completion criteria and self-check questions

A design is verified within lab scope when evidence confirms:

- Business projects target only approved sources, clusters, and namespaces.
- Post-render manifests create no unintended governance resources.
- Sensitive resource kinds are blocked at the appropriate layer.
- Violating Pods are blocked and exemptions have been evaluated.
- ServiceAccounts and runtime data leave no overlooked high-privilege paths.
- Sync identity and fallback behavior are verified if impersonation is used.
- Git, API, and direct Kubernetes paths offer no out-of-design boundary edits.
- A valid workload still deploys successfully.
- Results are tied to revision, version, and check timestamp.

Self-check questions:

1. Why is allowing only Deployment insufficient to block privileged Pods?
2. Is a namespace carrying an application team's name guaranteed to contain no administrative privileges?
3. How do the three types of ServiceAccounts in the GitOps chain differ?
4. When an Application's destination is namespace A but a manifest specifies namespace B, what must be checked?
5. Why can PSA `enforce` accept a Deployment while blocking Pods it spawns?
6. Does disabling token automount prevent someone allowed to edit workloads from picking another ServiceAccount?
7. Why does blocking Secret reads in the UI not necessarily stop a workload from using that Secret?
8. How can a namespaced CR delegate privileged actions to an operator?
9. When impersonation has no matching mapping, what version-specific behavior must be checked?
10. What evidence distinguishes a policy denial from a timeout, image error, or render error?
11. Why can an exemption for the Pod-creating controller affect multiple users?
12. When reverting a dangerous manifest, what side effects must be investigated separately?

The lab meets its goal when learners can explain **which layer blocks which path**, substantiate blocked cases with stage-accurate evidence, and clearly identify remaining areas needing control.

## Reference documentation

`stable` links and Kubernetes docs reflect current versions at time of reading. When implementing, verify against your active release, especially project, impersonation, Pod Security, and admission behaviors.

- [Argo CD project](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/) and [declarative setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/)
- [Application sync using impersonation](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-sync-using-impersonation/) and [feature maturity](https://argo-cd.readthedocs.io/en/stable/operator-manual/feature-maturity/)
- [ApplicationSet security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/)
- [Kubernetes RBAC good practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/) and [RBAC authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/), [Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/), and [namespace labels](https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-namespace-labels/)
- [Service accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/), [Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/), and [NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/)