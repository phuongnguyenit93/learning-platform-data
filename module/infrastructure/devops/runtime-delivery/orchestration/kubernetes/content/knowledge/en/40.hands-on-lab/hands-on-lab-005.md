# Configuring Least-Privilege RBAC, Pod Security, and NetworkPolicy

**Lab objective:** deploy a small HTTP application in a test namespace, grant a ServiceAccount **read permission to only one specific ConfigMap**, enforce the `restricted` Pod Security standard, and allow only the `frontend` Pod to connect to the `backend` Pod on port `8080`. Afterward, **verify both allowed and denied actions**, inspect evidence in the Kubernetes API, and test network boundaries rather than merely checking `Running` status.

This lab belongs to the **Hands-on Lab** chapter of module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`. The module covers Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling under desired-state management and secure operations. This lab connects three complementary control layers: **RBAC governs actions on the Kubernetes API; Pod Security Admission governs Pod privileges at admission time; NetworkPolicy governs Pod-to-Pod network traffic**. None of the three replaces the other two.

> **Safety Scope:** Practice only on a dedicated lab cluster where you have permission to create namespaces and namespaced resources. All names, images, ports, and endpoints are examples; never apply them to namespaces holding real workloads. Commands use Bash/POSIX shell syntax and must target the test Kubernetes context. Do not modify other repositories or modules while following this guide.

## 1. Target Outcomes and Verification Tests

After the lab, you must be able to demonstrate:

| Control | Subject | **Allowed** behavior | **Denied** behavior |
| --- | --- | --- | --- |
| **RBAC** | ServiceAccount `frontend-sa` | `get` ConfigMap `lab-public-settings` in `sec-lab` | `get` Secrets, update Deployments, or read other ConfigMaps |
| **Pod Security Admission** | Namespace `sec-lab` labeled `enforce=restricted` | Non-root Pods, no privilege escalation, dropped capabilities, `RuntimeDefault` seccomp | `privileged` Pods or Pods missing required security context fields |
| **NetworkPolicy ingress** | Pod `backend` | Receive TCP `8080` from Pods with `role=frontend` | Receive traffic from Pods with `role=outsider` |
| **NetworkPolicy egress** | Pod `frontend` | Send to `backend` Pods on port `8080`; DNS allowed separately if supported by environment | Arbitrary connections to other Pods/destinations outside the policy |

Negative tests are **part of acceptance**: if `outsider` can reach `backend`, the lab fails even if both frontend and backend return HTTP responses. Likewise, if impersonating `frontend-sa` returns `yes` for `get secrets`, investigate pre-existing RoleBindings/ClusterRoleBindings beyond the resources you created.

### Target Network Diagram

```mermaid
flowchart LR
  subgraph NS[Namespace sec-lab: restricted Pod Security]
    F[frontend Pod\nrole=frontend]
    O[outsider Pod\nrole=outsider]
    S[Service backend:8080]
    B[backend Pod\napp=backend]
    F -->|Allow TCP 8080| S
    S --> B
    O -.->|Blocked TCP 8080| B
    F -->|Allow DNS 53 if matching DNS Pods| D[CoreDNS]
  end
  R[ServiceAccount frontend-sa] -.RBAC: only get 1 ConfigMap.-> A[Kubernetes API]
```

The path `frontend → Service backend → backend Pod` requires **both egress from frontend and ingress into backend** to be allowed. NetworkPolicy uses an additive allow-list model: multiple policies selecting the same Pod **union their allowed traffic**, with no deny-overrides priority order like traditional firewalls. If an existing policy in the namespace already grants broader access, this lab cannot demonstrate denial as designed.

## 2. Preparation and Prerequisite Checks

You need a test cluster supporting `networking.k8s.io/v1` NetworkPolicy, running a **CNI that enforces NetworkPolicy**, and an API server with **Pod Security Admission** enabled. Kubernetes `PodSecurityPolicy` (PSP) **was removed in Kubernetes v1.25**; this lab uses **Pod Security Standards / Pod Security Admission** and does not use legacy PSP. If the cluster runs additional engines such as Kyverno or Gatekeeper, admission behavior may be even stricter than shown.

Required tools and permissions: authenticated `kubectl`, permission to create namespaces or an admin-prepared test namespace, permissions to create Deployments/Services/Roles/RoleBindings/NetworkPolicies, `get/describe` permissions, and `pods/exec` to run tests. The operator also needs **impersonate** permission on ServiceAccounts to run `kubectl auth can-i --as=...`; otherwise, have an authorized administrator run that check.

```bash
# Replace with your actual TEST CLUSTER context.
CTX=lab-cluster
NS=sec-lab

