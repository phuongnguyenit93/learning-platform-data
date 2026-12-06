# Validating YAML, Schemas, and Policies Before Applying

## 1. Why Can a "Valid YAML" Manifest Still Break a Workload?

In Kubernetes, manifests declare the **desired state** of objects such as Pods, Deployments, Services, PersistentVolumeClaims (PVCs), Roles, and HorizontalPodAutoscalers (HPAs). Once the API Server accepts a manifest, controllers attempt to reconcile the cluster toward that state. If a manifest is flawed, the outcome may be unschedulable Pods, non-Ready applications, Services without endpoints, overly privileged containers, or data mounted to the wrong volume.

Consider a YAML file with proper indentation and no syntax errors:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: payment
    spec:
      containers:
        - name: checkout
          image: registry.example.test/checkout:1.2.3
```

A parser can read this YAML, yet **`spec.selector.matchLabels.app` differs from `spec.template.metadata.labels.app`**. Kubernetes requires a Deployment's selector to match its Pod template labels; the API Server will reject such a configuration. This is a **resource semantic constraint error**, not a pure YAML syntax error.

Another example is a Deployment accepted by the API Server where the Pod has a `readinessProbe` pointing to the wrong path. In that case, `apply` may succeed, yet Pods will never be added to the Service's ready endpoints. Therefore, manifest validation must pass through multiple layers, not a single linter command.

In the **Manifest Management** chapter of the Kubernetes orchestration module, this lesson aims to design **pre-apply validation gates**: YAML syntax, Kubernetes structure/schema, compatibility with the target cluster, security/operational policies, diffs, and change approval. This is an essential step for safely deploying Pods, Deployments, Services, storage, RBAC, and autoscaling.

**After this lesson, you will be able to:**

1. Distinguish YAML linting, Kubernetes schema validation, admission policies, and operational verification.
2. Validate manifests rendered from Helm/Kustomize before sending them to the API Server.
3. Use `kubectl explain`, `--validate=strict`, `--dry-run=client`, `--dry-run=server`, and `kubectl diff` within their proper boundaries.
4. Design policy-as-code for least privilege, Pod security, images, resources, networking, and sensitive changes.
5. Establish CI/GitOps pipelines with error gating, diff reviews, privilege separation, and post-deployment verification.

## 2. Four Levels of Manifest Validation

```mermaid
flowchart TD
    SRC["Git / Helm / Kustomize<br/>Configuration source"] --> RENDER["Render final manifests"]
    RENDER --> YAML["1. YAML syntax + lint"]
    YAML --> SCHEMA["2. Kubernetes schema / API version"]
    SCHEMA --> POLICY["3. Policy / security / operations"]
    POLICY --> SERVER["4. Server-side dry-run<br/>against target cluster"]
    SERVER --> DIFF["Review diff + approval"]
    DIFF --> APPLY["Apply per workflow"]
    APPLY --> VERIFY["Inspect status, Events, rollout,<br/>and application SLIs"]
```

| Layer | Core Question | What Is Not Yet Guaranteed |
| --- | --- | --- |
| **1. YAML syntax/lint** | Can the file be parsed? Are there indentation errors, duplicate keys, or misleading constructs? | Whether `kind` or fields belong to the Kubernetes API |
| **2. Schema/API** | Are `apiVersion`, `kind`, fields, and data types valid for the target version? | Controller behavior, permissions, policies, and infrastructure health |
| **3. Policy** | Does it meet the organization's security/operational requirements? | Whether Pods actually run and the application serves traffic properly |
| **4. Server-side dry-run** | Can the target cluster's API Server accept the request without persisting the object? | Whether the scheduler, kubelet, CSI, CNI, and application succeed |

After these four layers, **`kubectl diff` + approval** and **post-apply verification** are still required. No single tool proves the entire chain from manifest to end-user impact.

### 2.1. Distinguishing "Valid" from "Safe"

A Pod using the `latest` image tag can pass schema validation. A Deployment lacking `resources.requests` is sometimes still allowed by admission. A `LoadBalancer` Service is API-valid yet may expose an unintended public endpoint depending on the platform. **Internal policies** must enforce safety rules that a generic schema cannot decide.

Conversely, policy does not replace validation: a rule forbidding running as root will not catch a misspelled field name or a removed `apiVersion`.

## 3. Validating YAML at Syntax and Data Representation Levels

### 3.1. Indentation, Whitespace, and Structure

YAML expresses hierarchy through whitespace; wrong indentation can shift a field to a different level or cause the parser to fail:

```yaml
# Unintended: ports sits at the same level as spec instead of inside the container.
apiVersion: v1
kind: Pod
metadata:
  name: api-example
spec:
  containers:
    - name: app
      image: registry.example.test/app:1.0
  ports:
    - containerPort: 8080
```

`spec.ports` is not a valid field on Pod spec. A YAML parser can still parse the structure, but the Kubernetes schema will flag the unknown field when strict validation is enforced.

Correct structure:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: api-example
spec:
  containers:
    - name: app
      image: registry.example.test/app:1.0
      ports:
        - containerPort: 8080
```

