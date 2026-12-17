# Writing Policies with Kyverno or OPA Gatekeeper

> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Chapter:** Deployment Controls  
> **Topic:** Designing, writing, testing, and operating **Policy as Code** with **Kyverno** or **OPA Gatekeeper** to reduce container/Kubernetes deployment risks; connecting image controls, SBOMs, Linux privileges, secrets, networking, volumes, and incident response.

## 1. Learning Objectives and Problem Statement

After completing this lesson, learners can:

1. Explain how Kubernetes **admission control** differs from YAML linting, image scanning, runtime detection, and NetworkPolicy.
2. Compare Kyverno and OPA Gatekeeper across policy models, installation/application, auditing capabilities, and operational requirements.
3. Write example Kyverno policies based on `ClusterPolicy` and Gatekeeper policies based on `ConstraintTemplate`/`Constraint` to **reject privileged Pods** or **mandate read-only root filesystems**.
4. Reason when a policy must target actual Pods versus inspecting **Pod templates of Deployments/StatefulSets/DaemonSets/Jobs/CronJobs** ahead of time.
5. Build tightly scoped negative tests: violating Pods must be **denied**; compliant Pods must be **allowed**; never run a live privileged workload just to test enforcement.
6. Distinguish **enforce**, **audit/background scan**, and **dry-run**; avoid mistaking a `PolicyReport`/violation for proof that the API actually blocked creation.
7. Handle admission webhook dependencies, cluster/namespace scopes, exemptions, permissions, version drift, rollouts/rollbacks, and outages.
8. Build a CI/GitOps pipeline with a policy repository, reviews, tests, staging, canaries, monitoring, and incident response.

**Scenario:** A Pod running a signed, CVE-scanned image is deployed with `privileged: true` and a runtime socket mount. The developer says CI passed; the SRE says the Kubernetes API accepted the YAML; Security says the namespace should meet baseline. All three statements can be true simultaneously while the system remains insecure: **CI image scanning does not evaluate Pod permissions**, and API acceptance does not mean the cluster enforces a ban on privileged Pods.

Kyverno or OPA Gatekeeper turns conventions like "no `privileged`/`hostPath`", "must use approved images", and "must carry owner labels" into **machine-evaluated checks at admission and/or audit**. This forms one layer of **defense in depth**, not a replacement for image signing, CNI, IAM, runtime isolation, or monitoring.

## 2. Where Does Admission Control Sit in the Deployment Flow?

```mermaid
flowchart TD
    G["Git / Helm / Kustomize"] --> CI["CI: render, static policy tests, image scan/sign"]
    CI --> API["Kubernetes API request"]
    API --> AUTH["Authentication + authorization"]
    AUTH --> MUT["Mutating admission per config"]
    MUT --> VAL["Validating admission / Kyverno / Gatekeeper / PSA"]
    VAL --> DEC{"Approved?"}
    DEC -- "No" --> ERR["API rejects: object not created/updated"]
    DEC -- "Yes" --> ETCD["API persists state"]
    ETCD --> CTRL["Controller / Scheduler / Kubelet"]
    CTRL --> RUNTIME["CRI / OCI runtime / Linux kernel"]
    RUNTIME --> AUDIT["Runtime detection, CNI/CSI/IAM monitoring"]
```

This diagram is a **conceptual model**, not a guarantee of absolute ordering across every webhook/policy engine in all Kubernetes versions. Kubernetes has admission phases, reinvocation mechanisms after mutation, and separate controllers; for any `CREATE/UPDATE` operation, verify **which exact object and operation** the webhook/policy receives.

### 2.1. What Does an Admission Policy Solve?

Example rule: "An application Pod must not contain a container with `privileged: true`."

- Developer submits a Pod or Deployment.
- API server/admission checks the resource/PodSpec against the policy.
- If the request is in scope and the engine is in **enforce** mode, the violating object is rejected at enforcement time.
- Kubelet/runtime never receives a new Pod rejected at admission.
- For resources **already existing before the policy was enabled**, admission does not turn back time to delete Pods; audit/background tools flag violations, while remediation requires a separate runbook.

### 2.2. Six Control Layers Not to Conflate

| Control | Timing | What It Checks | Does Not Guarantee |
|---|---|---|---|
| Dockerfile/image lint | Before build/release | Base image, USER, Dockerfile patterns | Pod template/`hostPath` outside the image |
| Image scan + SBOM | Post-build, pre-deploy, periodic | Known components and vulnerabilities per scanner | Runtime isolation, IAM, CNI enforcement |
| Image signature/attestation | Release/verification time | Artifact digest bound to signer/build identity | Zero CVEs or non-privileged Pods |
| **Admission policy** | Kubernetes API CREATE/UPDATE per scope | Request object contents and part of API context | Kernel enforcement, live traffic, off-API actions |
| **Audit/background scan** | Periodic/async per config | Detects existing violating resources | Automatically stopping already-running Pods |
| Runtime/network/storage monitoring | While Pod executes | Process/file/network/volume behavior | Auto-fixing source manifests/app logic |

A Pod with `runAsNonRoot: true` admitted by admission can still call cloud APIs with broad IAM or suffer SSRF. Likewise, NetworkPolicy only takes effect if enforced by the CNI; admission checking NetworkPolicy YAML alone does not prove traffic is blocked.

## 3. Kyverno and OPA Gatekeeper: Similarities and Differences

### 3.1. Two Approaches

**Kyverno** offers declarative policies close to Kubernetes YAML, supporting validate, mutate, generate, and additional capabilities depending on policy type/version. Policy families/CRDs evolve across Kyverno releases: e.g., **classic `ClusterPolicy`/`Policy`** and newer CEL-based policy APIs. Learners must verify the cluster's exact version/CRDs before applying examples.

**OPA Gatekeeper** pairs **OPA/Rego** with Kubernetes admission and auditing. In the classic model:

1. Author a `ConstraintTemplate` defining the constraint kind and Rego logic.
2. Gatekeeper registers/uses a CRD for that Constraint kind.
3. Create one or more **Constraints** specifying matchers/parameters/`enforcementAction`.
4. Gatekeeper webhooks check admission requests, while the audit controller scans existing resources per config.

Gatekeeper is not a standalone OPA server by default; it is a **purpose-built Kubernetes policy admission/audit integration for OPA/Rego** with its own lifecycle/auditing.

### 3.2. Practical Selection Matrix

| Criterion | Kyverno | OPA Gatekeeper |
|---|---|---|
| Language | Kubernetes-style YAML, expressions; multiple policy APIs across versions | Rego inside `ConstraintTemplate`; Constraint sets matches/parameters |
| Similarity to Kubernetes YAML | High for declarative policies | High in Constraints; validation logic written in Rego |
| Reuse model | Rules/Policies/`PolicyException` or equivalents per version | Reusable `ConstraintTemplate` backing multiple Constraints |
| Validate/deny | Yes | Yes |
| Mutate/generate | Supported in Kyverno per API/version | Gatekeeper focuses mainly on validation/audit; mutation/sync features vary by version and are not automatically equivalent to Kyverno |
| Existing resources | Background scans/reports per policy/rule | Audit violations per Constraint/config |
| Offline testing | Kyverno CLI, policy tests per version | OPA Rego tests, Gatekeeper `gator verify/test` per version |
| Primary skills | YAML/Kubernetes manifests, JMESPath/CEL per API | Rego, OPA input model, data sync |
| Must verify | Rule schema and `failureAction`, autogen, background support | `ConstraintTemplate` syntax, Constraint matching, Rego version, audit/`enforcementAction` |
| Operational risks | Admission/webhook dependency, exceptions, policy drift | Same, plus sync/audit/OPA data scoping |

**Do not assume "tool X is universally more secure than tool Y".** Pick based on controls required, team skills, version support, testability/observability, webhook SLAs, and GitOps fit.

### 3.3. Quick Selection Guide

- Organizations prioritizing **Kubernetes-native YAML policies**, rich built-in examples, and existing Kyverno pipelines: Kyverno reduces initial friction.
- Organizations needing **general reusable logic, aggregate conditions, data/Rego expertise**, and existing OPA investments: Gatekeeper fits well.
- Needing automatic PodSpec rewrites instead of rejections: look at **mutating admission** in Kyverno or dedicated tools, testing compatibility and field ownership carefully; mutations must never silently elevate privileges.
- Needing Kubernetes-native CEL/`ValidatingAdmissionPolicy`: evaluate as a native alternative on supported Kubernetes releases without necessarily deploying either tool in this lesson.
- Needing image signature verification: inspect `verifyImages`/signer integration per exact version and conditions; a registry allowlist regex **never replaces signature checks**.

## 4. Before Writing Policies: Threat Model and Enforcement Scope

### 4.1. A Good Policy Statement Must Be Measurable

Instead of:

> "Pods must be secure."

Write:

> "Every application container in production namespaces must declare `readOnlyRootFilesystem: true`; all `containers` and `initContainers` must not set `privileged: true`; no `hostPath` mounts are permitted outside approved exceptions."

A policy statement must specify at least:

- **Object:** which Pod / namespace / workload controller / image / resource?
- **Operation:** CREATE, UPDATE, or both? Does it cover DELETE and subresources?
- **Scope:** which namespace labels, workload labels, ServiceAccounts, clusters/node pools/trust zones?
- **Predicate:** exact PASS/FAIL condition, and how missing fields default.
- **Exceptions:** who approves, field/namespace/name bounds, expiry, and monitoring.
- **Enforcement:** Enforce/deny vs. Audit/warn? Behavior when webhook is down?
- **Evidence:** unit tests, negative admission tests, `PolicyReports`/violations, Pod runtime readbacks.
- **Owner:** rule author, webhook operator, risk reviewer, workload fixer, and rollback authority.

### 4.2. Common Risks Targeted by Policies