kubectl config get-contexts
kubectl --context "$CTX" cluster-info
kubectl --context "$CTX" version
kubectl --context "$CTX" get nodes -o wide

# Check operator permissions before creating resources.
kubectl --context "$CTX" auth can-i create namespaces
kubectl --context "$CTX" auth can-i create networkpolicies -n "$NS"
```

The second `can-i` check may require the namespace to exist first to evaluate cluster policy accurately; if it does not exist yet, re-check **after creating the namespace**. A `kubectl` context is an arbitrary local label, so beyond printing its name, verify the API endpoint, cloud account/project, or cluster ID via administrative channels. **Avoid** setting global `kubectl config use-context` when you can pass `--context` per command.

### Pre-Lab Environment Checklist

| Question | Reason |
| --- | --- |
| Does namespace `sec-lab` already exist? | Do not overwrite or delete namespaces you did not create; if it exists, pick a new name and update YAML/commands consistently |
| Does the CNI enforce NetworkPolicy? | The API server still accepts NetworkPolicy objects even when the data plane **does not enforce them**; deny tests reveal this |
| Does the cluster enable Pod Security Admission? | Adding labels without the admission plugin enabled lets non-compliant Pods pass |
| Can the cluster pull `busybox:1.36.1`? | Blocked registry pulls cause `ImagePullBackOff`, which must not be blamed on RBAC/NetworkPolicy |
| Where is cluster DNS located? | CoreDNS/NodeLocal DNSCache labels may differ; adjust the lab's DNS policy to match |
| Are extra system policies or a service mesh active? | Istio/Cilium policies, firewalls, mTLS, or admission policies can alter test results |

Choose a **completely fresh namespace** for the lab. If a namespace already holds other NetworkPolicies, policies added in this lab cannot revoke permissions granted by existing ones: move to a clean test namespace rather than deleting someone else's policies.

## 3. Creating a Namespace with `restricted` Pod Security Admission

Save the following YAML as `00-namespace.yaml` on your lab machine:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: sec-lab
  labels:
    purpose: security-hands-on-lab
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
```

```bash
kubectl --context "$CTX" get namespace "$NS"
# Only create the namespace if NotFound is returned and you confirmed this is a test cluster.
kubectl --context "$CTX" apply -f 00-namespace.yaml
kubectl --context "$CTX" get namespace "$NS" --show-labels
```

`enforce` **rejects** Pod creations/updates violating the configured standard, `warn` emits warnings for violating requests, and `audit` attaches annotations to audit events where enabled. `restricted` is one level of Pod Security Standards; `privileged` and `baseline` are less restrictive. Setting `latest` tracks the server's version, meaning checks can change across cluster upgrades. In production, **pin the policy version** after testing against the target Kubernetes release rather than letting `latest` shift uncontrollably.

Pod Security Admission **does not automatically mutate `securityContext`** to fix Pods; it only validates. Nor does it guarantee comprehensive security: `restricted` does not replace RBAC, NetworkPolicy, registry controls, image signing, secret management, or egress filtering.

## 4. Creating ServiceAccounts and RBAC to Read Only One ConfigMap

We separate application identities from administrative identities. `frontend-sa` receives permission to read only one non-sensitive ConfigMap; `backend-sa` gets no dedicated RoleBinding, and sample Pods **do not mount API tokens** since the lab HTTP process does not call the Kubernetes API. The RBAC Role is still defined so **effective permissions can be tested via impersonation**.

Save the following YAML as `10-identity-rbac.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: lab-public-settings
  namespace: sec-lab
data:
  greeting: "Hello from sec-lab"
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: frontend-sa
  namespace: sec-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: backend-sa
  namespace: sec-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: public-config-reader
  namespace: sec-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["lab-public-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: frontend-public-config
  namespace: sec-lab
subjects:
  - kind: ServiceAccount
    name: frontend-sa
    namespace: sec-lab
roleRef:
  kind: Role
  name: public-config-reader
  apiGroup: rbac.authorization.k8s.io
```

