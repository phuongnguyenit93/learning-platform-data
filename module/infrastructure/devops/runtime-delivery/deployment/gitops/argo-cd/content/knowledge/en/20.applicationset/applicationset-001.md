# The Problem of Generating Multiple Applications from a Single Declaration

## Objectives and Opening Scenario

An Argo CD Application describes the deployment source, project, destination cluster, and namespace for a unit of management. When the same component needs to be deployed to multiple environments or multiple clusters, operators often start by copying an Application and changing its name, destination, and a few parameters.

This approach is easy to understand when there are only two copies. As the count grows, the copies begin to drift unintentionally: one uses an old revision, one is missing a label, and one still has auto-sync enabled while the others have changed. The repetitive work lies in managing the **set of Applications**, even before managing Deployments or Services.

ApplicationSet solves this problem by combining input data with a template to create and maintain multiple Applications. It fits the DEVOPS_ARGO_CD scope: using Git as the source of desired state, deploying to Kubernetes with GitOps, and continuously reconciling against the cluster.

After this lesson, learners can:

- Recognize when ApplicationSet is needed instead of continuing to copy Applications.
- Explain the roles of the generator, template, and ApplicationSet controller.
- Distinguish between generating Applications and syncing each Application's workload.
- Write a simple ApplicationSet that generates two Applications.
- Track changes to the Application set when adding, editing, or removing input data.
- Identify risks around identity, count, permissions, and lifecycle.

The results in the lab section are expectations to be verified in the learner's own environment. This lesson does not claim that the commands were executed on a specific cluster.

## 1. From Copying Applications to Managing a Set

### 1.1. What Is Shared and What Changes

Suppose a shared configuration needs to be deployed to the dev and test environments:

| Attribute | Dev | Test |
|---|---|---|
| Application name | `settings-dev` | `settings-test` |
| Project | `settings-lab` | `settings-lab` |
| Repository | Same repository | Same repository |
| Source path | `demo/config` | `demo/config` |
| Revision | `main` | `main` |
| Cluster | Lab cluster | Lab cluster |
| Namespace | `settings-dev` | `settings-test` |

The two Applications have many identical fields. If copying YAML, operators must maintain those shared fields in multiple places.

With ApplicationSet:

- The shared part becomes the template.
- The varying parts become parameter sets.
- The controller computes the desired set of Applications and reconciles it against the managed Applications.

This is not just a way to shorten YAML. The input dataset also defines **which Applications should exist**.

### 1.2. When the Count Grows

If there are 12 services, 3 environments, and 4 clusters, the theoretical product creates 144 combinations. In practice, not every combination is valid: some services do not run in production, or a cluster is dedicated to a single team.

ApplicationSet helps describe the rule for generating this set, but the rule must still reflect actual requirements. A generator that pulls in too much input can create more Applications than intended.

Therefore, when designing, answer these questions first:

~~~text
Which unit is being repeated?
Which service, environment, or cluster does each Application represent?
Which combinations are allowed?
Who owns the input list?
What happens when an element disappears?
~~~

If these cannot be answered yet, moving everything into a complex template may only hide differences that need to be managed explicitly.

### 1.3. When Individual Applications Are Still Appropriate

Some Applications have completely different lifecycles, sources, and policies. They can be managed independently if there is no useful grouping rule.

ApplicationSet is suitable when there is a clear shared core and a reliable data source to determine the members. There is no need to use it for every Application just to create a multi-layered structure.

The ApplicationSet introduction documentation describes use cases for managing multiple Applications, multiple repositories, or multiple clusters from a common pattern. [ApplicationSet Introduction](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/).

## 2. The Generator, Template, and Resulting Set Model

### 2.1. The Generator Produces Parameter Sets

A generator determines the data used to populate the template. With the List generator, data is written directly:

~~~yaml
generators:
  - list:
      elements:
        - env: dev
          namespace: settings-dev
        - env: test
          namespace: settings-test
~~~

There are two parameter sets:

~~~text
Set 1: env=dev, namespace=settings-dev
Set 2: env=test, namespace=settings-test
~~~

