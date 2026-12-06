# Distinguishing Admission Checks from Auditing Existing Resources

## 1. Why Does Enabling a New Policy Not Immediately Bring Old Resources into Compliance?

Suppose namespace `orders` already holds three Pods created last week. These Pods do not declare `runAsNonRoot: true` and do not fully satisfy **Pod Security Standards Restricted**. Today, the platform team updates the namespace labels:

```yaml
metadata:
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
```

A common question immediately follows: **Will the three running Pods be automatically deleted, evicted, or patched with a new `securityContext`?**

**No.** Pod Security Admission (PSA) enforces controls **at the moment matching API requests are processed**, not as a background engine continuously editing or deleting existing Pods. Older Pods can keep running while any new Pod with the same spec is rejected on its next `CREATE`. When changing the `enforce` label, PSA may **warn about noncompliant existing Pods**, yet that does not remediate or evict them.

This marks a critical distinction between:

- **Admission check (request-time enforcement):** evaluates an API request as it traverses `kube-apiserver` and admits, warns, mutates, or denies it according to the configured mechanism.
- **Auditing existing resources (inventory/compliance assessment):** scans already-stored objects against policies to generate reports and drift findings.
- **Desired-state reconciliation (controller reconciliation):** a controller watches actual state and takes action toward controller-managed desired state.
- **Remediation:** operators or approved automation fix manifests, roll out updates, or replace objects—which spawns replacement Pods that then traverse admission.

This lesson belongs to the **Admission and Policies** chapter of **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. The module develops end-to-end Kubernetes understanding across Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling—deploying, updating, monitoring, and troubleshooting workloads under **desired state** and **safe operation** principles.

### Learning Objectives

By the end of this lesson, you will be able to:

1. Distinguish **request-time admission decisions** from **auditing stored objects** and **controller reconciliation**.
2. Explain why new policies typically do not apply retroactively to existing resources, yet future `CREATE`/`UPDATE` operations can be blocked.
3. Distinguish PSA `enforce`, `warn`, and `audit` from **background audit**; recognize that `audit` in PSA does not mean cluster-wide scanning.
4. Weigh trade-offs among ValidatingAdmissionPolicy (CEL), admission webhooks, and dedicated policy audit scanners.
5. Understand what `server-side dry-run` verifies and why it cannot replace inventory or background scans.
6. Design a policy rollout plan that avoids breaking Deployments, StatefulSets, DaemonSets, Jobs, and autoscaling.
7. Run a hands-on lab showing an existing Pod surviving a namespace switch from `baseline` to `restricted`, while a new noncompliant Pod is denied at admission.
8. Write a checklist and runbook to verify compliance, remediate violations, and prove true cluster state.

## 2. Three Lifecycles: Admission, Audit, and Reconciliation

### 2.1. Processing Flow Diagram

```mermaid
flowchart TD
    U["kubectl / GitOps / controller"] --> API["kube-apiserver receives request"]
    API --> ID["Authentication & authorization"]
    ID --> ADM{"Admission/validation applies?"}
    ADM -->|"Denied"| REJ["API error: object not persisted for this request"]
    ADM -->|"Accepted"| STORE["Object persisted / API response"]
    STORE --> ETCD["Set of existing stored objects"]
    ETCD --> CTRL["Controller reconciliation: desired vs actual"]
    CTRL -->|"Create/update new Pod"| API
    ETCD --> AUD["Separately configured audit/compliance scan"]
    AUD --> REPORT["Findings: compliant / violation / unknown"]
    REPORT --> OWNER["Owner review + controlled remediation"]
    OWNER -->|"Controlled patch/rollout/recreate"| API
```

Notice how **different arrows produce different behaviors**:

- `kube-apiserver` processes the **request** and enforces policies applicable to that request.
- Inventory scans only **read** objects; reading via `GET`/`LIST` does not trigger admission rules scoped to `CREATE`/`UPDATE`.
- Controllers like Deployment controller continuously reconcile Pods to preserve replica counts. **Newly spawned Pods hit current admission**, even if the parent Deployment was created long ago.
- Fixing violations normally requires owners to update desired state (manifests/GitOps) and run controlled rollouts/replacements—not merely toggling a policy on.

### 2.2. Core Comparison Table

| Question | Request-Time Admission | Existing-State Audit / Inventory | Controller Reconciliation |
| --- | --- | --- | --- |
| **When does it run?** | When API receives a matching operation | On schedule, trigger, or configured scan cycle | Continuously / event-driven via controller queues |
| **Inputs?** | `UserInfo`, operation, old/new object, namespace, policy | Stored objects, inventory, policy, collected scan context | Desired state and observed state per controller |
| **What does it do?** | Mutate/allow/warn/deny per mechanism | List violations, generate reports and metrics | Create/update/delete controller-owned resources |
| **Blocks requests immediately?** | **Yes**, under enforcing policies | **No**, only detects unless paired with separate automation | Does not act as an authorizer/admission gate |
| **Auto-fixes existing Pods?** | **Not automatically** | **No**, if audit-only | May replace Pods toward desired state, but never auto-patches security ad hoc |
| **Touches old resources?** | Only when an old resource receives a matched new request | **Yes**, if the scanner covers that resource type | Yes, within controller ownership scope |
| **Safety checks needed?** | `failurePolicy`, availability, scope, dry-run | Coverage, staleness, missing identity/context | Rollouts, availability, PDB/quorum, rollback |

A reliable Kubernetes security program requires **at least admission-gate checks and inventory assessment of existing resources**. With admission alone, legacy noncompliant objects stay unflagged. With scanning alone, errors are logged while new noncompliant objects keep getting created until enforcement turns on.

## 3. What Does `kube-apiserver` Admission Actually Check?

### 3.1. Authentication and Authorization Always Come Before Admission

In the typical sequence:

```text
HTTPS API request
    ↓
Authentication: who is the caller?
    ↓
Authorization: allowed this verb/resource/namespace?
    ↓
Admission (if the operation is handled by a plugin/policy)
    ↓
API object validation + storage/read response
    ↓
Controllers / scheduler / kubelet (asynchronous)
```

This diagram is a **conceptual model**. Request parsing, version conversion, schema/defaulting, mutating/validating admission, and object validation each occur at specific points depending on the API/resource. Never use a simplified flowchart to claim every technical schema check always runs after admission.

For example, a user lacking `create pods` receives `403 Forbidden` from authorization **before** PodSecurity or validating webhooks ever evaluate the Pod. Conversely, a user with `create pods` submitting a privileged Pod into a Restricted namespace gets `Forbidden: violates PodSecurity` from admission.

### 3.2. Not Every API Operation Passes Through Admission Policy

**Admission controllers/webhooks typically run on mutating API operations**, such as:

- `CREATE`: creating Pods, ConfigMaps, Deployments, or custom resources.
- `UPDATE`: modifying fields, including patch requests mapped to `UPDATE` at admission.
- `DELETE`: some admission mechanisms/rules intercept deletions.
- `CONNECT`: connecting to subresources such as `exec`/`attach`/`port-forward` depending on API/admission support.

Standard read actions **`GET`, `LIST`, and `WATCH` do not traverse mutating/validating admission webhooks to re-evaluate object specs**. Protect read access using **authorization (RBAC, authorizer)** and data permissions; to inspect compliance of stored objects, actively read/scan them.

