# Testing Custom Health Rules and Avoiding False Positives

## Lesson Objectives

After this lesson, you will be able to build test suites for Lua health checks, detect stale Ready conditions not belonging to the current generation, and verify error or missing-data states. You will also distinguish test fixtures from evidence that a rule is installed and working properly in Argo CD.

This lesson belongs to the **Application Health** chapter of module `DEVOPS_ARGO_CD`. Examples use a hypothetical kind to clarify contracts and tests; it is neither an existing CRD nor a generic health check for every operator.

## 1. Start with cases that must never report Healthy

A health check can execute cleanly without errors yet return the wrong result. The dangerous failure mode is reporting Healthy when the controller has not processed a new spec or when the resource already has a failure condition.

Example:

```text
metadata.generation = 8
status.observedGeneration = 7
Ready=True still describes generation 7
→ No evidence yet that generation 8 is healthy
```

If a script simply searches for any `Ready=True` and returns immediately, a pipeline may proceed prematurely. Good tests intentionally construct scenarios prone to false positives, rather than passing only one Healthy resource and checking that the script returns Healthy.

Argo CD documentation advises understanding the controller's status contract and checking `observedGeneration` if the API uses that field properly. [Custom Health Checks](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/#custom-health-checks).

## 2. Write the contract before writing Lua

For the hypothetical kind `demo.example.com/Widget`, this lesson defines a custom contract:

| Data | Meaning in example |
| --- | --- |
| `metadata.generation` | Requested spec generation |
| `status.observedGeneration` | Generation processed by controller to write status |
| `conditions[].observedGeneration` | Generation described by that condition |
| Current `Ready=True` | Readiness condition confirmed by controller |
| Current `Failed=True` | Failure under example contract |
| Current `Reconciling=True` | Controller still processing; do not accept Healthy yet |
| Current `Suspended=True` | Controller confirmed suspended state |

This lesson requires numeric generations, Kubernetes string-typed condition statuses like `"True"`, and the condition types defined above. Real operators may use different schemas or semantics; substitute contracts and tests accordingly.

Do not assume `Ready=False` always means permanent failure. Under this lesson's contract, unready without `Failed=True` is treated as waiting. If a real API distinguishes failure via another reason or phase, include that evidence in the decision logic.

## 3. Choose an explicit decision order

An illustrative decision tree:

```mermaid
flowchart TD
    D[Deleting?] -->|Yes| P[Progressing]
    D -->|No| G[Current generation/status valid?]
    G -->|No| P
    G -->|Yes| F[Current Failed=True?]
    F -->|Yes| E[Degraded]
    F -->|No| S[Current Suspended=True?]
    S -->|Yes| U[Suspended]
    S -->|No| R[Current Reconciling=True?]
    R -->|Yes| P
    R -->|No| H[Exactly one current Ready=True?]
    H -->|Yes| O[Healthy]
    H -->|No| P
```

The decision does not depend on which condition appears first in the list. If `Ready=True` and `Failed=True` coexist for the current generation, the example prioritizes failure. If the controller is still `Reconciling`, it does not use a potentially conflicting `Ready=True` to report completion.

This is the lesson's policy to illustrate testing, not a substitute for every controller's contract. For an API allowing `Ready=True` while partial reconciliation occurs and the service remains releasable, a team may need different criteria and tests proving that distinction.

## 4. Design a fixture matrix before optimizing the script

| Scenario group | Outcome per lesson contract |
| --- | --- |
| New resource without status | Progressing |
| Stale `observedGeneration` | Progressing |
| Top-level generation matches but Ready condition is stale | Progressing |
| Current `Ready=True`, no blocking conditions | Healthy |
| Current `Failed=True`, even with `Ready=True` | Degraded |
| Current `Reconciling=True` | Progressing |
| Current `Suspended=True` | Suspended |
| `Ready=False`, `Unknown`, or missing Ready | Progressing |
| Ready uses boolean `true` instead of string | Must not be Healthy |
| Missing/malformed metadata or status | Must not crash or report Healthy |
| `deletionTimestamp` present | Must not be Healthy |
| Reordered conditions | Outcome unchanged |
| Duplicate current Ready conditions | Must not arbitrarily pick one to report Healthy |

These tests verify semantic boundaries. You do not need to test every single line in isolation, but every condition required to accept Healthy should have a negative case violating it.

If a contract includes `status.suspend`, phases, or additional reasons, add cases matching the real API. Avoid guessing extensions for other resource shapes without corresponding fixtures.