| Control | Goal | Checks Never to Skip |
|---|---|---|
| Ban privileged containers | Limit host kernel/device access | Regular, init, and ephemeral/debug paths |
| Drop capabilities | Reduce Linux capabilities | `allowPrivilegeEscalation`, `NET_ADMIN`/`SYS_ADMIN` exceptions |
| Read-only rootfs | Prevent image filesystem tampering | Separate RW volume exceptions, `/tmp`/`emptyDir` |
| No `hostPath`/runtime sockets | Block reading/modifying node host | Unix sockets remain dangerous even mounted RO |
| Image source/digest | Prevent mutable/untrusted images | Signature/provenance needs dedicated verification |
| Seccomp/default | Shrink syscall surface | Confirm `RuntimeDefault` actually enforced by runtime |
| ServiceAccount automount | Limit unneeded Kubernetes tokens | RBAC/cloud workload identity remain separate layers |
| Network segregation | Require labels/NetworkPolicy | Verify CNI actually enforces, not just YAML |
| Resource limits | Curb resource exhaustion | Memory/tmpfs, ephemeral-storage, node quotas |
| Secret hygiene | Restrict plaintext env vars and broad refs | Secrets API/RBAC/rotation need separate controls |

### 4.3. Start in Audit or Enforce?

Safe rollout typically follows:

1. **Inventory:** capture workload types, namespaces, versions, and violation rates.
2. **Audit:** enable bounded reporting/logging and clear false positives.
3. **Staging/Canary Enforce:** test good/bad Pods on a lab cluster, then canary namespaces.
4. **Production Enforce:** reject violations with narrow exceptions once webhook health/SLAs hold.
5. **Continuous audit:** surface pre-existing resources, controller drift, and bypass attempts.
6. **Periodic review:** update rules whenever Kubernetes/runtime/Kyverno/Gatekeeper versions change.

**Never leave critical rules in audit forever and claim "privileged is blocked".** Conversely, never turn on cluster-wide deny overnight before checking system agents/DaemonSets and recovery paths.

## 5. Safe Testing Foundation and Example File Conventions

### 5.1. Assumed Environment

YAML examples below target **dedicated lab/`kind` clusters or authorized namespaces**, **never immediate production application**:

- Operator has installed **either** Kyverno or Gatekeeper at a compatible version; installing engines/CRDs is a platform admin task—never deploy cluster-scoped policies in shared clusters on your own.
- Appropriate permissions exist to test policies in the lab cluster. In organizations, `ClusterPolicy`/`ConstraintTemplate`/`Constraint` privileges are tightly restricted.
- Kubernetes CLI and `jq` available as needed; BusyBox/Alpine test images match the cluster's registry policy.
- Because policies are cluster-scoped, even naming one `lab` can impact other namespaces if matchers are wrong. Verify match/namespace filters **before applying**.
- "Unsafe" manifests are strictly for `--dry-run=server` or offline tests; never run live privileged Pods.

### 5.2. Lab File Layout

```text
kyverno/
  require-rofs.yaml
  pod-good.yaml
  pod-bad.yaml
  optional-tests.yaml

gatekeeper/
  template-deny-privileged.yaml
  constraint-lab.yaml
  pod-good.yaml
  pod-bad.yaml

evidence/
  policy-version.txt
  test-results.txt
  admission-audit-reference.txt
```

This is an **illustrative layout for learners to create in their lab environment**, not a request to generate files inside the current repo.

### 5.3. Version-Check Rule Before Copying YAML

Always verify against docs for the **exact installed version**:

- Kubernetes server version and Pod Security Admission config.
- Kyverno policy API: `kyverno.io/v1 ClusterPolicy` vs. newer APIs; `failureAction` placement, rule schema, and CLI version.
- Gatekeeper `ConstraintTemplate` API, registered CRDs, OPA/Rego syntax (legacy vs. `rego.v1`), and Gator/OPA CLI compatibility.
- Webhook `failurePolicy`, `namespaceSelector`/`objectSelector`, timeouts, RBAC, and exemptions.
- If using CEL/`ValidatingAdmissionPolicy`, check Kubernetes version, bindings, and parameter resource support.

An example working on one minor version is **not an immutable API contract** across future releases. This lesson uses **classic policy forms** to clarify logic; platform teams must pin and re-test versions in CI.

## 6. Kyverno: `ClusterPolicy` Model and Validation

### 6.1. Objects and Terminology

- `ClusterPolicy` (typically `kyverno.io/v1` in classic policies): cluster-wide scope narrowed by `match`/`exclude`.
- `Policy`: namespaced scope; still requires understanding resource matching and rule variables.
- `rules[].match/exclude`: selects target resources.
- `validate`: pattern/deny/`foreach` plus `failureAction` per version.
- `mutate`: modifies objects during admission where supported; never replaces code review.
- `generate`: creates related resources in supported workflows; requires creation permissions.
- `background`: controls background scans/reports on matching rules; **does not terminate** already-running Pods.
- `PolicyException` or matching exclusion mechanisms: manage owned, expiring, scoped exceptions; verify API/feature flags for your Kyverno version.

### 6.2. Sample Kyverno `ClusterPolicy`: Mandate Read-Only Rootfs

This example uses classic policy syntax with `validate.foreach` to inspect **every container**. Placement of `validate.failureAction` reflects Kyverno schemas supporting it; older versions use `spec.validationFailureAction`—never mix fields without checking your CRD.

```yaml
apiVersion: kyverno.io/v1
kind: ClusterPolicy
metadata:
  name: lab-require-readonly-rootfs
spec:
  background: true
  rules:
    - name: check-regular-containers
      match:
        any:
          - resources:
              kinds:
                - Pod
              namespaces:
                - policy-lab
      validate:
        failureAction: Enforce
        message: "All regular containers must set readOnlyRootFilesystem=true."
        foreach:
          - list: "request.object.spec.containers"
            deny:
              conditions:
                any:
                  - key: "{{ element.securityContext.readOnlyRootFilesystem || `false` }}"
                    operator: Equals
                    value: false
    - name: check-init-containers
      match:
        any:
          - resources:
              kinds:
                - Pod
              namespaces:
                - policy-lab
      validate:
        failureAction: Enforce
        message: "All init containers must set readOnlyRootFilesystem=true."
        foreach:
          - list: "request.object.spec.initContainers || `[]`"
            deny:
              conditions:
                any:
                  - key: "{{ element.securityContext.readOnlyRootFilesystem || `false` }}"
                    operator: Equals
                    value: false
```

**Mechanics:**

- `match.resources.kinds: Pod` + `namespaces: [policy-lab]` scopes checks to **Pods** in the lab namespace. Being a `ClusterPolicy`, permissions to author it still carry cluster-wide risk if misconfigured.
- `foreach.list` iterates elements; `element` is the current container.
- JMESPath `` || `false` `` falls back to `false` when the field is missing/null, denying both omitted fields and explicit `false`.
- ``initContainers || `[]` `` yields an empty list when no init containers exist.
- `failureAction: Enforce` instructs the rule to reject on violation; if your Kyverno version rejects that field, **test schemas and avoid applying mismatched versions**.
- `background: true` aids auditing, yet **never deletes existing violating Pods**.

**Intentional Scope:** This lab covers **Pod CREATE/UPDATE** at admission. Do not claim coverage of `pods/ephemeralcontainers`, custom resources directly, or **controller templates** merely from `match Pod`; separately test admission/autogen and active controller admission. A CronJob can be stored by the API even though its future child Pods get blocked.

### 6.3. Why Enforcing RO Rootfs Still Requires Volume Review

```yaml
# Illustrative snippet: RO rootfs, yet scratch volume remains read-write.
securityContext:
  readOnlyRootFilesystem: true
volumeMounts:
  - name: scratch
    mountPath: /tmp
    readOnly: false
volumes:
  - name: scratch
    emptyDir:
      sizeLimit: 32Mi
```

This is a clean design for temporary app files. However, swapping `emptyDir` for `hostPath: /` or a runtime socket means RO rootfs **does not stop** host reading/tampering through the mount. An RO policy **alone is insufficient**; combine with volume-type/mount-destination rules, no privileged mode, UID/GID controls, CNI, and IAM.

### 6.4. Preparing the Policy for Production

Before scaling the rule out:

1. Decide which app containers must be RO, and which system agents/legacy apps receive timebound exceptions.
2. Test whether images actually run RO, checking write paths like `/tmp`, `/run`, caches, and logs.
3. Review namespace matching via labels/namespaces; never hardcode `policy-lab` into production.
4. Add init, sidecar, ephemeral/debug paths, and controller templates to test suites.
5. Verify both audit/background scans and admission CREATE/UPDATE denials.
6. Monitor webhook health, availability, `failurePolicy`, and triage flows when Pods are rejected.
7. Store policy manifests in GitOps, review versions, and automate CLI policy tests.

## 7. Kyverno: Rule Banning Privileged Containers

Adding another control distinct from RO rootfs: checking `securityContext.privileged`. Classic policies covering regular/init/ephemeral containers should be written intentionally; in practice, **adding ephemeral containers** hits a subresource and must be tested separately per Kubernetes/Kyverno version.

### 7.1. Sample Rule Covering Regular and Init Containers

```yaml
apiVersion: kyverno.io/v1
kind: ClusterPolicy
metadata:
  name: lab-disallow-privileged
spec:
  background: true
  rules:
    - name: deny-privileged-regular
      match:
        any:
          - resources:
              kinds: ["Pod"]
              namespaces: ["policy-lab"]
      validate:
        failureAction: Enforce
        message: "privileged=true is not allowed for regular containers."
        foreach:
          - list: "request.object.spec.containers"
            deny:
              conditions:
                any:
                  - key: "{{ element.securityContext.privileged || `false` }}"
                    operator: Equals
                    value: true
    - name: deny-privileged-init
      match:
        any:
          - resources:
              kinds: ["Pod"]
              namespaces: ["policy-lab"]
      validate:
        failureAction: Enforce
        message: "privileged=true is not allowed for init containers."
        foreach:
          - list: "request.object.spec.initContainers || `[]`"
            deny:
              conditions:
                any:
                  - key: "{{ element.securityContext.privileged || `false` }}"
                    operator: Equals
                    value: true
```

