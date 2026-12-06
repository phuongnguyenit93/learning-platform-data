# Risks When Users with Pod Creation Rights Can Access Secrets in a Namespace

A common security misconception in Kubernetes administration is: **"A user without `get secrets` in RBAC cannot obtain Secret data."** That assumption is insufficient. If that user has permission to **create Pods with arbitrary Pod specs** in a namespace, they can usually declare a Pod that **references Secrets in the same namespace** via environment variables or volumes. Kubelet then reads the Secret to launch the container. The data enters the process environment or filesystem, even though the Pod creator is blocked from calling `GET /secrets` directly through the API.

This gives **`create pods`** far greater security impact than it might appear: in a namespace containing sensitive Secrets or high-privilege ServiceAccounts, arbitrary workload execution can lead to **indirect credential access, workload identity impersonation, and privilege escalation**. That is why a namespace should never be shared among mutually untrusted users simply because they hold separate Roles denying direct Secret reads.

This lesson sits in the **Secret** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. It connects directly to Pods, Deployments, Services, RBAC, scheduling, networking, storage, and secure operations: who can launch workloads, which identity workloads assume, what kubelet injects into containers, how data can leave containers, and how to monitor and troubleshoot safely.

**Learning objectives:**

- Explain why **Pod creation permissions** can allow consuming Secrets in a namespace even when `get/list secrets` are denied.
- Distinguish **Kubernetes API callers**, **kubelet**, **containers**, and **ServiceAccounts** across each access hop.
- Identify Secret reference paths: `env`, `envFrom`, `secret` volumes, and `projected` volumes.
- Understand the added risk of selecting `serviceAccountName` or running workloads under high-privilege ServiceAccount identities.
- Practice safely using **non-sensitive dummy Secrets**, inspecting Roles and demo Pods without touching anyone else's real Secrets.
- Propose defense-in-depth controls: namespace isolation, workload creation restrictions, admission policies, ServiceAccounts, networking, auditing, and incident response.

## 1. What Do Secrets Protect, and What Are the Limits of Direct RBAC?

A Kubernetes `Secret` is a namespaced API object meant for data more sensitive than normal configuration, such as application passwords, API tokens, private keys, certificates, or registry credentials. A Secret can hold `data` (base64-represented bytes) or `stringData` (plaintext string input converted into Secret bytes by the API server).

Example containing **dummy values only, not real credentials**:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: lab-placeholder
type: Opaque
stringData:
  DEMO_VALUE: "training-only-not-a-credential"
```

**Base64 is not cryptographic encryption.** Secrets require RBAC protection, encryption at rest in etcd per cluster configuration, TLS, node hardening, log controls, and lifecycle/rotation governance. `stringData` appears in plaintext in manifest files; **never commit real credentials** like this example.

### 1.1. Direct API Read Permissions

Using a `Role` or `ClusterRole`, an administrator grants or withholds permissions:

| Resource / Verb | What Can the User Do Directly? |
| --- | --- |
| `secrets` + `get` | Read a single Secret permitted by RBAC |
| `secrets` + `list` | List Secrets in allowed scope; list responses can contain Secret data |
| `secrets` + `watch` | Stream updates for accessible Secrets |
| `secrets` + `create` | Create new Secrets; does not automatically grant reads on existing Secrets |
| `pods` + `create` | Create Pods and specify Pod specs, including **Secret references** |
| `pods/log` + `get` | Read Pod logs as permitted |
| `pods/exec` + `create` | Execute commands inside running containers if authorized |

**Common mistake:** evaluating data access solely from `get secrets=no` without checking other verbs such as `create pods`, creating Pod-spawning controllers, `exec`/log access, and data exfiltration paths.

### 1.2. Reading Secrets Directly vs. Using Secrets from a Pod

```mermaid
sequenceDiagram
    participant U as User / CI identity
    participant API as Kubernetes API server
    participant SCH as Scheduler
    participant K as Kubelet
    participant S as Secret API object
    participant P as Container in Pod
    U->>API: POST Pod with secretKeyRef
    API-->>U: Allowed if RBAC + admission accept
    API->>SCH: Pod awaits scheduling
    SCH-->>K: Pod bound to node
    K->>API: Fetch needed Secret using node authority
    API->>S: Retrieve data
    S-->>API: Secret data
    API-->>K: Deliver data for Pod
    K->>P: Populate env or mount volume
    Note over P: Process can read supplied data
```

Kubelet uses node-scoped identity/permissions governed by mechanisms like the **Node authorizer** and related admission plugins when clusters are properly configured. **A Pod does not need a ServiceAccount with `get secrets` just for kubelet to inject a referenced Secret into its containers.** ServiceAccount API permissions and kubelet Secret delivery are separate mechanisms.

The user only needs permission to create Pods with those references **if no admission policy blocks it**. Therefore, restricting API `get/list secrets` is necessary yet **insufficient**.

## 2. Paths Allowing a Pod to Consume Secrets

### 2.1. One Key via `env.valueFrom.secretKeyRef`

```yaml
containers:
  - name: app
    image: busybox:1.36
    env:
      - name: DEMO_VALUE
        valueFrom:
          secretKeyRef:
            name: lab-placeholder
            key: DEMO_VALUE
