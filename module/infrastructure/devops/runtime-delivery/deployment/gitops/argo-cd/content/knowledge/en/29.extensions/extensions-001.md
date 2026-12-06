# Identifying Config Management Plugin Needs Beyond Built-in Tools

An existing pipeline with many shell commands does not necessarily need to be moved into Argo CD in its entirety. You need to distinguish which step generates Kubernetes desired manifests and which steps are builds, checks, secret provisioning, or runtime operations. A Config Management Plugin should only be considered when there is a specific gap in the manifest generation step and someone is responsible for operating that gap.

In the **DEVOPS_ARGO_CD** module, Git holds the desired state and Argo CD reconciles it against the cluster. Built-in tools handle many common deployment structures. CMP extends how manifests are generated while also introducing additional tools, code, and permissions into the rendering environment; its benefits must be weighed against using native tools or pre-rendering in CI.

This lesson presents a decision process and a small lab before installing a plugin. Repository names, registries, images, contexts, and namespaces are illustrative; replace them with real lab data. Do not use production credentials, do not apply output merely because the renderer ran successfully, and do not install an unvetted plugin into a shared instance.

## 1. CMP extends the render step, not all of Argo CD

```mermaid
flowchart LR
    G[Source at selected revision] --> R{Manifest generation method}
    R --> N[Directory, Helm, Kustomize, Jsonnet]
    R --> P[Config Management Plugin]
    N --> M[Kubernetes YAML or JSON]
    P --> M
    M --> D[Argo CD compare and diff]
    D --> S[Sync by permissions and policy]
    S --> K[Workload on target cluster]
```

CMP takes appropriate source/inputs and produces Kubernetes objects for Argo CD to process further. It does not automatically replace the sync controller, AppProject permissions, Kubernetes RBAC, or resource health mechanisms.

The following tasks typically belong to other layers:

| Need | Layer to consider first |
|---|---|
| Build/test/push images | CI and artifact systems |
| Generate multiple Applications per cluster/environment | ApplicationSet/generators |
| Run migrations at sync time | Lifecycle/hook mechanisms and migration design |
| Wait for resource application order | Sync waves/phases and readiness conditions |
| Define health for custom resources | Resource health customization |
| Display information in the UI | UI extensions or interface configuration |
| Generate manifests from an unsupported format/tool | Possibly CMP or a CI render step |

If a plugin intends to run `kubectl apply` inside `generate`, review its responsibilities. Render output should be diffed and synced by Argo CD according to policy. A command that mutates the cluster before a diff can blur the boundary between generating desired state and deploying.

Do not use CMP as a way to bypass a resource rejected by Project/RBAC. After rendering, objects must still satisfy the allowed scope and actual permissions on the target cluster.

## 2. Check built-in tools first

Argo CD natively supports Helm, Kustomize, Jsonnet, and reading manifests from a directory. Choose based on the actual input and required output, not on file count or a feeling that the repo is "complex".

| Input and need | Capability to check |
|---|---|
| Already-rendered Kubernetes YAML/JSON | Directory, include/exclude/recurse by structure |
| Chart and values/parameters | Helm source of the Application |
| Base/overlay, patches, namespace, image overrides | Kustomize source |
| Configurations generated with Jsonnet | Jsonnet support and corresponding inputs |
| Custom chart version/tool version | Built-in tool/version configuration before replacing the render pipeline |
| An internal format or another tool | Identify the renderer and check the CMP/CI gap |

