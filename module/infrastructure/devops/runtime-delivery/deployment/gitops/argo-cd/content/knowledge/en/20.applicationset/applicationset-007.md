# Distinguishing Template Edits from Direct Edits to Generated Applications

## Objectives and Opening Scenario

An engineer opens Application `orders-dev`, switches the revision to a hotfix branch, and sees the update command succeed. Moments later, the revision reverts to the old value. Someone else disables auto-sync on a child Application, only to see it turned back on. These symptoms commonly appear when an Application is managed by an ApplicationSet.

The succeeding edit command proves the API accepted a live change at that moment. It does not prove the change became the durable desired state. ApplicationSet has its own template and generator data; the controller reconciles generated Applications against the desired output per its effective policy.

This lesson belongs to the DEVOPS_ARGO_CD scope: Git as the declarative source, Argo CD delivering Kubernetes applications and reconciling continuously. The goal is to find the right place to make edits, avoid two actors fighting over a field, and handle exceptions while preserving auditability.

After this lesson, learners can:

- Determine whether an Application is managed by an ApplicationSet.
- Distinguish shared template, generator data, and live Application.
- Choose where to edit for set-wide changes versus single-member changes.
- Explain why editing a child Application can be overwritten.
- Distinguish Application management policy from workload auto-sync.
- Design intentional exceptions using ignore rules or preserved metadata.
- Check limits of exceptions when using multiple sources.
- Close exceptions and return field ownership to an explicit declarative source.

Lab cases are expectations to be verified in the learner's environment. This lesson does not claim to have run commands on a specific cluster.

## 1. Identify Who Owns the Desired State

### 1.1. Three Configuration Layers to Separate

~~~mermaid
flowchart TB
    A[Git or tool managing ApplicationSet] --> B[Live ApplicationSet]
    C[Generator data] --> B
    B --> D[Template builds desired Application]
    D --> E[Live Application]
    E --> F[Workload source]
    F --> G[Live Kubernetes resources]
~~~

There can be multiple reconciliation layers:

1. An administrative Application or another tool maintains the ApplicationSet from Git.
2. The ApplicationSet controller maintains child Applications.
3. Argo CD maintains each Application's workloads upon sync.

If you edit live at a lower layer without updating the owning source above it, the change can be overwritten.

For example, editing an ApplicationSet directly on the cluster may also only persist temporarily if a parent administrative Application is syncing the ApplicationSet manifest from Git. "Already edited the parent" is not enough; you must edit the declarative source managed by the system.

### 1.2. Check Ownership Relationships

With appropriate read permissions:

~~~bash
kubectl --context platform-lab -n argocd get application orders-dev -o yaml
~~~

Look for `metadata.ownerReferences`, relevant labels, and `spec`. An owner reference with kind `ApplicationSet` indicates a management relationship with the parent in the corresponding configuration.

Next, read that ApplicationSet:

~~~bash
kubectl --context platform-lab -n argocd get applicationset orders-fleet -o yaml
~~~

Do not infer from names alone. An Application with a pattern-like name can still have been created independently; an ApplicationSet with a different name can still have generated it.

Owner references also play a lifecycle role, not the entire access-control mechanism. Deleting an owner reference is not a standard way to "temporarily allow editing" an Application.

### 1.3. Preview Is Declarative Output; Live May Differ

To see what the current parent wants to generate:

~~~bash
argocd appset generate orders-fleet.yaml --argocd-context lab -o yaml
~~~

Compare the output against the live Application. Preview requires connectivity and permissions matching the CLI/server; it is not proof that workloads have been applied. [appset generate reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/).

If ignore rules or update-blocking policies are active, the live Application may intentionally differ from template output. Reports must capture both states rather than treating preview as a live snapshot.

## 2. Editing the Template Changes the Shared Part

### 2.1. The Template Is the Rule for Creating Applications

Example:

~~~yaml
template:
  metadata:
    name: 'orders-{{.env}}'
    labels:
      app.kubernetes.io/part-of: orders-fleet
  spec:
    project: orders-lab
    source:
      repoURL: https://github.com/example/orders-lab.git
      targetRevision: '{{.revision}}'
      path: demo/config
    destination:
      server: https://kubernetes.default.svc
      namespace: '{{.namespace}}'