The names `env` and `namespace` in the example are chosen by the designer. They do not automatically create environments or namespaces. Only when the template uses those values do they affect the output Application.

The List generator supports key/value pairs suitable as parameters; destination clusters still need to be known to and connected in Argo CD beforehand. ApplicationSet does not register a cluster just because a URL appears in a list. [List generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-List/).

### 2.2. The Template Describes an Application

The template section closely resembles the metadata and spec of an Application:

~~~yaml
template:
  metadata:
    name: 'settings-{{.env}}'
  spec:
    project: settings-lab
    source:
      repoURL: https://github.com/example/argocd-appset-lab.git
      targetRevision: main
      path: demo/config
    destination:
      server: https://kubernetes.default.svc
      namespace: '{{.namespace}}'
~~~

With the dev parameter set, the template generates Application `settings-dev` with destination namespace `settings-dev`. With the test set, it generates `settings-test`.

The source path, cluster, and project are kept fixed. This is an intentional choice: someone editing environment data has not been granted the authority to choose a different project or cluster.

### 2.3. The Controller Reconciles the Set of Applications

This can be summarized briefly:

~~~text
Generator data
        +
Application template
        ↓
Desired set of Applications
        ↓
Reconcile against existing Applications
        ↓
Create, update, or remove according to the effective policy
~~~

Creation, updates, and deletion depend on the policy of the controller and the ApplicationSet. The computation above should not always be interpreted as "every difference is deleted immediately".

When data is re-read also depends on the generator type and configuration. List changes along with the ApplicationSet; Git or SCM has its own source polling/reading mechanism. Do not assume every generator type updates instantaneously after every external change.

### 2.4. Name Is a Critical Identifier

A good name template needs to be stable and distinguish members sufficiently:

~~~text
<service>-<environment>-<cluster>
~~~

Not every application needs all three parts, but collisions must be avoided within the namespace containing the Applications.

Two different inputs producing the same name does not mean the controller will manage two independent Applications. Conversely, changing the naming algorithm can cause the new set to have different names from the old set, leading to new creations and removals instead of in-place updates.

Name normalization functions are useful when source data does not conform to Kubernetes naming rules, but normalization can turn two different values into the same name. Uniqueness must be verified after rendering.

## 3. Two Different Reconciliation Loops

### 3.1. The ApplicationSet Controller Manages Applications

The ApplicationSet controller primarily maintains Applications matching the declaration. It does not directly replace the application controller to apply Deployments, Services, or ConfigMaps into destination clusters. [How ApplicationSet interacts with Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Argo-CD-Integration/).

### 3.2. Argo CD Processes Each Application's Source and Workload

After an Application exists, Argo CD reads its source, renders manifests with the appropriate tool, and compares them against live resources. Workloads are applied when synced according to the corresponding configuration and permissions.

~~~mermaid
flowchart TB
    A[ApplicationSet and generator data] --> B[ApplicationSet controller]
    B --> C[Application dev]
    B --> D[Application test]
    C --> E[Argo CD reads source and compares]
    D --> F[Argo CD reads source and compares]
    E --> G[Sync into namespace dev]
    F --> H[Sync into namespace test]
~~~

An ApplicationSet can generate an Application successfully while that Application has a repository error, is blocked by a project, or has not been synced yet.

### 3.3. Three States to Observe

| Question | Object or data to inspect |
|---|---|
| Did the generator/template produce the desired set? | ApplicationSet, conditions, events, controller logs |
| Is the output Application configured correctly? | Spec, labels, owner references of each Application |
| Has the workload synced and become active? | Sync status, health, operation result, and cluster resources |

Do not use a single overall status like "ApplicationSet exists" to conclude that every environment has been deployed successfully.

ApplicationSet also does not automatically create an atomic transaction across all Applications. One application succeeding does not require another application to succeed or roll back together. Coordinated group deployment strategies require separate mechanisms and configurations.

## 4. Distinguishing Related Tools

