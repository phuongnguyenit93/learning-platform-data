# Identifying Mutations from the API Server, Admission Webhooks, or Other Controllers

Live Kubernetes resources often contain more fields than manifests rendered from Git. Some come from API server defaults or normalization, some are mutated during admission when receiving the request, and others are reconciled by controllers after the resource is stored. To handle drift properly, you must determine where the mutation occurred and who owns the field, rather than repeatedly re-syncing or ignoring the entire diff.

This lesson belongs to the **Reconciliation and Drift** chapter of the **DEVOPS_ARGO_CD** module, focusing on how to gather evidence, distinguish layers of mutation, and choose how to coordinate with Argo CD. The goal is to explain why a field differs between desired manifests and live state.

## 1. Three Mutation Layers to Distinguish

| Layer | Typical Timing | Examples | Evidence to Look For |
|---|---|---|---|
| API server and schema | When processing requests, converting, or returning data | Defaults, value normalization, dropping unknown fields | Schema, API docs, server responses, and dry-run |
| Admission mutating webhook | In the request path prior to persistence | Adding labels, security context, or sidecars | Webhook rules/selectors, audit annotations, and admission patches |
| Other controllers | After observing an existing resource | HPA changing replicas, operators updating status/child resources | Managed fields, controller status, events, logs, and audit |

This is an investigative taxonomy. One system can combine all three: a webhook adds a container, the API server adds defaults to that container, and a controller subsequently updates workload status.

Argo CD can report `OutOfSync` right after a successful sync when live is mutated or desired fields are not stored as expected. This does not by itself prove manual user intervention. [Argo CD Diff Customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/).

## 2. Tracing the Path of a Manifest

```mermaid
sequenceDiagram
    participant G as Git and render tool
    participant A as Argo CD
    participant K as Kubernetes API server
    participant W as Admission webhook
    participant C as Other controller
    G->>A: Desired manifest
    A->>K: Create or update request
    K->>W: Admission when request is in scope
    W-->>K: Allow, possibly with mutations
    K-->>A: Request processing result
    K-->>C: Resource observed
    C->>K: Update via its own control loop
    A->>K: Observe live for reconciliation
```

The diagram is a logical model and does not depict every internal step or detailed defaulting order of each API. The key point is that there are two distinct timings:

- Changes already present in the response of the server-processed request.
- Changes appearing via a subsequent update request afterward.

Observing timing helps form hypotheses, but additional evidence is required to pinpoint a specific component.

## 3. API Server Mutations: Defaulting, Normalization, and Schema

### Defaulting and System-Allocated Data

A manifest may omit fields that have default values. The live object may contain additional values after API processing. For example, a Deployment receives a default strategy, and a Service may receive system-allocated addresses.

Not every live field added needs to be copied back to Git. UIDs, `resourceVersion`, and operational data do not play the same role as user-managed configuration. Similarly, a system-allocated address should be evaluated against the API contract rather than hard-coded solely to make two YAML outputs look identical.

Argo CD does not compare YAML byte-for-byte; it has diffing and normalization engines. However, do not assume every representation difference is handled automatically across all resource types or versions.

### Value Normalization

The same quantity can be represented differently, such as CPU `1000m` versus `1`. For Kubernetes structures inside Custom Resources, schema information or normalization behavior can affect comparison.

Distinguish:

```text
Different representation of the same quantity
    versus
Different configuration value or meaningful unit difference
```

Check data types and schemas before concluding. Do not arbitrarily sort every list or convert every scalar to a string just to make diffs disappear; command arg order and numeric/boolean types can affect runtime behavior.

### Fields Dropped from Stored Data

Suppose Git creates a Custom Resource containing:

```yaml
spec:
  mode: safe
  debugMode: true
```