This rule **restricts one specific privilege**; it does not replace `allowPrivilegeEscalation: false`, capability drops, seccomp, Pod Security Restricted, or `hostPath` policies. Non-privileged containers can still hold dangerous capabilities via `hostPath`/sockets, `hostNetwork`, or broad IAM roles.

### 7.2. Lessons from Both Kyverno Rules

- Every rule has explicit **match scope** and `Enforce` mode. Matching `Namespace` objects will not inspect Pods inside them.
- Inspect every container element in the list; checking only `containers[0]` is a bug.
- Omitting `privileged` defaults to `false` in this rule, though organizations can enforce explicit `privileged: false` via another rule if auditing explicit declarations.
- If a Pod is modified via a debug subresource or created by a controller, prove the policy actually triggers on that **real operation/resource** rather than inferring from rule YAML.
- Never disable system-wide webhooks because one Pod was denied; fix the PodSpec or issue a narrow justified exception.

## 8. Kyverno: Registry Allowlist != Signature Verification

### 8.1. Artifact Control Levels

| Level | Check | Prevents | Does Not Prevent |
|---|---|---|---|
| Registry allowlist | `image` starts with approved registry/namespace | Pulls from unlisted registries | Malicious images uploaded to an approved registry |
| Digest pin | Reference pinned with `@sha256:...` | Mutable tag drift at release pin | Untrusted signer or CVEs |
| Signature verification | Trust signer/issuer/subject and digest | Artifacts lacking trusted signer proof | Pod/IAM/CNI misconfigs and CVEs |
| SBOM/CVE gate | Components/advisories/risk policy | Known vulnerabilities above threshold at scan time | Zero-days, runtime exploits, IAM abuse |

Kyverno supports image signature/attestation verification in matching policy APIs/versions, yet **never write a `registry.example.invalid/*` regex and claim supply-chain provenance is verified**. For actionable `verifyImages` rules, align with your exact Kyverno version, signer/trust roots, registry, and workflow—never drop in fake public keys assuming production works.

### 8.2. Architectural Rules to Follow

- CI builds, scans, and signs artifacts by digest, storing SBOMs and provenance.
- Admission validates references/digests and signers/attestations per release policy and supported engine.
- Registry IAM restricts push/delete and audits all mutations.
- Pod runtime reads `imageID` and reconciles against release digests per manifest/platform.
- Maintain runbooks for signer compromise: revoke/rotate, quarantine images, and audit running Pods.

## 9. Gatekeeper: `ConstraintTemplate` + `Constraint`

### 9.1. Role of Each Object

**`ConstraintTemplate`** defines:

- The Constraint kind registered as a CRD, e.g., `K8sDenyPrivileged`.
- Optional parameter schema (OpenAPI schema) for Constraint authors.
- Rego policy body evaluating `input.review.object` and emitting violations.

**`Constraint`** instantiates and scopes that rule:

- Declares matched resource kinds/namespaces/labels.
- Picks `enforcementAction` (`deny`/`dryrun`/`warn` per Gatekeeper version and capability).
- Passes `parameters` to the `ConstraintTemplate` to reuse one template across policy domains.

```mermaid
flowchart LR
    CT["ConstraintTemplate: kind + Rego"] --> CRD["Gatekeeper manages constraint type"]
    CRD --> C1["Constraint: policy for lab namespace Pods"]
    CRD --> C2["Constraint: policy for another namespace"]
    C1 --> G["Gatekeeper admission"]
    C2 --> G
    G --> API["API request: allow/deny"]
    C1 --> AUD["Gatekeeper audit/report"]
    C2 --> AUD
```

**Note:** CRD registration after applying a `ConstraintTemplate` happens asynchronously. Create Constraints only once the template is ready and the CRD/constraint kind exists. Never apply untested `ConstraintTemplate`s on shared clusters; CRD kinds are cluster-scoped.

### 9.2. What Data Does OPA Rego Receive?

Gatekeeper admission templates typically evaluate `input.review`, for example:

```json
{
  "review": {
    "kind": {"kind": "Pod"},
    "operation": "CREATE",
    "namespace": "policy-lab",
    "object": {
      "metadata": {"name": "example-pod"},
      "spec": {
        "containers": [
          {"name": "app", "securityContext": {"privileged": true}}
        ]
      }
    }
  }
}
```

This is a **simplified logical input**, not the raw `AdmissionReview`. Rego checks `input.review.object.spec.containers[_]`; if a field is absent, the query fails cleanly per Rego semantics (handy for optional fields). Audit inputs and admission inputs can omit different metadata; never assume caller/operation fields always exist during background audits.

### 9.3. Gatekeeper Data/Sync Boundaries

Gatekeeper can sync selected cluster resources into `data.inventory` for cross-object Rego checks. **It does not automatically see every cluster object**, especially sensitive Secrets or unsynced kinds. Policies relying on namespace labels/ConfigMaps/inventory must configure and verify sync permissions, freshness, and failure behavior rather than assuming cross-object data is always present at admission.

## 10. Gatekeeper: Writing Rego to Ban Privileged Containers

### 10.1. `ConstraintTemplate` with Explicit Rego and Schema

This sample uses **Rego v1 syntax** (`import rego.v1`) supported by modern Gatekeeper/OPA releases. **If your installed Gatekeeper supports only legacy Rego, adapt to that version's documented syntax and test independently—never ask operators to disable policies to pass.**

Save as `template-deny-privileged.yaml`:

```yaml
apiVersion: templates.gatekeeper.sh/v1
kind: ConstraintTemplate
metadata:
  name: k8sdenyprivileged
spec:
  crd:
    spec:
      names:
        kind: K8sDenyPrivileged
      validation:
        openAPIV3Schema:
          type: object
          properties: {}
  targets:
    - target: admission.k8s.gatekeeper.sh
      rego: |
        package k8sdenyprivileged

        import rego.v1

        violation contains {"msg": msg} if {
          c := input.review.object.spec.containers[_]
          c.securityContext.privileged == true
          msg := sprintf(
            "regular container %q must not be privileged",
            [c.name]
          )
        }

        violation contains {"msg": msg} if {
          c := input.review.object.spec.initContainers[_]
          c.securityContext.privileged == true
          msg := sprintf(
            "init container %q must not be privileged",
            [c.name]
          )
        }

        violation contains {"msg": msg} if {
          c := input.review.object.spec.ephemeralContainers[_]
          c.securityContext.privileged == true
          msg := sprintf(
            "ephemeral container %q must not be privileged",
            [c.name]
          )
        }
```

**Explanation:**

- `metadata.name` must be the lowercase form of the Constraint kind per CRD/Gatekeeper convention.
- `targets[].rego` holds the OPA policy; `violation` emits a message for every container with `privileged: true`.
- If `securityContext` or `privileged` is omitted, the equality `== true` does not fire. Mandating **explicit `false`** requires a separate rule.
- Checks regular/init/ephemeral containers inside the **Pod object**. However, **the `pods/ephemeralcontainers` subresource may be matched differently across Gatekeeper versions**; never assume these three loops alone cover all debug requests without testing.
- One template can emit multiple violations per Pod; format messages concisely to prevent log flooding.
- Check `ConstraintTemplate` status/errors after applying to ensure Rego compiled cleanly; CRD creation alone does not confirm enforcement.

**Caveat:** Older Gatekeeper releases use legacy Rego `violation[{"msg": msg}] { ... }`, whereas OPA/Rego v1 uses `violation contains {"msg": msg} if { ... }`. **Never mix syntaxes** without checking version support. This example targets modern versions and is not guaranteed compatible with every deployment.

### 10.2. `Constraint` Activating Policy for the Lab Namespace

Once the template registers the Constraint CRD, create `constraint-lab.yaml`:

```yaml
apiVersion: constraints.gatekeeper.sh/v1beta1
kind: K8sDenyPrivileged
metadata:
  name: lab-deny-privileged
spec:
  enforcementAction: deny
  match:
    kinds:
      - apiGroups: [""]
        kinds: ["Pod"]
    namespaces:
      - policy-lab
```

Meaning:

- `ConstraintTemplate` defines the **logic**; the `K8sDenyPrivileged` Constraint is the **active instance**.
- `enforcementAction: deny` rejects matching in-scope violations; `dryrun` logs/audits without denying. Supported actions/behaviors must be verified against your Gatekeeper version.
- `match.kinds: Pod` matches only Pod objects, not Deployments or CRD templates.
- `namespaces: [policy-lab]` scopes the Constraint; distinguish this from Gatekeeper webhook `namespaceSelector`/exemptions which can filter requests **before** Constraints execute.
- `ConstraintTemplate` remains cluster-scoped; test only in a **dedicated lab cluster** or approved platform workflow, never granting template-creation rights broadly to developers.

### 10.3. Parameterized `ConstraintTemplate`s for Reuse

When teams need varying values, define `spec.crd.spec.validation.openAPIV3Schema` with typed properties/required fields, reference `input.parameters` in Rego, and supply values via `spec.parameters` in each Constraint.

**Architectural illustration** (not a complete deployable template/constraint):

```yaml
# Schema fragment inside ConstraintTemplate:
validation:
  openAPIV3Schema:
    type: object
    properties:
      approvedRegistries:
        type: array
        items:
          type: string

# Constraint fragment:
parameters:
  approvedRegistries:
    - "registry.example.invalid/team/"
```

