# Checking Feature Gates, Default Changes, and Webhook Compatibility

## 1. Why Can a "Successful" Upgrade Still Break Workloads?

Upgrading Kubernetes does more than change the version of **kube-apiserver**, **kube-controller-manager**, **kube-scheduler**, **kubelet**, and related components. Observable behavior can change because **feature gates** advance stages, **default values** shift, old APIs stop being served, or **admission webhooks** become incompatible with requests sent by the new API server.

For example: a cluster finishes upgrading its control plane and all nodes return to `Ready`, yet commands creating Deployments start returning `InternalError: failed calling webhook`. The root cause may be a webhook using an unsupported `AdmissionReview` version, a TLS certificate mismatching the Service DNS name, unready webhook endpoints, or the webhook mishandling a newly converted resource version. In that situation, node `Ready` status and a successful upgrade command do not prove applications can still be deployed.

This lesson focuses on **pre- and post-upgrade compatibility evaluation**, framed within Kubernetes operations under desired-state principles. After this lesson, learners will be able to:

- Distinguish Alpha/Beta/GA stages, **default on/off** state, and whether a feature gate remains configurable or has been removed.
- Build a comparison table of **actual default behavior** between source and target versions, rather than assuming unchanged manifests behave identically.
- Inspect admission webhooks end-to-end: API registration, match conditions, AdmissionReview protocol, TLS/Service/CA, timeouts, fail-open/fail-closed, and availability.
- Run `--dry-run=server`, canary tests, and controlled resource-write checks; diagnose failures that surface only after upgrading.
- Prepare appropriate recovery plans, because **downgrading a cluster is not always supported**.

**Scope:** examples mainly cover self-managed Linux/kubeadm clusters and admissionregistration objects. For managed Kubernetes, certain control-plane flags and configs cannot be edited directly by customers; use the version information, policies, and tools supported by your provider.

## 2. Three Independent Sources of Change to Check

| Change Category | What Can Happen | Risk |
| --- | --- | --- |
| **Feature gates** | Transition Alpha → Beta → GA, flip defaults, lock on/off, or remove the gate. | Components adopt new behavior even with unchanged workload manifests; two components may lack matching support. |
| **Default changes** | Defaults for API fields, admission/plugins, kubelet, scheduler, network/storage, or controllers change. | Resources omitting a field get new behavior when created/updated; runtime config differs from assumptions based on source YAML. |
| **API and webhook compatibility** | API versions stop being served, schema/validation changes, webhooks fail to match resources/versions or mishandle AdmissionReview. | `apply` fails, requests are rejected, or webhooks stall API write paths. |

These changes interact. A feature reaching GA can bring new defaults; a webhook using `matchPolicy: Equivalent` may receive an object converted by the API server into an equivalent version; a webhook using `failurePolicy: Fail` can cause widespread request failures if the webhook Service is unready after an upgrade.

**Never assume every Beta feature gate is enabled, every GA gate remains configurable, or a default value stays constant across releases.** Check the feature-gate docs, release notes, API deprecation guide, and configurations for the **exact source and target versions**.

## 3. Profiling Current Versions and State

Before making changes, record the versions of the control plane, kubelets, and components affecting workloads.

~~~bash
# From a machine with kubectl and appropriate read permissions
kubectl version
kubectl get nodes -o wide
kubectl get nodes -o jsonpath='{range .items[*]}{.metadata.name}{"  "}{.status.nodeInfo.kubeletVersion}{"  "}{.status.nodeInfo.containerRuntimeVersion}{"\n"}{end}'
kubectl get --raw='/readyz?verbose'
kubectl api-versions
kubectl api-resources -o wide
~~~

`kubectl version` shows client/server versions if the server is reachable. `kubectl get nodes` reports the kubelet version per node. `kubectl api-versions` and `kubectl api-resources` show **currently served APIs**, not a list of all enabled feature gates.