| Concept | What does it manage or produce? | Role in the problem |
|---|---|---|
| Application | A source and deployment destination configuration | Unit of comparison and workload sync |
| ApplicationSet | A set of Applications | Manages members according to data and template |
| AppProject | Constraints on sources, destinations, resources, and project permissions | Limits what an Application is allowed to do |
| Helm | Renders charts into manifests | Creates Deployments, Services, or other resources from a chart |
| Kustomize | Combines and transforms manifests | Manages base/overlay at the workload layer |
| App of Apps | An Application deploying child Applications from a source | A declarative pattern for managing Application structure |

ApplicationSet does not replace Helm or Kustomize. Each generated Application can use Helm, Kustomize, or plain YAML just like a normal Application.

A chart can also render Application CRs. In that case, you must clearly understand who manages each layer and avoid having two mechanisms maintain the same Application simultaneously.

An AppProject is also not automatically created by ApplicationSet just because the template specifies a project name. The project must exist and permit the required sources, destinations, and resources.

## 5. Choosing a Generator Data Source

At an introductory level, requirements can be categorized as follows:

| Requirement | Commonly suitable input type |
|---|---|
| Small, explicit list of environments | List |
| Registered clusters selected by metadata | Cluster generator |
| Directories or files in Git identifying applications | Git generator |
| Combining multiple data dimensions | Matrix or an appropriate combining mechanism |
| Preview environments per PR | Pull Request generator |
| Discovering repositories from an SCM | SCM Provider generator |

Each generator has its own capabilities and limitations; you do not need to learn all of them before solving the basic problem. Starting with List makes it easy to see the relationship between each parameter set and an output Application. [Generator catalog](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators/).

When moving to dynamic sources, you must add questions about access errors, input counts, invalid data, and permissions to modify the source. An overly broad selector can have the same impact as adding many List rows at once.

## 6. Go Template and the Data Contract

### 6.1. Enable Templating Explicitly

This lesson uses:

~~~yaml
goTemplate: true
goTemplateOptions:
  - missingkey=error
~~~

The key reference syntax uses a dot, such as `{{.env}}`. Do not mix old example syntax with Go template without verifying the configuration.

`missingkey=error` helps detect when a template accesses a non-existent key instead of silently generating an unintended value. This is a useful data contract check; it does not replace full value validation or permission checks.

### 6.2. Not Every Field Is Templated the Same Way

ApplicationSet's Go template is applied according to the feature's mechanism, with particular limitations on field types and expression scope. Do not assume you can put a template string into any boolean, object, or structure and have YAML convert types automatically.

In this introductory lesson, keep boolean fields and general policies as fixed YAML values; only template simple string fields. When advanced templating or patching is needed, read the version-specific limitations. [ApplicationSet Go template](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/).

### 6.3. Data Must Have Clear Semantics

Input contract for the lab:

~~~text
env:
  Stable string for generating the Application name and labels.
  No duplicates across elements.

namespace:
  Prepared destination namespace.
  Must belong to the destinations of project settings-lab.
~~~

Keeping the project and repository fixed helps readers see which parts are business/environment parameters and which parts are platform-controlled boundaries.

If `revision` is added to the data later, it must be decided who is allowed to choose the revision and what the release rules are. Adding a key to a generator is a design decision, not just a deduplication step.

## 7. Lab: One Declaration Generating Two Applications

### 7.1. Prerequisites

Prepare a lab cluster, Argo CD with a running ApplicationSet controller, and appropriate lab administrative permissions. The examples place CRs in the `argocd` namespace as in standard installations; if your system uses a different namespace or has different features enabled, adjust intentionally.

Requirements:

- Kubernetes context `platform-lab` pointing to the lab cluster.
- Argo CD context `lab` logged in to the correct server.
- A repository readable by Argo CD.
- Branch `main` and path `demo/config` containing the sample YAML.
- Two namespaces `settings-dev` and `settings-test` that do not yet contain resources with conflicting lesson names.
- Do not use real data or production automation in the lab.

The URL `https://github.com/example/argocd-appset-lab.git` is a placeholder. Replace it with a real repository in both the AppProject and ApplicationSet before running. If the repository is private, register read credentials using your environment's mechanism; do not put tokens in YAML.

### 7.2. Prepare the Workload Manifest in Git

