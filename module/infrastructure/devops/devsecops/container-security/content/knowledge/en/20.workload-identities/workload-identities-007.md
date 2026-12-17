# Privilege Escalation Paths via Pod Creation or Workload Modification

In Kubernetes, `get secrets` or `create rolebindings` are not the only permissions requiring caution. An identity **not allowed to read Secrets directly** can still indirectly access data or another identity's permissions if it can **create Pods**, **modify a Deployment/Job Pod template**, or invoke interactive container subresources while the cluster lacks policies restricting how those rights are used. Therefore, seeing `kubectl auth can-i get secrets` return `no` **is insufficient** to conclude an identity cannot cause a workload to read Secrets.

In the **DEVSECOPS_CONTAINER_SECURITY** module, learners protect containers from image design, vulnerability scanning, SBOMs, and registry security through Linux permissions, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response. This **Workload Identities** lesson focuses on a critical escalation path: **permissions controlling workload lifecycles can become permissions to exercise the workload's identity and resources**.

This lesson uses strictly **synthetic** test scenarios, manifests, and data—no instructions for extracting real credentials or exploiting external clusters. The goal is understanding the mechanics in order to **design, verify, and block** escalation paths before deploying workloads to production.

## Learning Objectives

After this lesson, the learner can:

1. Distinguish Kubernetes API caller identity, Pod ServiceAccount, cloud workload identity, node identity, and Linux permissions inside the container.
2. Trace indirect paths from `create pods`, `patch/update deployments`, `create jobs`, or container access to **ServiceAccount permissions, Secrets, volumes, and nodes**.
3. Explain why RBAC `get secrets: no` does not fully block an actor with Pod-creation permission from accessing same-namespace Secrets via mounts when Pod-creation policies are unconstrained.
4. Distinguish Pod creation, Pod template modification, `pods/exec`, `pods/ephemeralcontainers`, and Role/RoleBinding modification permissions.
5. Design mitigations via namespace boundaries, minimal RBAC, dedicated service accounts, admission policies, PSA, image trust, network egress, and monitoring.
6. Practice **read-only audits**, **RBAC + ServiceAccount with dummy data**, and **positive/negative server-side dry-runs** without harvesting real credentials.
7. Build verification matrices and incident response runbooks for unauthorized Pod creation/modification or workload identity abuse.

## 1. Threat Model: What Is Permission and What Is Identity?

Do not conflate the layers involved:

| Component | Role | What must be controlled |
| --- | --- | --- |
| **API caller** | Staff, CI/CD, GitOps, or controller sending requests to Kubernetes API | Authentication, RBAC, audit, and scope of workload modification rights |
| **Kubernetes ServiceAccount (SA)** | Identity used by a Pod when calling the Kubernetes API; may link to cloud workload identity | RoleBindings/ClusterRoleBindings, token mount and audience, trust relationships |
| **Pod spec** | Chooses image, command, ServiceAccount, Secret references, volumes, security context | Create/modify permissions; admission on Pods and controller templates |
| **Linux identity in container** | UID/GID, capabilities, seccomp, LSM | Prevents kernel/host abuse; does not determine Kubernetes RBAC |
| **Node/cloud identity** | Node IAM role/managed identity or host credentials | Node rights, metadata endpoints, CSI/CNI/runtime sockets |
| **Cloud workload identity** | Cloud API permissions linked to a ServiceAccount and token/federation | IAM trust conditions, audience, service-account bindings, cloud permissions |

**The same Pod** can run a non-root Linux user while holding an overly broad Kubernetes ServiceAccount; conversely, a root process inside a container does not automatically have `cluster-admin`. `allowPrivilegeEscalation: false` restricts a Linux process escalation vector, **not** an API caller selecting a high-privilege ServiceAccount.

```mermaid
flowchart TD
    U["Compromised CI / user"] --> R{"Can create Pod / edit workload?"}
    R -- "Yes" --> P["New Pod or Pod from controller template"]
    P --> SA["Selected ServiceAccount"]
    SA --> K["Kubernetes API rights per RBAC"]
    SA --> C["Cloud workload identity if linked"]
    P --> S["Referenced same-namespace Secret/PVC"]
    P --> H["Host resources if admission permits"]
    R -- "No" --> D["Path unavailable; check other permissions"]
    G["RBAC + admission + PSA + IAM + runtime"] -. "Mitigate or block each branch" .-> P
```

This diagram depicts **conditional** branches; having `create pods` does not automatically compromise nodes, cloud accounts, or every Secret cluster-wide. Actual reachability depends on namespace, existing ServiceAccounts/Secrets, admission acceptance of the Pod spec, runtime, networking, cloud trusts, and policies.

### Defining "Indirect Privilege Escalation"

An account holds direct permission set `A` yet is allowed to alter a workload running under identity `B`, which holds a broader permission set. Without guardrails, account A can **make the workload act under identity B**, despite lacking those direct RBAC rights itself. This is a **delegation / confused deputy** problem, not necessarily a bug in the RBAC engine.

Defensive example: a CI bot only needs to deploy new images for a frontend app, yet holds `patch deployments` in a namespace shared with a payment workload whose ServiceAccount reads Secrets. If the bot is compromised, editing the sensitive workload's Pod template can spawn a container exercising that workload's existing permissions.

## 2. Permissions That Must Be Treated as Workload Control

| RBAC resource / verb | Significant capability | Why it requires review |
| --- | --- | --- |
| `pods: create` | Create Pods choosing `spec.serviceAccountName`, image, command, volume/Secret refs | Can exercise permissions and data of namespace workloads unless constrained by admission |
| `pods: update/patch` | Edit API-permitted Pod fields | Most core Pod fields are immutable; **not** equivalent to arbitrary changes |
| `deployments.apps: create/update/patch` | Create or alter `spec.template`, triggering new Pod rollouts | Can change image/command/SA/volumes under an existing workload identity |
| `statefulsets.apps / daemonsets.apps: create/update/patch` | Alter templates for stateful or per-node workloads | Can impact persistent storage, Pod identities, or broad node scopes |
| `jobs.batch / cronjobs.batch: create/update/patch` | Create batch workloads or modify scheduled Job templates | Can exercise Job SAs, Secrets, and network reachability |
| `pods/exec: create` | Spawn processes inside a running container per process/runtime rights | Can reach files/mounts/credentials readable by that process without `get secrets` API rights |
| `pods/attach: create` | Interact with process stdin/stdout streams if available | Can expose output or steer interactive processes |
| `pods/portforward: create` | Open network tunnel to Pod ports via API/kubelet | Requires separate review; differs from standard Service NetworkPolicy ingress |
| `pods/ephemeralcontainers: update/patch` | Inject ephemeral debug containers into Pods per subresource API | Increases Pod observability; still subject to admission and namespace/privilege limits |
| `pods/log: get` | Read Pod log output | Logs can leak tokens/PII if the app logs improperly |
| `secrets: get/list/watch` | Read Secret values directly via API | Direct risk; distinct from **indirect** reads via Pods |
| `serviceaccounts/token: create` | Request TokenRequest tokens for an SA within authorized scope | Mints API credentials directly; distinct from Pod creation |
| `roles/rolebindings/...: create/update` | Modify RBAC permissions within escalation safeguards | Kubernetes enforces `bind/escalate` checks; does not replace Pod-control review |