```bash
kubectl --context "$CTX" apply -f 10-identity-rbac.yaml
kubectl --context "$CTX" -n "$NS" get sa,role,rolebinding
kubectl --context "$CTX" -n "$NS" describe role public-config-reader
kubectl --context "$CTX" -n "$NS" describe rolebinding frontend-public-config
```

**Why only `get`?** A service needing only `lab-public-settings` does not need `list/watch` across all ConfigMaps in the namespace, let alone access to `secrets`, `pods/exec`, `deployments`, or `cluster-admin`. `resourceNames` constrains object names for verbs like `get`; `list/watch` operations have field-selector requirements to support `resourceNames` and are not granted here.

**RBAC permissions are additive**, with no `deny` rule to override a broader ClusterRoleBinding targeting the same ServiceAccount. If later tests show `frontend-sa` can read Secrets, check other bindings in scope; editing this Role **will not revoke** those other bindings.

### Testing Allowed and Denied Permissions

```bash
# --as commands require the caller to have impersonate permissions.
SA="system:serviceaccount:sec-lab:frontend-sa"

# Expected yes: read the named ConfigMap.
kubectl --context "$CTX" auth can-i get configmap/lab-public-settings \
  -n "$NS" --as="$SA"

# Expected no: another ConfigMap in the same namespace.
kubectl --context "$CTX" auth can-i get configmap/other-settings \
  -n "$NS" --as="$SA"

# Expected no: no permission to read Secrets or update Deployments.
kubectl --context "$CTX" auth can-i get secrets \
  -n "$NS" --as="$SA"
kubectl --context "$CTX" auth can-i update deployments.apps \
  -n "$NS" --as="$SA"
```

`kubectl auth can-i` queries the authorizer for **permissions granted to the impersonated identity**, not whether an app successfully authenticates with a real token. If the operator lacks `impersonate` permission, it returns `Forbidden`; **do not mistake the tester's impersonation error for a `no` answer on the ServiceAccount**. Avoid dumping bearer tokens to stdout/logs merely to prove a RoleBinding works. When a workload genuinely needs API access, use short-lived projected ServiceAccount tokens with minimal RBAC and appropriate audience/expiration settings.

## 5. Deploying Three Pods Compliant with `restricted` Pod Security

We need one backend HTTP server, one allowed client, and one disallowed client. For clear network visibility, use `busybox:1.36.1` in the lab because it provides `httpd`, `sh`, and `wget`. If your organization mandates a private registry, switch to a vetted internal image and confirm the tools inside support the example commands.

Save the following YAML as `20-workloads.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backend
  namespace: sec-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: backend
  template:
    metadata:
      labels:
        app: backend
        role: backend
    spec:
      serviceAccountName: backend-sa
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: backend
          image: busybox:1.36.1
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo 'sec-lab backend OK' > /site/index.html
              exec httpd -f -p 8080 -h /site
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              cpu: 200m
              memory: 96Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: site
              mountPath: /site
      volumes:
        - name: site
          emptyDir: {}
---
apiVersion: v1
kind: Service
metadata:
  name: backend
  namespace: sec-lab
spec:
  type: ClusterIP
  selector:
    app: backend
  ports:
    - name: http
      port: 8080
      targetPort: http
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: frontend
  namespace: sec-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: frontend
  template:
    metadata:
      labels:
        app: frontend
        role: frontend
    spec:
      serviceAccountName: frontend-sa
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: frontend
          image: busybox:1.36.1
          command: ["/bin/sh", "-c"]
          args: ["sleep 36000"]
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: outsider
  namespace: sec-lab
  labels:
    role: outsider
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: outsider
      image: busybox:1.36.1
      command: ["/bin/sh", "-c"]
      args: ["sleep 36000"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

**Design notes:** containers run with non-`0` UIDs, `runAsNonRoot: true`, seccomp `RuntimeDefault`, `allowPrivilegeEscalation: false`, and `drop: ["ALL"]`; HTTP port `8080` requires no privileged port binding. `readOnlyRootFilesystem` is an extra hardening measure, **not strictly required by every `restricted` profile check**. `emptyDir` lets the server write its sample file without writing to the root filesystem; `fsGroup` helps ensure write access on the volume for the specified group. On clusters with custom organizational policies, check volume ownership and image requirements.

```bash
kubectl --context "$CTX" apply --dry-run=server -f 20-workloads.yaml
kubectl --context "$CTX" apply -f 20-workloads.yaml