In a kubeadm cluster, with authorized access to each control-plane node, you can **read** how components are launched:

~~~bash
# Example on a control-plane node running static Pods
sudo grep -n -- '--feature-gates' /etc/kubernetes/manifests/kube-apiserver.yaml
sudo grep -n -- '--feature-gates' /etc/kubernetes/manifests/kube-controller-manager.yaml
sudo grep -n -- '--feature-gates' /etc/kubernetes/manifests/kube-scheduler.yaml

# Example on a worker node running systemd kubelet
sudo systemctl cat kubelet
sudo grep -n -A 15 'featureGates:' /var/lib/kubelet/config.yaml
~~~

If `grep` returns nothing, **that does not mean gates are off**: a component may use **version defaults**, a different config file, systemd arguments, or provider-managed configuration. The `--feature-gates` flag does not exist identically across all components/versions. Do not arbitrarily add or edit `--feature-gates` in static Pods: kubelet will immediately restart the control-plane component when the manifest changes.

For consistent reporting, keep a table like the template below (the gate names below are placeholders to fill in from target-version documentation, **not real gate names**):

| Component | Feature/Behavior to Check | Current Source | Target Version Status | Action |
| --- | --- | --- | --- | --- |
| API server | `<API_GATE_NAME>` | Actual config + version defaults | Default, stage, and whether gate remains configurable? | Test related requests/APIs. |
| Controller manager | `<CONTROLLER_GATE_NAME>` | Flags/config + release notes | Does controller reconciliation change? | Canary on representative resources. |
| Scheduler | `<SCHEDULER_GATE_NAME>` | Scheduler profile and config | Does filter/score/default behavior change? | Check Pod placement. |
| Kubelet | `<KUBELET_GATE_NAME>` | Per-node KubeletConfiguration | Compatible with new API server? | Test one node in canary wave. |
| External add-on/controller | Feature used by CNI/CSI/ingress/operator | Add-on version, manifests, CRDs | Supports target Kubernetes? | Schedule add-on upgrade in right order. |

## 4. Understanding Feature Gate Lifecycle and Version Skew Risks

Feature gates generally let you toggle a feature during development. **Alpha**, **Beta**, and **Stable/GA** indicate maturity; default on/off status and gate removal timing still require checking the **feature-gate reference** for the exact release.

- **Alpha:** usually off by default; APIs/behavior may change and are unsuitable for production without explicit evaluation.
- **Beta:** higher stability, yet behavior/defaults can still change; do not assume every Beta gate is enabled.
- **GA/Stable:** functionality is stable under release policy, yet the **gate option itself** may be locked or removed in later releases.
- **Removed gate:** keeping an obsolete flag can prevent the process from **starting** due to an unrecognized gate name; remove outdated flags per target-version guidance.

Feature gate status must be evaluated **per component**. A feature may span the API server, kubelet, and controller: enabling it in one place without matching support elsewhere can create inconsistent state or fail to take effect as expected.

**Thought example:** a cluster uses a scheduling feature supported by the API server and scheduler. Upgrading the scheduler to a release with a new default while keeping an incompatible old config can alter Pod placement. You must inspect version skew docs, config schemas, and test representative Pods, rather than relying only on `kubectl get nodes`.

### 4.1. Checking Version Skew Compatibility Before Planning

Kubernetes components do not have to run the exact same version during an upgrade, yet **only specific version differences are supported**. From the target version's official docs, verify:

1. Valid minor-version upgrade paths and upgrade order for control plane/kubelet/kubectl.
2. Permitted skew for kube-apiserver, kube-controller-manager, kube-scheduler, kubelet, and kube-proxy.
3. Constraints when multiple API servers behind a load balancer run **different versions** during a rolling upgrade.
4. Compatibility of CNI, CSI, CoreDNS, ingress controllers, operators, CRDs, admission webhooks, and user-installed components.