Use **spaces**, never tabs, for indentation; consistent spacing is typically two spaces per level. For lists, the `-` hyphen is part of the structure—do not align visually while skipping the parent level.

### 3.2. Common YAML Pitfalls

| Pitfall | Example | Mitigation |
| --- | --- | --- |
| **Duplicate mapping keys** | Two `image:` or two `spec:` keys at the same level | Enable duplicate-key detection rules; do not assume every parser will fail |
| **Unexpected scalar types** | `replicas: "3"` is a string instead of an integer | Use types matching the schema, e.g., `replicas: 3` |
| **Ambiguous booleans and numbers** | `on`/`yes`/`012` interpreted differently across YAML parser versions | Quote explicitly when a string is intended; avoid ambiguous numeric forms |
| **Colons or `#` characters** | An unquoted string parsed as a mapping or comment | Quote strings containing special characters when needed |
| **Malformed block scalars** | Using `|` for scripts with incorrect indentation | Lint and inspect rendered output |
| **Multi-document** | Missing `---` when combining two resources | Separate documents cleanly and validate each object |
| **Unrendered templates** | `{{ .Values.image }}` left in the file | Render Helm/Kustomize before sending to the API |

YAML 1.1 and YAML 1.2 interpret some scalars differently. Because parser libraries and Kubernetes carry historical compatibility behaviors, the safe choice is to **write explicitly typed values** and verify the final output. Never rely on `on`/`yes` definitely being parsed as a string or boolean across all tools.

### 3.3. Linters Do Not Fully Understand Kubernetes Semantics

You can run `yamllint` in CI with rules for indentation, trailing spaces, document start, and duplicate keys:

```bash
# yamllint is an external tool outside Kubernetes; install and configure it first.
yamllint manifests/
```

A passing lint check only indicates the document conforms to **enabled rules**, not that the resource exists in the Kubernetes API or satisfies policy. Some Helm templates contain non-YAML syntax prior to rendering; lint templates with chart-specific tools and lint the **final YAML output**.

## 4. Validating `apiVersion`, `kind`, and Kubernetes Schemas

### 4.1. Resource GVK and Schema

Kubernetes identifies resource types by **Group, Version, Kind (GVK)**. For example:

```yaml
apiVersion: apps/v1
kind: Deployment
```

Deployment uses API group `apps` and version `v1`. The core Service API uses `apiVersion: v1`. A Kind may have had multiple served versions in the past; a removed version in the target cluster will cause apply to fail even though the YAML is syntactically valid.

**Do not guess an API version from a resource name or old YAML snippets.** Query discovery on the target cluster:

```bash
kubectl --context staging api-versions
kubectl --context staging api-resources
kubectl --context staging explain deployment
kubectl --context staging explain deployment.spec.template.spec \
  --api-version=apps/v1
```

`kubectl explain` uses the schema published by the API Server; depending on the cluster, CRD schemas and documentation may differ from built-in resources. For newer resource types or policy extensions, verify that the CRD/operator is installed and supports the right version on the target.

### 4.2. What Can Schemas Validate?

Schemas can describe:

- Field names, data types, required fields, and object/list structures.
- Certain enum values, numeric/string types, patterns, or OpenAPI/CEL constraints when supported.
- Structure of built-in resources or CRDs with `openAPIV3Schema`.

Other semantic rules are checked in API Server or controller validation/admission logic rather than simple JSON Schema alone. For example, a Deployment selector/template label mismatch is caught by resource validation. Some manifests pass schema checks yet remain unschedulable due to insufficient CPU or missing PVCs.

**Caution with strict validation:** When client and server support field validation, `--validate=strict` can reject unknown or duplicate fields instead of silently dropping them. Detection capability and exact behavior depend on the `kubectl`/API Server version and CRD schemas. Third-party linters may also use schemas for a different version than the target cluster.

### 4.3. Testing Validation with `kubectl`

```bash
# Does not persist objects; validates manifests using kubectl and schemas.
kubectl --context staging -n shop-test \
  apply --dry-run=client --validate=strict -f rendered.yaml

# Sends the request to the API Server; does not persist objects.
kubectl --context staging -n shop-test \
  apply --dry-run=server --validate=strict -f rendered.yaml
```

Practical requirements: `rendered.yaml` already exists; namespace `shop-test` and required test dependencies have been prepared per workflow. The CI user's RBAC permissions must suffice for the request being tested; a `Forbidden` error from the test account's RBAC does not mean the manifest has invalid syntax.

**Limitations:** `--dry-run=client` primarily processes manifests client-side and may depend on server schema/discovery; it does not simulate all admission or controller logic. `--dry-run=server` runs more API validation/admission steps closer to an actual apply, yet **does not persist changes** and does not trigger the full Controller → Scheduler → Kubelet → CSI/CNI → Application lifecycle.

## 5. Server-Side Dry-Run and Important Limitations

### 5.1. What Happens?

`--dry-run=server` sends a test request to the API Server with dry-run enabled for the write operation. Kubernetes can perform defaulting, validation, and admission, returning the resulting object **without persisting it to etcd**.

This helps catch:

- API versions/Kinds unsupported by the server.
- Invalid fields and data types.
- Constraints enforced by API resource validation.
- Rejections by RBAC or applicable admission policies.
- Certain mutations applied by mutating admission before the object is returned.

However, it does not guarantee:

- That the image exists, can be pulled, or that the container starts.
- That nodes have sufficient `allocatable` capacity to schedule Pods.
- That PVCs will become `Bound`, CSI attach/mount will succeed, or data will stay intact.
- That Services/Ingresses work, or that DNS and NetworkPolicies behave as expected.
- That probes, HPAs, CronJobs, operators, or the application will converge after an actual apply.

### 5.2. Admission Webhooks and Side Effects

A validating/mutating webhook invoked during dry-run must declare side-effect compatibility with dry-run, such as `None` or `NoneOnDryRun` per the `admissionregistration` API. If a webhook has side effects that cannot be guaranteed safe, the API Server may reject dry-run for that request.

**Do not "fix" dry-run errors by arbitrarily changing a webhook's `sideEffects`.** That field must accurately reflect the webhook's real behavior; misdeclaring it can trigger unintended side effects during test requests.

Additionally, dry-runs still generate load on the API Server and invoke admission webhooks; therefore, run them with appropriate scope rather than firing thousands of large requests at a production cluster to test an unapproved idea.

### 5.3. Differences Between Staging and Production

`--dry-run=server` on staging proves that **the staging cluster with its admission/CRDs/schemas at that point in time** accepts the manifest. It cannot prove that production shares the same version, policies, quotas, webhooks, or feature gates.

To reduce divergence:

1. Align versions and critical admission/CRDs/policies across environments.
2. Record context/namespace/API version details in the pipeline.
3. For production, consider a dedicated validation gate against the production endpoint using a restricted CI identity **per approved workflow**, only when no sensitive data is exposed and no unintended load or side effects occur.
4. Mark checks as `NOT_VERIFIED` if a check cannot run due to environment differences; never automatically flip it to `PASS`.

## 6. Rendering Helm and Kustomize Before Validation

### 6.1. Why Must the Final Output Be Validated?

A repository may contain `values.yaml`, chart templates, Kustomize bases/overlays, and patches. Source files are not the manifests the API Server sees. **The rendered objects** are what must be linted, schema-validated, and policy-checked.

Example workflow with Helm:

```bash
# These commands only lint/render the chart; they do not install a release.
helm lint charts/checkout \
  --values environments/staging/values.yaml

helm template checkout charts/checkout \
  --namespace shop-test \
  --values environments/staging/values.yaml \
  > rendered.yaml

yamllint rendered.yaml
kubectl --context staging -n shop-test \
  apply --dry-run=server --validate=strict -f rendered.yaml
```

**Note:** `helm template` only renders templates and values locally; charts using `lookup` or relying on cluster API capabilities may behave differently offline than during a real install/upgrade. Furthermore, Helm hooks and lifecycles are not necessarily reproduced by applying rendered documents with `kubectl apply`. Supplement this with Helm release tests in staging if your deployment workflow uses Helm.

Example with Kustomize:

```bash
kubectl kustomize environments/staging > rendered.yaml
yamllint rendered.yaml
kubectl --context staging -n shop-test \
  apply --dry-run=server --validate=strict -f rendered.yaml
```

`kubectl kustomize` builds the output from the overlay; if a namespace is specified in the YAML or overlay, the `-n shop-test` flag on `apply` does not override an existing namespace on an object. Inspect the actual namespace on every resource.

### 6.2. Multi-Environment Validation

A chart may be valid in staging yet generate issues in production:

- `replicas: 0` due to wrong values.
- Image tag overridden with a nonexistent value.
- Service `type: LoadBalancer` instead of `ClusterIP` unintentionally.
- PVC `storageClassName` or `volumeMounts` differing from the verified environment.
- Ingress host/TLS Secret in the wrong namespace.
- Namespace or RoleBinding pointing to the wrong service account.

Render and validate **every overlay or value set being deployed**, storing checksums or rendered artifacts so reviewers examine the exact manifests that will be applied.

## 7. Policy-as-Code: Checking Requirements Beyond the Schema

### 7.1. Essential Policies to Enforce

| Policy Group | Example Rules | Impact if Omitted |
| --- | --- | --- |
| **Image provenance** | Approved registries only; immutable digest/tag and signatures when required by org | Supply-chain risk, uncontrolled image changes |
| **Pod privilege** | No privileged mode, restrict root/hostNetwork/hostPath, drop capabilities | Pods could impact host or cluster |
| **ServiceAccount/RBAC** | Least privilege, avoid `cluster-admin` and wildcard permissions | Broad attack surface |
| **Resource governance** | Appropriate requests/limits, quotas, PDBs for HA workloads | Pending Pods, evictions, resource contention |
| **Network exposure** | No unapproved public LoadBalancer/Ingress; NetworkPolicies | Unintended service exposure |
| **Storage** | PVCs with appropriate storage class, access mode, and backup policy | Data loss or wrong storage backend |
| **Metadata/ownership** | Owner/team/environment labels, version, and contact info | Difficult incident tracing and resolution |
| **Immutable deployment** | Manifest/image commit traceable; changes via PR | Drift, untracked changes |
| **Secret hygiene** | No hardcoded credentials in YAML/ConfigMaps; use Secrets/external manager | Secrets leaked into Git or CI logs |