## 5. Illustrative Lua defaulting to waiting

File `health.lua` for hypothetical Widget:

```lua
local hs = {
  status = "Progressing",
  message = "Waiting for current Ready condition"
}

if type(obj.metadata) ~= "table" then
  return hs
end
if obj.metadata.deletionTimestamp ~= nil then
  hs.message = "Resource is terminating"
  return hs
end

local generation = obj.metadata.generation
if type(generation) ~= "number" or type(obj.status) ~= "table" then
  hs.message = "Waiting for current generation"
  return hs
end
if type(obj.status.observedGeneration) ~= "number" or
   obj.status.observedGeneration ~= generation then
  hs.message = "Waiting for current generation"
  return hs
end
if type(obj.status.conditions) ~= "table" then
  return hs
end

local readyCount = 0
local ready = false
local failed = false
local suspended = false
local reconciling = false

for _, condition in ipairs(obj.status.conditions) do
  if type(condition) == "table" and
     type(condition.observedGeneration) == "number" and
     condition.observedGeneration == generation then
    if condition.type == "Ready" then
      readyCount = readyCount + 1
      ready = condition.status == "True"
    elseif condition.type == "Failed" and condition.status == "True" then
      failed = true
    elseif condition.type == "Suspended" and condition.status == "True" then
      suspended = true
    elseif condition.type == "Reconciling" and condition.status == "True" then
      reconciling = true
    end
  end
end

if failed then
  hs.status = "Degraded"
  hs.message = "Current generation has Failed=True"
elseif suspended then
  hs.status = "Suspended"
  hs.message = "Current generation is suspended"
elseif reconciling then
  hs.message = "Current generation is reconciling"
elseif readyCount == 1 and ready then
  hs.status = "Healthy"
  hs.message = "Current generation is ready"
end

return hs
```

The script does not default to Healthy when no failure is found. It only returns Healthy with positive qualifying evidence. Fixed messages here make branches easy to test; for real APIs, you can include controlled reason/message text while avoiding sensitive data leaks.

The example intentionally enforces strict types and generations per the hypothetical contract. Do not add loose type coercions so malformed fixtures look valid; explicitly decide which schema is supported.

## 6. Organizing tests using Argo CD's structure

In an Argo CD source checkout used for testing, the illustrative layout is:

```text
resource_customizations/
└── demo.example.com/
    └── Widget/
        ├── health.lua
        ├── health_test.yaml
        └── testdata/
            ├── healthy.yaml
            ├── stale-ready.yaml
            ├── failed-with-ready.yaml
            └── no-status.yaml
```

This is an Argo CD test workspace, not an application manifest directory synced by an Application. Do not place `testdata` into deployment sources and apply them like real resources.