**Important:** webhooks and policies have their own `operations`/match rules, selectors, and API versions. Having a webhook installed never implies every `CREATE/UPDATE/DELETE/CONNECT` across every resource is inspected. Verify via both the configuration *and* a real request test inside the target scope.

### 3.3. Mutating vs. Validating Admission

- **Mutating admission** defaults or modifies objects before persistence within configured bounds—for example `LimitRanger` injecting namespace resource defaults.
- **Validating admission** decides whether the object/operation passes, or emits warnings/audit annotations depending on the mechanism; it **never edits existing stored objects on its own**.
- A webhook or CEL policy reports violations for the **current request**. Never mistake it for a queue of "historical violations waiting to self-heal".

If someone created a Deployment yesterday and you add a validating policy requiring label `owner` today, the policy does not backfill `owner` onto yesterday's Deployment. When a matched `UPDATE` arrives later, the policy can reject it if the resulting object still lacks `owner`—**even when editing an unrelated field**—unless the policy explicitly exempts it, compares `oldObject`, or applies a migration strategy.

### 3.4. API Acceptance Does Not Mean the Workload Is Ready

Admission accepting a Deployment means the Deployment write request passed checks and was stored. Controllers must still create the ReplicaSet and Pods, the scheduler must place them, kubelet must pull images, and containers must pass readiness probes. Each Pod generated by the controller still goes through admission **as its own request**.

Hence:

```text
Deployment object: exists, accepted
ReplicaSet desired replicas: 3
Pod create: denied by new admission policy
Actual Ready Pods: 0
```

This scenario is entirely possible and consistent. Never inspect only `kubectl apply deployment.yaml` exit status while ignoring ReplicaSet and Pod Events.

## 4. Policy Changes, Old Objects Remain: Cases to Distinguish

### 4.1. New Policies Do Not Apply Retroactively to Stored Objects

Suppose a namespace previously permitted Pods lacking `securityContext.runAsNonRoot`. The platform team then applies PSA Restricted:

```text
T0: CREATE Pod legacy-a → permitted under prior policy
T1: Pod legacy-a Running
T2: Namespace enforce=restricted
T3: legacy-a can keep Running; no auto-eviction
T4: CREATE Pod legacy-b with same spec → rejected by PSA
```

At T2, PSA can emit **warnings about existing Pods** during the namespace label update; that helps operators gauge impact and is **not remediation**.

For PodSecurity, exact `CREATE/UPDATE` behavior also depends on **version, operation, and which fields change**. Never assume every `UPDATE` on old objects matches Pod creation identically; test against the target policy version and operation.

### 4.2. Old Pods Keep Running, While Controller-Spawned Pods Get Blocked

Suppose an existing Deployment runs 2 Pods failing Restricted, and today the namespace switches to `enforce=restricted`:

- **No rollout, scaling, or restart:** those 2 old Pods can stay Running.
- **A Pod dies or its node fails:** ReplicaSet attempts to create a replacement Pod; admission rejects it if the template remains noncompliant.
- **HPA scale-out:** HPA raises desired replicas, yet extra Pods fail admission.
- **Image rollout:** Deployment/ReplicaSet spawns new Pods; without a fixed template, the rollout stalls.
- **Scale-down:** deleting old Pods succeeds, with zero guarantee scaling back up will succeed.

Thus, promoting warn/audit to enforce carries **delayed availability risk**. Seeing "2 Pods Running right now" does not prove the migration is safe.

### 4.3. Can `UPDATE` Be Blocked on Old Objects?

Yes, if a policy covers `UPDATE` and the updated object breaks the rule. A validating webhook requiring label `team` on every ConfigMap in a namespace can reject an update to an unlabeled legacy ConfigMap—even when the user only edits an unrelated data key.

A transitional policy may inspect `oldObject`, distinguish legacy vs. new objects, or allow updates that do not worsen compliance during migration, depending on the engine. Never create indefinite blanket exemptions for "all legacy objects", or debt persists forever.

### 4.4. Parent Controllers (Deployment) vs. Child Pods

Pod Security policies target Pod admission. A controller resource like a Deployment can exist or be updated even though **its Pod template will fail when the ReplicaSet creates Pods**. Some create/update workflows emit **warnings** for Pod templates, but never treat a warning—or lack thereof—as proof child Pods will succeed.

When auditing legacy state, check **both running Pods and Pod templates** across Deployments, StatefulSets, DaemonSets, Jobs, and CronJobs; scanning only Running Pods misses future recreation failures.

### 4.5. Stored Objects Can Diverge from Runtime Reality

Even when stored resources pass admission, runtime or external state can drift. A Secret rotated in the API leaves running containers using stale environment variables; a NetworkPolicy exists yet CNI fails to enforce it; a valid Deployment leaves Pods Pending at the scheduler. **Admission compliance is not runtime compliance or data-plane enforcement.**

## 5. PSA: `enforce`, `warn`, and `audit` Are Not a "Background Audit"

### 5.1. Three PSA Modes

A namespace can configure independently:

```yaml
metadata:
  labels:
    pod-security.kubernetes.io/enforce: baseline
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: latest
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: latest
```

| Mode | Effect on Matching Request | Auto-Scans and Fixes All Old Pods? |
| --- | --- | --- |
| `enforce` | May **reject** noncompliant Pods | **No** |
| `warn` | Returns warnings to clients on violation | **No** |
| `audit` | Adds annotations to audit events for matched requests per configured audit policy | **No** |

**Critical warning:** **`audit` in PSA** does not mean "a scheduled job lists every Pod and builds a compliance report". It is strictly a mode annotating **processed API request audit events**, and visibility depends on cluster audit logging being enabled and collected.

### 5.2. Tightening `enforce` Can Emit Warnings About Existing Pods

When tightening PSA labels on a namespace, Kubernetes can **inspect existing Pods to return warnings** listing those that violate the new level. That is an immediate impact-assessment aid at label-edit time—not proof those Pods were evicted, patched with new `securityContext` values, or enrolled in ongoing background scans.

Never mistake "namespace label applied cleanly with warnings" for completed migration. Follow up with **Pod and workload template inventory**, a remediation backlog, and verified rollouts/recreations.

### 5.3. Standard Versions and Exemptions

`enforce-version: latest` is convenient in labs, yet production should evaluate **Kubernetes upgrades** carefully because Pod Security Standards evolve. Clusters may also configure **PSA exemptions** (usernames, namespaces, `runtimeClasses`) at the control plane; exempted subjects behave differently from unexempted ones.

Never alter control-plane exemptions just to "keep legacy Pods running"—that weakens cluster-wide posture. Verify active versions, policies, and exempted subjects with the platform team.

### 5.4. Comparing Three Observable Behaviors

| Observation | Interpretation |
| --- | --- |
| New Pod CREATE returns `violates PodSecurity "restricted"` | Request-time **enforcement** is active in that scope |
| Pod CREATE succeeds with warning `would violate` | `warn` or similar advisory mode; **not** `enforce` |
| Audit event includes a violation annotation | `audit` logged the request; does not prove background scanning |
| Old noncompliant Pod remains Running | Normal behavior: admission does not evict existing resources |
| Deleted old Pod fails to recreate | Template violates current policy when the controller submits a new CREATE |

