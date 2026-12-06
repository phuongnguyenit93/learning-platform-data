# Configuring ignoreDifferences with JSON Pointers or JQ Expressions

A resource may differ from Git because another controller is authorized to modify part of its configuration. For example, HPA controls replica count, a webhook injects an init container, or a controller updates a checksum. When that difference is intentional, Argo CD can be configured to ignore the exact field during comparison.

`ignoreDifferences` should reflect a well-understood management boundary. It does not fix invalid manifests, grant permissions to other controllers, or by itself prevent future syncs from overwriting the ignored field.

This lesson walks through selecting resources, writing accurate JSON Pointers / JQ expressions, and verifying rules against both permitted changes and changes that must still be detected.

## 1. Understanding Where the Rule Takes Effect

The comparison can be visualized as:

~~~mermaid
flowchart LR
    A["Desired manifests"] --> C["Normalize per diff configuration"]
    B["Live resource"] --> C
    C --> D["Compare remainder"]
    D --> E["Sync status and diff"]
    A --> F["Sync per policy and sync options"]
    B --> F
~~~

When ignoring a path, Argo CD excludes that difference from diff calculation per the configuration. It does not delete the corresponding field from the live resource just because the rule lists that path.

For example, Git specifies `replicas: 2`, and HPA scaled live to `5`. If only replicas differ and an appropriate rule applies, comparison may not treat that difference as drift. If the image changes unintentionally, the image must still be compared.

Argo CD lets you select paths via `jsonPointers`, `jqPathExpressions`, or by field manager. This lesson focuses on the two path-selection approaches; see [Diff Customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/).

## 2. Select the Right Resource Before Selecting the Field

An Application-level rule:

~~~yaml
spec:
  ignoreDifferences:
    - group: apps
      kind: Deployment
      name: orders-api
      namespace: orders-dev
      jsonPointers:
        - /spec/replicas
~~~

The first four fields define scope:

| Field | Meaning |
| --- | --- |
| `group` | API group, without version |
| `kind` | Resource kind |
| `name` | Specific resource name when narrowing scope |
| `namespace` | Resource namespace when narrowing scope |

For an `apps/v1` Deployment, use `group: apps`, not `group: apps/v1`. For core APIs like ConfigMap, specify `group: ""`.

`namespace` in the rule is the workload's namespace, not the namespace holding the Application. If an Application in `argocd` manages a Deployment in `orders-dev`, the rule must match `orders-dev`.

If you omit `name` and `namespace`, the rule can apply to multiple resources of the same group/kind in the Application. That should be intentional. Do not start with `group: '*'`, `kind: '*'` just to be sure the rule takes effect.

Read the identity from rendered manifests and live state. If Kustomize adds a prefix or Helm derives names from the release name, the name in the source file may not be the final resource name.

## 3. JSON Pointer Suits Fixed Structural Paths

A JSON Pointer traverses from the root of the object using `/`-separated tokens:

~~~text
/spec/replicas
/metadata/annotations/platform.example.com~1runtime-id
/data/RUNTIME_CHECKSUM
~~~

This is not kubectl JSONPath, and it is not a JSON Patch containing `op`, `path`, `value`. In `jsonPointers`, you only declare path strings.

Example ignoring a ConfigMap key:

~~~yaml
spec:
  ignoreDifferences:
    - group: ""
      kind: ConfigMap
      name: orders-runtime
      namespace: orders-dev
      jsonPointers:
        - /data/RUNTIME_CHECKSUM
~~~

This rule does not ignore all of `data`. Other keys, such as `BUSINESS_MESSAGE`, are still compared.

JSON Pointer can use array indices, e.g., `/spec/template/spec/containers/0/image`. However, an index is positional, not a container name. If container order changes, the rule can affect the wrong object. For lists whose elements have content-based identity, consider JQ.