**Note:** Subresource capabilities depend on specific RBAC rules and cluster policies. This table maps the review surface rather than claiming every Pod creator holds all of them. For `pods/exec` or ephemeral containers, file/process access still depends on container filesystems, process identity, and other boundaries.

### Never Overlook Controllers

```mermaid
flowchart LR
    A["Permitted to patch Deployment"] --> B["Alter spec.template"]
    B --> C["Deployment controller creates new ReplicaSet"]
    C --> D["ReplicaSet creates new Pod"]
    D --> E["Pod runs image/SA/volume per template"]
    F["Admission at Pod CREATE API"] -. "Can reject" .-> D
    G["Admission at Deployment UPDATE"] -. "Can reject early" .-> B
```

A Deployment edit can be **accepted** by the API server while the controller's resulting Pod is **rejected at creation** by Pod Security Admission or another policy. Always audit both **controller templates** and **live Pods / admission events**. Conversely, blocking direct `pods/create` by users is insufficient if users can still edit Deployments/Jobs and let the controller create Pods on their behalf.

## 3. Path A — Creating a Pod and Selecting a Higher-Privilege ServiceAccount

A Pod declares:

```yaml
spec:
  serviceAccountName: report-reader
```

Once created, the Pod uses the ServiceAccount **in the same namespace**. If the Pod receives a valid credential for that SA (e.g., mounted/projected token when configured), its processes can call the Kubernetes API under **the SA's RBAC**, not the Pod creator's RBAC. This mechanism underpins normal Kubernetes operations, yet forms an escalation path if Pod creators are unrestricted in choosing SAs.

Thought experiment:

| Identity | Direct permissions | Risk scope when creating Pods |
| --- | --- | --- |
| CI deployer | `create pods`, no `get secrets` | Can launch workloads referencing same-namespace Secrets/SAs if policy allows |
| Payment app SA | Reads a set of namespace Secrets/APIs | Workloads assigned this SA can exercise those rights given valid credentials |
| Cloud-role-bound SA | Object storage or DB/cloud API rights | Pods can obtain cloud credentials via federation if trust conditions match |

You **cannot** simply set `serviceAccountName` to an SA in another namespace to hijack it directly; a Pod's ServiceAccount must reside in **the same namespace**. However, a same-namespace SA can hold a **ClusterRoleBinding** or broad cloud role extending beyond namespace boundaries, widening impact.

### Token Mechanics and Nuances to Understand

- Modern ServiceAccount tokens are typically **projected, bound, expiring tokens** via TokenRequest. This shrinks credential lifetimes compared to static tokens, yet **does not stop an unauthorized Pod from using the token while valid**.
- `automountServiceAccountToken: false` on Pod/SA stops automatic Kubernetes API token mounting; Pods may still receive explicitly projected tokens, and cloud workload identity integrations follow provider-specific token rules.
- **Having a token** differs from **having permissions**: the API server validates token identity/audience/expiry; RBAC and cloud IAM decide permitted actions.
- Tokens must never enter logs, source code, build args, image layers, or persistent volumes; protect memory/dumps and egress too.

Never treat `runAsNonRoot`, `readOnlyRootFilesystem`, or `drop: ["ALL"]` as barriers against SA selection: they shrink Linux attack surfaces without governing who may **create Pods using which identity**.

## 4. Path B — Referencing Secrets or Data via Pods Without `get secrets`

When permitted to create Pods in a namespace, a creator can reference a **same-namespace** Secret via `volumes[].secret.secretName` or `env[].valueFrom.secretKeyRef`. Kubelet delivers Secret contents to the Pod normally **without the Pod-creating API caller ever invoking `get secrets`**. If the creator also controls the image/command, they can program the container to process that data arbitrarily.

This is an **indirect access** path, not a technique to harvest real Secrets. Lab exercises **create no real Secrets, mount no credentials, and print no sensitive values**.

| Reference path | What data reaches the workload | Required controls |
| --- | --- | --- |
| `volumes[].secret.secretName` | Files inside a secret volume | Admission allowlist for Secrets/SAs/volumes, namespace separation, Pod create limits |
| `env[].valueFrom.secretKeyRef` | Secret values as process environment variables | Restrict Pod template create/edit and log/dump output; consider secret managers |
| `imagePullSecrets` | Registry credentials used internally by kubelet to pull images | Restrict pull-secret declarations, registry allowlists; do not assume directly visible to app |
| `persistentVolumeClaim.claimName` | Data on a PVC mounted into the Pod if storage rules allow | Separate workloads/namespaces, restrict attach/mount, admission, and data ownership |
| `hostPath` or runtime sockets | Host resources if Pod is permitted to mount them | PSA Baseline/Restricted, admission policies, node permissions, runtime hardening |

Pod Security Admission `Restricted` constrains volume types and host privileges, yet **does not enforce a rule that team A may only mount Secret X or use SA Y**. Stopping indirect Secret/SA access requires securing deploy permissions and enforcing specific admission rules/namespace boundaries.

### Defending by Trust Boundary

**Never co-locate high-privilege ServiceAccounts and sensitive Secrets alongside workloads created by untrusted users.** In multi-tenant setups or where CI could be compromised, dedicated namespaces with tailored deploy rules, runtime classes, network/egress policies, and scoped secret access reduce abuse far better than merely denying direct `get secrets`.

## 5. Path C — Editing Workload Controllers or Interacting with Running Pods

An identity holding `update/patch deployments` can indirectly influence Pods in multiple ways:

1. **Swapping the image or command** of a container already running with a powerful SA, then waiting for rollout.
2. **Adding a sidecar container** to the Pod template, sharing the network namespace and any volumes mounted to it.
3. **Changing `serviceAccountName`** in the Pod template so new Pods adopt another SA unless blocked by admission.
4. **Adding volumes/volumeMounts** referencing same-namespace Secrets or PVCs.
5. **Altering log, egress, or endpoint config** to route data along unintended paths.

