# Integrating Apply or Deployment Tools into Pipelines with Least Privilege

## 1. Why Must a Deployment Pipeline Be Treated as a Privileged Principal?

In Kubernetes, a CI/CD pipeline does more than copy YAML files. When running `kubectl apply`, `helm upgrade`, or triggering a GitOps controller to sync manifests, the system submits changes to the **desired state** at the API server. Controllers then create Pods, update Deployments, wire Services, provision volumes, and run workloads as declared. Consequently, pipeline credentials become a high-impact entry point into the cluster.

A common mistake is handing a `cluster-admin` kubeconfig to CI runners "to make deployment easy." If a runner, repository, dependency, or token is compromised, an attacker can modify resources outside the application's scope, read Secrets, or alter security policies. Even granting `patch deployments` in a single namespace demands scrutiny: anyone holding that permission can modify a Pod template to run arbitrary images or attach a different ServiceAccount within that namespace unless additional policies block it.

**Lesson goal:** design a flow from Git/CI to Kubernetes where identity, namespace, resource types, and verbs are scoped strictly to actual needs; validate manifests before applying; observe rollouts and recover from errors; and record audit evidence of who deployed which change.

Running example: the team owning `shop-web` needs to update a Deployment in namespace `shop-prod`. The pipeline must not modify RBAC, Secrets, CRDs, or cluster-wide resources. An in-cluster runner uses ServiceAccount `deploy-bot` in namespace `ci-agents`; an out-of-cluster pipeline can use an equivalent short-lived identity model via an authentication mechanism configured by the organization.

## 2. Separating Components in the Deployment Path

~~~mermaid
flowchart LR
    A["Git: source code and manifests"] -->|"Pull request / review"| B["CI: build, test, scan"]
    B --> C["Artifact registry: image digest"]
    B --> D["Deploy job: short-lived auth"]
    D -->|"API requests per RBAC"| E["Kubernetes API server"]
    E -->|"Admission / policy"| F["Desired state"]
    F --> G["Deployment controller / scheduler / kubelet"]
    G --> H["New Pods Ready and serving traffic"]
    E --> I["Audit, events, rollout status"]
~~~

Responsibilities should be separated:

| Principal | Appropriate Responsibilities | Permissions Never Granted by Default |
| --- | --- | --- |
| **Build job** | Test, build, sign, and push images/artifacts. | Credentials accessing the production Kubernetes API. |
| **Manifest validation job** | Render Helm/Kustomize, check schemas/policies, preview diffs. | Cluster mutation rights; server dry-runs need only minimal-privilege identities if used. |
| **Deploy job** | Apply approved application manifests to target namespace. | `cluster-admin`, editing CRDs, Namespaces, RoleBindings, or unrelated Secrets. |
| **Kubernetes workload** | Serve business logic once deployed. | Sharing the pipeline's ServiceAccount; mounting API tokens when not needed. |
| **Platform bootstrap job** | Install CRDs, controllers, namespaces, RBAC, admission, CSI/CNI. | Running with the same credentials or frequency as routine app deploys. |
| **GitOps controller** | Sync objects from designated repo/revision. | Automatic cluster-wide admin rights simply for being GitOps. |

In multi-environment pipelines, separate **staging** and **production** with distinct identities, namespaces or clusters, secrets/credentials, approval gates, and access policies. Never share one powerful credential across all environments.

## 3. Designing Permissions from "Required Operations"

Before writing a Role, list the **API groups, resources, verbs, and namespaces** each step genuinely requires. For example, a pipeline updating only Deployment `shop-web`:

| Pipeline Operation | API Resource | Typically Required Permissions |
| --- | --- | --- |
| Read Deployment before diffing | `apps/deployments` | `get` |
| Create Deployment initially | `apps/deployments` | `create` |
| `kubectl apply --server-side` on existing Deployment | `apps/deployments` | `patch` |
| `kubectl rollout status deployment/shop-web` | `apps/deployments` | `get`, `watch` (possibly `list` depending on tool) |
| Inspect Pods during diagnostics | `core/pods` | `get`, `list`, `watch` (per policy) |
| Update ConfigMap or Service if included in manifests | `core/configmaps`, `core/services` | `get`, `create`, `patch`, and needed read verbs |
| `helm upgrade` chart containing CRDs, RBAC, Secrets | Multiple resource types | **Cannot be treated as deployment-only**; audit every rendered manifest |