For registry allowlists, strictly parse host/repository boundaries and case/formatting to avoid loose prefix matches accepting `registry.example.invalid.evil`. Remember an allowlist still does not replace signature/provenance checks. Validate parameter types in the CRD schema so Rego does not fail ambiguously.

## 11. Gatekeeper: Policy Banning `hostPath` and Host Privileges

**Goal:** address risks missed by "non-root Pod" or "RO rootfs" rules. Mounting `hostPath` exposes node files; mounting a runtime socket read-only still allows mutating API calls.

### 11.1. Rego Rule for Pod `hostPath`

In a separate `ConstraintTemplate` for kind `K8sDenyHostPath`, Rego v1 logic looks like:

```rego
package k8sdenyhostpath

import rego.v1

violation contains {"msg": msg} if {
  v := input.review.object.spec.volumes[_]
  v.hostPath
  msg := sprintf(
    "hostPath volume %q with path %q is forbidden",
    [v.name, v.hostPath.path]
  )
}
```

This is only a **Rego snippet**, not a complete `ConstraintTemplate` YAML. Production use requires full metadata/template, Constraint kind/match, version testing, and exception governance. This rule bans **all** `hostPath` on matched Pods; permitting a single path for a log collector requires a tightly scoped exception specifying **exact path, workload identity, node scope, RO mode, approval, and expiry**.

**Never write allow rules matching prefixes like `/var/log`.** Unnormalized paths, symlinks, bind projections, and expanded subpaths defeat naive prefix checks. Where `hostPath` is unavoidable, enforce exact paths and verify actual mounts on the host/infrastructure.

### 11.2. Controls Outside Admission

A policy banning `hostPath` in new Pods does not:

- Remove mounts from already-running Pods.
- Protect host sockets if an attacker already holds direct node/CRI access.
- Stop someone authorized to edit/exempt webhooks or Gatekeeper Constraints.
- Encrypt or back up data on nodes.
- Prevent an authorized sidecar in the same Pod from reading/writing another RW volume.

Supplement with **node hardening, runtime socket permissions, Pod Security Admission, RBAC, auditing, and incident response**.

## 12. Which Kubernetes Resources Are Checked: Pods or Controller Templates?

### 12.1. PodSpec Path Comparison Table

| Resource | PodSpec Location | When Does Admission See It? |
|---|---|---|
| `Pod` | `spec` | When Pod is created/updated per operation |
| `Deployment` | `spec.template.spec` | When Deployment is created/updated, before child Pods |
| `StatefulSet` | `spec.template.spec` | When controller/template is updated |
| `DaemonSet` | `spec.template.spec` | DaemonSet/template across nodes |
| `Job` | `spec.template.spec` | When Job is created/updated |
| `CronJob` | `spec.jobTemplate.spec.template.spec` | When CronJob is created/updated, before scheduled Jobs |
| `Pod/ephemeralcontainers` | Subresource on existing Pod | When debug container is added |

A Constraint matching only `Pod` will **deny Pods spawned by the Deployment controller**, while the Deployment object itself was already accepted. Consequences:

- Deployment/ReplicaSet exists while child Pods repeatedly log `FailedCreate`/`Forbidden` Events.
- CronJob is stored cleanly, then fails silently hours/days later when scheduled.
- GitOps/controllers retry continuously, generating log/alert noise until upstream templates are fixed.

To **fail fast** before child Pods are spawned, inspect controller Pod templates in CI and/or admission. Classic Kyverno provides **auto-gen** for qualifying Pod validation rules when enabled/supported; never assume every rule auto-gens—especially `foreach`, subresources, or custom CRDs. Gatekeeper needs Constraints matching controllers/nested paths or separate CI template checks.

### 12.2. Especially Critical for CronJobs

Example CronJob:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: report-daily
  namespace: policy-lab
spec:
  schedule: "5 3 * * *"
  jobTemplate:
    spec:
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: report
              image: registry.example.invalid/reports@sha256:<approved-digest>
```

A `Pod`-only policy does not guarantee the CronJob object is rejected on CREATE. Test CronJob admission explicitly or **render/extract the Pod template** in CI prior to approval.

### 12.3. Admission Policy Cannot Override RBAC, Yet Can Be Bypassed via RBAC

The API server runs authorization before admission: users still need `create/update` permissions. However, **bypass** paths arise from:

- RBAC permitting edits to `ValidatingWebhookConfiguration` / `MutatingWebhookConfiguration`.
- Rights to alter `ClusterPolicy`, `ConstraintTemplate`, Constraints, exemptions, or namespace labels used by webhook exclusions.
- `cluster-admin` or host-root privileges able to alter enforcement.
- Overly broad configured namespace/system exemptions.
- Out-of-band paths bypassing the Kubernetes API, such as direct `containerd`/CRI socket access.

Restrict who can alter policies/webhooks, audit every change, and harden nodes/runtime. **Denying Pod API requests never replaces host access controls.**

## 13. Background Scans, Audits, PolicyReports, and Violations

### 13.1. Timing Differences

| Scenario | Admission Enforce | Audit / Background |
|---|---|---|
| New Pod CREATE violates in scope | **Denies** if engine/webhook healthy and policy enforces | May also record violation |
| Old Pod created prior to policy | Not auto-deleted or retroactively stopped | Flagged as violating if policy/audit supports it |
| PodSpec modified via UPDATE | Denies if operation/resource matches | Checked per audit configuration |
| Violating CronJob template | Denies CronJob only if controller template matched; child Pods denied later | May audit CronJob depending on rules |
| Engine down / `failurePolicy: Ignore` | Denial not guaranteed | May also miss signals |
| Exempted resource | Skipped or exempted per policy/webhook | May be absent from reports |

### 13.2. Kyverno: Reports and Observations

PolicyReport API/resource names depend on the Kyverno version and installed report CRDs/controllers. Where supported, inspect read-only:

```bash
# Read-only; if resource types do not exist, verify installed CRDs/version.
kubectl get clusterpolicy
kubectl get policyreport -A
kubectl get clusterpolicyreport
```

A `fail` report indicates the scanned object fails the rule in scan context; it does not prove recent API requests were blocked. A `pass` report also does not prove runtime enforcement of read-only mounts or NetworkPolicy. Inspect policy `status.conditions`, events, and admission logs.

### 13.3. Gatekeeper: Audit Status

Inspecting a Constraint:

```bash
kubectl get k8sdenyprivileged
kubectl describe k8sdenyprivileged lab-deny-privileged
```

Gatekeeper populates `status.violations` and counts per version/audit setup. Audit results can lag behind live state and cover only synced/audited resources—they do not replace webhook CREATE/UPDATE denial proof. Where audit caches/sync are constrained, zero reported violations **never guarantees zero actual violations**.

### 13.4. Evidence of a Rejected Request

A **PASS** negative test requires:

1. Exact non-compliant `Pod` manifest.
2. API request type/operation and namespace.
3. Enforcing Policy/Constraint with properly matching selectors.
4. API error naming the relevant engine/policy/rule and reason.
5. If PSA Restricted would also deny, clearly separate **PSA denial** from Kyverno/Gatekeeper denial.
6. Authorized admission/audit logs with timestamps and review IDs.
7. Zero violating Pods persisted after the negative test.

When multiple engines run simultaneously, the API can halt on an earlier denial before another engine runs; **never assume "policy X blocked it" solely because the request failed**.

## 14. Exceptions: Least-Privileged and Expiring

### 14.1. Fields Every Exception Needs

Every exception should record:

- Exact policy/rule/Constraint name being exempted.
- Workload identity: namespace, ServiceAccount, resource name/kind, and relevant labels.
- Specific field/path/action exempted—never exempt an entire namespace when one Pod needs it.
- Business justification, risk owner, reviewer, approval date, and expiration date.
- Compensating controls (node isolation, seccomp/capabilities, egress restrictions, monitoring).
- Runtime verification evidence and removal plan.
- Automated detection of expired exceptions and unauthorized scope expansion.

### 14.2. Exception Record Sample (Not a Kubernetes API Object)

```yaml
# GOVERNANCE RECORD — cannot be kubectl applied to a policy engine.
exception:
  id: EXC-OBSERVABILITY-012
  engine: gatekeeper
  policy: lab-deny-privileged
  resource:
    kind: Pod
    namespace: system-observability
    serviceAccount: agent-reader
    nameSelector: node-telemetry
  need: "Temporary node-level collector compatibility"
  allowedBehavior: "read selected host log files only"
  prohibitedBehavior: "container runtime socket access"
  riskOwner: security-reviewer
  requestedBy: platform-telemetry
  approvedAt: "2026-12-14"
  expiresAt: "2027-01-14"
  evidenceRequired:
    - explicit-permission-review
    - node-level-runtime-validation
    - exception-expiry-check