Tool detection can rely on `Chart.yaml` or Kustomization files when a source tool is not explicitly selected. A mispointed path or a source declared with the wrong tool can cause errors that look like a missing feature. See [Argo CD Tool Detection](https://argo-cd.readthedocs.io/en/stable/user-guide/tool_detection/).

Directory is not a shell runner. Placing a `config.sh` file or a business JSON without `kind`/`apiVersion` in a source directory does not make Argo CD automatically know to run it or convert it into Kubernetes objects. See [Directory applications](https://argo-cd.readthedocs.io/en/stable/user-guide/directory/).

Jsonnet has native support, so "needing to generate YAML with code" is not yet sufficient reason to choose CMP. Compare the maintainability of existing languages/tools, schemas, testing, and operators instead of adding a plugin just to chain a simple command. See [Jsonnet support](https://argo-cd.readthedocs.io/en/stable/user-guide/jsonnet/).

If native features suffice, keep that source type and verify proper configuration. Unnecessary plugins create extra runtime images, dependencies, and debugging paths to maintain without changing the desired result.

## 3. Describe the render gap with a concrete scenario

A good description includes inputs, outputs, current limitations, and a reproducible example:

```text
Input: release-plan.json schema v1, dependency lock, and profile in Git.
Output: Deployment + ConfigMap with stable names/labels.
Existing renderer: vetted platform tool, version 1.7.2.
Gap: native source tools do not directly execute that renderer contract.
Constraints: no cluster reads, no external service mutations, no secret retrieval at render time.
```

This is an illustrative need profile. "Want to run a CI-like script" or "Helm is complex" does not specify the capability that needs extending. You need to know what the script does and which step the native tool lacks.

Questions to answer:

- Is there a standard renderer already in use, or is this just ad-hoc shell scripting?
- Can the same desired state be expressed with Helm/Kustomize/Jsonnet at an acceptable maintenance cost?
- Can verified output be committed instead of running the renderer inside Argo CD?
- How are source revision, tool version, dependencies, and inputs outside Git identified?
- Where can it fail, who supports it, and how do you roll back to the old tool?

A valid reason to consider CMP might be an internal DSL/tool with an established contract, or a render chain that must preserve semantics/tooling not met by current native integrations. You must still prove the output is appropriate desired state, not an ad-hoc operational plan.

A dedicated infrastructure tool with state, apply/destroy, or provider operations does not become a Kubernetes renderer simply by wrapping it in `generate`. If it does not produce valid Kubernetes objects and cannot run repeatedly and safely, CMP is usually the wrong integration point.

## 4. Compare three ways to place the renderer

| Approach | Where manifests are generated | Benefits to evaluate | Costs/constraints |
|---|---|---|---|
| Native source | Argo CD via built-in integration | Minimal custom runtime, familiar configuration flow | Must be expressible with that tool |
| CMP | Plugin environment attached to repo-server | Preserves tool/DSL and generates desired state for the selected source | Operating images, permissions, caching, errors, and plugin compatibility |
| Render in CI and store output | CI with pinned input/tool; Argo CD reads output | Enables reviewing generated manifests, reduces specialized tools in Argo CD | Managing source-output relationship, preventing stale output, and promotion history |

Rendering in CI must not be understood as uploading an arbitrary temporary artifact that Argo CD will automatically read. There must be a source/distribution path that the Application actually tracks, tying together inputs/tools/outputs and an appropriate change approval mechanism.

If storing output in Git, define who may modify generated files and how to verify they were generated accurately from source. Do not let an unrendered source change leave stale output while treating a `Synced` Application as having deployed the new source.

If using CMP, deploying a source commit is not enough to describe all inputs when the tool image or dependencies change independently. Record both the renderer/plugin version and key inputs so manifests can be reproduced during investigation or recovery.

The choice may vary by environment: a tool might be used for research/prototyping in a lab while output is verified and promoted via a different flow in production. The decision must remain consistent with the source of desired state that the Application reads.

## 5. Check configuration and versions before concluding a plugin is needed

Some errors stem from tool configuration rather than a missing extension. Examples include a wrong values file path, higher-priority parameters shadowing values, a Kustomize overlay lacking the resource to patch, or Jsonnet inputs not being passed properly.

Construct the local command corresponding to the Application source, with the same version and tool flags, then compare outputs. Do not compare local Helm at one version against a different Argo CD environment while ignoring values, API versions, and input capabilities.

Kustomize rendering Helm charts requiring `--enable-helm` is an example of a configuration trade-off: Argo CD documentation notes you can use a plugin or enable the corresponding build option in the Kustomize configuration. Global changes affect many apps, so choose according to scope and policy rather than assuming every `helmCharts` use case requires CMP. See [Kustomizing Helm charts](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/#kustomizing-helm-charts).

Similarly, needing a different binary or version may fall under environment custom tooling configuration. Having a binary in a container does not automatically create a new integration; conversely, having a CMP config when the image lacks the tool will also fail to produce output. See [Custom Tooling](https://argo-cd.readthedocs.io/en/stable/operator-manual/custom_tools/).

Tabulate differences between local and Argo CD: revision, path, tool version, flags, values/profile, dependency lock, environment, and passed files. Only after eliminating those discrepancies should you use the findings to describe a feature gap.

## 6. Minimum contract before accepting a CMP

CMP is used by repo-server to generate manifests from source according to configuration. Plugins are trusted to execute tools, so operators must evaluate code, images, and permissions before installation. See [Config Management Plugins](https://argo-cd.readthedocs.io/en/stable/operator-manual/config-management-plugins/).

The practical contract should cover:

| Property | Verification question |
|---|---|
| Clear inputs | Which files/parameters are read, and is there a schema/version? |
| Valid output | Only valid Kubernetes YAML/JSON, with no logs mixed into stdout? |
| Reproducible | Do identical inputs/tools/dependencies yield the same desired state? |
| No deployment side effects | Does it apply, write to Git, alter providers, or provision credentials during render? |
| Proper error handling | Do missing/invalid inputs return nonzero instead of an empty stream/partial output as success? |
| Least privilege | What network, credentials, volumes, and APIs are needed? |
| Operations | Is there an owner, metrics/logs, resource limits, and a recovery path? |

Avoid generating timestamps, random IDs, or automatically picking the latest dependency on every render if that data changes desired manifests outside release decisions. Such outputs can make drift/diffs hard to explain and break reproducibility.

If the renderer requires data outside Git, document its version/TTL/failure behavior and how changes are detected. Do not claim a Git SHA alone is sufficient to roll back all inputs in that case.

Do not use real secrets to test logs or errors. A renderer that retrieves secrets may place plaintext into generated manifests or caches; evaluate data boundaries further or use secret delivery on the target cluster as appropriate for your architecture.

## 7. Lab A: simple overlay needs using native Kustomize

Suppose the `catalog` application only needs a Deployment and non-secret environment configuration. The lab repo contains:

```text
native/
├── base/
│   ├── deployment.yaml
│   └── kustomization.yaml
└── overlays/dev/
    ├── configmap.yaml
    └── kustomization.yaml
```

`native/base/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
spec:
  replicas: 1
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: app
          image: registry.example.com/training/catalog:1.2.3
          envFrom:
            - configMapRef:
                name: catalog-runtime
```

`native/base/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
```

`native/overlays/dev/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-runtime
data:
  ENVIRONMENT: dev
```

`native/overlays/dev/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
  - configmap.yaml
replicas:
  - name: catalog
    count: 2
```

Render locally from the lab repo root:

```bash
kubectl kustomize native/overlays/dev
```

Expect a `catalog` Deployment with `replicas=2` and a `catalog-runtime` ConfigMap with `ENVIRONMENT=dev`. The native contract suffices here: adding a plugin just to change replica counts or attach a ConfigMap addresses no concrete feature gap.

When added to Argo CD, the source can be:

```yaml
source:
  repoURL: https://git.example.com/platform/cmp-decision-lab.git
  targetRevision: main
  path: native/overlays/dev
  kustomize: {}
```

This is only a source fragment; project, destination, namespace, and credentials are managed separately when creating a full Application. No `plugin` block is needed for this case.

The lab manifest is minimal to focus on rendering decisions. Use a real lab image with an appropriate process and add probes, resources, and security policies when running real workloads. This lesson does not require applying both the native output and the later CMP output simultaneously into a single namespace with identical resource names.

## 8. Lab B: defining the contract of a custom-input renderer

Suppose the platform team already has a standard tool that reads `release-plan.json` to generate manifests. The lab repo only holds application inputs:

```text
custom/
└── catalog-dev/
    └── release-plan.json
```

Contents of `custom/catalog-dev/release-plan.json`:

```json
{
  "schemaVersion": 1,
  "application": "catalog",
  "environment": "dev",
  "replicas": 2,
  "image": "registry.example.com/training/catalog:1.2.3"
}
```

This is business JSON, not yet a Kubernetes object. It lacks `apiVersion`/`kind` because the renderer generates those fields according to its schema/contract. Enabling directory `recurse` will not automatically turn it into a Deployment.

The small renderer below only illustrates the interface. In real scenarios, the reason to keep a custom tool must come from an established contract/semantics and existing maintenance investments; this simple example could still be expressed with Helm, Kustomize, or Jsonnet. Do not invent a new DSL just to justify installing a CMP.

Save the sample script `render-release-plan.sh` in a lab tool directory separate from the Application source, executed with Bash and `jq`. When used in a real plugin, package the managed tool into the image and invoke it by fixed path; do not automatically run arbitrary scripts fetched from an application repo.

```bash
#!/usr/bin/env bash
set -euo pipefail

source_file=${1:-release-plan.json}
if [[ ! -f "$source_file" ]]; then
  printf '%s\n' 'release-plan: input-missing' >&2
  exit 2
fi

if ! jq -e '
  type == "object" and
  .schemaVersion == 1 and
  (.application | type == "string") and
  (.application | test("^[a-z]([a-z0-9-]{0,38}[a-z0-9])?$")) and
  (.environment == "dev" or .environment == "staging") and
  (.replicas | type == "number") and
  (.replicas == (.replicas | floor)) and
  (.replicas >= 1 and .replicas <= 5) and
  (.image | type == "string") and
  (.image | length > 0)
' "$source_file" >/dev/null 2>/dev/null; then
  printf '%s\n' 'release-plan: invalid-input' >&2
  exit 2
fi

jq '
  . as $plan |
  [
    {
      apiVersion: "v1",
      kind: "ConfigMap",
      metadata: {name: ($plan.application + "-runtime")},
      data: {ENVIRONMENT: $plan.environment}
    },
    {
      apiVersion: "apps/v1",
      kind: "Deployment",
      metadata: {name: $plan.application},
      spec: {
        replicas: $plan.replicas,
        selector: {matchLabels: {app: $plan.application}},
        template: {
          metadata: {labels: {app: $plan.application}},
          spec: {
            containers: [
              {
                name: "app",
                image: $plan.image,
                envFrom: [
                  {configMapRef: {name: ($plan.application + "-runtime")}}
                ]
              }
            ]
          }
        }
      }
    }
  ] | .[]
' "$source_file"
```

The script validates before emitting objects so invalid input is not interpreted as "no resources". `jq` constructs JSON structurally without evaluating input values as shell commands. Error text is standardized and does not echo the entire source.

This check is a small schema contract, not full Kubernetes validation or image policy. The image string is only checked for non-emptiness; before deployment you must check references, artifacts, resource policies, and actual runtime conditions.

The lab tool does not read the clock, random values, the Kubernetes API, or a secret provider. The same input file and tool/dependencies will yield stable output within the example scope. When a real tool has external dependencies, those additional inputs must be explicitly specified to preserve reproducibility.

## 9. Prove the renderer runs standalone before adding CMP

From the lab repo root, invoke the script outside the source path. Replace the tool path with its actual location in your learning environment:

```bash
bash /path-to-lab-tool/render-release-plan.sh \
  custom/catalog-dev/release-plan.json > rendered-first.json
bash /path-to-lab-tool/render-release-plan.sh \
  custom/catalog-dev/release-plan.json > rendered-second.json
cmp rendered-first.json rendered-second.json
jq -s 'map({apiVersion, kind, name: .metadata.name})' rendered-first.json
```

Expect two identical JSON streams containing ConfigMap `catalog-runtime` and Deployment `catalog` with `replicas=2` and the image from input. Check selector/template labels and the ConfigMap reference as well, not just object count.

You can add a small check for the output contract:

```bash
jq -s -e '
  length == 2 and
  any(.[]; .apiVersion == "v1" and .kind == "ConfigMap" and
    .metadata.name == "catalog-runtime" and .data.ENVIRONMENT == "dev") and
  any(.[]; .apiVersion == "apps/v1" and .kind == "Deployment" and
    .metadata.name == "catalog" and .spec.replicas == 2)
' rendered-first.json >/dev/null
```

Render checks do not replace runtime tests; this Deployment remains a minimal manifest like Lab A. Substitute image/resources/security/probes for a real application if running it, and keep it within the assigned namespace/project.

Test invalid input on a copy without modifying a file used by a live app:

```bash
jq '.replicas = 0' custom/catalog-dev/release-plan.json > invalid-plan.json
if bash /path-to-lab-tool/render-release-plan.sh invalid-plan.json \
  > invalid-output.json 2> invalid-error.log; then
  printf '%s\n' 'unexpected-success' >&2
  exit 1
fi
test ! -s invalid-output.json
```

Expect the renderer to fail and stdout to contain no objects. Do not alter the wrapper to "echo an empty string and exit 0 on error". A successful empty render can lead Argo CD to treat the desired set as empty, which requires extra caution especially when prune is enabled.

Additional tests include missing input, malformed JSON, unsupported `schemaVersion`, non-integer `replicas`, and out-of-list `environment`. For a real tool, include missing dependencies, timeouts, and provider/network errors if they are part of the contract.

If the local command cannot yet produce valid output and clear errors, installing CMP will not solve the missing pieces. Finish the renderer and identify its owner first; the plugin is only the integration point into the Argo CD environment.

Lab outputs and error logs contain no secrets, but they are still separate test files; do not leave generated output inside a source directory scanned by a Directory app unless you have chosen a design that stores that output as desired state.

## 10. Sample CMP integration after an appropriate decision

Suppose evaluation shows the standard renderer should be kept inside Argo CD. The operator packages `/usr/local/bin/render-release-plan` along with `jq` and the appropriate runtime into a pinned/verified image. The input repo does not carry arbitrary renderers; the image/tool has its own owner and release process.

`plugin.yaml` inside the CMP environment:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ConfigManagementPlugin
metadata:
  name: release-plan
spec:
  version: v1
  discover:
    fileName: release-plan.json
  generate:
    command:
      - /usr/local/bin/render-release-plan
    args:
      - release-plan.json
  preserveFileMode: false
  provideGitCreds: false
```

This is a configuration file installed into the sidecar, not a CR to `kubectl apply` directly. The plugin name/version, file path, and binary must match the installation. The sidecar must be registered per release guidance, with the required CMP entrypoint/volumes and a `/tmp` separate from repo-server.

This decision exercise does not require replacing the entire repo-server Deployment. Before using the sample Application, the operator must prepare the image/tool, plugin config, and sidecar on the lab instance and confirm rendering works under the chosen UID/permissions.

Only use the sample Application after those preparations:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-cmp-lab
  namespace: argocd
spec:
  project: cmp-decision-lab
  source:
    repoURL: https://git.example.com/platform/cmp-decision-lab.git
    targetRevision: main
    path: custom/catalog-dev
    plugin:
      name: release-plan-v1
  destination:
    server: https://kubernetes.default.svc
    namespace: cmp-decision-plugin
```

Project `cmp-decision-lab` must have appropriate repo, destination, and Deployment/ConfigMap resource scopes; the namespace is bootstrapped separately. Repo read credentials are prepared with the required permissions. Do not enable automated sync/prune in the initial test step so learners intentionally inspect manifests/diffs.

The plugin source is how this source produces output, not a command that automatically chains after another source. Do not place `helm`, `kustomize`, and `plugin` together on the same source expecting Argo CD to chain them into an ordered pipeline. If a transformation chain truly needs CMP, the evaluated wrapper must explicitly cover the full chain and error contract.

If comparing against the native lab, use a separate test namespace/app and avoid two Applications owning the `catalog` Deployment in the same namespace. Tool choice does not resolve resource ownership conflicts between apps.

## 11. Evaluate permissions and operational costs before acceptance

CMP adds executable code into the desired-manifest generation path. Do not only ask "can the tool run", but also ask "what is the tool allowed to do when source or dependencies behave unexpectedly".

| Evaluation area | Scope to document |
|---|---|
| Image/tool | Trusted source, version/digest, SBOM/verification per policy |
| Filesystem | Required writable tmp/cache, shared volumes/sockets |
| Git/provider credentials | Required repos/paths/identities, which permissions can be omitted |
| Network | Which dependencies/providers, whether Internet access is needed at render time |
| User input | Which parameters/paths/profiles are accepted, never eval'd as commands |
| Output/errors | Whether manifests contain secrets, what stdout/stderr/logs/caches retain |
| Resources | Acceptable CPU/memory/disk, concurrency, and render duration |
| Lifecycle | Owner, upgrades, rollbacks, source schema compatibility |

A render-only plugin does not inherently need `cluster-admin` or the application controller's kubeconfig. If it needs to fetch Secret/provider data, evaluate the new scope and leakage risks through generated output; do not grant broad permissions just to clear an error.

Repo-server and CMP in the same Pod still share Pod-level constraints such as network and ServiceAccount. Limiting volumes/runtime reduces exposure but does not automatically isolate trust domains completely. An unvetted plugin or one that runs arbitrary scripts from a repo should not be treated as a passive data library.

Caching and the rendering environment can make errors harder to diagnose than a local command. You need a way to identify the running tool version, source revision, stage, and timestamp; do not solve this by dumping the entire environment or credentials.

Timeouts exist at multiple layers across controller, repo-server, and CMP. Before raising timeouts, measure duration and dependencies; an unstable external API call remains an operational risk even with a large timeout. Do not record a default timeout number in the requirement profile as a permanent contract for every release.

Resource limits that are too small can cause OOM/timeouts; limits that are too broad open the possibility of impacting multiple apps on a shared instance. Size them based on measurements and actual load, paired with a small rollout scope instead of enabling for all sources at once.

## 12. Compare outputs before migrating a real Application

When migrating from native tools or CI-rendered manifests to CMP, preserve the identity/resource scope of the output unless the goal requires changing them. Review missing objects, added objects, and changed fields; switching renderers can inadvertently alter names, namespaces, selectors, or tracking metadata.

A useful comparison includes:

- The exact same input revision and identified profile.
- Recorded renderer/native tool/dependency versions.
- Lists of group/kind/namespace/name from both output sets.
- Diffs of meaningful data, along with the rationale for each accepted difference.
- Expected apply/prune scope, health, and permissions on the target cluster.

Do not ignore a disappearing object assuming it is merely a YAML formatting change. If prune is allowed, losing an object from desired state can lead to resource deletion. Similarly, immutable selectors or name changes can cause resource replacement instead of in-place updates.

On a lab instance with CMP installed, inspect the render before syncing:

```bash
argocd app get catalog-cmp-lab --refresh
argocd app manifests catalog-cmp-lab --source git
argocd app diff catalog-cmp-lab
```

These commands use the Argo CD context/credentials configured for the lab. Do not sync if the render is missing or has incorrect objects; verify the correct image, replicas, selector, and ConfigMap reference before introducing real workloads.

Once testing is accepted, sync according to procedure and observe runtime/health resources separately. CMP generating manifests successfully does not prove the image can run or the service responds properly. Failed tests must also distinguish input/render issues from apply/runtime issues so not every failure is blamed on the plugin.

Prepare a rollback path for source/plugin/tool images before rollout. Maintain the ability to use the renderer version/schema matching older sources; if you delete the tool supporting an old schema, a Git revert may fail to render.

## 13. Record the decision with problem, evidence, and owner

A CMP decision can be stored using the following template in your team's architecture management system, without creating extra operational files if your existing process already captures this information:

```yaml
problem:
  inputContract: release-plan schema v1
  requiredOutput: Deployment and ConfigMap
  nativeGap: '<UNMET_FEATURE_OR_CONTRACT>'
options:
  nativeTools: '<TEST_RESULTS_AND_COSTS>'
  ciRenderedOutput: '<SOURCE_OUTPUT_REVIEW_FLOW>'
  cmp: '<SPECIFIC_BENEFITS_AND_RISKS>'
decision:
  chosenApproach: '<NATIVE_CMP_OR_CI_RENDER>'
  scope: '<SELECTED_APPLICATIONS_AND_ENVIRONMENTS>'
  owner: '<RESPONSIBLE_TEAM>'
  rendererVersion: '<VERSION_OR_IMAGE_DIGEST>'
  recovery: '<TESTED_ROLLBACK_METHOD>'
evidence:
  renderContract: '<OUTPUT_AND_ERROR_TEST_RESULTS>'
  permissionReview: '<CREDENTIAL_NETWORK_VOLUME_SCOPE>'
  rolloutObservation: '<LAB_RESULTS_AND_LIMITATIONS>'
```

This is an illustrative record schema, not a Kubernetes resource. Replace placeholders with concrete data; do not use "needs CMP because it is custom" as a conclusion in place of testing.

For example, Lab A concludes with native Kustomize because replica/config needs are fully satisfied and there is no specialized renderer to preserve. Lab B only suffices to demonstrate the renderer interface; a CMP decision also depends on whether a real standard tool exists, native conversion costs, how CI output is managed, and operational permissions.

If there is no owner to maintain the image/tool/schema, that is a cost to resolve before putting it into a critical deployment path. Do not treat a one-off prototype as a render product ready for long-term operations.

When needs change, update the decision to match the final implementation. A plugin that was once necessary might be replaced by a native feature or CI rendering after environment/tool changes; do not keep a CMP simply because it was installed previously.

## 14. Scenarios that commonly lead to choosing CMP by mistake

| Scenario | What to check first |
|---|---|
| Only need to change image/replicas per environment | Helm values, Kustomize overlays/image overrides |
| Have many similar clusters/apps | ApplicationSet and repo structure |
| Want to run tests after sync | Appropriate lifecycle/hooks or pipelines |
| Chart needs a different flag/version | Native/custom tool config capabilities and impact scope |
| Have JSON files that Directory ignores | Are those JSONs Kubernetes objects or inputs needing a renderer? |
| Want Helm plus additional patches | Specific transformation needs and Kustomize/native capabilities first |
| Works locally, fails in Argo CD | Tool version, path, passed files, permissions, and dependencies |
| Want to inject secrets at render time | Secret delivery architecture, cache/output exposure, and required permissions |
| Tool must apply or hold state outside the cluster | Does it fit the Kubernetes manifest generation contract? |
| Renderer returns empty output on error | Fix the error contract before integrating |

A plugin can wrap multiple valid steps, but each added step needs clear inputs/outputs and boundaries. Adding retries, credentials, or network access to mask an undefined dependency does not make the render contract more durable.

If discovery matches too many sources accidentally, narrow the file/pattern and Application scope; do not open a plugin instance-wide just so one app can find it. Each lab app should have its actual selected tool verified by configuration and output, not just by repo filenames.

If the UI still displays old errors after a plugin change, distinguish cached errors from whether the tool/config rolled out properly. Use release-appropriate diagnostics to identify the actual render run; arbitrary restarts do not replace proof of which version/input is running.

Do not copy old plugin instructions into the current release while skipping how sidecars/config files are installed. Verify the schema and integration path for your release instead of trying to apply an unsupported kind and then escalating Kubernetes permissions to fix errors.

## 15. Completion criteria for identifying needs

This practice is complete when the learner can:

- Identify the manifest generation step and distinguish it from CI, lifecycle, ApplicationSet, or runtime operations.
- Try suitable native tools first and describe the gap with reproducible inputs/outputs.
- Compare CMP against storing CI-rendered output, including history, review, and recovery.
- Run the lab renderer standalone, verify stable output, and confirm invalid input returns nonzero with no false empty desired set.
- State the permissions, image/tool/dependencies, and owner required before operating CMP.
- Record the decision with evidence and scope, even when the final conclusion is that no plugin is needed.

If CMP is chosen, proceed to deploy on the lab instance per release guidance, verifying manifests/diffs and the application lifecycle before expanding. If native or CI rendering is chosen, maintain the same standards for inputs, outputs, permissions, and desired-state reproducibility.

CMP is useful when it connects a necessary render contract into Argo CD through an operable interface. A good decision identifies the missing capability, how to verify it, and who maintains it, rather than turning every pipeline difference into a new plugin.