Deployment tools may invoke extra verbs like `update`, `delete`, `watch`, or auxiliary resources depending on command flags, client versions, and charts. Verify permissions by testing the actual job in a non-prod environment rather than guessing and granting wildcard `*`.

**RBAC has no deny rules.** Effective permissions are the union of every RoleBinding/ClusterRoleBinding matching the identity, including groups it belongs to. A seemingly tight Role fails to restrict an account if a broader binding exists elsewhere.

### 3.1. Do Not Misunderstand `resourceNames`

You can use `resourceNames: ["shop-web"]` to restrict operations like `get` or `patch` on named existing resources. However, **you cannot restrict `create` with `resourceNames`** because create requests target the collection URL without an existing named resource path. `list`/`watch` also carry specific field-selector considerations.

If a pipeline needs to **create** a new Deployment, do not rely on `resourceNames` to guarantee it can only create `shop-web`. Contain risk with dedicated namespaces, admission policies governing names/images/ServiceAccounts/Pod security, and strict controls over who can edit pipeline definitions. Where strictest isolation is required, bootstrap resources via a platform job and grant the deploy job `patch` only on the named resource, testing exact commands.

## 4. Namespace-Scoped RBAC Example for a Deploy Job

Suppose the platform team created namespaces `ci-agents` and `shop-prod`. An in-cluster runner uses ServiceAccount `deploy-bot` in `ci-agents`, while the application Deployment resides in `shop-prod`.

The manifest below is a **one-time platform bootstrap**. It grants permission solely to manage Deployments and read Pod status in the target namespace—never reading Secrets, editing RBAC, or touching other namespaces.

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: deploy-bot
  namespace: ci-agents
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: shop-web-deployer
  namespace: shop-prod
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch", "create", "patch"]
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: shop-web-deployer
  namespace: shop-prod
subjects:
  - kind: ServiceAccount
    name: deploy-bot
    namespace: ci-agents
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: shop-web-deployer
~~~

Key takeaways:

- The RoleBinding lives in **`shop-prod`**, scoping Role permissions strictly to namespaced resources there even though the subject ServiceAccount lives in `ci-agents`.
- `create` allows creating **Deployments of any name** inside `shop-prod`. If strict single-name enforcement is needed, pair with an admission policy or bootstrap the Deployment first and grant `patch` with `resourceNames`.
- `get/list/watch pods` is useful only if the job inspects Pods; omit it if the job only checks `rollout status` without Pod diagnostics.
- **No `update deployments/status` permission:** status is written by controllers; pipelines only declare `spec`.
- **No permissions on `secrets`, `roles`, `rolebindings`, `serviceaccounts`, or `namespaces`.** A pipeline must never be able to escalate or rewrite its own permissions.
- This is API-level control only. Modifying a Pod template can execute code inside the namespace and access volumes/tokens mounted into Pods. Add policies blocking privileged Pods, untrusted images, and overly powerful ServiceAccounts.

If the runner runs outside the cluster, this ServiceAccount does not automatically provide "OIDC login" for the runner. Configure an external authentication mechanism supported by the cluster, or use an authorized broker issuing **short-lived, identity-bound** credentials per job; never share long-lived tokens in environment variables across pipelines.

## 5. Separating Deployment Identity from Workload Runtime Identity

A Deployment involves **two distinct identity concepts**:

1. **Deployer identity:** sends `apply` requests to the API server and is authorized by RBAC for those API calls.
2. **Pod ServiceAccount:** set by `spec.template.spec.serviceAccountName`, defining permissions containers can exercise at runtime.

Example Deployment explicitly declaring its separate runtime identity:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-web
  namespace: shop-prod
  labels:
    app: shop-web
spec:
  replicas: 3
  minReadySeconds: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: shop-web
  template:
    metadata:
      labels:
        app: shop-web
    spec:
      serviceAccountName: shop-runtime
      automountServiceAccountToken: false
      containers:
        - name: web
          image: registry.example.com/shop-web@sha256:REPLACE_WITH_VALID_DIGEST
          ports:
            - containerPort: 8080
              name: http
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              memory: 512Mi
~~~