**Do not extrapolate support from a generic "+1 minor" rule of thumb**: version skew policy has per-component details and HA topology rules. Nor should you upgrade components out of order simply because newer container images exist.

## 5. Default Changes: Inspect Post-Admission Behavior, Not Just Source YAML

A manifest stored in Git may omit many fields and rely on server-side defaulting, mutating admission, or controller/node defaults. Upon upgrade, omitted fields may receive different values or handling, especially for **newly created or updated objects**.

Examples of areas to audit:

| Area | Questions to Check | Evidence |
| --- | --- | --- |
| API object defaulting | What do omitted fields default to now? Has validation tightened? | Release notes, API schema, server dry-run, and post-create manifest. |
| Scheduler | Have scoring profiles/plugins, topology spread, taint/toleration, or resource requests changed behavior? | Actual scheduler config; Pod placement in canary. |
| Kubelet/runtime | Have KubeletConfiguration, eviction thresholds, cgroup driver, or resource management defaults changed? | Config from sample node and kubelet/runtime logs. |
| Admission / Pod security | Which admission controllers and policies are enabled? Do upgraded rules/policies block legacy workloads? | Admission configs, audit events, dry-run; check specific resources. |
| Networking / storage | Do CNI, CSI, StorageClass, and related plugins have new defaults? | Compatible add-on version, test Pod/PVC creation. |
| API deprecation | Are active GVKs still served? | API discovery, deprecated API audit/metrics, manifest/Helm/Operator templates. |

Notice the distinction between **fields absent from the manifest sent to the API**, **fields defaulted when persisted in etcd**, and the **final runtime values used by controllers/nodes**. Inspect both `kubectl get -o yaml` after creating a test object and the actual behavior of controllers.

### 5.1. Checking API Versions and Resource Write Behavior

~~~bash
# API resources actually served
kubectl api-versions
kubectl api-resources --api-group=apps -o wide
kubectl explain deployment.spec.strategy

# Check whether manifests pass API validation/admission
kubectl -n upgrade-check apply --dry-run=server -f manifests/smoke-deployment.yaml

# Inspect a persisted object after actual creation/update
kubectl -n upgrade-check get deployment smoke-deployment -o yaml
~~~

The two commands in namespace `upgrade-check` only apply if the **test namespace and manifest already exist**. `--dry-run=server` does not persist the resource, yet the request passes through authentication, authorization, defaulting, and admission; webhooks must handle dry-run properly. The final `get` command is used only after the test object has actually been created in an authorized environment.

Some clusters emit metrics such as **`apiserver_requested_deprecated_apis`** to detect calls to old APIs. Verify metric availability, access permissions, and observability retention; **never treat an absent metric as proof that no client calls old APIs**. Combine audit logs, API discovery, and template scanning across Helm/Kustomize/Operators.

### 5.2. Making Important Defaults Explicit in Configuration

When behavior matters to SLOs, consider **explicitly declaring** supported API fields: for example `Deployment.spec.strategy`, `readinessProbe`, `resources.requests`, `terminationGracePeriodSeconds`, `PodDisruptionBudget`, `StorageClass`, or selectors. Being explicit eases change review, yet **does not prevent all runtime behavior changes**; you still must test on the target Kubernetes and add-on versions.

## 6. Admission Webhooks Are a Sensitive Point During Upgrades

Admission webhooks are HTTP(S) endpoints called by the API server to validate or mutate matching requests. The two main kinds:

- **MutatingAdmissionWebhook** can modify the submitted object, typically before subsequent validation steps.
- **ValidatingAdmissionWebhook** can allow or deny based on policy without mutating the object in the mutating-webhook sense.

Admission runs for matching operations such as `CREATE`, `UPDATE`, `DELETE`, and `CONNECT` when rules match; **`GET`/`LIST`/`WATCH` do not go through admission webhooks**. Hence `kubectl get` succeeding does not prove `kubectl apply` will succeed.

A webhook can fail in the following categories:

| Category | Common Failure | Symptom |
| --- | --- | --- |
| **Webhook registration API** | Using an admissionregistration resource version no longer served; missing required fields. | `kubectl apply` of WebhookConfiguration fails, validation errors. |
| **AdmissionReview** | Server does not support the version chosen by API server; response has wrong `uid` or structure. | Webhook call fails or API server rejects response. |
| **Matching / conversion** | Rules miss resource, subresource, operation, or version; webhook assumes a single GVK. | Policy is skipped or handler errors when request carries another GVK. |
| **TLS / Service** | Incorrect CA, mismatched SAN, service lacks ready endpoints, wrong port/path. | `x509`, connection refused, no endpoints, timeout. |
| **Availability / latency** | Webhook crashes, is overloaded, dependency hangs, request times out. | Create/update slows down or fails according to `failurePolicy`. |
| **Business logic** | Handler mishandles nil/optional fields, new defaults, unknown fields, dry-run, PATCH-like updates, or deletes. | Legitimate workloads wrongly rejected, webhook 5xx, unintended policy behavior. |

### 6.1. Key WebhookConfiguration Fields

| Field | Meaning | Pre-Upgrade Check |
| --- | --- | --- |
| WebhookConfiguration `apiVersion` | API used to register the object. | Does the target still serve this version? Use the supported stable version. |
| `admissionReviewVersions` | `AdmissionReview` versions understood by the webhook server. | Is there at least one version shared with target API server and actually supported by the handler? |
| `rules` | Operations, groups, versions, resources, scope. | Does it match the right GVR/subresource, including versions during transition? |
| `matchPolicy` | `Exact` vs `Equivalent` when matching equivalent versions. | Test converted objects; do not assume all CRD versions are trivially equivalent/convertible. |
| `namespaceSelector` / `objectSelector` | Filter webhook scope. | Could it accidentally block system namespaces or miss unlabeled objects? |
| `clientConfig.service` / `url` | Where the API server calls the webhook. | Network path from API server to webhook, DNS, Service port/path, and TLS. |
| `clientConfig.caBundle` | CA used to verify server TLS when applicable. | CA unexpired/valid trust chain, cert SAN matches endpoint name. |
| `timeoutSeconds` | Wait timeout per webhook call. | Keep short based on measured latency to avoid slowing down all admission. |
| `failurePolicy` | `Fail` blocks request on call error/timeout; `Ignore` skips webhook call error. | Choose per security risk and availability requirement; test missing endpoint. |
| `sideEffects` | Declares external side effects, governing dry-run participation. | Design side-effect-free or adhere to `NoneOnDryRun`. |
| `reinvocationPolicy` (mutating) | Allows re-invoking mutating webhook when other webhooks modify the object. | Handler must be idempotent; test ordering/reinvocation. |

With `failurePolicy: Ignore`, the API server **can bypass a webhook call failure**, yet does not bypass an **explicit denial** returned by the webhook. With `failurePolicy: Fail`, a broken critical webhook can block all matching requests for the duration of the outage. This is an explicit trade-off to document under organizational policy; **never blindly flip everything to `Ignore` just to speed up an upgrade**.

### 6.2. Illustrative Validating Webhook Registration Manifest

The example below is a **sample for reading and discussion**, and cannot be applied directly without the corresponding Service, TLS certificate, CA bundle, and `AdmissionReview` handler:

~~~yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingWebhookConfiguration
metadata:
  name: workload-policy.example.internal
webhooks:
  - name: deployment.workload-policy.example.internal
    admissionReviewVersions: ["v1"]
    sideEffects: None
    timeoutSeconds: 3
    failurePolicy: Fail
    matchPolicy: Equivalent
    namespaceSelector:
      matchLabels:
        policy.example.internal/enforce: "true"
    rules:
      - operations: ["CREATE", "UPDATE"]
        apiGroups: ["apps"]
        apiVersions: ["v1"]
        resources: ["deployments"]
        scope: "Namespaced"
    clientConfig:
      service:
        namespace: policy-system
        name: workload-policy
        path: /validate
        port: 443
      caBundle: "REPLACE_WITH_BASE64_ENCODED_CA_CERT"
