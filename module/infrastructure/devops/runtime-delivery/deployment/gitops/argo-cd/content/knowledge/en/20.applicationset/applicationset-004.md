# Using Go Template and Checking Missing Parameters

## Objectives and Opening Scenario

An ApplicationSet can generate many Applications from environment, repository, or cluster data. When a data row is missing a namespace or revision, operators need to catch the error before a broken Application enters management.

For example, the template uses `{{.namespace}}` but a generator element only has `namesapce` due to a typo. Without checks, the error may surface late as an invalid value, wrong destination, or hard-to-explain discrepancy. Go Template with `missingkey=error` helps catch an important part of this problem right at render time.

However, enabling that option does not create a complete data schema on its own. A key that exists but is empty, mistyped, or contains an out-of-scope namespace still requires separate checks.

This lesson belongs to the DEVOPS_ARGO_CD scope: using Git as the source of desired state, with Argo CD generating and reconciling Applications for Kubernetes deployments. The goal is to make the contract between generator and template explicit, verifiable, and incapable of silently widening permissions when data is wrong.

After this lesson, learners can:

- Enable Go Template in the right place inside an ApplicationSet.
- Read dot syntax, pipelines, variables, and basic map operations.
- Explain the exact limits of `missingkey=error`.
- Choose how to handle required parameters versus optional parameters.
- Distinguish missing keys from empty strings, null, wrong types, and invalid values.
- Preview output Applications and design negative test cases.
- Migrate from legacy template syntax without just mechanically adding dots.

Lab results are expectations to be verified on the learner's environment version. This lesson does not claim to have executed commands on a specific cluster.

## 1. Where Does Go Template Sit in the Processing Pipeline?

### 1.1. Generator Produces Data, Template Produces Applications

~~~mermaid
flowchart LR
    A[Generator data] --> B[Parameter set]
    B --> C[Go Template per field]
    C --> D[Output Application]
    D --> E[Project and configuration checks]
    E --> F[Argo CD renders and syncs workload]
~~~

Go Template in this lesson sits at the Application creation step. It does not replace Helm or Kustomize used to render workloads from the Application's source.

An ApplicationSet that renders successfully can still point to an unreadable repository, a non-existent path, or a destination rejected by the project. Conversely, a missing parameter in the template can block output generation before Argo CD ever reads the workload source.

When diagnosing, you must know which step owns the error. Do not call every error containing `{{ }}` a Helm error.

### 1.2. Explicitly Enable Mode and Options

~~~yaml
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
~~~

Both fields sit inside `ApplicationSet.spec`. `goTemplate` is a real YAML boolean, not the string `"true"`.

According to the documentation, Go Template uses Go `text/template` along with functions provided by ApplicationSet; `missingkey=error` is the recommended option to catch lookups to non-existent keys. It is not guaranteed default behavior just because Go Template is enabled. [Go Template in ApplicationSet](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/).

### 1.3. Each String Field Is Processed Independently

The template does not run across the whole YAML as a single program. String fields are rendered per ApplicationSet's mechanism; variables or control blocks in one field do not carry over into another field.

Conceptually invalid example:

~~~yaml
parameters:
  - name: '{{range .parameters}}'
  - name: '{{.name}}'
    value: '{{.value}}'
  - name: '{{end}}'
~~~

You cannot open a `range` in one field and close it in another to generate multiple YAML elements.

Similarly, do not put a template string into a boolean or object field expecting it to change type automatically:

~~~yaml
# Wrong example: useCredentials is boolean
useCredentials: '{{.useCredentials}}'

# Wrong example: syncPolicy is an object
syncPolicy: '{{.syncPolicy}}'
~~~

When dynamic structure is needed, another mechanism such as `templatePatch` or redesigning the data may be required. That feature has its own limits and testing requirements; do not work around it by skipping type checks.

## 2. Syntax Used in Practice

### 2.1. Dot Is the Current Context

Given data:

~~~yaml
app: settings
env: dev
namespace: settings-dev
revision: main
~~~

Expressions:

~~~text
{{.app}}        → settings
{{.env}}        → dev
{{.namespace}}  → settings-dev
~~~

Inside a `range` or `with`, dot can change to the element or object currently being processed. When the root context is needed inside the same field, use a variable storing root or the `$` variable per Go Template rules.

