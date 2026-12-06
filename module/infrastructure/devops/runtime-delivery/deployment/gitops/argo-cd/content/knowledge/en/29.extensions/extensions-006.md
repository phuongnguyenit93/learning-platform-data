# Writing Health Customizations or Resource Actions for Operational Needs

A custom resource may have been applied properly from Git while its operator has not yet finished reconciling. Conversely, a retry button may return success at the API layer while the operator's task fails afterward. Health customizations and resource actions solve two different needs: interpreting status and performing a bounded operation.

In the **DEVOPS_ARGO_CD** module, Git holds desired state while Argo CD renders, syncs, and detects drift against Kubernetes. Extensions must add observability and operational capability while keeping the source of truth, modification permissions, and recovery paths clear. This lesson implements both mechanisms on a self-contained example, with an illustrative CRD contract specified explicitly before writing Lua.

The example uses `delivery.example.com/v1alpha1`, kind `Delivery`. This is an illustrative API, not a built-in CRD in Argo CD. This lesson does not install CRDs or operators, update ConfigMaps, or invoke actions on a live cluster. Running end-to-end requires a controller implementing the exact contract below; fixtures test only how objects are interpreted and transformed.

## 1. Choose the right mechanism for the problem

| Need | Appropriate mechanism | Result to verify |
|---|---|---|
| Interpret Ready/Failed state from an operator | Health customization | Argo CD status reflects the latest evidence |
| Request reconciliation of a resource | Resource action | The request field is updated properly and handled by the controller |
| Change persistent configuration, like replicas or suspend | Git change via normal workflow | New desired state is reviewed and synced |
| Run manifest generation logic | Native renderer or suitable CMP | Desired manifests are generated accurately |
| Verify business transactions from outside the cluster | Monitoring/synthetic tests | Actual SLOs and behavior are observed |

A health script should be a pure interpretation of the object, never modifying `spec`, calling APIs, or performing recovery. An action is a mutation with operational effects; the displayed button label is no substitute for an explicit contract of what it modifies.

Sync and health must be read separately. `Synced` describes desired-vs-live alignment under effective comparison rules; `Healthy` reflects status evaluation. Neither value by itself proves user transactions are succeeding or every external dependency is working.

```mermaid
flowchart LR
    G[Desired state in Git] --> S[Argo CD sync]
    S --> O[Resource on Kubernetes]
    O --> C[Operator reconciles]
    C --> T[Status and conditions]
    T --> H[Health Lua interprets]
    U[Authorized operator] --> A[Resource action]
    A --> R[Updates defined request field]
    R --> O
```

If the issue is that an operator does not emit enough status information, a script that always returns `Healthy` only hides the gap. Improve the operator's status contract or preserve a waiting state with a clear message and external timeout alerting.

## 2. Define the Delivery contract before writing Lua

In the lab, the controller owner confirms the following contract:

- The supported API in the example is `delivery.example.com/v1alpha1`; other versions require separate evaluation.
- `spec.suspend` is a boolean; when `true`, the resource is intentionally paused.
- `status.observedGeneration` is an integer describing which generation the current set of conditions evaluates.
- `Ready=True` means the corresponding reconciliation completed successfully; `Ready=False` or `Unknown` is insufficient to conclude a permanent failure.
- `Failed=True` indicates a failure classified by the controller for the current run; it takes precedence over `Ready=True` if both appear.
- Each `Ready`/`Failed` condition type appears at most once. Condition `status` values are strings `"True"`, `"False"`, or `"Unknown"`, not YAML booleans.
- Annotation `ops.example.com/reconcile-request` is a string-encoded integer counter managed by the operational path; incrementing it requests a new reconciliation.
- `status.lastHandledRequest` equals the request string only once the controller has emitted a completed result for that request, covering both success and failure.
- The controller deduplicates identical request tokens. A new token value represents a new request, not proof the task succeeded.

Label `ops.example.com/allow-reconcile-action="true"` marks the resource as within the lab scope for the action. The label is a technical condition checked by the script, not a caller authentication mechanism.

A ready fixture:

```yaml
apiVersion: delivery.example.com/v1alpha1
kind: Delivery
metadata:
  name: sample
  namespace: team-a
  generation: 4
  labels:
    ops.example.com/allow-reconcile-action: "true"
  annotations:
    ops.example.com/reconcile-request: "7"
spec:
  suspend: false
status:
  observedGeneration: 4
  lastHandledRequest: "7"
  conditions:
    - type: Ready
      status: "True"
    - type: Failed
      status: "False"
```

This is a test snapshot including `metadata`/`status` managed by Kubernetes and the controller. Do not commit this entire snapshot into Git as desired manifests expecting Argo CD to write `status`. In real deployments, Git sources hold only configuration fields they own.

In particular, annotation changes do not necessarily increment `metadata.generation`. Checking only `observedGeneration` could therefore still show an old `Ready` after clicking reconcile. The lab adds `lastHandledRequest` to identify which request a result belongs to. If a real operator uses timestamps, condition-level `observedGeneration`, or another field, adapt to that operator's actual semantics.

Do not generalize from the `Delivery` example that every CRD has `Ready`, `Failed`, or `lastHandledRequest`. These are choices specific to the example; the reference for real systems must be the schema, documentation, and running controller code.

## 3. Build the health decision table

Lab rules are evaluated in the following order:

| Evidence | Selected Health | Rationale |
|---|---|---|
| API version outside contract | `Degraded` | Customization does not yet support that schema |
| `deletionTimestamp` present | `Progressing` | Resource is being deleted, not declared ready |
| `spec.suspend=true` | `Suspended` | Processing intentionally paused |
| No `status` yet | `Progressing` | Waiting for controller to emit results |
| Missing `observedGeneration` or differs from `generation` | `Progressing` | No evidence yet for the current configuration |
| Request present without matching `lastHandledRequest` | `Progressing` | No completed result yet for that request |
| Malformed conditions or duplicate target condition type | `Degraded` | Cannot trust current interpretation |
| `Failed=True` on current result set | `Degraded` | Controller reported failure |
| `Ready=True` on current result set | `Healthy` | Sufficient readiness evidence per contract |
| `Ready=False`/`Unknown` or no `Ready` yet | `Progressing` | Waiting for next result |

This ordering is a deliberate operational decision. For instance, `Ready=True` from generation 3 must not turn a generation-4 resource green. An old `Failed=True` should also not spoil the verdict for a new configuration while the operator has not yet finished processing; the script waits for freshness before reading results.

Treating malformed conditions as `Degraded` alerts operators that the contract has been violated. It differs from a `Missing` resource that does not exist. Never invent a new status such as `Warning` expecting Argo CD to understand its meaning.

Messages in the lab are fixed strings rather than interpolating arbitrary `status.message` content into the UI. In practice, controller messages can contain internal URLs, request payloads, or sensitive info; sanitize according to policy before display.

Never use current wall-clock time to turn a resource `Healthy` after a waiting period. Timing out without evidence should trigger alerts/investigation, not replace the controller's processing result.

## 4. Health Lua configuration checking missing data and freshness

The following entries are additions to the `argocd-cm` ConfigMap managed by the Argo CD installation. Merge them with Helm/Kustomize/operator per your deployment method rather than replacing the entire ConfigMap with a trimmed example.