~~~

The config above intentionally targets only Deployments in namespaces labeled `policy.example.internal/enforce=true`. The goal is to bound blast radius for testing; verify who is authorized to edit namespace labels, since labels control policy enforcement.

The webhook server must return an `AdmissionReview` response of the matching version, with `response.uid` **equal to the incoming call's `request.uid`**. Illustrative response shape for an allowed request:

~~~json
{
  "apiVersion": "admission.k8s.io/v1",
  "kind": "AdmissionReview",
  "response": {
    "uid": "REQUEST_UID_FROM_THE_CALL",
    "allowed": true
  }
}
~~~

This illustrates structure only; a real server must parse the request, evaluate policy, handle errors, and ensure proper `Content-Type`, HTTP status, TLS, and response formatting. Mutating webhooks must also verify JSONPatch format, `patchType`, idempotency, and API-version-specific fields.

### 6.3. Easily Overlooked Scenarios

1. **Converted versions:** a webhook registered with `matchPolicy: Equivalent` may be called when a client uses an equivalent API version; the object sent to the webhook may be converted by the API server to match the rule's version. Webhook code must not assume the original request's field layout or GVK is immutable. Inspect `request.kind`, `request.resource`, `request.requestKind`, and `request.requestResource` where present.
2. **CRD conversion webhooks:** this is the **CRD version conversion** mechanism, distinct from **admission webhooks**; yet it likewise depends on an HTTPS Service, CA, and version contract. If a CRD has multiple served/storage versions, check conversion and storage migration per separate guidance.
3. **Dry-run:** the API server only supports dry-run for webhooks declaring compatible side effects; `sideEffects: None` or `NoneOnDryRun` carry specific semantics. Do not declare `None` if code still writes to external systems during request checks.
4. **Delete requests:** `DELETE` may supply `oldObject` in AdmissionReview; webhooks should not assume a new object is always present.
5. **Service and TLS after rolling updates:** a new API server may call a webhook while its Service lacks Ready endpoints or right as cert SANs change; test the path from **API server to webhook**, not just from application Pods to the Service.
6. **Webhook calling back into the API server:** improper dependencies can create a deadlock: admitting resources needed to spin up the webhook Pod itself goes through the unavailable webhook. Design matching scope/namespace exclusions and bootstrap paths to avoid blocking self-recovery.
7. **System resources:** broad policies matching `CREATE/UPDATE` on Pods, EndpointSlices, or core resources can break cluster recovery if the webhook goes down. Scope rules intentionally and test failure modes in a non-production environment.

## 7. Checking Webhook Compatibility Before Upgrading

### 7.1. Inventorying WebhookConfigurations

~~~bash
kubectl get validatingwebhookconfigurations
kubectl get mutatingwebhookconfigurations
kubectl get validatingwebhookconfigurations -o yaml
kubectl get mutatingwebhookconfigurations -o yaml

# Inspect a specific configuration
kubectl describe validatingwebhookconfiguration workload-policy.example.internal

# Inspect served registration APIs
kubectl api-resources --api-group=admissionregistration.k8s.io -o wide
~~~

When extracting configurations for review or sharing, scrub sensitive data and internal environment details. `caBundle` holds public CA certificates, yet Service names, internal URLs, DNS names, and policy logic may still be controlled operational data.

For each webhook, document:

- **Owner/runbook:** who maintains the service, impact when unavailable, contact during upgrades?
- **Contract:** supported GVKs, operations, API versions, AdmissionReview versions, conversion, and dry-run?
- **Network/TLS:** Service/URL, endpoints, port, path, SAN, CA bundle, and cert expiration.
- **SLO:** replicas, readiness, resource requests, PDB, p95/p99 latency, timeout, and failurePolicy.
- **Blast radius:** namespaceSelector/objectSelector/rules/matchPolicy, cluster/system objects matched.
- **Release:** does the webhook/operator version declare compatibility with the target Kubernetes release?