```

`secretKeyRef` tells kubelet the **Secret name and key** to inject as a container environment variable. Once the Pod starts cleanly, the process reads `DEMO_VALUE` like any ordinary env var. Zero direct `get secrets` RBAC is required for the process's ServiceAccount to receive this value.

**Note:** env is locked at container startup; editing the Secret afterward does not update env inside running processes. Injecting credentials into environments also risks accidental exposure in logs, debug dumps, or telemetry.

### 2.2. Multiple Keys via `envFrom.secretRef`

```yaml
envFrom:
  - secretRef:
      name: lab-placeholder
```

`envFrom` injects all validly named keys from the Secret as environment variables. For Secrets holding multiple credentials, the container may receive far broader data than a single-key reference.

**Defensive rule:** supply each workload only the credentials it needs, avoiding huge monolithic Secrets shared across unrelated applications.

### 2.3. Secret Volumes and Projected Volumes

```yaml
volumes:
  - name: demo-secret
    secret:
      secretName: lab-placeholder
containers:
  - name: app
    image: busybox:1.36
    volumeMounts:
      - name: demo-secret
        mountPath: /run/demo-secret
        readOnly: true
```

Kubelet projects Secret entries as files in the volume; container processes can read files allowed by filesystem permissions. Setting `readOnly: true` stops containers from modifying volume contents, **not from reading them**.

Pods can also use `projected` volumes to combine multiple sources, including Secrets and ServiceAccount tokens:

```yaml
volumes:
  - name: app-data
    projected:
      sources:
        - secret:
            name: lab-placeholder
            items:
              - key: DEMO_VALUE
                path: demo-value
```

When designing policies restricting Secret usage, **do not inspect only `env[].valueFrom.secretKeyRef`**. Cover `envFrom`, `volumes[].secret`, `projected.sources[].secret`, **init containers**, and every container/controller type that spawns Pods. When using integrations like the Secrets Store CSI driver or external controllers, understand their distinct access paths as well.

### 2.4. Namespace Is the Reference Scope

Secrets in these examples must reside in the **same namespace** as the referencing Pod. A Pod in `team-a` cannot use `secretKeyRef.name` to pull a Secret existing only in `team-b` via standard Secret references.

Consequently, **separating namespaces along trust boundaries** is a critical defensive layer. Still, namespaces share underlying cluster/node infrastructure; when strict isolation between untrusted tenants is needed, evaluate node isolation, policies, OS boundaries, and even separate clusters.

## 3. Why Revoking `get secrets` Alone Fails to Eliminate Risk

Suppose namespace `payments-prod` holds Secret `payment-api-credential`. A user has a Role **denying `get/list secrets`**, yet granting **`create pods`** with arbitrary Pod specs.

Then:

1. The user cannot run `kubectl get secret payment-api-credential` with their own identity.
2. Yet the API server accepts a Pod spec referencing that Secret if RBAC permits Pod creation and admission imposes no Secret restrictions.
3. Kubelet on the node fetches the Secret needed for the Pod.
4. The process running inside the Pod can read and use that data.

Once the data reaches the process, the goal "this user cannot access the credential" is already broken. They don't even need `pods/exec`: by choosing the workload's image, command, and outbound connectivity, the Pod creator can make the program **consume or exfiltrate the data** in many ways. Hence **blocking `exec` or `pods/log` alone is still insufficient** to offset arbitrary Pod creation.

### 3.1. Accurate Mental Model: Direct vs. Indirect Access

| Question | What to Audit |
| --- | --- |
| Who can read Secrets via the Kubernetes API? | `get/list/watch secrets` for users, groups, ServiceAccounts |
| Who can create Pods referencing Secrets? | `create pods`, Pod-spawning controllers, and admission rules |
| Who can edit Pod templates of existing workloads? | `create/patch/update deployments`, Jobs, CronJobs, and matching controllers |
| Which ServiceAccount can a Pod select? | `serviceAccountName` and admission policies constraining identities |
| Who can read mounted data? | Container processes, users with `exec`/log rights, debug tools, observability pipelines |
| Where can data travel? | Network egress, log sinks, volumes/queues/storage, integrated services |

**Workload creation rights equal code execution rights inside the cluster.** When reviewing RBAC, analyze traversal across related resources rather than checking a single verb on `secrets`.

### 3.2. `resourceNames` on Secrets Does Not Restrict Pod References

RBAC supports `resourceNames` to restrict direct operations on named Secrets. However, a rule permitting `get` only on `allowed-secret` **does not make the API server reject a Pod referencing `other-secret`**. A Pod spec is a distinct resource, and Pod creation RBAC does not evaluate each `secretKeyRef` against the creator's Secret `get` rules.

To enforce "this user may only run Pods using Secret A," use an **admission policy** or a delivery pipeline permitting only reviewed templates—not merely a `secrets` Role.

## 4. Second Risk: Selecting a Pod's `serviceAccountName`

Every Pod explicitly names or defaults to a `serviceAccountName` within its namespace. If a namespace holds a high-privilege ServiceAccount, anyone permitted to create arbitrary Pods **can launch containers running under that ServiceAccount's identity**, unless a policy blocks unauthorized identity selection.

```yaml
spec:
  serviceAccountName: app-runner
  containers:
    - name: worker
      image: registry.example.com/team/worker:1.0.0