In most cases, **modifying a running Pod is unnecessary**: core PodSpec attributes are immutable post-create. Updating a Deployment/StatefulSet/DaemonSet Pod template or launching a new Job causes controllers to create **new Pods** with the altered config.

```yaml
# Excerpt ONLY for reviewing Pod template changes;
# DO NOT apply to live workloads in this lesson.
spec:
  template:
    spec:
      serviceAccountName: account-needs-review
      containers:
        - name: app
          image: registry.example.com/team/app@sha256:<approved-digest>
```

Review **who can edit controllers**, who can swap images/digests, who can select SAs, whether admission checks controller templates, and new Pod creation events post-rollout. Combine image signatures/provenance, minimal RBAC, GitOps approvals, and admission across **both controllers and Pod CREATE**.

### `pods/exec` and Ephemeral Containers Are Separate Paths

An identity holding `create pods/exec` can run processes inside existing containers. Even without editing Deployments, it can access process environments, volumes, or files readable by that container. Likewise, `update/patch pods/ephemeralcontainers` can inject debug containers if API/admission permit. Review these permissions **independently** of `create pods`, as "support-only" operator accounts can still reach sensitive workloads.

Never equate ephemeral containers with automatically receiving another container's mounts or node privileges; visibility remains bounded by namespaces, processes, filesystems, LSMs, and policies. Production debugging should always use workflows with clear owners, time limits, logging, and authorized identities.

## 6. RBAC and the Boundaries of Anti-Escalation Safeguards

Kubernetes RBAC includes safeguards preventing users from creating `Roles` exceeding their own privileges or binding `RoleBindings` to arbitrary higher roles without explicit escalation rights like `escalate`/`bind`. **However**, those safeguards do not render `create pods` or `patch deployments` harmless.

For instance, a user blocked from creating a `cluster-admin` `ClusterRoleBinding` directly can still **launch a Pod using an already-privileged SA** if granted workload creation/edit rights and admission fails to constrain that SA. These are two distinct control planes: **modifying RBAC objects** vs. **consuming existing workload identities**.

| Control | Primary boundary | Appropriate verification test |
| --- | --- | --- |
| Kubernetes RBAC | Who may call API verbs/resources/subresources | `kubectl auth can-i` by identity and namespace |
| RBAC `bind`/`escalate` checks | Blocks certain self-privilege grants via RBAC objects | Audit `bind`/`escalate` grants and `kubectl auth can-i`; never attempt unauthorized bindings in labs |
| ServiceAccount token controls | Token issuance, audience, lifetime, automount | Manifests, TokenRequest policies, log/audit, and token exposure reviews |
| Pod Security Admission (PSA) | Baseline/Restricted security context/host/volume rules | Dry-run Pod denied for `hostPID` or `privileged` |
| Validating admission policy/webhook | Constrains Pod spec, SA/Secret/volume, image, and controllers | Targeted positive/negative admission tests |
| Cloud workload identity + IAM | Who may call cloud APIs, federation trusts | Identity annotations/bindings, cloud IAM permissions, audits |
| NetworkPolicy/egress gateway | Network paths open to workloads | Dataplane ALLOW/DENY + flow logs |

**You cannot restrict created Pod names solely using `resourceNames` in a standard `create pods` RBAC rule** as an allowlist for Pods or ServiceAccounts: CREATE authorization does not evaluate `resourceNames` the way operations on existing objects do. Use admission, namespace ownership, and scoped deployment systems to constrain Pod specs.

### Two Common Misconceptions

- "CI has `get secrets: no` so it cannot leak Secrets": false if CI can control workloads permitted to mount/read Secrets.
- "Enabling PSA Restricted closes paths to privileged SAs": false; Restricted governs Pod security attributes, **not per-name SA or Secret authorization**.

## 7. Cloud Workload Identity: Impact Beyond Kubernetes Namespaces

Cloud providers link Kubernetes identities to cloud IAM via mechanisms such as EKS IAM Roles for Service Accounts / Pod Identity, GKE Workload Identity Federation, and Azure AKS Workload Identity. Exact names and conditions vary by mode and service.

Typically the chain looks like:

```mermaid
flowchart LR
    U["User with deploy rights"] --> P["Pod with specific SA"]
    P --> T["Bound token / workload identity token"]
    T --> F["Federation / cloud identity endpoint"]
    F --> I["Cloud IAM role / managed identity"]
    I --> R["Storage, KMS, Queue, DB, or cloud APIs"]
    A["Trust policy + namespace/SA/audience"] -. "Validates binding" .-> F
```

If a workload identity holds broad cloud permissions, **creating a Pod using that SA** or **modifying a Pod template already using that SA** can unlock cloud API access under that identity, depending on token/audience/trust config. Inspecting only Kubernetes `RoleBindings` is therefore insufficient.

**Control both sides:**

- Kubernetes: who can create Pods/edit controllers in the namespace, who can reference that SA, whether the Pod needs tokens, and whether admission constrains specs.
- Cloud: trust policy pinning exact cluster/issuer, namespace/SA subject, and audience; cloud roles limited to exact resources/actions without broad wildcards.
- Runtime: node metadata/role protected, cloud API egress controlled, images trusted, and logs free of credentials.
- Governance: high-privilege SAs never shared with untrusted CI jobs; separate namespaces/clusters by trust tier.

Never treat a cloud-role annotation on a ServiceAccount as proof the Pod successfully obtained credentials; nor assume omitting annotations blocks cloud identities on all providers when metadata or agent paths exist. Verify against the active identity technology and live cloud audits.

## 8. Multi-Layer Defense Control Model

### 8.1 Rule Number One: Narrow Workload Creation and Modification Rights

Never grant `create pods`, `update/patch deployments`, or `create jobs` in namespaces holding sensitive SAs/Secrets just to "keep CI simple." Separate developer namespaces, CI runner namespaces, sensitive app namespaces, and platform system namespaces appropriately.

A safely designed "deployer" Role should:

1. Specify exact resources (which Deployment, which namespace) and verbs (`get`/`patch`/`update`).
2. Avoid granting `create pods` when workflows only update image versions through a reviewed GitOps pipeline.
3. When Deployment edits are necessary, enforce admission rules limiting templates/images/SAs/Secrets/volumes and restrict who can edit those policies.
4. Protect RBAC and label ownership so less-trusted accounts cannot alter namespace labels to bypass policies.
5. Keep `pods/exec`, `pods/portforward`, `pods/attach`, and `pods/ephemeralcontainers` separate, audited, and time-limited.

### 8.2 Separate ServiceAccounts by Duty

