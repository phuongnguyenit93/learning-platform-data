# Adding Health Assessments for Custom Resources When Needed

A Custom Resource can sync successfully while Argo CD still lacks information on whether the operator has finished its work. An object existing in Kubernetes does not prove a database accepts connections, a release is ready, or a certificate has been issued. Custom health assessments translate controller-published signals into meaningful Argo CD statuses.

The goal is building an explainable, verifiable evaluation. When returning `Healthy`, an operator must be able to point to evidence inside the inspected object. When data is insufficient or still belongs to a prior configuration, the outcome must reflect waiting. A script that always returns `Healthy` makes the UI prettier while stripping away essential operational signals.

## 1. Decide whether a custom health check is actually needed

Before adding configuration, record your Argo CD version, CRD version, operator version, and the resource's exact group/kind. Check health checks already bundled in your Argo CD version. A script on the project's development branch does not prove your current installation shares that behavior.

Situations suited for adding or adjusting an assessment include:

- The CR has no health check yet and the team needs its status to track deployments.
- The existing health check reads status fields that changed after an operator upgrade.
- The current evaluation treats an old state as ready even though the controller has not processed the new spec.
- The operator exposes paused or terminal failure states that the UI fails to distinguish.

If a resource is `Progressing` because the operator lost permissions, cannot create Pods, or cannot reach an external service, editing the health check will not solve that cause. First distinguish whether the script misreads signals or the controller genuinely has not met desired conditions.

Argo CD documentation advises reading controller docs or code because CRDs have no single universal status schema. A resource's health assessment also receives only that object as input; the controller must reflect child resource state in status if those signals are to be used. [Argo CD Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/)

## 2. Understand the flow of information

You can picture the flow as:

~~~text
Git: desired spec
        |
        v
Argo CD syncs CustomResource
        |
        v
Operator processes spec and updates status
        |
        v
Health script inspects CustomResource obj
        |
        v
Resource status in Argo CD
        |
        v
Application evaluated alongside related resources
~~~

There are three distinct responsibilities:

| Component | Responsibility to keep clear |
| --- | --- |
| Argo CD sync | Delivers desired configuration to Kubernetes |
| Operator | Executes CR work and publishes results |
| Health assessment | Interprets evidence published by the controller |

The script does not install operators, create CRDs, invoke Helm to finish missing work, or update status on the controller's behalf. If status lacks traffic-readiness info, the script cannot deduce it from the resource name alone.

Kubernetes supports extending the API with custom resources; paired with custom controllers, they form declarative APIs where controllers reconcile systems toward desired state. Therefore, examine both the CRD schema and controller behavior, not just a single object's schema. [Kubernetes Custom Resources](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/custom-resources/)

## 3. Write the status contract before writing Lua

Capture real snapshots of the CR: freshly created, reconciling, ready, configuration error, transient error, suspended, and spec updated after previously being ready. Keep the entire status intact during analysis. Do not keep only `Ready=True`, as omitted fields may hold higher-priority rollout or failure signals.

For each field used, answer:

| Question | Implication for evaluation |
| --- | --- |
| Who writes this field? | Identifies the responsible controller and where to read logs |
| When is the field updated? | Distinguishes request intake from completion |
| Can the field be absent? | Defines outcome when CR is brand new or controller hasn't run |
| Which generation does the signal belong to? | Avoids reusing results from a previous spec |
| Does `False` mean waiting or failed? | Prevents turning normal progress phases into `Degraded` |
| Can multiple conditions coexist? | Requires explicit precedence independent of list order |
| Is suspension confirmed in spec or status? | Separates a suspend request from controller execution |

`Ready`, `Available`, `Synced`, `Reconciling`, and `Failed` do not share one universal composition across all operators. For example, a `Synced` condition might only mean the controller pushed config to an external system; it does not necessarily confirm that system serves users.

A useful contract statement looks like: "For this operator version, `Ready=True` is only written once checks A and B complete; the condition carries `observedGeneration` indicating the evaluated spec." From there, write the health mapping rules.