## 6. ValidatingAdmissionPolicy, Webhooks, and Dedicated Scanners

### 6.1. ValidatingAdmissionPolicy (CEL)

**ValidatingAdmissionPolicy** (VAP) uses **CEL (Common Expression Language)** to evaluate validating conditions natively inside the Kubernetes API when supported. Core concepts include:

- `ValidatingAdmissionPolicy`: defines `matchConstraints`, `validations`, and optional parameter declarations.
- `ValidatingAdmissionPolicyBinding`: links the policy/params and sets `validationActions` such as `Deny`, `Warn`, or `Audit` per allowed config.
- `resourceRules`, `namespaceSelector`, `objectSelector`, operation matching: define which requests get evaluated.
- `object` and `oldObject`: express rules across new/old object states for matching operations.

VAP is an **admission mechanism** and **never triggers background compliance scans** merely because a Policy/Binding exists. For rules matching `CREATE`/`UPDATE`, untouched legacy resources are not re-evaluated or surfaced in any violation table.

Never deploy CEL policies to production without verifying API version/feature support, expression semantics, binding scope, `failurePolicy`, and safe retry behavior. Overly broad `Deny` CEL policies easily break legitimate updates to legacy objects.

### 6.2. Small Readable CEL Snippet, Not a Deployable Policy

Example check requiring ConfigMaps carry label `team` on matching API requests:

```yaml
validations:
  - expression: "has(object.metadata.labels) && 'team' in object.metadata.labels"
    message: "ConfigMap must declare metadata.labels.team"
```

This is **an illustrative snippet only**, **not a complete VAP manifest**. In Kubernetes CEL, missing/null `metadata.labels` and optional fields must be handled safely; production manifests need full API/schema checks and cluster testing, plus `matchConstraints`, bindings, and `validationActions`—never treat an isolated expression fragment as active enforcement.

Every real policy must answer up front:

> "When creating a new ConfigMap or modifying an old ConfigMap, must the post-operation object carry the `team` label? Should transitional updates that do not touch labels be allowed during migration?"

Leaving that unanswered lets both CEL policies and webhooks cause outages by blocking unrelated edits.

### 6.3. Mutating/ValidatingAdmissionWebhooks

An admission webhook is an HTTP service called by `kube-apiserver` for matching requests. Key fields to review:

| Field / Mechanism | Role | Risk |
| --- | --- | --- |
| `rules.operations` | Relevant `CREATE`, `UPDATE`, `DELETE`, `CONNECT` | Missing an operation leaves an entry path unguarded |
| `apiGroups`/`resources` | Target resources/subresources | Overbroad matches disrupt unrelated controllers |
| `namespaceSelector`/`objectSelector` | Scope filtering | Callers may alter labels unless guarded by RBAC/admission |
| `timeoutSeconds` | Call timeout limit | Slow webhooks stall API writes |
| `failurePolicy` | Behavior on call/evaluation error | `Fail` risks availability; `Ignore` risks fail-open gaps |
| `sideEffects` | Dry-run safety declaration | Incompatible webhooks break dry-run |
| `matchConditions` & `matchPolicy` | Extra filters and version mapping where supported | Bad logic causes bypasses or false blocks |

Installing a webhook today **never prompts `kube-apiserver` to scan yesterday's stored objects**. Objects undergo admission only on matching future requests. Historical reporting requires a dedicated scanner/audit pipeline.

### 6.4. Policy Engines: Audit Differs from Enforce

External policy engines such as **OPA Gatekeeper** or **Kyverno** can offer **inventory/background audit/reporting** beyond admission, depending on version, features, and policy configuration.

| Capability | Pure Admission Policy | Tool with Active Background Scan |
| --- | --- | --- |
| Block matching `CREATE`/`UPDATE` | Possible | Possible |
| Scan existing objects without new API writes | **Not automatically** | **Possible**, per configured coverage |
| Emit `PolicyReport` / violation status | Not by default | Depends on engine, version, CRDs, and controller |
| Auto-fix/delete/recreate violations | No | Only if separate remediation/mutation automation is configured |
| Evaluate request context like `userInfo` | Available at admission | Background scans may **lack that request context** |
| Guarantee 100% object and API path coverage | No | **Never assume**; measure coverage and staleness |

**Never assume "Gatekeeper/Kyverno is installed" means compliance reports are automatically accurate, complete, and real-time.** Rules referencing `request.userInfo`, operation, `oldObject`, or caller identity may not map cleanly when a scanner inspects only stored object specs. Interpret audit and admission results within their respective **evaluation contexts**.

### 6.5. Audit Only Reports Violations; Remediation Is a Separate Action

A compliance report showing:

```text
namespace: orders
resource: Pod/legacy-a
rule: require-run-as-non-root
status: violation
observed_at: ...
```

**does not mean** the Pod was restarted, evicted, updated, or automatically fixed by an application controller. Fixing it requires updating the **Pod template/manifest source-of-truth** and running a proper rollout.

## 7. What Does Server-Side Dry-Run Verify?

### 7.1. `--dry-run=client` vs. `--dry-run=server`

```bash
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE \
  create --dry-run=client -f candidate-pod.yaml

kubectl --context LAB_CONTEXT -n LAB_NAMESPACE \
  create --dry-run=server -f candidate-pod.yaml
```

These are **template commands**; review manifests and scope before running. Differences:

- **Client-side dry-run:** mostly validates/prints on the client side; **does not represent** real cluster admission, authorization, webhooks, or live API state.
- **Server-side dry-run:** sends the request to `kube-apiserver`, runs applicable server-side checks (including dry-run-compatible admission), and **does not persist the object**.

Server-side dry-run results depend on the caller's RBAC rights, matching rules, webhook `sideEffects`, mutations/defaults, and operation type. If a webhook fails dry-run or is unreachable, the command may report a webhook error rather than a business-policy violation.

### 7.2. Dry-Run Does Not Replace Scanning Old Resources

Running:

```bash
kubectl create --dry-run=server -f candidate-pod.yaml
```

tests **only that candidate API request**. It does not scan hundreds of existing Running Pods, detect future rollout failures, inspect stored Secrets/PVCs/CRDs, or prove runtime service health.

Using `kubectl apply --dry-run=server` against an existing object also tests different operations and field-ownership/conflict semantics than `CREATE`. **Dry-running an update does not test "will old Pods be evicted when tightening policy"**; it validates solely the specific update submitted.

### 7.3. Using Dry-Run to Lower Rollout Risk

A sound workflow:

1. Use inventory/scanners to list noncompliant objects and templates.
2. Fix manifests in Git/Helm and pin policy versions as defined.
3. Run `--dry-run=server` with representative payloads and least-privilege ServiceAccounts/users.
4. Test full deployments/rollouts **in staging** so controllers actually spawn new Pods.
5. Only then enable enforcement in production while watching Events and availability.

**Never batch-patch other teams' live objects** merely because one sample dry-run returned PASS.

## 8. Auditing Existing State: What Must Be Scanned?

### 8.1. At Least Three Target Layers

When adopting security or resource policies, inspect:

- **Stored objects:** Pods, Namespaces, PVCs, Secrets, ConfigMaps, Roles/Bindings, NetworkPolicies, and in-scope CRDs.
- **Templates generating future objects:** Deployment `spec.template`, StatefulSets, DaemonSets, Jobs, CronJob `jobTemplate`, and operator-managed templates.
- **Runtime/backend state:** actual Pod `securityContext`, nodes/kubelets, Secret mounts, CNI enforcement, storage backends, Service Endpoints, metrics, and audit logs.

For example, a Pod running non-root whose Deployment template omits `runAsNonRoot: true` looks harmless in a Pod scan—yet **the next rollout will produce Restricted-violating Pods**.

### 8.2. Querying the Kubernetes API Does Not Re-Run Admission

Read-only inspection commands for a namespace you own:

```bash
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get pods -o wide
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get pods -o yaml
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get deployments,statefulsets,daemonsets,jobs,cronjobs
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get networkpolicies,serviceaccounts
kubectl --context LAB_CONTEXT get namespace LAB_NAMESPACE --show-labels
```

These `GET`/`LIST` commands **neither mutate objects nor invoke validating admission like a fresh `CREATE`**. They build inventory for manual analysis or approved scanners.

Never dump `Secret.data` solely to "run security scans", as those hold real credentials. Check Secret metadata/rotation via metadata, audit logs, internal controls, or approved tooling—never paste full Secret YAML into chats or tickets.

### 8.3. Distinguish Desired State from Observed State

| Source | Answers | Cannot Conclude Alone |
| --- | --- | --- |
| GitOps/Helm manifests | Configuration declared by app teams | That runtime objects have not drifted/mutated |
| Kubernetes `spec`/`status` | Stored object and controller/kubelet status | Full security compliance not checked by scanner |
| Admission decisions/Events | Why a specific request was allowed/denied | That all older objects comply |
| Compliance reports | Violations observed at scan time | Real-time accuracy, 100% coverage, or auto-remediation |
| Controller metrics/Events | Whether reconciliation succeeded/failed | That RBAC, network, and data access are secure |
| Runtime/CNI/data logs | Actual network, volume, and credential behavior | That all admission rules are correct |

Never equate "Git specifies Restricted" with "existing Pods comply with Restricted", nor equate "existing Pods comply" with "future scale-outs will succeed".

### 8.4. Recording Actionable Findings

A minimal audit table tracks:

| Field | Example |
| --- | --- |
| Cluster/namespace | `lab-cluster/orders` |
| Resource and UID | `Pod/legacy-a`, specific object UID |
| Owner/controller | `Deployment/orders-api` or standalone Pod |
| Rule/version | `PSS Restricted vX.Y` or policy ID |
| Current value | `runAsNonRoot: unset` |
| Expected value | `runAsNonRoot: true` |
| Detection source | Scanner/version, admission warning, or manual check |
| Timestamp and freshness | `observedAt`, scan interval |
| Impact on recreate | New Pods may be denied; availability risk |
| Remediation plan | Update template, canary rollout, rollback |

Never publish full inventories exposing Secret volume handles, internal hostnames, or user identities publicly. Compliance reports themselves are sensitive operational data requiring access controls.

## 9. Lab: Switching Baseline to Restricted While Old Pods Survive

### 9.1. Outcome This Lab Proves

We deliberately create **a Pod actually running as UID 10001**, while its manifest **omits `runAsNonRoot: true`**. This illustrates a **missing declaration under Pod Security Restricted** without running a root or privileged Pod. The lab namespace starts with PSA `enforce: baseline` and `warn/audit: restricted` for observation.

Once `legacy-pod` is Running, we raise the Namespace to `enforce=restricted` and verify:

1. `legacy-pod` **is neither auto-deleted/evicted nor auto-patched with `runAsNonRoot: true`**.
2. A **new** Pod sharing the legacy spec tested via `--dry-run=server` **is denied at admission** when PSA Restricted is active and the caller has Pod create rights.
3. A **new Pod declaring `runAsNonRoot: true`** is accepted and runs when cluster preconditions pass.
4. `kubectl get/list` continues reading the old Pod without re-triggering admission deletion.
5. Manual inspection **detects the missing declaration** on the old object without modifying it.

This lab teaches **control-timing differences**—not how to leave noncompliant Pods running in production.

### 9.2. Safety Boundaries

- Run strictly on **kind/minikube or an approved lab cluster** with active Pod Security Admission.
- Create your own namespace `admission-existing-lab`. If it already exists or belongs to others, **do not overwrite/delete it**; pick a unique name and update all manifests/commands consistently.
- Never alter cluster-wide PSA config, ClusterRoles/Bindings, webhook configurations, or `kube-apiserver` just to make the lab pass.
- Never use `privileged`, `hostPath`, real Secrets, public Services, PVCs, or production workloads.
- Verify RBAC rights to create Namespaces/Pods and label Namespaces. If unauthorized, stop and switch to an authorized test cluster.
- Image is lab-only (`busybox:1.36`); production requires approved registries, pinned digests, and vulnerability scanning.
- Pod sets `activeDeadlineSeconds: 1200`, tight resource requests/limits, read-only rootfs, and disables ServiceAccount token mounting.

If your cluster runs another validating webhook enforcing `runAsNonRoot` globally, the legacy Pod may fail **even under PSA Baseline**, preventing observation of the transition. Use an appropriate test cluster—**never disable shared cluster security policies**.

### 9.3. Preflight Context and Permissions

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get nodes -o wide
kubectl --context LAB_CONTEXT get namespace admission-existing-lab
kubectl --context LAB_CONTEXT auth can-i create namespaces
```

`LAB_CONTEXT` is a placeholder; replace it with your verified context. Expect `NotFound` from `get namespace` before creation. If already taken, **do not overwrite**.

Once the Namespace exists, you need `create pods`, `get/list pods`, and `patch/update namespaces` for the following steps. `kubectl auth can-i` checks current credentials only—it neither evaluates PSA nor grants missing permissions.

### 9.4. Initial Manifest: Baseline Namespace and Legacy Pod

Save as `admission-existing-base.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: admission-existing-lab
  labels:
    pod-security.kubernetes.io/enforce: baseline
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: latest
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: latest
---
apiVersion: v1
kind: Pod
metadata:
  name: legacy-pod
  namespace: admission-existing-lab
  labels:
    app: admission-legacy-demo
spec:
  restartPolicy: Never
  activeDeadlineSeconds: 1200
  automountServiceAccountToken: false
  securityContext:
    # Actual UID/GID is already non-root, yet runAsNonRoot: true is omitted
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c", "id; sleep 7200"]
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

**Why is this Pod a good example?**

- `runAsUser: 10001` is non-zero, so the container **does not run as root**.
- `allowPrivilegeEscalation: false`, `capabilities.drop: ALL`, `seccompProfile: RuntimeDefault`, zero `hostPath`, and no API token minimize blast radius.
- We **intentionally omit** `runAsNonRoot` at both Pod and container levels. Restricted PSS explicitly requires non-root enforcement; omitting it triggers the targeted violation while actually running safely as UID 10001.
- `enforce: baseline` does not require `runAsNonRoot: true` the way Restricted does, allowing creation unless other cluster policies intervene.
- `warn: restricted` emits warnings **right at legacy Pod CREATE**, yet warning never blocks persistence under `enforce: baseline`.
- `audit: restricted` merely annotates request audit events if audit logging is configured—**not a background scan**.