Argo CD looks up customizations by group/kind; API version is not part of the key name. Therefore, the script includes an `apiVersion` guard to avoid applying the same logic to an unsupported version. Key naming, the `obj` variable, and health results are documented in [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/).

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
data:
  resource.customizations.health.delivery.example.com_Delivery: |
    local hs = {status = "Progressing", message = "Waiting for controller status"}
    if obj.apiVersion ~= "delivery.example.com/v1alpha1" then
      return {status = "Degraded", message = "Unsupported Delivery API version"}
    end

    local meta = obj.metadata or {}
    local spec = obj.spec or {}
    if meta.deletionTimestamp ~= nil then
      return {status = "Progressing", message = "Delivery is being deleted"}
    end
    if spec.suspend == true then
      return {status = "Suspended", message = "Delivery is suspended"}
    end
    if obj.status == nil then
      return hs
    end
    if type(obj.status) ~= "table" then
      return {status = "Degraded", message = "Invalid status contract"}
    end

    local state = obj.status
    if type(meta.generation) ~= "number" or
       type(state.observedGeneration) ~= "number" then
      return {status = "Progressing", message = "Waiting for observedGeneration"}
    end
    if state.observedGeneration ~= meta.generation then
      return {status = "Progressing", message = "Waiting for current generation"}
    end

    local annotations = meta.annotations or {}
    local request = annotations["ops.example.com/reconcile-request"]
    if request ~= nil and state.lastHandledRequest ~= request then
      return {status = "Progressing", message = "Waiting for reconcile request acknowledgement"}
    end
    if state.conditions == nil then
      return {status = "Progressing", message = "Waiting for Ready condition"}
    end
    if type(state.conditions) ~= "table" then
      return {status = "Degraded", message = "Invalid conditions contract"}
    end

    local ready = nil
    local failed = nil
    for _, condition in ipairs(state.conditions) do
      if type(condition) ~= "table" then
        return {status = "Degraded", message = "Invalid conditions contract"}
      end
      if condition.type == "Ready" or condition.type == "Failed" then
        if condition.status ~= "True" and condition.status ~= "False" and
           condition.status ~= "Unknown" then
          return {status = "Degraded", message = "Invalid condition status"}
        end
        if condition.type == "Ready" then
          if ready ~= nil then
            return {status = "Degraded", message = "Duplicate Ready condition"}
          end
          ready = condition.status
        else
          if failed ~= nil then
            return {status = "Degraded", message = "Duplicate Failed condition"}
          end
          failed = condition.status
        end
      end
    end
    if failed == "True" then
      return {status = "Degraded", message = "Controller reported failure"}
    end
    if ready == "True" then
      return {status = "Healthy", message = "Current generation is ready"}
    end
    if ready == nil then
      return {status = "Progressing", message = "Waiting for Ready condition"}
    end
    return {status = "Progressing", message = "Waiting for Ready=True"}
```

The lab assumes Kubernetes/controller already enforces `metadata`, `spec`, and condition list structure via schema. The guards handle absent fields and key contract violations; this is not a validator replacing CRD schemas or admission control.

Do not enable `useOpenLibs` merely to write these comparisons and loops. Test inside the exact Lua environment of your Argo CD release; running in desktop Lua with extended libraries does not prove the script runs inside Argo CD. The VM and result handling can be inspected in [Argo CD's Lua runtime code](https://github.com/argoproj/argo-cd/blob/stable/util/lua/lua.go).

When a resource is being deleted, how Argo CD adjusts health/messages also depends on release and finalizers. The script above returns a waiting state without relying on deletion-specific fields extended in newer releases. Never delete finalizers or edit status inside a health script to clear warnings.

## 5. Test health using fixtures with expected outcomes

Keep Lua sources alongside fixtures in the customization management repo, recording controller and Argo CD versions. A minimal test suite for the lab contract:

| Case | Change from ready fixture | Expected result |
|---|---|---|
| `healthy` | Unchanged | `Healthy` / `Current generation is ready` |
| `no-status` | Remove entire `status` | `Progressing` / `Waiting for controller status` |
| `stale-generation` | `observedGeneration=3`, `generation=4` | `Progressing` / `Waiting for current generation` |
| `request-pending` | Annotation=`"8"`, `lastHandledRequest="7"` | `Progressing` / `Waiting for reconcile request acknowledgement` |
| `suspended` | `spec.suspend=true` | `Suspended` / `Delivery is suspended` |
| `failed` | `Failed="True"`, `Ready="True"` | `Degraded` / `Controller reported failure` |
| `reconciling` | `Ready="False"`, `Failed="False"` | `Progressing` / `Waiting for Ready=True` |
| `unknown` | `Ready="Unknown"`, `Failed="False"` | `Progressing` / `Waiting for Ready=True` |
| `missing-ready` | Remove `Ready` condition | `Progressing` / `Waiting for Ready condition` |
| `malformed` | `Ready.status` is boolean `true` | `Degraded` / `Invalid condition status` |
| `duplicate-ready` | Add a second `Ready` condition | `Degraded` / `Duplicate Ready condition` |
| `deleting` | Add `deletionTimestamp` | Script returns `Progressing`; verify release integration output separately |
| `unsupported-version` | Change `apiVersion` to `v1beta1` | `Degraded` / `Unsupported Delivery API version` |

Create each case as a complete file starting from the section 2 fixture and applying the exact change in the table; do not combine multiple YAML documents as if they were a single input resource. For real resources, capture sanitized snapshots from a lab environment preserving enough `status` to retain semantics.

In an Argo CD development/test checkout, the source can be placed at `resource_customizations/delivery.example.com/Delivery/health.lua`; the ConfigMap entry and this file must contain identical Lua. Example start of `health_test.yaml`:

```yaml
tests:
  - inputPath: testdata/healthy.yaml
    healthStatus:
      status: Healthy
      message: Current generation is ready
  - inputPath: testdata/no-status.yaml
    healthStatus:
      status: Progressing
      message: Waiting for controller status
  - inputPath: testdata/stale-generation.yaml
    healthStatus:
      status: Progressing
      message: Waiting for current generation
  - inputPath: testdata/request-pending.yaml
    healthStatus:
      status: Progressing
      message: Waiting for reconcile request acknowledgement