Place the file `demo/config/configmap.yaml` in the repository:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: demo-settings
data:
  message: "hello-from-applicationset"
  lesson: "one-template-many-applications"
~~~

The file intentionally omits a namespace. In this lab, each Application uses its destination namespace to apply the ConfigMap.

The same name `demo-settings` can exist in two different namespaces. If both Applications point to the same namespace, they can contend over managing the same resource; ApplicationSet does not automatically isolate workloads just because the Application names differ.

Commit the content to the revision that the template will track. Verify that the repository/path is readable before investigating ApplicationSet if a source error occurs.

### 7.3. Prepare Namespaces and Project

Create two disposable namespaces for the lab:

~~~bash
kubectl --context platform-lab create namespace settings-dev

kubectl --context platform-lab create namespace settings-test
~~~

If a namespace already exists, verify that it belongs to the lab and has no conflicting resources rather than deleting it to rerun.

Save `settings-project.yaml`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: settings-lab
  namespace: argocd
spec:
  description: ApplicationSet introductory lab
  sourceRepos:
    - https://github.com/example/argocd-appset-lab.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: settings-dev
    - server: https://kubernetes.default.svc
      namespace: settings-test
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
~~~

After replacing the URL, apply it in the lab:

~~~bash
kubectl --context platform-lab apply -f settings-project.yaml
~~~

The project only allows ConfigMaps in two specific namespaces. It does not allow creating namespaces or cluster-scoped resources. This is why the namespaces are prepared separately.

If Argo CD cannot manage the in-cluster target in its current configuration, register or fix the appropriate lab connection first. Writing a server URL does not create new credentials.

### 7.4. Declare the ApplicationSet

Save `settings-fleet.yaml`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: settings-fleet
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - list:
        elements:
          - env: dev
            namespace: settings-dev
          - env: test
            namespace: settings-test
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: 'settings-{{.env}}'
      labels:
        app.kubernetes.io/part-of: settings-fleet
        lab.example.com/environment: '{{.env}}'
    spec:
      project: settings-lab
      source:
        repoURL: https://github.com/example/argocd-appset-lab.git
        targetRevision: main
        path: demo/config
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{.namespace}}'
~~~

Points to read carefully:

- `generators` has two List elements.
- `template.metadata.name` produces two Application identifiers.
- The Applications are created by the controller within the lab's management namespace.
- `template.spec.destination.namespace` selects the workload namespace.
- There is no child automatic sync yet, so the Applications can be observed before creating the ConfigMaps.
- `spec.syncPolicy.preserveResourcesOnDeletion` at the ApplicationSet level serves the lab's lifecycle choice; it does not mean disabling every kind of deletion or pruning.

The specification documentation lists the structure and fields of an ApplicationSet. [ApplicationSet specification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/applicationset-specification/).

### 7.5. Preview the Application Set

If supported by your version, use the generate command:

~~~bash
argocd appset generate settings-fleet.yaml --argocd-context lab -o yaml
~~~

Inspect the output before applying, paying attention to:

~~~text
Count: 2
Names: settings-dev, settings-test
Project: settings-lab
Repository and revision: matching lab source
Destination namespaces: settings-dev, settings-test
No administrative destinations or unexpected Applications
~~~

Do not call this a purely offline renderer; the command may use Argo CD connections, permissions, and services depending on the version's implementation. If a connection or permission error occurs, you cannot conclude the template is wrong. [appset generate reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/).

Preview does not deploy workloads and does not prove that the namespace, project, or cluster will allow all actual operations. It is a step to check the output shape.

### 7.6. Apply and Observe the Applications

~~~bash
kubectl --context platform-lab apply -f settings-fleet.yaml

kubectl --context platform-lab -n argocd get applicationset settings-fleet -o yaml

kubectl --context platform-lab -n argocd get applications -l app.kubernetes.io/part-of=settings-fleet

kubectl --context platform-lab -n argocd get application settings-dev -o yaml

kubectl --context platform-lab -n argocd get application settings-test -o yaml
~~~

There is no need to apply the two output Applications separately. The controller is what maintains them from the ApplicationSet.

Compare owner references, names, labels, and specs. Expect two Applications, each holding the right destination. Fields like status and system-managed metadata do not need to match the preview verbatim.