**This template requires completion**: replace the placeholder digest with a valid SHA-256 digest of a built image; the real app must implement `/ready`. ServiceAccount `shop-runtime` must be bootstrapped by platform before Pod creation. If the app does not call the Kubernetes API, `automountServiceAccountToken: false` avoids mounting unnecessary API tokens. If workload identity, CSI secrets, or integrations require a token, configure projected tokens per actual requirements rather than disabling unconditionally.

**Granting `patch deployments` does not prevent a deployer from changing `serviceAccountName` in the Pod template.** If any overly privileged ServiceAccount exists in the namespace, a compromised deployer might attempt to attach it. Restrict every ServiceAccount in the namespace and enforce Pod/namespace admission policies governing `serviceAccountName`, privilege escalation, `hostPath`/`hostNetwork`, `securityContext`, image sources, and Secret volumes where needed.

## 6. Short-Lived Credentials and How Runners Connect to the Cluster

A job cannot apply manifests unless the API server **authenticates** it. Authentication design is just as critical as RBAC Roles.

| Model | How It Works | What to Verify |
| --- | --- | --- |
| **In-cluster runner Pod** | Pod uses a dedicated ServiceAccount; projected token mounted per workload config. | Job runs under right SA, token audience/TTL scoped, runner nodes isolated, namespace RBAC exact. |
| **Out-of-cluster runner with identity federation** | CI obtains short-lived identity from IdP/OIDC; cluster auth or broker maps claims to allowed user/group/SA. | Issuer, audience, subject, repo/branch/env claims, lifetime, TLS; cluster API must explicitly trust this flow. |
| **Managed cluster IAM integration** | CI assumes short-lived cloud IAM role and connects via cloud provider identity mapping. | Cloud role, mapping to Kubernetes principal, network endpoint, no excess cloud permissions. |
| **TokenRequest broker** | Trusted component mints time-bounded ServiceAccount tokens scoped to a specific job. | Only broker can request tokens, TTL/audience/bound objects enforced, auditing and revocation supported. |
| **Static client cert / kubeconfig** | Credentials stored and rotated in CI secrets. | Copy/leak risk, rotation burden, revocation lag; use only when short-lived options are unavailable. |

Not every cluster automatically trusts OIDC JWTs from arbitrary CI providers. Compatible **authentication configuration** or a dedicated broker/identity integration is required; you cannot drop an arbitrary JWT into `KUBECONFIG` and expect Kubernetes to accept it.

Operational principles:

- Store credentials in pipeline secret stores with minimal access, preferring **per-job** tokens that expire promptly after execution.
- Never print raw kubeconfigs, Bearer tokens, private keys, or `kubectl config view --raw` into logs or artifacts.
- Avoid `--insecure-skip-tls-verify`; configure API endpoint CA certificates and SANs accurately.
- Restrict runner network reachability to production; isolate trusted runners from pipelines executing code from unreviewed pull requests.
- Protect workflow definitions, production environment settings, approvals, branches, and artifacts; short-lived tokens help little if anyone can trigger a production job.
- Audit the actual identity seen by the API server, not just the CI job name in build logs. When runners share a ServiceAccount, bind CI run metadata securely for traceability rather than relying on spoofable self-reported labels.

## 7. Steps in a Secure Deployment Pipeline

Reference pipeline:

~~~mermaid
flowchart TD
    A["Commit / pull request"] --> B["Test, SAST, build image"]
    B --> C["Sign/pin digest, emit manifest artifact"]
    C --> D["Schema + policy + render validation"]
    D --> E["Production approval / release gate"]
    E --> F["Obtain short-lived identity and verify target"]
    F --> G["Server dry-run and diff"]
    G --> H["Apply or Helm/GitOps sync"]
    H --> I["Wait for rollout, smoke test, measure SLOs"]
    I --> J{"Criteria met?"}
    J -->|"Yes"| K["Record audit & release metadata"]
    J -->|"No"| L["Halt rollout, investigate or roll back"]
~~~

### 7.1. Validate Early in CI, Never Treat Lint as Cluster Proof

Checks before touching production:

1. **Build and test** the application; push images to a registry whose write credentials are separate from Kubernetes permissions.
2. **Pin image digests** or immutable artifact IDs; record commit SHA, version, SBOM, and signatures as required.
3. **Render manifests** via `kubectl kustomize`, `helm template`, or equivalent using target environment values. Inspect the **final output**, since charts/overlays can emit unexpected resources.
4. **Validate schemas and policies** with tools aligned to the target Kubernetes API; check Pod Security, resource requests, liveness/readiness probes, image policies, namespaces, RBAC edits, plaintext Secrets, and deprecated APIs.
5. **Inspect diffs** and require review for high-impact changes: elevated permissions, resource deletions, Service selector edits, PVCs, HPAs, Ingresses, PDBs, and replica changes.

**Client-side dry-run** or offline rendering checks only syntax/schemas known to the client; it does not execute target API server admission. **Server-side dry-run** reaches the API server and needs matching permissions, yet still does not prove images pull, Pods schedule, PVCs bind, or rollouts meet SLOs.

### 7.2. Locking Down the Deployment Target

Inside the deploy job, explicitly verify:

- **Cluster endpoint / context:** confirmed production vs. staging, valid CA.
- **Namespace:** exact release target; never let scripts fall back to `default`.
- **Artifact:** image digest and manifest revision originate from an approved build, never mutable tags from unverified sources.
- **Identity:** effective RBAC matches least privilege; verify disallowed operations remain denied.
- **Concurrency lock:** prevent two concurrent jobs from applying competing revisions to the same Deployment via CI environment locks/concurrency controls.

If using `kubectl` with pre-configured contexts, always pass explicit `--context` and `--namespace`. For in-cluster runners using in-cluster credentials, there may be no named context in kubeconfig; verify the API server and namespace via appropriate checks instead of failing on a nonexistent `current-context`.

## 8. Bash Example for a Deploy Job Using Server-Side Apply

This example assumes the job already holds a **valid short-lived kubeconfig**, cluster-compatible `kubectl`, `manifests/shop-web-deployment.yaml` emitted by the build job, and context `shop-prod-deployer`. External runners already have TLS/API reachability configured; the script **does not provision credentials**.

~~~bash
#!/usr/bin/env bash
set -euo pipefail

EXPECTED_CONTEXT="shop-prod-deployer"
TARGET_NAMESPACE="shop-prod"
MANIFEST="manifests/shop-web-deployment.yaml"
FIELD_MANAGER="ci-shop-web"

# Confirm context and namespace; specify target explicitly in every command.
current_context="$(kubectl config current-context)"
test "$current_context" = "$EXPECTED_CONTEXT"
test "$(kubectl --context="$EXPECTED_CONTEXT" -n "$TARGET_NAMESPACE" auth can-i get deployments.apps)" = "yes"
test "$(kubectl --context="$EXPECTED_CONTEXT" -n "$TARGET_NAMESPACE" auth can-i create deployments.apps)" = "yes"
test "$(kubectl --context="$EXPECTED_CONTEXT" -n "$TARGET_NAMESPACE" auth can-i patch deployments.apps)" = "yes"

# Server-side dry-run: validates API/admission without persisting objects.
kubectl --context="$EXPECTED_CONTEXT" -n "$TARGET_NAMESPACE" \
  apply --server-side --dry-run=server --field-manager="$FIELD_MANAGER" \
  -f "$MANIFEST"

# kubectl diff: exit 1 indicates differences exist, not an infrastructure failure.
set +e
kubectl --context="$EXPECTED_CONTEXT" -n "$TARGET_NAMESPACE" \
  diff --server-side --field-manager="$FIELD_MANAGER" -f "$MANIFEST"
diff_rc=$?
set -e
if [ "$diff_rc" -gt 1 ]; then
  echo "Diff failed with code $diff_rc" >&2
  exit "$diff_rc"
fi

# Apply verified manifest; never force-overwrite another manager silently.
kubectl --context="$EXPECTED_CONTEXT" -n "$TARGET_NAMESPACE" \
  apply --server-side --field-manager="$FIELD_MANAGER" -f "$MANIFEST"

# Wait for Deployment controller to make updated replicas available.
kubectl --context="$EXPECTED_CONTEXT" -n "$TARGET_NAMESPACE" \
  rollout status deployment/shop-web --timeout=5m
~~~

**Script notes:**