```

Add the remaining cases from the table with matching expected messages. This is test data for Argo CD's test harness, not a Kubernetes manifest to apply. You can compare structure against [Certificate's health_test.yaml](https://github.com/argoproj/argo-cd/blob/stable/resource_customizations/cert-manager.io/Certificate/health_test.yaml).

Per the corresponding development workflow, run from the root of the release-pinned Argo CD checkout with Go and dependencies prepared for that repo:

```bash
go test -v ./util/lua/
```

This command does not automatically read arbitrary Lua files on an operator's machine. Source and testdata must reside where that release's harness expects them. Also verify production runtime library settings, since some test environments support different debugging capabilities. [The Lua VM tests](https://github.com/argoproj/argo-cd/blob/stable/util/lua/lua_test.go) help distinguish script errors, return types, and library permissions.

Do not test only the `Healthy` case. Stale-state and request-pending cases are what prove the customization does not report success prematurely. Passing script tests also does not prove the operator properly implements `lastHandledRequest`; that requires controller integration testing.

## 6. Design resource actions like a small operational API

The lab action is named `request-reconcile` and only updates the `ops.example.com/reconcile-request` annotation from integer `n` to `n+1`. It leaves `spec`, `status`, identity, and all other annotations intact. It creates no new Jobs, deletes no resources, modifies no finalizers, and never sets `Ready=True` itself.

Preconditions allowing execution:

- Matches the lab API version with valid `metadata`/`spec`.
- Label allowing action equals the string `"true"`.
- Resource is neither deleting nor suspended.
- Current counter is a canonical integer string from `0` to `999999`; if the annotation is absent, treat the pre-first-request value as `0`.
- If the annotation already exists, `lastHandledRequest` must equal it—meaning no request is currently pending.
- The counter has not hit the ceiling; reaching the ceiling requires controller maintenance procedures rather than resetting to reuse old tokens.

Discovery uses these conditions to enable or disable the button. The action body re-checks them before producing output, because state may have changed and endpoints can be invoked directly. Lua guards aid operations, while authorization boundaries rest on RBAC, admission control, and permissions to edit the guard fields themselves.

A counter pattern does not guarantee one click maps to one task in every situation. Two operators can read the same token and write the next token concurrently, merging two requests; invoking again after a token completes creates a new request. If strict exactly-once, queuing, or tight concurrency control is needed, design a transactional controller/API meeting those requirements.

After a client-side timeout, read the annotation and `lastHandledRequest` before retrying. Blind automatic retries can trigger a fresh execution after the previous one already succeeded, even though the operator originally intended only one execution.