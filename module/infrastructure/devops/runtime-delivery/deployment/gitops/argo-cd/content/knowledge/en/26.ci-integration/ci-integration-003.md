# Validating Rendered Manifests in Pull Requests

A GitOps pull request may change only one line in `values.yaml` or a Kustomize patch yet alter dozens of resources across multiple environments. Reviewing the Git line diff shows what the author edited; reviewing the rendered manifests shows what Kubernetes configuration will actually be produced from that change.

In an Argo CD-based model, CI should generate evidence to decide whether configuration enters the deployed branch. Only after the change is accepted into the Git source tracked by the Application does Argo CD reconcile and sync per the application's policy. PR validation does not require granting the job deployment privileges. This separation aligns with the Git config update workflow described in [Argo CD CI Automation](https://argo-cd.readthedocs.io/en/stable/user-guide/ci_automation/).

This lesson builds a workflow to inspect two Git states, render affected targets, validate the outputs, and present a clear diff so reviewers can assess impact. The primary examples use Kustomize; the principles also apply to Helm and other sources supported by Argo CD.

## 1. Required Outputs from a PR Validation Run

A useful report must answer the following questions:

- Which commits are the base and candidate? Is the candidate the PR branch head or a trial merge result?
- Which Applications, clusters, namespaces, and render roots were checked?
- Which renderer, version, parameters, and dependencies did CI use?
- Which resources does the candidate add, modify, or remove?
- Which schema and policy checks ran, and which failed or were not executed?
- Are there changes outside the expected scope, such as modifying production in a development-only PR?

A single line saying "YAML valid" lacks this information. Conversely, a massive diff lacking target identifiers also leaves reviewers unable to tell where changes will apply.

Suppose a repository has this structure:

~~~text
apps/
  catalog/
    base/
      kustomization.yaml
      settings.yaml
    overlays/
      dev/
        kustomization.yaml
      prod/
        kustomization.yaml
~~~

If a PR edits `base/settings.yaml`, both the dev and prod overlays can change. A pipeline that simply checks for `prod` in the list of modified filenames will miss this impact.

The evidence needed for review is:

~~~text
base Git + render config      → desired manifests before PR
candidate Git + render config → desired manifests after PR
                                       ↓
                        schema, policy, scope, diff
~~~

This is a comparison of two desired states. It differs from comparing desired state against live state in a cluster. A PR might make no change to the configuration under review while the cluster still has drift; or a PR might change configuration while the current cluster is completely synced with old Git.

## 2. Distinguishing Validation Layers

Do not collapse all outcomes into a single "deployable" label.

| Layer | Question Answered | Example Failure | Limitation |
|---|---|---|---|
| Source syntax | Are files readable in their format? | Bad YAML indentation | Templates or patches not yet applied |
| Render | Can the renderer generate a manifest set? | Patch target not found, missing values | May still generate unsuitable config |
| Output structure | Are objects and identifiers valid? | Unexpectedly empty, duplicate resources | Does not prove API server acceptance |
| Schema | Do fields and types match the chosen schema? | `replicas` is a string | Schema may differ from actual cluster |
| Policy | Does config obey organizational rules? | Wrong namespace, disallowed image | Checks only rules that were written |
| Server dry-run | How does the API server validate requests in a specific env? | Admission rejected, CRD missing | Does not run workloads |
| Post-deployment | Do controller and app meet operational requirements? | ImagePullBackOff, DB connection error | Occurs during deployment and runtime observation |

For example, a Deployment referencing a nonexistent image can still render and pass schema validation. A Service whose selector matches no Pods can still be structurally valid. These issues require additional checks and cannot be inferred merely from a renderer's exit code.