- This is a **Bash** example, not PowerShell. `set -euo pipefail` and explicit handling of `diff_rc=1` prevent pipelines from aborting on legitimate diffs.
- `kubectl auth can-i` prints "yes/no"; the script uses `test` to **fail immediately if not `yes`**. Never treat a command merely printing `no` as a passing check.
- Client versions vary in flag support across `kubectl diff/apply`; verify `kubectl diff --help` and `kubectl apply --help` for your pinned version, especially server-side/field-manager flags.
- `kubectl apply --server-side` uses **Server-Side Apply (SSA)** and field ownership. If another manager owns a conflicting field, apply returns `409 Conflict`; inspect who owns the field, fix the declarative source, or coordinate handover. **Never blindly add `--force-conflicts`** in automated jobs.
- `rollout status` confirms controller rollout criteria, not end-to-end smoke tests across Service/Ingress, data checks, or error/latency metrics.
- In this example, the manifest declares `metadata.namespace: shop-prod`. For multi-resource files, verify namespaces across all manifests: `-n` will not prevent a resource carrying a different `metadata.namespace` from targeting the wrong namespace if RBAC allowed it. CI should reject namespace mismatches early.

**Add negative checks verifying dangerous permissions are denied**, while ensuring API endpoints are allowlisted and artifacts immutable. For example:

~~~bash
set -euo pipefail
TARGET_CONTEXT="shop-prod-deployer"
TARGET_NS="shop-prod"

for action in get create patch; do
  allowed="$(kubectl --context="$TARGET_CONTEXT" -n "$TARGET_NS" \
    auth can-i "$action" deployments.apps)"
  test "$allowed" = "yes" || {
    echo "Missing $action deployments.apps in $TARGET_NS" >&2
    exit 1
  }
done

# Dangerous permissions must be absent on the deploy identity itself:
test "$(kubectl --context="$TARGET_CONTEXT" -n "$TARGET_NS" \
  auth can-i get secrets)" = "no"
test "$(kubectl --context="$TARGET_CONTEXT" -n "$TARGET_NS" \
  auth can-i create rolebindings.rbac.authorization.k8s.io)" = "no"
~~~

These queries check permissions **of the credential actually running the job**. Using `--as` to impersonate another ServiceAccount requires `impersonate` rights, which should not be granted to a deploy pipeline solely for testing.

## 9. How Server-Side Apply, Helm, and GitOps Differ

Three common mechanisms turn manifests into desired state. Pick one primary manager per object to avoid cross-tool overwrites.

| Approach | Mechanism | Permission and Operational Notes |
| --- | --- | --- |
| **`kubectl apply --server-side`** | API server merges fields by field manager and `managedFields`. | Needs verbs for applied resources; resolve manager conflicts deliberately without casual `--force-conflicts`. |
| **Helm** | Chart + values produce manifests; `helm upgrade --install` tracks release revisions. | Needs permissions for **every rendered resource**, including Secrets/ServiceAccounts/Roles/CRDs; review `helm template` first. |
| **GitOps** (Argo CD / Flux) | In-cluster controller watches Git/OCI revisions and reconciles drift. | Humans triggering sync may only need GitOps API access, yet the **controller's ServiceAccount** still needs scoped RBAC per resource/namespace. |

### 9.1. Helm Requires Auditing Full Rendered Output

Rendering an application chart:

~~~bash
helm template shop-web ./charts/shop-web   --namespace shop-prod   -f values/production.yaml
~~~

Rendering does not touch the cluster, yet may reveal Secrets, RBAC, or cluster-scoped resources. Never grant deploy-job permissions based on `helm upgrade` alone without inspecting output. If a chart embeds CRDs requiring pre-install or special upgrade steps, separate a controlled platform job from the app deploy job.

`helm upgrade --install shop-web ... --wait --timeout 5m` waits for resources per Helm semantics. `--atomic` (where supported) rolls back failed upgrades and cleans up failed installs, yet **never reverts out-of-cluster changes, database migrations, or persisted data**. Maintain independent recovery plans.

### 9.2. GitOps Also Requires Least-Privilege RBAC

GitOps is not automatically secure merely because the cluster pulls from Git. A controller holding `cluster-admin` remains exposed if source repositories, revisions, or controller configs are compromised.

Essential safeguards:

- Restrict which repositories, branches/tags/digests, and target clusters/namespaces an Application/Kustomization may manage.
- Grant the reconciler ServiceAccount only required groups/resources/verbs, separating platform and application scopes.
- Protect changes to `Application`, `AppProject`, `Kustomization`, Git sources, and sync policies; govern who can alter destinations or source repos.
- Alert on drift and failed reconciliations, log synced revisions, and monitor Deployment health and SLOs beyond controller status.
- Never let manual `kubectl apply` and GitOps simultaneously manage the same fields without ownership rules; reconcile hotfixes back to Git and resolve field-manager conflicts.

## 10. What Makes "Least Privilege" Actually Effective?

### 10.1. RBAC Is Necessary, Not Sufficient

Kubernetes RBAC restricts **API verbs and resources**. It alone cannot guarantee every Pod created by a deployer is safe. For instance, an identity holding `create deployments` could attempt to launch untrusted images, attach existing ServiceAccounts or Secrets, or request host access unless admission blocks it.

Defense-in-depth layers include:

- **Dedicated namespaces** isolating workloads and data by trust level.
- **Pod Security Admission** and admission policies blocking privileged containers, host namespaces/volumes, Linux capabilities, `allowPrivilegeEscalation`, and unsafe specs.
- **Image and ServiceAccount rules** per namespace/team: allowed registries, digests/signatures where needed, minimal runtime accounts.
- **NetworkPolicy** and egress controls matching actual CNI enforcement to block sensitive endpoints; do not assume NetworkPolicy blocks every `hostNetwork` or cloud metadata path in all clusters.
- **Secret managers / workload identity** with separate authorization; prevent workloads from reading all Secrets in a namespace automatically.
- **ResourceQuota, LimitRange, and resource policies** preventing runaway pipeline workloads from exhausting nodes.
- **Admission webhooks / ValidatingAdmissionPolicy** designed for high availability so broken hooks do not block cluster bootstrap.

Practical rule: permission to deploy into a namespace effectively means permission to **execute workloads inside that namespace**. Design the namespace's trust boundary, Secrets, and ServiceAccounts accordingly.

### 10.2. Never Grant Sensitive Privileges to Application Pipelines

Verbs and resources requiring strict protection:

| Permission | Why Sensitive |
| --- | --- |
| `cluster-admin`, `*` across resources | Allows broad reading and mutation cluster-wide. |
| `create/patch rolebindings`, `clusterrolebindings` | Can expand privileges through role bindings if system conditions permit. |
| `escalate`, `bind`, `impersonate` | Directly enables privilege escalation or acting as another identity. |
| `get/list/watch secrets` | Can read credentials belonging to other apps/services. |
| `create serviceaccounts/token` | Can mint tokens impersonating ServiceAccounts. |
| `pods/exec`, `pods/attach` | Can access running processes and in-memory/mounted data inside Pods. |
| `pods/portforward` | Can open tunnels directly to internal services. |
| `delete` or `patch` on Storage/PVCs, CRDs, admission webhooks | Can cause data loss or weaken policies across multiple apps. |

Built-in RBAC includes escalation checks on Role/Binding operations, yet does not make workload-write access harmless. When a pipeline only applies a Deployment, never grant write access to Secrets, ServiceAccounts, RoleBindings, or CRDs out of convenience.

## 11. Testing Permissions with Allowed and Denied Scenarios

Effective permission tests cover both **operations that must succeed** and **operations that must be denied**. Run tests as the exact identity the deploy job uses; testing as an admin yields misleading confidence.

~~~bash
# Permissions required in shop-prod
kubectl -n shop-prod auth can-i get deployments.apps
kubectl -n shop-prod auth can-i create deployments.apps
kubectl -n shop-prod auth can-i patch deployments.apps
kubectl -n shop-prod auth can-i watch deployments.apps

# Permissions that must be absent
kubectl -n shop-prod auth can-i get secrets
kubectl -n shop-prod auth can-i create rolebindings.rbac.authorization.k8s.io
kubectl -n shop-prod auth can-i delete deployments.apps
kubectl -n team-payments auth can-i patch deployments.apps
kubectl auth can-i create clusterroles.rbac.authorization.k8s.io
~~~