**Note:** this is a standalone Pod (not Deployment-managed) so no controller recreates it mid-lab. Real workloads use Deployments/StatefulSets, whose implications are examined in Sections 4 and 10.

### 9.5. Apply and Verify Prior to Raising Policy

```bash
kubectl --context LAB_CONTEXT apply -f admission-existing-base.yaml
kubectl --context LAB_CONTEXT -n admission-existing-lab \
  wait --for=condition=Ready pod/legacy-pod --timeout=180s
kubectl --context LAB_CONTEXT -n admission-existing-lab \
  get pod legacy-pod -o wide
kubectl --context LAB_CONTEXT -n admission-existing-lab \
  logs pod/legacy-pod -c worker --tail=20
kubectl --context LAB_CONTEXT get namespace admission-existing-lab --show-labels
```

Expect the Pod Ready/Running and `id` output showing UID 10001. A PodSecurity Restricted warning may print during creation: **do not mistake warnings for apply failures when creation succeeds**.

Inspect the Pod spec:

```bash
kubectl --context LAB_CONTEXT -n admission-existing-lab \
  get pod legacy-pod -o yaml
kubectl --context LAB_CONTEXT -n admission-existing-lab \
  get pod legacy-pod \
  -o jsonpath='{.spec.securityContext.runAsNonRoot}{"\n"}'
```

`jsonpath` should print a blank line because the field is unset. Check `containers[].securityContext` as well to verify `runAsNonRoot: true` is absent at the container level. **An unset field and an actual non-zero numeric UID are distinct properties.**

If the Pod is rejected right at this step, read the exact admission error, RBAC, and cluster policies; **do not proceed by relaxing policies on a cluster you do not own**.

### 9.6. Raise Namespace `enforce` to Restricted

After confirming `legacy-pod` exists, update **exactly one Namespace label**:

```bash
kubectl --context LAB_CONTEXT label namespace admission-existing-lab \
  pod-security.kubernetes.io/enforce=restricted --overwrite
kubectl --context LAB_CONTEXT get namespace admission-existing-lab --show-labels
kubectl --context LAB_CONTEXT -n admission-existing-lab get pods -o wide
```

Expected:

- Namespace displays `pod-security.kubernetes.io/enforce=restricted`.
- Updating the label **may print warnings** about existing noncompliant Pods.
- `legacy-pod` **persists and stays Running** unless it hits `activeDeadlineSeconds` or an unrelated runtime event.
- `legacy-pod` **does not gain `runAsNonRoot: true`** automatically in its spec.

Check again:

```bash
kubectl --context LAB_CONTEXT -n admission-existing-lab \
  get pod legacy-pod \
  -o jsonpath='{.metadata.name}{"\t"}{.status.phase}{"\t"}{.spec.securityContext.runAsNonRoot}{"\n"}'
```

Seeing the Pod still Running proves **new policies do not auto-evict or mutate old objects**, not that the old Pod meets Restricted. If the Pod expired past `activeDeadlineSeconds`, distinguish that **independent termination** before drawing conclusions.

### 9.7. New Non-Compliant Manifest: Test with Server-Side Dry-Run

Save as `admission-new-rejected.yaml`. It uses a real non-root UID while **intentionally omitting `runAsNonRoot: true`**, identical to `legacy-pod`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: new-noncompliant
  namespace: admission-existing-lab
  labels:
    app: admission-legacy-demo
spec:
  restartPolicy: Never
  activeDeadlineSeconds: 1200
  automountServiceAccountToken: false
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 7200"]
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

**Run server-side dry-run only; do not create this noncompliant Pod for real:**

```bash
kubectl --context LAB_CONTEXT auth can-i create pods -n admission-existing-lab
kubectl --context LAB_CONTEXT create --dry-run=server \
  -f admission-new-rejected.yaml
kubectl --context LAB_CONTEXT -n admission-existing-lab \
  get pod new-noncompliant
```

Provided the caller holds `create pods`, PSA Restricted is active, and no exemptions apply, expect rejection:

```text
Error from server (Forbidden): pods "new-noncompliant" is forbidden:
violates PodSecurity "restricted": ... runAsNonRoot ...
```

Exact wording varies by Kubernetes version and policy. `get pod new-noncompliant` should return `NotFound` because dry-run **never persists objects**.

If `auth can-i create pods` returns `no`, 403 during dry-run is **RBAC**, not PSA. If dry-run unexpectedly succeeds, inspect PSA enablement, exemptions, Namespace labels, manifest fields, admission versions, and other policies. **Do not create a real noncompliant Pod just to see whether it starts.**

### 9.8. New Compliant Manifest: Positive Test

Save as `admission-new-compliant.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: new-compliant
  namespace: admission-existing-lab
  labels:
    app: admission-compliant-demo
spec:
  restartPolicy: Never
  activeDeadlineSeconds: 1200
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c", "id; sleep 7200"]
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

Verify via server dry-run, then create:

```bash
kubectl --context LAB_CONTEXT create --dry-run=server \
  -f admission-new-compliant.yaml
kubectl --context LAB_CONTEXT create \
  -f admission-new-compliant.yaml
kubectl --context LAB_CONTEXT -n admission-existing-lab \
  wait --for=condition=Ready pod/new-compliant --timeout=180s
kubectl --context LAB_CONTEXT -n admission-existing-lab get pods -o wide
kubectl --context LAB_CONTEXT -n admission-existing-lab \
  logs pod/new-compliant -c worker --tail=20
```

Expect `new-compliant` to be admitted and Ready/Running because it declares `runAsNonRoot: true` and matching Restricted settings. If created yet stuck `Pending`/`ImagePullBackOff`, that is a **post-admission scheduling/runtime failure**—inspect Events rather than blaming PSA.

### 9.9. Manual Existing-State Check: Demonstrating Non-Mutating Inspection

Run a **read-only** query:

```bash
kubectl --context LAB_CONTEXT -n admission-existing-lab \
  get pods \
  -o custom-columns='NAME:.metadata.name,PHASE:.status.phase,POD_RUN_AS_NON_ROOT:.spec.securityContext.runAsNonRoot'
```

Expected output along the lines of:

```text
NAME              PHASE     POD_RUN_AS_NON_ROOT
legacy-pod        Running   <none>
new-compliant     Running   true
```

This reflects **Pod-level fields only**. A full PSS scanner must also inspect `containers[]`, `initContainers[]`, `ephemeralContainers[]`, Windows specifics, exemptions, seccomp/capabilities, volume types, and PSS versions; therefore **never rely solely on a custom-columns table as Restricted compliance certification**.

Listing detects the mismatch—it **neither populates `runAsNonRoot` nor evicts `legacy-pod` nor maintains continuous compliance reports**. That accurately demonstrates manual existing-state auditing.

### 9.10. Cleanup: Never Leave Lab Objects Behind

Before deleting, verify ownership of both namespace and objects:

```bash
kubectl --context LAB_CONTEXT get namespace admission-existing-lab --show-labels
kubectl --context LAB_CONTEXT -n admission-existing-lab get pods
```

If this namespace belongs solely to the lab:

```bash
kubectl --context LAB_CONTEXT -n admission-existing-lab \
  delete pod legacy-pod new-compliant --wait=true