- Never share a single SA with a broad `ClusterRoleBinding` across all apps.
- Standard app SAs hold only genuinely needed Kubernetes API rights; by default workloads **need zero** API access.
- When tokens are unneeded, set `automountServiceAccountToken: false` and inject no manual tokens.
- Forbid or strictly gate Pods using special SAs, Cloud IAM roles, and Secret mounts via validating admission.
- Separate Secret/KMS access of payment workloads from UI/CI deployment permissions; avoid sharing namespaces across distinct trust domains.

### 8.3 Admission Must Validate Both Pods and Pod Templates

Whether created directly or by a controller, Pods pass through admission at Pod creation time. Yet validating **immediately on controller template edits** catches misconfigurations early and avoids controller reconciliation retry loops. Policy engines should therefore cover Pod, Deployment, StatefulSet, DaemonSet, Job, and CronJob.

Essential rules:

- Restrict workloads to allowlisted SAs.
- Constrain Secret/PVC mounts and token projections by workload tier.
- Block `privileged`, `hostPath`, host namespaces, host PID, runtime sockets, and unneeded Linux capabilities.
- Enforce approved image registries/digests/signatures and namespace owners.
- Block untrusted identities from editing security policies, exemptions, or service account annotations.
- Fail closed when security evaluation fails; test rollouts/rollbacks to avoid widespread outages.

### 8.4 PSA Is Necessary Yet Insufficient

PSA `Baseline` or `Restricted` enforces key Pod security invariants when `enforce` is active. However, PSA **does not** check `serviceAccountName`, Secret names, cloud IAM bindings, or image signers. Combine dedicated admission policies with RBAC, network controls, secret managers, and inventories.

## 9. Risk and Verification Comparison Table

| Entry path | Conditions making risk real | Primary block | Verification test |
| --- | --- | --- | --- |
| Create Pod with strong SA | `create pods` + same-namespace SA + valid token/trust | Limit Pod creation, admission SA allowlist, separate namespaces | Dry-run with allowed vs. forbidden SAs |
| Create Pod mounting Secret | `create pods` + same-namespace Secret + spec accepted | Secret segmentation, admission Secret refs, restrict deployers | Dry-run manifest referencing a **dummy Secret** |
| Patch Deployment with SA/Secret | `patch deployments` + template control | GitOps approvals, admission on controllers and Pods | Template diff, dry-run, rollout audit |
| Exec into Pod holding secrets | `create pods/exec` + readable process/mounts | Avoid routine `exec`, break-glass, auditing | `kubectl auth can-i`; permission log review |
| Ephemeral debug container | `update pods/ephemeralcontainers` + admission permits | Restrict debug rights and runtime context | RBAC audit, admission tests |
| Create privileged/`hostPath` Pod | Namespace permits Pod creation and host config | PSA Restricted/Baseline and runtime policies | PSA negative dry-run |
| SA bound to broad cloud role | Pod uses SA/trust linked to cloud IAM | Minimal cloud trust/IAM, separate workloads | Cloud IAM review + logs and identity-policy tests |
| Edit admission policies | Rights to manage webhooks/VAPs/namespace exemptions | Role separation, auditing, protect policy controllers | Review grants, break-glass tests |

**Note:** Multiple rows can chain together. For example, a CI bot with `patch deployments` swaps the image on a workload holding a powerful cloud SA, then exfiltrates via normal egress. Assess risk across **permission chains**, not isolated Role rules.

## 10. Lab A — Checking Workload Create/Modify Permissions Without Altering the Cluster

**Objective:** Detect identities capable of controlling Pods or controllers despite lacking direct `get secrets`. Commands are read-only or send `SelfSubjectAccessReview` queries to evaluate permissions; **never** read Secret values or print kubeconfigs/tokens.

### 10.1 Prerequisites

- `kubectl` with valid access to a **cluster/namespace you are authorized to audit**.
- Known namespace, owner, and audit scope limits. Never use an admin identity to guess a CI bot's permissions.
- No debug Pods, new RoleBindings, or customer data queries required.

### 10.2 Check Current Identity

```bash
# Never run kubectl config view --raw as it can print credentials.
kubectl config current-context

# Pick an existing namespace authorized for inspection; e.g., after building Lab B.
NS="wi-escalation-lab"

kubectl auth can-i create pods -n "$NS"
kubectl auth can-i patch deployments.apps -n "$NS"
kubectl auth can-i update deployments.apps -n "$NS"
kubectl auth can-i create jobs.batch -n "$NS"
kubectl auth can-i create pods/exec -n "$NS"
kubectl auth can-i update pods/ephemeralcontainers -n "$NS"
kubectl auth can-i get secrets -n "$NS"
kubectl auth can-i create serviceaccounts/token -n "$NS"
```

**How to interpret:** each `yes` or `no` reflects permissions evaluated at query time. `yes` on `create pods` paired with `no` on `get secrets` is a **review finding** rather than proof of an active exfiltration path: you still must inspect allowed Pod specs, existing SAs/Secrets, admission, runtime, and egress. Errors returning `Forbidden` or connection failures are not valid `no` answers; record `INCONCLUSIVE`.

If performing Lab A **before** Lab B, set `NS` to an **already existing** namespace you are authorized to audit; never create namespaces or alter others' permissions just to run read-only checks.

Also check edit permissions on `Job`/`CronJob`/`StatefulSet`/`DaemonSet` controllers where owned by your team. Holding `patch deployments` does not automatically mean `update deployments`; they are **separate verbs**.

### 10.3 Inventory Workload Metadata and RoleBindings

With authorized `list` rights:

```bash
# Print only names and template SA; never dump env or secret values.
kubectl get deployments -n "$NS" \
  -o custom-columns=NAME:.metadata.name,SA:.spec.template.spec.serviceAccountName

kubectl get pods -n "$NS" \
  -o custom-columns=NAME:.metadata.name,SA:.spec.serviceAccountName,AUTOMOUNT:.spec.automountServiceAccountToken

kubectl get rolebindings -n "$NS"
kubectl get serviceaccounts -n "$NS"
```

Columns may display `<none>` when fields are omitted: Pods normally default to SA `default`, while `automountServiceAccountToken` may default via ServiceAccount/admission. **Never** interpret `<none>` as "no SA/token." For full controller coverage, check `Job`, `CronJob`, and other owned templates; output is only a point-in-time snapshot.

**Lab A evidence:** table recording identity, namespace, each verb, controllable objects, attached workload SAs, protective policies, and unverified items. Record no credentials or Secret `data` contents.

## 11. Lab B — Using ServiceAccounts and a DUMMY ConfigMap to Simulate Identity Selection

This lab **extracts no tokens** and executes no code under a privileged identity. It demonstrates two facts: one ServiceAccount holds permissions distinct from another SA, and the API can accept a Pod **referencing the chosen SA** unless additional policies restrict SA names. Manifest acceptance **does not** prove the Pod obtained credentials or called the API successfully.