At this point, the ConfigMaps may not exist yet because the lesson has not enabled auto-sync:

~~~bash
kubectl --context platform-lab -n settings-dev get configmap demo-settings

kubectl --context platform-lab -n settings-test get configmap demo-settings
~~~

If they do not exist yet, that alone does not mean ApplicationSet failed. Check whether the Applications have been generated and whether the source was compared successfully.

### 7.7. Sync Each Application

Check diff and status before syncing:

~~~bash
argocd app get settings-dev --argocd-context lab

argocd app diff settings-dev --argocd-context lab

argocd app sync settings-dev --argocd-context lab

argocd app sync settings-test --argocd-context lab
~~~

Then verify the two ConfigMaps:

~~~bash
kubectl --context platform-lab -n settings-dev get configmap demo-settings -o yaml

kubectl --context platform-lab -n settings-test get configmap demo-settings -o yaml
~~~

Expect each namespace to have one ConfigMap containing the sample data. Having the same source does not force live resources to become a shared object; namespaces separate them into two distinct Kubernetes identities.

For a ConfigMap, health status may not look like a workload requiring a rollout. In this lesson, checking the content and sync status is the primary evidence, rather than waiting for a Ready Deployment that does not exist in the source.

## 8. Trying Changes to Understand Ownership

### 8.1. Changing the Shared Template

Add a label in `template.metadata.labels`:

~~~yaml
lab.example.com/cohort: introductory
~~~

Re-apply the ApplicationSet and observe both Applications getting updated if the effective policy allows updates.

The label lives in the Application's metadata. It is not automatically copied onto the ConfigMap workload. To change the ConfigMap's labels, you must edit the workload source or the Application's rendering mechanism.

This is a way to distinguish changes at the application management layer from changes at the deployed resource layer.

### 8.2. Changing Workload Content in Git

Edit `data.message` of the ConfigMap in the source and commit to `main`. The Application spec may remain unchanged because it still points to the same repo, revision, and path, yet Argo CD can detect the new desired state.

Without auto-sync enabled, syncing according to policy is required to apply the new value. ApplicationSet does not need an added generator element just because source content was updated.

### 8.3. Editing a Child Application Directly

In the lab, if you edit a template-managed field on `settings-dev`, the ApplicationSet controller will generally restore it to the desired configuration when reconciliation and updates are permitted.

