# Evaluating the OCI Generator by Version Support

## Objective and Opening Scenario

A team already uses Helm charts stored in an OCI registry and wants to move its ApplicationSet inventory into an OCI artifact. They add `oci:` to `generators`, only for the cluster to reject the field as invalid, or the file is accepted while the controller fails to generate Applications as expected.

The cause may be inferring one OCI capability from another OCI capability. The fact that Argo CD can read OCI Helm charts or use an OCI artifact as an Application source does not by itself prove the ApplicationSet controller includes an OCI generator.

**The OCI generator was added in upstream Argo CD release v3.6.0.** The release notes explicitly document this feature. Therefore, start with version-specific evidence rather than relying solely on `stable` documentation or an online snippet. [Argo CD v3.6.0 Release](https://github.com/argoproj/argo-cd/releases/tag/v3.6.0).

This lesson falls within the scope of DEVOPS_ARGO_CD: Git as the source of desired state, Argo CD generating and reconciling Applications for Kubernetes delivery. An OCI artifact can be input packaged from Git; Git can still hold the ApplicationSet manifest referencing an approved artifact.

After this lesson, learners can:

- Distinguish the OCI generator from Helm OCI and Application OCI sources.
- Inspect CRD, controller, repo-server, and CLI against the actual release.
- Evaluate artifacts, layers, media types, revisions, and credentials.
- Preview an OCI directory generator in a supported environment.
- Identify signature verification limitations at the referenced release milestone.
- Classify results as usable within tested scope, unsupported, or insufficient evidence.
- Plan upgrades, fallbacks, and lifecycle checks.

Commands and manifests in this lesson serve evaluation/lab purposes. This lesson does not claim to have tested a specific learner's Argo CD installation. The primary technical baseline referenced is upstream v3.6.0; for other versions, repeat the verification process.

## 1. Three OCI capabilities to distinguish

| Capability | Configuration target | Question answered |
|---|---|---|
| Helm chart from OCI registry | Helm source and matching credentials | Where does one Application fetch its chart? |
| OCI artifact as Application source | `Application.spec.source.repoURL`, revision, path | Which artifact does one Application read manifests from? |
| ApplicationSet OCI generator | `ApplicationSet.spec.generators[].oci` | Which Applications are generated from directories/files inside an artifact? |

An installation may support the first row without yet supporting the last row. URL syntax and credentials also differ across usage paths; do not copy an entire Helm OCI config to native OCI merely because they share a registry.

### 1.1. OCI generator produces Applications

Model:

~~~mermaid
flowchart LR
    A[Git and approved build pipeline] --> B[OCI artifact with manifests or inventory]
    B --> C[OCI generator]
    C --> D[Directory or file parameters]
    D --> E[ApplicationSet template]
    E --> F[Application]
    F --> G[Argo CD reads source and syncs workloads]
~~~

Child Application sources can point to the same OCI artifact or a separate Git repository. These are two distinct reference layers:

~~~text
Generator revision:
  Determines parameter sets and ApplicationSet membership.

Application targetRevision:
  Determines workload contents read by the Application.
~~~

Changing the generator revision does not guarantee child `targetRevision` updates as intended if the template still hardcodes an old fixed value.

### 1.2. An OCI artifact is not only a runnable container

Artifacts can package YAML, JSON, charts, or other content. The OCI generator must read content in a format supported by Argo CD; a multi-layer application container image does not automatically become a valid manifest bundle.

Do not treat a successful `docker pull` as proof that the generator can read directories inside. Pulling an artifact, unpacking the right layer, and generating the right Applications are separate steps.

## 2. Version-specific evidence

### 2.1. Referenced upstream milestones

| Milestone | Evidence | Appropriate conclusion |
|---|---|---|
| Upstream v3.5.0 | Inspected ApplicationSet types lack the `oci` generator | Do not treat v3.6 native OCI generator examples as built-in to this release |
| Upstream v3.6.0 | Release notes, `OciGenerator` type, schema, and generator code present | Basis exists to evaluate this release's OCI generator |
| Patch or newer release | Must inspect release notes, schema, and corresponding tests | Do not assume every limit/behavior matches v3.6.0 |
| Vendor distribution with backports | Requires evidence from build and vendor | Do not infer solely from displayed minor version |
| `master`/`latest` branch | May contain unreleased work in progress | Do not use as runtime evidence for an installed version |

Checking data types at exact tags prevents mistakes from redirected documentation pages. [ApplicationSet types v3.5.0](https://github.com/argoproj/argo-cd/blob/v3.5.0/pkg/apis/application/v1alpha1/applicationset_types.go), [ApplicationSet types v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/pkg/apis/application/v1alpha1/applicationset_types.go).

This table is not a recommendation to install an unpatched `.0` release. When selecting an operational version, use an organization-approved patch release with upgrade and security evaluation.

### 2.2. Do not assign maturity labels by guesswork

Having documentation for a feature does not prove every production requirement is satisfied. Conversely, not seeing its name in an Alpha/Beta table does not mean every usage path is certified stable.

Read release notes, feature maturity, and known limitations for your exact release. If your organization requires a specific support tier or vendor commitment, record that as its own criterion. [Feature maturity](https://argo-cd.readthedocs.io/en/stable/operator-manual/feature-maturity/).

### 2.3. Do not confuse upgrading the CLI with upgrading the server

A newer CLI may understand a new manifest field while an older server or controller lacks the needed fields or RPCs. A newer CRD also does not inject new handling code into an older binary.

Inspect all components, especially during active rollouts or when replicas run mixed images.

## 3. Inventorying the live installation

### 3.1. Record versions and images

~~~bash
argocd version --argocd-context lab

kubectl --context platform-lab -n argocd get deployments,statefulsets -o wide
~~~

Workload names vary by Helm chart, operator, or installation method. After identifying the ApplicationSet controller, repo-server, API server, and application controller, read the running container images for those workloads.

Example using verified default names:

~~~bash
kubectl --context platform-lab -n argocd get deployment argocd-applicationset-controller -o jsonpath='{.spec.template.spec.containers[*].image}'

kubectl --context platform-lab -n argocd get deployment argocd-repo-server -o jsonpath='{.spec.template.spec.containers[*].image}'
~~~

Image tags are only one clue; for higher precision, inspect running Pod image IDs/digests and rollout status. Do not draw conclusions from a new Deployment manifest while old Pods still handle requests.

Never ask team members to dump tokens or kubeconfigs just to record versions. Secrets are unnecessary for this step.

### 3.2. Inspect the live schema

~~~bash
kubectl --context platform-lab explain applicationset.spec.generators.oci --api-version=argoproj.io/v1alpha1
~~~

If `kubectl` or OpenAPI does not support that query conveniently, read the live CRD with appropriate audit permissions:

~~~bash
kubectl --context platform-lab get crd applicationsets.argoproj.io -o json
~~~

Confirm the `oci` field exists in the served version's schema, not merely seeing the string "OCI" in an unrelated description.

Having the field in the CRD is a necessary condition, not proof that the controller or repo-server can execute it. Missing the field is a clear signal to stop applying the new manifest and investigate version and upgrade plans.

### 3.3. Inspect the preview path

~~~bash
argocd appset generate --help
~~~

Verify CLI/server support for the generation path needed. Then run a minimal test case per the lab steps below.

Distinguish:

- CLI does not recognize command or flag.
- API server does not recognize the RPC.
- CRD rejects the field.
- Controller lacks the generator.
- Repo-server cannot process OCI contents.
- Registry or artifact is invalid.

These failures have different fixes. Do not disable strict validation or guess alternate field names just to force a file to be accepted.

### 3.4. Use server dry-run for what it actually tests

~~~bash
kubectl --context platform-lab apply --dry-run=server --validate=strict -f oci-directory-lab.yaml -o yaml
~~~

This checks API/schema/admission of the parent at that moment. It does not run the full generator pipeline or prove workloads work.

Inspect output to verify the `oci` field is preserved and understood. Do not use `--validate=false` as evidence of feature support. If a field is dropped or raises an unknown-field warning, treat that as a finding to address, not a warning to ignore.

### 3.5. Never blindly update only the CRD

If support is missing, return to your system's upgrade procedure. CRDs, binaries, charts/operators, and related configs must be coordinated.

Do not apply a CRD from `master` onto production just to make a new manifest pass validation. Letting schema accept an object that an older controller cannot process makes operations harder to diagnose.

An upgrade plan needs appropriate snapshots/backups, lab validation, compatibility checks, release notes, and an evaluated rollback plan. [Upgrading v3.5 to v3.6](https://argo-cd.readthedocs.io/en/release-3.6/operator-manual/upgrading/3.5-3.6/).

## 4. Evaluating the artifact before the generator

### 4.1. Directory and file are two modes

| Mode | Data used to generate parameters | Illustrative need |
|---|---|---|
| Directories | Directory structure inside artifact | Each component directory becomes an Application |
| Files | Matching YAML/JSON contents inside artifact | Each config record produces Application parameters |

In a directory example:

~~~text
bundle/
└── components/
    ├── alpha/
    │   └── configmap.yaml
    └── beta/
        └── configmap.yaml
~~~

Pattern `components/*` targets the `alpha` and `beta` directories inside unpacked content, not registry repository paths or paths on the repo-server host.

In file mode, check record schemas, required keys, nulls, arrays/objects, and release-specific path structures. Do not treat YAML parsing cleanly as having validated destinations or permissions.

### 4.2. Layers and media types

OCI source documentation for the referenced release requires artifacts compatible with repo-server mechanics, including accepted layer counts and media types. Defaults include `tar+gzip` for OCI layers and matching Helm chart content types.

A multi-layer artifact or a layer with a different media type may be rejected. Adding custom media types is a repo-server configuration change requiring review, not a single ApplicationSet field tweak. [OCI source in release 3.6](https://argo-cd.readthedocs.io/en/release-3.6/user-guide/oci/).

Do not inspect only the outer manifest's media type; inspect the descriptor of the layer holding the contents Argo CD will read.

### 4.3. Tags are not synonymous with immutability

Tag `1.0.0` looks like a version, yet a registry can allow overwriting it. Digests identify content under OCI; tag immutability policies are separate registry rules.

When evaluating, record:

~~~text
Registry/repository:
Declared reference:
Digest resolved at inspection time:
Layer count and layer media types:
Directory/file structure after unpacking:
Who has permission to push, retag, or delete artifacts:
Retention and immutability policies:
~~~

If both generator and child specify a tag and that tag moves between two reads, they can see different contents. "Same revision string" does not guarantee identical content when the reference is mutable.

### 4.4. Generator and child revisions must be managed with shared intent

Example of mismatched intent:

~~~yaml
generators:
  - oci:
      revision: 1.1.0
      # ...
template:
  spec:
    source:
      targetRevision: 1.0.0
~~~

The generator can discover a new directory from `1.1.0` while the child still reads source `1.0.0`, where that directory does not exist yet.

The two revisions do not always have to match: a file generator can use OCI as inventory and Git for workloads. But if the design expects the same bundle, both references must update together or enforce consistency.

## 5. Credentials, TLS, and network environment

### 5.1. Pulling on a laptop does not prove Argo CD can pull

A user's workstation may have registry logins, CAs, or proxies different from repo-server. The OCI generator uses Argo CD's repository service, so you must verify the installation's actual access path and credentials.

v3.6.0 generator code calls OCI directory/file reading methods through the repository service. This is why repo-server and its API must support the same capability. [OCI generator code v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/applicationset/generators/oci.go).

### 5.2. Do not mix the two OCI configuration paths

Native OCI sources use repository type `oci` configuration. Helm OCI uses Helm/`enableOCI` configuration and its own URL rules.

Check the exact documentation for your release and source type. Do not assume adding `enableOCI` to every Git or Helm Secret suffices for the OCI generator.

A lab can use a public artifact in a lab registry to separate content errors from private credential errors. Production evaluation still requires testing private registries and least-privilege pull permissions if required.

Never commit usernames/passwords/tokens in lesson manifests. Repository Secrets or credential templates must be provisioned via your organization's secret management mechanism.

### 5.3. Do not fix TLS errors by globally lowering protections

Distinguish untrusted CAs, DNS, proxies, authentication, and repository permissions. Install CAs or fix endpoints to match lab design.

Plain HTTP registries and insecure flags can behave differently across releases. Do not take an old Helm OCI snippet and assume repo-server handles native OCI identically.

## 6. Conditional lab: directory generator on a supported version

### 6.1. Pre-lab gate

Proceed only when evidence confirms:

~~~text
CRD accepts the oci field.
ApplicationSet controller includes the OCI generator.
Repo-server supports reading OCI directories/files.
CLI/server preview is compatible.
Registry/credentials/CA work.
Artifact uses an accepted format.
~~~

If not met, record `NOT_SUPPORTED` or `INSUFFICIENT_EVIDENCE` for the current environment and move to the alternatives section. Do not upgrade a cluster solely to finish this evaluation lesson.

### 6.2. Prepare two harmless components

In `bundle/components/alpha/configmap.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: alpha-settings
data:
  component: alpha
  release: "1.0.0"
~~~

In `bundle/components/beta/configmap.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: beta-settings
data:
  component: beta
  release: "1.0.0"
~~~

Omit `namespace` so the lab uses the Application's destination namespace. Never pack secrets or credentials into artifacts.

Directories outside `bundle` must not leak into the archive unintentionally. Check the file list before pushing.

### 6.3. Package and push to a lab registry

Bash example, from the parent directory containing `bundle`:

~~~bash
tar -czf bundle-1.0.0.tar.gz -C bundle .

tar -tzf bundle-1.0.0.tar.gz

oras push ghcr.io/example/argo-oci-lab:1.0.0 bundle-1.0.0.tar.gz:application/vnd.oci.image.layer.v1.tar+gzip
~~~

Replace registry/repository with a writable lab location. Log in securely via your prepared mechanism; never put passwords into shell history.

The push command creates or updates a real artifact in the registry when executed. Pick a fresh tag or an immutable registry matching your goal, avoiding overwriting versions used by other systems.

Using a single tarball layer with an explicit media type makes format verification deterministic instead of assuming every ORAS version's directory push behaves identically. [ORAS push](https://oras.land/docs/commands/oras_push/).

### 6.4. Record digest and inspect layers

~~~bash
oras resolve ghcr.io/example/argo-oci-lab:1.0.0

oras manifest fetch ghcr.io/example/argo-oci-lab:1.0.0
~~~

Read output and record digest, layer count, and media type. Do not confuse the manifest digest with the layer digest.

ORAS commands test the registry from the learner's machine. They do not prove repo-server uses the right credentials or sees the same content. [ORAS resolve](https://oras.land/docs/commands/oras_resolve/), [manifest fetch](https://oras.land/docs/commands/oras_manifest_fetch/).

### 6.5. Lab project and namespace

Provision namespace `oci-gen-lab` via the platform. Project `oci-gen-lab` must allow:

~~~text
Selected OCI source repository.
Lab cluster.
Namespace oci-gen-lab.
ConfigMap kind.
No management namespaces or cluster-scoped resources.
~~~

`sourceRepos` syntax must match your release's URL and matching rules. Verify with a real test case; do not open a global source wildcard just to bypass configuration errors.

Both lab children share the same namespace yet have distinct ConfigMap names, so they do not fight over one resource. If packaged sources share resource names, separate namespaces or identities before syncing.

### 6.6. Sample directory ApplicationSet

Save `oci-directory-lab.yaml`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: oci-directory-lab
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - oci:
        repoURL: oci://ghcr.io/example/argo-oci-lab
        revision: "1.0.0"
        directories:
          - path: components/*
        requeueAfterSeconds: 180
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: 'oci-lab-{{.path.basenameNormalized}}'
      labels:
        app.kubernetes.io/part-of: oci-directory-lab
    spec:
      project: oci-gen-lab
      source:
        repoURL: oci://ghcr.io/example/argo-oci-lab
        targetRevision: "1.0.0"
        path: '{{.path.path}}'
      destination:
        server: https://kubernetes.default.svc
        namespace: oci-gen-lab
~~~

This sample follows the v3.6.0 OCI generator structure and uses a fixed tag for the lab. Keep the tag un-overwritten during evaluation while recording the actual digest.

Child auto-sync is not enabled. `preserveResourcesOnDeletion: true` supports the lab's choice to keep workloads per lifecycle rules, not protection against all deletion actions.

Path fields mirror the Git directory generator in Go Template mode, though they must be checked on your running release. [OCI generator release 3.6](https://argo-cd.readthedocs.io/en/release-3.6/operator-manual/applicationset/Generators-OCI/).

### 6.7. Preview and inspect output

~~~bash
argocd appset generate oci-directory-lab.yaml --argocd-context lab -o yaml
~~~

Expected:

| Application | Source path | Revision | Destination namespace |
|---|---|---|---|
| oci-lab-alpha | components/alpha | 1.0.0 | oci-gen-lab |
| oci-lab-beta | components/beta | 1.0.0 | oci-gen-lab |

Check `repoURL`, `project`, and `server` as well. Do not just count two names.

If preview fails, classify first: version/schema/RPC, auth/TLS, media type/layer, artifact path, or template. Do not switch to List and report OCI generator passed; that is a fallback, not the same measurement.

### 6.8. Controlled apply

Once preview and project/source preconditions pass:

~~~bash
kubectl --context platform-lab apply -f oci-directory-lab.yaml

kubectl --context platform-lab -n argocd get applicationset oci-directory-lab -o yaml

kubectl --context platform-lab -n argocd get applications -l app.kubernetes.io/part-of=oci-directory-lab
~~~

Inspect child specs, owner references, and finalizers. Then diff/sync the specific lab Applications if the goal includes workloads:

~~~bash
argocd app diff oci-lab-alpha --argocd-context lab

argocd app sync oci-lab-alpha --argocd-context lab

argocd app sync oci-lab-beta --argocd-context lab

kubectl --context platform-lab -n oci-gen-lab get configmaps
~~~

ApplicationSet generating children cleanly and Applications reading OCI sources cleanly are two separate pieces of evidence. Record results for each step.

## 7. Evaluating the OCI file generator

Example inventory artifact contents:

~~~text
inventory/
├── alpha.yaml
└── beta.yaml
~~~

One record:

~~~yaml
appName: alpha
workloadPath: apps/alpha
namespace: workload-alpha
~~~

The generator can be declared as:

~~~yaml
generators:
  - oci:
      repoURL: oci://ghcr.io/example/fleet-inventory
      revision: "1.0.0"
      files:
        - path: inventory/*.yaml
~~~

The template can read `appName`/`workloadPath`/`namespace` and point to a separate Git source. You do not have to force children to use OCI when the artifact is only an inventory.

Verify:

- How single-object vs. array files are supported in your release.
- Path metadata and `pathParamPrefix`.
- Numbers/booleans/nulls with Go Template.
- Missing keys and optional fields.
- Duplicate names across records.
- Out-of-scope project/destination values.
- How inventory artifact revisions and Git workload revisions are pinned.

Do not take `namespace` from an untrusted inventory and dismiss it as "just data." Publishers of the inventory directly influence the deployment set.

## 8. Digests, tags, and semver in operational decisions

### 8.1. Three ways to pick a reference have different goals

| Option | Benefit | What to check |
|---|---|---|
| Version tag enforced immutable by registry | Readable, fits controlled promotion | Actual tag immutability and retention policies |
| Digest where supported by the path | Pins exact content | Generator and child syntax/behavior per release, artifact retention |
| Semver constraints or mutable tags | Tracks matching versions automatically | Selected set, cache, rollout, rollback, and publisher controls |

Application OCI sources document support for tags or digests; for the generator and auxiliary paths like webhooks, still verify the exact path in your release. Do not assume all revision choices share identical refresh behavior.

### 8.2. Picking latest is not content approval

A semver constraint can cause the generator to pick a new artifact without any Git change to the revision string. Git then stores the selection rule rather than uniquely pinning the active digest.

If your organization requires per-bundle approval, pin approved references and update through proper review. If intentionally auto-updating, document who can publish matching versions and the rollout blast radius.

### 8.3. Rollback requires retaining old content

A plan to revert to an old tag only works if the artifact still exists, credentials still read it, and workload data permits rolling back.

Registry garbage collection, retention rules, or tag deletion can make rollback targets unavailable. Record digest provenance and check retention; never treat the registry as the sole backup of Git, data, or manifests.

## 9. Source verification limitations at v3.6.0

This is a decisive check: documentation and code for the v3.6.0 OCI generator state that the generator does not verify artifact signatures with cosign/sigstore, and does not enforce `AppProject.spec.sourceIntegrity` on OCI generator inputs.

In the referenced source code, the OCI generator's source integrity handler returns without verification checks configured. Therefore, **having a signed artifact does not mean the generator verified that signature**. [Known limitations and v3.6.0 code](https://github.com/argoproj/argo-cd/blob/v3.6.0/applicationset/generators/oci.go).

Distinguish:

~~~text
Digest:
  Identifies exact content.

Signature:
  Binds content to a signing identity/trust policy.

Registry authentication:
  Restricts who can read or push.

Verification enforcement:
  Blocks non-compliant content along the execution path.
~~~

A pipeline verifying before promotion can act as a compensating control, provided you document the exact enforcement point, push permissions, and bypass paths. It does not turn the OCI generator into an enforcement capability absent in the release.

If a mandatory requirement is that the controller block unsigned artifacts right at parameter generation, the proper conclusion for this path at the referenced milestone may be **does not meet requirement**, even if the directory lab generated Applications successfully.

For newer releases, re-check documentation and run negative tests with invalid artifacts in a lab; do not carry v3.6.0 limitations forward indefinitely or assume a gap was fixed without testing.

## 10. Polling, cache, and webhooks per release

The OCI generator has requeue mechanics configurable per release defaults. A polling interval does not guarantee all workloads update within that exact window; caches, registry behavior, rendering, and syncing all contribute.

Release 3.6 docs describe OCI generator webhooks for GHCR given matching events, repositories, and revisions. Do not assume every registry emits the same payloads or every media type triggers the same GHCR events.

Two objects must refresh when sharing an artifact:

- ApplicationSet must regenerate the Application set.
- Child Applications must refresh reading their sources.

ApplicationSet webhooks and API server webhooks for Application sources are two separate endpoints per docs. One delivery to one endpoint does not prove both layers refreshed.

The lab prefers polling against immutable tags to minimize variables. Only add webhooks after validating basics, then test exact registry, signature secret, event, and revision matching for your release.

Do not disable webhook verification just to make a delivery succeed without evaluating trust boundaries.

## 11. Application set changes when the bundle changes

Bundle `1.0.0` has `alpha` and `beta`. Bundle `1.1.0` has `alpha` and `gamma`.

If the generator moves to `1.1.0`:

~~~text
Keeps identity: oci-lab-alpha
No longer generated: oci-lab-beta
Newly declared: oci-lab-gamma
~~~

If the child template stays at `1.0.0`, `gamma` can point to a path absent in the old source. If both update while policy blocks deletion, `beta` can remain live.

Before/after review must include:

- Count and namespace/name identities.
- Source revision/path for each child.
- Destination and project.
- Effective create/update/delete policies.
- Ignored/preserved fields.
- Owner references and finalizers.
- Impact on namespaces, PVCs, and data.
- Actual digests used at each layer.

Do not simply say "bumped bundle from 1.0 to 1.1." That does not describe operational impact.

## 12. Support verification matrix

| Test case | Expected evidence |
|---|---|
| Schema includes `oci` | Field accepted and retained in the right CRD version |
| Controller/repo-server both support | Directory/file generation succeeds with no RPC or generator error |
| Valid public artifact | Preview yields exact set |
| Private artifact | Argo CD credentials pull cleanly, not just a laptop |
| Bad credentials or CA | Explicit error, not silently turned into a valid empty set |
| Unsupported layer/media type | Rejected at the right layer |
| Pattern matches nothing | Empty set clearly distinguished from registry errors |
| Missing key in file record | Template errors per contract |
| Retagged artifact in dedicated lab | Observe digest/cache/refresh; evaluate immutability policy |
| Mismatched generator/child revisions | Report flags unintended divergence |
| Add/remove component | Preview classifies created vs. removed |
| Invalid signature | Verify whether enforcement actually occurs on the path used |
| Temporary registry outage | Live children and reconciliation behavior observed per release |
| Downgrade or rollback plan | Avoid leaving `oci` manifests on unsupported runtimes without a plan |

You do not need to run failure tests on production. Use a disposable lab registry/cluster with isolated pull/push permissions.

If an environment lacks a required test setup, record `INSUFFICIENT_EVIDENCE` rather than inferring from an unrelated command's output.

## 13. Adopt, defer, or fallback

### 13.1. Use within verified scope

Appropriate when:

~~~text
All runtime/CRD components support it.
Artifacts and registry satisfy the contract.
Publishers, credentials, and permission boundaries are clear.
Lab preview and workloads pass.
Signing/verification limits fit requirements or approved compensating controls exist.
Retention, rollback, and operational owners are established.
~~~

Conclusions must cite specific release, digest, and configuration—not merely "OCI generator supported."

### 13.2. Defer adoption

Appropriate when runtime support is missing, installation versions are skewed, or a mandatory requirement such as controller-side source verification is unmet.

Do not treat this as a failed lesson. Accurately identifying limits and stopping at an evidence-backed conclusion is a complete engineering outcome.

### 13.3. Alternative options

| Need | Option to evaluate |
|---|---|
| No OCI generator yet, need Application set | Keep List/Git generators per current version support |
| Want workloads in OCI, inventory in Git | Git/List generator generating OCI-sourced children if source path is supported |
| Need pre-verified inventory bundle | Promotion/verification pipeline into a controlled Git source |
| Need full native OCI generator | Plan coordinated upgrade of the entire installation |
| Do not want dynamic external sources | Generate reviewed static inventory stored in Git |

Do not label a fallback as "OCI generator works." It solves a similar need through a different path and requires its own evidence.

## 14. Troubleshooting

| Symptom | Investigation direction |
|---|---|
| Unknown field `oci` | CRD / served version / strict validation |
| File accepted yet nothing generated | Controller binary, dropped fields, conditions |
| Unimplemented or OCI RPC error | Version/capability skew between repo-server, API, and controller |
| Laptop pulls, Argo CD errors | Runtime credentials/CA/proxy/networking |
| Unsupported media type/layers | Manifest/layer descriptors and repo-server config |
| Unintended empty set | Pattern, archive root, artifact revision, actual contents |
| Wrong name/path | Go Template path structure, prefixes, normalization |
| Child source missing path | Generator and child reading different bundles or wrong archive structure |
| Pushing new tag does not change output | Reference pinned to old tag, constraints/cache/refresh |
| Signature present yet content still used | Actual enforcement point; release generator limits |
| Component removed yet child remains | Delete policy, ignore/ownership, reconciliation |
| Deleting child wipes workload | Finalizers and unreviewed lifecycle |

Never escalate cluster permissions to fix an OCI artifact read error. Never open `sourceRepos` or disable TLS globally to mask an unverified URL/credential bug.

## 15. Evaluation conclusion template

~~~text
Environment and evaluation date:
CLI version:
API server version:
ApplicationSet controller image/digest:
repo-server image/digest:
CRD version/schema:

Capabilities:
  Helm OCI:
  Application OCI source:
  ApplicationSet OCI generator:

Artifact:
  Registry/repository:
  Tag/digest:
  Layers/media type:
  Directory/file layout:
  Credentials and CA:

Results:
  Schema dry-run:
  Directory generate:
  File generate if needed:
  Child source/manifests:
  Lab workload sync:
  Failure and lifecycle cases:
  Verification enforcement:

Conclusion:
  SUPPORTED_IN_TESTED_SCOPE / NOT_SUPPORTED / INSUFFICIENT_EVIDENCE
  Remaining limitations:
  Decision (adopt / defer / fallback):
  Owner and next steps:
~~~

Use `SUPPORTED_IN_TESTED_SCOPE` only when every criterion in the defined scope has evidence. Never mark a real environment PASS solely from reading release notes.

## 16. Self-check questions

1. Does an Application using Helm OCI prove the OCI generator is supported?
2. Which upstream milestone is referenced as adding the OCI generator?
3. Why must CRD and binaries be checked separately?
4. Does upgrading the CLI fix an older controller or repo-server?
5. What two kinds of input do the directory generator and file generator read?
6. Is a version-like tag guaranteed immutable?
7. Why must generator revision and child `targetRevision` be reviewed together?
8. Does pulling on a laptop prove Argo CD can pull?
9. At v3.6.0, does a signed artifact mean the generator verifies the signature?
10. Does a webhook to ApplicationSet automatically update all child Applications' sources?
11. How does an unmatched pattern differ from a registry error?
12. Without sufficient runtime evidence, what conclusion is more accurate than saying "supported"?
13. Before upgrading, how can Git inventory and OCI workloads be separated?
14. Why does rollback require artifact retention and workload data evaluation?

The lab meets its goal when learners deliver a conclusion grounded in version and test evidence while clearly stating artifact, permission, source verification, and lifecycle limits.

## Reference Documentation

- [Argo CD v3.6.0 Release](https://github.com/argoproj/argo-cd/releases/tag/v3.6.0)
- [OCI generator release 3.6](https://argo-cd.readthedocs.io/en/release-3.6/operator-manual/applicationset/Generators-OCI/)
- [OCI source release 3.6](https://argo-cd.readthedocs.io/en/release-3.6/user-guide/oci/)
- [OCI generator code v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/applicationset/generators/oci.go) and [ApplicationSet types v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/pkg/apis/application/v1alpha1/applicationset_types.go)
- [Feature maturity](https://argo-cd.readthedocs.io/en/stable/operator-manual/feature-maturity/) and [upgrading v3.5–v3.6](https://argo-cd.readthedocs.io/en/release-3.6/operator-manual/upgrading/3.5-3.6/)
- [ORAS push](https://oras.land/docs/commands/oras_push/), [resolve](https://oras.land/docs/commands/oras_resolve/), and [manifest fetch](https://oras.land/docs/commands/oras_manifest_fetch/)