Argo CD provides a test harness that loads `health.lua`, fixtures, and expected results. The bundled Rollout example shows how different status/generation scenarios and states are declared as separate test cases. [Example health_test.yaml](https://github.com/argoproj/argo-cd/blob/v3.6.3/resource_customizations/argoproj.io/Rollout/health_test.yaml).

For real rules, capture fixtures from a cluster running the real controller and preserve full needed status. Mask/replace sensitive fields only in ways that do not alter logic semantics; document the controller version and observed scenario.

## 7. Four complete fixtures for the example's core flow

File `testdata/healthy.yaml`:

```yaml
apiVersion: demo.example.com/v1
kind: Widget
metadata:
  name: demo
  namespace: health-lab
  generation: 8
spec:
  profile: lab
status:
  observedGeneration: 8
  conditions:
    - type: Ready
      status: "True"
      observedGeneration: 8
```

File `testdata/stale-ready.yaml`:

```yaml
apiVersion: demo.example.com/v1
kind: Widget
metadata:
  name: demo
  namespace: health-lab
  generation: 8
spec:
  profile: lab
status:
  observedGeneration: 8
  conditions:
    - type: Ready
      status: "True"
      observedGeneration: 7
```

The second fixture deliberately keeps top-level `observedGeneration` current while Ready is stale. It verifies the script does not check only one top-level marker and trust every nested condition to be fresh.

File `testdata/failed-with-ready.yaml`:

```yaml
apiVersion: demo.example.com/v1
kind: Widget
metadata:
  name: demo
  namespace: health-lab
  generation: 8
spec:
  profile: lab
status:
  observedGeneration: 8
  conditions:
    - type: Ready
      status: "True"
      observedGeneration: 8
    - type: Failed
      status: "True"
      observedGeneration: 8
```

File `testdata/no-status.yaml`:

```yaml
apiVersion: demo.example.com/v1
kind: Widget
metadata:
  name: demo
  namespace: health-lab
  generation: 8
spec:
  profile: lab
```

These are synthetic fixtures tailored to the lesson contract, not evidence of a real operator. They do not require installing CRDs or running a controller to test the Lua function with the harness.

## 8. Declaring both expected status and message

File `health_test.yaml`:

```yaml
tests:
  - inputPath: testdata/healthy.yaml
    healthStatus:
      status: Healthy
      message: Current generation is ready
  - inputPath: testdata/stale-ready.yaml
    healthStatus:
      status: Progressing
      message: Waiting for current Ready condition
  - inputPath: testdata/failed-with-ready.yaml
    healthStatus:
      status: Degraded
      message: Current generation has Failed=True
  - inputPath: testdata/no-status.yaml
    healthStatus:
      status: Progressing
      message: Waiting for current generation
```

Status is the core decision; message helps operators understand whether it is waiting on generation, Ready, or encountering Failed. Testing messages also ensures explanation changes get reviewed.

The four tests above are only the minimal set given concrete files in this lesson. For production rules, expand across the matrix: stale top-level generation, `Reconciling`/`Suspended`, `Ready=False`/`Unknown`, wrong data types, deletion, and duplicate conditions.

Do not report "all failure tests exist" simply because the harness passed these four cases. Know which boundary each case covers and what remains untested.

## 9. Running the harness in the right checkout and verifying test selection

From the root of an Argo CD source checkout matching your version, using the Go toolchain and dependencies required by that repository, run:

```bash
go test -v ./util/lua/
```

This is the documented command to test custom health checks in Argo CD source. It is not run from an arbitrary application repository directory. [Testing custom health checks](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/#way-2-contribute-a-custom-health-check).

At baseline v3.6.3, `TestLuaHealthScript` reads the customizations directory and compares outputs against `health_test.yaml`. You can use an appropriate Go test filter to focus, but verify output contains subtests for `demo.example.com/Widget` and all four fixtures. [Test harness v3.6.3](https://github.com/argoproj/argo-cd/blob/v3.6.3/util/lua/health_test.go).

A passing command reporting no matching tests does not prove the rule passed. Nor is a test valid if it reads a bundled `health.lua` different from the script you plan to put into `argocd-cm`.

Record the source version, script, and test output so reviewers can reproduce it. This lesson describes the process; creating this document does not imply tests were executed against your controller.

## 10. Check the runtime sandbox separately from fixture tests

An important difference in the illustrative v3.6.3 harness: the VM in fixture tests is initialized with `UseOpenLibs=true`. In Argo CD's live runtime, library access depends on configuration and by default differs from an unrestricted Lua environment.

Therefore, passing in the test harness does not automatically prove a script avoids libraries disabled in production. If a script uses extra libraries, test under matching VM constraints or verify in a staging Argo CD environment. [Lua runtime and health overrides](https://github.com/argoproj/argo-cd/blob/v3.6.3/util/lua/lua.go).

This lesson's example uses only basic operations such as `type`, `ipairs`, and field access. Calculating health requires no shell, network, or clock calls.

Running a local Lua interpreter on a laptop also fails to validate how Argo CD passes `obj`, validates outputs, or selects scripts. When runtime diverges from tests, inspect the concrete difference instead of opening libraries broadly to hide poorly understood errors.

## 11. Testing false-positive resistance via small mutations

Starting from the Healthy fixture, change exactly one condition per run:

| Mutation | What it proves |
| --- | --- |
| Increment generation without updating status | Stale Ready is rejected |
| Only Ready condition keeps old generation | Top-level status freshness alone is insufficient |
| Change Ready status to boolean `true` | Schema violation is not confused with string `"True"` |
| Add current `Failed=True` | Failure beats a conflicting Ready |
| Add current `Reconciling=True` | Does not report done while still reconciling per contract |
| Swap Ready/Failed order | Independent of list order |
| Duplicate current Ready | Does not arbitrarily choose among duplicate conditions |
| Add `deletionTimestamp` | Terminating state does not become Healthy |

A worthwhile way to verify test quality is temporarily removing the generation check or switching the default to Healthy in a separate scratch test and confirming negative tests catch the bug. Never put an intentionally broken version into deployment config.

Tests should guard requirements rather than merely mirroring implementation branches. If both script and expected outputs derive from the same wrong assumption about an operator, many tests can still pass together wrongly; anchor against the real controller contract and live fixtures.

## 12. Testing state transitions over time

Independent fixtures test single snapshots. A state sequence also confirms a new rollout cannot inherit Healthy from the prior revision:

```text
Generation 8: current Ready                     → Healthy
Spec moves to generation 9, status still at 8   → Progressing
Generation 9 reconciling                        → Progressing
Generation 9 has Failed=True                    → Degraded
Generation 9 reprocessed and properly Ready     → Healthy
```

This sequence is a lesson scenario for building tests, not a claim that every controller auto-retries or recovers identically. Real APIs may have other conditions or phases to model.

Also test when an old failure remains in status while current conditions have moved on. Do not let a stale error block recovery forever if the contract says it no longer applies; conversely, do not ignore a current error because an earlier stale Ready appeared first.

If a controller lacks fields to distinguish generations, a health script cannot query arbitrary child resources to compensate. Either improve the status contract or document the limits of what the rule can confirm.

## 13. Installing the rule cleanly and verifying the receiver

For the lesson's hypothetical kind, the configuration key takes the form:

```yaml
data:
  resource.customizations.health.demo.example.com_Widget: |
    # Tested health.lua contents
```

The comment is a placeholder, not a complete script to apply. In real installation, the content must match the reviewed/tested version verbatim; preserve all existing `argocd-cm` configuration and edit at the authoritative source such as Helm values, Operator CR, or self-managed Git manifests.

Verify group/kind, casing, and pattern. Do not apply a wildcard across an entire API group if tests only cover one kind. Also verify whether other customizations or bundled checks are selected or overridden.

You do not need to install a fake Widget CRD into a real cluster to complete the fixture exercise. For integration checks, use a real CR/operator in the lab with an accurate contract and a rule tailored to it.

## 14. Integration checks on a test Application

Once a real rule is installed in a prepared test environment, use an actual Application/resource to observe:

```bash
argocd app get health-rule-lab --refresh
argocd app get health-rule-lab -o tree=detailed
argocd app get health-rule-lab --show-operation
```

Read both the live resource with status/conditions and any health error logs. Check aspects outside unit fixtures:

- Was the right rule loaded and selected for the resource?
- Does the runtime snapshot match the schema and types tested?
- Does a spec change make health wait for the new generation as designed?
- Does the resource participate in Application aggregation, or is it affected by ignore/hook/exception rules?
- Is another resource determining overall Application health?

Raw Lua returning Healthy does not guarantee the outer health engine keeps that result in every situation, such as terminating resources. Read messages and actual version behavior to explain final results.

Do not manually patch status on production CRs to manufacture fixtures. Observe a controlled lab flow or use sanitized captured data.

## 15. Even passing health checks need scoped conclusions

A passing test suite means the script yields expected results on tested inputs. It does not prove the controller always updates status correctly, the app serves requests, or data is safe.

A change report should state:

```text
Supported API contract and controller versions
Criteria required for Healthy and remaining statuses
Real/synthetic fixtures, sources, and negative cases tested
Harness results and sandbox/runtime conditions
Group/kind scope of installed configuration
Integration evidence and remaining limitations
How to revert to prior customization if signals misbehave
```

When upgrading the operator, CRD, or Argo CD, rerun fixtures and check whether schemas or semantics changed. A renamed field or a manager changing how `observedGeneration` is written can make an old rule stall forever or emit false positives.

Do not fix a red test by flipping expected status to Healthy just to unblock a pipeline. Ask which data proves the resource satisfied the contract and collect the required evidence.

## 16. Self-check

A rule returns Healthy as soon as it sees `Ready=True`. The sole test uses generation 1 with `Ready=True`. When spec increments to generation 2, the controller still holds old status, yet the pipeline receives Healthy. Someone proposes defaulting to Healthy to avoid errors when status is absent.

Propose:

1. Which generation/conditions contract must be verified with the controller?
2. Which negative fixtures catch stale Ready and missing status bugs?
3. Why should condition ordering never decide whether failure or Ready wins?
4. Beyond passing the harness, what sandbox/runtime settings need checking?
5. What integration evidence and functional checks are still required before using health as a release gate?

You complete this lesson when you demonstrate **a rule that accepts Healthy only on qualifying data, rejects unclear or failing states, and runs properly in the target runtime**. Custom health then serves as a tested signal rather than a convenient green checkmark.