The standard syntax is defined in [RFC 6901 — JSON Pointer](https://datatracker.ietf.org/doc/html/rfc6901).

## 4. Escaping `/` and `~` in Key Names

An annotation named:

~~~yaml
metadata:
  annotations:
    platform.example.com/runtime-id: "instance-42"
~~~

Correct path:

~~~yaml
jsonPointers:
  - /metadata/annotations/platform.example.com~1runtime-id
~~~

`platform.example.com/runtime-id` is a single key name. The `/` inside the key must be written as `~1` so it is not interpreted as stepping into a child object.

Rules:

| Character in Key Name | Representation in JSON Pointer Token |
| --- | --- |
| `/` | `~1` |
| `~` | `~0` |

For example, the key `a~b/c` becomes token `a~0b~1c`.

Do not replace every `/` in the path with `~1`. The `/` delimiters separating object levels stay as-is; escape only characters inside a single key name.

A malformed path may fail to match the intended field. Before widening ignore scope, verify escaping and resource names.

## 5. JQ Selects List Elements by Content

Suppose a webhook injects init container `platform-bootstrap`. A rule can select by name:

~~~yaml
spec:
  ignoreDifferences:
    - group: apps
      kind: Deployment
      name: orders-api
      namespace: orders-dev
      jqPathExpressions:
        - >-
          .spec.template.spec.initContainers[]?
          | select(.name == "platform-bootstrap")
~~~

The expression iterates through init containers and selects the element with the exact name. `[]?` handles cases where the list is absent using optional iteration syntax.

The rule above selects **the entire init container object**. Any differences inside that element—including `image`, `command`, `env`, and `securityContext`—can fall under the ignored scope. Use this only when that entire element is the unit delegated to the other controller.

If only the image of an init container that already exists on both sides is owned by another controller, you can narrow it:

~~~yaml
jqPathExpressions:
  - >-
    .spec.template.spec.initContainers[]?
    | select(.name == "platform-bootstrap")
    | .image
~~~

The two rules are not equivalent. Ignoring a single field may not mask the appearance of an entire new object present only in live.

Do not use `.spec.template.spec.initContainers` if the goal is only one init container. That rule ignores the entire list, including elements managed by the application team.

## 6. Selecting Env Vars or Webhooks by Identity

Example ignoring an environment variable injected into the `api` container specifically:

~~~yaml
jqPathExpressions:
  - >-
    .spec.template.spec.containers[]?
    | select(.name == "api")
    | .env[]?
    | select(.name == "PLATFORM_INSTANCE_ID")
~~~

The expression selects the whole env entry with that name, without ignoring remaining variables or other containers.

If a webhook controller updates `caBundle` in a webhook configuration, you can select the element by name and then its field:

~~~yaml
spec:
  ignoreDifferences:
    - group: admissionregistration.k8s.io
      kind: MutatingWebhookConfiguration
      name: platform-injector
      jqPathExpressions:
        - >-
          .webhooks[]?
          | select(.name == "inject.platform.example.com")
          | .clientConfig.caBundle
~~~

This object is cluster-scoped, so the example omits `namespace`. The rule targets one webhook and one field rather than the entire `webhooks` list.

JQ in `jqPathExpressions` must be an expression selecting locations to ignore. Do not treat it as an arbitrary program to synthesize a new manifest. Concepts of iteration, pipes, and `select` are covered in the [jq manual](https://jqlang.org/manual/).

Argo CD evaluates expressions through its own implementation. Testing syntax locally with `jq` helps verify which element gets selected, but final verification is the diff produced by the actual Argo CD version.

## 7. Testing JQ Using an Expression File

To avoid escaping mistakes across YAML, shell, and JQ, create a file `ignore-preview.jq`:

~~~jq
.spec.template.spec.initContainers[]?
| select(.name == "platform-bootstrap")
~~~

With an existing lab Deployment:

~~~powershell
kubectl -n orders-dev get deployment orders-api -o json | jq -f ./ignore-preview.jq
~~~

This command only prints the selected element. It does not update the Deployment and does not activate the rule in Argo CD.

Test at least three scenarios:

1. List has the element with the matching name: only that element is selected.
2. List order changes: the right name is still selected.
3. List lacks that element: no other element is selected by mistake.

You can create a local JSON fixture instead of reading a live workload:

~~~json
{
  "spec": {
    "template": {
      "spec": {
        "initContainers": [
          {
            "name": "platform-bootstrap",
            "image": "registry.example.com/bootstrap:1.0.0"
          },
          {
            "name": "app-migration",
            "image": "registry.example.com/migration:2.0.0"
          }
        ]
      }
    }
  }
}
~~~

Save it as `deployment-fixture.json` and run:

~~~powershell
jq -f ./ignore-preview.jq ./deployment-fixture.json
~~~

This is a fixture for filter testing, not a full Deployment to apply. Swap the order of the two elements and confirm selection still works. Then compare it with an index-based JSON Pointer to see the difference.

## 8. ignoreDifferences Only Controls Diff by Default

This is a critical boundary:

~~~yaml
spec:
  ignoreDifferences:
    - group: apps
      kind: Deployment
      name: orders-api
      namespace: orders-dev
      jsonPointers:
        - /spec/replicas
~~~

The rule can change the comparison status. Yet during a default sync, desired state is still applied according to the active sync mechanism. A field ignored in the diff may still be overwritten when the resource is synced for another reason.

For example, live replicas are `5` due to HPA. You change the image in Git and sync. A diff rule alone is not enough to conclude replicas will always stay `5` across all apply modes.

If Argo CD needs to honor the rule during the sync step, declare:

~~~yaml
spec:
  ignoreDifferences:
    - group: apps
      kind: Deployment
      name: orders-api
      namespace: orders-dev
      jsonPointers:
        - /spec/replicas

  syncPolicy:
    syncOptions:
      - RespectIgnoreDifferences=true
~~~

This option prepares desired state using the rule prior to apply. It applies when the live resource already exists; on initial creation with no live object, desired is applied as declared. See [Respect ignore differences configs](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#respect-ignore-differences-configs).

This option does not grant Kubernetes ownership to HPA, operators, or other users. Design both the manifest sources and field assignments. For HPA, also evaluate whether `replicas` should be omitted from the configuration source altogether.

## 9. Other Mechanisms with Similar-Sounding Names

| Mechanism | Primary Problem Addressed |
| --- | --- |
| `ignoreDifferences` | Excludes certain differences from comparison |
| `RespectIgnoreDifferences=true` | Applies ignore configuration during sync under supported conditions |
| `ignoreResourceUpdates` | Reduces updates that trigger reconciliation per configuration |
| `managedFieldsManagers` | Selects fields by manager in `managedFields` |
| Excluding/ignoring a resource type | Changes resource tracking or management scope per configuration |
| Removing a field from Git | Changes the desired configuration the source is responsible for |

Do not use diff rules in place of all the mechanisms above. A field that produces no diff does not mean reconciliation events stop or that it cannot affect health.

Argo CD has configuration linking certain system-level `ignoreDifferences` with ignoring resource updates; read the installation's actual configuration rather than assuming they are completely independent or always identical. See [Reconcile Optimization](https://argo-cd.readthedocs.io/en/stable/operator-manual/reconcile/).

This lesson does not use manager wildcards as a shortcut for all paths. One manager may own more fields than you intend to ignore; inspect actual `managedFields` if choosing that approach.

## 10. Prefer Application Scope Before Expanding System-Wide

Rules in `spec.ignoreDifferences` are limited to the Application's resources. This is usually the easiest scope to test and review when the cause pertains to a single application.

System-wide rules live in `argocd-cm` and can affect every Application matching the group/kind. Example:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
data:
  resource.customizations.ignoreDifferences.admissionregistration.k8s.io_MutatingWebhookConfiguration: |
    jqPathExpressions:
      - '.webhooks[]? | select(.name == "inject.platform.example.com") | .clientConfig.caBundle'
~~~

This snippet illustrates configuration to merge into the existing ConfigMap, not a file replacing the entire installation settings.

Even though the expression selects one webhook name, the configuration scope remains system-wide for that kind. Promote a rule here only when the common cause, owner, and regression checks are clear.

Inspect rules at multiple levels when investigating: an Application rule may have been removed while a system rule still exists and keeps hiding a difference.

Some versions also support resource-level ignore configuration via annotations with their own syntax scope. Do not copy a JQ expression verbatim into a mechanism that only supports JSON Pointers; check schema and documentation for your exact version before use.

## 11. Keep Expressions Narrow and Fast

A rule should answer:

- Who is responsible for this field?
- Why do desired and live differ?
- Exactly which resource and element are selected?
- Does the rule mask images, permissions, endpoints, or data requiring control?
- What evidence shows other fields are still detected?

Unsuitable example for a single `replicas` difference:

~~~yaml
jsonPointers:
  - /spec
~~~

That rule ignores the entire functional configuration of the resource, going far beyond the original intent.

Similarly, `.spec.template.spec.containers[]?` selects every container. Even a missing `select` or wrong name can widen the scope.

Argo CD bounds JQ evaluation time; current documentation notes a default of one second and the `ignore.normalizer.jq.timeout` setting in `argocd-cmd-params-cm`. Before increasing the timeout, narrow the resource and expression and avoid unnecessary recursive traversal. Refer to [JQ expression timeout](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/#jq-path-expression-timeout).

Increasing the timeout is an operational choice affecting processing resources, not a required step for simple expressions in this lesson.

## 12. Lab: JSON Pointer Using a ConfigMap

Lab repository contains:

~~~text
runtime-config/
└── ignore-lab/
    └── configmap.yaml
~~~

`configmap.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: ignore-demo
data:
  BUSINESS_MESSAGE: from-git-v1
  RUNTIME_CHECKSUM: init-0
~~~

Application:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: ignore-lab
  namespace: argocd
spec:
  project: labs
  source:
    repoURL: https://git.example.com/labs/runtime-config.git
    targetRevision: main
    path: ignore-lab

  destination:
    server: https://kubernetes.default.svc
    namespace: ignore-lab

  ignoreDifferences:
    - group: ""
      kind: ConfigMap
      name: ignore-demo
      namespace: ignore-lab
      jsonPointers:
        - /data/RUNTIME_CHECKSUM
~~~

Replace the URL, prepare the project allowing the source/destination/ConfigMap, and create the lab namespace. The manifest omits auto-sync and also omits `RespectIgnoreDifferences` to separate comparison from sync behavior.

Create and sync the baseline in the lab, then edit live:

~~~powershell
kubectl -n ignore-lab edit configmap ignore-demo
~~~

Change only `RUNTIME_CHECKSUM` to `runtime-99`. This manual edit simulates a field managed by another controller; the lab does not deploy an actual checksum controller.

Inspect:

~~~powershell
argocd app get ignore-lab --refresh
argocd app diff ignore-lab
kubectl -n ignore-lab get configmap ignore-demo -o yaml
~~~

If only the checksum differs and the rule matches, that difference should not mark the resource `OutOfSync`. The live value remains `runtime-99`; the rule neither deletes it nor puts it into Git.

Next, edit live `BUSINESS_MESSAGE` to `unexpected-live`. Refresh and check the diff: the business change must still be detected. If not, investigate broader rules or system settings before marking the lab complete.

## 13. Verifying the Difference Between Diff and Sync

Once comparison behavior is clear:

1. Keep live checksum at `runtime-99`.
2. In Git, change `BUSINESS_MESSAGE` to `from-git-v2`.
3. Refresh and view the diff to confirm only the business change appears.
4. Perform the approved lab sync.
5. Read both data fields back and record the outcome.

Without `RespectIgnoreDifferences`, the checksum may be re-applied from desired during a sync. Observe actual behavior per your version and apply mode; do not deduce from a field being hidden in the diff that it is guaranteed to be preserved.

Next, add to the authoritative Application source:

~~~yaml
syncPolicy:
  syncOptions:
    - RespectIgnoreDifferences=true
~~~

Restore the live checksum if needed, make a new business change in Git, and sync again. Verify the existing checksum is preserved per the rule while `BUSINESS_MESSAGE` is updated.

This applies to an existing resource. On initial creation, there is no live field to preserve; the `init-0` value in the manifest can still be created.

Do not turn on auto-sync just to prove the option works. Testing each operation individually helps isolate the cause of each result.

## 14. Lab: JQ and Scope Verification

Use a fixture or lab Deployment with two init containers:

- `platform-bootstrap` is delegated to a platform controller.
- `app-migration` is managed by the application team.

Perform:

1. Write JQ selecting `platform-bootstrap` accurately and preview with the filter file.
2. Reorder `initContainers` and confirm the right element is still selected.
3. Try a nonexistent name and confirm nothing is selected by mistake.
4. If creating the rule in the Application, specify exact `name`/`namespace`.
5. Change a field on the ignored element in the live lab and check the diff.
6. Change a corresponding field on `app-migration` and confirm the diff still detects it.
7. Narrow down to `.image` if management authority covers only the image and both sides match in structure.

Do not apply an incomplete JSON fixture lacking full Kubernetes structure. If using a real workload, prepare complete manifests, valid images, and a dedicated lab environment scope.

The negative check in step 6 is just as important as "no diff" in step 5. It proves the rule did not mask parts the application team still needs to control.

## 15. Troubleshooting Rules That Do Not Behave as Expected

| Observation | What to Check |
| --- | --- |
| Field still appears in diff | Does the rule match the rendered group, kind, name, and namespace? |
| Annotation with `/` still differs | Was `~1` used in the right JSON Pointer token? |
| JQ selects nothing | Are element name, path, and live/desired structure accurate? |
| Rule selects wrong container after reorder | Is a fixed index being used instead of selecting by name? |
| Entire list disappears from diff | Is the expression selecting the list or matching too broadly? |
| Field creates no diff yet changes after sync | Is `RespectIgnoreDifferences` enabled and did the live resource exist? |
| Removing Application rule still leaves no diff | Is there a system rule, annotation, or other normalization? |
| JQ reports timeout | Is there a broad selector or expensive expression? |
| Application is Synced yet health fails | Diff and health are two separate questions |
| Hard refresh does not revert ignored drift | Refresh still applies the active diff configuration |

Collect desired manifests and live objects along with the revision, and inspect conditions/normalizer errors. Do not edit multiple rules at once and only look at the overall status.

For sensitive data, share only the fields needed for investigation after redacting secrets. An ignore expression does not remove the underlying data from Kubernetes read permissions or all other outputs.

## 16. Recording Management Boundaries and Reviewing Rules

A rule should be stored alongside an explanation in the configuration source or operational record:

~~~text
Application:
Resource group/kind/name/namespace:
Ignored path or JQ expression:
Selected field/item:
Field owner:
Reason desired differs from live:
Diff-only or respected during sync:
First-create behavior:
Positive verification:
Negative verification:
Version/configuration tested:
Review condition or removal plan:
~~~

When an injecting controller changes its structure, a chart renames a resource, or an app adds a new container, re-check the rule. A rule that used to be accurate can become mismatched or overly broad after source changes.

This lesson meets its goal when you can write a rule targeting the exact field or element, explain its impact on diff and sync, and prove that an out-of-scope change is still detected by Argo CD.