### 7.2. Checking Service and Endpoint Health

~~~bash
# Substitute namespace, service, deployment for the actual webhook
kubectl -n policy-system get deployment workload-policy
kubectl -n policy-system get service workload-policy
kubectl -n policy-system get endpointslices -l kubernetes.io/service-name=workload-policy
kubectl -n policy-system get pods -l app=workload-policy -o wide
kubectl -n policy-system logs deployment/workload-policy --since=20m
kubectl -n policy-system describe deployment workload-policy
~~~

These commands apply only if the webhook is deployed like the example. `EndpointSlice` has endpoints only when selectors and Pod/port readiness match; a webhook can also run outside the cluster via `clientConfig.url`. `kubectl logs` shows server behavior, yet you also need API server audit/metrics to measure actual admission request volume and failure rates.

### 7.3. Dry-Run and Real Request Testing

Use a practice namespace with labels matching the policy, safe manifests, and authorized permissions:

~~~bash
# Create a test namespace in an authorized environment
kubectl create namespace upgrade-check
kubectl label namespace upgrade-check policy.example.internal/enforce=true

# Test the request without persisting the Deployment to etcd
kubectl -n upgrade-check apply --dry-run=server -f manifests/smoke-deployment.yaml

# Observe results, webhook logs, and relevant audit/metrics
kubectl -n policy-system logs deployment/workload-policy --since=5m
~~~

`manifests/smoke-deployment.yaml` must exist beforehand; creating namespaces and labeling **mutates the cluster**, so run only in permitted lab clusters/namespaces. The webhook must return the outcome defined by policy. `--dry-run=server` **does not prove the webhook handles load, keeps enough endpoints during an upgrade, or verifies all side effects**.

Test at least these cases:

| Test Case | Expected Outcome |
| --- | --- |
| Valid `CREATE` request in matching namespace | Allowed, no TLS/parse errors; webhook invoked properly. |
| Policy-violating request | Denied with a clear, stable reason. |
| `UPDATE` on an existing Deployment | Handler processes newObject/oldObject correctly; does not reject newly defaulted fields. |
| Namespace not matching selector | Policy not applied unintentionally by webhook. |
| `--dry-run=server` | No invalid side effects; request handled as declared. |
| Target-supported API version or schema | Webhook handles conversion/version consistently without skipping rules. |
| Webhook Service down or timed out in test env | `Fail` or `Ignore` produces designed behavior and triggers alerts. |
| Increased load, webhook rolling update | Admission latency and error rate remain within targets. |

## 8. Canary Upgrade Plan and Stop Conditions

A safe upgrade should have a **baseline**, canary scope, and stop criteria before changing a production control plane.

### Phase A — Pre-Upgrade Verification

1. Lock source/target versions, version skew support, release notes, API removals, feature gate lifecycles, and add-on compatibility matrices.
2. Snapshot current gate/default settings and WebhookConfigurations; identify workloads sensitive to admission, networking, scheduling, or storage.
3. Verify etcd backup/restore per cluster runbook, control plane recovery plan, and how to revert webhook/operator configurations.
4. Test in an environment with production-like workloads/CRDs/webhooks; store evidence of `dry-run`, controlled create/update/delete, and webhook Service unavailability tests.
5. Prepare dashboards: API request error/latency, webhook denial audits, admission duration/rejections, etcd, scheduling, Pending/Ready Pods, and app SLOs.

### Phase B — Supported Upgrade Execution