Expected output with the sample Role: `yes` for the first group; `no` for the second, **assuming no extra bindings grant broader access**. `auth can-i` only checks permissions without mutating objects. `kubectl auth can-i --list` gives an overview but does not replace explicit per-verb/resource/namespace checks.

Extend testing through API admission:

1. Apply a valid Deployment in the permitted namespace: **succeeds**.
2. Apply a Deployment violating policy (e.g., privileged container): **rejected** with explicit reason.
3. Apply a Deployment in another namespace: **Forbidden** by RBAC.
4. Apply a RoleBinding or Secret: **Forbidden** by RBAC.
5. Apply a manifest referencing a disallowed ServiceAccount/image: **blocked** by admission policy.
6. Run rollout and smoke tests with an allowed app: **Pods Ready, Service serving, metrics stable**.

Never test denied operations against real production data resources. Use harmless test manifests in non-prod environments or appropriate server-side dry-runs.

## 12. Rollout, Monitoring, and Recovery When Pipelines Fail

### 12.1. Distinguishing Deploy Errors from Workload Errors

| Symptom | Layer to Inspect | Priority Action |
| --- | --- | --- |
| `Unauthorized` (401) | Authentication | Expired token, OIDC issuer/audience mismatch, wrong kubeconfig. |
| `Forbidden` (403) | RBAC / admission authorization | Identity, verbs, namespace, RoleBinding; never blindly grant `cluster-admin`. |
| `no matches for kind` | API discovery / CRD | Resource API not installed or GVK/version no longer served. |
| `admission webhook ... failed` | Admission / webhook | Service endpoints, TLS, CA, timeout, webhook policy and logs. |
| `field manager conflict` | SSA ownership | Inspect field owner, Git source, and ownership handover plan. |
| `ImagePullBackOff` | Registry / credentials / network | Verify digest/image exists, `imagePullSecret`/identity, node egress. |
| Pod `Pending` | Scheduler / quota / storage | Requests, node capacity, taints/affinity, PVCs, quotas. |
| Deployment not `Available` | Readiness / startup / runtime | Probes, app logs, `minReadySeconds`, `maxSurge`/`maxUnavailable`, node resources. |
| Rollout succeeds yet HTTP 5xx rises | Application / traffic | Smoke tests, canary, SLOs, dependencies, Gateway/Service routing. |

Observation commands:

~~~bash
kubectl -n shop-prod get deployment shop-web
kubectl -n shop-prod rollout status deployment/shop-web --timeout=5m
kubectl -n shop-prod get pods -l app=shop-web -o wide
kubectl -n shop-prod get events --sort-by=.lastTimestamp
~~~

The last command requires read access to `events` or related resources if executed by `deploy-bot`; the minimal Role above omits `events`. Delegate deeper diagnostics to a dedicated on-call identity rather than inflating the manifest-apply job's privileges.

### 12.2. Recovering from the Declarative Source

In Git-centric workflows, the most auditable recovery path is **reverting the commit or re-selecting a known-good artifact revision**, then running the standard controlled pipeline. `kubectl rollout undo deployment/shop-web` can help when revision history remains and `patch` is permitted, though cluster-only changes risk being overwritten on the next pipeline/GitOps sync. Always synchronize recovery back to Git/source of truth.

No automated rollback undoes database migrations, processed queue messages, or out-of-cluster side effects. Stateful applications need backward compatibility, backups, and dedicated data checks.

**Completion criteria:** API accepts valid manifest, Deployment is Available, smoke tests through Service/Ingress and SLOs pass, no unintended drift exists, and audit logs capture accurate identity and revision.

## 13. Releasing with Evidence and Traceability

A minimal release record should capture:

| Field | Example |
| --- | --- |
| Repository / commit | `shop-web`, approved commit SHA |
| Image | Immutable digest of built/tested artifact |
| Manifest source | Overlay/chart path and version/values checksum |
| Cluster / namespace | Verified cluster identifier/context, `shop-prod` |
| Identity | Actual principal/ServiceAccount observed by API server |
| CI run | Job ID, CI approver, timestamp |
| Action | `apply --server-side` or Helm/GitOps sync and revision |
| Outcome | Reviewed diff, rollout, smoke test, SLO metrics |
| Recovery | Last known-good revision and rollback runbook |