kubectl --context LAB_CONTEXT delete namespace admission-existing-lab --wait=false
kubectl --context LAB_CONTEXT \
  wait --for=delete namespace/admission-existing-lab --timeout=180s
```

`new-noncompliant` **should not exist** since it only ran under `--dry-run=server`. If `delete` returns `NotFound` for an expired Pod, check `get pods` and clean up remaining owned objects; never force-remove finalizers.

**If using a shared namespace, do not delete it.** Delete only your own lab Pods, then coordinate with the namespace owner to restore prior `enforce` labels if altered (though preflight forbids shared namespaces in the first place).

Never run cleanup against an unverified context or production namespace. This lab created zero PVCs, Secrets, Services, ClusterRoleBindings, or cluster-wide admission webhooks.

## 10. How Workload Controllers React When Admission Policies Tighten

### 10.1. Deployment

An existing Deployment with a noncompliant template can keep operating using old Pods—until:

```text
Old Deployment template: runAsNonRoot unset
Old Pods: 3 Running
Namespace: enforce Restricted

User updates image:
  Deployment object updated
  New ReplicaSet tries CREATE Pods
  Pod admission rejects new Pods
  Rollout cannot reach desired Ready replicas
```

Depending on `RollingUpdate` (`maxUnavailable`/`maxSurge`), old Pods may keep serving or lose capacity; a `Recreate` strategy deleting old Pods first risks immediate downtime. **Never enable stricter policies before inspecting templates and simulating rollouts in staging**.

Inspect:

```bash
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get deployment LAB_DEPLOYMENT -o yaml
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE describe deployment LAB_DEPLOYMENT
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get replicasets -o wide
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get events \
  --sort-by=.metadata.creationTimestamp
```

Seeing `FailedCreate` Events citing PodSecurity means updating the **controller Pod template** in source-of-truth—never patching individual ReplicaSet-owned Pods by hand.

### 10.2. StatefulSet

StatefulSets carry Pod identities, dedicated PVCs, and ordered rollouts; once an old Pod stops and admission denies its replacement, rollouts stall at that ordinal, breaking quorum or availability. Before tightening policies:

- Check every `volumeClaimTemplate`/PVC and file ownership permissions before switching non-root.
- Update `spec.template.spec.securityContext` and container-level security settings.
- Review `OrderedReady`/`Parallel`, partitioned updates, quorum, backups, and remount needs.
- Never delete PVCs to "restart clean" after an admission denial; reclaim policies can wipe data.

### 10.3. DaemonSet

DaemonSets deploy Pods across nodes. Noncompliant replacement Pods get rejected during DaemonSet rollouts or when new nodes join, while older Pods on existing nodes stay Running. Where infrastructure agents truly require `hostNetwork`/`privileged`/`hostPath`, establish governed namespaces/policies/exceptions with platform security—**never lower application namespaces to less restrictive profiles just for an agent**.

### 10.4. Job/CronJob

An older CronJob can hold a noncompliant template; the CronJob object remains stored, yet every scheduled Job run fails at Pod admission. This is a prime **latent violation** invisible to Running-Pod scans. Inventory must include `CronJob.spec.jobTemplate.spec.template` and Job templates.

### 10.5. HPA, Autoscaling, and Node Recovery

HPA can raise Deployment `spec.replicas`, yet **cannot bypass admission** to launch noncompliant Pods. Node autoscalers can provision fresh nodes, yet Pods still fail admission. Losing a node triggers Pod recreation failures right during peak load.

**Availability risk surfaces when "new requests" occur**: rollouts, failovers, scaling, evictions, or node replacements. Auditing before enforcement therefore prevents outages invisible to checking "do Pods still run right after changing the label?".

## 11. Plan for Rolling Out New Policies to Production

### 11.1. Separate Detection from Blocking

A safe rollout pipeline:

| Phase | Goal | Required Evidence |
| --- | --- | --- |
| 1. Inventory | Map all objects/templates and owners | List of namespaces, controllers, workloads, and current policies |
| 2. Shadow/warn/audit | Observe violations on **new requests** without blocking | Warnings, audit events, error-free deployments |
| 3. Background compliance scan | Identify noncompliant **existing objects** and templates | Timestamped findings with coverage and owners |
| 4. Remediation | Fix manifests/source-of-truth, run canary rollouts | Updated Pods/Deployments meet policy and SLOs |
| 5. Scoped Enforce | Block noncompliant API requests | Positive/negative dry-runs, audits, and Events |
| 6. Post-rollout monitoring | Confirm recreation and scaling stay healthy | `FailedCreate`, desired/ready replicas, and alerts |
| 7. Re-audit | Confirm legacy backlog is cleared | Fresh inventory, shrinking findings, zero drift |

**Never invert the order** by flipping `enforce: restricted` across all namespaces before checking existing Deployment templates. Existing Pods may keep running silently until recreation outages hit.

### 11.2. Manage Policy as Code

Version-control reviewed components in your source-of-truth repository:

- PSA namespace labels and pinned policy versions.
- Admission policies, webhooks, and bindings where used.
- Pod and controller template `securityContext` definitions.
- Service/workload `ResourceQuota`, `LimitRange`, and RBAC.
- Exception records with owner, scope, rationale, and expiration.
- Compliance scan configurations, reporting, and alert routing.

Never apply ad hoc cluster patches only for GitOps to overwrite them—or leave drift untracked. Emergency patches must be reflected or intentionally rolled back in source-of-truth.

### 11.3. Design Lifecycle-Governed Exceptions

Certain system components like CSI/CNI agents or collectors genuinely require elevated capabilities. For valid exemptions:

1. Constrain strictly by namespace, user, `RuntimeClass`, or selector using supported mechanisms.
2. Document business rationale, owner, expiry, and exit plan.
3. Never apply a cluster-wide exemption to fix a single Pod.
4. Check how the exemption impacts both admission and audit coverage.
5. Monitor newly created objects inside exempted scopes.

**An exception is not remediation.** It keeps workloads running while leaving underlying risk open.

### 11.4. Define Concrete Exit Criteria

A namespace is ready for Restricted when:

- Existing Pods **and Pod templates** have been evaluated against the target PSS version.
- Legacy violations have assigned owners and are fixed or covered by approved exceptions.
- Server-side dry-runs pass for **compliant** and reject **noncompliant** test Pods.
- Canaries/rollouts succeed cleanly with Ready replicas and healthy SLAs/SLOs.
- Controller Events show zero policy-induced `FailedCreate` rejections.
- Compliance scanners report fresh verified coverage—without mistaking `audit: restricted` for background scans.
- Namespace/team rollback steps and on-call ownership are clear.

## 12. Runbook: Distinguishing Admission Denials from Compliance Findings

### 12.1. Low-Impact Read-Only Commands

Substitute placeholders with your authorized cluster and namespace:

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT get namespace LAB_NAMESPACE --show-labels
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get pods -o wide
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get deployments,statefulsets,daemonsets,jobs,cronjobs
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get events \
  --sort-by=.metadata.creationTimestamp
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE describe deployment LAB_DEPLOYMENT
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE describe pod LAB_POD
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE \
  get pods -o custom-columns='NAME:.metadata.name,NON_ROOT:.spec.securityContext.runAsNonRoot'
```