kubectl --context "$CTX" -n "$NS" rollout status deploy/backend --timeout=120s
kubectl --context "$CTX" -n "$NS" rollout status deploy/frontend --timeout=120s
kubectl --context "$CTX" -n "$NS" wait --for=condition=Ready pod/outsider --timeout=120s
kubectl --context "$CTX" -n "$NS" get pods -o wide --show-labels
kubectl --context "$CTX" -n "$NS" get svc,endpointslice
```

If Pods hit `ImagePullBackOff`, check registry connectivity/image name rather than blaming NetworkPolicy. If `backend` hits `CrashLoopBackOff`, inspect logs, `/site` write permissions, and the `httpd` command. If Pods are rejected upon creation, inspect Pod Security Admission warnings and security context fields. Bring all three Pods to Ready before measuring network connectivity.

### Measuring Baseline Before Applying NetworkPolicy

```bash
# From frontend: expected to return "sec-lab backend OK".
kubectl --context "$CTX" -n "$NS" exec deploy/frontend -- \
  wget -qO- -T 3 http://backend:8080

# From outsider: also succeeds before blocking policies exist in the namespace.
kubectl --context "$CTX" -n "$NS" exec outsider -- \
  wget -qO- -T 3 http://backend:8080
```

A baseline separates app/Service/DNS misconfigurations from effects introduced by policies added later. If connectivity already fails **before** NetworkPolicy, inspect Service selector/EndpointSlice, CoreDNS, kube-proxy or equivalent dataplane, listener `8080`, other security policies, and node health—do not blame default-deny prematurely.

## 6. Configuring Default-Deny NetworkPolicy

NetworkPolicy applies only to selected Pods and directions listed in `policyTypes`. We use `podSelector: {}` to select **all Pods in namespace `sec-lab`**, and then explicitly enable only required flows via separate policies.

Save as `30-default-deny.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: sec-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

```bash
kubectl --context "$CTX" apply -f 30-default-deny.yaml
kubectl --context "$CTX" -n "$NS" get networkpolicy

# After the policy, both commands are expected to FAIL to connect.
# wget may exit non-zero due to timeout or DNS resolution failure.
kubectl --context "$CTX" -n "$NS" exec deploy/frontend -- \
  wget -qO- -T 3 http://backend:8080
kubectl --context "$CTX" -n "$NS" exec outsider -- \
  wget -qO- -T 3 http://backend:8080
```

**Important note:** default-deny egress typically blocks DNS as well, so a `bad address` error or DNS timeout alone does not prove TCP to the backend is blocked. At this stage, grab the **backend Pod IP** via `kubectl get pods -o wide` and test `http://<backend-pod-ip>:8080` directly from `frontend`/`outsider` in the lab; if IP traffic still succeeds, check whether the CNI actually enforces NetworkPolicy.

NetworkPolicy is not a blanket firewall for all traffic types: depending on the CNI and setup, node-to-Pod traffic, `hostNetwork`, NodeLocal DNSCache, or specific dataplane paths behave differently. Do not assume every address in the cluster is blocked merely because `default-deny-all` was created.

## 7. Opening Only the `frontend → backend` and DNS Paths

We split the allow rules into three policies for clarity during review: one for **backend ingress**, one for **frontend egress to backend**, and one for **frontend DNS egress**.

Save as `40-allow-minimum.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-backend-from-frontend
  namespace: sec-lab
spec:
  podSelector:
    matchLabels:
      app: backend
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: frontend
      ports:
        - protocol: TCP
          port: 8080
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-backend
  namespace: sec-lab
spec:
  podSelector:
    matchLabels:
      role: frontend
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: backend
      ports:
        - protocol: TCP
          port: 8080
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-dns
  namespace: sec-lab
spec:
  podSelector:
    matchLabels:
      role: frontend
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
```

This is a **namespace-local allow-list**: a standalone `podSelector` inside `from`/`to` selects Pods only within the **same namespace** as the NetworkPolicy. To select Pods in another namespace, pair `namespaceSelector` and `podSelector` properly. In the DNS policy, **both selectors are inside a single `to` list item**, meaning `namespace=kube-system` **AND** `pod label k8s-app=kube-dns`; splitting them into two separate list items creates an **OR** relationship, unintentionally widening scope.