**Policies must be contextual.** For instance, not every workload needs a PDB, and not every Pod can run with `readOnlyRootFilesystem: true` without an appropriate writable volume; forcing one rigid value onto every system causes unnecessary failures.

### 7.2. Where Policies Are Enforced

1. **CI before calling the API:** policy-as-code tools like Conftest/OPA, Kyverno CLI, or equivalents can check rendered manifests.
2. **Cluster admission:** Pod Security Admission, validating/mutating webhooks, Kyverno, Gatekeeper, or ValidatingAdmissionPolicy where supported.
3. **Post-deployment audit/monitoring:** detect drift, non-compliant resources, or objects created outside the pipeline.

CI checks catch mistakes early, but do not replace admission because other users or automations may write directly to the API. Admission enforces controls on new/updated requests, yet does not automatically fix existing resources or prevent all runtime effects.

## 8. Pod Security Admission Policy Example

Kubernetes provides **Pod Security Admission (PSA)** to enforce Pod security levels via namespace labels. Example of a test namespace enforcing the Restricted profile:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: shop-test
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

**Note:** This policy configuration takes effect when applied to a namespace; do not apply it to namespaces running legacy workloads before assessing compatibility. PSA generally evaluates Pod/Pod-template fields against the Pod Security Standards; it does not verify image provenance, NetworkPolicies, or RBAC.

The three modes have distinct behaviors:

- **`enforce`:** rejects Pods violating the corresponding policy.
- **`warn`:** warns the client on violating create/update operations.
- **`audit`:** records audit annotations/metadata on relevant events per system mechanism.

You can use `pod-security.kubernetes.io/enforce-version` (and version labels for warn/audit) to pin a policy version compatible with the cluster. Do not assume the Restricted profile is identical across all Kubernetes versions; consult the Pod Security Standards for your target version.

### 8.1. A Pod Template Targeting the Restricted Profile

Example Deployment in the `shop-test` namespace:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: shop-test
  labels:
    app.kubernetes.io/name: checkout
    app.kubernetes.io/part-of: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app.kubernetes.io/name: checkout
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
  template:
    metadata:
      labels:
        app.kubernetes.io/name: checkout
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.test/checkout:1.2.3
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          startupProbe:
            httpGet:
              path: /healthz
              port: http
            failureThreshold: 30
            periodSeconds: 2
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
          volumeMounts:
            - name: tmp
              mountPath: /tmp
      volumes:
        - name: tmp
          emptyDir:
            sizeLimit: 128Mi
```

**This is an illustrative manifest**—it will not run if the test image does not exist or does not support UID 10001, port 8080, `/healthz`, and `/readyz`. Use a tested image, ideally pinned by digest. A Pod is considered ready only after real verification of startup, readiness, logs, and Service traffic.

What this example demonstrates:

- `runAsNonRoot`, `seccompProfile`, dropping capabilities, and `allowPrivilegeEscalation: false` reduce container privileges.
- `readOnlyRootFilesystem` protects the root filesystem; `emptyDir` at `/tmp` allows writing temporary files **for the Pod's lifecycle**.
- `automountServiceAccountToken: false` is appropriate if the app does not need to call the Kubernetes API; apps needing API tokens must use proper authorization mechanisms.
- Requests/limits and probes help the scheduler/kubelet operate, though they are not standalone proof of security.
- `emptyDir` volumes and images must still comply with organizational policy; PSA Restricted does not eliminate network or data access risks.

### 8.2. Distinguishing Profiles and Supplementary Policies

Pod Security Standards define `Privileged`, `Baseline`, and `Restricted` levels. `Restricted` imposes stricter constraints than `Baseline`. Infrastructure workloads such as CNI, CSI, or node agents require elevated privileges; do not force them into Restricted namespaces without an explicit exception design.

Rolling out PSA requires a migration plan and testing `warn`/`audit` before switching to `enforce` on existing namespaces, avoiding Deployment disruptions caused by rejected new Pods.

## 9. Kyverno, Gatekeeper, OPA, and ValidatingAdmissionPolicy

PSA checks the Pod Security Standards ruleset. Custom internal policies—such as "disallow `latest` image tag," "require owner label," or "block public Services without an approved annotation"—typically require extensible policy engines.

| Mechanism | Execution Environment | Key Considerations |
| --- | --- | --- |
| **OPA/Conftest** | CLI/CI checking YAML/JSON input | Only evaluates defined rules against provided input data |
| **Kyverno CLI + Kyverno admission** | CI and cluster depending on supported version | Policy format and behavior depend on version; write policy tests |
| **OPA Gatekeeper** | Admission/audit via ConstraintTemplate/Constraint | Requires CRDs/controllers and governed policies |
| **ValidatingAdmissionPolicy** | Kubernetes API with CEL expressions when supported by cluster | Limited to API-supported validation capabilities; needs proper bindings/params |
| **Custom admission webhook** | Service called by the API Server | Must operate TLS, timeouts, availability, and `failurePolicy` |

**Do not assume Kyverno or Gatekeeper is pre-installed in a cluster.** Inspect actual addons/operators before applying such policies. For webhooks, `failurePolicy: Fail` blocks requests when the webhook cannot evaluate them, which may impact availability; `Ignore` improves availability on errors at the risk of bypassing controls. Weigh this trade-off against risk level and SLOs.

### 9.1. Conceptual Example of a Validation Rule

A policy requiring "Deployments must define requests/limits" can be described as:

```text
INPUT: resource (Deployment, StatefulSet, DaemonSet, Job ...)
FOR EACH app container:
  REQUIRE resources.requests.cpu, resources.requests.memory
  REQUIRE resources.limits.cpu, resources.limits.memory
  CHECK requests <= limits when the same resource is comparable
  REPORT path to violating container