Therefore, the durable place to edit is the template or generator data, not the output. Features that allow ignoring certain differences or restricting updates can alter this behavior, but they must be explicitly designed. [Controlling modification of managed Applications](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

Do not turn "editing a child and seeing it overwritten" into a reason to disable the controller. First identify which source owns that field.

### 8.4. Adding an Environment

To add `stage`, you do not just add a List row. In this lab you must also:

1. Prepare namespace `settings-stage`.
2. Review and expand the AppProject for the new destination.
3. Add element `env: stage` with the corresponding namespace.
4. Preview the Application count and names.
5. Apply and observe the new Application.
6. Sync the workload according to policy.

If you only add the element while the project does not yet permit the destination, the Application may be generated, but deployment will be invalid. That outcome illustrates the two control loops, not that a generator automatically manages project permissions.

## 9. Separating Two Kinds of syncPolicy

There are two easily confused locations:

~~~yaml
spec:
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    spec:
      syncPolicy:
        automated:
          prune: false
          selfHeal: false
~~~

| Location | Scope |
|---|---|
| `ApplicationSet.spec.syncPolicy` | Application management behavior and related lifecycle options |
| `ApplicationSet.spec.template.spec.syncPolicy` | Policy placed into each child Application to manage workloads |

In the main lab manifest, child auto-sync is omitted. If added, you must understand that creating or changing an Application can cause the workload to change automatically.

Similarly, `applicationsSync: create-update` at the ApplicationSet level governs the controller's permission to delete Applications when the generated set changes. It is not synonymous with `prune: false` on a child Application and does not automatically protect against every deletion path via owner references.

The controller has a global policy and mechanisms for allowing overrides per ApplicationSet. When a field does not behave as expected, check the effective policy rather than only reading a single object's YAML.

Child auto-sync, self-heal, and prune are separate decisions that need review before scaling up. [Automated sync policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

## 10. Lifecycle: Removing a Row Can Delete an Application

### 10.1. When the Resulting Set Changes

If you remove the test element from List, the desired set contains only `settings-dev`. With a policy allowing deletion, the controller can delete `settings-test` because it no longer belongs to the generated set.

If you change `env: test` to `env: qa`, the name template produces `settings-qa`. This can be a member replacement, not an in-place rename of the same Kubernetes resource.

Before merging changes, review this checklist:

~~~text
Newly created Applications:
Updated Applications:
Applications no longer generated:
New destinations:
Workload resources that may be affected:
~~~

Do not treat deleting an inventory row as a harmless data edit.

### 10.2. Owner References and Finalizers Have Different Roles

Applications created by an ApplicationSet typically have an owner reference to the parent. When the parent is deleted, garbage collection can affect the child Applications.

An Application can in turn carry a resources finalizer so Argo CD cleans up workloads when the Application is deleted. This is a different step from ApplicationSet computing the output set. [Application pruning and resource deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

The lab chooses `preserveResourcesOnDeletion: true` from initial creation so that a resources finalizer is not added via that mechanism for new Applications. Read live finalizers to verify; do not assume changing this field later always removes all existing finalizers automatically.

Preserving workloads when deleting an Application is not a backup. Nor does it protect data from namespace deletion, storage policies, or another deletion operation.

### 10.3. Ending the Lab in a Controlled Way

One way to keep the Applications for observation is to delete the parent non-cascadingly:

~~~bash
kubectl --context platform-lab -n argocd delete applicationset settings-fleet --cascade=orphan
~~~

Use this only on the exact inventoried lab parent. Afterward, re-read the Applications, owner references, and finalizers. Remaining Applications can still be managed by Argo CD; orphaning the parent does not mean workloads stop all sync activity.

When you want to clean up the lab completely, inventory the actual Applications created, the ConfigMaps, and the disposable namespaces. For the original two Applications in the example, you can delete the Applications while preserving workloads using the non-cascading option:

~~~bash
argocd app delete settings-dev --cascade=false --argocd-context lab

argocd app delete settings-test --cascade=false --argocd-context lab
~~~

Confirm the exact target in the prompt. If you added stage or renamed things during the exercise, handle those Applications using the same inventory rather than just running two fixed commands and concluding everything is clean.

Once certain these are your lab resources, delete the lab ConfigMaps or namespaces according to your environment's procedure. Do not delete shared namespaces just to clean up an example. A project should only be deleted when no Applications reference it.

## 11. Risks When Scaling Configuration

### 11.1. One Bad Template Has a Wide Blast Radius

A wrong edit to repo, revision, destination, or auto-sync in a template can affect the entire set of Applications. The impact grows with the number of members—it does not shrink just because the YAML is shorter.

Operational safeguards should include preview, boundary checks, before/after change lists, and small-scope trials. A shared template change needs reviewers who understand the entire affected set of applications.

### 11.2. One ApplicationSet Does Not Guarantee Global Deployment Order

Generating two Applications does not automatically create a "dev must succeed before test runs" relationship. Each Application has its own comparison and sync process.

When sequential deployment or health-grouped rollout is needed, look into dedicated mechanisms such as Progressive Syncs along with your version's feature status and configuration requirements. Do not infer dependencies solely from the order of List elements. [Progressive Syncs](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Progressive-Syncs/).

### 11.3. Two Applications Can Target the Same Resource

Different Application names are not enough to avoid workload collisions. Resource identity also includes cluster, group/kind, namespace, and name.

If two elements both create ConfigMap `demo-settings` in the same namespace, management contention can occur. Check the uniqueness of both Applications and destination resources by design, especially when deploying charts with fixed resource names.

### 11.4. Generator Data Is Privileged Input

If a template allows data to choose arbitrary projects, clusters, or sources, anyone editing the data is granted corresponding influence.

Security documentation warns that ApplicationSet sources must be controlled, especially when the project is templated. Keeping the project fixed in the introductory example is a way to make boundaries clear before learning more flexible designs. [ApplicationSet security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

AppProject does not automatically protect generator credentials or all behavior of external sources. You must review repository permissions, SCM data, secrets, and controller settings according to the generator used.

## 12. Layer-by-Layer Diagnosis

| Symptom | First check |
|---|---|
| ApplicationSet is not being processed | CRD/controller, watched namespaces, permissions, and conditions |
| Parent exists but no Applications | Does the generator have elements, template errors, missing keys, duplicate names |
| Preview fails | CLI connection/permissions, version, template syntax, and data |
| Only one Application instead of two | Actual output, name uniqueness, conditions, and events |
| Application exists but source errors | Repo URL, credentials, revision, path, and rendering |
| Application blocked by project | Project existence, allowed sources/destinations/resources |
| Application OutOfSync but no workload yet | Child auto-sync or manual sync action |
| Child edit gets reverted | Template/generator owns the field and updates are permitted |
| Element removed but Application remains | Effective delete policy, controller, and ownership state |
| Deleting parent removes children | Owner references and cascade method |
| Child deleted but workload remains | Preserve setting, finalizer, and deletion operation result |

Some inspection commands:

~~~bash
kubectl --context platform-lab -n argocd describe applicationset settings-fleet

kubectl --context platform-lab -n argocd get applications -l app.kubernetes.io/part-of=settings-fleet -o yaml

argocd app get settings-dev --argocd-context lab
~~~

When logs are needed, select the right ApplicationSet controller pod/deployment for your installation. Names may vary by Helm chart or deployment method. Do not assume the error is in the application controller if the Application has not even been generated yet.

Use only necessary logs and configurations; do not put tokens or Secret contents into bug reports.

## 13. Evidence Bundle for a Change

A short record can include:

~~~text
ApplicationSet:
Source revision of parent manifest:
Generator and data source:
Number of parameter sets:
Expected Application names:
Created / updated / removed list:
Project and destinations:
Effective Application management policy:
Child sync policy:
Inspected owner references and finalizers:
Preview result:
ApplicationSet reconcile result:
Per-Application result:
Workload result:
Unverified parts:
~~~

The evidence bundle must keep two kinds of changes separate:

- Changes to the Application set or spec via ApplicationSet.
- Changes to workload manifests read by each Application from its source.

A parent revision is not necessarily the same revision every workload is using. When auditing or rolling back, you must know which layer needs to be restored.

Reverting a template or generator data creates a new desired state; it does not automatically restore lost data or guarantee that every workload can roll back safely.

## 14. Self-Check Questions

1. What repetition does ApplicationSet solve that standalone Applications do not?
2. Does the List generator automatically create namespaces or register clusters?
3. Why can an Application be generated successfully while its workload still does not exist?
4. What is the difference between `ApplicationSet.spec.syncPolicy` and `template.spec.syncPolicy`?
5. If you edit a label in template metadata, does the ConfigMap workload automatically receive that label?
6. Why can changing an Application naming rule lead to new creations and old deletions?
7. Do different Application names guarantee no destination resource collisions?
8. When adding a new environment, besides adding a List element, what conditions must be checked?
9. Does `preserveResourcesOnDeletion` replace backups and all deletion policies?
10. Why should durable changes not be maintained by editing child Applications directly?
11. Does the order of elements in a List create a rollout order?
12. How can someone with permission to edit generator data affect permission boundaries?

The hands-on lab achieves its goal when the learner creates two Applications from one declaration, points out the source of every important field, and separately explains the Application generation result, workload sync result, and lifecycle impact.

## Reference Documentation

When practicing in a real environment, select documentation matching your Argo CD release and check which controller policies are enabled. `stable` links may update with stable releases.

- [Introduction](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/) and [controller integration](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Argo-CD-Integration/)
- [List generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-List/) and [generator catalog](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators/)
- [Go template](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/) and [ApplicationSet specification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/applicationset-specification/)
- [CLI appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/)
- [Controlling resource modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/) and [application deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/)
- [ApplicationSet security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/) and [Progressive Syncs](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Progressive-Syncs/)