~~~

Changing a fixed field in the template can affect every Application using that field.

For example, adding a shared annotation to `template.metadata.annotations` can update metadata across the whole set. Changing the shared `source.path` can switch the workload source of every member.

Therefore, template reviews must look at the list of affected Applications. A small YAML diff does not reflect the blast radius.

### 2.2. Not Every Value Comes from the Top-Level Template

An ApplicationSet can have generator-level templates, merged data, or patches. A generator-level template can override corresponding fields from the shared template. [Template precedence in generators](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Template/#generator-templates).

If you edit `spec.template` and an Application does not change, check override sources before concluding the controller is not running.

Investigation should trace backwards:

~~~text
Field on live Application
  ← Field in output Application
  ← Template/override/patch
  ← Generator parameters
  ← Data source and revision
~~~

Do not edit multiple layers at once "just to be sure", as that obscures which layer actually owns the field.

## 3. Editing Generator Data Changes One Member

### 3.1. Parameterize Intentional Differences

With List:

~~~yaml
generators:
  - list:
      elements:
        - env: dev
          namespace: orders-dev
          revision: main
        - env: test
          namespace: orders-test
          revision: main
~~~

The template uses `targetRevision: '{{.revision}}'`. To make only dev use `hotfix-lab`, change the revision of the dev element:

~~~yaml
- env: dev
  namespace: orders-dev
  revision: hotfix-lab
~~~

This is a desired-state change for one member, not a hidden exception on the output.

If using the Git file generator, the corresponding edit site may be the data file read by the generator. If using the cluster generator, understand which cluster metadata the parameter comes from and who manages that metadata.

### 3.2. Parameterization Does Not Make Data Safe by Itself

If data is allowed to choose project, cluster, or repository, whoever edits the data can exert much greater influence than a revision change.

Keep sensitive boundaries fixed or guard them with appropriate policies and reviews. Do not move every field into the inventory solely so users can avoid editing the template.

### 3.3. Changing an Identity Key Differs from Changing an Attribute

If Application names are `orders-{{.env}}`, changing `env: test` to `env: qa` changes the output name. Depending on policy, the controller may create `orders-qa` and remove `orders-test`.

This is not an in-place revision update. Reviews must distinguish:

- Editing a member's attributes while keeping identity unchanged.
- Adding a new member.
- Removing a member.
- Changing the identity algorithm, causing set replacement.

Do not use a rename to test whether the controller updates on applications holding real data.

## 4. Editing an Application Directly Changes Live State

### 4.1. Accepted Updates Are Not Guaranteed to Stick

You can edit an Application via UI, Argo CD CLI, or Kubernetes API if you have corresponding permissions. In all three cases, if you change a field managed by ApplicationSet, the controller can revert it to the desired output.

The ApplicationSet controller maintains Applications; deploying Deployments, Services, or ConfigMaps belongs to the Argo CD pipeline downstream. [Role of the ApplicationSet controller](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Argo-CD-Integration/).

Example:

~~~text
Template/generator wants revision main.
User changes child to hotfix-lab.
API accepts the change.
ApplicationSet reconciles and updates are allowed.
Child returns to main.
~~~

The live edit can still have effects in the window before it is overwritten, especially if the child has auto-sync enabled or someone triggers a manual sync. Therefore, do not call editing a child "a complete no-op".

### 4.2. Not All Metadata Is Handled Like Spec

Some annotations are preserved by the system; operators can also configure preserved fields or intentional ignores.

Thus, you should not claim "every byte of an Application is always copied verbatim from the template". Status, system metadata, preserved fields, and exceptions have their own handling.

When verifying ownership, pick an unambiguous field such as `spec.source.targetRevision` on a single-source Application, not a refresh annotation that has special behavior.

### 4.3. Update Permission Does Not Change Ownership Source

Someone with Application update permission can submit an edit, which does not change ApplicationSet's policy. Conversely, the fact that the controller will revert it is not a replacement for RBAC.

If a field should not be edited directly by users, restrict the appropriate API/Kubernetes path. Do not rely on "the controller will put it back in a few seconds" to protect sensitive destinations or sources. [Argo CD RBAC](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/).

## 5. Two Kinds of Drift and Two Kinds of syncPolicy

### 5.1. Application Drift Differs from Workload Drift

| Discrepancy | Example | Typical handling actor |
|---|---|---|
| Application differs from ApplicationSet output | Child revision manually edited | ApplicationSet controller per policy |
| Workload differs from Application source | Live ConfigMap modified | Argo CD sync/self-heal per policy |
| Live ApplicationSet differs from governance Git | Parent edited directly | Parent Git management mechanism |

Disabling workload self-heal does not stop ApplicationSet from overwriting the Application spec. Blocking ApplicationSet updates also does not automatically stop the workload controller, a manual sync, or an in-progress operation.

### 5.2. Application Management Policy

At the ApplicationSet layer:

~~~yaml
spec:
  syncPolicy:
    applicationsSync: create-update
~~~

Common policies:

| Policy | Create Application | Update Application | Delete when generated set changes |
|---|---|---|---|
| `sync` | Yes | Yes | Yes |
| `create-only` | Yes | No | No |
| `create-update` | Yes | Yes | No |
| `create-delete` | Yes | No | Yes |

This table describes the ApplicationSet controller's reconciliation behavior. It does not guarantee blocking all deletion paths via owner references when the parent is deleted, and it is not a user API permission.

Global policy, controller flags, and per-ApplicationSet override settings can determine the effective value. Do not merely put a field in YAML and assume the system uses it. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

### 5.3. Auto-Sync Belongs to the Child Application

In the child template:

~~~yaml
spec:
  template:
    spec:
      syncPolicy:
        automated:
          enabled: false
~~~

This value is placed on the Application to control automated workload syncing in versions supporting the `enabled` field.

`enabled: false` differs from `enabled: null` or only having `automated: {}`. Check CRD/controller versions; do not rely on a field older versions may not support. [Automated sync policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

If the template still declares `enabled: true`, setting `enabled: false` on the child can be overwritten by ApplicationSet. To pause durably across reconciliations, edit the owning source or configure an explicit exception.

Even with auto-sync disabled, manual syncs or previously accepted operations must still be evaluated separately. This is not an instant stop button for all effects.

## 6. Exceptions with ignoreApplicationDifferences

### 6.1. Ignoring a Field on a Specific Application

Example allowing temporary revision override on `orders-dev`:

~~~yaml
spec:
  ignoreApplicationDifferences:
    - name: orders-dev
      jsonPointers:
        - /spec/source/targetRevision
~~~

When the configuration matches and works per version, ApplicationSet does not use differences in that field to reset the child to the template revision under that reconciliation mechanism.

Omitting `name` typically makes the rule apply more broadly across managed Applications. Therefore, prefer explicit scoping when the need belongs to a single application.

Ignore does not edit source contents and does not grant update permissions. Actors still need API/Kubernetes permissions to change the field; AppProject and other constraints still apply.

### 6.2. An Exception Alters the Ownership Contract

Before ignore:

~~~text
Child's revision is determined by template/generator.
~~~

While ignore is active:

~~~text
Live field may be managed by an authorized person or mechanism.
Template is no longer the sole source explaining the field's live value.
~~~

Hence, an exception needs an owner, reason, permitted values, expiration, and closure plan. Otherwise, live revisions become hard-to-trace configuration.

A parent commit saying `main` while a live child runs `hotfix` is not necessarily a controller bug when ignore is active. Reports must state the exception rather than hiding the discrepancy.

### 6.3. Three Easily Confused Ignore Mechanisms

| Mechanism | Compared objects |
|---|---|
| `ApplicationSet.spec.ignoreApplicationDifferences` | Output Application and live Application |
| `Application.spec.ignoreDifferences` | Desired workload manifest and live workload resource |
| `RespectIgnoreDifferences=true` | How sync handles `ignoreDifferences` at the workload layer |

Configuring `ignoreDifferences` inside a child does not stop ApplicationSet from overwriting that child's revision. Conversely, `ignoreApplicationDifferences` does not stop Argo CD from modifying a Deployment.

Diff and sync option docs describe mechanisms at the Application/workload layer; distinguish them from ApplicationSet's ignore. [Diff customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/), [sync options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

### 6.4. Important Limit When Fields Sit Inside a List

With multi-source:

~~~yaml
spec:
  sources:
    - repoURL: https://git.example.com/team/chart.git
      targetRevision: main
      path: chart
    - repoURL: https://git.example.com/team/values.git
      targetRevision: main
      ref: values
~~~

You can use JQ to target one source's revision:

~~~yaml
spec:
  ignoreApplicationDifferences:
    - name: orders-dev
      jqPathExpressions:
        - .spec.sources[] | select(.repoURL == "https://git.example.com/team/chart.git").targetRevision
~~~

However, under the documented MergePatch behavior, updating a list can replace the entire list. A change in another source or another field inside `sources` can reset the ignored revision back to the template value.

Do not call ignoring a list item an independent lock preserving that source. Test both "only the ignored field changed" and "a non-ignored field in the same list also changed".

If this is critical operationally, choose designs or workflows that do not depend on partial list-element merging assumptions; re-verify behavior on upgrades.

## 7. Preserved Metadata and Narrow-Scope Exceptions

For annotations or labels managed by another tool, you can declare preserved fields per version support:

~~~yaml
spec:
  preservedFields:
    annotations:
      - ops.example.com/ticket
    labels:
      - ops.example.com/maintenance
~~~

This differs from ignoring the entire Application spec. Use it when the contract requires another actor to maintain those specific metadata keys.

Check global controller preserved settings too if any exist. Do not use a security-sensitive annotation name as a test and assume all annotations behave identically.

Preserved metadata does not turn a label editor into someone allowed to change source or destination. However, if another system uses that label to grant exceptions, the label carries security impact and must be protected accordingly.

## 8. Lab: Observing Child Overwrites and Intentional Exceptions

### 8.1. Setup

Use a separate Argo CD lab with Kubernetes context `platform-lab` and Argo CD context `lab`. Examples place CRs in the `argocd` namespace.

Prepare a real repository replacing the placeholder URL, containing:

~~~text
main:
  demo/config/configmap.yaml

hotfix-lab:
  demo/config/configmap.yaml
~~~

Both revisions contain a harmless ConfigMap:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: ownership-demo
data:
  message: "lab-only"
~~~

The two branches do not need different contents to measure revision ownership. Valid sources prevent confusing a missing-branch error with reconciliation behavior.

Pre-create two namespaces `orders-dev` and `orders-test`. AppProject `orders-lab` must allow the exact repository, lab cluster, both namespaces, and ConfigMap kind. Do not allow administrative namespaces just to complete the lab.

### 8.2. Sample Parent

Save `orders-fleet.yaml`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: orders-fleet
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - list:
        elements:
          - env: dev
            namespace: orders-dev
            revision: main
          - env: test
            namespace: orders-test
            revision: main
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: 'orders-{{.env}}'
      labels:
        app.kubernetes.io/part-of: orders-fleet
      annotations:
        lab.example.com/template-version: v1
    spec:
      project: orders-lab
      source:
        repoURL: https://github.com/example/orders-lab.git
        targetRevision: '{{.revision}}'
        path: demo/config
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{.namespace}}'
~~~

The sample does not enable child auto-sync. Before starting, verify the lab controller allows updating Applications and has no other ignore/preserved rules affecting the test field.

If the current policy is `create-only` or the controller is in `dry-run`, the "edit child and see it revert" test will not produce the same expectation. Record that condition before testing; do not edit global policy on a shared system just to produce the desired result.

### 8.3. Preview and Create Parent

After replacing the URL and preparing the project:

~~~bash
argocd appset generate orders-fleet.yaml --argocd-context lab -o yaml

kubectl --context platform-lab apply -f orders-fleet.yaml

kubectl --context platform-lab -n argocd get applications -l app.kubernetes.io/part-of=orders-fleet
~~~

Expect `orders-dev` and `orders-test`, both on revision `main`.

Inspect children:

~~~bash
kubectl --context platform-lab -n argocd get application orders-dev -o yaml

kubectl --context platform-lab -n argocd get application orders-test -o yaml
~~~

Confirm owner references and the test field. No manual workload sync is needed to test Application metadata/spec in this section.

### 8.4. Test A: Edit Shared Template

Change the annotation in the template:

~~~yaml
lab.example.com/template-version: v2
~~~

Re-apply the parent file and wait for the controller to process. Expect both children to update to annotation `v2` if no other preservation rules apply.

This is an Application metadata change; it does not automatically change ConfigMap workload annotations.

Record both children and the parent revision. Succeeding only on dev does not prove the shared template was fully applied to test.

### 8.5. Test B: Edit Child Directly

In Bash, patch the exact lab child:

~~~bash
kubectl --context platform-lab -n argocd patch application orders-dev --type merge -p '{"spec":{"source":{"targetRevision":"hotfix-lab"}}}'
~~~

Read back the revision to verify the API accepted it. Then watch reconciliation:

~~~bash
kubectl --context platform-lab -n argocd get application orders-dev -w
~~~

The watch command is an observation mode; stop it once you collect evidence. Read YAML or custom output to inspect the revision field, because default table columns may not display it.

Expect the field to return to `main` when ApplicationSet reconciliation and update run. Timing is not a fixed SLA; do not conclude from an overly early read.

If you need to request a refresh per version capability:

~~~bash
kubectl --context platform-lab -n argocd annotate applicationset orders-fleet argocd.argoproj.io/application-set-refresh=true --overwrite
~~~

The refresh annotation requests re-processing of the parent per supported mechanism; it is not a manual workload sync. [ApplicationSet refresh annotation](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/#the-argocdargoprojioapplication-set-refresh-annotation).

Do not perform this kind of revision patch on a production application with auto-sync enabled as an experiment. The field can trigger effects before being overwritten.

### 8.6. Test C: Edit Generator Data Properly

Change the dev element's revision in the parent file to `hotfix-lab`, keep test at `main`, preview, and apply.

Expect:

~~~text
orders-dev:  hotfix-lab
orders-test: main
~~~

Across multiple reconciliations, dev keeps `hotfix-lab` because it is now the desired output.

This is the proper way to represent an intentional durable difference. When done with the test, return the data to `main` or keep the chosen revision per lab goal and document the state.

### 8.7. Test D: Name-Scoped Exception

First return both revisions in the data to `main`. Add:

~~~yaml
spec:
  ignoreApplicationDifferences:
    - name: orders-dev
      jsonPointers:
        - /spec/source/targetRevision
~~~

This is an addition to the existing spec, not a complete replacement manifest.

Apply the parent, confirm the live rule, and then patch `orders-dev` to `hotfix-lab` as in Test B. Request refresh/observe reconciliation and check the revision.

Expected for a single-source field in this lab setup: dev's revision is preserved under the exception. Editing the test child the same way must still revert it to `main`, because the rule only targets dev.

Next, change annotation `template-version` to `v3` to trigger a non-ignored update. Verify dev receives the new annotation while the revision still matches your version's ignore behavior. This test is stronger than just reading the child immediately after patching.

### 8.8. Close the Exception

Decide the final revision state before deleting the rule:

- If `hotfix` is the state to keep, update generator data to declare `hotfix`.
- If returning to `main`, keep `main` in data and remove the ignore rule as planned.

After removing the rule, refresh and re-read the child. Expect the field to return to template/generator ownership per policy.

Removing an ignore rule while child auto-sync is enabled can cause workloads to change to the new revision. In the main lab auto-sync is off, yet real workflows must evaluate that impact before closing an exception.

## 9. Pausing Auto-Sync at the Right Layer

A common scenario is needing to temporarily pause automated syncing for a single Application.

There are two approaches:

### 9.1. Declare the Paused State in the Owning Source

If all members pause together, edit child sync policy in the template. If only one member needs to pause, represent the difference via template/data design or ApplicationSet grouping compatible with your version and field types.

Do not stuff Go Template strings into boolean fields arbitrarily. Boolean/object fields require schema-valid declaration mechanisms.

### 9.2. Allow a Narrow Live Exception

On versions supporting the `enabled` field, you can design a field-specific rule:

~~~yaml
spec:
  ignoreApplicationDifferences:
    - name: orders-dev
      jsonPointers:
        - /spec/syncPolicy/automated/enabled
~~~

After verifying existing structure and patch behavior, an authorized person can toggle `enabled` on the child. If replacing or deleting the entire `automated` object, this narrow rule might not cover that change.

Do not ignore all of `/spec/syncPolicy` just to permit one small toggle without evaluating all the other fields that lose management. Docs show broader examples, but an organization's exception scope must match real needs.

For older versions not supporting `enabled`, pick a release-appropriate mechanism. Do not let a pruned or unrecognized controller field give the false impression that auto-sync is off.

Before concluding syncing is paused:

~~~text
Right child and right server?
Does parent still overwrite the field?
Does live field hold the desired state?
Is any operation running or previously queued/accepted?
Can any user/tool still trigger manual sync?
When will the exception be closed?
~~~

## 10. Multi-Source Requires Its Own Test Cases

An example with two sources:

~~~yaml
spec:
  sources:
    - repoURL: https://git.example.com/team/chart.git
      targetRevision: main
      path: chart
    - repoURL: https://git.example.com/team/values.git
      targetRevision: main
      ref: values
~~~

If ignoring the chart source's revision, test at least three scenarios in the lab:

1. Edit only the ignored revision on the child.
2. Change a non-ignored field in the same source.
3. Change the revision or a field of the `values` source in the template.

Under the MergePatch limit described in current documentation, cases where a non-ignored list change occurs can replace the entire `sources` list, pulling the excepted field back to the template.

Evidence should capture both sources before/after and any patches. Do not record "ignore works" after the first case alone and extrapolate that conclusion to all future updates.

Also do not treat source array index as a stable identifier without evaluating reordering. A configuration pointing at the first element can change meaning when the list is reordered.

## 11. Changes That Should Not Be Solved by Editing the Child

| Requirement | Usually appropriate edit site |
|---|---|
| Change shared source path for entire set | Template or override owning the field |
| Only dev uses a different revision | Generator data with revision parameter |
| Add environment | Generator data plus required project/destination |
| Switch project or cluster | Governance source with permission review |
| Add annotation managed by ops tool | Preserved fields or metadata ignore with contract |
| Temporarily test a revision on one lab app | Narrow exception with closure plan |
| Durable fix to workload ConfigMap | Workload source |
| Temporarily handle workload drift | Application/workload operational procedure |
| Rename Application | Review creation/deletion set and lifecycle before changing template |

These are guidelines, not rules derived from field names alone. Systems with multiple templates, generators, or management tools may require different edit sites; follow the actual ownership chain.

Do not "detach" an Application by deleting its owner reference, deleting the parent, or changing global controller policy just to dodge a field update. Those actions affect lifecycle and other Applications.

## 12. Debugging Unstable Values

### 12.1. Collect Three Snapshots

To investigate a field flipping back and forth, collect:

~~~text
1. Declarative parent and generator sources at a specific revision.
2. Desired Application rendered from those sources.
3. Live Application at relevant timestamps.
~~~

Then record controller policy, ignore/preserved rules, and all actors capable of writing to the child.

If multiple controllers or sources manage one Application, patches can alternate and keep flipping the value. Do not assume every overwrite comes from the ApplicationSet the user is looking at.

### 12.2. Observe Patches and Writers

Conditions/events show processing activity; audit logs and controller logs can help identify who performed updates. ApplicationSet debug logging can display patches on supported versions.

Only enable higher log levels per environment scope and procedure; templates/specs may hold data requiring protection. Do not enable debug globally on shared systems without assessing log volume and content.

`managedFields` can provide clues about writing tools, though it does not replace full audit evidence or explain every patch method. Cross-check actual timestamps and operations.

### 12.3. Diagnostic Table

| Symptom | What to check |
|---|---|
| Child reverts to template | Updates allowed, no matching ignore, parent desires old value |
| Parent edited then reverts | Parent is managed by GitOps/Helm/another operator |
| Template edited yet child unchanged | Override, generator error, `create-only`/`create-delete` policy, ignore, controller |
| Ignore fails to keep revision | Wrong name/path, `source` vs `sources`, MergePatch list, version |
| Annotation kept while spec changed | Preserved metadata or default behavior |
| Auto-sync turns back on | Parent owns field, exception mismatched, or wrong app edited |
| Spec right yet workload unchanged | Child sync policy/manual sync, render, or deploy error |
| Child deleted instead of updated | Output identity changed or membership changed |
| Element removed yet child remains | Delete policy blocked or reconciliation incomplete |
| Updates disabled yet workload changes | Workload source, existing operation, or child manual/auto sync |

Do not work around ownership bugs by increasing the reconcile interval so live edits survive longer. That only shifts conflict timing without establishing who owns the field.

## 13. Operational Exception Workflow

An exception should have a record:

~~~text
Application:
Parent ApplicationSet:
Field granted temporary authority:
Current value and desired value:
Reason:
Executor and reviewer:
Parent/generator revision:
Ignore/preserved rule:
Impact of changing field:
Expiration:
How ownership will be restored:
Verification test after closing:
~~~

Execution sequence:

1. Confirm which layer currently owns the field.
2. Choose between editing the source or creating an exception.
3. Preview the change and impact scope.
4. Apply the exception rule before editing the child if required by design.
5. Verify across at least one relevant reconciliation cycle.
6. Observe workloads if the field has deployment impact.
7. Move the final state into the declarative source.
8. Remove the exception, re-reconcile, and confirm no more contention.

Reverting the parent or data does not automatically roll back all workload side effects. If the exception ran migrations or altered data, evaluate recovery separately.

## 14. Lifecycle and Ending the Lab

ApplicationSet, Application, and workloads are linked through owner references, finalizers, and policies. Mechanisms that keep Applications or workloads differ from ignoring fields. [ApplicationSet and Application lifecycle](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

If the lab only tested specs without syncing workloads, confirm that before cleaning up. Inventory the parent and all actual children, including apps created due to renaming.

To keep children while removing the lab parent, you can delete the parent with targeted orphan deletion:

~~~bash
kubectl --context platform-lab -n argocd delete applicationset orders-fleet --cascade=orphan
~~~

Re-read Applications, owner references, and finalizers. Remaining children can still be managed by Argo CD; orphaning the parent does not automatically stop child auto-sync.

If cleaning up Applications too, follow the inventoried cascade/preserve-workload choice. Do not delete shared namespaces to clean up the lab, and do not blindly strip finalizers.

## 15. Self-Check Questions

1. Why does a successful patch command not prove a child edit will persist long-term?
2. If an ApplicationSet is itself managed via GitOps, which source must be edited?
3. When is editing generator data more appropriate than editing the template?
4. Does disabling workload self-heal stop ApplicationSet from overwriting revision?
5. Does `create-update` policy prevent Application updates? Does it block all deletion paths?
6. How does `ignoreApplicationDifferences` differ from a child's `ignoreDifferences`?
7. Why can a rule without `name` be broader than needed?
8. What limitation applies to a revision field inside a `sources` list when maintaining an exception?
9. Does disabling auto-sync automatically stop an active operation or manual syncs?
10. Does a preserved annotation grant permission to update the spec?
11. What lifecycle impact can changing `env` (thus changing the Application name) cause?
12. What evidence is needed to conclude an exception is closed and field ownership is clear?

The hands-on lab achieves its goal when the learner demonstrates child edits being reconciled back, valid source edits persisting, and an exception being created, verified, and closed in a controlled manner.

## Reference Documentation

`stable` URLs may change across releases. When applying, verify against your exact Argo CD version, CRDs, controller policies, and active ignore/preserved features.

- [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/)
- [ApplicationSet templates](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Template/) and [controller integration](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Argo-CD-Integration/)
- [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)
- [Diff customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/) and [sync options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/)
- [ApplicationSet deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/)
- [CLI appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/) and [Argo CD RBAC](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/)