EXEMPTIONS:
  approved workloads only, with justification and expiration
```

This is **policy pseudocode**, not Rego/CEL/YAML ready for direct deployment. Real implementations must account for init containers, pod overhead, sidecars, LimitRange defaults, ephemeral storage, extended resources, and workload-specific policies.

**Goal:** rules must have **test cases** covering at least: valid objects, missing requests, wrong types, valid exceptions, and out-of-scope resources. A buggy policy can reject all deployments or let every violation pass.

## 10. Validating Secret and RBAC Security Before Apply

### 10.1. Secrets in Manifests

Never store literal passwords, access tokens, private keys, or credentials as plaintext in a repository. **Kubernetes Secrets are not automatically encrypted just because `data` uses Base64**; whether data is encrypted at rest depends on cluster and infrastructure configuration.

In CI, inspect:

- Common leak vectors: `env.value`, command arguments, ConfigMaps, annotations, Helm values, rendered manifests, pipeline logs.
- Secrets referenced only by name/key where appropriate, or handled via an organization-approved external secret manager or sealed/encrypted secret workflow.
- Whether ServiceAccount permissions to read Secrets are overly broad.
- Whether Secret namespaces and names match the target environment.
- Never store `rendered.yaml` artifacts containing sensitive data in unrestricted storage.

Example referencing a Secret by name/key, **without embedding values**:

```yaml
env:
  - name: DATABASE_PASSWORD
    valueFrom:
      secretKeyRef:
        name: checkout-db
        key: password
```

This snippet belongs inside `containers[].env` and is not a complete manifest. `dry-run=server` does not ensure the Secret has the right key or that the credential will be valid at runtime; verify in staging with a test Secret.

### 10.2. Validating Role/RoleBinding Before Granting Permissions

Example of a Pod-reading Role in a namespace:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-reader
  namespace: shop-test
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: pod-reader-binding
  namespace: shop-test
subjects:
  - kind: ServiceAccount
    name: checkout-reader
    namespace: shop-test
roleRef:
  kind: Role
  name: pod-reader
  apiGroup: rbac.authorization.k8s.io
```

This is a relatively narrow permission example, though it requires the `checkout-reader` ServiceAccount to exist. If the app only needs to `get` one specific Pod, a narrower rule using `resourceNames` may be appropriate. `list/watch` exposes metadata across many Pods in the namespace; do not grant it out of convenience when not needed.

Check authorization using appropriate impersonation permissions:

```bash
kubectl --context staging auth can-i list pods \
  --as=system:serviceaccount:shop-test:checkout-reader \
  -n shop-test

kubectl --context staging auth can-i delete secrets \
  --as=system:serviceaccount:shop-test:checkout-reader \
  -n shop-test
```

`auth can-i` with `--as` requires the caller to be allowed to impersonate; an impersonation permission error **is different from** a `no` answer for the target ServiceAccount. It only evaluates authorization decisions and does not prove the running container actually uses that ServiceAccount.

## 11. Validating Cross-Manifest Dependencies

Many resources are individually valid yet fail when combined:

| Relationship | Check Required | Post-Apply Symptom if Wrong |
| --- | --- | --- |
| Service selector ↔ Pod labels | `spec.selector` matches Pod template labels | Service has no Ready endpoints |
| Deployment selector ↔ template labels | Selector matches Pod template labels | API rejects Deployment or controller fails to manage Pods properly |
| HPA ↔ scale target | `scaleTargetRef` matches name, kind, namespace | HPA fails to find scale target |
| Ingress/Gateway ↔ Service | Backend service/port exists, TLS host/secret matches | 404/503, TLS errors |
| Pod ↔ ConfigMap/Secret | Namespace, key, required/optional settings are correct | `CreateContainerConfigError` or startup failure |
| Pod ↔ PVC/StorageClass | claimName, accessMode, topology, storageClass match | `Pending`, `FailedMount` |
| ServiceAccount ↔ RoleBinding | Subject and roleRef have right namespace/kind | `Forbidden` on API calls |
| NetworkPolicy ↔ labels | podSelector/namespaceSelector targets right peers, ingress/egress | Timeouts or unintended connectivity |
| CR ↔ CRD/operator | CRD version is served, controller is installed | Resource not created/reconciled |
| PDB ↔ workload selector | Selects right Pods, enough replicas for eviction | Node drains blocked or wrong workload protected |