- Upgrade the control plane using the **official distribution/kubeadm/provider workflow**, preserving etcd quorum and HA API paths.
- Coordinate add-ons and webhook controllers per vendor compatibility matrices; for components requiring pre-upgrade updates, complete them before changing the API server.
- Canary one node/workload group within valid version skew; use `cordon/drain` respecting PodDisruptionBudgets and capacity where applicable.
- Observe the canary long enough to cover both routine traffic and rare operations like deploys, scaling, cert rotation, and CRD create/delete.
- Expand the upgrade only when errors, latency, and admission behavior remain within acceptable thresholds.

**Never treat all nodes showing `Ready` in `kubectl get nodes` as the sole completion criterion.** Verify **permitted API writes**, webhooks, and real workload reconciliation.

### Phase C — Post-Upgrade Verification

~~~bash
kubectl version
kubectl get nodes -o wide
kubectl get --raw='/readyz?verbose'
kubectl get validatingwebhookconfigurations
kubectl get mutatingwebhookconfigurations
kubectl get deployment -A
kubectl get pods -A --field-selector=status.phase=Pending
kubectl get events -A --sort-by=.lastTimestamp
~~~

Additionally, re-run **server dry-run and create/update/delete** checks within authorized scope; observe at least one Deployment rollout reaching readiness, one workload exercising critical CNI/CSI/CRDs, admission health, and API errors. Compare results directly against the captured baseline.

### Suggested Stop / Response Criteria

| Signal | Meaning | Response |
| --- | --- | --- |
| API `readyz` fails or `5xx` errors spike | Control plane unstable; possibly etcd/TLS/API component issue. | Halt expansion, isolate component/endpoint, and recover per runbook. |
| `failed calling webhook` increases after upgrade | Webhook Service, TLS, timeout, or AdmissionReview mismatch. | Inspect WebhookConfiguration, endpoints, webhook logs, TLS, and version handlers. |
| Unusual spike in `Forbidden` or policy denials | RBAC/admission/default behavior changed. | Cross-check identity, matching rules, policies, and actual API objects. |
| Canary Pods Pending/NotReady | Scheduling, runtime, CNI/CSI, or Pod-creation admission issue. | `describe pod`, events, kubelet/CNI/CSI logs, compare with baseline. |
| API fails when webhook temporarily drops | Failure policy and high availability do not meet targets. | Halt upgrade; restore webhook, adjust policy only with approval. |

## 9. Post-Upgrade Webhook Troubleshooting

**Scenario:** after upgrading the API server, `kubectl get deployments` works, yet `kubectl apply -f deployment.yaml` returns:

~~~text
Error from server (InternalError): failed calling webhook ...
~~~

Do not assume "the Deployment is broken" or hastily flip `failurePolicy: Ignore`. Troubleshooting steps:

1. **Capture the full sanitized error** along with operation, namespace, resource, and timestamp. Watch for keywords like `x509`, `connection refused`, `context deadline exceeded`, `no endpoints available`, or `invalid AdmissionReview`.
2. **Identify the matching WebhookConfiguration**: `rules`, `matchPolicy`, selectors, `admissionReviewVersions`, `failurePolicy`, `timeoutSeconds`, `clientConfig`.
3. **Inspect Service and endpoints**: are webhook Pods Ready? Are Service port/path right? Do CA bundle and server cert SANs match? Can the API server route to the Service?
4. **Read webhook logs and audit**: did the request reach the handler? Could it parse version, GVK, and object? Were there crashes, timeouts, 5xx responses, or explicit policy denials?
5. **Reproduce with server dry-run** on a non-sensitive resource; test CREATE and UPDATE if appropriate. Compare with pre-upgrade behavior.
6. **Controlled recovery**: fix certificate/Service/handler config or deploy a compatible webhook release. If temporary blast-radius reduction is needed, alter selectors/failurePolicy only after security review and approval.

Notes:

- Switching to `failurePolicy: Ignore` can **let unvetted requests slip past policy checks**, creating a clear security control gap. This is an explicit operational risk decision.
- If a webhook fails due to an upgrade issue, **rolling back the webhook/operator version or restoring compatible config** is often more practical than downgrading the API server.
- **Downgrading Kubernetes** is frequently unsupported or strictly constrained; never plan on a "full cluster rollback" without a verified, supported procedure.
- If a webhook blocks even the resources required to fix the webhook itself, follow a prepared, audited, tightly scoped break-glass procedure.
- Re-check workload deployments and resources that failed while requests were blocked; Kubernetes does not automatically retry rejected `apply` calls.

## 10. Hands-On Exercise: Compatibility Changes Before a Minor Upgrade

**Hypothetical context:** a cluster runs a validating webhook for `apps/v1 Deployments` in namespaces labeled `policy.example.internal/enforce=true`. The webhook runs 2 replicas with `failurePolicy: Fail` and a 3-second timeout. The team plans to upgrade the control plane and an operator that depends on the admission webhook.

Learners receive three observations:

- Operations discovers a **feature gate** set manually via flag, yet target-version docs state that option will no longer be configurable.
- Several Git manifests omit a field whose **default** changes in the target version.
- The webhook uses an HTTPS Service, yet its handler was only tested on `CREATE` and assumes every AdmissionReview has a new object; there are no tests for `UPDATE`, `DELETE`, or dry-run.

**Tasks:**

1. Fill in a table of **component / gate / source state / target default / compatibility / action** from the release docs of the assigned Kubernetes versions.
2. Use API discovery to list served versions, locate missing fields in sample manifests, and write pre-/post-upgrade server dry-run test cases.
3. Audit the WebhookConfiguration: which operations do rules match; are `admissionReviewVersions`, `sideEffects`, timeout/failurePolicy, and TLS Service valid?
4. Add test cases for webhook unavailable, handler receiving `UPDATE`, valid response `uid`, near-expiring TLS certificate, and non-matching namespace selector.
5. Propose measurable **stop conditions** (e.g., Deployment creation failure rate above threshold, API admission latency spike, webhook endpoints unready); write a controlled webhook recovery runbook.

**Pass criteria:** explain why the obsolete gate must be removed from config, why changed defaults must be explicit or compatibility-tested, and why the webhook must honor the target API server contract. Learners must provide empirical test evidence rather than claiming "the new version is compatible."

## 11. Final Pre-Completion Verification Checklist

| Question | Minimum Evidence |
| --- | --- |
| Valid upgrade path and version skew selected? | Version-specific support docs, per-component and add-on plans. |
| Feature gates audited per component? | Source/target table: stage, default, gate configurability, dependencies. |
| Significant default changes audited? | Manifest/Config comparisons, dry-run, and behavior tests on target version. |
| Any removed/deprecated API versions still in use? | API discovery, audit/metrics, template scans, and active clients/operators. |
| Webhook registrations still valid? | WebhookConfiguration accepted by target API server; matching rules/versions. |
| AdmissionReview handlers compatible? | Tests for v1 request/response, uid, conversion, update/delete, dry-run, mutations if any. |
| TLS and API server → webhook network stable? | Valid CA/SAN/endpoints, Service Ready, measured latency/timeouts. |
| Failure policy and timeouts tested? | Webhook-down test matches security policy and availability requirements. |
| HA, capacity, and PDBs in place for webhook? | Distributed replicas, resources, readiness-gated rollouts, sufficient headroom. |
| Response plan ready if admission fails? | Runbook with owner, logs/audit, stop triggers, and recovery path. |
| Real workloads tested after upgrade? | Canary create/update/delete, rollouts, networking/storage/CRDs, SLOs vs. baseline. |

**Key takeaway:** upgrading Kubernetes means verifying a **behavioral contract** across multiple component versions. Read feature gates per component for the exact release, verify default changes on real objects and runtimes, and test webhooks on both **happy paths and failure paths**. A cluster is stable only when the API performs desired writes, admission enforces policy accurately, and workloads continue meeting availability goals after the change.