**Adjusting DNS for your cluster:** `k8s-app: kube-dns` is a common label for CoreDNS, though not guaranteed across all clusters. Before applying or if DNS tests fail, inspect CoreDNS/NodeLocal DNSCache setup with appropriate permissions; NodeLocal DNSCache may use link-local IPs that do not match this sample policy. Do not open egress to `0.0.0.0/0` just to make DNS work. Test via Pod IP first to isolate DNS issues from backend ingress/egress rules.

```bash
kubectl --context "$CTX" -n kube-system get pods --show-labels
kubectl --context "$CTX" apply -f 40-allow-minimum.yaml
kubectl --context "$CTX" -n "$NS" get networkpolicy

# Expected success: frontend reaches backend:8080 over HTTP.
kubectl --context "$CTX" -n "$NS" exec deploy/frontend -- \
  wget -qO- -T 3 http://backend:8080

# Expected failure: outsider does not match role=frontend.
kubectl --context "$CTX" -n "$NS" exec outsider -- \
  wget -qO- -T 3 http://backend:8080
```

If `frontend` succeeds and `outsider` fails, the ingress/egress model is verified for that **specific path**. However, you cannot conclude all non-whitelisted egress is blocked across every dataplane from a single check. Add tests targeting another Pod in the namespace or a controlled test endpoint to verify denial intent, and inspect CNI logs/flow records if available.

### Distinguishing Three Failure Cases

| Test | Outcome | What to analyze |
| --- | --- | --- |
| `wget http://backend:8080` from frontend reports `bad address` | DNS failure | Check DNS egress policy, CoreDNS labels/namespace, NodeLocal DNSCache; test Pod IP |
| Direct `backend PodIP:8080` from frontend times out | Likely ingress/egress or dataplane | Check Pod labels, `policyTypes`, ports, listener, CNI implementation |
| Frontend succeeds but outsider also succeeds | Overly broad allow or CNI not enforcing | Check other policies, `outsider` labels, actual namespace, network plugin |

### Why Must Both Ingress and Egress Be Allowed Simultaneously?

If `backend` restricts ingress, opening only **frontend egress** is insufficient. If `frontend` restricts egress, opening only **backend ingress** is likewise insufficient. Return traffic for an allowed connection is normally permitted by connection-tracking (stateful) networking without needing a separate reverse rule. Exact behavior should be confirmed on your cluster's CNI.

## 8. Testing Pod Security Admission: Blocking a Privileged Pod

We create an **unsafe manifest used strictly with server-side dry-run**, without deploying an actual privileged Pod. Save as `50-rejected-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: must-be-rejected
  namespace: sec-lab
spec:
  containers:
    - name: unsafe
      image: busybox:1.36.1
      command: ["sleep", "60"]
      securityContext:
        privileged: true
        runAsNonRoot: false
```

```bash
# Does not create a real Pod: sends a dry-run request to the API server only.
kubectl --context "$CTX" apply --dry-run=server -f 50-rejected-pod.yaml

# Expect the Pod does not exist afterward.
kubectl --context "$CTX" -n "$NS" get pod must-be-rejected
```

**Expected result:** the API server **rejects** the first command with errors tied to Pod Security `restricted`: `privileged=true`, `allowPrivilegeEscalation`, running as root, seccomp/capabilities, and non-compliant fields. Exact wording varies by server version. If the dry-run **is accepted**, do not apply for real; investigate namespace labels, the PodSecurity admission plugin, admission exemptions, and cluster permissions/version. `--dry-run=client` **does not** run the same server-side admission checks as the command above.

### How Does Pod Security Differ from RBAC?

RBAC determines **who can send an API action** such as `create pods` to the Kubernetes API. Pod Security Admission checks **whether the Pod being created meets security standards**, even when the caller is authorized to create Pods. If a user has permission to create Pods yet a `privileged` Pod is rejected by `restricted`, both mechanisms are working together as designed. Conversely, a `restricted`-compliant Pod will still be rejected by RBAC if the identity lacks `create pods` permission; passing Pod Security does not grant Kubernetes API authorization.

## 9. Verifying Actual State and Recording Evidence