According to [Helm template documentation](https://helm.sh/docs/helm/helm_template/), local rendering does not perform full server-side validation, such as verifying whether an API is supported by the cluster. Thus, `helm template` returning success is evidence for the render step, not evidence for deployment.

## 3. Locking Base and Candidate Identifiers Before Rendering

### 3.1. Choosing the Comparison Type Deliberately

There are two common approaches:

| Approach | Meaning | Considerations |
|---|---|---|
| Base commit vs. PR head commit | Shows what the PR branch proposes against a fixed point | May exclude recent changes on the target branch |
| Base commit vs. merge candidate | Tests the hypothetical result of integrating the PR into the target branch | Must be regenerated when base or head changes |

For a pre-merge gate, a merge candidate is generally useful because it catches interactions with recent target-branch changes. If a system chooses to check the PR head instead, the report must explicitly state so; do not call it a merge-result check.

In GitHub Actions, on a `pull_request` event for a mergeable open PR, default checkout usually fetches the trial merge ref and `GITHUB_SHA` is that merge commit's SHA. The PR head SHA lives in `github.event.pull_request.head.sha`. Do not interchange these two values in reports. See [GitHub pull_request event](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#pull_request).

A minimal record might look like:

~~~text
pull_request: 184
comparison_mode: merge-candidate
base_commit: <full-base-commit>
pull_request_head: <full-head-commit>
candidate_commit: <full-merge-candidate-commit>
checked_targets:
  - catalog-dev
  - catalog-prod
~~~

Bracketed strings are placeholders to be replaced with real values, not valid SHAs.

### 3.2. Tying Results to Exact Revisions

Do not start a job from `main` and then re-read `main` at the end of the job to write the report. The branch could advance while the job runs. Resolve commits once, check them out into separate directories, and use the exact same snapshots across all steps.

Whenever the PR head, base, shared dependencies, or render configurations change, prior evidence must be re-evaluated. Approval on candidate A's diff does not automatically prove candidate B has the same impact.

With merge queues, validate the actual integration result the queue intends to land on the target branch. CI event triggers must align with your platform's queue mechanism; do not assume checks on the PR head cover every later merge combination.

### 3.3. Use Two Checkouts, Do Not Switch Back and Forth in One Directory

CI can use two clean checkouts or two Git worktrees checked out at specific commits:

~~~text
workspace/
  base/          # one fixed Git snapshot
  candidate/     # another fixed Git snapshot
  trusted-ci/    # trusted validation programs
  artifacts/     # run outputs
~~~

Placing validation tools and artifacts outside the source trees being compared prevents accidentally feeding old outputs back in as inputs. Do not put artifacts inside a directory read by Kustomize via broad file collection patterns.

Parallel jobs should use separate output directories. A `prod.yaml` file left behind by an earlier job must never be treated as the current job's output.

## 4. Identifying All Affected Render Roots

### 4.1. A Render Root Is the Renderer's Entry Point

For Kustomize, a render root is typically an overlay containing `kustomization.yaml`. For Helm, a root also needs a chart, release name, and target values set. A Git directory does not always map one-to-one with a deployment target.

Define an explicit inventory, for example:

| Target | Expected Application | Logical Cluster | Namespace | Root |
|---|---|---|---|---|
| `catalog-dev` | `catalog-dev` | `lab-west` | `catalog-dev` | `apps/catalog/overlays/dev` |
| `catalog-prod` | `catalog-prod` | `prod-west` | `catalog-prod` | `apps/catalog/overlays/prod` |

The logical cluster is an inventory key; credentials for that cluster do not need to be given to the render job.

A single root might deploy to multiple clusters with differing capabilities. That requires multiple target configs even when the Git path is identical.

### 4.2. Changed File Lists Are Only Inputs to Impact Calculation

Scope rules should consider at least:

- Overlay changed: check targets using that overlay.
- Shared base or component changed: check every root depending on it.
- Chart dependency or shared values changed: check every related render set.
- Application, ApplicationSet, inventory, or toolchain config changed: re-evaluate target selection and rendering.
- Policies, schema snapshots, or validation scripts changed: never let that change silently bypass its own gate.

For small repositories, rendering the entire inventory is often easier to control than a clever filter that misses dependencies. For large repositories, a dependency graph can be used; an unclassified dependency should widen scope or trigger an actionable error rather than defaulting to "no impact."

The inventory itself needs review. If a PR deletes the `catalog-prod` target from the inventory and the pipeline reads only the candidate's inventory, dropping production checks could be hidden. One design pattern is to evaluate the union of targets in base and candidate while explicitly reporting added or removed targets.

### 4.3. ApplicationSets Require an Additional Validation Layer

Rendering an ApplicationSet CR only proves the ApplicationSet manifest itself was generated. It does not prove what list of Applications the generators will produce, nor each Application's workloads.

If generators depend on Git, registered cluster lists, or provider APIs, reports must distinguish which inputs were snapshotted versus which were not simulated. Never mark "all apps valid" when a job only checked the ApplicationSet schema.

A template change can affect many Applications. Review must evaluate both changes to Application count/destinations and manifests of representative workloads or the full target set suited to system scale.

## 5. Matching the Render Environment Closely to Argo CD

The same commit does not guarantee the same output if renderers or dependencies differ.

### 5.1. Kustomize

Verify the Kustomize version and build options Argo CD actually uses. Argo CD supports configurable build options and can register multiple Kustomize versions; an Application can also pick a specific version. These capabilities are described in [Argo CD Kustomize documentation](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/).

Beyond Git sources, account for transformations supplied by `spec.source.kustomize` on the Application, such as image overrides, namespace, prefix, suffix, or patches. Running `kustomize build` directly on an overlay while ignoring existing overrides produces a different check than Argo CD's render.

Do not add `--enable-alpha-plugins`, executable plugins, or relaxed load restrictions by default just to get a PR through. If the organization requires those features, they become part of the render contract and require a controlled execution environment.

### 5.2. Helm

Specify explicitly:

- The chart and resolved version or chart package.
- The Helm version.
- Release name and namespace.
- Ordering of values files, inline values, `valuesObject`, and parameters.
- Capabilities such as Kubernetes version and API versions.
- Handling of CRDs, test manifests, and any extra flags in use.

In Argo CD, value precedence from lowest to highest is chart defaults, `valueFiles`, `values`, `valuesObject`, and then `parameters`. With multiple values files, later files can override earlier ones. Hence checking only a production values file while ignoring Application parameters can lead to false conclusions. See [Helm values in Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-value-precedence).

Example render command for a defined configuration:

~~~bash
helm template catalog ./charts/catalog \
  --namespace catalog-prod \
  --kube-version 1.34.0 \
  --api-versions monitoring.coreos.com/v1 \
  --values ./values/common.yaml \
  --values ./values/prod.yaml \
  > catalog-prod.yaml
~~~

`1.34.0` here is an illustrative value for a hypothetical target, not an instruction to use that version for every cluster. The API versions listed must match the target environment and how the chart uses `Capabilities`.

This command also does not simulate every Argo CD setting. If an Application adds extra values or parameters, include them in the corresponding render contract. With multiple sources, resolve the exact revisions of both chart and values repositories in the same validation pass.

### 5.3. Dependencies and Determinism

Pinning must cover indirect inputs: remote Kustomize bases, chart dependencies, plugins, tools, and data fetched during rendering. Pinning the root source to a commit while leaving a remote base on a mutable branch still allows outputs to change without PR changes.

Do not perform "update to latest dependency" during a validation step meant to reproduce a commit's configuration. If dependencies must be fetched, verify the exact version/source and integrity per your chosen mechanism; distinguish restoring dependencies from intentionally upgrading them.

You can render the same candidate twice in a clean environment and compare outputs to spot non-determinism. This serves as evidence for the checked inputs and conditions, not a mathematical proof that a renderer is always deterministic.

Random-generation functions in Helm are one source of fluctuating output. [Argo CD documentation on random data](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#random-data) explains that values regenerated on each render can create recurring diffs. For CI, identify and handle volatile sources rather than masking diffs across entire Secrets or resources.

## 6. Hands-on Example: One Base Affecting Dev and Prod

The example below uses only ConfigMaps containing no secrets. It demonstrates scope and output checks without needing Kubernetes credentials.

Prepare Git, Bash, and a Kustomize version selected to match your learning environment. In real CI, install tools from a controlled source and pin versions; do not pull "latest" on every run.

In a new practice repository, create the following files.

### 6.1. Base

`apps/catalog/base/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - settings.yaml
~~~

`apps/catalog/base/settings.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
data:
  LOG_LEVEL: info
  CACHE_TTL: "30"
~~~

### 6.2. Two Overlays

`apps/catalog/overlays/dev/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: catalog-dev
resources:
  - ../../base
~~~

`apps/catalog/overlays/prod/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: catalog-prod
resources:
  - ../../base
~~~

Kustomize combines resources and kustomization transformations starting from the entry point. See [Kubernetes Kustomize guide](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/) for declaring bases, patches, and namespaces.

Test rendering manually before creating a PR:

~~~bash
kustomize build apps/catalog/overlays/dev
kustomize build apps/catalog/overlays/prod
~~~

Each render must produce one `catalog-settings` ConfigMap, in namespaces `catalog-dev` and `catalog-prod` respectively. This is the concrete lab expectation; do not use "some YAML appeared" as the pass criterion.

Commit the initial files to establish base. Create a PR branch and change `LOG_LEVEL: info` to `LOG_LEVEL: debug` in `base/settings.yaml`. The candidate must alter both outputs even though the modified file list names neither overlay.

Prepare two checkouts pinned at base and candidate. The commands in the next section accept paths to these two checkouts; they do not perform checkouts, push branches, or call Argo CD sync.

## 7. Script to Render Two Snapshots and Preserve Errors

The script below collects outputs for the two fixed lab targets. It must come from a trusted CI source. Never run a script modified by an untrusted PR and treat its result as an independent gate.

Store the script in your CI system or a tools directory appropriate to your setup:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 3 ]; then
  echo "Usage: render-pair.sh BASE_DIR CANDIDATE_DIR OUTPUT_PARENT" >&2
  exit 2
fi

BASE_DIR=$(cd -- "$1" && pwd -P)
CANDIDATE_DIR=$(cd -- "$2" && pwd -P)
OUTPUT_PARENT=$(cd -- "$3" && pwd -P)

if [ "$BASE_DIR" = "$CANDIDATE_DIR" ]; then
  echo "Base and candidate must use different directories" >&2
  exit 2
fi

command -v git >/dev/null
command -v kustomize >/dev/null
command -v diff >/dev/null

OUTPUT_DIR=$(mktemp -d "$OUTPUT_PARENT/render.XXXXXX")
mkdir -p "$OUTPUT_DIR/base" "$OUTPUT_DIR/candidate" "$OUTPUT_DIR/diff"

git -C "$BASE_DIR" rev-parse --verify HEAD > "$OUTPUT_DIR/base.commit"
git -C "$CANDIDATE_DIR" rev-parse --verify HEAD > "$OUTPUT_DIR/candidate.commit"
kustomize version > "$OUTPUT_DIR/kustomize.version"

for target in dev prod; do
  root="apps/catalog/overlays/$target"

  for side in base candidate; do
    if [ "$side" = "base" ]; then
      source_dir="$BASE_DIR"
    else
      source_dir="$CANDIDATE_DIR"
    fi

    if [ ! -f "$source_dir/$root/kustomization.yaml" ]; then
      echo "Missing expected render root: $side/$target" >&2
      exit 1
    fi

    output="$OUTPUT_DIR/$side/$target.yaml"
    error_file="$OUTPUT_DIR/$side/$target.stderr"
    partial="$output.partial"

    if ! kustomize build "$source_dir/$root" \
      > "$partial" 2> "$error_file"; then
      echo "Render failed: $side/$target; inspect protected diagnostics" >&2
      exit 1
    fi

    if [ ! -s "$partial" ]; then
      echo "Unexpected empty render output: $side/$target" >&2
      exit 1
    fi

    mv -- "$partial" "$output"
  done

  if diff -u \
    "$OUTPUT_DIR/base/$target.yaml" \
    "$OUTPUT_DIR/candidate/$target.yaml" \
    > "$OUTPUT_DIR/diff/$target.diff"; then
    echo "$target: no text difference"
  else
    diff_status=$?
    if [ "$diff_status" -ne 1 ]; then
      echo "Diff failed for $target" >&2
      exit "$diff_status"
    fi
    echo "$target: text difference recorded"
  fi
done

echo "Collected render output: $OUTPUT_DIR"
~~~

Invocation:

~~~bash
bash /trusted-ci/render-pair.sh \
  /workspace/base \
  /workspace/candidate \
  /workspace/artifacts
~~~

Replace the paths with actual directories on your runner. `OUTPUT_PARENT` must exist; the script creates a new subdirectory to avoid overwriting outputs from other runs.

Several points to note:

1. The renderer writes to a temporary file. Only after the command succeeds and the file is non-empty is it promoted to the official manifest.
2. Render errors halt the job. Never use `|| true` to turn an error into an empty manifest set.
3. The script distinguishes `diff` finding differences from `diff` failing. A difference is data for review, not automatically an error.
4. Stderr and raw diffs are saved for diagnostics rather than dumped wholesale to public logs.
5. Both targets are checked, so changes to the shared base are not missed.

This script is not yet a complete manifest validation pipeline. The `-s` check detects only zero-byte files; the subsequent YAML parsing step must still confirm actual object counts, identifiers, and content. With other renderers, outputs containing only comments or null documents must also be treated as resource-empty.

The script also intentionally rejects missing fixed roots. If a PR genuinely decommissions a target, follow an inventory and resource-lifecycle review process; do not edit the script to ignore all missing roots.

## 8. Checking Structure and Schema After Rendering

### 8.1. Parsing the Entire YAML Stream

Kubernetes manifests are typically multi-document streams separated by `---`. Parsers must read the full stream, not just the first object.

A structural check should:

- Skip intentional null documents without ignoring parse errors.
- Confirm each object has `apiVersion`, `kind`, and valid identifiers.
- Count actual objects and enforce target expectations.
- Handle or forbid `List` constructs per pipeline contract.
- Detect duplicate resource keys within the same target.
- Explicitly flag objects using `generateName` instead of fixed names if such resource types are allowed.

For this lab, each target must contain exactly one `v1/ConfigMap` named `catalog-settings` in the expected namespace. This count is a lab-specific assertion. For real applications, base assertions on the inventory and workload type rather than hardcoding "every app must have exactly one resource."

An empty render output is an operationally meaningful change. It could indicate a template bug, unexpected generator input, or intentional resource removal. Pipelines need an explicit rule for empty outputs; never treat empty as safe by default.

### 8.2. Example with kubeconform

One option for the schema step is kubeconform. Per [the project's documentation](https://github.com/yannh/kubeconform), you can pick a Kubernetes version, enable strict mode, and specify schema locations. Custom resource schemas must be provided appropriately; default schemas do not automatically cover all CRs.

Example:

~~~bash
kubeconform \
  -strict \
  -summary \
  -kubernetes-version 1.34.0 \
  /workspace/artifacts/render.RUN_ID/candidate/dev.yaml \
  /workspace/artifacts/render.RUN_ID/candidate/prod.yaml
~~~

Replace `render.RUN_ID` with the directory created by the script. Pick the version matching the target rather than keeping an illustrative number for different environments.

The command above uses the tool's default schema mechanism. For reproducible gates, prepare a pinned schema snapshot and point `-schema-location` to that snapshot. Schemas fetched over the network are also a run dependency.

Do not enable `-ignore-missing-schemas` repository-wide and then report "all resources validated." If an exception is needed for a CR type lacking a schema, document which type was skipped, why, and the compensating control. A missing schema is not the same as a valid resource.

Schema validation also does not replace checking whether an API is served in the target cluster. A CR may pass schema validation while the cluster lacks the corresponding CRD. A field may have the right type yet violate business rules that schemas cannot express.

### 8.3. Handling a Broken Base Separately

If the base also fails to render, you still need to know whether the candidate is valid. You can separate the "candidate validation" job from the "base/candidate diff" job to report the two statuses independently.

Never silently discard a base error and diff the candidate against an empty file: that makes every resource appear newly added. Nor should pre-existing errors justify letting a candidate continue producing broken manifests.

A clear report might record:

~~~text
candidate_render: PASS
candidate_schema: PASS
base_render: FAIL
desired_diff: UNAVAILABLE
merge_gate: NEEDS_RESOLUTION
~~~

Exception policies for broken bases must be defined and reviewed by the team; they are not a blanket error-ignore flag for every PR.

## 9. Checking Policies Against Rendered Output

Schema validates shape; policy validates what the organization permits. A policy run against Helm source might miss fields produced by templates. Thus Kubernetes resource rules should generally run on rendered manifests.

Example using Conftest with current Rego syntax. [Conftest documentation](https://www.conftest.dev/) explains how to organize policies and run `deny` rules on configuration data.

Create `policy/catalog.rego` in your controlled policy set:

~~~rego
package main

deny contains msg if {
    input.kind == "ConfigMap"
    input.metadata.name == "catalog-settings"
    object.get(input.metadata, "namespace", "") == ""
    msg := "catalog-settings must declare its target namespace"
}

deny contains msg if {
    input.kind == "ConfigMap"
    input.metadata.name == "catalog-settings"
    input.metadata.namespace == "catalog-prod"
    object.get(input.data, "LOG_LEVEL", "") == "debug"
    msg := "catalog-prod must not use LOG_LEVEL=debug"
}
~~~

Run separately against each output:

~~~bash
conftest test \
  /workspace/artifacts/render.RUN_ID/candidate/dev.yaml \
  --policy /trusted-policy

conftest test \
  /workspace/artifacts/render.RUN_ID/candidate/prod.yaml \
  --policy /trusted-policy
~~~

In this lab, changing the base to `debug` must fail the prod policy check even though both dev and prod render cleanly and the ConfigMap passes schema validation.

These two rules serve only the lab's goals. They are not a comprehensive guardrail: they do not check all kinds, catch every wrong namespace, or handle duplicate identifiers. A "policy PASS" report must accompany the policy set and version used.

A production policy suite might check:

| Category | Example |
|---|---|
| Scope | Namespace and cluster must belong to the declared target |
| Workload | Forbid privileged rights outside approved exceptions |
| Supply chain | Images from allowed registries, using required artifact identifiers |
| Network | Service or Ingress types permitted in that environment |
| Permissions | Detect ClusterRole, ClusterRoleBinding, or overly broad rights |
| GitOps | Alert on changes to project, destination, sync policy, and finalizers |
| Lifecycle | Flag removed resources, renames, or field changes causing recreation |

The policy suite used by the gate is also a trusted component. A PR modifying `policy/` should not weaken the very gate validating that PR without a review mechanism protecting policies. You can validate application changes with approved policies and validate policy changes via a separate flow with allow/deny test fixtures.

## 10. Resource-Based Comparison for Accurate Impact Review

### 10.1. Text Diff Is a Starting Point

In the lab, a text diff suffices to show `LOG_LEVEL` changing in both namespaces. In large repositories, changes in field ordering or document order create substantial noise.

Supplement with a parsed representation:

~~~text
target → resource identity → resource body
~~~

The identity key should include:

~~~text
logical cluster / API group / kind / namespace / name
~~~

`apiVersion` must still be retained and checked; API version changes must not be masked when identifying the same logical resource. Mapping versions of an API or handling special resources requires explicit rules in the diff tool.

Cluster-scoped resources must not have namespaces handled like namespaced resources. Namespaced resources omitting a namespace must apply target and renderer rules properly rather than blindly assigning a default namespace to every kind.

Filename is not a resource key. Renaming `deployment.yaml` to `workload.yaml` might change no resources at all; changing `metadata.name` inside the same file represents one resource disappearing and a new resource appearing.

### 10.2. Categorizing Changes

Reports should group changes into:

- Added: identity present only in candidate.
- Modified: same identity with changed contents.
- Removed: identity present only in base.
- Unchanged: identical under comparison rules.
- Special handling: hooks using `generateName`, sensitive data, or pairs that cannot be matched with certainty.

"Removed" in a desired diff does not yet confirm a resource was deleted from the cluster. That depends on management history, prune settings, sync policies, and live state. Still, it signals a deletion impact requiring review.

Preserve array semantics during normalization. Do not alphabetically sort every array: some lists carry order-dependent meaning. Strip only differences explicitly identified as noise and document those exclusions.

Do not strip all annotations, all labels, or arbitrary parts of `spec` just to shorten diffs. Those fields can alter tracking, policy, routing, or workload behavior.

### 10.3. Detecting Conflicts Across Targets

Within a single cluster, two Applications can render the same resource identity. Each output is individually valid, yet combined they still conflict in ownership or configuration.

When inventory permits, add identity collision checks across Applications sharing a destination. Avoid reporting false conflicts between two distinct clusters merely because they share a namespace and resource name.

A "no duplicates" report applies only within the evaluated inventory. It does not prove no out-of-inventory Application or external tool also manages that resource.

## 11. Protecting Data and Privileges of PR Jobs

A PR is an input that must be handled according to its real trust level. A render command can read files, fetch dependencies, or invoke plugins. Do not grant production deployment credentials to a job simply because it is named "validation."

Recommended design for PR render jobs:

- Run on ephemeral runners with least privilege.
- Grant only necessary repository read permissions; avoid write-capable tokens.
- Do not inject production kubeconfigs or sync-capable Argo CD tokens into routine render jobs.
- Use approved, version-pinned renderers and wrappers.
- Control network dependencies and plugin execution capabilities.
- Prevent caches from untrusted PRs from becoming executable inputs to later privileged jobs.

With GitHub Actions, be cautious when combining `pull_request_target` or `workflow_run` with untrusted content. GitHub warns against checking out untrusted code in privileged contexts and recommends least-privilege tokens. See [Secure use of Actions](https://docs.github.com/en/actions/reference/security/secure-use).

These measures are architectural recommendations for the lesson's pipeline; exact permissions must match your organization's runners, Git platform, and dependency sources. This example does not require creating tokens or posting PR comments.

### 11.1. Manifests Can Contain Secrets

A Kubernetes Secret typically holds base64 data; base64 does not make data safe to publish. Helm can also generate passwords or place sensitive data in annotations, ConfigMaps, or custom resource fields.

Therefore:

- Do not automatically print full manifests and raw diffs to logs or PR comments.
- Do not assume a CI artifact is safe just because it is absent from logs.
- Restrict readers, retention periods, and download scope of diagnostic artifacts.
- Present sensitive diffs using resource identities and controlled field-change summaries.
- Do not rely on simple string masking as the sole safeguard for all sensitive data formats.

For Secrets, a report usually needs only to show which keys were added, removed, or changed without exposing values. If storing hashes for comparison, evaluate low-entropy guessing risks; hashing does not automatically solve secrecy.

In the ConfigMap lab, `LOG_LEVEL` and `CACHE_TTL` are non-sensitive data so diffs can be inspected directly. That condition must not be generalized to production manifests.

## 12. When to Add Server-Side Dry-Run

A separate stage can use a test cluster to validate closer to an API server:

~~~bash
kubectl --context validation-cluster \
  --namespace catalog-prod \
  apply --dry-run=server \
  --validate=strict \
  --filename candidate-prod.yaml \
  --output=name
~~~

This command illustrates a prepared and authorized validation environment. It does not belong in the unprivileged render job described earlier. Never swap `validation-cluster` for a production context just to make a PR check "more realistic."

[kubectl apply documentation](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_apply/) distinguishes client-side and server-side dry-run: server mode sends requests to the API server without persisting objects. Dry-run requests still require appropriate write/admission permissions; they are not a "read-only" permission. [Kubernetes API Concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/#dry-run) describes how admission, defaulting, validation, and webhook side-effect constraints apply.

Understand its limits:

- The validation cluster must have relevant CRDs, admission webhooks, and configurations installed.
- Having both a CRD and a CR in the same stream does not mean dry-run installs the CRD so the next CR request recognizes it.
- Required namespaces must already exist if requests rely on them; dry-running Namespace creation does not create it for subsequent requests.
- Dry-run does not pull images, schedule Pods, mount volumes, or test database connectivity.
- Results may depend on objects already present in the validation cluster.
- This illustrative apply command does not reproduce all of Argo CD's sync strategies, hooks, and ordering.

If dry-run is rejected due to missing permissions or unsupported webhooks, report that error type accurately. Do not switch to a privileged context or disable the check to force a green status without reviewing the root cause.

## 13. Relationship to Argo CD and Limits of Local Checks

The goal is to validate the configuration Argo CD will produce, so the contract between both sides must align:

| Component | What to Reconcile |
|---|---|
| Application source | Repo, revision, path, or chart |
| Renderer | Version and options |
| Parameters | Values, patches, images, namespace, release name |
| Capabilities | Kubernetes version and API versions relied on during render |
| Dependencies | Additional sources, chart dependencies, remote bases |
| Destination | Logical cluster and target namespace |
| Source of control | Direct Application declaration, App of Apps, or ApplicationSet |

If a PR renders `overlays/prod` while the actual Application points to `overlays/prod-west`, a green check provides no assurance for the deployed target.

With Config Management Plugins, invoking Kustomize or Helm directly can bypass the plugin's generation step. You need a validation method matching the plugin and the trust level of the executed code. If it cannot be simulated, document that gap rather than labeling it equivalent to Argo CD.

A job with read access to Argo CD in a trusted environment can pull extra metadata to reconcile Application specs or desired states. However, that is a different source of evidence from comparing two Git snapshots; the output of an Application tracking the current branch is not automatically the PR candidate's output.

PR checks also do not prove that:

- Argo CD successfully fetched Git.
- The Application synced or became Healthy.
- Pruning completed.
- Pods are running the desired image.
- Runtime meets SLOs.

Those conclusions require post-merge and post-deployment operational data. Never name a job "deployment successful" when it has only finished offline rendering.

## 14. Reports Sufficient for Review and Decision-Making

Example report for a PR changing `LOG_LEVEL` in base:

~~~text
Comparison:
  mode: merge-candidate
  base: <full-base-commit>
  candidate: <full-candidate-commit>

Renderer:
  kustomize: <pinned-version>
  inventory: <trusted-inventory-revision>
  policy: <trusted-policy-revision>
  schemas: <schema-snapshot-id>

Target catalog-dev:
  render: PASS
  objects: 1
  schema: PASS
  policy: PASS
  modified: ConfigMap catalog-dev/catalog-settings
  public field change: data.LOG_LEVEL info -> debug

Target catalog-prod:
  render: PASS
  objects: 1
  schema: PASS
  policy: FAIL
  reason: catalog-prod must not use LOG_LEVEL=debug
  modified: ConfigMap catalog-prod/catalog-settings

Server validation:
  NOT_RUN: offline PR validation job

Overall:
  FAIL: production policy violation
~~~

You do not need to paste full manifests into descriptions for a report to be useful. Store detailed outputs in properly access-controlled artifacts and provide a summary keyed by resource identity.

Status names should be precise:

- `PASS`: check ran and succeeded within the declared scope.
- `FAIL`: check conditions were not met.
- `ERROR`: validation tool or infrastructure failed to execute.
- `NOT_RUN`: did not run; never present as passing.
- `EXCEPTION`: documented exception with justification, accountable owner, and specific scope.

For required gates, infrastructure errors or undetermined scope must not silently turn into PASS. Separate, stable check names for render, schema, and policy help reviewers pinpoint exact blocking reasons.

If using path filters in workflow triggers, ensure a change capable of affecting deployments never causes all required checks to vanish. How skipped/pending states behave depends on the platform; verify gate configurations with representative change scenarios.

## 15. Practice Scenarios and Expected Outcomes

Test each change independently on a separate branch or commit. After each run, inspect the per-target report rather than looking only at the overall status.

| Scenario | Action | Outcome to Observe |
|---|---|---|
| Shared base | Change `LOG_LEVEL` to `debug` in base | Both dev and prod change; prod policy fails |
| Dev only | Keep base `info`, add dev patch changing log level | Dev changes; prod stays unchanged |
| Broken patch | Reference a nonexistent patch file | Render fails; no bogus diff against empty file |
| Empty output | Make a root emit zero resources in a controlled test | Blocked per target expectations |
| Rename | Rename the ConfigMap | Reports one identity removed and one new identity added |
| Wrong namespace | Change prod overlay namespace to another namespace | Target scope check must catch it |
| Deleted root | Remove prod overlay from candidate | Must not silently drop target; requires lifecycle/inventory review |
| Tampered gate | PR modifies check script to always exit 0 | Must not disable trusted gate |
| Base moves | Update target branch while PR is open | Evidence for old candidate must be re-evaluated |

Example dev-only patch:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: catalog-dev
resources:
  - ../../base
patches:
  - target:
      version: v1
      kind: ConfigMap
      name: catalog-settings
    patch: |-
      - op: replace
        path: /data/LOG_LEVEL
        value: debug
~~~

Replace the dev overlay's kustomization with this example while keeping `LOG_LEVEL: info` in base. The dev candidate must have `debug`; the prod candidate remains `info`. This is a much clearer fix for impact scope than disabling production checks.

If namespace checks are not yet implemented and the wrong-namespace scenario passes green, record that as a gap in your gate. Do not claim the two lab policy rules provide complete target control.

## 16. Diagnosing Misleading Outcomes

### Render Succeeds with Zero Resources

Check the chosen root, template conditionals, resource lists, and values sets. Count actual parsed YAML documents. Never let a schema tool reporting zero checked resources pass as evidence that "everything is valid."

### CI and Argo CD Produce Different Outputs

Compare commits, tool versions, Application parameters, values ordering, capabilities, plugins, and dependencies. Reconcile each resolved input before tweaking diff filters.

If CI render metadata fails to replicate Application overrides, fix the render contract. Ignoring differing fields only hides the root cause.

### Every Render Diffs Even When the PR Is Unchanged

Look for random data, timestamps, external-to-Git data, dependencies on mutable branches/tags, and tool versions. Render twice in a clean environment to isolate sources of volatility. Do not use a blanket whitelist ignoring all changes to a resource just to shorten reports.

### Many Resources Appear Newly Added

Check whether base checked out properly, whether base rendering failed, or whether namespaces/names changed. An empty base file caused by a shell error can produce a diff that misleads reviewers.

### Schema Reports Missing Custom Resource Definition

Identify the CRD and version, supply schemas from the proper source, and re-run. If granting a temporary exception, clearly state which resources went unchecked and who owns the risk. Do not conflate network schema-download failures with manifest content errors.

### Candidate Is Valid Yet Fails to Deploy

Check gaps between offline gates and the target environment: actual served APIs, admission, quotas, permissions, images, networking, and runtime dependencies. This does not necessarily mean rendering was wrong; it indicates evidence is needed from later stages.

## 17. Completion Criteria for a Production-Ready Pipeline

A workflow meets this lesson's goals when the team can demonstrate that:

1. Every result is tied to specific base, candidate, and render configurations.
2. All affected render roots are identified, including shared dependencies.
3. Renderer errors, unexpected empty outputs, and tool failures are never converted into passes.
4. Outputs are fully parsed; identifiers, counts, duplicates, schemas, and policies are checked within the declared scope.
5. Diffs highlight added, modified, removed, and sensitive resource changes.
6. PR jobs operate with appropriate privileges and do not leak data in logs, comments, or artifacts.
7. Reviewers know what was verified offline, what requires an API-server environment, and what can only be confirmed post-deployment.
8. New changes invalidating prior evidence trigger re-validation via the repository's integration rules.

The desired outcome is an informed merge decision: reviewers see the manifests the candidate produces, understand which targets it impacts, and recognize the limits of available evidence. After merge, Argo CD and operational observation confirm delivery of that desired state into the cluster.