## 4. Distinguish generation from timestamps

`metadata.generation` tracks the object's configuration generation per API rules. `observedGeneration` published by the controller indicates which generation an evaluation reflects, if the controller implements this contract.

Example:

~~~yaml
metadata:
  generation: 8
status:
  observedGeneration: 7
  conditions:
    - type: Ready
      status: "True"
      observedGeneration: 7
~~~

The CR was previously ready at generation 7. Spec has now moved to generation 8. The signal above does not prove generation 8 is ready; a proper evaluation must wait for the controller to publish updated results.

Kubernetes' `metav1.Condition` definition describes `observedGeneration` on a condition as the generation that the condition was set based upon. If it is lower than current generation, the condition is stale relative to current config. [Condition definition in Kubernetes apimachinery](https://github.com/kubernetes/apimachinery/blob/master/pkg/apis/meta/v1/types.go)

Do not substitute `metadata.resourceVersion` for this comparison. Updating status can increment `resourceVersion` without proving the controller finished the new spec. `lastTransitionTime` is not a config version either: a condition can remain `True` across reconciliations without updating its transition timestamp.

Only require `observedGeneration` if the controller actually populates and maintains that field. Enforcing a mandatory field check on a CRD that never writes it will stall the resource in waiting forever. When an API lacks a staleness indicator, identify equivalent controller commitments or improve the operator's status.

## 5. Illustrative contract for Delivery

The sections below use a hypothetical CR `platform.example.com/Delivery` to explain the algorithm. This is a teaching model, not a pre-existing CRD you can install with these examples.

Suppose the team's operator publishes this contract:

- `status.observedGeneration` is required once the operator begins evaluating config.
- Every condition has `type`, `status`, and `observedGeneration`; only conditions for the current generation are used for conclusions.
- Each condition type appears at most once.
- `Ready=True` confirms Delivery readiness criteria passed.
- `Failed=True` indicates a terminal error requiring intervention; it takes precedence over Ready.
- `Suspended=True` confirms the controller paused reconciliation; it takes precedence after Failed.
- `Ready=False` or `Ready=Unknown`, absent current Failed or Suspended, indicates criteria are not yet met.
- Old conditions may remain in the list while the controller updates results.

These are choices specific to this example. Do not copy these semantics onto another operator solely because it also uses `Ready` or `Failed`.

An object ready per the contract:

~~~yaml
apiVersion: platform.example.com/v1alpha1
kind: Delivery
metadata:
  name: catalog
  namespace: delivery-lab
  generation: 4
spec:
  release: catalog-2026-11
status:
  observedGeneration: 4
  conditions:
    - type: Ready
      status: "True"
      observedGeneration: 4
      reason: ChecksPassed
      message: Delivery checks passed
      lastTransitionTime: "2026-11-30T01:00:00Z"
~~~

Condition `status: "True"` values are strings. They differ from YAML boolean `true`. Write and test against the exact data types the real API returns.

## 6. Define the algorithm in priority order

Before looking at config syntax, write the logic in plain language:

1. Default to `Progressing` since readiness evidence is not yet present.
2. If required metadata, generation, or status is missing, keep waiting with a specific message.
3. If status has not observed the current generation, keep waiting.
4. Filter conditions to the current generation.
5. If current `Failed=True`, return `Degraded`.
6. If current `Suspended=True`, return `Suspended`.
7. If current `Ready=True`, return `Healthy`.
8. Otherwise return `Progressing` with a waiting message.

Crucially, scan the full conditions list before choosing a conclusion. Returning Healthy immediately upon seeing `Ready=True` can miss `Failed=True` later in the array. Reordering two conditions would then flip resource health even though actual meaning did not change.

Precedence rules must reflect the operator contract. This example intentionally prioritizes failure so conflicting `Ready=True` and `Failed=True` are never masked. For another API, an old failure condition might persist by design; handling must then rely on generation, reason, and that API's documentation.

## 7. Configuring the health check in argocd-cm

