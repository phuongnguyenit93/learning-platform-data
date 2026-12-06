# Managing Ignored Fields and Edit Restrictions on Generated Applications

## Objectives and Opening Scenario

An ApplicationSet manages multiple Applications. An operations team wants to temporarily hold a different revision on one application while the template continues managing `project`, `destination`, and the remaining settings. Another tool needs to write an annotation carrying an incident ticket ID without the controller overwriting it.

If the entire spec is ignored, the system loses too much declarative control. If no exceptions exist, the controller overwrites necessary live changes. If broad update permissions are granted just so someone can edit one field, users can alter fields beyond their intended scope.

This lesson falls within the scope of DEVOPS_ARGO_CD: Git is the source of desired state, ApplicationSet generates Applications, and Argo CD reconciles workloads against Kubernetes. The goal is managing tightly scoped exceptions and restricting exactly which actors can edit fields, instead of letting multiple tools fight over the same field.

After this lesson, learners will be able to:

- Define a field ownership contract across templates, generators, operators, and external tools.
- Use `ignoreApplicationDifferences` with JSON Pointers or JQ expressions at specific scopes.
- Use `preservedFields` for appropriate metadata.
- Determine the controller's effective create/update/delete policy.
- Understand MergePatch limitations when exceptions reside inside lists.
- Distinguish field-retention mechanisms from RBAC and admission controls.
- Verify exceptions using canary/control cases and non-ignored updates.
- Close exceptions and bring final state back to the declarative source.

Examples and lab outcomes are expectations to verify against your environment's version. This lesson does not claim to have run commands on a specific cluster.

## 1. Start with a Field Ownership Contract

### 1.1. Every Field Should Have One Primary Responsible Actor

Example:

| Field | Primary Owner | Exceptions Allowed? | How It Ends |
|---|---|---|---|
| `spec.project` | Platform via template | Not self-editable by app teams | Platform change review |
| `spec.destination` | Platform via template/approved data | Per migration workflow | Update authoritative source |
| `spec.source.targetRevision` | Release workflow | Possible for a lab/hotfix app | Bring final revision into generator data |
| A ticket annotation | Operations tooling | Preserved by key | Remove ticket / close incident per owner |
| `spec.syncPolicy.automated.enabled` | Deployment policy | Temporarily pausable by scope | Restore and verify live state |
| `status` | Corresponding controllers | Not user configuration | Do not edit as desired spec |

The table must reflect your real system. Do not choose ignore rules simply because a field keeps appearing in diffs; understand why it differs and who owns the live value.

### 1.2. Three Separate Questions

~~~text
1. Does the controller overwrite the field during reconciliation?
2. Which actors have permission to submit changes to the field?
3. Which values are allowed and how are they audited?
~~~

Ignore rules primarily answer Question 1. RBAC, admission control, and Git workflows answer Questions 2 and 3.

A field retained by the controller does not mean everyone is permitted to edit it. Conversely, an un-ignored field is not sufficiently protected if authorized editors can trigger side effects before reconciliation reverts it.

## 2. Distinguishing Commonly Confused Mechanisms

| Mechanism | Scope |
|---|---|
| `ApplicationSet.spec.ignoreApplicationDifferences` | Differences between the parent's desired Application and the live Application |
| `ApplicationSet.spec.preservedFields` | Live annotation/label keys to preserve under its corresponding mechanism |
| `ApplicationSet.spec.syncPolicy.applicationsSync` | Types of operations the ApplicationSet controller may perform on children |
| `Application.spec.ignoreDifferences` | Differences between desired workload manifests and live workloads |
| `RespectIgnoreDifferences` | How sync handles ignored sections at the workload layer |
| Argo CD RBAC / Kubernetes RBAC | Who may invoke actions on resources/objects |
| Admission | Whether request content satisfies policy when submitted to Kubernetes |

Configuring `ignoreDifferences` inside a child Application does not stop the ApplicationSet from overwriting that Application's own revision. Conversely, `ignoreApplicationDifferences` does not stop Argo CD from modifying a Deployment.