Kubernetes audit events can log request user, verb, resource, namespace, and response per audit policy. Link CI, registry, Git history, and cluster audit logs by revision/identity without ever leaking tokens or Secret payloads into release records. If runners share a ServiceAccount, bind CI run identifiers via trusted mechanisms rather than spoofable self-declared labels.

In regulated or high-risk environments, enforce production approvals, signed commits/artifacts, artifact attestations, image policies, change windows, and monitored break-glass access. Tune controls to risk; the baseline remains **deployers hold only permissions required by approved manifests**.

## 14. Lab Exercise: Shrinking Permissions of a Pipeline Using `cluster-admin`

**Context:** an existing pipeline uses a shared `cluster-admin` kubeconfig. In reality, each release only updates `Deployment/shop-web` in `shop-prod`, monitors rollout status, and sends external smoke tests. Occasionally the team updates `ConfigMap/shop-settings`; it never needs to edit Secrets or RBAC.

**Tasks:**

1. **Inventory manifests** actually applied: render the chart/Kustomize output and classify resources by API group, namespace, and verbs.
2. **Create a dedicated identity** for the deploy job; pick short-lived credentials or in-cluster projected ServiceAccount tokens supported by the cluster.
3. **Author Role/RoleBinding** scoped strictly to `deployments` and (if needed) `configmaps` in `shop-prod`; separate namespace/SA/RoleBinding bootstrap to platform.
4. **Test requests:** applying allowed Deployment/ConfigMap succeeds; reading Secrets, creating RoleBindings, and patching Deployments in other namespaces are rejected. Test Pod policies rejecting privileged containers.
5. **Update deploy script:** validate context/namespace, assert `can-i`, run server dry-run/diff, apply, check `rollout status`, run smoke tests; use image digests and a stable field manager.
6. **Handle a failed deployment:** simulate an unpullable image or failing readiness probe, gather events/logs using a separate on-call identity, revert the revision through the pipeline, and reconcile Git with live state.

**Evaluation criteria:** learner proves valid requests succeed, over-privileged requests are rejected by the API, no credentials appear in CI logs, post-rollout health is measured, and reverting to a known-good revision works cleanly.

**Extension scenario:** the team wants to add `ServiceAccount`, `Secret`, `ClusterRole`, and `CRD` into the same Helm chart. Do not blindly add `*` to the Role; separate platform/CRD charts, clarify owners and scopes, verify actual permission needs, and establish separate approval workflows for elevated privileges.

## 15. Operational Implementation Checklist

- [ ] Rendered manifests/charts validated for API versions, namespaces, and resource types.
- [ ] Images/artifacts tested and pinned by digest or equivalent immutability policy.
- [ ] Build jobs have zero access to production Kubernetes credentials.
- [ ] Deploy jobs use dedicated identities, short-lived credentials, and verified API/TLS endpoints.
- [ ] RBAC is namespace-scoped with minimal verbs/resources; no extra bindings silently widen access.
- [ ] Both positive (`yes`) and negative (`no`) `can-i` checks verified using the real deploy identity.
- [ ] Admission / Pod Security policies guard Pod templates, ServiceAccounts, images, and Secrets/volumes.
- [ ] Platform manages namespaces, RBAC, CRDs, admission, and cluster-scoped resources separately from app deploys.
- [ ] Pipeline validates target/context/namespace and checks drift against approved releases.
- [ ] Server-side dry-run, diff, stable field manager, and controlled conflict handling are in place.
- [ ] Pipeline verifies rollout, smoke tests, SLOs, and abort conditions.
- [ ] Source of truth, audit linking commit/digest/identity/CI run, and recovery plans exist.
- [ ] Runners, workflows, Git branches, approvals, and secret stores are protected commensurate with production risk.
- [ ] `--force-conflicts`, `kubectl apply --prune`, or broad delete permissions are never used as shortcuts without impact evaluation.

**Key takeaway:** integrating deployment tools into a pipeline establishes a **privileged path for mutating desired state**. Safe design starts from concrete rendered manifests, derives minimal verbs/resources/namespaces, assigns short-lived identities, verifies both allowed and denied actions, and confirms rollouts via application signals. Kubernetes RBAC is the starting line; admission policies, identity separation, Git source protection, and tested recovery turn **least privilege** into operational reality.