Argo CD supports configuring health per group/kind in `argocd-cm`. The example below illustrates configuring Delivery, assuming Argo CD is installed in namespace `argocd`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
data:
  resource.customizations.health.platform.example.com_Delivery: |
    local hs = {
      status = "Progressing",
      message = "Waiting for controller status"
    }

    if obj.metadata == nil or obj.metadata.generation == nil then
      hs.message = "Waiting for resource generation"
      return hs
    end

    if obj.status == nil then
      return hs
    end

    local generation = obj.metadata.generation
    if obj.status.observedGeneration == nil
      or obj.status.observedGeneration ~= generation then
      hs.message = "Waiting for current generation"
      return hs
    end

    local ready = nil
    local failed = nil
    local suspended = nil

    if obj.status.conditions ~= nil then
      for _, condition in ipairs(obj.status.conditions) do
        if condition.observedGeneration == generation then
          if condition.type == "Ready" then
            ready = condition
          elseif condition.type == "Failed" and condition.status == "True" then
            failed = condition
          elseif condition.type == "Suspended" and condition.status == "True" then
            suspended = condition
          end
        end
      end
    end

    if failed ~= nil then
      hs.status = "Degraded"
      hs.message = failed.message or "Controller reported a failure"
      return hs
    end

    if suspended ~= nil then
      hs.status = "Suspended"
      hs.message = suspended.message or "Controller confirmed suspension"
      return hs
    end

    if ready ~= nil and ready.status == "True" then
      hs.status = "Healthy"
      hs.message = ready.message or "Delivery checks passed"
      return hs
    end

    hs.message = "Waiting for current Ready condition"
    if ready ~= nil and ready.message ~= nil and ready.message ~= "" then
      hs.message = ready.message
    end
    return hs
~~~

`obj` is the resource object Argo CD passes into the script. The return value is a Lua table with `status` and an optional `message`. The example uses the four statuses `Healthy`, `Progressing`, `Degraded`, and `Suspended`; match exact casing. Do not return a bare string or custom names like `Ready` instead of a health status. Argo CD's Lua runner validates return types and status codes. [Argo CD Lua health execution](https://github.com/argoproj/argo-cd/blob/master/util/lua/lua.go)

The script deliberately avoids reading spec to assume completion. A suspend flag in spec expresses intent; the current generation's `Suspended` condition confirms it under the example's contract.

## 8. Understand scope and how configuration enters the system

In key `resource.customizations.health.platform.example.com_Delivery`:

| Part | Value |
| --- | --- |
| Config prefix | `resource.customizations.health.` |
| API group | `platform.example.com` |
| Separator | `_` |
| Kind, exact casing preserved | `Delivery` |

This key omits API version `v1alpha1`, omits workload namespace, and is not scoped to one specific Application. Assess its impact on all other `Delivery` objects managed by the same Argo CD instance, including other API versions of the same group/kind.