Do not use `.env` inside a loop and assume it still refers to `env` from the root parameter set.

### 2.2. Functions and Pipelines

~~~yaml
metadata:
  name: '{{ printf "%s-%s" .app .env | normalize }}'
~~~

`printf` builds a string from the arguments, and then the result flows into `normalize`. A pipeline passes the preceding result into the next function call per Go Template rules.

Example of an annotation field with a local variable:

~~~yaml
annotations:
  lab.example.com/summary: >-
    {{- $root := . -}}
    {{- printf "%s in %s" $root.app $root.env -}}
~~~

The `$root` variable is scoped only to that field's template. It does not pre-exist in another field like `destination.namespace`.

The `-` next to a delimiter trims whitespace around template output. It can be useful with YAML block scalars, but overusing it can concatenate string parts unintentionally. Always read the rendered output value.

Rules for context, pipelines, variables, and standard functions are described in the Go Text Template documentation. [text/template reference](https://pkg.go.dev/text/template).

### 2.3. Map Keys with Hyphens or Slashes

For cluster generator metadata, a key like `team-name` should not be accessed with normal dot field syntax.

Example:

~~~yaml
annotations:
  lab.example.com/team: '{{ index .metadata.labels "team-name" }}'
~~~

Using `index` accesses special keys. However, it does not mean the key is checked as required. Understand the function's lookup behavior, especially when a missing key must fail.

A clearer check when `metadata.labels` is expected to be a map:

~~~yaml
annotations:
  lab.example.com/team: >-
    {{- if not (hasKey .metadata.labels "team-name") -}}
    {{- fail "required cluster label team-name is missing" -}}
    {{- end -}}
    {{- index .metadata.labels "team-name" -}}
~~~

If `metadata` or `labels` itself could be missing or mistyped, those layers' contracts must also be handled. Checking a child key does not by itself prove the entire parent structure is valid.

### 2.4. Name Normalization Is Not Full Data Validation

`normalize` turns strings into names matching DNS name rules per ApplicationSet's function. Functions like `slugify` or YAML conversion functions can be version-dependent; do not assume every Argo CD version has the exact same function list.

A string valid as an Application name is not necessarily valid as a label value. Labels have their own limits and rules; do not apply the same function and assume every metadata field is valid.

Normalization also does not guarantee uniqueness. Two different source values can become the same name after character substitution or length truncation. Inspect the rendered name set.

## 3. What Exactly Does missingkey=error Check?

### 3.1. Error Occurs When Lookup Does Not Find the Key

Template example:

~~~yaml
destination:
  namespace: '{{.namespace}}'
~~~

If the parameter set lacks `namespace`, a direct lookup can raise an error like:

~~~text
map has no entry for key "namespace"
~~~

The exact message may include field name, location, or template depending on version. The conclusion to draw is that the template requested a key absent from the data, not that the cluster rejected the namespace.

### 3.2. It Does Not Validate the Entire Map

If data contains a misspelled key that the template never uses, this option does not automatically detect the "unknown key".

Example:

~~~yaml
app: settings
env: dev
namespace: settings-dev
revision: main
namesapce: unexpected-extra-key
~~~

A template that uses the properly spelled `namespace` can still render. To forbid extra keys, you need a separate schema or data validator.

Similarly, if the template does not reference `revision`, lacking `revision` in the data will not necessarily fail. The option checks lookups that are actually executed, rather than reading an operator-imagined list of required fields.

### 3.3. Missing, Empty, Null, and Wrong Type Are Different

| Data | Meaning | Is missingkey=error enough? |
|---|---|---|
| No `namespace` key | Missing key | Detectable on direct lookup |
| `namespace: ""` | Key exists with empty string | Not automatically treated as missing key |
| `namespace: "   "` | Contains whitespace | Needs trimming/value validation |
| `namespace: null` | Has null value per data source | Needs type check and explicit handling |
| `namespace: 123` | May mismatch contract type | Depends on parser/function/schema; needs type check |
| `namespace: argocd` | Valid string but out of scope | Needs policy constraint |
| `namespace: settings-dev` | Potentially valid | Still needs destination/project check |

Do not handle every case by falling back to one common default. For sensitive fields like project, server, or namespace, an inappropriate fallback can send an application to an unintended scope.

### 3.4. Not All Lookup Functions Behave the Same

`missingkey=error` does not turn every map-accepting function into a required-key check. Functions like `get`, `dig`, or `index` have their own rules.

Therefore, a team's convention should clearly state:

- How required fields are accessed and validated.
- Which safe lookup optional fields use.
- Whether missing and empty are treated identically.
- Whether type errors are caught in schema or template.

Understanding lookup rules matters more than adding a flag and assuming all data-reading paths are strict.

## 4. The default-After-Missing-Lookup Trap

### 4.1. Easy-to-Write Expression That Fails Its Intent

~~~yaml
metadata:
  annotations:
    lab.example.com/suffix: '{{ .nameSuffix | default "" }}'
~~~

Authors often expect "if there is no nameSuffix, use empty string". But with `missingkey=error`, evaluating `.nameSuffix` can error before `default` ever receives a value.

`default` handles empty input values per its function definition; it is not an exception-catching mechanism for a failed lookup.

### 4.2. Using dig for Optional Parameters

~~~yaml
metadata:
  name: '{{ printf "%s-%s%s" .app .env (dig "nameSuffix" "" .) | normalize }}'
~~~

When key `nameSuffix` is absent, `dig` returns the specified default. If the key has a value, it returns that value per the function's behavior.

Examples:

| Data | Suffix result |
|---|---|
| No `nameSuffix` | Empty string |
| `nameSuffix: "-canary"` | `-canary` |
| `nameSuffix: ""` | Existing empty string |
| `nameSuffix: null` | Should not be treated as equivalent to missing; needs type contract |

`dig` can traverse multiple map levels:

~~~text
{{ dig "service" "subPath" "default-path" . }}
~~~

This is not a way to auto-fix malformed structures. If an intermediate parent exists with an incompatible type, the call can fail. [Sprig dictionary functions](https://masterminds.github.io/sprig/dicts.html).

### 4.3. default Is Still Useful After Safe Retrieval

If the contract specifies that `owner` is optional and an empty string must also fall back to the default:

~~~yaml
annotations:
  lab.example.com/owner: '{{ dig "owner" "" . | default "platform" }}'
~~~

Here reading the optional key is handled by `dig`, and then `default` handles an empty value.

Note that `default` considers several value types empty, including empty string, `0`, and boolean `false`. Do not use it to preserve a meaningful `false` unless explicitly designed. [Sprig empty and default definitions](https://masterminds.github.io/sprig/defaults.html).

### 4.4. hasKey for Presence-Based Conditions

When "does the key exist?" differs from "is the value empty?", use a presence check:

~~~yaml
annotations:
  lab.example.com/owner: >-
    {{- if hasKey . "owner" -}}
    {{- index . "owner" -}}
    {{- else -}}
    platform
    {{- end -}}
~~~

In this pattern, an `owner` with an empty string is not the same as a missing `owner`. If empty should be forbidden, add a separate check.

Do not replace with `if .owner` thinking you protected the lookup: under `missingkey=error`, the conditional expression itself can fail when `owner` is missing.

## 5. Required Parameters Must Have Their Content Checked

### 5.1. Stop Rendering with a Clear Message

Example of a required `namespace` field that must be a non-empty string:

~~~yaml
destination:
  namespace: >-
    {{- $ns := .namespace -}}
    {{- if not (kindIs "string" $ns) -}}
    {{- fail "namespace must be a string" -}}
    {{- end -}}
    {{- if eq (trim $ns) "" -}}
    {{- fail "namespace must be non-empty" -}}
    {{- end -}}
    {{- trim $ns -}}
~~~

Three scenarios are distinguished:

- Key missing: direct `.namespace` lookup fails.
- Key present but not a string: type check fails intentionally.
- Empty or whitespace-only string: content check fails.

`fail` is a function returning an error to halt rendering based on author-defined conditions. Do not assume every function familiar from Helm exists in ApplicationSet. [Sprig fail function](https://masterminds.github.io/sprig/flow_control.html).

### 5.2. Check Allowed Value Sets

For a lab with only two namespaces:

~~~yaml
destination:
  namespace: >-
    {{- $ns := .namespace -}}
    {{- if not (kindIs "string" $ns) -}}
    {{- fail "namespace must be a string" -}}
    {{- end -}}
    {{- if not (has $ns (list "template-dev" "template-test")) -}}
    {{- fail "namespace is outside the lab allowlist" -}}
    {{- end -}}
    {{- $ns -}}
~~~

This example validates the raw value without auto-trimming to accept unintended whitespace. Whether to trim or reject is a data contract decision; stay consistent instead of handling each field differently.

Validation in the template catches errors early, but AppProject and admission remain independent layers of defense. Anyone who can edit the template can also edit its checks.

### 5.3. Do Not Broadly Fall Back Sensitive Permissions

Avoid this pattern:

~~~yaml
# Example to avoid in a self-service design
project: '{{ dig "project" "default" . }}'
~~~

A record missing `project` could fall into a project carrying broader permissions than intended. The proper approach is usually fixing the project, or requiring data to contain an approved value and verifying scope at later layers.

Similarly, falling back `server` to the management cluster or `revision` to a development branch can change deployment behavior. Defaults are product/operational decisions, not just error-avoidance tricks.

## 6. Lab: Strict Template with Explicit Optional Inputs

### 6.1. Lab Scope

The lab focuses on generating Applications. Do not enable auto-sync, and there is no need to create workloads to test missing parameters.

Prerequisites:

- Compatible Argo CD and CLI, with ApplicationSet.
- Argo CD context `lab` logged in to the right server.
- If applying live, Kubernetes context `platform-lab` and namespace `argocd` per lab setup.
- A real repository Argo CD can read when comparing Applications.
- AppProject `template-lab` allowing the repository and the two lab destination namespaces.

Example URLs below are placeholders. Replace with real sources if running live. Preview does not automatically prove the repo, project, and destinations are ready.

Do not put tokens or secrets into a generator to see where they render. Annotations and preview outputs are not safe places to inspect secret values.

### 6.2. Data Contract

| Key | Required? | Type and meaning |
|---|---|---|
| `app` | Yes | Non-empty string, component of name |
| `env` | Yes | String from selected environment set |
| `namespace` | Yes | String belonging to lab destinations |
| `revision` | Yes | Approved revision string |
| `nameSuffix` | No | Suffix string, empty if missing |
| `owner` | No | Owner string, `platform` if missing/empty |

In the first sample, some conditions are demonstrated with direct lookups and some with explicit validation. Exercises will add env/app checks using the same principle.

### 6.3. Sample ApplicationSet

Save as `go-template-lab.yaml`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: go-template-lab
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - list:
        elements:
          - app: settings
            env: dev
            namespace: template-dev
            revision: main
          - app: settings
            env: test
            namespace: template-test
            revision: main
            nameSuffix: "-canary"
            owner: team-a
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: '{{ printf "%s-%s%s" .app .env (dig "nameSuffix" "" .) | normalize }}'
      labels:
        app.kubernetes.io/part-of: go-template-lab
      annotations:
        lab.example.com/owner: '{{ dig "owner" "" . | default "platform" }}'
    spec:
      project: template-lab
      source:
        repoURL: https://github.com/example/argocd-template-lab.git
        targetRevision: >-
          {{- $revision := .revision -}}
          {{- if not (kindIs "string" $revision) -}}
          {{- fail "revision must be a string" -}}
          {{- end -}}
          {{- if eq (trim $revision) "" -}}
          {{- fail "revision must be non-empty" -}}
          {{- end -}}
          {{- $revision -}}
        path: demo/config
      destination:
        server: https://kubernetes.default.svc
        namespace: >-
          {{- $ns := .namespace -}}
          {{- if not (kindIs "string" $ns) -}}
          {{- fail "namespace must be a string" -}}
          {{- end -}}
          {{- if not (has $ns (list "template-dev" "template-test")) -}}
          {{- fail "namespace is outside the lab allowlist" -}}
          {{- end -}}
          {{- $ns -}}
~~~

The sample keeps project, repo, path, and server fixed. It illustrates two important fields checked individually inside each string field.

Comprehensive validation for `app`, `env`, suffix, or owner is not included yet. This is stated explicitly to avoid thinking a longer template automatically becomes a complete schema.

### 6.4. Preview Output

~~~bash
argocd appset generate go-template-lab.yaml --argocd-context lab -o yaml
~~~

Expect two Applications:

| Name | Destination namespace | Revision | Owner annotation |
|---|---|---|---|
| `settings-dev` | `template-dev` | `main` | `platform` |
| `settings-test-canary` | `template-test` | `main` | `team-a` |

Read the actual output, not just the exit code. Verify there are no unintended unrendered expressions, no duplicate names, and that project/source/destination are within scope.

The generate command may use Argo CD connections and permissions; do not treat it as a purely offline tool. Network or authentication errors differ from template errors. [appset generate reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/).

### 6.5. Missing Required Key Cases

Create a copy of the file to test, remove `revision` from the test element, and keep the field using `.revision`.

Run generate on the copy. Expect a lookup error for the missing revision. You do not need to apply the broken copy to the cluster to prove this behavior.

Next, change `namespace` to `namesapce` on one element. Expect the namespace lookup to fail. This is a missing required key case, not Kubernetes saying the namespace does not exist.

### 6.6. Empty and Outside-Allowlist Cases

Test sequentially on separate copies:

~~~yaml
revision: ""
~~~

Expect `revision must be non-empty` error from `fail`.

~~~yaml
namespace: argocd
~~~

Expect the allowlist error defined by the template. A syntactically valid namespace string can still violate lab scope.

~~~yaml
namespace: " template-dev "
~~~

Expect rejection because the namespace template chooses exact matching without trimming.

Do not change all three fields at once. Changing one condition per test case shows which check is firing.

### 6.7. Optional Case and the default Trap

On another copy, remove `nameSuffix` from the test element. With the sample's `dig` expression, rendering succeeds; the name becomes `settings-test`.

This is also an identity change. If applied to a live set, evaluate the fact that the old Application `settings-test-canary` is no longer generated and a newly named Application appears.

To see the trap, temporarily replace the optional lookup with:

~~~yaml
name: '{{ printf "%s-%s%s" .app .env (.nameSuffix | default "") | normalize }}'
~~~

When an element lacks `nameSuffix`, expect the direct lookup to fail before fallback runs. After the test, revert to the `dig` version.

Do not turn off `missingkey=error` to hide an error on an optional field. Choose a lookup method matching the optional semantics.

### 6.8. Wrong Type and Extra Key Cases

Test a number, null, or object in a field expecting a string on a copy. Depending on the generator source and version schema, the data may be rejected pre-render or hit the type check inside the template.

Record the exact stage where it fails. Do not claim all generators convert data types the same way.

Add key `unusedField` to a valid record and re-generate. Expect it not to fail on its own merely because it is unused. This case proves a separate schema is needed if the contract forbids extra keys.

## 7. Live Verification When Controller Observation Is Needed

Run in the lab only when sources/project are prepared and there are no conflicting Applications with the same names from another lesson.

Apply the valid manifest:

~~~bash
kubectl --context platform-lab apply -f go-template-lab.yaml

kubectl --context platform-lab -n argocd get applicationset go-template-lab -o yaml

kubectl --context platform-lab -n argocd get applications -l app.kubernetes.io/part-of=go-template-lab
~~~

Verify each Application has the exact owner reference, spec, and annotations seen in preview. Do not enable auto-sync just to test string substitution.

If intentionally testing a broken manifest live, read conditions/events and pre-existing Applications. A render error is not a transactional rollback mechanism for all running Applications. Do not assume old apps were deleted, stopped, or restored just because the parent reports an error.

A failing source and a source returning an empty set are also two distinct situations. Handling mechanisms, controller policies, and lifecycle must be checked per version.

When ending the lab, inventory parent, child Applications, and finalizers before deleting. The sample's `preserveResourcesOnDeletion` supports the lifecycle choice from initial creation; it does not replace all deletion policies or automatically strip old finalizers.

Do not delete shared namespaces to clean up an example. If you only ran `generate`, no live CRs were created by that preview step to clean up.

## 8. Nested Maps and Generator Contracts

### 8.1. Do Not Guess Parameter Structure

The Git directory generator, Git file generator, and cluster generator provide different data shapes. When Go Template is enabled, some values previously represented with flat syntax become objects.

Common examples with the Git generator:

| Legacy syntax | Go Template |
|---|---|
| `{{path}}` | `{{.path.path}}` |
| `{{path.basename}}` | `{{.path.basename}}` |
| `{{path.basenameNormalized}}` | `{{.path.basenameNormalized}}` |
| `{{path[n]}}` | `{{index .path.segments n}}` |

Do not change `{{path}}` to `{{.path}}` and assume the source path is still a plain string. Understand the `path` object and its subfields per generator. [Git generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/).

### 8.2. dig Handles Missing Keys, Not Wrong Types

With map data:

~~~yaml
service:
  name: orders
  subPath: services/orders
~~~

You can use:

~~~text
{{ dig "service" "subPath" "services/default" . }}
~~~

But if `service` becomes a string or null, do not expect `dig` to turn it into a map automatically. The data must match the type expected by the traversal path.

If a field is required, a default fallback can mask a source error. Only use `dig` with a default when omitting the field is explicitly permitted.

### 8.3. hasKey Does Not Mean Non-Empty

A map with `owner: ""` still has the key `owner`. A `hasKey` check proves presence, not content quality.

A good contract specifies all three:

~~~text
Presence: Is the key required to exist?
Type: Which type must the value have?
Value: What values are permitted, and is empty accepted?
~~~

These conditions should be checked as close to the data source as possible, and then defended again at the template and appropriate policy layers.

## 9. When Dynamic Structure Is Needed

### 9.1. Do Not Force Booleans into Strings

A field like `automated.prune` or `helm.useCredentials` requires a boolean value. Putting `'{{.prune}}'` does not make per-string-field templating convert it into a schema-valid boolean.

You can select fixed templates for different policy groups, or use a version-supported patch mechanism when genuinely needed. What matters is checking the output YAML types and operational impact, not just seeing a value that looks like true/false.

### 9.2. templatePatch Has a Wider Impact Surface

`templatePatch` can apply structural changes based on data and Go Template. It must be reviewed like a patch, especially when feeding untrusted data into YAML.

Escaping or `toJson` can help prevent some forms of string injection, but does not automatically validate the security meaning of values. A properly escaped server URL can still be an unauthorized destination.

Current documentation notes limitations regarding `spec.project` in `templatePatch` and warns that empty patches can unintentionally delete fields. Read the exact supported details for your version before using it. [ApplicationSet template and templatePatch](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Template/).

This lesson prioritizes string-field templating and clear data contracts; you do not need a patch to solve an optional string.

## 10. Two Template Layers When ApplicationSet Lives in a Helm Chart

If a Helm chart contains an ApplicationSet manifest, there can be two passes over `{{ }}`:

1. Helm renders the chart.
2. The ApplicationSet controller renders its template.

Without escaping, Helm may try to evaluate expressions meant for ApplicationSet or fail with missing functions.

A pattern keeping a literal for the next layer:

~~~yaml
metadata:
  name: '{{`{{ .app }}-{{ .env }}`}}'
~~~

In this pattern, the outer delimiters belong to Helm, and the raw string inside is preserved for ApplicationSet to process later. This is an example for the case where **the manifest is rendered by Helm first**; do not copy it verbatim into an ApplicationSet YAML applied directly.

Read the output of each layer:

~~~text
Chart input
  ↓ Helm render
ApplicationSet YAML still holding intended Go Template expressions
  ↓ ApplicationSet generate
Application YAML with no unintended unrendered expressions
~~~

One successful render at the Helm layer does not prove the ApplicationSet template is right; conversely, a working direct YAML file cannot simply be copied into a chart without escaping.

## 11. Migrating from Legacy Templates

A controlled migration workflow:

1. Snapshot the current Application set and specs.
2. Identify the generator and actual data structure.
3. Enable Go Template in a separate proposed copy.
4. Convert lookup syntax for objects and maps.
5. Enable `missingkey=error`.
6. Classify required fields, optional fields, and defaults.
7. Preview and compare names, sources, destinations, and policies before/after.
8. Test missing key, empty, wrong type, and special key cases.
9. Deploy to a lab or narrow scope before expanding.

Pay special attention to names. An accidental syntax mistake changing output names can turn into creating new Applications and removing old members, depending on policy.

Do not fix every migration error by changing the option to `missingkey=invalid`. That changes missing-key handling without clarifying which data is truly optional.

Likewise, do not switch every lookup to `dig` with broad defaults. That can make preview "green" while permission boundaries or revisions changed unintentionally.

## 12. Diagnosing by Error Type

| Error category | Common causes | What to check |
|---|---|---|
| Template parse | Delimiters, `if`/`range` syntax, missing function | Exact field template string and supported function version |
| Missing key | Direct lookup to absent key | Generator data and key spelling |
| Type error | Map/string/null violates contract | Source schema, types before function calls |
| Intentional fail | Author-defined validation condition | Error message and offending data |
| Kubernetes schema | Template puts string in boolean/object field | CRD types and structural generation method |
| Duplicate or invalid names | Normalization/truncation, duplicate data | Entire rendered name set |
| Source or destination error | Application generated but configuration invalid | Project, repository, path, cluster |
| Generate network/auth | CLI cannot reach service | Context, endpoint, and credentials |
| Unrendered expression left behind | Wrong engine, wrong layer escaping, or unprocessed source | `goTemplate` and each rendering layer |

Error messages can contain templates or field data. Do not put secrets into fields likely to show up in logs and then rely on redaction.

In multi-line templates, an error may sit in a different field from the first one checked in a runbook. Use single-condition test cases and record the failing field to avoid guessing.

A render error does not prove all live Applications have stopped acting. Always observe the live state of existing Applications during an incident.

## 13. Test Suite to Keep Alongside Configuration

| Case | Expected outcome |
|---|---|
| All required keys valid | Correct count and spec generated |
| Missing revision | Lookup fails |
| Empty revision | Fails with clear message |
| Namespace outside allowlist | Rejected before producing valid output |
| Missing optional suffix | Renders using specified default |
| Optional with empty string | Matches contract behavior, not equated with every null type |
| Wrong map/string type | Blocked at the right stage by schema or validation |
| Key with hyphen/slash | Accessed properly and checked for absence as designed |
| Extra key | Blocked by schema if contract requires; do not rely on missingkey |
| Two inputs with same name after normalize | Set-level check detects duplicate |
| Rendered via Helm | Both layers produce the desired ApplicationSet/Applications |
| Engine syntax change | No unintended identity/source/destination changes |

You do not need tests repeating every character of YAML. You need tests covering boundaries and behaviors a template change could break.

Useful evidence includes version, source file/revision, generator type, sanitized parameter set, expected result, actual output or error, and live state if applied.

## 14. Self-Check Questions

1. Does `goTemplate: true` automatically enable `missingkey=error`?
2. Why might an unused extra key not cause an error?
3. What is the difference between a missing key and an empty string?
4. Why can `.optional | default "x"` still fail when `optional` does not exist?
5. Does `dig` automatically fix a mistyped parent object?
6. Does `hasKey` prove a value is non-empty?
7. Why can't you open a `range` in one field and close it in another?
8. When is a normalized string still unsuitable as a label value?
9. Why can falling back project to `default` be risky?
10. When converting `{{path}}` to Go Template, what structure must be watched?
11. When an ApplicationSet sits inside a Helm chart, how many render layers must be checked?
12. Does a template error guarantee all live Applications have rolled back?

The hands-on lab achieves its goal when the learner describes the data contract, distinguishes missing-key errors from value errors, and demonstrates both passing and rejection cases before using the template to manage multiple Applications.

## Reference Documentation

Functions and behaviors should be verified against the Argo CD release in use. `stable` docs and libraries evolve; a function in current documentation might not exist in an older deployment.

- [ApplicationSet Go Template](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/)
- [Go Text Template](https://pkg.go.dev/text/template)
- [Sprig dictionary functions](https://masterminds.github.io/sprig/dicts.html), [default functions](https://masterminds.github.io/sprig/defaults.html), and [flow control](https://masterminds.github.io/sprig/flow_control.html)
- [ApplicationSet templates](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Template/)
- [List generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-List/) and [Git generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/)
- [CLI appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/)
- [ApplicationSet security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/)