Inspecting cluster-scoped `ValidatingAdmissionPolicy`/webhooks requires appropriate RBAC and platform-team review. Never grant `cluster-admin` to learners just to debug one namespace.

### 12.2. Symptom-to-Cause Matrix

| Symptom | Likely Layer/Source | Next Steps |
| --- | --- | --- |
| Pod CREATE returns `violates PodSecurity restricted` | Admission `enforce` | Fix Pod `securityContext`/template; check namespace labels |
| Pod CREATE returns `cannot create pods` | RBAC/authorization | Check user/SA and verb/resource/namespace; do not blame PSA |
| Raising `enforce` warns about old Pods | PSA checking existing objects on label change | Inventory and schedule fixes; do not assume Pods were deleted |
| Old Pods keep running after policy change | Admission is non-retroactive | Expected behavior; inspect specs and templates |
| Deployment exists while rollout hangs | Controller Pod creation denied at admission | `describe replicaset`, read `FailedCreate` Events, fix template |
| CronJob exists while new Job creates zero Pods | Pod admission rejection | Check CronJob/Job Pod template and Job Events |
| Audit report flags violation yet API does not return 403 | Background scan or warn/audit mode | Separate policy mode from scan/enforce timing |
| API denies new requests while scanner shows zero findings | Scanner disabled, different scope, stale, or request-only context | Check coverage, schedule, selectors, and versions |
| Scanner flags violation despite fixed Pod spec | Stale report or scan lag | Check `observedAt`, re-scan, verify object UID |
| VAP exists yet requests are not denied | Missing Binding/match/`validationActions` or unmatching request | Inspect policy/binding, scope, API version, operations |
| Webhook causes update timeouts | Admission infrastructure | Check webhook Service, EndpointSlices, TLS, timeouts, `failurePolicy` |
| Server-side dry-run fails with `Forbidden` | RBAC or admission | Read verbatim error; verify `auth can-i` |
| Client dry-run succeeds while server dry-run fails | Client skips server admission | Fix manifest/policy; rely on server dry-run as proof |
| Pod stays `Pending` after passing server dry-run | Scheduling/runtime | Inspect requests, taints, PVCs, image pulls, kubelet, readiness |
| Scanner checks Pods only, missing templates | Incomplete inventory coverage | Add Deployment/StatefulSet/DaemonSet/Job/CronJob coverage |
| NetworkPolicy exists yet traffic still passes | CNI/data-plane enforcement | Inspect CNI and live traffic tests; distinct from admission |

### 12.3. Layered Diagnosis

**Layer 1 — Request:** identify operation (`CREATE`/`UPDATE`/...), API group/resource, user/namespace, HTTP status, and exact error message.

**Layer 2 — Policy match:** verify PSA labels/versions, VAP bindings/`validationActions`, webhook rules/selectors, and active exemptions.

**Layer 3 — Object lifecycle:** did the resource predate the policy? Did a new API write occur? Which controller recreated it? Did its UID change?

**Layer 4 — Scan:** identify scanner tool, active background controllers, covered rules, last scan timestamp, errors, permissions, and staleness.

**Layer 5 — Runtime:** check rollout/PVC/scheduler/Service readiness issues; admission decisions alone cannot answer runtime state.

**Layer 6 — Remediation:** update source-of-truth, assess PDB/quorum/availability, prepare controlled rollback, re-scan, and confirm violations cleared.

### 12.4. Things Never to Do

- **Never create `cluster-admin` ClusterRoleBindings** to bypass PodSecurity or policy checks.
- **Never mass-delete Running Pods** right after tightening policy; replacements may fail admission and trigger downtime.
- **Never treat PSA warnings as a complete background scan** or proof that legacy objects comply.
- **Never run one `kubectl apply --dry-run=server` and conclude the entire cluster is violation-free**.
- **Never disable webhooks or set `failurePolicy: Ignore`** simply because an apply failed without assessing the availability/security trade-off.
- **Never hot-patch ReplicaSet Pods ad hoc** while ignoring the Deployment template/GitOps source.
- **Never force-delete finalizers, PVCs, or old data** just to clear compliance dashboards; deletion risks data loss.
- **Never approve production changes using undated reports lacking clear coverage.**

## 13. Typical Scenarios

### Scenario A — Namespace Newly Enables `enforce: restricted`

**Observed:** old Pods continue running; violating new Pods are denied.

**Interpretation:** admission checks **creation requests**; new policies never auto-edit or evict old objects.

**Action:** inventory both existing Pods and templates, track warnings/findings in a remediation backlog, update source-of-truth, and canary-rollout fixes. Do not delete old Pods until templates produce compliant ones.

### Scenario B — ValidatingAdmissionPolicy Requires Label `team`

**Observed:** an old ConfigMap lacks the label; reads still succeed, yet a new `UPDATE` gets rejected.

**Interpretation:** the policy validates current update requests rather than running in the background to backfill old labels.

**Action:** plan migration/exemptions properly, allow updates that supply the missing label, and test via dry-run. Avoid rules that lock updates permanently with no compliance path.

### Scenario C — Webhook Installed After 500 Deployments Already Exist

**Observed:** 500 historical Deployments do not trigger immediate webhook calls.

**Interpretation:** webhooks fire on **matching API operations**, not retroactively when policies are installed.

**Action:** run dedicated inventory/scanners for current compliance reports; for Pod rules, inspect templates and test rollouts in staging.

### Scenario D — Compliance Report Lists 20 Violations While `kubectl apply` Succeeds

**Observed:** the scanner catches violations; admission runs in `warn` or fails to match the operation.

**Interpretation:** detection and enforcement **are separate**.

**Action:** inspect policy modes, bindings, audit lag, match selectors, and steps to enforce after remediation.

### Scenario E — PSA `audit: restricted` Enabled Yet Dashboards Lack Full Namespace Reports

**Observed:** no "list of existing noncompliant Pods" appears despite the namespace carrying the `audit` label.

**Interpretation:** PSA `audit` annotates audited API requests—it is **not a background inventory scanner**.

**Action:** verify audit policies/collectors, and deploy a separate compliance scan if historical inventory is needed.

### Scenario F — Deployment Ran 3 Replicas Before Policy; HPA Scales to 5 and 2 Pods Fail

**Observed:** HPA raises desired replicas while Ready Pod count never reaches 5.

**Interpretation:** controllers submit fresh Pod `CREATE` requests blocked by the newer policy even while old Pods stay up.

**Action:** inspect `FailedCreate` Events and templates; remediate workloads—never raise `maxReplicas` or add nodes when admission is the blocker.

### Scenario G — Scanner Reports All Pods Compliant, Yet Later Rollout Fails

**Observed:** currently running Pods comply while an older CronJob/Deployment template does not.

**Interpretation:** audit coverage missed **future Pod-spawning sources**.

**Action:** expand scans to evaluate controller templates and test Pod creation rather than listing only Running Pods.

### Scenario H — Newly Added Policy Leaves a Privileged Operator Pod Running

**Observed:** infrastructure Pods may predate the policy, reside in an exempted namespace, or fall outside policy selectors.

**Interpretation:** existing Pods prove nothing about admission enforcement.