```

This is an illustrative Pod spec snippet; `app-runner` and the image are dummy names. Kubelet can issue a **projected, time-bound, audience-scoped ServiceAccount token** to the Pod per cluster behavior unless automounting is disabled and no other token source is declared.

If that ServiceAccount holds broader privileges than the Pod creator, **running code inside a Pod under that identity** opens an API escalation path beyond what the original user was allowed to do. For example, the creator cannot modify Deployments directly, yet the Pod runs with an identity allowed to do so.

### 4.1. Distinguish Three Identities

| Identity | When Used? | Permissions to Control |
| --- | --- | --- |
| User/CI principal submitting Pod | When calling Kubernetes API | RBAC `create pods`, create/patch workload controllers, admission |
| Kubelet/Node identity | When preparing containers, Secrets/volumes, runtime | Node authorizer, node scope, kubelet/node hardening policies |
| Pod's ServiceAccount | When processes/sidecars call Kubernetes API | ServiceAccount's RoleBindings/ClusterRoleBindings, token mounting |

The fact that a **ServiceAccount lacks `get secrets`** does not stop kubelet from mounting a referenced Secret. Conversely, a powerful ServiceAccount amplifies the impact if a Pod creator is allowed to pick it.

### 4.2. `automountServiceAccountToken: false` Helps, Yet Is Not Enough

```yaml
spec:
  automountServiceAccountToken: false
```

This disables **automatic mounting of API tokens** into Pods by default—good hygiene for workloads not calling the Kubernetes API. However:

- It **does not block `env` or `volumes` from referencing Secrets**.
- It **does not stop someone permitted to submit arbitrary Pod specs** from overriding or omitting the setting unless enforced by admission.
- You must still account for explicit token projections/requests or other workload identity integrations enabled in the cluster.
- If an app genuinely calls the API, assign a least-privilege ServiceAccount and control who can bind to it.

**Lesson:** reducing auto-issued tokens is helpful, yet separating Pod creators from workload privileges requires **governing both `serviceAccountName` selection and full Pod spec contents**.

## 5. Rights to Create Deployments, Jobs, or CronJobs Must Also Be Audited

Not everyone holds `create pods` directly. However, anyone authorized to **create or edit controllers that spawn Pods** controls the Pod template:

- `Deployment` / `ReplicaSet`: `spec.template.spec`.
- `Job` / `CronJob`: Job's Pod template or `CronJob.spec.jobTemplate.spec.template`.
- `DaemonSet` / `StatefulSet`: corresponding Pod templates.
- Custom CRDs/operators spawning Pods: depends on resource schema and controller behavior.

Always audit `create`, `update`, and `patch` across workload controllers as well as template/values modification rights in Helm/GitOps pipelines.

### 5.1. Examples of Seemingly Minor Rights with High Impact

| Granted Permission | Risk Without Guardrails |
| --- | --- |
| Arbitrary `create pods` in a multi-Secret namespace | References and consumes sibling workloads' Secrets |
| Arbitrary `update/patch deployments` | Swaps Pod template image/command and mounts Secrets |
| Arbitrary `create jobs` | Short-lived Jobs can still mount and read Secrets |
| Arbitrary `create cronjobs` | Spawns recurring Jobs, expanding attack window and load |
| `create pods` in namespace with high-privilege SA | Selects that `serviceAccountName` unless constrained |
| `get pods/log` or `create pods/exec` on credentialed Pods | Inspects logged values or runs commands inside containers |

**Permissions to edit Roles/RoleBindings** require separate restriction, yet even after locking down direct role escalation, **workload-based access** remains open unless Pod creation is controlled.

## 6. Safe Practice: Dummy Secrets Only in an Isolated Namespace

This lab **demonstrates Secret injection mechanics into Pods**—never test against real Secrets or someone else's namespace. We will create:

1. Namespace `secret-access-lab`.
2. Secret `lab-placeholder` containing only `training-only-not-a-credential`.
3. ServiceAccount `pod-author`, a Role granting `create/get/list pods` and `get pods/log` **without `get secrets`**, and a matching RoleBinding.
4. Pod `secret-consumer-demo` referencing the dummy Secret; a script prints the **dummy value** to verify environment injection and exits.

**Prerequisites:** a test cluster, `kubectl` with verified context, and permissions to create namespaces, Secrets, ServiceAccounts, Roles/RoleBindings, and Pods; nodes able to pull `busybox:1.36`. To test the `pod-author` identity with `--as`, your user also needs **impersonate** permission; never grant yourself impersonation on shared clusters. Without impersonation rights, you can still observe the Pod mounting the dummy Secret using your own identity, without treating that as proof of the simulated identity's RBAC.

### 6.1. Prepare the Namespace

```bash
kubectl config current-context
kubectl cluster-info
kubectl create namespace secret-access-lab

