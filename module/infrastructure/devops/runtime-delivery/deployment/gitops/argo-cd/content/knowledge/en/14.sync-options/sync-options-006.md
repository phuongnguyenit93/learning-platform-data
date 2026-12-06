# Limiting Schema Validation Bypass to Verified Cases

`Validate=false` is an exception for how the sync tool validates manifests, not a way to tell Kubernetes to accept arbitrary contents. When a schema error appears, you must identify the exact layer reporting the error and prove why skipping the corresponding check is appropriate for that resource.

A justified exception is typically tied to an API with open-ended data or a server-side apply workflow managing a partial existing object. A misspelled field name, wrong data type, missing CRD, or admission rejection requires a different fix. This lesson helps bound the exception and verify results using both API messages and returned objects.

## 1. Identifying the Validation Layers

A manifest passes through multiple steps before becoming live state:

~~~text
Git / Helm / Kustomize / plugin
               |
               v
Parse YAML/JSON and render manifests
               |
               v
Resolve API group, version, kind, and discovery
               |
               v
Check schema according to tool mechanism
               |
               v
Request to Kubernetes API
               |
               v
Decoding, validation, admission, and API rules
               |
               v
Persist object, controller processes, and status updates
~~~

The diagram illustrates responsibilities, not a guarantee that every version executes the exact same internal sequence. In particular, modern tools may use field validation on the API server side instead of part of local validation.

`Validate=false` does not fix syntax errors in Helm templates, create missing CRDs, grant API permissions, or disable cluster admission controllers.

To choose the right exception, read the full error: which resource, which field, the message from which component, and which step could not complete.

## 2. Meaning of `Validate=false` in Argo CD

Example on a single resource:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Validate=false
~~~