Schemas typically inspect **a single resource** per request; they do not always validate cross-resource relationships. Server dry-run also does not execute full controller reconciliation, making integration testing in staging essential.

### 11.1. Example of an Invalid Service Selector Passing API Validation

```yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout
  namespace: shop-test
spec:
  selector:
    app: orders
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

This Service can pass schema/admission even when the real Deployment uses `app: checkout` or `app.kubernetes.io/name: checkout`. After apply, the Service will not select the intended endpoints. Verify with:

```bash
kubectl --context staging -n shop-test get service checkout -o yaml
kubectl --context staging -n shop-test get pods --show-labels
kubectl --context staging -n shop-test get endpointslices \
  -l kubernetes.io/service-name=checkout -o wide
```

This illustrates why **post-apply** integration tests are necessary. Never edit a Service selector directly in production without verifying traffic and rollout plans.

## 12. `kubectl diff`: Previewing Changes Against Live State

### 12.1. Why Is Diff Needed?

A new manifest may be valid while introducing dangerous changes such as:

- Scaling replicas down from 4 to 0 or removing a readiness probe.
- Changing Service type from `ClusterIP` to `LoadBalancer`.
- Changing ServiceAccount or granting additional permissions via RoleBinding.
- Changing image digests, PVC references, or storage classes.
- Removing a NetworkPolicy and widening network reachability.
- Modifying labels so a Service selector stops matching Pods.

Command:

```bash
kubectl --context staging -n shop-test \
  diff -f rendered.yaml
```

`kubectl diff` compares live cluster state against the projected result of applying the manifest via dry-run/server-side logic depending on the version. Output may include defaulted/mutated fields; distinguish real changes from formatting or defaulting noise.

### 12.2. Exit Codes and Meaning for CI

Typically:

| Exit Code | Meaning |
| --- | --- |
| `0` | No differences |
| `1` | Differences found |
| `>1` | Error computing diff |

**Finding differences is not a pipeline failure**, since the very purpose of a pull request is to change configuration. CI should save the diff, require review, and only fail when diff cannot be computed or contains policy-rejected changes.

Illustrative shell snippet:

```bash
set +e
kubectl --context staging -n shop-test diff -f rendered.yaml
rc=$?
set -e

if [ "$rc" -eq 0 ]; then
  echo "No live change"
elif [ "$rc" -eq 1 ]; then
  echo "Diff found; review is required"
else
  echo "kubectl diff failed with exit code $rc" >&2
  exit "$rc"
fi
```

This is a Bash script snippet, not PowerShell syntax. Diff output may expose ConfigMaps, Secret references, or sensitive data; control where CI artifacts are stored and who can view them. Never print raw Secret values for review.

### 12.3. Drift and Field Ownership

Live state can diverge from Git because:

- Controllers add labels/annotations/status or default fields.
- HPA modifies `spec.replicas` on a Deployment.
- Operators/MutatingWebhooks modify system-owned fields.
- Operators make direct manual changes via `kubectl edit`, `patch`, or other tools.

With **client-side apply**, the `kubectl.kubernetes.io/last-applied-configuration` annotation is typically used to compute a three-way merge patch. With **server-side apply (SSA)**, the API Server tracks field ownership via `metadata.managedFields`; two managers writing the same field can trigger a conflict.

Reference command:

```bash
kubectl --context staging -n shop-test \
  apply --server-side \
  --field-manager=gitops-checkout \
  --dry-run=server \
  -f rendered.yaml
```

**Do not blindly add `--force-conflicts`** to override field ownership without investigating the cause and impact. Doing so can overwrite HPA or another controller's intent. Before changing anything, clarify **who owns each field** and your organization's official apply mechanism.

## 13. Validation Across Environment Lifecycles and GitOps

### 13.1. Standard Flow for a Change

```mermaid
flowchart TD
  PR["Pull request / change request"] --> SRC["Source review + threat model"]
  SRC --> RENDER["Render per environment"]
  RENDER --> LINT["YAML lint + schema + policy"]
  LINT --> DRY["Server dry-run in verification cluster"]
  DRY --> DIFF["Diff live state + review"]
  DIFF --> TEST["Staging integration<br/>rollout, Service, PVC, HPA"]
  TEST --> APPROVE{"Quality & security gates passed?"}
  APPROVE -->|No| FIX["Fix manifest and rerun"]
  FIX --> RENDER
  APPROVE -->|Yes| PROD["Approve and deploy with controls"]
  PROD --> OBS["Verify status, Events, metrics, SLIs"]