The configuration is an entry in an existing ConfigMap. Do not overwrite all of `argocd-cm` with a minimal example and wipe out existing SSO, URL, or customization settings. Add the key in your installation's true source of truth, such as Git manifests or Helm config. When managing Argo CD with an operator, check the operator's configuration interface to avoid reconciliation overrides. Custom key structure is illustrated in [the official argocd-cm example](https://github.com/argoproj/argo-cd/blob/master/docs/operator-manual/argocd-cm.yaml).

A custom check can override the built-in evaluation for that resource. Therefore, before overriding a common kind, document current behavior and why changes are needed. Targeting a specific group/kind makes scope easier to review than a rule matching multiple APIs.

If wildcards are needed, look up exact `resource.customizations` syntax for your running version. Do not put `*` directly into the flat key format above because ConfigMap keys disallow that character. This lesson picks a concrete group/kind to focus on status semantics. [Custom health config syntax](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/)

## 9. Keep scripts small and free of external side effects

A health assessment should produce the same output given the same object. Restrict logic to reading data and selecting status. Waiting long enough, retrying connections, and validating external cluster operations belong to the operator or a separate operational test step.

The illustrative script does not require opening all Lua standard libraries. Argo CD restricts them by default; only enable `resource.customizations.useOpenLibs.<group>_<kind>` when you have a clear need and understand the scope of that change. [Lua library configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/)

Helpful implementation practices:

- Choose a clear default value and handle missing status cleanly.
- Keep loops and conditionals readable so operators can match code against the operator contract.
- Do not surface secrets from status inside displayed messages.
- Use messages to state which condition is pending or what error the controller reported.
- Do not read the system clock to turn "waited long enough" into success.
- Do not infer Ready solely from an endpoint, Service name, or presence of status.

Messages should carry diagnostic value. "Waiting for current generation" points readers to generation skew; "All good" gives no clue which evidence was checked.

Objects being deleted are also subject to Argo CD's version-specific terminating behavior. Do not promise that a Ready branch return value will always appear unchanged during deletion; check `deletionTimestamp`, finalizers, and installation documentation when investigating those cases.

## 10. Build a test matrix before integration

A single Healthy case is insufficient to validate an assessment. Dangerous bugs usually hide in missing data, stale data, and conflicting conditions.

For the Delivery contract, the minimum matrix includes:

| Input | Expected outcome | What is verified |
| --- | --- | --- |
| No status | `Progressing` | Newly created CR is not misclassified as ready |
| No observedGeneration | `Progressing` | Missing evidence that controller observed spec |
| Status from prior generation | `Progressing` | Stale results are not reused |
| Fresh status but Ready from prior generation | `Progressing` | Freshness checked at condition level |
| Current Ready=False | `Progressing` | Normal stage does not turn into an error |
| Current Ready=Unknown | `Progressing` | Insufficient evidence is not success |
| Current Ready=True | `Healthy` | Ready branch works |
| Current Failed=True | `Degraded` | Error is surfaced |
| Current Ready=True and Failed=True | `Degraded` | Error takes precedence |
| Swap order of those two conditions | `Degraded` | Result does not depend on list order |
| Current Suspended=True, no Failed | `Suspended` | Suspension is distinguished |
| Old Failed, current Ready | `Healthy` | Prior spec failure is not retained per example contract |
| Empty conditions list | `Progressing` | Empty array does not crash script |

If a CRD allows duplicate condition types, the contract and script above are insufficient: you must specify how duplicates are handled or fix the schema/controller to guarantee uniqueness. Likewise, if the operator omits `observedGeneration` on individual conditions, redesign freshness logic for that API. Never delete checks just to make fixtures pass.

## 11. Complete sample fixtures

Manifests in this section are inputs for Lua testing. Do not run `kubectl apply` on them: this lesson provides no Delivery CRD or operator, and mocked status does not replace controller-written state.

Fixture `testdata/no-status.yaml`:

~~~yaml
apiVersion: platform.example.com/v1alpha1
kind: Delivery
metadata:
  name: catalog
  namespace: delivery-lab
  generation: 2
spec:
  release: catalog-v2
~~~

Expected result is `Progressing`, message `Waiting for controller status`.

Fixture `testdata/stale-ready.yaml`:

~~~yaml
apiVersion: platform.example.com/v1alpha1
kind: Delivery
metadata:
  name: catalog
  namespace: delivery-lab
  generation: 2
spec:
  release: catalog-v2
status:
  observedGeneration: 1
  conditions:
    - type: Ready
      status: "True"
      observedGeneration: 1
      reason: ChecksPassed
      message: Previous delivery was ready
      lastTransitionTime: "2026-11-30T01:00:00Z"
~~~

Expected result is `Progressing`, message `Waiting for current generation`. This case catches scripts that only search for `Ready=True`.

Fixture `testdata/healthy.yaml`:

~~~yaml
apiVersion: platform.example.com/v1alpha1
kind: Delivery
metadata:
  name: catalog
  namespace: delivery-lab
  generation: 2
spec:
  release: catalog-v2
status:
  observedGeneration: 2
  conditions:
    - type: Ready
      status: "True"
      observedGeneration: 2
      reason: ChecksPassed
      message: Delivery checks passed
      lastTransitionTime: "2026-11-30T01:05:00Z"
~~~

Expected result is `Healthy`, message `Delivery checks passed`. From this fixture, create another variant with top-level `observedGeneration: 2` and condition `observedGeneration: 1`; the result must revert to `Progressing`.

Fixture `testdata/failed-with-ready.yaml`:

~~~yaml
apiVersion: platform.example.com/v1alpha1
kind: Delivery
metadata:
  name: catalog
  namespace: delivery-lab
  generation: 2
spec:
  release: catalog-v2
status:
  observedGeneration: 2
  conditions:
    - type: Ready
      status: "True"
      observedGeneration: 2
      reason: ChecksPassed
      message: Delivery checks passed
      lastTransitionTime: "2026-11-30T01:05:00Z"
    - type: Failed
      status: "True"
      observedGeneration: 2
      reason: VerificationFailed
      message: External verification failed
      lastTransitionTime: "2026-11-30T01:06:00Z"
~~~

Expected result is `Degraded`, message `External verification failed`. Reverse the two conditions' order and re-run to verify precedence rules.

For real operators, fixtures should originate from objects observed in a test cluster, scrubbed of sensitive fields while keeping full status needed for evaluation. Hypothetical fixtures here illustrate the algorithm; they do not verify another product's contract.

## 12. Running tests with Argo CD's mechanism

To contribute a health check to Argo CD source or verify with the official suite, organize files in a version-matched checkout:

~~~text
resource_customizations/
└── platform.example.com/
    └── Delivery/
        ├── health.lua
        ├── health_test.yaml
        └── testdata/
            ├── no-status.yaml
            ├── stale-ready.yaml
            ├── healthy.yaml
            └── failed-with-ready.yaml
~~~

`health.lua` holds the Lua snippet from the config block without YAML indentation or ConfigMap keys. `health_test.yaml` for the four fixtures above:

~~~yaml
tests:
  - inputPath: testdata/no-status.yaml
    healthStatus:
      status: Progressing
      message: Waiting for controller status

  - inputPath: testdata/stale-ready.yaml
    healthStatus:
      status: Progressing
      message: Waiting for current generation

  - inputPath: testdata/healthy.yaml
    healthStatus:
      status: Healthy
      message: Delivery checks passed

  - inputPath: testdata/failed-with-ready.yaml
    healthStatus:
      status: Degraded
      message: External verification failed
~~~

At the root of the Argo CD source checkout, with a dev environment meeting that version's requirements, run:

~~~shell
go test -v ./util/lua/
~~~

This command is for an Argo CD source checkout, not an application-manifests-only repo. Documentation details this fixture structure and test command for custom health check contributions. [Guide to contributing health checks](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/)

Add the remaining matrix rows before considering the test suite complete. Save actual test output alongside the checkout version. Running a script through a standalone Lua interpreter only checks partial syntax; it does not prove compatibility with Argo CD's runtime environment, `obj` marshaling, and output validation.

Examples in this lesson are instructions for building lab exercises, not a report claiming any cluster or test suite has already been run.

## 13. Integration verification with a real operator

After replacing group/kind and logic with a real CRD's contract, execute in a test environment with a running operator:

1. Record versions and save the CR's status before making changes.
2. Confirm the Application actually manages that CR and Argo CD can read the resource.
3. Add the custom health rule to Argo CD's config source and verify the key and body appear in the effective ConfigMap.
4. Refresh Application status in Argo CD and inspect the CR's own health.
5. Cross-check the health message against status, generation, conditions, and operator logs.
6. Make a valid spec change in Git and observe the transition window before the operator updates status.
7. Run a controlled failure case and a recovery case per operator guidance.
8. Check impact on the Application and the team's deployment wait workflow.

Gather evidence with read commands, substituting real resource, namespace, and name:

~~~shell
kubectl -n delivery-lab get deliveries.platform.example.com catalog -o yaml
argocd app get catalog-delivery --refresh
argocd app resources catalog-delivery
~~~

Take plural resource names from the actual CRD/API; do not guess by appending `s` to every kind. Application name does not have to match CR name either.

Refresh triggers re-evaluation; it does not generate status for the operator. If auto-sync is enabled on the Application, Git edits may also trigger reconciliation per active policy; note sync settings when interpreting lab runs.

In the spec-edit test, you should observe a waiting state instead of staying Healthy on old results. Once the controller updates generation and Ready, the result transitions to Healthy. That verifies the exact problem freshness checks are meant to solve.

## 14. Diagnosing unexpected results

| Symptom | Evidence to read | Remediation direction |
| --- | --- | --- |
| Custom check appears not to run | ConfigMap key, group/kind, effective install config | Fix key name or overriding config source |
| Stuck waiting on current generation | Current generation, `observedGeneration` fields, operator logs | Verify whether controller implements assumed contract |
| Ready=True yet still Progressing | Ready generation, top-level `observedGeneration`, precedence branch | Distinguish stale signal from another blocking condition |
| CR stays Healthy right after spec edit | Stale data fixture and freshness logic | Fix assessment or status contract |
| Lua error or invalid output appears | Syntax, return table, condition types, supported statuses | Reproduce with full fixture in test harness |
| CR Healthy yet service not serving | Ready meaning and what operator actually checks | Add signals in controller or external checks |
| Child resources fail while CR Healthy | Does CR status reflect child failure? | Adjust operator or evaluation per published evidence |
| Edited configuration disappears | Git source, Helm, or Argo CD managing operator | Edit the authoritative config source |

Do not conclude "Argo CD ignores failing Pods" solely from CR color. CR health is not an arbitrary traversal over every child resource. If the operator considers an old failed Pod normal during replacement, CR Ready may still be valid; if an essential serving Pod fails and status omits it, that is a gap in the observability contract.

Also inspect sync status and operation outcomes separately. Health checks describe live state per written rules; they do not prove Git manifests match, replace diffing, or guarantee the latest operation succeeded.

## 15. Managing changes and rollback

Store the script, status contract description, fixtures, and matching operator version together. Reviewers should see why a condition yields Degraded or why a field is mandatory, rather than just a long Lua string in a ConfigMap.

Before upgrading the operator, capture new status samples and rerun the matrix. Small shifts like a new condition, different generation style, or keeping Ready during updates can break old assessments. Before upgrading Argo CD, review bundled health checks in the new release to see whether your override is still needed or masks upstream improvements.

When rolling back a problematic custom check, revert only the added key through the managed config source. Do not delete the entire `argocd-cm`. Afterward, re-observe resource health, messages, and Application health, as removing an override returns the resource to the running version's default behavior.

If the CR previously had no assessment, removing the script will not restore an equivalent check. Deployment workflows waiting on that CR's health must also be reviewed. Clearly record the change so on-call operators understand why statuses or wait timings changed.

## 16. Practice exercise and completion criteria

Pick a real CRD in your team's test environment and write a brief profile listing group/kind, operator version, status fields to read, and meaning of each condition. If no real controller is available, run only the fixture portion using the Delivery model and explicitly state that limitation.

Deliver the following artifacts:

- A status mapping table grounded in operator documentation or code.
- A health script with missing-status handling, stale-data handling, and explicit precedence.
- Fixtures for Healthy, Progressing, Degraded, and Suspended if supported by the API.
- Test cases for `Ready=True` from an old generation and swapped condition order.
- Integration evidence for a spec change, if an operator and test cluster are available.
- Rollback steps specifically for the added health configuration.

Self-check with three questions: "What data permits returning Healthy?", "How do we know that data belongs to the current spec?", and "What happens when the data does not exist yet?" If any question lacks an answer, the evaluation is not grounded enough to serve as an operational signal.

Custom health assessments are valuable when they accurately turn a controller's status contract into signals a team can trust. Their worth lies in identifying waiting, failing, and ready states from concrete data with well-understood limits.