A passing lab requires more than valid YAML; you must read runtime state and distinguish **RBAC errors**, **admission errors**, and **networking errors**. Collect the following read-only observations:

```bash
kubectl --context "$CTX" -n "$NS" get sa,role,rolebinding
kubectl --context "$CTX" -n "$NS" get pods -o wide --show-labels
kubectl --context "$CTX" -n "$NS" describe deployment backend
kubectl --context "$CTX" -n "$NS" get svc,endpointslice
kubectl --context "$CTX" -n "$NS" get networkpolicy -o wide
kubectl --context "$CTX" -n "$NS" describe networkpolicy allow-backend-from-frontend
kubectl --context "$CTX" -n "$NS" get events --sort-by=.lastTimestamp
```

With CNIs supporting flow logs/policy tracing, you can inspect which connections were allowed or dropped; metric names, logs, and tools **depend on the provider/CNI** (Calico, Cilium, Antrea, etc.). No single universal `kubectl` command prints all flow logs. Pod Security Admission may write audit annotations for violations depending on audit configuration; without audit log access, errors from `dry-run=server` serve as admission evidence.

### Acceptance Table to Fill In

| ID | Test | Expected | Evidence to record | Status |
| --- | --- | --- | --- | --- |
| T01 | `get configmap/lab-public-settings` as `frontend-sa` | `yes` | `kubectl auth can-i` or authorized equivalent | Not run |
| T02 | `get secrets` as `frontend-sa` | `no` | Authorization output; check other bindings if unexpected | Not run |
| T03 | `update deployments.apps` as `frontend-sa` | `no` | Authorization output | Not run |
| T04 | `backend`/`frontend`/`outsider` Pods admitted and Ready | Succeeds | Pod conditions, `rollout status`, no admission errors | Not run |
| T05 | Privileged Pod via server-side dry-run | Rejected | `restricted` error message, Pod not created | Not run |
| T06 | Before default-deny, `frontend`/`outsider` call `backend` | Succeeds if no other policy blocks | HTTP body or baseline diagnostics | Not run |
| T07 | After default-deny, `frontend`/`outsider` call `backend` PodIP | Fails | Exit status/error, dataplane policy enforced | Not run |
| T08 | After allow-list, `frontend` calls `backend` | Succeeds | `sec-lab backend OK` via Service or PodIP | Not run |
| T09 | After allow-list, `outsider` calls `backend` | Fails | Timeout/drop, not DNS-only | Not run |
| T10 | Check DNS and non-whitelisted flows | Only approved flows work | DNS lookup and environment trace/flow test | Not run |

Never mark `PASS` for a step not actually run. When saving logs/screenshots, **redact tokens, sensitive data, kubeconfig, and Secrets**. Acceptance records should note cluster/namespace, Kubernetes version, CNI, image digests, UTC timestamp, test commands, expected/actual outputs, and operator. The `yes/no` values above are **expectations**, not outputs already observed on a real cluster.

## 10. Controlled Extension Exercises

### Exercise A — Testing a Misspelled RoleBinding Subject

**Scenario:** Change the subject name in a copy of the RoleBinding from `frontend-sa` to `frontend-sa-typo`. Check if `can-i get configmap/lab-public-settings` still returns `yes`. **Expected:** no, assuming the real ServiceAccount has no other bindings granting access. After verifying, restore the RoleBinding from the standard manifest. Do this only in the lab namespace, never on production bindings.

### Exercise B — Testing Pod Labels and Additive NetworkPolicy

**Scenario:** Take a new client Pod labeled `role=outsider`; it is blocked, then consider changing the client's label to `role=frontend`. **Expected:** a Pod carrying the policy-matched label can connect per the rule. **Takeaway:** NetworkPolicy trusts **labels recorded in the API**; if users are allowed to create or edit Pods with label `frontend`, they can gain that network access. Tenant isolation requires combining **RBAC/admission policies restricting sensitive labels, namespace boundaries, and CNI policies**. Never treat Pod labels alone as unforgeable identities.

### Exercise C — Modifying One Direction of NetworkPolicy

**Scenario:** Temporarily delete `allow-frontend-to-backend` in an approved lab namespace while keeping the backend ingress policy. **Expected:** `frontend` loses access to `backend` because default-deny egress remains active. Restore the rule from Git/YAML and re-verify HTTP. Never test this on production where live apps would be disrupted.