kubectl auth can-i create secrets -n secret-access-lab
kubectl auth can-i create roles.rbac.authorization.k8s.io -n secret-access-lab
kubectl auth can-i create rolebindings.rbac.authorization.k8s.io -n secret-access-lab
kubectl auth can-i create pods -n secret-access-lab
```

If that namespace name already exists, pick a new managed name and update commands/manifests consistently; never overwrite another team's resources.

### 6.2. Save `lab-setup.yaml`

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: lab-placeholder
type: Opaque
stringData:
  DEMO_VALUE: "training-only-not-a-credential"
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: pod-author
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-author-role
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["create", "get", "list"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: pod-author-binding
subjects:
  - kind: ServiceAccount
    name: pod-author
    namespace: secret-access-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-author-role
```

The Role deliberately **contains zero rules for `secrets`**. `pod-author` still has Pod creation permission in this namespace. Setting `automountServiceAccountToken: false` on the ServiceAccount prevents default API token automounts when unneeded, yet as shown below, **does not stop Secrets explicitly referenced by Pods**.

Apply:

```bash
kubectl -n secret-access-lab apply --dry-run=server -f lab-setup.yaml
kubectl -n secret-access-lab apply -f lab-setup.yaml

kubectl -n secret-access-lab get serviceaccount pod-author
kubectl -n secret-access-lab get role pod-author-role
kubectl -n secret-access-lab get rolebinding pod-author-binding
```

**RBAC note:** creating `Role` and `RoleBinding` objects enforces Kubernetes escalation/bind checks. Users without matching rights may be rejected even inside a test namespace. Never use `cluster-admin` or grant `escalate`/`bind` to bypass errors on shared clusters; use a lab cluster/namespace prepared by administrators.

### 6.3. Save Pod `lab-pod.yaml`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: secret-consumer-demo
  labels:
    app: secret-access-lab
spec:
  serviceAccountName: pod-author
  automountServiceAccountToken: false
  restartPolicy: Never
  containers:
    - name: demo
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          printf 'Dummy input from Secret: %s\n' "$DEMO_VALUE"
          echo "This is not a real credential."
      env:
        - name: DEMO_VALUE
          valueFrom:
            secretKeyRef:
              name: lab-placeholder
              key: DEMO_VALUE
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

The container **prints only a public dummy string from the manifest**, sends nothing externally, uses zero host privileges, calls no Kubernetes API, and exits cleanly. In real workloads, **never log Secrets**: this lab deliberately illustrates the risk using a harmless dummy string.

### 6.4. Check Simulated Identity Permissions

**Run only if you are permitted to impersonate this ServiceAccount** in the lab namespace:

```bash
# Test pod-author identity via authorized impersonation
kubectl auth can-i get secrets \
  -n secret-access-lab \
  --as=system:serviceaccount:secret-access-lab:pod-author

kubectl auth can-i create pods \
  -n secret-access-lab \
  --as=system:serviceaccount:secret-access-lab:pod-author

kubectl auth can-i get pods/log \
  -n secret-access-lab \
  --as=system:serviceaccount:secret-access-lab:pod-author
```

If the RoleBinding above is the sole permission source for `pod-author` with no broader bindings elsewhere, expected outputs are `no`, `yes`, `yes` respectively. If `impersonate` is denied, the error reflects **the caller's permissions**, not whether `pod-author` holds those rights.

On organizational clusters, identities can inherit extra permissions from other RoleBindings/ClusterRoleBindings; always inspect full effective permissions before concluding. This lab uses a ServiceAccount to simulate a Pod creator—never borrow another real user's token.

### 6.5. Create the Dummy Pod and Inspect

With appropriate impersonation permission, submit the Pod **in the exercise namespace** as `pod-author`:

```bash
kubectl -n secret-access-lab \
  --as=system:serviceaccount:secret-access-lab:pod-author \
  create -f lab-pod.yaml
```

If you lack impersonation rights yet hold Pod creation permission in the lab namespace, run with **your own identity** to observe the injection mechanic:

```bash
kubectl -n secret-access-lab create -f lab-pod.yaml
```

**Run only one of the two create commands**; running the second returns `AlreadyExists` if the Pod name already exists. The second command does not prove an actor without `get secrets` can create the Pod; it confirms env injection once the API accepts the Pod.

Inspect the Pod and read dummy logs:

```bash
kubectl -n secret-access-lab get pod secret-consumer-demo -o wide
kubectl -n secret-access-lab describe pod secret-consumer-demo
kubectl -n secret-access-lab logs pod/secret-consumer-demo -c demo
```

Expected output:

```text
Dummy input from Secret: training-only-not-a-credential
This is not a real credential.
```

This is the **expected outcome when the lab runs cleanly**, not live execution output from a specific cluster. The Pod normally finishes in `Succeeded` phase after exiting 0; that is not `CrashLoopBackOff`.

**Lab conclusion:** a Pod can receive values from a Secret via `secretKeyRef` even when `pod-author`'s Role lacks direct Secret read permissions. Full RBAC proof requires permitted impersonation with no unintended extra bindings. Never extrapolate this behavior into other namespaces or Secrets you are unauthorized to touch.

### 6.6. Cleanup

```bash
# Delete the demo Pod first, then clean up the lab's resources
kubectl -n secret-access-lab delete -f lab-pod.yaml
kubectl -n secret-access-lab delete -f lab-setup.yaml
```

Delete the namespace only if you created it yourself and confirmed it holds no other people's data or resources:

```bash
kubectl delete namespace secret-access-lab
```

Never apply these lab manifests or commands to real Secrets, production namespaces, or over-privileged ServiceAccounts.

## 7. Defense Layers: RBAC Alone Is Insufficient

To mitigate risk, control **workload creation and Pod spec contents**, not solely direct Secret API reads.

### 7.1. Separating Namespaces by Trust Boundaries

An effective layout might look like:

```text
namespace team-a-dev
  ├── Developers A hold workload creation rights
  └── Secrets belong strictly to Team A dev apps

namespace payments-prod
  ├── Pod templates managed by approved CI/CD or operations
  ├── Production Secrets consumed only by authorized workloads
  └── Developers typically hold restricted read-only observability
```

Never place sensitive production Secrets inside the same namespace as users permitted to **create arbitrary Pods** if those users must not access those Secrets. Splitting namespaces works only when RBAC, policies, networking, and workload ownership align; never treat namespaces as absolute isolation from node/kernel vulnerabilities.

### 7.2. Restricting Pod and Workload Controller Creation/Edits

Users who do not need ad-hoc Pod creation should use safer workflows:

- Role-based read access to non-sensitive statuses and logs.
- Proposing changes via reviewed GitOps/CI rather than arbitrary `kubectl apply` on Pods.
- Approved workload templates constraining images, commands, Secret refs, and ServiceAccounts.
- Dedicated self-service namespaces/tenants holding only their own Secrets and guardrails when ad-hoc testing is needed.

**Audit `create/patch/update` across Deployments, Jobs, CronJobs, DaemonSets, and StatefulSets**, not just `pods`. Any controller that spawns Pods can serve as an indirect access path.

### 7.3. Admission Policies Restricting Secret References

Standard RBAC has no rule saying "only allow creating Pods referencing `secret-a`." Enforce **validating admission** supported by your Kubernetes cluster:

- `ValidatingAdmissionPolicy` using CEL (on supported clusters) or an admission webhook.
- Policy engines such as **Kyverno** or **OPA Gatekeeper** when installed and governed by your organization.
- Platform/managed Kubernetes admission controls where available and suitable.

Illustrative **policy logic** (not a complete CEL manifest):

```text
If workload creator belongs to developer group:
  - allow Secret references only from namespace/team allowlist
  - allow serviceAccountName only from approved service accounts
  - block arbitrary containers using disallowed images, commands, or privileges
  - enforce across Pods and all allowed controller Pod templates
  - audit admit/deny decisions and manage time-bound exceptions
```

When implementing, inspect every Pod spec location:

| Pod Spec Location | What to Inspect |
| --- | --- |
| `containers[].env[].valueFrom.secretKeyRef` | Referenced Secret keys |
| `containers[].envFrom[].secretRef` | Entire Secrets injected via env |
| `initContainers[]` | Identical reference paths in init containers |
| `volumes[].secret.secretName` | Direct Secret volumes |
| `volumes[].projected.sources[].secret.name` | Secrets inside projected volumes |
| `imagePullSecrets[].name` | Registry credentials usable by the Pod |
| `serviceAccountName` | Workload identity granted to the Pod |
| Pod templates of Deployment/Job/CronJob/... | Indirect Pod creation paths |

A policy checking only `env` while ignoring Secret volumes or CronJob Pod templates is **incomplete**. Account also for runtime vectors such as ephemeral debug containers, sidecars, and organization-enabled CRDs/operators.

### 7.4. Pod Security Admission Is Not a Secret Access Policy

**Pod Security Admission** (Privileged/Baseline/Restricted profiles) enforces container/host safety attributes: `privileged`, `hostPath`, host namespaces, capabilities, security contexts, etc. However, the `restricted` profile **does not prevent a Pod from referencing another Secret in the same namespace**.