```

With GitOps, controllers may apply automatically once commits merge. Therefore, **pre-merge gates** must be strong enough to keep invalid manifests out of branches watched by GitOps. Some organizations use branch/tag promotion, staging before production, manual approvals, or progressive delivery; the choice depends on risk.

### 13.2. Separating CI and Deployment Permissions

Roles should be separated:

| Role | Ideal Permissions |
| --- | --- |
| Lint/Schema CI | Read-only access to repo, schemas, or required discovery |
| Server dry-run CI | Request/admission permissions sufficient for verification in test environments, no production secret access |
| Diff/Reviewer | Read access to resources within review scope, no arbitrary write access |
| Deployment controller | Write access scoped strictly to managed resources/namespaces |
| Security approver | Authority to approve policy exceptions, not necessarily the deployer |

Note that Kubernetes RBAC has no universal "dry-run-only" permission across all resources/verbs as an automatic guarantee. Dry-run requests can require the corresponding `create`/`patch`/`update` permissions; therefore, do not grant write access to production solely to run dry-run without additional safeguards. Prefer staging/verification clusters and isolated environment mechanisms.

### 13.3. Avoiding Out-of-Band Changes

Never put an actual `kubectl apply` inside a job intended only for lint/dry-run. Do not let pipelines accept arbitrary unchecked cluster contexts from variables; verify explicit context, namespace, commit, and artifacts. Restrict GitHub/GitLab runner permissions, CI secrets, and log retention per security policy.

If an emergency change occurs outside GitOps, record the decision, bring the change back into Git, and resolve drift so the controller does not revert the fix at an unexpected moment.

## 14. Controlled Preflight Command Set Example

Assumed setup:

- Source is Kustomize overlay `environments/staging`.
- Namespace `shop-test` already exists in the staging cluster.
- The runner has `kubectl`, `yamllint`, and properly scoped kubeconfig.
- Output file `rendered.yaml` contains only test manifests, no Secret values.

```bash
#!/usr/bin/env bash
set -euo pipefail

CONTEXT="staging"
NAMESPACE="shop-test"
OUTPUT="rendered.yaml"

# 1. Render the target overlay.
kubectl kustomize environments/staging > "$OUTPUT"

# 2. YAML lint; the tool must be pre-installed.
yamllint "$OUTPUT"

# 3. Display the API server being targeted.
kubectl --context "$CONTEXT" get --raw='/version'

# 4. Validate against the API Server without persisting objects.
kubectl --context "$CONTEXT" -n "$NAMESPACE" \
  apply --dry-run=server --validate=strict -f "$OUTPUT"

# 5. Inspect projected changes. Diff returns 1 when differences exist.
set +e
kubectl --context "$CONTEXT" -n "$NAMESPACE" diff -f "$OUTPUT"
DIFF_RC=$?
set -e
if [ "$DIFF_RC" -gt 1 ]; then
  echo "Preflight failed: cannot compute kubectl diff" >&2
  exit "$DIFF_RC"
fi

# 6. Do not perform apply inside the preflight job.
echo "Preflight checks completed; manual/policy review still required."
```

**Key points when using this pattern:**

- Pin versions and configs of `yamllint` and external tools to avoid inconsistent results across runners.
- `kubectl kustomize` targets the overlay, yet if the source contains plaintext Secrets, `rendered.yaml` will also contain them; manage artifacts securely or use tools that avoid exposing values.
- `--dry-run=server` **does not** prove offline policies ran; if your organization uses OPA/Kyverno policy CLIs, insert those policy checks before server requests.
- Namespace overrides in YAML can bypass the CLI default namespace flag; scan all rendered objects and reject resources outside an allowlist.
- `diff` exiting 1 when changes exist is normal; results must be reviewed rather than automatically treated as passed.
- CI may bundle CRD+CR documents together; API Server dry-run of a CR will fail if its CRD is not yet installed in the verification cluster. Prepare dependencies or order tests appropriately in test environments.

### 14.1. Adding Offline Schema Validation if Needed

External tools like `kubeconform` can validate YAML against JSON Schemas in CI without cluster access:

```bash
# Optional tool; install and pin version/schema source matching the target.
kubeconform -strict -summary rendered.yaml
```

**Limitations:** Kubeconform needs schemas matching your Kubernetes version. Custom CRDs may require additional schemas; resources lacking schemas should not automatically pass. Offline schema validation does not replace API Server admission, webhooks, RBAC, or dependent resource states.

## 15. Analyzing Common Errors Across Layers

### 15.1. Scenario A — YAML with Duplicate Keys

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: demo-config
data:
  MODE: safe
  MODE: debug
```

Two `MODE` keys at the same level are ambiguous; some parsers keep one value while others fail. **Enforce a duplicate-keys rule** and prevent such files from reaching the API even if a parser accepts them. This is a YAML/lint-level error before Kubernetes is even involved.

### 15.2. Scenario B — Field Not in Schema

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: invalid-pod
spec:
  containers:
    - name: app
      image: registry.example.test/app:1.0
      port: 8080
```

`containers[].port` is not valid in the API schema; use `ports: [{containerPort: 8080}]` when declaring container ports. YAML lint can PASS; strict schema/server validation will report the invalid field.

**Note:** A Kubernetes Service can target a numeric `targetPort` even if the container does not declare `containerPort`; declaring a port does not open a socket. The app must actually listen on that port.

### 15.3. Scenario C — Valid Schema Rejected by Policy

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: privileged-debug
  namespace: shop-test
spec:
  containers:
    - name: debug
      image: registry.example.test/debug:1.0
      securityContext:
        privileged: true
```