```

This is a record schema, not an active exemption inside Kyverno/Gatekeeper. Formal exceptions must use the **supported mechanism of your deployed engine** and verify match/namespace/API semantics. Never edit a webhook's `namespaceSelector` to strip an entire production namespace from all policies just for one collector.

### 14.3. Why "Audit-Only Exceptions" Are Dangerous

Some teams resolve false positives by switching an entire policy from Enforce to Audit. That lets every other Pod slip in with the same hazard. Better approach:

1. Verify the finding is real, separating valid policy enforcement from a rule bug.
2. Fix the rule if a general logic false positive occurred.
3. If a legitimate workload needs privileges, grant an exception bound to its **exact identity/path** with an expiry.
4. Add compensating controls and alert logs.
5. Run a negative test on another workload to prove the rule **still denies**.

## 15. Admission Webhooks: Availability and Fail-Open vs. Fail-Closed

### 15.1. `failurePolicy` and Blast Radius

Admission webhooks specify `failurePolicy` (`Fail` or `Ignore`) and `timeoutSeconds`, often managed by charts/engines/controllers. **Never hand-edit webhooks managed by a vendor/Helm** without understanding lifecycle, as controllers can overwrite edits and cause drift.

| Setting / Scenario | Benefit | Risk |
|---|---|---|
| `failurePolicy: Fail` | If webhook errors out, in-scope API requests are blocked rather than bypassed | Webhook downtime disrupts workload creation/updates |
| `failurePolicy: Ignore` | Reduces disruption during webhook outages | Admission may skip unverified policies |
| Timeout too long | Gives engine more processing time | Raises latency and blocks API requests longer |
| Timeout too short | Faster responses | False timeouts/dropped requests |
| Broad `namespaceSelector` | Easy broad coverage | Accidentally matches system-critical workloads and causes lockouts |
| Broad exclusions | Easy lockout avoidance | Opens bypass paths in sensitive namespaces |

**Choose fail-open or fail-closed based on risk appetite and policy criticality.** For critical rules like runtime sockets, failing open creates high exposure; for system recovery, failing closed can lock out rescue workflows. Design **governed break-glass with RBAC and auditing** rather than disabling webhooks haphazardly.

### 15.2. Health and SLOs for Policy Engines

- Replicas/HA, `PodDisruptionBudget` aligned with platform and chart deployment.
- TLS certificates, CA bundles, webhook service endpoints, DNS/network policies.
- Controller/service resource requests/limits, admission latency, webhook timeouts/errors.
- Engine status, cache/sync/audit lag, policy loading errors, and CRD health.
- Upgrade compatibility across Kubernetes API versions, OPA/Rego syntax, and Kyverno policy CRDs.
- Restricted permissions to alter policies/webhooks and GitOps drift alerts.
- Outage recovery tests **on lab clusters**—never induce admission outages in production.

### 15.3. Where to Look When Pods Fail to Create

1. `kubectl describe deployment/replicaset/job` and Kubernetes Events.
2. `Forbidden`/`Denied` message identifying webhook vs. PSA.
3. Policy/Constraint match scope, image refs, and failing fields.
4. Controller admission vs. Pod admission: controller succeeded while child Pods failed?
5. Engine logs/metrics and sanitized admission audits.
6. Exception scope/expiry and recently deployed rules.
7. If webhook is unresponsive: follow health/config and break-glass runbooks rather than deleting policies indiscriminately.

## 16. Pitfalls to Avoid: Right Policy, Wrong Target

### 16.1. Target Too Broad

An unscoped `ClusterPolicy` or Gatekeeper Constraint lacking namespace/kind limits can block:

- Core system Pods/DaemonSets requiring host networking/volumes.
- Legacy observability agents.
- Node bootstrap/upgrade recovery workloads.
- DNS/CNI/CSI components if image policies omit registry mirrors.
- Maintenance jobs using distinct user/rootfs requirements.

Before cluster-wide enforcement, group workloads by trust zone and build **narrow exceptions** for essential system agents; never drop protection for an entire system namespace just because one DaemonSet needs privileges.

### 16.2. Target Too Narrow

A rule inspecting `Pod.spec.containers[0].securityContext.privileged` misses:

- High-privilege init containers.
- Sidecars in `containers[1:]`.
- Restartable native sidecars in `initContainers`.
- Ephemeral debug containers/subresources.
- CronJob/DaemonSet templates accepted by the API whose child Pods fail later.
- Custom operator CRDs spawning Pods unknown to the reviewer.

Therefore, **enumerate all container arrays and all controllers**, and test scope explicitly. Passing a test on a single simple Deployment is insufficient for clusters running multiple operators.

### 16.3. Right Target, Buggy Logic

- JMESPath/JSONPath defaulting turning `false` into `unset`.
- Rego overlooking optional fields, producing false negatives.
- Loose registry prefix checks.
- Matching user-editable annotations/labels.
- Reading `input.parameters` without requiring fields in the CRD schema.
- Depending on synced namespace data when caches are empty/stale.
- Enabling background reports only and claiming "enforced".

**Prevention:** test tables with negative cases, validate schemas, test policies against rendered Pod templates, and observe live admission requests plus post-deploy runtime state.

## 17. Lab A — Offline Kyverno Testing with Two Pod Manifests

**Goal:** verify `lab-require-readonly-rootfs` catches Pods lacking RO rootfs and accepts compliant Pods **without creating any Kubernetes Pods**.

**Prerequisites:** lab machine with Kyverno CLI compatible with the chosen policy API; **not** `kubectl kyverno` or a live server controller. This tests policy/manifest logic locally. Never use production tokens or pull unknown images.

### 17.1. Compliant Pod

Save as `pod-good.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: good-rofs
  namespace: policy-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "echo LAB_OK"]
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 8Mi
        limits:
          cpu: 50m
          memory: 32Mi
```

Image/namespace are lab fixtures. Production requires scanned/signed/digest-pinned images per policy. A manifest marked "good" for the **RO rootfs rule** does not automatically pass unrelated policies such as registry allowlists or Secret/IAM rules.

### 17.2. Violating Two-Container Pod

Save as `pod-bad.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: bad-rofs
  namespace: policy-lab
spec:
  restartPolicy: Never
  containers:
    - name: api
      image: busybox:1.36
      command: ["/bin/sh", "-c", "echo API"]
      securityContext:
        readOnlyRootFilesystem: true
    - name: helper
      image: busybox:1.36
      command: ["/bin/sh", "-c", "echo HELPER"]
      securityContext:
        readOnlyRootFilesystem: false
```

The `foreach` policy must catch **the second container** `helper`; checking only `containers[0]` yields a false negative. Use this Pod solely for offline tests or server-side dry-runs; never deploy live.

### 17.3. Controlled Kyverno CLI Test

Assuming `require-rofs.yaml` is saved from Section 6:

```bash
kyverno version

# Processes manifests locally only; creates no Kubernetes resources.
kyverno apply require-rofs.yaml --resource pod-good.yaml
kyverno apply require-rofs.yaml --resource pod-bad.yaml
```

**Expected:**

| Resource | Rule | Logical Result |
|---|---|---|
| `good-rofs` | `check-regular-containers` | PASS |
| `bad-rofs` | `check-regular-containers` | FAIL due to `helper` RO=false |
| Pod with init container missing RO | `check-init-containers` | FAIL |
| Pod without init containers | `check-init-containers` | No violation reported |
| Pod in another namespace outside `policy-lab` | Both rules | Not matched |

CLI exit codes/outputs and PolicyReport formats vary by version; CI should use a **structured test harness asserting exact outcomes** (e.g., versioned Kyverno CLI test manifests) rather than grepping for "PASS" anywhere in stdout.

### 17.4. Additional Negative Cases to Build

1. Container omitting `securityContext` entirely.
2. Container with `readOnlyRootFilesystem: false`.
3. Init container RO=false while regular container RO=true.
4. Second sidecar container missing RO.
5. Pod lacking `initContainers` list.
6. Pod in an unmatched namespace.
7. Pod labels edited / excluded by namespace policy.
8. Pod receiving an ephemeral debug container (must test subresource/version separately).

**PASS Criterion:** tests verify both **blocked** and **allowed** cases; never assume all FAILs are safe if the policy also blocks legitimate workloads.

## 18. Lab B — Kyverno Admission in a Lab Cluster (Server-Side Dry-Run)

**Goal:** prove the policy is not only syntactically valid, but **actively enforced by admission** on new Pods without running dangerous workloads.

**Mandatory Safety:** run strictly on a **dedicated kind/lab cluster** where Kyverno is installed and you are authorized to manage policies; never create/edit `ClusterPolicy` on shared production clusters. If unavailable, stop after offline Lab A.

### 18.1. Create a Dedicated Namespace

```bash
kubectl create namespace policy-lab
kubectl get namespace policy-lab --show-labels

# Verify Kyverno CRD/controller exists.
kubectl get crd clusterpolicies.kyverno.io
kubectl get clusterpolicy
```

If `policy-lab` already exists, **do not reuse someone else's namespace**; pick a unique lab name and update all matchers/manifests accordingly. Avoid testing on system namespaces, especially with cluster-scoped policies.

### 18.2. Verify Schema and Scope Before Applying Policy

```bash
# Substitute the RO policy file from Section 6 and your lab path.
kubectl apply --dry-run=server -f require-rofs.yaml
```

Initial check: rules match **only `policy-lab`**, with no unintended exclusions/mutations. Engines/controllers may manage webhooks/CRDs automatically; verify the API accepts the policy and Kyverno controller reports no errors.

When authorized on the lab cluster:

```bash
kubectl apply -f require-rofs.yaml
kubectl get clusterpolicy lab-require-readonly-rootfs -o yaml
```

Inspect `status.conditions` or readiness per your Kyverno version; an existing policy object does not mean webhooks have finished loading, so check permitted controller metrics/logs too.

### 18.3. Server-Side Negative/Positive Tests

```bash
# bad-rofs must be denied when Kyverno enforces and matches properly.
kubectl apply --dry-run=server -f pod-bad.yaml

# good-rofs passes the RO rule unless another policy blocks it.
kubectl apply --dry-run=server -f pod-good.yaml

# Confirm zero Pods were persisted by dry-runs.
kubectl -n policy-lab get pods
```

**Expected:** `bad` is denied citing Kyverno `check-regular-containers`. `good` clears the RO rule, though another admission check (image signer/registry/quota) might block it—distinguish causes carefully.

If `bad` passes, do not deploy live Pods to "test further": check Kyverno policy readiness, webhook/namespace/operation matching, `failureAction`, Kyverno CLI/schema version, admission failures, and namespace exemptions.

### 18.4. Clean Up Owned Lab Resources

```bash
# Delete only the policy you created in your lab cluster:
kubectl delete clusterpolicy lab-require-readonly-rootfs \
  --ignore-not-found