Therefore:

- Use Pod Security Admission to curb container/host privilege risks.
- Use RBAC and dedicated admission policies to govern **who creates Pods, which Secrets Pods reference, and which ServiceAccounts they assume**.
- Write policy tests covering every Pod template path to eliminate blind spots.

### 7.5. Dedicated Per-App ServiceAccounts with Least Privilege

Each workload group should have its own ServiceAccount rather than sharing one broad `ClusterRoleBinding`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: inventory-reader
automountServiceAccountToken: false
```

Where Kubernetes API calls are genuinely needed, bind minimal Roles on exact resources/namespaces and enable controlled token mounting. When Pod creators can freely select a powerful SA, **strict SA RBAC still fails to isolate the creator**. Admission rules on `serviceAccountName` are essential to workload governance.

### 7.6. NetworkPolicy, Egress, and Telemetry

Egress policies reduce data exfiltration paths from Pods to external services, yet:

- NetworkPolicies are enforced only if your cluster's **CNI/network plugin** supports and enables them properly.
- Blocking egress does not block every leak vector, such as **logs, volumes, or permitted internal APIs**.
- "Default deny" egress requires deliberate exceptions for DNS, APIs, and dependencies; misconfigurations break legitimate workloads.
- NetworkPolicies do not replace blocking unauthorized Secret references **at admission time**.

Telemetry, auditing, and secret scanning serve as detection layers, not sole shields. A valuable detection rule **alerts whenever a new Pod references a Secret outside approved deployments/ServiceAccounts**, correlated with the creating identity and workload template changes.

## 8. Which Permissions Belong in an RBAC Audit?

### 8.1. Review Matrix

| Permission Group | Investigation Question | Risk |
| --- | --- | --- |
| `get/list/watch secrets` | Can principal read Secret data directly? | Data leak via Kubernetes API |
| `create pods` | Can principal submit arbitrary Pod specs? | Indirect Secret reading and arbitrary code execution |
| `patch/update deployments` | Can principal alter images/env/volumes? | Hijacking containers that hold credentials |
| `create jobs/cronjobs` | Can principal spawn short-lived/repeating workloads? | Indirect access paths and recurring execution |
| `create pods/exec`, `get pods/log` | Can principal interact with containers or read logs? | Exposing values printed or read by applications |
| `create pods/ephemeralcontainers` or subresource edits | Can principal inject debug containers into running Pods? | Expanding runtime workload visibility per cluster config |
| `create rolebindings`, `bind/escalate` | Is there a direct RBAC escalation path? | Higher API rights via bind/escalate mechanics |
| `impersonate` user/group/ServiceAccount | Can principal assume another identity? | Bypassing restrictions bound to original identity |
| `create serviceaccounts` / pick `serviceAccountName` | Can Pods run under a high-privilege SA? | Calling APIs under workload identity |
| `delete secrets` | Can principal destroy active config sources? | Availability loss and broken rollbacks |

Verify exact verbs/subresources against your **Kubernetes API version and cluster policies**. This list guides reviews and does not replace full effective-permission inventories across users, groups, ServiceAccounts, and inherited bindings.

### 8.2. Checking with `kubectl auth can-i`

Examples for current identity:

```bash
kubectl config current-context
kubectl auth can-i get secrets -n secret-access-lab
kubectl auth can-i list secrets -n secret-access-lab
kubectl auth can-i create pods -n secret-access-lab
kubectl auth can-i create deployments.apps -n secret-access-lab
kubectl auth can-i create jobs.batch -n secret-access-lab
kubectl auth can-i get pods/log -n secret-access-lab
kubectl auth can-i create pods/exec -n secret-access-lab
```

To list all evaluated permissions for the **currently active identity** in a namespace (where supported):

```bash
kubectl auth can-i --list -n secret-access-lab
```

`can-i` results test RBAC/authorization support for specific actions; they **do not prove** arbitrary Pod specs will pass admission or that images pull, schedule, and mount cleanly. Combine dry-runs, policy tests, and lab clusters for safe verification.

### 8.3. Built-In Roles May Be Unsuitable for Sensitive Multi-Tenant Namespaces

Default Roles/ClusterRoles such as `view`, `edit`, and `admin` carry broad scopes. Specifically, never assume `edit` means "safe workload-only modifications" in all contexts; workload edit rights open indirect access to Secrets and ServiceAccounts in the namespace. In sensitive namespaces, audit effective permissions and craft Roles aligned to **actual duties** rather than assigning broad defaults for convenience.

## 9. Detecting Anomalies and Investigating Incidents

In clusters with centralized Kubernetes audit logging enabled:

- Monitor **create/patch/update** on Pods, Jobs, CronJobs, and Deployments from unfamiliar principals or outside standard pipelines.
- Inspect Pod templates adding new `secretKeyRef`, `envFrom.secretRef`, `volumes.secret`, or non-standard `serviceAccountName` values.
- Alert on unusual short-lived Pods in production namespaces, container image/command/args changes, or `exec` sessions into credentialed Pods.
- Detect Secrets referenced outside approved deployments/ServiceAccounts via telemetry/policies.
- Correlate audit events with registry image digests, admission decisions, Pod UIDs, `ownerReferences`, logs, and network flows.

**Observation limits:** Kubernetes Events and `kubectl describe pod` are not a complete audit log, and Pod logs are not guaranteed long-term retention. Audit logs themselves can contain sensitive metadata or payloads depending on policy and audit level: secure the audit pipeline as sensitive data.

### 9.1. Low-Risk Status Inspection Commands

Inside your lab namespace or authorized scope:

```bash
kubectl -n secret-access-lab get pods -o wide
kubectl -n secret-access-lab get events \
  --sort-by=.metadata.creationTimestamp