If the CRD schema does not declare `debugMode` and does not allow preserving unknown fields on that branch, the field may be pruned; depending on the code path and validation mode, the request might also be rejected before storage. For CRDs with structural schemas, undeclared fields are subject to pruning by default except in explicitly preserved subtrees. [CRD field pruning](https://kubernetes.io/docs/tasks/extend-kubernetes/custom-resources/custom-resource-definitions/#field-pruning).

The symptom is that desired contains the field, yet reading live back shows the field absent. Re-syncing the same manifest will not expand the schema. The fix is to correct the field name, use a compatible API/chart, or upgrade the CRD as planned; do not use `ignoreDifferences` to hide configuration that was never stored.

## 4. Admission Webhooks: Mutation During Request Handling

Admission participates in API request processing after relevant authentication and authorization steps, before data is persisted. Distinguish:

- **Mutating admission** can modify the object.
- **Validating admission** inspects and can reject, not modify the object.

A rejection from a validating webhook is an apply/validation error; it is not evidence that a webhook silently changed a live field. [Admission Control in Kubernetes](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/).

For example, an organization's mutating webhook may:

- Add mandatory classification labels.
- Add default security configuration.
- Inject a sidecar into a Pod.
- Rewrite image references according to the organization's registry policy.

A webhook is invoked only when a request matches its configuration. During investigation, inspect resource, API group/version, operation, namespace selector, object selector, and matching conditions supported by the cluster version. Do not blame a webhook merely because it exists in the cluster. [Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/).

### Webhook Mutating a Pod Does Not Mean Mutating Deployment Template

Suppose the desired Deployment has one container `api`, while the live Pod also has `mesh-proxy`.

```text
Deployment.spec.template: api
                  ↓ Deployment/ReplicaSet creates Pod
Pod admission: adds mesh-proxy
                  ↓
Live Pod: api + mesh-proxy
```

If the webhook applies only to `Pod`, the Deployment template may still match Git. Do not add a diff exception on `Deployment.spec.template.spec.containers` solely because child Pods have an extra container.

Conversely, if a webhook directly mutates Deployment fields or its template, inspect the Deployment's own diff. The mutated object and exact field path must be identified accurately.

## 5. Other Controllers: Changes After the Resource Exists

Controllers observe state and act to drive their managed portion of the system toward their goal. They can create child resources, modify specs, or update status. [Kubernetes Controllers](https://kubernetes.io/docs/concepts/architecture/controller/).

Common cases:

| Controller or Mechanism | Observable Mutation | Ownership Question |
|---|---|---|
| HPA | Adjusts workload replicas | Does Git still hard-code replicas? |
| Deployment controller | Creates ReplicaSets and Pods, updates status | Are these valid child resources or managed by another Git object? |
| Certificate controller | Updates certificate data or related resources | Is the output Secret also managed directly by Argo CD? |
| Application operator | Creates Service/Secret/Deployment from Custom Resource | Should Git declare the CR or also the generated outputs? |
| Configuration controller | Adds annotations or normalizes lists | Is the field part of a controller-owned contract? |

Status updated by controllers is normally routine operational activity and is used to evaluate health. Do not assume every status update is drift needing to be recorded in Git.

### Example: HPA and Fixed Replicas

Desired:

```yaml
spec:
  replicas: 3
```

Live after autoscaler action:

```yaml
spec:
  replicas: 6
```

If HPA is designed to own scaling while Git still insists on `3`, this is conflicting management intent. Enabling self-heal can cause the two control loops to overwrite the field toward opposing targets.

Inspect the workload manifest, HPA configuration, apply method, and ownership transition process. Observing `replicas` at `6` at a single instant is not enough to prove HPA made the change; corroborate with autoscaler evidence.

## 6. Collecting Desired and Live for the Right Object

Start with read operations in an environment where you have access:

```bash
argocd app get payments-staging --refresh
argocd app manifests payments-staging
argocd app diff payments-staging
kubectl get deployment payments -n payments-staging -o yaml --show-managed-fields
```

Record:

1. The Application and source revision being reconciled.
2. Group, kind, namespace, and name of the differing resource.
3. Field path, desired value, and live value.
4. Observation timestamp along with the most recent sync operation.
5. Controllers/webhooks capable of affecting that field.

If render output contains multiple Deployments, select the right object. Do not compare a desired Deployment against a live Pod or ReplicaSet and conclude they should look identical.

Metadata like UID, `resourceVersion`, or timestamps help correlate observations of the same object and relative ordering; they do not by themselves identify the actor that wrote a field.

## 7. Reading managedFields and Understanding Its Limits

Kubernetes stores field management information in `metadata.managedFields`. `kubectl get` typically hides this section in YAML/JSON output unless `--show-managed-fields` is enabled. [Server-Side Apply and managedFields](https://kubernetes.io/docs/reference/using-api/server-side-apply/).

Abbreviated example showing how to read it:

```yaml
metadata:
  managedFields:
    - manager: kube-controller-manager
      operation: Update
      fieldsType: FieldsV1
      fieldsV1:
        f:spec:
          f:replicas: {}
```

Meaning: a workflow with the manager name above is recorded as managing `spec.replicas` in this entry. Actual manager names, fields, and timestamps depend on system operations.

Points to keep accurate:

- `manager` describes the workflow/client managing fields, not a full authenticated identity.
- `operation` distinguishes entry types such as `Apply` and `Update`.
- `fieldsV1` indicates the recorded field scope, not a historical diff of every change.
- A field can have complex history or ownership across multiple operations.

In particular, admission mutations do not necessarily produce a managed-fields manager named after the webhook itself. They happen inside the client's request path; looking only at the client manager name is insufficient to rule out webhook effects.

Use `managedFields` to build hypotheses and understand ownership, then cross-check audit, logs, and configuration. Do not treat it as a complete audit log or sole proof to attribute action to a person.

## 8. Checking Admission with Server-Side Dry-Run

Server-side dry-run sends a request through API processing without persisting the object. It helps observe values produced by the API/admission before asynchronous control loops act on a new object. [Kubernetes API dry-run](https://kubernetes.io/docs/reference/using-api/api-concepts/#dry-run).

Example Pod probe solely for evaluation in an existing lab namespace:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: admission-probe
  namespace: gitops-drift-lab
  labels:
    app.kubernetes.io/name: payments
spec:
  containers:
    - name: api
      image: registry.example.com/lab/probe:1.0.0
```

The image is illustrative data; with dry-run, the goal is request processing, not running containers. Ensure the namespace and admission conditions to test match the lab scenario.

```bash
kubectl create --dry-run=client -f probe-pod.yaml -o yaml
kubectl create --dry-run=server -f probe-pod.yaml -o yaml
```

Compare the two outputs to ask: which fields appear only after the request goes through the server? Differences may stem from defaulting, schema, or admission, so identifying the specific actor is still required.

Limitations to know:

- A `CREATE` probe does not reproduce all `UPDATE` or `PATCH` behavior on an existing object.
- Name, namespace, labels, service account, and requester can affect admission matching.
- Dry-run does not execute subsequent controller reconciliation for an unpersisted new resource.
- Webhooks must properly support dry-run with respect to side effects; requests may be rejected if that condition is not met.

A probe result showing no sidecar does not prove webhook injection never happens in any scenario. It reflects only the tested request and its conditions.

## 9. Gathering Evidence from Webhook Config and Audit

If granted read access to admission configurations:

```bash
kubectl get mutatingwebhookconfigurations
kubectl get validatingwebhookconfigurations
kubectl get mutatingwebhookconfiguration WEBHOOK_CONFIG_NAME -o yaml
kubectl get namespace payments-staging --show-labels
```

Replace `WEBHOOK_CONFIG_NAME` with the configuration under investigation. Check whether rules match the resource type and operation, whether selectors match the namespace/object, and which webhook backend is called.

### Mutating Webhook Audit Annotations

When auditing is configured at an appropriate level, Kubernetes records annotations for mutating webhook invocations. Records can indicate which webhook was called and whether it mutated the request; at suitable audit levels, the applied patch is also recorded.

Abbreviated example of an **audit record**, not live Deployment metadata:

```yaml
annotations:
  mutation.webhook.admission.k8s.io/round_0_index_0: '{"configuration":"team-defaults","webhook":"defaults.platform.example.com","mutated":true}'
```

Annotations like `mutation.webhook.admission.k8s.io/...` help identify mutations; `patch.webhook.admission.k8s.io/...` can record patches depending on audit level. Correlate the record with the exact request, resource, timestamp, and operation. [Mutating webhook auditing annotations](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/#mutating-webhook-auditing-annotations).

Not finding these annotations in `kubectl get deployment -o yaml` is expected: this is information in the audit system, not annotations required to be written onto the application object.

Audit provides stronger evidence than guessing from label names, though logging level, retention, and access depend on cluster configuration. If data is missing, state clearly what has been proven and what remains a hypothesis.

## 10. Identifying Controller Updates Over Time

For an HPA hypothesis, collect additionally:

```bash
kubectl get hpa -n payments-staging
kubectl describe hpa payments -n payments-staging
kubectl get deployment payments -n payments-staging --watch
kubectl get events -n payments-staging --sort-by=.metadata.creationTimestamp
```

The HPA name must match the real resource; not every application has an HPA named identically to its Deployment.

Correlate replica change timestamps with autoscaler status, scaling decisions, and controller details. For other operators, use Custom Resource status, reconcile logs, and operator-managed resources in the same manner.

Events do not record every API update and have limited retention. The absence of a corresponding event is insufficient to rule out a controller. Similarly, reading a single post-sync snapshot does not tell you whether the value changed during admission or via a subsequent request.

An evidence chain might look like:

```text
Desired replicas = 3
    → sync sends configuration
    → live observed at 3
    → autoscaler records scale decision
    → request updates replicas
    → live observed at 6
```

When audit/logs support this sequence, concluding that the controller modified replicas has far firmer footing than merely seeing a familiar manager name in the object.

## 11. Choosing Remediation Based on Field Ownership

| Verified Conclusion | Recommended Approach to Evaluate |
|---|---|
| Git writes an invalid or out-of-schema field | Fix the manifest/template or compatible API/CRD version |
| Representation difference of a valid data type | Use appropriate schema/normalization; check Argo CD version capabilities |
| A static platform value required on all workloads | Align Git and admission contracts to avoid conflicting intents |
| Dynamic field legitimately owned by a controller | Design clear ownership and a narrow diff exception if needed |
| Argo CD and operator both manage an output resource | Review boundary: manage input CR or generated resources |
| Webhook/controller mutates outside contract | Fix rules, selectors, or logic in the owning component via platform process |

### Restrict Diff Exceptions to Actually Necessary Scope

Example once a legitimate controller is confirmed to own replicas of the specific Deployment:

```yaml
spec:
  ignoreDifferences:
    - group: apps
      kind: Deployment
      name: payments
      namespace: payments-staging
      jsonPointers:
        - /spec/replicas
```

This is comparison configuration only. Also evaluate the desired manifest, apply method, and sync options to know whether Argo CD will still overwrite the field during sync.

Argo CD also supports ignoring fields by manager in `managedFields`, though a manager's scope may be broader than the single field you are investigating. Do not pick this option just because a manager name looks like the expected controller. [Diff Customization options](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/).

### Coordinating with Operators

If an operator generates a Secret from a Custom Resource, it is usually best to define clearly which declarative input resources Git manages and which outputs the operator manages. Including the generated Secret in another Application's desired state can create two conflicting owners.

This is a management architecture decision, not merely an `ignoreDifferences` tweak.

## 12. Considering Server-Side Diff Purposefully

Argo CD provides a Server-Side Diff strategy to leverage Kubernetes-side processing when computing predicted state. Whether to include mutating webhook changes is a separate option to verify per version and configuration.

Example annotation on an Application in an environment verified to support it:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/compare-options: ServerSideDiff=true,IncludeMutationWebhook=true
```

Do not assume that enabling Server-Side Apply alone includes all webhook mutations in every diff. Argo CD documentation describes `IncludeMutationWebhook` separately and requires Server-Side Diff for that option to take effect. [Diff Strategies and Mutation Webhooks](https://argo-cd.readthedocs.io/en/stable/user-guide/diff-strategies/#mutation-webhooks).

This improves prediction when the mutation contract is understood; it does not determine who should own a field and does not replace investigating controller conflicts. Webhooks must still support dry-run properly and remain responsive on the API path.

## 13. Reasoning Mistakes to Avoid

| Hasty Inference | Problem |
|---|---|
| Live has a new field so a webhook definitely added it | Could be defaults, system allocation, or another controller |
| Manager is Argo CD so webhooks are not involved | Mutation can happen inside Argo CD's request |
| Pod has a sidecar so Deployment template must have a diff | Webhook may mutate only child Pods |
| No events exist so nobody modified it | Events are not a complete log of all requests |
| Syncing repeatedly will fix it | Two control loops may keep applying opposing goals |
| Unknown field disappeared so just ignore it | Configuration may never have been stored or used |
| Field is status so it never matters | Status can affect health and signal critical failures |
| Disable webhook cluster-wide for a quick test | Disproportionate blast radius; use probes and proper lab conditions |
| Ignoring the entire spec reduces noise | Simultaneously hides critical configuration drift signals |

## 14. Lab: Investigating a Mutation

Prepare a lab namespace and a test Application with a simple configuration. Work with the evidence available in your cluster:

1. Save the desired manifest and the live object of the same resource.
2. Pick one differing field; record its path, data type, and both values.
3. Read API schemas/documentation to check defaults, normalization, or pruning.
4. Use an appropriate server-side dry-run probe to see whether the field appears during request processing.
5. Check webhook rules/selectors and audit if permitted.
6. Read `managedFields`, controller status, events, and logs to look for subsequent updates.
7. Conclude confidence level and propose the field owner before modifying diff configuration.

If the cluster has no webhook matching the probe, a valid outcome is that no webhook mutation was observed in the tested request. Do not install a webhook into a shared cluster just to manufacture the lesson's example outcome.

The final report should answer: **which resource changed, which field changed, at which stage it changed, which component the evidence points to, and which system should own the field**. Only then decide whether to fix Git, update platform policy, transfer ownership, or create a narrow comparison exception in Argo CD.