Argo CD uses this option to control validation in the corresponding sync path. Documentation describes it in the context of `kubectl apply --validate=false`, where certain APIs with open-ended data/`RawExtension` require appropriate handling. [Disable Kubectl Validation](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#disable-kubectl-validation)

Do not broaden this into "disable all schema checks on the cluster." Kubernetes still enforces requirements on data types, names, update constraints, and admission.

Nor should you assert it always affects only client-side validation across all versions. Newer `kubectl` versions can send field validation choices to the server; exact execution depends on the bundled tool version and target server.

In Argo CD's current handling code, validation is an input to apply/create operations and is computed from the global configuration alongside the target annotation. Other method branches must be checked separately. [Validation handling code in resource operations](https://github.com/argoproj/argo-cd/blob/master/gitops-engine/pkg/utils/kube/resource_ops.go)

## 3. Distinguishing `strict`, `warn`, and `ignore`

Kubernetes has a field validation mechanism for unrecognized or duplicate fields in a request. Common levels:

| Level | How Unknown/Duplicate Fields Are Handled |
| --- | --- |
| Strict | Rejects the request when such fields are detected |
| Warn | May accept the request while returning warnings |
| Ignore | May silently drop or ignore those fields without warning |

Modern `kubectl` accepts `--validate=true` as strict and `--validate=false` as ignore. In older versions, this flag was historically tied to local checking; do not use old descriptions to infer all current behavior. [Kubernetes API Concepts: Field Validation](https://kubernetes.io/docs/reference/using-api/api-concepts/#validation-for-unrecognized-or-duplicate-fields)

Crucially, "request accepted" does not mean "every field was persisted." If a manifest has `datta` instead of `data`, ignore mode can silently drop the misspelled part. The operator sees no command error, yet the ConfigMap lacks the intended contents.

A wrong type on a known field is a different situation. The API can reject it, such as sending a number where a string is required. Choosing ignore for unknown fields does not make an invalid type valid.

## 4. What This Option Does Not Bypass

| Error or Condition | Is `Validate=false` the Fix? |
| --- | --- |
| Unparseable YAML | No; fix the source or template |
| Wrong `apiVersion`/`kind` | Does not supply a missing API |
| CRD not installed | Does not create the CRD |
| Missing create/patch/update permissions | Does not replace RBAC |
| Wrong data type on a required field | The API may still reject it |
| Immutable field violation | Does not allow arbitrary edits |
| Admission policy rejection | Does not disable the policy |
| Insufficient quota | Does not grant additional quota |
| Image cannot be pulled | Does not fix runtime |
| Missing health check | Does not create a health assessment |

Admission inspects requests against cluster policies; if an admission component rejects a request, it will not be accepted merely because the client disabled validation. [Kubernetes Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/)

If the error is genuinely an organization policy rule, adjust the manifest or policy through proper authority. Do not use `Validate=false` as a mechanism to bypass those rules.

## 5. Placing the Exception on a Verified Resource

Prefer a per-resource annotation:

~~~yaml
apiVersion: example.platform.io/v1
kind: PayloadEnvelope
metadata:
  name: external-settings
  namespace: integration-lab
  annotations:
    argocd.argoproj.io/sync-options: Validate=false
spec:
  payload:
    providerOption: example
~~~

`PayloadEnvelope` is a hypothetical kind to illustrate annotation placement. It is not a CRD provided in this lesson and cannot be applied if the environment lacks that API.

An exception should have a record:

| Item | What Needs to Be Known |
| --- | --- |
| Resource | Group, version, kind, namespace, and name |
| Reproduced error | Field and verbatim original message |
| API contract | What data the CRD schema/controller docs permit |
| Versions | Argo CD, related tools, Kubernetes, and CRD |
| Verification result | What the server accepts and actually persists |
| Scope | Why only this resource needs the exception |
| Revocation plan | When checks can be re-enabled |

Do not turn an error on one custom resource into a validation-bypass setting for an entire Application containing many unassessed Deployments, Services, and Secrets.

## 6. Application-Level Configuration Has Broader Scope

Argo CD also supports sync options at the Application level:

~~~yaml
spec:
  syncPolicy:
    syncOptions:
      - Validate=false
~~~

When choosing this scope, you must evaluate every resource in the Application and any resources added later. A long-lived broad option makes it easy for new typos to go undetected at a layer where checks are actually valuable.

If the target is only a single CR, placing it on the resource is usually easier to explain and revoke. Read the final rendered manifest to ensure the annotation lands on the right object.

Do not assume setting `Validate=true` on a resource overrides every disable setting at a higher level. In the current processing path, validation also depends on the shared value; the cleanest revocation is removing the unnecessary exception from the levels disabling it.

With Helm/Kustomize, the annotation source may be a chart template, values, or a patch. Edit that authoritative source instead of editing the live object only to have the next sync overwrite it.

## 7. Distinguishing from `SkipDryRunOnMissingResource`

The two options solve different problems:

| Option | Targeted Problem |
| --- | --- |
| `Validate=false` | How schema/fields are validated during sync operations |
| `SkipDryRunOnMissingResource=true` | Dry-run encountering a resource type not yet in discovery at that moment |

If the CRD is applied in the same sync run, Argo CD has logic to skip dry-run for the corresponding custom resource as documented. If the CRD is created later by another controller, you must design dependencies and readiness timing. [Skip Dry Run for New Custom Resource Types](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#skip-dry-run-for-new-custom-resources-types)

Do not add both options out of habit when encountering:

~~~text
the server could not find the requested resource
~~~

First verify `apiVersion`/`kind`, whether the CRD exists, whether the version is served, and whether discovery can read it. If the API does not exist at real apply time, skipping dry-run or validation still will not create an endpoint to store the resource.

Similarly, an unreachable OpenAPI error may stem from connectivity, authentication, or version mismatch. Turning off checks without investigating can hide a real issue that needs fixing.

## 8. Open-Ended Data and `RawExtension` Cases

Some APIs allow configuration without a fixed set of fields under a specific branch. You may encounter embedded data or `RawExtension`. Read the CRD/API docs to know exactly which branch is open and which branches remain schema-bound.

Conceptual schema example:

~~~yaml
type: object
properties:
  spec:
    type: object
    properties:
      payload:
        type: object
        x-kubernetes-preserve-unknown-fields: true
~~~

This is an illustrative schema fragment, not a complete CRD. It shows `payload` has specific unknown-field handling in the API contract.

That an API allows an open data region does not automatically prove validation must be disabled. With compatible schemas and tools, validation may work normally. Add an exception only after reproducing a mismatch between the check and data the API genuinely permits.

Do not intentionally write invalid schemas to create a need for `Validate=false`. If a CRD has a buggy schema, fixing or upgrading the CRD/controller may be the proper solution.

Kubernetes has pruning and `preserve-unknown-fields` mechanisms per schema branch. Unknown fields can be stripped if not preserved per the contract. [CustomResourceDefinitions: Controlling Pruning](https://kubernetes.io/docs/tasks/extend-kubernetes/custom-resources/custom-resource-definitions/#controlling-pruning)

## 9. Server-Side Apply with Partial Manifests

Argo CD documentation mentions using server-side apply for a partial manifest of an existing object, paired with `Validate=false` when needed.

Conceptual example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shared-api
  namespace: validation-lab
  annotations:
    argocd.argoproj.io/sync-options: ServerSideApply=true,Validate=false
spec:
  replicas: 3
~~~

This is not a complete manifest to create a new Deployment from scratch. It only makes sense in a workflow explicitly designed to manage a subset of an existing live object, where the remaining fields are supplied and maintained properly.

Verify:

- The Deployment already exists with a complete configuration.
- Who owns `replicas` and the remaining fields in `managedFields`.
- What the field manager of this apply run is.
- Whether fields omitted from the manifest could be deleted due to prior ownership.
- What effect client-side apply migration has in the running version.
- Whether HPA or another controller manages `replicas`.

Do not convert a full manifest previously managed by the same manager into a manifest containing only `replicas` and assume omitted fields are always preserved. Server-side apply tracks field ownership; omitting fields can signify removing them from management.

Skipping schema checks does not resolve that design conflict. This option pair must be tested against an ownership model matching your environment. [Server-Side Apply in Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#server-side-apply)

## 10. Read the Final Manifest Instead of Only Source Files

Before concluding an exception is needed, fetch the manifests generated by Argo CD:

~~~shell
argocd app manifests validation-lab --app-namespace argocd
argocd app get validation-lab --app-namespace argocd -o yaml
~~~

If checking a specific revision, pass the corresponding revision/source flags to match the inputs of the operation under investigation.

Errors often originate during rendering:

| Source | Example |
| --- | --- |
| Helm values | Number emitted into a string field because the template lacks quotes |
| Kustomize patch | Wrong path or wrong type written |
| Multiple sources | One object overwritten by a subsequent source |
| Plugin | Generates an `apiVersion` or field unsuitable for the cluster |
| ApplicationSet template | Passes a template string into a boolean/object improperly |

Fixing the input or rendering logic is usually better than disabling output checks. If the API expects a string while the source input is numeric, the template should produce a valid string—do not ask the API to change types just because initial values were numeric.

Do not paste manifests containing Secrets or sensitive data into public logs during troubleshooting. Save only the parts needed to identify the error.

## 11. Using Server Dry-Run to Test a Hypothesis

A useful test is sending the manifest to the exact API server in server dry-run mode:

~~~shell
kubectl -n validation-lab apply --dry-run=server --validate=true -f candidate.yaml -o yaml
kubectl -n validation-lab apply --dry-run=server --validate=false -f candidate.yaml -o yaml
~~~

Compare results with the same manifest, cluster, and method. Server dry-run passes through corresponding request stages without persisting the object under Kubernetes' mechanism. [Kubernetes API Concepts: Dry-run](https://kubernetes.io/docs/reference/using-api/api-concepts/#dry-run)

Even so, a local `kubectl` test does not automatically prove Argo CD shares the same:

- Library/tool versions.
- Service account and permissions.
- Field manager.
- Client/server-side apply method.
- Migration and sync options.
- Rendered manifest contents.

Record those differences when using results for investigation. To draw conclusions about Argo CD, you must also test the operation in the corresponding lab environment.

Do not equate `argocd app sync --dry-run` with every detail of `kubectl --dry-run=server`. The two tools have distinct processing paths; read the exact semantics for your version before interpreting.

## 12. Preparing a Lab with Three Distinct Outcomes

The lab uses a dedicated namespace `validation-lab` and ConfigMaps. The namespace must exist before testing server dry-run; a ConfigMap dry-run does not automatically create the destination namespace.

Prepare test files outside the source directory that Argo CD renders automatically:

~~~text
lab-fixtures/
  valid-configmap.yaml
  invalid-type.yaml
  unknown-field.yaml

apps/validation-lab/
  configmap.yaml
~~~

Do not place intentionally invalid files inside the application path outside the planned test step. A directory source may read multiple YAML files at once, making results depend on more than the file under study.

Record versions:

~~~shell
argocd version
kubectl version -o yaml
kubectl apply --help
~~~

Keep standard apply for the baseline cases without adding `Replace`, `Force`, or `SkipDryRunOnMissingResource`. Use a manual Application with no other CI sending operations.

Goals:

| Case | What to Prove |
| --- | --- |
| Valid manifest | Passes inspection with validation enabled |
| Wrong type on known field | Disabling validation does not guarantee request acceptance |
| Misspelled field name | Ignore may let the request succeed while dropping the intended field |

## 13. Case A: Valid Manifest Needs No Exception

File `valid-configmap.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: validation-valid
  namespace: validation-lab
data:
  attempts: "5"
  mode: lab
~~~

Run:

~~~shell
kubectl apply --dry-run=server --validate=true -f ./lab-fixtures/valid-configmap.yaml -o yaml
~~~

The expected outcome is that the server accepts the test request and returns an object with the corresponding `data`. Metadata fields or defaults may be added per API handling.

This case confirms connectivity/permissions/method allow basic validation. If it fails, resolve the failure before comparing `Validate=false`; namespace or permission errors invalidate any conclusions about schema validation.

Do not add `Validate=false` to a valid manifest simply because another resource in the project once needed an exception.

## 14. Case B: Wrong Type Is Still Rejected

File `invalid-type.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: validation-invalid-type
  namespace: validation-lab
data:
  attempts: 5
~~~

`ConfigMap.data` requires string values. In this file, `5` is a YAML number, unlike `"5"`.

Test:

~~~shell
kubectl apply --dry-run=server --validate=false -f ./lab-fixtures/invalid-type.yaml -o yaml
~~~

Expect it is not accepted as a valid ConfigMap solely because of `--validate=false`. Read the actual message; error formatting may vary by version and decoding/validation layer.

Record:

- Exit code.
- Field flagged in the error.
- Whether the message indicates a decoding/data-type error or another error.
- Whether any test object was persisted.

Server dry-run does not save objects. If this name already existed from another run, distinguish it from the current test object instead of using name existence as a conclusion.

The fix is converting the value to a string matching the API contract and re-testing with validation enabled. Do not add force, replace, or blanket diff ignores to mask a wrong field.

## 15. Case C: Unknown Fields Can Be Silently Dropped

File `unknown-field.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: validation-unknown-field
  namespace: validation-lab
datta:
  expected: present
~~~

`datta` is an intentional typo; the correct field is `data`.

Test strict:

~~~shell
kubectl apply --dry-run=server --validate=true -f ./lab-fixtures/unknown-field.yaml -o yaml
~~~

In an environment supporting corresponding strict field validation, expect an unknown-field error.

Test ignore:

~~~shell
kubectl apply --dry-run=server --validate=false -f ./lab-fixtures/unknown-field.yaml -o yaml
~~~

The request may be accepted, yet lack the intended ConfigMap data. You must inspect the returned object—specifically `data` and the misspelled field. An annotation containing a copy of the input does not mean the API saved `datta` as an effective field.

You can read structured output in PowerShell:

~~~powershell
$previewRaw = kubectl apply --dry-run=server --validate=false -f ./lab-fixtures/unknown-field.yaml -o json
$previewExitCode = $LASTEXITCODE

if ($previewExitCode -ne 0) {
    throw "Ignore test failed. Code: $previewExitCode"
}

$preview = ($previewRaw -join [Environment]::NewLine) | ConvertFrom-Json
Write-Output "Object: $($preview.kind)/$($preview.metadata.name)"
Write-Output 'Data returned by API:'
$preview.data | ConvertTo-Json -Depth 10
~~~

The successful exit in this case illustrates what is lost when skipping strict checks. It is not a reason to accept typos in real manifests.

Fix `datta` to `data` and re-run strict. The ultimate goal is a correct manifest, not getting exit code 0 at any cost.

## 16. Verifying the Annotation in the Argo CD Lab

In path `apps/validation-lab`, valid baseline:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: validation-marker
  namespace: validation-lab
data:
  attempts: "5"
  release: A
~~~

Sync the baseline using the Application configured with the proper source and destination. Verify live data before introducing the invalid case.

Then, in a separate lab revision, add the annotation and intentionally change `attempts` to a number:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: validation-marker
  namespace: validation-lab
  annotations:
    argocd.argoproj.io/sync-options: Validate=false
data:
  attempts: 6
  release: B
~~~

Inspect rendered manifests and perform a real sync in the lab:

~~~shell
argocd app manifests validation-lab --app-namespace argocd
argocd app sync validation-lab --app-namespace argocd --prune=false --dry-run=false
argocd app get validation-lab --app-namespace argocd --show-operation -o yaml
kubectl -n validation-lab get configmap validation-marker -o yaml
~~~

Check the exit code of each command. Expect that wrong-typed data does not become a valid ConfigMap merely due to the annotation. If Argo CD blocks at the diff/render step before apply, record that exact layer; do not claim the API accepted the request without evidence.

The server dry-run test earlier identifies the API contract, while the Argo CD case determines the sync path behavior of your installation.

Do not assume other resources are rolled back if this operation fails. Multi-object sync is not an atomic transaction; inspect each affected resource.

## 17. Fixing the Error and Revoking the Unnecessary Exception

Fix the source to:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: validation-marker
  namespace: validation-lab
data:
  attempts: "6"
  release: B
~~~

Do not keep `Validate=false` because this ConfigMap has no verified exception reason. Commit/push the fix, inspect the manifest, and sync with normal validation configuration.

Verify:

- The Application no longer has a broad `Validate=false`.
- The resource manifest no longer has the validation-bypass annotation.
- The operation uses the fixed revision.
- Live data has `attempts` as a string and `release` as `B`.
- No errors are hidden by other ignore rules.

If the `sync-options` key contains other valid options, remove only `Validate=false` and preserve intentional options. Do not delete the entire key without reading its contents.

For a genuine CR exception, retain it until the root cause is fixed or a newer tool/schema version is verified to handle it. Then revoke it with an evidenced change, rather than relying solely on a recent operation being `Succeeded`.

## 18. Verifying a Positive Exception for a Real API

If a team has a resource that genuinely requires `Validate=false`, build a verification case from that API's contract:

1. Take a minimal yet meaningful manifest containing no sensitive data.
2. Record the CRD/controller version and current schema.
3. Reproduce the error under normal validation.
4. Confirm the error stems from the check to bypass, not from the API rejecting the object.
5. Test the appropriate API path and read the returned object to verify fields are preserved.
6. Execute the Argo CD operation in a test environment.
7. Re-read the live object alongside controller status.
8. Test the behavior that data is expected to produce.
9. Restrict the annotation to the verified resource.

Without such a real CRD, there is no need to install an old product just to recreate a `RawExtension` error like a historical example. The three lab cases suffice to understand the limits; real positive cases must be grounded in the APIs actually in use.

An accepted exception must prove both "the default check is inappropriate here" and "the data remains valid and is properly understood by the API/controller." Either one alone is insufficient.

## 19. Supplementing Appropriate Checks Alongside an Exception

When disabling an unsuitable check layer, still keep valuable checks in place:

| Check Target | Evaluation Method |
| --- | --- |
| YAML/JSON rendering | Parses cleanly, accurate identity and inputs |
| Actual CRD schema | Correct served version, open/closed branches understood |
| Required data | Fixtures or checks matching the API contract |
| API server | Appropriate dry-run, admission, and validation |
| Persisted object | Required fields remain present, not pruned |
| Controller | Conditions/status and logs reflect proper processing |
| Application behavior | Functional testing of actual outcomes when needed |

Do not write a test suite that merely asserts the annotation has the exact string `Validate=false`. What matters is which data is accepted, which invalid data is still caught, and what the final state means.

If using a schema validator in CI, pick the right versioned schemas and configure open scopes matching the API. Outdated schemas can cause false positives; skipping all CRs altogether can miss real bugs. Document choices so reviewers understand coverage.

## 20. Diagnosing When an Exception Does Not Give the Expected Result

| Symptom | Check Next |
| --- | --- |
| Annotation present yet YAML error remains | Error occurs before sync validation step |
| Reports kind/resource does not exist | CRD, served version, discovery, and dependency order |
| Still fails with type error | API field contract, not just unknown fields |
| Admission still rejects | Corresponding policy rules and docs |
| Command succeeds yet field disappears | Unknown field/pruning, typo, or schema not preserving that branch |
| SSA partial deletes or misses fields | Field ownership, manager, migration, and pre-apply object |
| Single file is valid yet Argo CD still errors | Final rendered manifest and other sources |
| Removed annotation yet validation stays off | Application/operation-level options still effective |
| `kubectl` apply works, Argo CD fails | Permissions, versions, manager, rendering, and different method |
| Sync succeeds yet controller does not process | Status, CR contract, and actual persisted data |

Do not enable `Validate=false`, `SkipDryRunOnMissingResource`, `Force`, and `Replace` simultaneously just to make messages go away. Each choice needs its own reason; changing multiple mechanisms at once makes it hard to pinpoint what actually fixed the issue.

Before identifying the failing layer, preserve the original message and minimize the manifest to a small reproducer. Fixing the specific root cause keeps exceptions tighter than an Application-wide switch.

## 21. Completion Criteria

After this lesson, you should have:

- A diagram or description of validation layers and where the exception takes effect.
- Results from the valid manifest case with validation enabled.
- Results from the wrong-type case even with `false` selected.
- Results from the unknown-field case alongside the object returned by the server.
- Evidence that the annotation applies only to the selected scope in Argo CD.
- The manifest fix and revocation of the unnecessary exception.
- An API contract record if a real-world exception still must be retained.

Self-check with these questions: "Which error is being skipped?", "Does the API actually store the field I want?", "If the resource is created fresh rather than updated, is the manifest still complete?", and "Which layers still retain authority to reject the request?".

You have used `Validate=false` appropriately when you can explain the reason, scope, positive/negative verification, and revocation path. A command's success is data for analysis; the object and controller behavior are what tell you whether the configuration achieved intent.