# Delete the namespace only if you created it and it holds no one else's resources:
# kubectl delete namespace policy-lab
```

Never run `kubectl delete clusterpolicy --all` or delete Kyverno CRDs/controllers. If the namespace holds other users' workloads, stop cleanup and contact the owner.

## 19. Lab C — Offline Unit-Testing Gatekeeper Rego with OPA

**Goal:** validate pure policy logic **offline** before deploying a cluster-scoped Constraint. Does not touch the Kubernetes API.

**Prerequisites:** OPA CLI supporting Rego v1 syntax. Extract the Rego code from `template-deny-privileged.yaml` (Section 10) into `deny_privileged.rego` in your lab directory (starting at `package k8sdenyprivileged`, **excluding YAML indentation**).

### 19.1. Unit Test File `deny_privileged_test.rego`

```rego
package k8sdenyprivileged_test

import rego.v1
import data.k8sdenyprivileged

test_good_regular_container if {
  review_input := {
    "review": {
      "object": {
        "spec": {
          "containers": [
            {"name": "app", "securityContext": {"privileged": false}}
          ]
        }
      }
    }
  }
  not k8sdenyprivileged.violation[_] with input as review_input
}

test_bad_regular_container if {
  review_input := {
    "review": {
      "object": {
        "spec": {
          "containers": [
            {"name": "app", "securityContext": {"privileged": true}}
          ]
        }
      }
    }
  }
  results := k8sdenyprivileged.violation with input as review_input
  count(results) == 1
}

test_bad_init_container if {
  review_input := {
    "review": {
      "object": {
        "spec": {
          "containers": [
            {"name": "app", "securityContext": {"privileged": false}}
          ],
          "initContainers": [
            {"name": "init", "securityContext": {"privileged": true}}
          ]
        }
      }
    }
  }
  results := k8sdenyprivileged.violation with input as review_input
  count(results) == 1
}
```

### 19.2. Run Offline Unit Tests

```bash
opa version
opa test deny_privileged.rego deny_privileged_test.rego -v
```

**Expected:** all three tests PASS. If Rego v1 syntax fails, pin/upgrade the CLI on the **lab machine** per tool matrix; never alter production Gatekeeper just for unit tests. Passing OPA tests prove **logic on mock inputs**, not Gatekeeper admission matching, Rego bundle loading, audit sync, or webhook availability.

### 19.3. Additional Tests to Author

- Init container **lacking** `securityContext`.
- Second regular container `privileged`.
- Ephemeral container `privileged` (testing logic on input, not API subresource routing).
- PodSpec omitting init/ephemeral containers.
- String `"true"` instead of boolean `true` (Kubernetes schema usually rejects beforehand).
- Non-Pod resource mistakenly matched by Constraint (test at Gatekeeper matching layer).
- Gatekeeper audit input lacking `operation` and extra metadata.
- Parameterized policy with missing or mistyped `parameters`.

## 20. Lab D — Gatekeeper Constraint in a Lab Cluster

**Goal:** trace **`ConstraintTemplate` → CRD → `Constraint` → admission**. Server-side dry-run only for privileged Pods; run no dangerous Pods.

**Safety:** run strictly on an isolated lab cluster with Gatekeeper supporting Rego v1; never apply `ConstraintTemplate`s on shared clusters. Scope the Constraint strictly to `policy-lab`; if a namespace/constraint already exists, pick unique names instead of deleting others' objects.

### 20.1. Install Policy into Lab Cluster Under Control

```bash
kubectl create namespace policy-lab

kubectl apply --dry-run=server -f template-deny-privileged.yaml
kubectl apply -f template-deny-privileged.yaml

kubectl get constrainttemplates k8sdenyprivileged -o yaml
kubectl get crd k8sdenyprivileged.constraints.gatekeeper.sh
```

If the CRD is not immediately present, inspect `ConstraintTemplate` status and Gatekeeper controller logs; CRD registration is asynchronous. Avoid long `sleep/loop` hacks in production; in labs use controlled wait timeouts.

Once the template/CRD are ready:

```bash
kubectl apply --dry-run=server -f constraint-lab.yaml
kubectl apply -f constraint-lab.yaml

kubectl get k8sdenyprivileged lab-deny-privileged -o yaml
```

Across Gatekeeper releases, Constraints typically use `constraints.gatekeeper.sh/v1beta1`; confirm the served CRD API version before applying.

### 20.2. Test Violating Pod (Dry-Run Only)

Save as `pod-privileged-bad.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: privileged-bad
  namespace: policy-lab
spec:
  containers:
    - name: api
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      securityContext:
        privileged: true