### Exercise D — Pod Missing `runAsNonRoot`

**Scenario:** Create a copy of a Pod manifest strictly for `kubectl apply --dry-run=server`, removing `runAsNonRoot` and `runAsUser` while keeping everything else. **Expected:** `restricted` rejects it for lacking non-root settings (depending on version and applicable conditions). Never downgrade the namespace label to `privileged` just to "make it pass."

### Exercise E — Testing DNS Independently of the Dataplane

**Scenario:** `frontend` reaches `backend` via Pod IP, yet `wget http://backend:8080` returns a DNS error. **Expected:** the fault lies in the DNS path or DNS egress policy; check CoreDNS labels/namespaces, `/etc/resolv.conf` resolver addresses, NodeLocal DNSCache, and CNI. Open **only the necessary DNS path** and re-test the Service. Never allow unrestricted egress as a permanent workaround.

## 11. Common Troubleshooting Scenarios

| Symptom | Reasonable hypothesis | Priority inspection step |
| --- | --- | --- |
| Pod rejected with `violates PodSecurity` | Pod fails `restricted` or extra org policy | Check UID, `runAsNonRoot`, `allowPrivilegeEscalation`, seccomp, capabilities, host namespaces, volume types |
| `can-i --as` returns `Forbidden` | Caller lacks impersonate permission | Check actual user permissions, ask admin to run test; do not blame the Role |
| `can-i get secrets` returns `yes` | Another RoleBinding/ClusterRoleBinding grants access | Check bindings targeting the SA/group and platform policies |
| Backend Pod `ImagePullBackOff` | Unreachable registry or wrong image | `describe pod`, imagePullSecret, registry; Pod egress NetworkPolicy does not govern all node image pulls |
| Backend Pod `CrashLoopBackOff` | Shell/`httpd` error, volume write error, OOM | Logs, Pod events, volume mounts, seccomp; do not blame network policy yet |
| Pod `Ready` yet Service has no endpoints | Wrong Service selector, unready, or EndpointSlice issue | Compare labels/selector, Pod Ready, and EndpointSlice |
| Both `frontend` and `outsider` time out after allow-list | Wrong DNS policy, CNI inactive, wrong labels/ports, or missing one direction | Test Pod IP, check `spec.podSelector`, `ingress/egress`, CNI logs |
| `outsider` still reaches `backend` | Broader allow rule exists, CNI not enforcing, or `outsider` holds allowed label | List all NetworkPolicies, confirm namespace/labels and flow logs |
| DNS breaks after default-deny | UDP/TCP 53 blocked, NodeLocal DNSCache, or different CoreDNS labels | Check resolver/CNI config, fix DNS egress target properly |
| NetworkPolicy object created yet test results unchanged | CNI lacks NetworkPolicy enforcement | Verify CNI capabilities and provider; API object existence does not guarantee enforcement |

### Avoid "Quick Fixes" That Defeat Security Objectives

- Never grant `cluster-admin` to a ServiceAccount simply because an API call returned `Forbidden`.
- Never add `privileged: true`, `runAsUser: 0`, or disable seccomp to bypass startup errors without root-cause analysis.
- Never open NetworkPolicy `ingress: - {}` or egress `0.0.0.0/0` just to make an HTTP test pass.
- Never use a Pod running with `hostNetwork` as the sole client to test network isolation; NetworkPolicy behavior differs.
- Never test solely by Service name: DNS failures can mask ingress/egress issues; include controlled PodIP checks.
- Never assume a restricted `Role` is sufficient if the ServiceAccount holds broader permissions via another binding.
- Never treat `kubectl auth can-i` as a substitute for end-to-end testing: authorization, token authentication, admission, and data plane are distinct layers.

## 12. Cleaning Up the Lab Without Deleting the Wrong Resources

The manifests in this lab create only namespaced objects (plus the Namespace itself), so cleanup can remove the **lab namespace**. This operation **destroys all resources in the namespace**, including any PVCs/Secrets/Pods others might have added; execute only when certain `sec-lab` was created solely for this lab and holds no data to keep.