**Action:** check namespace labels, PSA exemptions/versions, controller templates, and positive/negative dry-runs in a test namespace. Never spin up a real privileged Pod in production just to test.

## 14. Self-Check Questions

1. **How does admission differ from existing-state auditing?** Admission evaluates matching requests live at API processing time; auditing scans stored objects.
2. **Does raising PSA `enforce` from Baseline to Restricted automatically delete old Pods?** No.
3. **Why can old Pods keep running while identical new Pods get rejected?** They entered admission under **different times and active policies**.
4. **Does PSA `audit: restricted` periodically scan all existing Pods?** No; it annotates API request audit events.
5. **How does PSA `warn` differ from `enforce`?** Warn notifies without blocking by itself; `enforce` rejects noncompliant requests.
6. **Can updating a Namespace label emit warnings about old Pods?** Yes, depending on PSA/version/config—yet that is not eviction.
7. **Do `GET`/`LIST`/`WATCH` normally trigger validating webhooks to re-check stored specs?** No.
8. **Do new Pods spawned by a ReplicaSet traverse admission?** Yes, when `kube-apiserver` handles each Pod `CREATE`.
9. **What happens when updating the image on an old Deployment whose template violates Restricted?** New Pods are denied and the rollout stalls.
10. **Can an old CronJob represent a "latent violation"?** Yes, because each scheduled run spawns new Pods.
11. **Why must scans not stop at Running Pods?** That misses Deployment, StatefulSet, Job, and CronJob templates.
12. **Does `ValidatingAdmissionPolicy` automatically backfill missing labels onto old objects?** No, it is validating admission.
13. **If a VAP exists without a matching Binding, are requests guaranteed to be checked?** No.
14. **Does installing a new mutating webhook invoke it on all existing ConfigMaps?** No.
15. **Can a background scanner always use `request.userInfo` from a past `CREATE`?** No; scan context differs from live request admission.
16. **Does a compliance report automatically delete or patch violating objects?** No, unless separate automated remediation is configured.
17. **What does server-side dry-run do?** Sends the request through applicable server-side checks without persisting the object.
18. **Does client-side dry-run prove PSA or webhooks will allow an object?** No.
19. **Does dry-running one Pod scan all existing Pods?** No.
20. **Does `403 cannot create pods` on dry-run prove PSA blocked it?** No; RBAC runs before admission and may be the blocker.
21. **In the lab, why was `legacy-pod` rejected on new creation despite UID 10001?** Because Restricted requires declaring `runAsNonRoot: true`.
22. **Did `GET` on the Pod after tightening policy populate `runAsNonRoot`?** No.
23. **Why measure SLOs after enabling enforcement?** Pod recreation and scaling failures can impact availability well after the change.
24. **What is the impact of a webhook timeout?** Depending on `failurePolicy`, API writes slow down, fail closed, or fail open—requiring security/availability trade-offs.
25. **Can audit reports become stale?** Yes; always inspect timestamps, scan errors, and coverage.
26. **What is the right way to fix Deployment-managed Pods?** Update the Pod template in source-of-truth and roll out safely.
27. **Does PSA compliance guarantee NetworkPolicies are enforced?** No; network isolation sits in the data plane/CNI layer.
28. **Do policy exceptions make the underlying risk disappear?** No; they only suspend enforcement and require review.
29. **When admission denies new Pods, can adding nodes or raising HPA `maxReplicas` fix it?** No, not when admission is the cause.
30. **What two observations best demonstrate admission vs. existing state?** Existing Pods stay intact rather than auto-deleted/edited, while new noncompliant Pod `CREATE` requests are rejected.

## 15. Operational Checklist and Summary

### 15.1. Pre-Tightening Checklist

| Check | Pass Criterion |
| --- | --- |
| **Correct cluster/namespace** | Owner, context, permissions, and scope confirmed |
| **Mode/version** | `enforce`/`warn`/`audit` and policy versions reviewed |
| **API request matching** | Target operations, resources, selectors, and bindings verified |
| **Authn/Authz** | Tester holds operation rights; 403 RBAC distinct from admission |
| **Existing-state inventory** | Pods, Namespaces, CRDs, and related objects listed completely |
| **Controller templates** | Deployment/StatefulSet/DaemonSet/Job/CronJob templates evaluated |
| **Background scan** | Engine/feature active; coverage and freshness verified |
| **Known violations** | Documented with owners, severity, and remediation deadlines |
| **Dry-run** | Both negative and positive server-side dry-runs pass for samples |
| **Controller availability** | Rollouts, HPA scaling, node replacement, and CronJobs assessed |
| **Admission availability** | Webhooks/CEL policies, `failurePolicy`/timeouts, and rollback tested |
| **Source-of-truth** | GitOps/Helm/manifests match desired secure state |
| **Data safety** | Zero deletion of PVCs/Secrets or force-removal of finalizers to clean reports |
| **Change management** | Canary, approvals, audit, monitoring/SLOs, rollback, and on-call ready |

### 15.2. Post-Enforce Checklist

| Observation | Verification Method |
| --- | --- |
| **Policy active on new requests** | Violating Pods denied in server-side dry-run within scope |
| **Valid Pods accepted** | Positive dry-run and compliant Pod/Deployment test pass in staging |
| **Old Pods not falsely assumed compliant** | Separate inventory/scan verifies actual stored fields |
| **No violating templates left behind** | Audited all Deployment/StatefulSet/DaemonSet/CronJob/Job templates |
| **Controllers healthy** | Desired/ready replicas match, zero policy `FailedCreate` Events, clean rollouts |
| **Audit capturing data** | Request annotations/events and scan reports show expected records |
| **Zero overdue violations** | Scanned backlog tracked by owners and verified post-remediation |
| **No SLO regression** | Error rates, latency, readiness, batch success, and autoscaling stable |
| **No drift** | GitOps/source-of-truth matches cluster policy and workload state |

### Key Takeaways

- **Admission evaluates requests when the API is called**—it is not an engine that patches or evicts all existing objects upon policy changes.
- **Auditing existing resources requires separate reading/scanning**; `GET`/`LIST` never re-evaluates `CREATE`/`UPDATE` admission gates.
- **`audit` in Pod Security Admission is not a background compliance scanner**. Deploy an appropriate scanner/process for periodic inventories.
- **ValidatingAdmissionPolicy and validating webhooks never auto-mutate old objects**; policy engines provide background audits only when those controllers/features are explicitly active.
- **Controller reconciliation differs from policy audit**: controllers chase desired state, yet every new Pod they create still faces current admission rules.
- **Tighter policies can break future rollouts, scaling, and recovery** even while old Pods stay Running. Assess both objects and templates before enforcing.
- **Server-side dry-run validates a single request**, not whole-cluster compliance, and requires proper RBAC and dry-run-compatible webhooks.
- **Remediation needs owners, source-of-truth updates, backups, availability checks, and rollback**—never delete live Pods/PVCs or relax policies as a shortcut.

Clearly separating **admission, existing-state auditing, and reconciliation** lets you answer three independent questions accurately: **"Will new requests be accepted?", "Do existing resources comply?", and "Can controllers keep spawning valid resources to keep applications running?"** Only once all three are answered and verified does a Kubernetes policy change become truly safe and sustainable.