Diff documentation covers the workload layer; ApplicationSet resource modification docs cover the child Application layer. [Diff customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/), [ApplicationSet modification control](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

## 3. ignoreApplicationDifferences Has Explicit Scope

### 3.1. Ignoring One Field of One Application

~~~yaml
spec:
  ignoreApplicationDifferences:
    - name: fields-canary
      jsonPointers:
        - /spec/source/targetRevision
~~~

This rule targets the Application named `fields-canary` within the parent's managed set. It is not a cluster-wide rule applying to every Application of that name across all systems.

If `name` is omitted, the rule can apply to all Applications managed by the parent depending on your version's behavior. Keep scope narrow when an exception belongs to a single application.

The rule does not modify live values itself; it alters how the controller treats that difference. The designated person or tool must still apply updates through an authorized path.

### 3.2. JSON Pointer Is a Path Within JSON

Examples:

~~~text
/spec/source/targetRevision
/spec/syncPolicy/automated/enabled
/metadata/annotations/ops.example.com~1ticket
~~~

In the annotation key `ops.example.com/ticket`, the slash inside the key is written as `~1`. Tilde characters are escaped as `~0` per JSON Pointer syntax.

Do not write:

~~~text
/metadata/annotations/ops.example.com/ticket
~~~

expecting it to match the same key. That path describes a different nested token structure.

JSON Pointer follows RFC 6901 rules, not filesystem paths or regex. [RFC 6901](https://www.rfc-editor.org/rfc/rfc6901).

### 3.3. Existing Fields, Removed Fields, and Parent Objects Differ

Ignoring `/spec/syncPolicy/automated/enabled` does not mean ignoring every change to `/spec/syncPolicy`.

If another tool deletes the entire `automated` object or adds another `syncOption`, a narrow rule may not cover that intent. Test both adding and deleting parent structures, not just toggling a boolean when the object already exists.

Do not widen the ignore rule to all of `syncPolicy` just to make every live change "stick." Fields like `prune`, `retry`, and `syncOptions` carry distinct impacts requiring review.

### 3.4. Ignore Is Not the Desired Value

A template targeting `main` paired with a revision ignore rule lets live state hold a hotfix. Preview output can still show `main` because that is what the template renders.

Therefore, reporting should capture:

~~~text
Desired template value:
  main

Field temporarily delegated to live:
  targetRevision of fields-canary

Approved live value:
  hotfix-lab

Owner and expiration:
  Recorded in the exception registry
~~~

Reading Git alone will not tell operators the full state of active exceptions.

## 4. Selecting Fields with JQ and List Limitations

### 4.1. JQ for Conditional Structures

For a multi-source Application:

~~~yaml
spec:
  sources:
    - repoURL: https://git.example.com/team/app.git
      path: chart
      targetRevision: main
    - repoURL: https://git.example.com/team/values.git
      ref: values
      targetRevision: main
~~~

A rule can target the `values` source's revision:

~~~yaml
spec:
  ignoreApplicationDifferences:
    - name: fields-canary
      jqPathExpressions:
        - '.spec.sources[] | select(.ref == "values").targetRevision'
~~~

The predicate must select the exact element. If multiple sources share the same `ref` or matching attribute, the rule becomes broader than intended.

If selecting by `repoURL` when an Application has multiple sources from the same repository, add further conditions or assign distinct identifiers. Never assume URLs are unique in every configuration.

### 4.2. Index-Based JSON Pointers on Lists Easily Shift Meaning

~~~text
/spec/sources/0/targetRevision
~~~

This path selects index `0`, not a source with a stable business identity. Reordering sources causes it to point to a different source.

JQ helps select by attribute, yet it does not eliminate all limitations of list patching.

### 4.3. MergePatch Can Replace the Entire List

ApplicationSet documentation notes that updates use MergePatch, where changing a list can replace the whole list. Thus, even if one `targetRevision` inside `sources` is ignored, a non-ignored change elsewhere in `sources` can reset that field back to the template.

Example:

~~~text
Live:
  app source revision = main
  values source revision = hotfix-values

Ignored:
  values source targetRevision

Parent updates:
  app source path or revision changes

Outcome to verify:
  The entire sources list may be replaced.
  hotfix-values may no longer be retained.
~~~

Do not treat such a rule as an independent per-element lock. RFC 7396 defines how JSON Merge Patch handles values and lists; Argo CD applies additional comparison and ignore logic, so verify exact behavior on your version. [RFC 7396](https://www.rfc-editor.org/rfc/rfc7396).

### 4.4. Minimum Test Cases for Lists

Include three cases:

1. Only the ignored field changes in live state.
2. A non-ignored field inside the same list element changes.
3. Another element in the same list changes, or the list is reordered.

If operational requirements demand preserving a field across any list edit and your release cannot guarantee it, change the ownership design or workflow rather than piling on more ignore expressions assuming the problem disappears.

## 5. preservedFields for Annotations and Labels

### 5.1. Configure by Metadata Key

~~~yaml
spec:
  preservedFields:
    annotations:
      - ops.example.com/ticket
    labels:
      - ops.example.com/maintenance
~~~

Keys here are raw annotation/label names without JSON Pointer escaping.

Preserved fields work well when an operational tool manages Application metadata—such as tickets or orchestration state—and the ApplicationSet must avoid overwriting those keys during reconciliation.

It is not a mechanism for retaining arbitrary spec fields. Do not put `/spec/source/targetRevision` under `annotations` expecting the same effect.

### 5.2. Does Not Auto-Create Values

Declaring a preserved key does not create that annotation or label automatically. If missing, the designated writer must supply the value per contract.

In the referenced `v3.6.0` implementation, the controller reads existing preserved values from the child and carries them into the metadata used for updates. Hence an existing live value can persist even if the template specifies a different value for that same key.

If the template needs to reclaim ownership, remove the preserved rule and verify live state after reconciliation. Editing the template's value for that key alone may not accomplish it.

### 5.3. Global Configurations Also Apply

The controller may configure global preserved annotations/labels, plus certain annotations handled specially. Reading a single parent's `preservedFields` is not enough to explain every live key that persists.

When investigating, inventory controller settings and release notes. Do not treat special refresh/notification annotations as representative of all metadata behavior.

### 5.4. Metadata Can Carry Authority

A `maintenance` label might be used by another system to skip rollouts, select clusters, or grant policy exceptions. In such cases, permission to edit that label carries real operational impact.

Do not assume annotations/labels are harmless just because they live outside `spec`. Protect keys carrying privilege, lifecycle, or routing meaning.

## 6. Restricting Edits via ApplicationSet Policy

### 6.1. Policy Controls the Controller, Not Users

| Effective Policy | Create Child | Update Child | Delete on Set Drift |
|---|---|---|---|
| `sync` | Yes | Yes | Yes |
| `create-only` | Yes | No | No |
| `create-update` | Yes | Yes | No |
| `create-delete` | Yes | No | Yes |

A parent's `applicationsSync` field takes effect depending on controller settings and release override rules. If a global policy is active without overrides enabled, do not assume the parent's field wins.

Check the effective policy before trusting a test claiming "ignore works." If the controller is blocked from all updates, a live field staying put does not prove the ignore rule is correct.

### 6.2. create-only Does Not Pause the Whole System

When the controller stops updating children:

- Existing Applications can still read sources.
- Child auto-sync can still operate.
- Authorized users can still run manual syncs.
- Already accepted operations still require assessment.
- Creation or deletion still depends on the selected policy.
- GC when the parent is deleted follows a separate lifecycle path.

Therefore, do not use `create-only` as a workload freeze button without checking the Application layer.

### 6.3. Do Not Use Global Policy for a Small Exception

Changing controller-wide policy affects every ApplicationSet in the installation. If you only need to keep a ticket or temporarily hold one child's revision, use an appropriately narrow mechanism.

Conversely, a system meant only to bootstrap initial Applications and hand management to another actor needs a clear ownership design rather than an ever-growing list of ignores.

## 7. Only RBAC and Admission Restrict Who Can Edit

### 7.1. Ignore Is Not a Field-Level ACL

An ignore rule on `revision` does not say "this user can only edit revision." Anyone holding `applications` `update` via the Argo CD API may be allowed to edit broad parts of the Application configuration depending on endpoints and constraints.

Resource/action/object RBAC is not a JSON field whitelist. The `update/*` action syntax in Argo CD relates to managed resources under fine-grained RBAC; it is not JSON Pointer syntax for `Application.spec`.

Check your exact Argo CD version to understand `update`, `sync`, `override`, `delete`, and related actions. [Argo CD RBAC](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/).

### 7.2. View/Sync-Only User Model

A Git-first design can grant view and sync rights within a scope while keeping spec changes inside reviewed PRs.

Illustrative policy snippet:

~~~csv
p, role:team-a-operator, applications, get, team-a/*, allow
p, role:team-a-operator, applications, sync, team-a/*, allow
g, academy:team-a, role:team-a-operator
~~~

This is not a complete RBAC setup. Effective permissions also involve baselines, other roles, groups, project roles, and version configurations. Absence of an `update` line here does not by itself prove a real user is denied `update`.

`sync` can also modify workloads depending on operations and configurations, including impacts needing review. Do not describe view/sync roles as read-only.

### 7.3. Direct Kubernetes Writes Are Another Entry Point

If users have a kubeconfig permitting them to patch Application CRs in the control namespace, lacking an Edit button in the UI does not close direct edits.

Kubernetes RBAC also typically restricts resource/verb/namespace rather than individual content fields. When an actor should edit only certain fields, design an intermediary API or admission policy alongside real permission tests.

### 7.4. Admission Must Inspect oldObject, object, and Writer Identity

A content policy can verify that for specific actors, only delegated fields changed while `project`, `source`, and `destination` remain unchanged or within an allowlist.

Implement this accurately against your cluster's schema, version, and request types. The controller updating a child and a user updating a child may carry different Kubernetes identities; the Argo CD API server may submit requests under its own service account rather than the end user's username at the Kubernetes layer.

Thus, do not assume admission always sees the Git author or Argo CD user directly. Never trust a writer-supplied `updated-by` annotation as identity proof.

Policies also require matching bindings to actually enforce. [Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/).

## 8. Lab: One Revision Exception and One Preserved Metadata Key

### 8.1. Preparation

Use a dedicated Argo CD lab, Kubernetes context `platform-lab`, and Argo CD context `lab`. Example CRs reside in namespace `argocd`.

Prepare:

- A real repository replacing example URLs.
- Two revisions, `main` and `hotfix-lab`, both containing `demo/config` with a harmless ConfigMap.
- AppProject `field-lab` allowing the source, cluster, and namespaces `field-canary`/`field-control`.
- Pre-created namespaces by the platform if you later test workload sync.
- Controller permitting child updates.
- No other global rules masking tested fields.
- No identically named children from another parent.

The lab disables auto-sync and does not require syncing workloads to verify field ownership. This prevents test revisions from causing runtime side effects.

### 8.2. Sample Parent

Save `field-contract-lab.yaml`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: field-contract-lab
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - list:
        elements:
          - member: canary
            targetNamespace: field-canary
          - member: control
            targetNamespace: field-control
  ignoreApplicationDifferences:
    - name: fields-canary
      jsonPointers:
        - /spec/source/targetRevision
  preservedFields:
    annotations:
      - ops.example.com/ticket
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: 'fields-{{.member}}'
      labels:
        app.kubernetes.io/part-of: field-contract-lab
      annotations:
        lab.example.com/template-generation: v1
    spec:
      project: field-lab
      source:
        repoURL: https://github.com/example/field-lab.git
        targetRevision: main
        path: demo/config
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{.targetNamespace}}'
~~~

Lab project, source, and destinations must be properly prepared. Do not use a placeholder repository and mistake a source error for an ignore error.

The revision rule targets only `canary`. The preserved annotation is a parent-wide metadata option lacking a `name` scope in this `preservedFields` structure; if you want a metadata exception for one child only, use a `name`-scoped ignore rule by design.

### 8.3. Preview and Apply

~~~bash
argocd appset generate field-contract-lab.yaml --argocd-context lab -o yaml

kubectl --context platform-lab apply -f field-contract-lab.yaml

kubectl --context platform-lab -n argocd get applications -l app.kubernetes.io/part-of=field-contract-lab -o yaml
~~~

Expect both children—`fields-canary` and `fields-control`—at revision `main`. The `ticket` annotation does not appear automatically merely because `preservedFields` is declared.

Inspect owner references to confirm the right parent. Preview describes generated Applications; it does not display live exceptions currently retained.

### 8.4. Change Revision on Both Children

In Bash:

~~~bash
kubectl --context platform-lab -n argocd patch application fields-canary --type merge -p '{"spec":{"source":{"targetRevision":"hotfix-lab"}}}'

kubectl --context platform-lab -n argocd patch application fields-control --type merge -p '{"spec":{"source":{"targetRevision":"hotfix-lab"}}}'
~~~

This uses authorized lab credentials; it is not a recommendation to grant broad update access to production users.

Read back immediately to confirm the patches landed. Then trigger/observe reconciliation per your version's mechanism:

~~~bash
kubectl --context platform-lab -n argocd annotate applicationset field-contract-lab argocd.argoproj.io/application-set-refresh=true --overwrite
~~~

Expected state after controller processing:

~~~text
fields-canary: hotfix-lab is retained per rule.
fields-control: reverts to main because no matching rule applies.
~~~

If both retain `hotfix-lab`, inspect update policy, global ignores, and controller before calling the test successful. If both revert to `main`, check `name`, path, live rule, and version.

### 8.5. Write the Preserved Annotation

~~~bash
kubectl --context platform-lab -n argocd annotate application fields-canary ops.example.com/ticket=INC-LAB-42 --overwrite
~~~

Bump `template-generation` in the parent from `v1` to `v2`, preview, and re-apply the parent. This introduces a non-ignored change to prove the controller still updates children.

Expected results:

| Child / Field | Outcome |
|---|---|
| `fields-canary` revision | Remains `hotfix-lab` per exception |
| `fields-control` revision | `main` |
| `template-generation` on both children | `v2` |
| `canary` ticket | `INC-LAB-42` preserved |
| `control` ticket | Absent if never written |

This test is stronger than reading children immediately after annotating because a template change forces an observed update cycle.

### 8.6. Test Edit Permissions as a Separate Measurement

Using an Argo CD session for a member restricted to view/sync by design:

~~~bash
argocd account get-user-info --argocd-context team-a-member -o yaml

argocd account can-i update applications 'field-lab/fields-canary' --argocd-context team-a-member
~~~

Expect `no` (deny) only when effective permissions are actually configured that way. Ignore rules do not decide `can-i` results.

If you need to prove API endpoints or direct Kubernetes writes, run dedicated lab tests with the exact identity and policy. Do not conclude from one `can-i` command that every write path is closed.

### 8.7. Close the Revision Exception

Choose a clear end state:

- To return to `main`: keep template at `main` and remove the ignore rule after assessing impact.
- To keep the hotfix permanently: represent that revision in generator data or the template properly before removing the rule.

For the lab's return to `main`, remove the revision rule from the parent, apply, refresh, and re-read the child. Expect `fields-canary` to revert to `main` when updates are permitted.

Do not remove a rule on a production auto-sync app without assessing the resulting rollout. The main lab leaves auto-sync off so only spec is checked.

### 8.8. Close Preserved Metadata

Decide whether the `ticket` should stay and who owns it going forward. If the template should reclaim ownership of the key, update the contract, remove the preserved rule, and verify reconciliation.

Do not assume editing the ticket value in the template overwrites live state while preservation remains active. Check generated output and live state to see which source wins.

When cleaning up the lab, inventory parent, children, and finalizers first; `preserve: true` is not permission to delete shared namespaces. If you only tested child CRs without syncing workloads, note that clearly.

## 9. Managing Auto-Sync Exceptions

An auto-sync exception needs to be more specific than "allow turning sync off."

For releases supporting the `enabled` field:

~~~yaml
spec:
  ignoreApplicationDifferences:
    - name: fields-canary
      jsonPointers:
        - /spec/syncPolicy/automated/enabled
~~~

Check:

~~~text
Does the automated object already exist?
Does the tool toggle enabled or delete the entire object?
Is enabled: false supported by the CRD/controller version?
Do parent/global policies interfere?
Do running operations require separate handling?
Is manual sync still permitted?
How long does the exception last?
~~~

`enabled: null` or an empty `automated` object can mean enabling auto-sync under documented semantics. Do not treat `null` as a guaranteed synonym for `false`. [Automated sync policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

If an older release lacks `enabled`, choose a release-appropriate workflow rather than injecting an unsupported field and ignoring warnings.

Do not ignore all of `syncPolicy` when you only need one toggle. A broad scope can strip management from `prune`, `retry`, or `syncOptions`.

## 10. Designing Policies for Multiple Teams

### 10.1. Keep Boundary Fields with the Platform

Fields such as `project`, `destination.server`, repositories, and credential sources generally need platform ownership or an approved release workflow.

Do not place them in broad ignores for app teams to self-edit while still claiming the system is constrained by the template. Once delegated to live state, the template is no longer the sole guardrail.

### 10.2. Distinguish Business Parameters from Operational Exceptions

An environment-specific revision is a routine release need and belongs in reviewed generator parameters. A temporary hotfix during an incident justifies a time-bound exception.

If the same exception keeps getting renewed, the data model is failing to express real needs. Move the variance into declarative sources instead of turning live state into a second hidden source of truth.

### 10.3. Restrict Who Can Edit Ignore Rules Themselves

Anyone who can edit the parent or the Git source containing rules can broaden exceptions. Consequently, ApplicationSet permissions and Git reviews form part of the security boundary.

Do not restrict users from patching children while letting those same users merge a `/spec` ignore rule applying to the entire fleet.

## 11. Observing Ignored Fields

Ignored does not mean unmonitored. Generate periodic or event-driven reports on:

- Live fields differing from the template intentionally.
- Current values and responsible owners.
- Expired exceptions.
- Apps no longer matching a rule's `name`.
- Broad rules lacking justification.
- Recreated children that lost prior live exception values.
- List changes that could reset exceptions.
- Competing writers contesting the same field.

A dashboard showing only "ApplicationSet has no errors" hides live revisions drifting from Git. Operational evidence must surface delegated fields.

Do not ignore differences indiscriminately just to turn statuses "green" without explicit owners and rationale.

## 12. Diagnosing Unexpected Rule Behavior

| Symptom | What to Check |
|---|---|
| Field still gets overwritten | Rule `name`/path, `source` vs `sources`, parent structure, version |
| Field not overwritten despite broken rule | Controller blocked from updating, global ignore/preserve, reconcile errors |
| Metadata keeps old value | Preserved key has live precedence, global config |
| Template edited yet child unchanged | Ignore rule, `create-only`/`create-delete` policy, generator override |
| JQ rule has no effect | Does selector match right element, does key exist |
| Changing one source drops another's exception | MergePatch replacing list |
| Reordering list changes selected field | Index-based JSON Pointer or unstable predicate |
| User edits outside delegated fields | Ignore is not an ACL; check RBAC/admission or intermediary API |
| User blocked despite ignored field | API/Kubernetes permissions, project, or admission denying write |
| Auto-sync turns back on | Parent owns field or narrow rule missed the mutation |
| Deleting/recreating child loses exception | Live exception wasn't in initial declarative data |
| Parent rule reverts to old config | Parent managed by another GitOps/Helm/operator source |

To investigate, collect three snapshots: parent/generator source at the specific revision, `generate` output, and live Application.

If controller patch debugging is needed, use log levels per environment policy while protecting sensitive spec/template data. Do not enable global debug logging just to test one metadata key without assessing scope.

## 13. Test Cases to Maintain Alongside Configuration

| Case | Purpose |
|---|---|
| Canary ignored, control un-ignored | Prove `name` scoping |
| Update a non-ignored field | Prove controller still updates |
| Missing field and add/remove parent object | Prove structural accuracy of rule |
| Annotation containing slashes | Verify JSON Pointer escaping |
| Unset preserved key | Prove rule does not auto-create values |
| Preserved live key differs from template | Verify release-specific source precedence |
| Another field in list changes | Verify MergePatch limitation |
| Global policy differs from parent policy | Confirm effective policy |
| User without `update` permission | Separate ACL from ignore |
| User with direct Kubernetes write | Evaluate alternative write paths |
| Child recreated in lab | Observe initial values and how exceptions reset/recover |
| Remove rule | Prove ownership returns to declarative source |

Tests should focus on boundary behavior rather than echoing YAML line by line. Reading immediately after a patch is insufficient to prove a change survives reconciliation.

## 14. Exception Record and Change Closure

Template:

~~~text
ApplicationSet:
Application:
Field or metadata key:
Mechanism: ignore / preserved / other management policy

Reason:
Owner of live value:
Authorized editor identity:
Allowed values:
Permission control source:
Expiration:
Parent/generator revision:

Evidence:
  Template value:
  Live value:
  Canary/control:
  Reconcile updates other fields:
  List case if applicable:
  Edit-permission check:
  Unverified aspects:

Closure:
  Final state pushed to source:
  Rule narrowed/removed:
  Live state verified:
  Related workloads/operations:
~~~

Before removing an exception, evaluate the impact of the field snapping back to the template. For revisions or auto-sync, impacts can reach workloads; for coordination metadata, other systems may react.

Reverting a rule does not roll back altered data or halt a running operation. Verify final outcomes at the appropriate layer.

## 15. Self-Check Questions

1. Does `ignoreApplicationDifferences` automatically grant `update` permission?
2. Can a non-ignored field still be edited temporarily by an authorized user?
3. When should you use `preservedFields` instead of ignoring a spec field?
4. How is an annotation key containing a slash written in JSON Pointer?
5. Is a non-existent preserved key automatically created?
6. Why might changing a template's value for a preserved key fail to update live state?
7. Does `create-only` stop workload auto-sync?
8. Why include an un-ignored control Application in the lab?
9. What limitation applies to a revision inside a `sources` list?
10. How can omitting `name` widen an ignore rule's scope?
11. Is the `applications update` permission a per-JSON-field ACL?
12. Does Kubernetes admission always see the Git author's username directly?
13. What design problem does a repeatedly renewed long-term exception indicate?
14. What must be checked when closing an auto-sync or revision exception?

The lab meets its goal when learners assign clear owners per field, prove narrow exceptions survive reconciliation, and test edit permissions through an independent mechanism.

## Reference Documentation

Ignore, preserve, and policy behaviors must be verified against your exact release, CRDs, and controller settings. Never extrapolate from one metadata test to all spec fields or list structures.

- [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/)
- [ApplicationSet specification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/applicationset-specification/)
- [Argo CD RBAC](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/)
- [Diff customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/) and [automated sync](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)
- [Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/)
- [RFC 6901 JSON Pointer](https://www.rfc-editor.org/rfc/rfc6901) and [RFC 7396 JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396)