In a namespace with PSA Restricted enabled, this Pod request fails policy. That is not a syntax error; it is a **policy violation**, and disabling enforcement to run the Pod requires a formal exception review process.

### 15.4. Scenario D — Server Dry-Run Passes, Yet Service Has No Endpoints

Deployment/Pod template uses `app: checkout`, while Service selector uses `app: orders`. Both resources can be accepted by the API, yet the Service selects no Pods. After applying in staging, inspect EndpointSlice and run an HTTP test.

### 15.5. Scenario E — Diff Shows HPA-Owned Replicas

Git sets `replicas: 3`, while HPA has scaled live replicas to 7. If GitOps continuously applies and also owns the `replicas` field, fighting or drift can occur. Agree on who manages `spec.replicas`, inspect SSA `managedFields`, and adopt an HPA-compatible apply strategy rather than forcing `--force-conflicts` without understanding the root cause.

### 15.6. Scenario F — Valid HPA Without Ready Metrics

An HPA v2 has a valid `scaleTargetRef` and passes schema checks, yet the metrics adapter provides no data. Post-apply, the HPA may fail to reach scaling conditions. Check `kubectl describe hpa`, Metrics API, RBAC, and metric targets instead of assuming the validator proved autoscaling works.

## 16. Pre-Production Review Checklist

| Question | Expected Outcome |
| --- | --- |
| Rendered the right overlay/chart and commit? | Traceable render artifact, no leftover placeholders |
| YAML lint and duplicate keys checked? | No structural errors or ambiguous types |
| Are `apiVersion`/`kind` supported by target cluster? | Verified via discovery/schema/version checks |
| Did strict schema and server-side dry-run pass? | Actual test-cluster pass with errors resolved |
| Are CRD/webhook dependencies ready? | Operator and policy versions compatible |
| Admission/PSA/policy-as-code evaluated? | No violations or approved exceptions documented |
| Is image from a trusted source with traceable version? | Registry/digest/scan/signature compliant with policy |
| Does the Pod run with least privilege? | SecurityContext, RBAC, ServiceAccount reviewed |
| Are Secrets kept out of Git and CI artifacts? | No leaked credentials; proper references/secret manager |
| Are requests/limits, probes, and PDBs sensible? | Match workload profile and SLO |
| Are Service/Ingress/NetworkPolicy properly scoped? | No unintended public exposure; valid selectors/ports |
| Are Storage/PVC/backups controlled? | No volume, permission, or storage class changes causing data loss |
| Are HPA, operators, and field ownership compatible? | No conflicts with reconciling controllers |
| Has live state diff been reviewed? | Changes to image/replicas/RBAC/Service/volumes clearly understood |
| Do reviewers and controllers have proper permissions? | No default `cluster-admin`; approvals recorded |
| Are staging integration tests and rollback plans ready? | Workload Ready, requests and data verified |
| Is post-apply monitoring planned? | SLIs, Events, rollout, logs, metrics, and alerts |

## 17. Practice in a Verification Environment

**Goal:** Identify each error layer without affecting production. Use a lab namespace with suitable PSA, installed tools, and read-only/verification permissions; only run actual `apply` with dummy resources in staging once permitted.

**Exercise 1 — YAML:** Create a test file with a duplicate key like `MODE` or broken indentation. Run the linter, record the error, and fix it. Do not use files with real credentials.

**Exercise 2 — Schema:** Change `containerPort` to `port` in a test Pod, run `--dry-run=server --validate=strict`, and compare with YAML lint. Fix the field and rerun.

**Exercise 3 — Policy:** In a staging namespace with PSA Restricted enabled, test a Pod with `privileged: true`. Observe the difference between schema errors and admission policy rejections. Fix the Pod for Restricted (or process a formal exception) instead of arbitrarily disabling the policy.

**Exercise 4 — Diff:** Change a test image tag or replicas in a sample Deployment and run `kubectl diff`. Read the exact modified fields, distinguishing intended changes from defaulting and managed fields.

**Exercise 5 — Real run in staging:** With a PASSing manifest, apply in an authorized lab namespace, monitor rollout, Events, readiness, Service EndpointSlice, and HTTP tests. Clean up afterward per runbook; never delete shared PVCs or data.

**Success criteria:** Correctly classify one syntax error, one schema error, one policy violation, and one integration error that appears only after apply. Document evidence, fixes, limits of each validation method, and why `kubectl apply` returning exit code 0 cannot be relied upon alone.

## 18. Summary

Safe Kubernetes manifest management requires validation **from declarative source to live runtime state**. YAML lint catches structural issues; schema and API discovery verify object structure against the target version; policies enforce security and operational requirements; server-side dry-run tests against the target API Server and admission; diff, review, and post-apply verification protect against unintended changes and runtime failures invisible to static checks.

The ideal pipeline is **render → lint → schema → policy → server dry-run → diff/review → controlled apply → verify**. Each step has its own scope and limitations. By understanding those boundaries, DevOps teams can deploy and update Pods, Deployments, Services, PVCs, RBAC, and HPAs toward desired state with traceability, reduced risk, and faster incident recovery.