```bash
# Inspect context/namespace again before destructive actions.
kubectl config get-contexts
kubectl --context "$CTX" get namespace "$NS" --show-labels
kubectl --context "$CTX" -n "$NS" get all
kubectl --context "$CTX" -n "$NS" get networkpolicy,role,rolebinding,serviceaccount,configmap

# ONLY on a lab cluster/namespace you own; never run on production.
kubectl --context "$CTX" delete namespace "$NS" --wait=true

# Expect NotFound after cleanup.
kubectl --context "$CTX" get namespace "$NS"
```

If the namespace gets stuck in `Terminating`, do not blindly strip finalizers. Inspect remaining resources and responsible controllers; in environments with PVs or cloud resources, verify reclaim policies and confirm external resources cleaned up properly. If you did not create the namespace, **do not delete the namespace**; delete only the specific objects you own after confirming ownership.

## 13. Summary and Practical Operations Checklist

A **least privilege** model must answer three independent questions:

1. **Who can do what on the API?** → ServiceAccounts, RBAC Roles/RoleBindings, and effective permissions; grant only the verbs/resources/resourceNames truly needed.
2. **With what privileges may Pods run?** → Pod Security Standards/Admission `restricted`, `securityContext`, and extra admission policies; no root, no privilege escalation, proper seccomp and dropped capabilities.
3. **Who may Pods communicate with, over which protocols/ports?** → Default-deny NetworkPolicy + ingress/egress allow-lists, verified against the data plane and real DNS paths.

| Category | Pre-production criterion |
| --- | --- |
| Deployment scope | Right context/namespace, owner, and GitOps pipeline; no environment mix-up |
| Identity | Dedicated ServiceAccount per workload; disable token automount if API is unused |
| RBAC | Least-privilege by namespace, resource, and verb; test denied actions and unexpected bindings |
| Pod Security | Policy matches security tier, running Pods verified, non-compliant specs rejected at admission |
| NetworkPolicy | Default deny, allow only exact labels, namespaces, TCP/UDP ports; verify both ingress and egress |
| DNS and dependencies | Open only required DNS/targets; account for NodeLocal DNSCache, CNI, and service mesh |
| Label protection | Users cannot freely create Pods bearing privileged labels across tenant boundaries |
| Observability | Events/audits and flow logs or documented allow/deny test evidence |
| Availability | Probes, Service/EndpointSlice, CNI, resource requests, and rollouts monitored |
| Safe changes | Manifest review, server-side dry-run/diff, canary, rollback plan, and post-change tests |

### Self-Check Questions

1. Why shouldn't a ServiceAccount that only needs to `get` one ConfigMap be granted `list` across all ConfigMaps or `get secrets`?
2. How does a namespaced `RoleBinding` differ from a `ClusterRoleBinding`? Can you reference a `ClusterRole` inside a `RoleBinding` while staying scoped to one namespace?
3. Why does `restricted` Pod Security Admission not replace RBAC or NetworkPolicy?
4. Is `PodSecurityPolicy` still appropriate for modern Kubernetes? What replaces it in this lab?
5. After applying default-deny egress, why might `wget http://backend:8080` fail with `bad address` instead of a TCP timeout?
6. Why are **both** frontend egress and backend ingress required? Do two policies have a precedence order?
7. How do `namespaceSelector` and `podSelector` in one `to` item differ from placing them in two separate list items?
8. If a Pod with `role=outsider` still reaches `backend` despite NetworkPolicies, what causes must be ruled out?
9. How does `automountServiceAccountToken: false` affect Pods that need to call the Kubernetes API? Does it delete the RoleBinding?
10. When `kubectl auth can-i --as` returns `Forbidden`, how do you distinguish an impersonation permission error from missing ServiceAccount permissions?
11. Why are Pod-label-based policies alone insufficient for security isolation between tenants allowed to set their own labels?
12. Which acceptance steps prove least privilege works on a **real cluster**, not just as valid YAML?

### Official References

- [Kubernetes — Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): Roles, ClusterRoles, RoleBindings, ServiceAccounts, and additive permissions.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): `privileged`, `baseline`, `restricted`, and required security context fields.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): `enforce`, `audit`, and `warn` modes via namespace labels.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): Pod selection, default-deny, ingress/egress, and additive rules.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): workload identity and token management.
- [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): UID, capabilities, privilege escalation, seccomp, and filesystem settings.
- [Kubernetes — Authorization Overview](https://kubernetes.io/docs/reference/access-authn-authz/authorization/): authentication/authorization flow and relationship to admission.