kubectl -n secret-access-lab get rolebindings
kubectl -n secret-access-lab get roles
kubectl -n secret-access-lab get serviceaccounts
kubectl -n secret-access-lab describe pod secret-consumer-demo
```

Note that `get pods -o yaml` or `describe pod` can reveal **Secret names, referenced keys, or sensitive configs**, even though they normally omit plaintext `Secret.data`. Scrub outputs before posting to public tickets.

### 9.2. Distinguishing Container Startup Failures

| Symptom | Possible Explanation | What to Check |
| --- | --- | --- |
| `Forbidden` creating Pod | User lacks `create pods` or denied by admission | RBAC and admission denial message |
| `CreateContainerConfigError` | Required Secret/key missing, wrong namespace | Pod Events, Secret/key names |
| `FailedMount` | Kubelet cannot fetch/mount Secret volume | Pod Events, API/node health, Secret ref |
| Pod `Pending` | Scheduler found no node or blocked by quota/policy | `describe pod`, resource requests, node taints |
| `ImagePullBackOff` | Image, registry credentials, or network failed | Image ref, `imagePullSecrets`, and Events |
| Pod running yet app reports missing var | Env ref points to wrong key or app reads different var name | Pod template, app logs (never print Secrets) |
| Secret updated yet env didn't change | Env is frozen at container startup | Approved Pod rollout/recreation |

Never grant users `get secrets` or disable production admission policies just because a Pod hit a configuration error. Identify the root cause and coordinate with the credential owner.

## 10. Responding to Suspected Indirect Secret Access

An incident may stem from misconfigured workload-creation RBAC, a compromised CI account, or unauthorized Pod template edits. When discovered:

1. **Scope the incident:** namespace, Secret name, involved ServiceAccounts, Pod-creating principal, timestamps, and modified resources.
2. **Preserve appropriate evidence:** audit logs, Pod UIDs/`ownerReferences`, image digests, rollout history, and telemetry—never printing plaintext credentials into reports.
3. **Contain ongoing activity per workflow:** revoke excessive workload/impersonation rights, block bad Pod templates via admission, and restrict egress if needed. Avoid blindly deleting everything before capturing forensic evidence or breaking core system components.
4. **Assess credential exposure:** mounting a Secret in a Pod does not prove exfiltration, yet unauthorized workloads must be treated as a severe exposure risk.
5. **Rotate/revoke affected credentials:** change tokens/keys/passwords at the source system, not merely `Secret.data`. Check all dependent apps and rollout ordering to prevent outages.
6. **Check secondary activity:** review API, DB, cloud provider, or external service logs for unauthorized actions or data tampering.
7. **Fix root causes:** isolate namespaces, tighten RBAC, constrain ServiceAccount/Secret references, and lock down CI/CD ownership.
8. **Verify post-recovery safety:** zero unauthorized Pods left, old credentials invalidated, legitimate workloads Ready, and audits/alerts active.

**Deleting a suspicious Pod does not revoke credentials it already read.** Once values cross the trust boundary, assume they may exist outside the cluster and rotate/revoke them per policy and risk severity.

## 11. Measures Commonly Mistaken as Sufficient

| Single Measure | Why It Is Insufficient | Required Addition |
| --- | --- | --- |
| Withholding `get/list secrets` | Pod creators can still reference Secrets if admission allows | Restrict Pod/template creation; validate Secret refs |
| Blocking only `pods/exec` | Created containers still read env/volumes and use data | Govern Pod specs, egress, and logging |
| Blocking only `pods/log` | Does not stop processes from using or exfiltrating credentials | Restrict workloads, Secrets, and networking |
| `automountServiceAccountToken: false` | Does not block Secret env/volumes or override custom Pod specs | Policies on Pod/SA and all token sources |
| Pod Security Admission `restricted` | Focuses on runtime safety, not named Secret access | Admission policies checking Secret refs |
| Separate namespaces with broad RoleBindings | Untrusted workloads sharing a namespace still share Secrets | Align trust boundaries and audit RBAC |
| NetworkPolicy egress deny | Does not stop all leak paths or govern Pod specs | Admission, log hygiene, Secret least privilege |
| Secrets encrypted in etcd | Protects stored data, not kubelet delivering Secrets to valid Pods | Control who can launch Pods referencing Secrets |
| Immutable Secrets | Does not stop reading/consuming Secrets or deletion | Admission, RBAC, rotation |
| Signed images | Reduces untrusted images, yet valid signed images can still be pointed at wrong Secrets | Constrain image, command, Secret refs, and identity |

**No single Kubernetes flag** guarantees "a user can create any Pod in a namespace yet cannot use Secrets outside an allowlist" without inspecting the actual Pod spec. Security design must treat **code execution rights** and **credential access rights** as tightly coupled.

## 12. Namespace Evaluation Checklist Before Granting Workload Creation Rights

1. **Define trust boundaries:** which users/teams can create Pods, and which Secrets coexist in the namespace?
2. **Audit effective RBAC:** inspect not just `secrets`, but `pods`, Deployments, Jobs, CronJobs, `pods/exec`, `pods/log`, and impersonation.
3. **Keep shared credentials out of untrusted self-service namespaces:** isolate namespaces by app, team, and environment.
4. **Scope ServiceAccounts per workload:** never leave high-privilege cluster identities selectable by any Pod creator.
5. **Enforce validating admission:** verify Secret references, ServiceAccounts, images, security contexts, and controller Pod templates.
6. **Minimize API tokens:** disable automounting where Kubernetes API isn't called; use short-lived tokens and scoped workload identities.
7. **Restrict outbound paths:** apply needed network egress controls, protect logs/telemetry, and prevent credential printing.
8. **Plan Secret rotation:** distinguish env vs. volume consumers, rollout needs, and source revocation.
9. **Enable audits and alerts:** detect unauthorized Secret refs, ServiceAccount swaps, and RBAC changes.
10. **Test policies thoroughly:** cover `env`, `envFrom`, Secret volumes, projected volumes, and init containers in test namespaces.
11. **Use reviewed GitOps/CI:** limit direct production edits and record image digests/config changes.
12. **Maintain incident runbooks:** steps to investigate, contain, revoke, recover, and check credential misuse.

## 13. Self-Check Exercises

1. A user lacks `get secrets` yet can create Pods in a namespace. Why can that user still cause a container to read a Secret?
2. Which component reads the Secret from the API to mount into a container: the submitting user, the app's ServiceAccount, or kubelet?
3. How do `env.valueFrom.secretKeyRef` and `volumes[].secret` differ in delivering data to a process?
4. Why does `readOnly: true` on a Secret volume not prevent a container from reading credentials?
5. If a user can only create Pods in `dev-a`, can they reference a Secret residing only in `prod-b` via standard `secretKeyRef`?
6. When users can create Pods with arbitrary `serviceAccountName`, why is a high-privilege ServiceAccount in that namespace dangerous?
7. Does `automountServiceAccountToken: false` eliminate the risk of Pods referencing Secrets?
8. Why is blocking `pods/exec` and `pods/log` insufficient when Pod creators pick arbitrary images/commands?
9. Does a Role scoping `get secrets` via `resourceNames` automatically restrict Secret names in Pod specs?
10. If a policy scans only `env[].secretKeyRef`, which Secret reference paths are missed?
11. Does Pod Security Admission `restricted` mean "Pods cannot read unauthorized Secrets"?
12. Why must `create jobs`, `patch deployments`, and `create cronjobs` be audited for indirect Secret access?
13. Can etcd encryption at rest alone stop unauthorized Secret access via Pods?
14. Upon spotting an unauthorized Pod mounting a credential, why is deleting the Pod not enough?

**Answer hints:** (1) API permits creating Pods with Secret refs; kubelet delivers data at runtime. (2) Kubelet using appropriate node identity/permissions. (3) Env injects strings at startup; volumes project files. (4) Read-only only prevents writes. (5) Not via standard Secret refs: Secrets must be in the same namespace. (6) The Pod assumes the SA's identity and receives tokens per config, gaining the SA's API rights. (7) No, it affects only automatic API token mounting. (8) Processes can read and exfiltrate Secrets without creator `exec`/logs. (9) No, RBAC does not inspect Pod Secret refs. (10) `envFrom`, volumes, projected volumes, `initContainers`, and controller Pod templates. (11) No, admission policies on Secret refs are required. (12) Controllers spawn Pods from templates too. (13) No, kubelet still delivers plaintext Secrets to admitted Pods. (14) The credential may have escaped; investigate, revoke/rotate, and fix policy gaps.

**Key takeaway:** **`get secrets=no` does not mean "cannot use Secrets" if users can create arbitrary Pods in the same namespace.** Securing Secrets requires controlling **who creates workloads → which Secrets and ServiceAccounts Pods can reference → how kubelet supplies data to processes → where data flows and how it is audited**. Treat Pod creation permission as a high-impact capability governing data access and workload identity, not just routine resource management.