```

Save as `pod-privileged-good.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: privileged-good
  namespace: policy-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: busybox:1.36
      command: ["/bin/sh", "-c", "echo OK"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 8Mi
        limits:
          cpu: 50m
          memory: 32Mi
```

Test:

```bash
kubectl apply --dry-run=server -f pod-privileged-bad.yaml
kubectl apply --dry-run=server -f pod-privileged-good.yaml

kubectl -n policy-lab get pods
kubectl get k8sdenyprivileged lab-deny-privileged -o yaml
```

**Expected:** `bad` is denied if Gatekeeper loaded the rule, Constraint matched, and `enforcementAction: deny` took effect; `good` passes that rule. However, **PSA Baseline/Restricted also bans privileged**. If the API reports a PSA denial, that **does not prove Gatekeeper enforced it**. Check the exact denial source, Gatekeeper Constraint status/logs/audit, and Section 19 offline unit tests; never loosen production PSA just to isolate attribution in a lab.

### 20.3. Clean Up Exact Lab Resources

```bash
# Delete only Gatekeeper objects you created in the LAB cluster:
kubectl delete k8sdenyprivileged lab-deny-privileged \
  --ignore-not-found
kubectl delete constrainttemplate k8sdenyprivileged \
  --ignore-not-found

# Delete the namespace only if created separately and holding no one else's resources:
# kubectl delete namespace policy-lab
```

Never reflexively run `kubectl delete constrainttemplates --all` or `kubectl delete crd ...`; Gatekeeper manages CRD lifecycles and other Constraints may share them.

## 21. Lab E — Checking Policies on Pod Templates and Controllers

**Goal:** verify the case where **the controller is accepted by the API yet child Pods are denied**, avoiding false confidence from "Deployment applied cleanly".

### 21.1. Read-Only Audit of Existing Pod Templates

```bash
kubectl get deploy,statefulset,daemonset,job,cronjob,pod -A -o json |
jq -r '
  .items[] as $o
  | (if $o.kind == "CronJob" then
       $o.spec.jobTemplate.spec.template.spec
     elif $o.kind == "Pod" then
       $o.spec
     else
       $o.spec.template.spec
     end) as $s
  | (
      ($s.containers // [])
      + ($s.initContainers // [])
      + ($s.ephemeralContainers // [])
    )[] as $c
  | [
      ($o.metadata.namespace // "default"),
      $o.kind,
      $o.metadata.name,
      $c.name,
      ($c.securityContext.privileged // false | tostring),
      (if ($c.securityContext // {}) | has("readOnlyRootFilesystem")
       then ($c.securityContext.readOnlyRootFilesystem | tostring)
       else "unset" end)
    ] | @tsv
'
```

Read-only command. `privileged // false` folds missing and false together for quick inventory; to separate explicit false from unset, use `has("privileged")` like the RO column. Controllers do not reflect post-mutating-admission PodSpecs, so inspect **live Pods** separately.

### 21.2. Controller Dry-Run on a Lab Cluster

```bash
# Use only a deployment-lab.yaml file created in the lab.
kubectl apply --dry-run=server -f deployment-lab.yaml
```

A PASS may verify only the **Deployment object**, not future Pods clearing admission. To test Pod policies, extract rendered PodSpecs into standalone Pods in CI/lab for server dry-runs, or watch real controllers **in a lab cluster** creating Pods and inspect Events/ReplicaSet failures.

### 21.3. Signals Requiring Action

- Deployment created, `replicas available=0`, Events show Pod denied at admission.
- CronJob stored cleanly, yet scheduled Jobs/Pods fail to create.
- Kyverno rule auto-gens for controller A yet misses custom operator B.
- Gatekeeper Constraint matches `Pod` yet misses `Deployment`.
- Ephemeral debug containers fail to follow expected policy.
- A sidecar injected by a mutating webhook post-render lacks `securityContext`.
- Admission exclusions allow namespaces or ServiceAccounts to slip out of scope.

**PASS:** test suite covers **Pod, init/sidecar, CronJob, at least one controller, and debug-subresource policy** where supported; verify denials at the right layer rather than checking only `kubectl apply` exit codes.

## 22. CI/CD Policy-as-Code: From Pull Request to Runtime

### 22.1. Recommended Pipeline

```mermaid
flowchart TD
    PR["Pull request: image, Helm/Kustomize, policies"] --> R["Render with production-like values"]
    R --> S["Schema validation + YAML/static checks"]
    S --> I["Image scan + SBOM + signature/provenance"]
    I --> P["Offline Kyverno/Gator/OPA policy tests"]
    P --> T["Admission negative/positive tests on lab cluster"]
    T --> G["Policy reviewer + risk owner approval"]
    G --> D["GitOps deploy canary policies/workload"]
    D --> V["Readback Pod, imageID, CNI/CSI, runtime flags"]
    V --> O["Monitoring, audit, exceptions/expiry"]
```

**CI cannot infer full runtime risk on its own:** it lacks cluster namespace context, IAM, node pools, CNI/CSI, registry trust, and signer identities. Much logic tests offline, yet NetworkPolicy enforcement, runtime socket permissions, and fail-closed webhook behavior demand real Kubernetes test environments.

### 22.2. Reference Commands for CI/Lab Machines

```bash
# Illustrative commands; versions and policy files must be installed and pinned in CI.
kyverno version
opa version

# Kyverno offline review:
kyverno apply require-rofs.yaml --resource pod-good.yaml
kyverno apply require-rofs.yaml --resource pod-bad.yaml

# Rego unit tests:
opa test deny_privileged.rego deny_privileged_test.rego -v

# For Gatekeeper, gator verify/test suites can be used per version:
# gator verify ./gatekeeper-tests

# YAML schema/admission review when authorized to reach a lab cluster:
kubectl apply --dry-run=server -f pod-good.yaml
```

**Important:** never run these commands assuming "exit code 0 means pass". Negative tests **must observe the expected violation**, and CLI exit codes/formats differ across versions. Use formal test harnesses (Kyverno CLI test, OPA test, Gator suites) or pinned output parsers that fail CI whenever an expected denial **does not occur**.

### 22.3. CI Artifact Matrix

| Stage | Output / Evidence | Owner |
|---|---|---|
| Render | Environment-accurate rendered manifest + Git SHA | App/Release |
| Schema | Valid against target cluster Kubernetes API | Platform/Release |
| Scan/SBOM | Image digest, CVE list, risk approval | App/Security |
| Signing | Artifact signer/issuer/provenance evidence | Release/Security |
| Policy unit tests | Version-pinned positive/negative cases | Policy owner |
| Admission integration | Server dry-run or test cluster, policy ID/violations | Platform/Security |
| Canary | Pod `imageID`, admission/runtime checks, SLOs, error budget | SRE |
| Audit | PolicyReports/Gatekeeper violations/exception expiries | Security/Platform |
| Incident readiness | Webhook outage, rollback, break-glass runbooks | Platform/IR |

### 22.4. Protecting the Policy Repository Itself

Because altering policy rules opens privileges, policy-as-code is a **sensitive asset**:

- Mandatory Platform and Security review for critical changes.
- Protected branches, signed commits/tags per organizational process.
- Least-privileged GitOps controller service accounts.
- Separate exception requesters from approvers.
- Audit changes to webhook configs, policy CRDs, namespace labels, `ConstraintTemplate`s/Constraints.
- Tie policy releases to engine/Kubernetes versions with rollback diffs.
- Keep signing private keys and cloud admin credentials out of CI policy tests.

## 23. Test Matrix to Avoid Policies That "Exist Yet Do Not Block"

| Test Case | Engine/Control | Expected Result | Required Evidence |
|---|---|---|---|
| Pod RO=true, non-privileged, in scope | Kyverno RO | ALLOW | Zero rule violations |
| Second container RO=false | Kyverno `foreach` | DENY | Names exact violating container |
| Init container lacking RO | Kyverno init rule | DENY | Init not skipped |
| Pod without init containers | Kyverno init rule | No init violation | Optional field handled |
| Pod `privileged=true` | Gatekeeper | DENY | Constraint match and denial source |
| Sidecar or init `privileged=true` | Gatekeeper | DENY | Rego iterates all elements |
| Pod mounting host runtime socket | HostPath/PSA policy | DENY if rule in scope | ReadOnly socket not treated as safe |
| Pod in unmatched namespace | Engine | Unaffected by lab rule | No accidental blocking of prod/system |
| Unsigned image from allowed registry | Separate signature policy | DENY if provenance mandatory | Allowlist not confused with signing |
| CronJob containing bad template | CI/controller policy | BLOCK pre-release | Pod-only rule denies too late |
| Over-privileged ephemeral debug container | RBAC/subresource admission | DENY per matching policy | Tests real API path, not inferred from Pod CREATE |
| Exception matching one workload | Exception policy | ALLOW approved workload | Checks expiry/identity |
| Another Pod abusing the exception | Exception policy | DENY | Exception not broad per namespace |
| Webhook unavailable and failing open | Platform SLO | Gap detected, handled per runbook | Never labeled security PASS |
| Audit mode violation | Audit | Logged, **does not deny** | Mode distinguished from Enforce |

**False positive:** policy accidentally blocks a valid system DaemonSet lacking recognition of approved special privileges. Refine scope/exceptions instead of deleting the policy.

**False negative:** rule inspects only `containers[0]` or matches only `Pod` while CI skips CronJob templates. The API accepts the controller, then child Pods get denied; test **both controller templates and Pod creations**.

**False attribution:** a privileged Pod is rejected by Kubernetes PSA Restricted while the tester claims Gatekeeper denied it. Verify attribution via API errors, Policy/Constraint statuses, Gatekeeper/Kyverno logs, and admission audits—never lower production PSA just to isolate attribution in a lab.

## 24. Controlled Policy Rollout Workflow

### 24.1. From Audit to Enforcement

1. **Inventory:** Kubernetes/API/engine versions, policy CRDs, namespace labels, webhooks, and all workload types.
2. **Design rules:** state threat model, scope, operations, missing-field semantics, owners, and exceptions.
3. **Offline tests:** test good/bad manifests, multiple containers, and optional fields.
4. **Audit/staging:** scan existing resources, resolve false positives, and log technical debt.
5. **Canary enforce:** run in a lab namespace/cluster or owned canary group.
6. **Production enforce:** roll out progressively by risk, watching webhook latency, deny rates, ReplicaSet/Job errors, and exceptions.
7. **Post-deploy:** reconcile rendered manifests, live Pods, `imageID`, UID/GID, mounts/egress, and runtime events.
8. **Periodic review:** re-test after engine/Kubernetes upgrades, signer rotations, and namespace updates.

### 24.2. Never Roll Back by Deleting the Entire Platform

**Never** delete `ValidatingWebhookConfiguration`, wipe all `ClusterPolicy`/`ConstraintTemplate` objects, or flip every policy to Audit over one failing Pod. That exposes every other workload.

**Do** separate genuine Pod violations from webhook timeouts, fix buggy manifests/rules, grant **narrow, timebound** approved exceptions, record reduced-enforcement windows, and audit resources created during them. For break-glass, follow the formal runbook with approvers, scoped permissions, and auditing.

### 24.3. Incident Triage Table

| Signal | Where to Inspect | Do Not Assume |
|---|---|---|
| `failed calling webhook` | Service/endpoints/TLS/timeout/controller health | Definitely an app bug |
| `denied by policy` | Policy ID, rule, namespace, field, operation | Kubelet/CRI is broken |
| `Forbidden` on Pod creation | RBAC first, then admission response | Every Forbidden is Gatekeeper |
| Deployment stuck at 0 replicas | ReplicaSet events, Pod creation failures | Deployment accepted = Pod OK |
| Audit violations spike | New policies, resource drift, audit lag | Existing Pods were auto-deleted |
| System DaemonSet upgrade blocked | Scope and exceptions of new policy | All admission controls must be disabled |
| Fail-open occurs | Webhook `failurePolicy` and outage timeline | Zero alerts means zero bypasses |

## 25. Incident Drill — Overly Broad Exemption Admits a Privileged Pod

**Mock Scenario:** Gatekeeper has a Constraint banning privileged Pods, yet namespace `system-observability` was wholly exempted for a legacy collector. An app team permitted to create Pods there submits an unsigned image in a `privileged: true` Pod. The API admits it; runtime logs show anomalous node activity, though host compromise is not yet confirmed.

### 25.1. Surfaces to Review

| Layer | Finding | Owner |
|---|---|---|
| Policy | Overly broad exemption lacking identity/expiry bounds | Security + Platform |
| RBAC | App user/CI permitted to create Pods in system namespace | IAM/Platform |
| Workload identity | Agent ServiceAccount usable by unrelated workloads | IAM/Agent owner |
| Registry | Image lacks trust/provenance evidence | Release/Registry |
| Runtime | Privileged Pod holds elevated node access | Node SRE/IR |
| Monitoring | Insufficient CRI/audit visibility or slow alerting | SOC/Platform |

**Never jump to "privileged = host definitely compromised"**; treat it as a severe containment event whose actual impact must be established from file/process/network/IAM evidence.

### 25.2. Runbook

1. Record incident ID, Pod UID, node, `imageID`, ServiceAccount, policy/Constraint version, exception state, and UTC timestamps.
2. Contain new Pod creation or the risky workload per runbook; capture logs/evidence before destructive actions.
3. Gather Kubernetes API audit logs, Gatekeeper/Kyverno logs, node/runtime logs, and related cloud IAM actions (redacting secrets).
4. Narrow the exemption to the **exact workload** and tighten RBAC/ServiceAccount Pod creation rights.
5. Fix the app manifest, stripping unneeded `privileged`/`hostPath`/sockets; verify image signer/provenance.
6. Consider reprovisioning the node if evidence shows untrusted host/CRI access.
7. Re-run negative tests: unrelated Pods in the system namespace **must be denied**, while the valid collector exception remains permitted within scope.
8. Post-recovery, scan resources created during the enforcement gap and update exception owners/expiries.

## 26. Kyverno/Gatekeeper Implementation Checklist in DevSecOps

### 26.1. Policies and Permissions

- [ ] Concrete threat model; each policy rule defines expected PASS/FAIL.
- [ ] Engine/API/CRD/Kubernetes versions pinned with clear compatibility matrix.
- [ ] Kyverno `ClusterPolicy`/`Policy` or Gatekeeper `ConstraintTemplate`/`Constraint` properly chosen.
- [ ] `match/exclude`, namespaces, kinds, operations, and webhook scope accurate.
- [ ] Checks cover regular/init/sidecar and debug-subresource paths, not just `containers[0]`.
- [ ] Controller templates (Deployment, StatefulSet, DaemonSet, Job, CronJob) checked.
- [ ] Missing/null/false/empty-list semantics handled intentionally in JMESPath/Rego.
- [ ] No loose registry/path prefix matching treated as supply-chain or host-isolation security.
- [ ] `hostPath`/runtime socket and `privileged` controls not skipped just because rootfs is RO.
- [ ] Rights to modify policies, webhooks, exemptions, and namespace labels restricted and audited.
- [ ] Image signing/SBOM/CVE and IAM/network/storage verified independently of policy rules.

### 26.2. Tests and Evidence

- [ ] At least one good Pod allowed and one bad Pod denied by the **exact intended engine**.
- [ ] Tests cover second containers, init containers, missing `securityContext`, and out-of-scope Pods.
- [ ] Offline policy tests run via Kyverno CLI or OPA/Gator at pinned versions.
- [ ] Server-side dry-runs executed on lab clusters; no live privileged Pods launched.
- [ ] PSA denials clearly distinguished from Kyverno/Gatekeeper denials.
- [ ] Policy/Constraint readiness, CRD status, and controller/webhook health verified.
- [ ] Background violations never conflated with admission denials.
- [ ] Tested at least one controller/CronJob and ephemeral debug boundary where supported.
- [ ] Readback confirms live Pod, `imageID`, mount flags/process identity, and network enforcement where needed.
- [ ] Test records capture policy ID, Pod/resource, expected, observed, timestamp, and owner.

### 26.3. Operations

- [ ] Enforcement rolled out via audit → lab → canary → production with approvals.
- [ ] Exceptions scoped strictly to needed workloads with owner, reason, expiry, and compensations.
- [ ] Webhook TLS/certs, service endpoints, timeouts, `failurePolicy`, and latency monitored.
- [ ] Approved break-glass/rollback procedures exist without wiping all CRDs/policies.
- [ ] System agents/DaemonSets and node recovery paths tested.
- [ ] GitOps policy repo protected by reviews/branch permissions; policy drift monitored.
- [ ] Runbooks distinguish RBAC, PSA, Kyverno/Gatekeeper, unavailable webhooks, and Pod runtime errors.
- [ ] After rollbacks/incidents, resources created during fail-open windows are audited.
- [ ] Policies reviewed after Kubernetes/engine upgrades and signer rotations.
- [ ] `UNKNOWN` results never converted to PASS when enforcement evidence is missing.

## 27. Common Misconceptions

**"Installing Kyverno/Gatekeeper secures the cluster."** No. You need accurately matching, enforced, tested, and monitored policies.

**"`ConstraintTemplate` blocks Pods on its own."** No. Gatekeeper needs a `Constraint` applying the rule to a resource/scope.

**"OPA and Gatekeeper are the same tool."** No. OPA is the Rego policy engine; Gatekeeper integrates Kubernetes admission and auditing.

**"Valid policy YAML works on every version."** No. APIs, CRDs, and Rego syntax/`failureAction` vary across versions.

**"Kyverno `background: true` deletes violating Pods."** No. Background scans/reports do not terminate running Pods.

**"A Gatekeeper audit violation means the API denied it."** No. Audit and admission enforcement are separate.

**"A Pod-matching policy automatically blocks Deployment/CronJob creation."** Not by default. Child Pods may be denied later; inspect controller templates.

**"Test Pod was denied, so Gatekeeper blocked it."** Not necessarily; PSA or another engine might have rejected it earlier.

**"RO rootfs means all mounts are RO."** No. Volume mounts set their own modes; `hostPath`/sockets require separate policies.

**"A read-only runtime socket only allows read API calls."** False. Unix sockets accept mutating requests over the protocol.

**"A registry allowlist equals signature verification."** False. Approved registries can still host untrusted artifacts.

**"Audit/dryrun/warn count as enforcement."** No; passive signals differ from API denials.

**"Zero violations proves zero vulnerabilities."** Rules may miss scope, webhooks may fail open, or audits may not have completed.

**"Exempting an entire system namespace is always fine."** No; unrelated Pods placed there can abuse the exemption.

**"Passing OPA unit tests means the Gatekeeper webhook is enforcing."** No. Constraint matching, webhooks, admission, and runtime still remain.

**"Fail-open webhooks are always better to avoid disruptions."** They can open security gaps; consult the threat model and risk owner.

## 28. Review Questions and Answers

1. How does admission policy differ from image scanning?
2. How do Kyverno policies and Gatekeeper `ConstraintTemplate`/`Constraint` differ?
3. Why is a `ConstraintTemplate` alone insufficient to deny Pods?
4. How does `enforcementAction: dryrun` differ from `deny`?
5. What does `validate.failureAction: Enforce` do in the Kyverno example?
6. Why check Kyverno/Gatekeeper versions before copying YAML/Rego?
7. What advantage does `foreach` have over checking `containers[0]`?
8. When `privileged` is omitted, does this lesson's Rego rule emit a violation?
9. Which violation structure does `import rego.v1` require?
10. Does a registry allowlist guarantee images are signed?
11. Does Gatekeeper automatically sync all Kubernetes objects/Secrets into Rego?
12. Does matching `Pod` automatically deny `CREATE Deployment`?
13. Does an API-accepted CronJob guarantee future Jobs/Pods will be accepted?
14. Why does a PolicyReport/violation not mean the Pod was deleted?
15. Can PSA Restricted reject a privileged Pod before Gatekeeper runs?
16. Why use server-side dry-runs instead of launching live privileged Pods?
17. What happens when a `failurePolicy: Ignore` webhook goes down?
18. What risk does a `failurePolicy: Fail` webhook pose when down?
19. What governance metadata must every exception contain?
20. Why not exempt an entire namespace for one DaemonSet?
21. If unit tests PASS yet the webhook fails to match, can Pods still be admitted?
22. When a policy causes an outage, should all CRDs be deleted?
23. Why review policies after Kubernetes upgrades?
24. When is an Enforce control considered verified?

**Suggested Answers:**

1. Scans inspect artifacts; admission evaluates API requests before persistence.
2. Kyverno typically uses YAML rules; Gatekeeper pairs Rego in Templates with scoped Constraints.
3. Templates define rule logic/CRD kinds; Constraints configure scope and enforcement.
4. `dryrun` logs/audits; `deny` rejects violating requests.
5. Instructs the rule to reject when validation conditions fail.
6. Schemas/APIs/Rego syntax and behavior evolve; pin and test.
7. Iterates every container, avoiding missed sidecars/init containers.
8. No, because `== true` does not match missing fields.
9. `violation contains {"msg": msg} if { ... }`.
10. No; signatures/provenance require dedicated verification.
11. No; depends on data sync configuration and permissions.
12. Not by default; controller and Pod admission are separate paths to evaluate.
13. No; child Pods can be denied later.
14. Auditing does not remediate/delete objects.
15. Yes; verify the actual denial source.
16. To test admission without storing/running dangerous Pods.
17. Requests may pass through without evaluation by that policy.
18. Valid requests can be blocked, impacting availability.
19. Policy, workload, owner, justification, approval, expiry, compensating controls, and audit.
20. Opens bypass paths for unrelated workloads.
21. Yes, because sound rule logic is never invoked.
22. No; use approved narrow changes/rollbacks.
23. CRD/webhook/PSA/version compatibility can shift.
24. Good Pods allowed, bad Pods denied by exact engine/scope, healthy webhooks, runtime checks, and monitoring verified.

## 29. References

**Kubernetes and Container Hardening**

- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) — Admission flow.
- [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/) — Webhook `failurePolicy`/matching.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Privileged, Baseline, and Restricted.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — Enforce, audit, and warn.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — Privileged, capabilities, and rootfs.
- [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/) — Native CEL alternative.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Permissions to edit policies and webhooks.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — CNI enforcement.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — Defense in depth.
- [NIST SP 800-190](https://csrc.nist.gov/pubs/sp/800/190/final) — Container Security Guide.

**Kyverno**

- [Kyverno Documentation](https://kyverno.io/docs/) — Policy APIs and controllers.
- [Kyverno — Writing Policies](https://kyverno.io/docs/writing-policies/) — Match/exclude, validation, and versioning.
- [Kyverno — Validate Rules](https://kyverno.io/docs/policy-types/cluster-policy/validate/) — Validate/foreach/deny logic.
- [Kyverno CLI](https://kyverno.io/docs/kyverno-cli/) — Offline policy testing.
- [Kyverno Policy Library](https://kyverno.io/policies/) — Versioned reference samples.

**Gatekeeper and OPA**

- [OPA Gatekeeper Documentation](https://open-policy-agent.github.io/gatekeeper/website/docs/) — `ConstraintTemplate`s, Constraints, audits, and exclusions.
- [OPA Gatekeeper GitHub](https://github.com/open-policy-agent/gatekeeper) — Releases/compatibility.
- [Open Policy Agent — Rego](https://www.openpolicyagent.org/docs/latest/policy-language/) — Rego syntax/semantics.
- [OPA — Testing Policies](https://www.openpolicyagent.org/docs/latest/policy-testing/) — Unit tests with `opa test`.
- [Gatekeeper Policy Library](https://github.com/open-policy-agent/gatekeeper-library) — Policy samples/reusable tests.

## 30. Summary and Capstone Exercise

**Exercise:** In an **authorized lab environment**, select **one** control (`privileged`, RO rootfs, or `hostPath`), write a Kyverno **or** Gatekeeper policy with clear scope/owner; prepare one good Pod, one bad Pod, and one bypass/exception case; run offline unit tests, test `--dry-run=server`, prove the exact denial source, and write a webhook outage/rollback runbook. For controllers/CronJobs, also test Pod templates and delayed child Pod creation.

**Passing Criteria:** Accurately specify **policy ID, rule, version, kind, namespace, API operation, mode, and evidence**, explaining why allow/deny outcomes occurred. Also document what the policy does **not** check, such as CVEs/SBOMs, cloud IAM, CNI/CSI, or runtime kernel behavior.

**Key Takeaway:** **Policy as Code works only when properly written, accurately matched, strictly enforced, and rigorously verified.** Operate Kyverno or OPA Gatekeeper with **positive/negative tests, scoped exceptions, webhook observability, controller/Pod runtime verification, and outage/rollback plans**—never just YAML/Rego files sitting in Git.