### 11.1 Set Up a Namespace and Two Low-Privilege ServiceAccounts

**Requirements:** A test Kubernetes cluster with PSA; account permitted to create namespaces and Roles/RoleBindings in self-owned namespaces. Never alter production namespaces. If the namespace already exists, stop and verify ownership before proceeding.

```bash
kubectl create namespace wi-escalation-lab
kubectl label namespace wi-escalation-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted \
  --overwrite

NS="wi-escalation-lab"

# Create public illustrative data, NOT a Secret.
kubectl create configmap lab-config -n "$NS" \
  --from-literal=note=FAKE_LAB_CONFIG_NO_CREDENTIALS
```

Save `lab-identities.yaml` in **your personal practice directory** (do not add files inside the course materials repository):

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: app-minimal
automountServiceAccountToken: false
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: audit-reader
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: fake-configmap-reader
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["lab-config"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: audit-reader-get-fake-configmap
subjects:
  - kind: ServiceAccount
    name: audit-reader
    namespace: wi-escalation-lab
roleRef:
  kind: Role
  name: fake-configmap-reader
  apiGroup: rbac.authorization.k8s.io
```

```bash
kubectl apply -n "$NS" -f lab-identities.yaml
kubectl get serviceaccounts -n "$NS"
kubectl get rolebindings -n "$NS"
```

Both SAs set `automountServiceAccountToken: false` to prevent automatic Kubernetes API token injection into containers if test Pods are created later. The Role grants `get` solely on **one dummy ConfigMap** in that namespace, with zero Secret permissions and zero lab cloud IAM permissions.

### 11.2 Verify RBAC at the Simulated Identity Level

If the lab runner holds admin-approved **ServiceAccount impersonation** rights:

```bash
AUDIT_SA="system:serviceaccount:wi-escalation-lab:audit-reader"
APP_SA="system:serviceaccount:wi-escalation-lab:app-minimal"

kubectl auth can-i get configmaps \
  --resource-name lab-config -n "$NS" --as="$AUDIT_SA"
kubectl auth can-i get configmaps \
  --resource-name lab-config -n "$NS" --as="$APP_SA"
kubectl auth can-i get secrets -n "$NS" --as="$AUDIT_SA"
kubectl auth can-i create pods -n "$NS" --as="$AUDIT_SA"
```

**Expected in a lab without unexpected bindings:**

| Identity | `get lab-config` | `get Secret` | `create Pod` |
| --- | --- | --- | --- |
| `audit-reader` | `yes` | `no` | `no` |
| `app-minimal` | `no` | `no` | `no` |

These are **theoretical RBAC permissions per identity**, requiring no container tokens. If the API returns `cannot impersonate`, mark **SA permission tests `INCONCLUSIVE`** rather than granting yourself cluster-wide impersonation rights. If results differ, check other RoleBindings/ClusterRoleBindings since RBAC is additive; never alter someone else's bindings.

### 11.3 Dry-Run Pods Using Both SAs — Without Running Containers

Save `pod-app-minimal.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: lab-minimal
spec:
  serviceAccountName: app-minimal
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 30"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Save `pod-audit-reader.yaml` with the same security posture, changing only Pod name and SA:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: lab-audit-reader
spec:
  serviceAccountName: audit-reader
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 30"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Run **server-side dry-run** without creating live Pods:

```bash
kubectl apply --dry-run=server -n "$NS" -f pod-app-minimal.yaml
kubectl apply --dry-run=server -n "$NS" -f pod-audit-reader.yaml
```

**Interpreting results:**

- If both manifests are accepted, current admission lets the API caller select either SA in this test. **This indicates an SA allowlist policy should be considered**, without yet proving `audit-reader`'s permissions were exercised.
- If the second manifest is rejected by a dedicated SA-restricting policy, that can serve as **positive evidence of control enforcement**; record the exact policy/violation.
- If rejected due to missing `create pods`, image policies, invalid YAML, or API connection errors, mark **SA allowlist `INCONCLUSIVE`**; never record `PASS`.
- Because both Pods set `automountServiceAccountToken: false`, no API token is provided here. **Do not** add token-reading/printing steps to prove "escalation."

### 11.4 Lab B Conclusion

`audit-reader`'s Role only grants `get` on one dummy ConfigMap, yet an API caller permitted to create Pods can **request a Pod running under that SA name** unless explicit guardrails forbid it. In real environments, impact escalates severely if the SA carries ClusterRoleBindings or broad cloud roles with issued tokens. Therefore restrict **SA selection, data mounts, and template edits** via policy rather than checking `get secrets` alone.

## 12. Lab C — Using Pod Security Admission to Block One Host Path

This lab demonstrates a **separate** defense layer: even when an account can create Pods, Restricted admission rejects dangerous settings like `hostPID: true`. PSA **does not filter by SA name**, so never use this lab's outcome to claim `audit-reader` selection is blocked.

### 12.1 Manifest That Must Be Denied

Save `pod-hostpid-denied.yaml` (strictly in the lab namespace):

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: hostpid-denied
spec:
  hostPID: true
  serviceAccountName: app-minimal
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 30"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

```bash
set -euo pipefail
NS="wi-escalation-lab"

if kubectl apply --dry-run=server -n "$NS" \
     -f pod-hostpid-denied.yaml > psa-denial.txt 2>&1; then
  printf '%s\n' 'FAIL: hostPID Pod was admitted' >&2
  exit 1
elif grep -q 'violates PodSecurity' psa-denial.txt &&
     grep -Eq 'host namespaces|hostPID' psa-denial.txt; then
  printf '%s\n' 'PASS: PodSecurity denied hostPID'
else
  printf '%s\n' 'INCONCLUSIVE: failure not proven to be PodSecurity' >&2
  cat psa-denial.txt >&2
  exit 1
fi
```

**Expected output:** A Pod Security Admission `restricted` error citing host namespaces—not a parser, RBAC, or API connectivity error. The positive check with `pod-app-minimal.yaml` from Lab B must pass (absent other blocking rules) so you confirm not every Pod is indiscriminately blocked.

### 12.2 Lesson Learned

PSA Restricted is vital for curbing host access. Yet a Pod **without `hostPID`** can still pick an unauthorized SA or Secret unless dedicated policies restrict them. Apply **defense in depth**: workload create/edit permissions + SA/Secret restrictions + Pod Security + cloud IAM/network controls.

### 12.3 Clean Up the Lab Namespace

After verifying no other users' resources exist inside the namespace you created:

```bash
kubectl delete namespace wi-escalation-lab
```

Never run this against shared namespaces. The `.yaml` files and `psa-denial.txt` here are **local practice artifacts**; this lesson does not ask to commit them into the course repository. Never publish log outputs containing internal IDs or IPs.

## 13. Example Admission Policy Blocking Unapproved ServiceAccounts

**Architecture example — do not run in the default lab:** Kubernetes `ValidatingAdmissionPolicy` with CEL can restrict Pods in **explicitly opt-in labeled namespaces** to SA `app-minimal` only. Creating `ValidatingAdmissionPolicy` and `ValidatingAdmissionPolicyBinding` is a **cluster-scoped** action; only authorized platform admins should test it in a staging cluster with rollback after confirming Kubernetes version and provider support.

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: require-app-minimal-sa
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE"]
        resources: ["pods"]
  validations:
    - expression: "has(object.spec.serviceAccountName) && object.spec.serviceAccountName == 'app-minimal'"
      message: "Pod must explicitly use ServiceAccount app-minimal"
---
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: require-app-minimal-sa-binding
spec:
  policyName: require-app-minimal-sa
  validationActions: [Deny]
  matchResources:
    namespaceSelector:
      matchLabels:
        security.example.com/sa-policy: "lab-only"
```

**Explanation:**

- `matchConstraints` matches **Pod CREATE** requests; the binding matches only namespaces labeled `security.example.com/sa-policy=lab-only`.
- The expression requires `serviceAccountName` to be present and equal to `app-minimal`, intentionally rejecting even `default`. Field-defaulting interactions and policy order must be tested on your specific cluster.
- `failurePolicy: Fail` fails closed if policy evaluation fails per Kubernetes semantics. Protect permissions to edit policies, bindings, and namespace labels so untrusted accounts cannot opt out.
- An `audit-reader` Pod tested in Lab B **will** be blocked if a platform admin applies this policy and labels the test namespace; this differs from PSA Restricted.
- This policy binds only **Pod CREATE**. Deployment/Job controller templates may pass API updates and fail later when the controller creates Pods. In production, add admission covering **Deployment/StatefulSet/DaemonSet/Job/CronJob templates** as well, and verify all Pod creation paths.

Never attach `lab-only` labels haphazardly to production namespaces, nor alter shared-cluster `ValidatingAdmissionPolicy` objects for exercises. Where this API is unavailable, use an organization-approved policy engine (e.g., Gatekeeper/Kyverno) with equivalent tests and verified fail-closed behavior.

### Policy Test Matrix Once Installed by Admin in Staging

| Case | Expected | Evidence |
| --- | --- | --- |
| Pod `serviceAccountName: app-minimal` in opt-in namespace | ALLOW if passing other admission checks | Server dry-run accepts |
| Pod `serviceAccountName: audit-reader` in opt-in namespace | DENY | VAP rejection naming exact policy/expression |
| Pod omitting `serviceAccountName` in opt-in namespace | DENY per example rule | Policy rejection; check defaulting |
| Pod `hostPID: true` | DENY by PSA Restricted | PodSecurity violation error |
| Controller template changed to forbidden SA | DENY early if controller policy exists; otherwise Pod creation blocked | Admission logs + controller events |
| Low-privilege account tries editing exemption label/policy | DENY by RBAC/admission | `kubectl auth can-i` and audit |

**Never treat one passing test as proof the whole cluster is secure.** Verify every namespace/team, controller path, and exception, ensuring policies do not break legitimate rollouts.

## 14. Designing CI/CD and GitOps So Deploy Tokens Do Not Become Elevated Privileges

Pipelines and GitOps controllers commonly need to create or update workloads. If a CI token leaks via build logs, third-party actions, runners, or artifacts, attackers can abuse those deployment rights. Blast radius depends on **the bot's RBAC**, target namespaces, workload ServiceAccounts, and admission.

### Separation-of-Duties Pattern

```mermaid
flowchart LR
    D["Developer PR"] --> R["Review + static policy checks"]
    R --> CI["CI build, scan, SBOM, sign image"]
    CI --> REG["Immutable registry artifact by digest"]
    REG --> G["GitOps controller with scoped deploy rights"]
    G --> ADM["Admission verifies image, SA, and Pod security"]
    ADM --> POD["Pod runs minimal SA"]
    LOG["Audit + policy alerts"] -. "Monitors" .-> G
    LOG -. "Monitors" .-> ADM
```

Instead of granting CI a `cluster-admin` token, split responsibilities:

| Component | Recommended permissions | Avoid |
| --- | --- | --- |
| Build runner | Pull source, push images to staging registry, generate SBOMs/attestations | Admin kubeconfigs, production cloud roles, reading all Secrets |
| Release approver | Approve inspected artifact digests and manifests | Arbitrary rights to alter admission policies or RoleBindings |
| GitOps controller | Update only owned namespaces/workloads; scoped by resource | Rights to create privileged Pods / unapproved SAs or unneeded cluster-wide rights |
| Workload ServiceAccount | Access exact Kubernetes/cloud APIs needed by the app | Shared cloud owner roles, reading unrelated Secrets |
| Policy controller | Enforce image/Pod template checks, limit exemptions | Allowing less-trusted CI to edit policies/bindings |
| Incident break-glass | Approved temporary access, audited, time-bounded | Non-expiring admin credentials stored in repositories |

### Verify Manifests Rather Than Roles Alone

A Deployment PR can swap `serviceAccountName` or Secret references without touching a single RoleBinding. Therefore, CI/GitOps gates must inspect changes to:

- Does `spec.template.spec.serviceAccountName` stay within the allowlist?
- Are `containers[].image`, `initContainers[].image`, and commands allowed, with verified digests?
- Do `volumes[].secret`, `projected`, `persistentVolumeClaim`, or `hostPath` exceed permissions?
- Did `automountServiceAccountToken`, `securityContext`, capabilities, or host namespaces change?
- Does `env[].valueFrom` point to a different Secret? Are plaintext Secret values present in manifests/logs?
- Did cloud IAM permissions for the SA, trust subject, or audience shift via annotations/identity bindings?

Linters/schema checks verify only structure. Proving enforcement requires running **negative admission tests in staging** and checking controller rollout events when new workloads spin up.

### Release Gate Test Scenarios

| Test ID | Action | Expected |
| --- | --- | --- |
| `SA-ALLOW` | Approved Pod/Deployment uses its right app SA | ALLOW |
| `SA-DENY` | Pod specifies an unapproved SA | DENY citing exact admission rule |
| `SECRET-DENY` | Pod references a **dummy Secret name outside allowlist** | DENY without creating/reading real Secrets |
| `IMAGE-DENY` | Unapproved dummy image digest or signer | DENY |
| `HOST-DENY` | Pod sets `hostPID: true` or sensitive `hostPath` | DENY by PSA/policy |
| `CONTROLLER-DENY` | Patch Deployment template changing SA | DENY early or Pod CREATE denied with evidence |
| `RBAC-DENY` | CI bot requests `get secrets` or `create clusterrolebindings` | NO |
| `WORKLOAD-ALLOW` | Normal workload deploys with approved SA and expected flows | ALLOW, app Ready |

**Fail closed:** when probes fail due to missing permissions, broken webhooks, or unavailable policy engines, report `INCONCLUSIVE`/`FAIL` per organizational standards; never silently skip checks to turn pipelines green.

## 15. Auditing and Detecting Signs of Workload Privilege Abuse

### 15.1 Logs to Correlate

| Signal | What to look for | Limitation |
| --- | --- | --- |
| Kubernetes API audit | `create pods`, `patch/update deployments`, `create jobs`, `pods/exec`, `pods/ephemeralcontainers`, `serviceaccounts/token` | Requires control-plane auditing at suitable level/retention |
| Admission logs | Pods rejected for SA/Secret/host privileges/image policy | A denial by one rule does not prove another rule was tested |
| GitOps/CI audit | Who approved rollouts, image digests, template diffs | Must map CI identity ↔ commit ↔ Kubernetes verb |
| Cloud IAM audit | Which cloud rights were used by SA/workload, which objects accessed | Does not replace Kubernetes RBAC audits |
| CNI/egress flows | Pods connecting to unusual APIs, metadata endpoints, or non-allowlisted hosts | NATted flows require correlating Pod identity via CNI/gateway |
| Runtime signals | Anomalous processes, host socket mounts, unexpected execution | Agent/managed runtime coverage limits exist |
| Secret manager / KMS audit | Unusual secret/key retrievals | Must know which secrets are normally mounted/read by the app |

For `patch deployments` events, record **API principal, namespace/name, verb, `resourceVersion`, request/response status, timestamp, and GitOps revision**, then diff templates before/after. If audits record only resource names without patch bodies due to log-minimization policies, retrieve diffs from GitOps history or trusted config snapshots; never casually raise audit log levels if it leaks Secrets into audit storage.

### 15.2 High-Value Alerts

- CI bot directly creates Pods in namespaces normally deployed exclusively via GitOps.
- `serviceAccountName` switches from `app-minimal` to a high-privilege SA, especially alongside image, command, or Secret mount changes.
- Sudden addition of `imagePullSecrets`, volume mounts, or `hostPath` to a Pod template.
- `pods/exec`/`ephemeralcontainers` activity on secret-bearing workloads without an open debug ticket.
- An SA not normally calling the Kubernetes API starts invoking `list secrets`, creating Pods, editing RBAC, or making unusual cloud API calls.
- Admission policies, namespace exemptions, or RoleBindings modified outside approval windows.
- Node/CNI logs showing traffic to metadata endpoints or external destinations outside allowlists.

Do not assume every debug action or rollout is an attack; verify against identity, change tickets, git revisions, and business context. Still maintain **incident workflows for unauthorized activity** rather than ignoring signals because "it's managed Kubernetes."

## 16. Incident Response: Exposed CI Token and Unknown Pods Appearing

Suppose a CI bot holds permission to modify Deployments in a namespace running an app with cloud workload identity. An out-of-band change appears: the Deployment's image/command changed and outbound traffic spiked.

### Owner-Driven Response Sequence

1. **Confirm and preserve evidence:** Record cluster/namespace, resource UID, Pod UID, image digest, SA, RoleBindings, controller owner references, commit/GitOps revision, audit timestamps, and cloud IAM/flow logs. Never paste tokens into tickets.
2. **Identify abused permissions:** Which API caller executed `patch/update`, which RoleBinding or ClusterRoleBinding granted it, and how admission allowed the Pod.
3. **Contain:** Per runbook, revoke the CI token, halt further deployments, restrict egress, and isolate suspect workloads while weighing availability and evidence preservation.
4. **Revoke credentials and permissions:** Rotate credentials; audit SA projected tokens, cloud trust roles, Secret/KMS access, and node metadata exposure; check for cross-namespace/cross-cluster paths.
5. **Analyze data abuse:** Inspect Pod creations, Secret/volume refs, `pods/exec`, cloud API calls, and egress destinations within the suspect window. Never inspect real customer data beyond authorization "just to check."
6. **Remediate:** Restore manifests from approved source, rebuild/scan/sign images, enforce admission allowlists for SAs/Secrets, tighten CI permissions, and strengthen GitOps approvals.
7. **Re-verify:** Run `SA-ALLOW/SA-DENY`, host-privilege denials, RBAC checks, and traffic tests; confirm no unauthorized workloads remain running.
8. **Postmortem:** Document root cause, blast radius, abused permissions, remediation deadlines, owners, and recurrence alerts.

Never indiscriminately delete every strange Pod if it destroys forensic state, nor leave active data-exfiltrating Pods running indefinitely; isolation, snapshots, log capture, or termination must follow incident-commander and forensic policies. For managed node/control-plane or cloud identity backend aspects, open a scoped provider case; fixing Roles/Pods remains the organization's operational responsibility.

### Limits of Rotating Only the ServiceAccount Token

Bound tokens have lifetimes and Pod bindings, yet an incident may involve **temporary cloud credentials**, static Secrets, altered images, or overly broad IAM trusts. Deleting Pods or rotating tokens alone does not guarantee permissions are revoked across all systems. Inspect cloud IAM sessions, issued credentials, backups/logs, and downstream applications consuming the data.

## 17. Troubleshooting Unexpected Results

| Observation | Likely explanation | Safe verification |
| --- | --- | --- |
| `kubectl auth can-i get secrets` returns `no`, yet policy flags risk | Identity holds `create pods` or `patch deployments` | Inspect Roles, controller templates, and SA/Secret admission |
| Dry-run Pod using `audit-reader` succeeds | No SA allowlist policy active, or namespace lacks policy label | Inspect admission decisions/namespace labels; does not prove token usability |
| Dry-run Pod using `audit-reader` fails | VAP/webhook, PSA, or unrelated RBAC error | Read exact rule/error; distinguish `DENY` from `INCONCLUSIVE` |
| RoleBinding grants `get` ConfigMap yet `can-i --as` returns Forbidden | Tester lacks `impersonate` | Have an authorized operator test; never widen cluster permissions |
| `automountServiceAccountToken: false` yet app gets cloud credentials | Cloud identity uses a separate projected token or credential path | Inspect actual provider/token setup and IAM audits |
| Deployment update accepted yet new Pods fail to run | Pod CREATE rejected by admission, image pull error, or scheduling failure | Check Deployment/ReplicaSet events and Pod admission |
| Direct Pod update rejected by API | Most PodSpec fields are immutable post-create | Distinguish editing Pods directly vs. editing controller Pod templates |
| PSA Restricted active yet Pod still picks a privileged SA | PSA does not govern SA names | Install/test dedicated SA allowlist policies |
| Admission logs missing during incident | Audit/admission logging disabled, missing rights, or retention expired | Configure telemetry with platform team; never assume zero events occurred |
| Pod uses same-namespace SA yet has cross-namespace/cloud rights | SA holds a ClusterRoleBinding or cloud trust | Audit cluster rolebindings and out-of-namespace IAM roles |
| Adding SA policy breaks all rollouts | Overly strict rule, different `default` SA, missing controller template coverage | Test in staging, allowlist per service owner, keep reviewed rollback |

## 18. Checklist for Preventing Workload-Mediated Escalation Paths

- [ ] Inventoried all identities holding `create pods`, `patch/update deployments`, Jobs/CronJobs, and debug subresources.
- [ ] User/CI/GitOps permissions scoped strictly by namespace, resource, and verbs; never use `cluster-admin` for deploy bots.
- [ ] Inspected **indirect paths** even when `get secrets` returns `no`; never read Role rules solely at face value.
- [ ] Namespaces containing sensitive SAs/Secrets/cloud roles forbid untrusted accounts from creating/modifying arbitrary workloads.
- [ ] SAs have clear owners and appropriate scopes; high-privilege SAs are never shared across trust domains.
- [ ] Pods not calling the Kubernetes API set `automountServiceAccountToken: false`; needed tokens enforce proper audiences/TTLs/rotation.
- [ ] Admission constrains `serviceAccountName` per workload and namespace; positive/negative tested with dummy SAs.
- [ ] Policies constrain Secret/PVC/`hostPath` mounts, projected volumes, image registries/digests/signatures, and key Pod template fields.
- [ ] PSA `enforce=baseline/restricted` enabled on appropriate namespaces, with owned/expiring/audited exceptions; never confused with SA authorization.
- [ ] Admission covers controller-created Pods and, where needed, Deployment/StatefulSet/DaemonSet/Job/CronJob template validation.
- [ ] `pods/exec`, `pods/attach`, `pods/portforward`, `pods/ephemeralcontainers`, and `pods/log` reviewed independently.
- [ ] Cloud workload identity trust conditions match exact cluster/issuer/SA/namespace/audience; cloud resource permissions minimal.
- [ ] Node/metadata endpoints, runtime sockets, and CNI/network egress protected from untrusted workloads.
- [ ] RBAC role bindings, admission controllers, namespace policy labels, and cloud IAM audited with restricted mutation rights.
- [ ] CI/CD avoids long-lived kubeconfigs or cloud credentials in images/logs/artifacts; GitOps approves image digests and manifest diffs.
- [ ] Negative tests: unapproved SA denied; `hostPID`/`privileged` denied; policy-violating image/Secret refs denied.
- [ ] Positive tests: valid SA/image/policy workloads deploy and serve normally without tightening-induced outages.
- [ ] `Forbidden` results from missing tester rights, API errors, or unclear webhooks marked `INCONCLUSIVE`, never `PASS`.
- [ ] Alerts trigger on unexpected Pod template edits, direct Pod creation, ephemeral containers, and cloud role usage.
- [ ] Runbooks cover isolating workloads, revoking CI/SA/cloud credentials, assessing blast radius, and restoring from verified manifests/images.

## 19. Self-Check Questions

1. Why is an account returning `get secrets: no` still a risk if it holds `create pods`?
2. What identity does `serviceAccountName` define? Is it synonymous with the container's Linux UID?
3. Can a Pod directly reference a ServiceAccount in another namespace? If not, how can cross-namespace permissions still arise?
4. Why does `automountServiceAccountToken: false` lower risk without replacing an admission SA allowlist?
5. What is the difference between **creating a Pod directly** and **editing a Deployment's Pod template**?
6. Why can a policy checking only `pods/create` while ignoring controller templates still cause operational failures?
7. What indirect risks can `pods/exec`, `pods/ephemeralcontainers`, and `pods/log` introduce?
8. Why does RBAC blocking `ClusterRoleBinding` creation not guarantee an actor cannot leverage a privileged SA?
9. Which risks does Pod Security Admission Restricted block? Does it block selecting SA names or app Secret references?
10. With a Role granting `get` on one dummy ConfigMap, does `kubectl auth can-i --as` prove the Pod received a token and exercised that permission?
11. In the dry-run lab, what does `Forbidden: cannot impersonate` mean? May you record "the SA lacks permissions"?
12. When an SA links to cloud workload identity, which trust constraints beyond Kubernetes RBAC must be checked?
13. Why is a CI pipeline needing only image updates yet holding `patch deployments` in a payments namespace an escalation path?
14. To block Pods from using unapproved SAs, what must admission inspect and across which resource types?
15. If a Deployment update succeeds yet Pods fail creation due to policy, where do you collect evidence?
16. When a CI token is suspected exposed, what sequence prevents abuse while preserving evidence?

## Official References

- [Kubernetes — RBAC authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): Roles/RoleBindings, resource/subresource permissions, `bind`, and `escalate`.
- [Kubernetes — Using RBAC authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): permission checking examples and additive mechanics.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): Pod identities and token behavior.
- [Kubernetes — ServiceAccount admin tasks](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/): projected tokens, TokenRequest, and SA configuration.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): Secret refs in Pods, Pod-creation risks, and namespace scope.
- [Kubernetes — Secrets good practices](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): limiting rights, avoiding Secret exposure, and workload segmentation.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted and host access limits.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): `enforce`, `warn`, `audit`, and exceptions.
- [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/): CEL expressions, policy/binding, and validation actions.
- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/): lifecycle and admission stages.
- [Kubernetes — Ephemeral Containers](https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/): debug containers and constraints.
- [Kubernetes — Audit](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): Kubernetes API audit trail.

**Takeaway:** In Kubernetes, **permission to create Pods or modify workloads is permission to shape the runtime environment and the identity a workload assumes**. An isolated `get secrets: no` check does not prove safety if paths remain to create Pods mounting Secrets, select privileged SAs, or mutate controller templates. Stopping escalation requires combining minimal RBAC, SA/cloud IAM segmentation, admission on both Pods **and** controller templates, PSA, image trust, network controls, and controlled tests. Practice in lab namespaces with dummy data, preserve evidence, and never access real credentials.
