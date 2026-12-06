# Enforcing Label, Registry, Run Permission, and Mandatory Configuration Rules

A development team submits a Deployment to Kubernetes. The manifest works on a local machine, yet declares no responsible owner label, pulls an image from an arbitrary registry, runs the container as root, and omits CPU/memory requests. If the API server accepts every manifest like that, the organization struggles to track resource ownership, control software provenance, prevent container exploitation, and forecast cluster capacity.

**Admission policies** allow organizations to place "guardrails" at the Kubernetes API gate: requiring **valid labels**, controlling **image registries**, rejecting **insecure `securityContext` settings**, and mandating **required configurations** before objects are persisted or workloads are created. However, policies are effective only when applied to the right **resource types, API versions, CREATE/UPDATE operations, namespaces, and controller paths**. A policy checking Pods can block new Pods without ever blocking the initial Deployment creation; a rule checking image strings does not itself verify signatures or actual image contents.

> **Admission policies govern requests sent to `kube-apiserver`; they do not replace user authentication, RBAC, the scheduler, container runtime, image scanning, or live application checks.** Secure design combines declarative policies, enforcement verification, phased rollouts, and governed exceptions.

This lesson sits in the **Admission and Policies** chapter of the Kubernetes module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`. The module covers orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; practicing deploying, updating, monitoring, and troubleshooting workloads toward desired state and safe operations. Content focuses directly on **enforcing label, registry, run permission, and mandatory configuration rules** in an observable, testable, and reversible way.

After completing this lesson, you will be able to:

1. Identify the positions of **mutating admission**, **validating admission**, and **Pod Security Admission (PSA)** in the Kubernetes API request flow.
2. Author label policies for Pod, Deployment, and Pod template metadata, distinguishing controller labels from Pod labels.
3. Understand image control levels: registry allowlists, namespace/repository paths, tags/digests, provenance/signatures, and actual image pulls.
4. Enforce non-root, non-privileged Pods, dropped Linux capabilities, and appropriate Seccomp profiles via Pod Security Standards or supplemental policies.
5. Check mandatory configurations such as CPU/memory requests/limits, probes, ServiceAccount/token handling, and workload-specific constraints.
6. Read `ValidatingAdmissionPolicy` examples using **CEL** and `ValidatingAdmissionPolicyBinding`, distinguishing `Deny`, `Warn`, and `Audit`.
7. Know when to use mutating/validating webhooks or a policy engine instead of a simple CEL expression.
8. Design an **observe → warn/audit → fix manifests → controlled deny** loop, avoiding stalling Deployments or controllers.
9. Practice with **server-side dry-runs** and dummy workloads in an isolated namespace without installing cluster-scoped policies yourself.
10. Troubleshoot `Forbidden`/webhook timeout/invalid policy errors, separating admission from RBAC, image pull, and runtime failures.

## 1. Which Layers Does a Kubernetes Request Pass Through?

~~~mermaid
flowchart TD
    C["kubectl / GitOps / Controller"] --> API["kube-apiserver"]
    API --> AUTHN["Authentication: who calls the API?"]
    AUTHN --> AUTHZ["Authorization: allowed verb/resource?"]
    AUTHZ --> MUT["Mutating admission + built-in defaulting"]
    MUT --> VAL["Validating admission / policy"]
    VAL --> STORE["Persist API object (etcd)"]
    STORE --> CTRL["Deployment/ReplicaSet controller"]
    CTRL -->|CREATE Pod| API
    STORE --> SCH["Scheduler / kubelet / CRI"]
    AUTHZ -.->|Deny| ERR["Request rejected"]
    VAL -.->|Deny| ERR
~~~

This diagram is conceptual and does not enumerate all request-processing mechanisms or exact ordering between every built-in plugin and webhook. **Each time a controller creates a Pod is a separate API request**, which can pass through admission even though the Deployment was already created.

### 1.1. Authentication, Authorization, and Admission Differ

| Layer | Question | Example Rejection |
| --- | --- | --- |
| **Authentication (AuthN)** | Which principal does the API server identify? | Invalid token/kubeconfig |
| **Authorization (AuthZ)** | Can the principal `create deployments.apps`? | RBAC does not grant verb/resource in namespace |
| **Mutating admission** | Add/modify fields per policy? | Adding default labels, setting resources, injecting sidecars when supported |
| **Validating admission** | Does the final object comply with rules? | Missing `owner` label, wrong registry image, `privileged: true` |
| **Scheduler/kubelet/runtime** | Where is the Pod placed and can containers start? | `Insufficient memory`, `ImagePullBackOff`, missing seccomp profile |
| **Application** | Does the workload serve accurately and safely? | Readiness failure, HTTP 401/403, business config error |

**Admission does not grant permissions to a principal rejected by RBAC.** Even a user allowed to create Deployments cannot create **any arbitrary Deployment**: admission can reject manifests violating policy.

### 1.2. Admission Evaluates CREATE/UPDATE and Multiple Request Types

Example:

~~~text
Developer:
  CREATE Deployment/orders-api
    → Validating policy on Deployment can check spec.template.
    → Deployment stored if allowed.

Deployment controller:
  CREATE ReplicaSet/orders-api-xxxx
    → Admission evaluates ReplicaSet request if a matching rule exists.

ReplicaSet controller:
  CREATE Pod/orders-api-xxxx-yyyy
    → Admission evaluates Pod + Pod Security Admission.
    → Pod can be rejected even though Deployment is already stored.
~~~

When creating policies, define **`resourceRules`** targeting `pods`, `deployments`, `statefulsets`, `jobs`, `cronjobs`, `replicasets`, or an appropriate combination. Each kind has a **different Pod template path**:

| Resource | Pod Spec Path |
| --- | --- |
| `Pod` | `spec` |
| `Deployment` / `StatefulSet` / `DaemonSet` / `ReplicaSet` | `spec.template.spec` |
| `Job` | `spec.template.spec` |
| `CronJob` | `spec.jobTemplate.spec.template.spec` |

**Do not copy the exact same CEL expression accessing `object.spec.containers` across all kinds.** On a Deployment, containers live under `object.spec.template.spec.containers`. A schema-incompatible expression can trigger evaluation errors, denials, or warnings depending on failure policy and actions.

### 1.3. Declarative Policy Differs from Runtime Reality

Validating admission can verify that an image string starts with an approved prefix or that `runAsNonRoot: true` is set. However, it **does not prove** the image has a valid signature, has zero CVEs, actually runs with the intended UID on every code path, or runs cleanly after startup.

Comprehensive protection also requires:

- **Registry/access control, image signing/attestation, and vulnerability scanning** when required by supply-chain security.
- **Pod Security Admission** and runtime/container `securityContext`.
- **Scheduler/resource quotas** for Pod placement and capacity management.
- **Monitoring/auditing** to detect policy violations, drift, and controller errors.
- **Application smoke tests** to verify rollouts and functional correctness.

## 2. Choosing Policy Enforcement Mechanisms

Not every rule requires writing a custom admission webhook. Kubernetes offers built-in and extensible mechanisms:

| Tool | Primary Purpose | When to Consider |
| --- | --- | --- |
| **Pod Security Admission (PSA)** | Enforces/warns/audits Pod Security Standards for common Pod risks | Banning privileged, requiring non-root/seccomp/capabilities by level |
| **ValidatingAdmissionPolicy + CEL** | Declarative expression checks on request objects without an HTTP webhook | Mandatory labels, image prefixes, presence checks, pure object rules |
| **Validating admission webhook** | Runs check logic in a separate service | Complex logic, external system integration, or library/policy engines |
| **Mutating admission webhook** | Modifies objects per policy on create/update | Defaulting/injecting labels, image rewrites, sidecars, resources; manage side effects |
| **Policy engine** like <escape>Kyverno</escape> or <escape>OPA Gatekeeper</escape> | Authoring UX, auditing, policy libraries, governance per implementation | Organizations with many rules, exception workflows, and reporting |
| **Provider validating policies** | Built-in/managed policies from the cluster vendor | When managed clusters already supply guardrails |
| **CI lint / GitOps policy as code** | Early checks prior to API submission | Fast feedback, though not an API-gatekeeper for all clients |

**Naming tools does not mean they are pre-installed.** Check the actual cluster and version support; never install a cluster-scoped controller yourself just to complete a lab.

### 2.1. Pod Security Admission: Baseline for Run Permissions

Pod Security Admission uses namespace labels:

~~~yaml
# Illustrative namespace METADATA, DO NOT apply to shared namespaces
metadata:
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
~~~

Common levels are **`privileged`**, **`baseline`**, and **`restricted`**. Modes:

- **`enforce`:** rejects Pods failing the policy when operations are evaluated.
- **`warn`:** issues warnings to the API client without rejecting from `warn` mode alone.
- **`audit`:** adds audit annotations on policy violations per audit configuration.

**PSA enforcement primarily targets Pod admission directly**, while warn/audit can also apply to workload resources embedding Pod templates for early visibility. Do not assume Deployment CREATE is always denied by PSA before the controller creates Pods; verify behavior by resource, mode, and version.

### 2.2. CEL-Based ValidatingAdmissionPolicy

`ValidatingAdmissionPolicy` is a cluster-scoped API resource in `admissionregistration.k8s.io/v1` on supporting Kubernetes versions; CEL validation reached stable in modern Kubernetes releases (as of v1.30). **Your actual cluster is the authority for served APIs and feature support.**

**Two objects** are required:

1. **`ValidatingAdmissionPolicy`**: defines match rules, CEL validations, `failurePolicy`, optional variables/parameters.
2. **`ValidatingAdmissionPolicyBinding`**: links the policy to target scope and **`Deny`, `Warn`, `Audit`** actions.

Creating a Policy without a matching Binding **does not automatically enforce it on requests**. Both are cluster-scoped; they are not created inside an app namespace like a Deployment.

### 2.3. When to Mutate?

Two requirements:

~~~text
Rule A:
  "Pods must have an owner label."
  → Validating admission can reject if missing.

Rule B:
  "If owner label is missing, add a default based on namespace."
  → Requires mutation/defaulting, typically via a mutating webhook
    or version/platform-supported mutating admission mechanism.
~~~

**`ValidatingAdmissionPolicy` does not auto-add labels.** In Kubernetes releases supporting `MutatingAdmissionPolicy`/CEL mutation or other admission mechanisms, inspect **feature/API/version** and specific behavior; never assume it exists on every cluster.

Mutation carries risks too: if a default assigns the wrong owner/tenant, a resource gets inaccurate metadata. For accountability and data classification metadata, many organizations prefer **requiring explicit values** instead of guessing defaults.

## 3. Mandatory Label Rules Must Target the Right Place

Labels are key/value metadata used for **selectors, organization, billing/ownership, inventory, and policies**. Admission can require labels such as:

~~~yaml
metadata:
  labels:
    app.kubernetes.io/name: orders-api
    app.kubernetes.io/part-of: commerce
    owner: team-orders
    environment: staging
    cost-center: demo-ops
~~~

These labels are examples only. Kubernetes defines recommended application labels like `app.kubernetes.io/name` and `app.kubernetes.io/part-of`, whereas `owner`, `environment`, and `cost-center` in examples are **internal conventions** without universal built-in semantics across clusters.

### 3.1. Deployment Labels Do Not Automatically Mean Pods Carry Them

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  labels:
    app.kubernetes.io/name: orders-api
    owner: team-orders
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
        owner: team-orders
    spec:
      containers:
        - name: app
          image: registry.example.invalid/team/orders@sha256:REPLACE_WITH_VALID_DIGEST
~~~

Here:

- Root `metadata.labels` belong to the **Deployment object**.
- `spec.template.metadata.labels` are labels applied to the **Pod template**, then used by the Pod/ReplicaSet controller.
- `spec.selector.matchLabels` binds how the Deployment identifies its Pods; never arbitrarily alter selectors after Deployment creation.
- A policy checking only Deployment root labels **does not ensure new Pods carry `owner`** if the template omits it.
- A policy checking only Pod labels can block new Pods while Deployment creation still succeeds, leaving the rollout incomplete.

Images/digests in examples are **non-runnable placeholders**. Illustrative manifests in this lesson must not be applied to production without substituting approved sources and digests.

### 3.2. Require Labels by Purpose Rather Than Blanket-Applying Everywhere

| Label Type | Example | When to Validate |
| --- | --- | --- |
| Application identity | `app.kubernetes.io/name` | Deployments, Pod templates, Service selectors |
| Ownership | `owner` | Workloads whose lifecycle/cost requires ownership |
| Environment | `environment` | When dev/staging/prod clarity is needed, though namespace/cluster context is the trusted source |
| Cost attribution | `cost-center` | Workloads subject to chargeback/showback |
| Data classification | `data-classification` | When workload policies need it and it is reliably governed |
| Release/revision | `app.kubernetes.io/version` | Rollout tracing; not strictly necessary on every object |

Do not put `environment: production` on a staging namespace and assume it creates a real boundary. **Labels are typically set by manifest submitters, so they are not inherently trustworthy for sensitive security decisions** without policies controlling who can set/edit them.

### 3.3. Validating Label Keys and Values

Kubernetes enforces syntax rules on label keys/values. Additional admission checks can require:

- `owner` is non-empty and belongs to a valid group list.
- `cost-center` matches a department code.
- `app.kubernetes.io/name` stays consistent with selectors/templates.
- Users cannot set protected labels reserved for platform controllers.

**Do not write overly strict validation expressions that prevent built-in controllers from creating Pods.** For Deployments, ServiceAccounts, CronJobs, and controllers, verify which metadata propagates and which stays only on templates; requiring labels that do not propagate causes Pod CREATE denials.

### 3.4. Dynamic Labels Should Not Always Be Enforced Blindly on UPDATE

If a policy requires `owner` on every `UPDATE`, an old Pod lacking `owner` can be **blocked even when editing an unrelated valid field**. Before enabling `Deny`:

1. Inventory legacy resources and missing labels.
2. Run `Warn`/`Audit` to gauge impact.
3. Update templates/controllers first, then migrate existing objects.
4. Decide how UPDATE handling treats `oldObject`/migration windows.
5. Account for metadata automatically added/adjusted by controllers.

Do not turn on a "from today every UPDATE needs 20 labels" deny rule without a legacy workload plan.

## 4. Controlling Image Registries and Software Provenance

An image reference can take several forms:

~~~text
nginx
nginx:1.27
docker.io/library/nginx:1.27
registry.internal.example/team/orders:v2
registry.internal.example:5000/team/orders@sha256:<64 hex chars>
~~~

These values **are not equivalent in source control**. `nginx` or `nginx:1.27` uses runtime default registry resolution and may not come from an internal registry. `:latest` or mutable tags can shift per registry policy, while digest-pinned references identify a specific manifest—yet **a digest alone does not prove an image is trustworthy without verifying provenance/signatures**.

### 4.1. Different Levels of Control

| Control Level | Example Rule | Guarantees and Limitations |
| --- | --- | --- |
| **Allowlist registry host** | Allow only host `registry.company.example` | Limits image host, does not check repository or signature |
| **Allowlist project/repository** | Allow only `registry.company.example/approved/` | Constrains image namespace; requires canonical host/reference parsing |
| **Ban floating tags** | Disallow `:latest` or require digests | Reduces drift; does not block malicious images with valid digests |
| **Pin digest** | `@sha256:...` | Binds to manifest digest; requires push/retention controls |
| **Image signing / attestation** | Verify signature/provenance via approved policy engine | Must verify right identity, trusted keys, attestations, registry access |
| **Vulnerability scanning** | Image scanning in CI/registry/runtime | CVE findings depend on database freshness and exception governance |
| **Runtime image pull** | ImagePullSecrets/registry auth, TLS/CA, digest existence | Known only when kubelet/CRI pulls; admission cannot ensure pull succeeds |

A policy checking only `startsWith("registry.company.example")` can let `registry.company.example.attacker.invalid` slip through due to the missing delimiter. A tighter prefix check like `startsWith("registry.company.example/")` avoids basic prefix confusion, yet still requires canonical image parsing, registry ports/mirrors, casing/reference rules, and a threat model.

### 4.2. Illustrating an Allowlist with CEL for Pod Image Strings

The CEL snippet below explains the logic and **is not a complete rule for all image reference types**:

~~~cel
object.spec.containers.all(c,
  c.image.startsWith('registry.example.invalid/approved/')
)
~~~

Explanation:

- `object` is the Pod object inside `ValidatingAdmissionPolicy` context.
- `containers.all(c, ...)` requires **every** regular container to satisfy the condition.
- If init containers or ephemeral containers exist, **write policies covering them too** per API/schema; never overlook sidecars/inits pulling from other sources.
- Host `registry.example.invalid` is a **lesson placeholder**, not a valid registry outside the lab.
- Prefix matching is string checking only, not a substitute for full image reference parsing/verification.

What this check misses:

- Whether the image actually exists or can be pulled.
- Verifying signatures, SLSA provenance, or SBOMs.
- Whether the image tag is mutable.
- Whether registry mirrors and runtimes resolve the reference to the expected host.
- Security posture of the running image itself.

### 4.3. Enforcing Digests Properly

If a team wants to require digests, a naive expression:

~~~cel
object.spec.containers.all(c,
  c.image.contains('@sha256:')
)
~~~

**is not production-safe.** An arbitrary string containing `@sha256:` might not be a valid image reference; you need anchored patterns or a trusted parser, plus source/signature verification if required by policy.

For a serious policy:

1. Define allowed registries/repositories via **canonical references**.
2. Require `@sha256:<64 hex chars>` with a tested parser or anchored regex.
3. Handle host ports, subpaths, multi-architecture image indexes, and OCI digests.
4. Govern push rights, tag immutability, image retention, and garbage collection.
5. Add signature/provenance verification where required.
6. Document time-bounded exceptions for platform/system controller images and registry migrations.

**Do not auto-rewrite all image tags to digests during admission without a reliable resolution mechanism.** A mutating webhook can rewrite image references, but requires registry lookups, caching, TLS/auth, failure handling, and verified source → target mappings to prevent supply-chain confusion.

### 4.4. Why Both Pods and Pod Templates Must Be Checked

Suppose Deployments use valid images in Pod templates, yet a CronJob sneaks in an unapproved image:

~~~yaml
# CronJob.spec snippet: containers sit deeper than in Deployments
jobTemplate:
  spec:
    template:
      spec:
        containers:
          - name: batch
            image: docker.io/library/busybox:1.36
        restartPolicy: OnFailure
~~~

A policy covering `pods` can block Pods spawned by the Job controller, yet the CronJob object remains stored and fails on schedule. For **early feedback on the deployer's manifest**, policies must also inspect `CronJob` at `spec.jobTemplate.spec.template.spec.containers`, or use a policy engine that understands Pod templates.

### 4.5. Registry Name Is Not Proof of Provenance

If an internal registry lets any source push freely without access controls, a malicious image can still sit under the approved prefix. Therefore, pair **build provenance → signed artifact → admission verification → runtime monitoring**, rather than relying solely on `startsWith` string checks.

## 5. Enforcing Container Run Permissions and Pod Security Standards

A Pod can be structurally valid while requesting excessive privileges:

~~~yaml
# Illustrative ANTI-PATTERN; do not apply
securityContext:
  privileged: true
  runAsUser: 0
  allowPrivilegeEscalation: true
~~~

Admission can forbid such configurations. **Kubernetes Pod Security Standards (PSS)** provide a strong baseline before writing dozens of custom rules.

### 5.1. Fields Commonly Requiring Control

| Field / Behavior | Risk or Goal | Enforcement Mechanism |
| --- | --- | --- |
| `privileged: true` | Broad container privileges, heightened node risk | PSS Baseline/Restricted or custom validation |
| `allowPrivilegeEscalation: false` | Reduces process privilege escalation | PSS Restricted on Linux, supplemental validation |
| `runAsNonRoot: true` | Requires non-root execution | PSS Restricted, image/UID compatibility |
| `runAsUser: 0` | Runs as root inside container | PSS Restricted or organizational policy |
| `capabilities.drop: ["ALL"]` | Drops unnecessary Linux capabilities | PSS Restricted |
| `seccompProfile: RuntimeDefault` | Shrinks syscall attack surface | PSS Restricted/validation, node runtime support |
| `readOnlyRootFilesystem: true` | Eliminates writable container layer | Often needs a custom policy; do not assume all PSS levels require it |
| `hostNetwork`, `hostPID`, `hostIPC` | Weakens namespace isolation | PSS and applicable policies |
| `hostPath` | Accesses host filesystem | PSS, admission validation |
| `hostPort` | Binds host ports, limits node flexibility | PSS/organizational policy |
| `automountServiceAccountToken: false` | Shrinks API token exposure when app doesn't need it | Workload-scoped policy; cannot force false on controllers needing K8s API |

**An organizational policy must not apply identical values blindly to every Pod.** Platform infrastructure runs controllers, CNI, CSI drivers, or DaemonSets needing specialized privileges. Establish narrow-scoped exceptions with clear trust governance.

### 5.2. Namespace PSA Enforcement

Example namespace metadata:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: team-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
~~~

**Do not apply this example to namespaces with running workloads** without a migration plan. `enforce-version: latest` can shift evaluation criteria on cluster upgrades; production typically pins versions/reviews upgrades carefully. Platform-managed namespace labels must be protected; otherwise users able to edit namespace metadata can relax policies.

### 5.3. Sample Non-Root Pod Aligned with Restricted Spirit

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: restricted-demo
  labels:
    app.kubernetes.io/name: restricted-demo
    owner: demo-team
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
      image: registry.example.invalid/approved/demo@sha256:REPLACE_WITH_VALID_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        readOnlyRootFilesystem: true
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
        limits:
          memory: 128Mi
~~~

**Sample only**; image/digest do not exist in reality. If the app needs to write files, mount an approved writable volume with matching UID permissions. A Pod passing PSS is not guaranteed to pass internal policies requiring probes, digests, ResourceQuotas, or `cost-center`.

### 5.4. Do Not Write Policies That Ignore Pod-Level `securityContext`

In Kubernetes, several attributes can be set at the **Pod level or container level**, such as `runAsNonRoot` and `seccompProfile`. If a CEL policy requires `container.securityContext.runAsNonRoot == true` without considering Pod-level effective settings, a Pod secured via Pod-level fields gets falsely rejected.

Conversely, **container overrides** can make one container run differently from Pod defaults. When designing validations, follow API schema inheritance/precedence, and cover `containers`, `initContainers`, `ephemeralContainers`, plus platform-approved exemptions.

### 5.5. Admission Policies Do Not Replace Node-Level Security Verification

PSA can accept `seccompProfile: RuntimeDefault` because the manifest is valid. That **does not prove** the kernel/CRI/node actually applies the seccomp filter as expected. AppArmor/SELinux also depend on node LSMs, loaded profiles, and actual labels; CSI mounts carry separate volume policies.

Policies check desired state; operations still need **node runtime validation**, auditing, readiness checks, logs, and security testing.

## 6. Mandatory Configuration Rules: What Is Worth Enforcing?

A common policy set requires workloads to declare:

- **Resource requests/limits**: CPU/memory for scheduler, quotas, and cost visibility.
- **Readiness probes**: lets Services/EndpointSlices know when Pods can take traffic.
- **Liveness/startup probes**: only when application semantics and startup profiles fit; misconfigured probes cause restart loops.
- **ServiceAccount**: dedicated identity when Kubernetes API access is needed; disable automount for apps that don't need it.
- **SecurityContext**: non-root, seccomp, capabilities, filesystem controls per platform.
- **Labels/annotations**: owner, part-of, cost-center, data classification when required.
- **Image policy**: registry/digest/supply-chain verification.
- **Storage controls**: forbid arbitrary `hostPath`, allow only data-appropriate PVC/CSI StorageClasses.
- **Placement controls**: `nodeSelector`/tolerations/affinity when workloads have hardware/security requirements.

Not every requirement fits **every Pod type**. A short-lived batch Job does not necessarily need an HTTP readiness probe; a CronJob serves no network traffic, a sidecar proxy has its own lifecycle, and `kube-system` controllers have different security requirements than business workloads.

### 6.1. Resource Requests/Limits

~~~yaml
resources:
  requests:
    cpu: 100m
    memory: 128Mi
  limits:
    memory: 512Mi
~~~

Here CPU request serves scheduling/accounting, memory request informs placement, and memory limit triggers OOM enforcement if exceeded. **CPU limits are not necessarily needed for every service**; a rigid policy forcing `limits.cpu` can induce CPU throttling during bursts. Align with cluster goals, `ResourceQuota`/`LimitRange`, workload SLOs, and VPA/HPA.

If a mutating webhook injects requests/limits, define the default source clearly and avoid conflicting with `LimitRange` or VPA mutations. A validating policy can **require the fields to exist**, though it cannot calculate ideal values itself.

### 6.2. Mandatory Probes Must Match Workload Type

~~~yaml
readinessProbe:
  httpGet:
    path: /ready
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
~~~

A naive policy `containers.all(c, has(c.readinessProbe))` will reject sidecars, init containers, or batch workers that do not serve HTTP traffic. Scope policies to **serving workloads**, or allow alternative probes/semantic exceptions by resource/kind.

**Probe presence does not prove probe quality**: a `/ready` endpoint might always return 200 even when the DB/backend is down. Test readiness semantics inside the application.

### 6.3. ServiceAccount and Token Mounts

~~~yaml
spec:
  automountServiceAccountToken: false
~~~

This is a good baseline for apps that do not call the Kubernetes API. However, controllers/operators need ServiceAccount credentials. A validating rule forcing `false` on **all Pods** will break platform controllers. Scope policies by workload namespace, ServiceAccount allowlists, or platform-verified resource classes.

Do not use admission to replace Kubernetes RBAC: a Pod holding a token still must be granted `get/list/watch/create` via appropriate Role/RoleBindings.

### 6.4. Do Not Require "Having a Secret" by Printing Secret Values

To enforce proper credential handling, policies can inspect **references** to Secrets or external secret sources per architecture, never reading or printing Secret contents in CEL/validation messages.

Example:

~~~yaml
# Container excerpt
env:
  - name: DB_PASSWORD
    valueFrom:
      secretKeyRef:
        name: orders-db
        key: password
~~~

Admission checking reference structure does not guarantee the Secret exists or has that key; the container can still fail when kubelet resolves env vars. Never let admission rules leak plaintext secrets into logs, warnings, or error messages.

### 6.5. Critical Rules Must Define Resource Paths and Exceptions

| Requirement | Appropriate Layer | Common Exceptions to Review |
| --- | --- | --- |
| Owner label | Pod/Controller metadata and Pod template | System-created Pods, short-lived jobs, legacy resources |
| Registry allowlist | Pods and workload Pod templates | Platform images, registry migrations, CSI/CNI controllers |
| Non-root/capabilities | PSA Restricted and Pod/container fields | Approved privileged infrastructure |
| Requests/limits | Pod template and Quota/LimitRange | Special containers, init containers, VPA mutations |
| Readiness probe | Serving Deployments/StatefulSets | Batch Jobs, init containers, non-serving sidecars |
| Automount false | App workloads needing no API access | Controllers/operators using ServiceAccounts |
| Storage restrictions | Pod volumes, PVC/StorageClass policies | Platform-managed CSI/storage workloads |
| Naming conventions | Deployment/Service/resource metadata | Generated names, controllers, third-party operators |

## 7. ValidatingAdmissionPolicy + Binding: Readable CEL Examples

This section presents **a cluster-scoped resource pair** as a concrete example. Because a mis-scoped policy can block controllers too, **do not apply it to a shared cluster**. The goal is understanding syntax, scope, behavior, and how to test before `Deny`.

### 7.1. Policy Checking the `owner` Label on Pods

~~~yaml
# CLUSTER-SCOPED POLICY EXAMPLE; READ-ONLY, DO NOT APPLY TO SHARED CLUSTERS
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: require-pod-owner-label
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["pods"]
  validations:
    - expression: >-
        has(object.metadata.labels) &&
        'owner' in object.metadata.labels &&
        object.metadata.labels['owner'] != ''
      message: "Pod must define a non-empty owner label"
      reason: Invalid
~~~

Core points:

- `apiGroups: [""]` is the **core API group**, not `apps`.
- `operations: ["CREATE","UPDATE"]` checks both new Pods and certain Pod updates; legacy Pods need a migration plan.
- `resources: ["pods"]` **matches Pods only** under this rule; it does not check Deployment templates at creation time.
- CEL verifies `metadata.labels` exists, contains key `owner`, and its value is non-empty.
- `reason: Invalid` only categorizes the denial; it does not handle rollback.
- `failurePolicy: Fail` handles evaluation/config errors per version semantics; it is not a "deny all Pods automatically" switch without a Binding.

Expressions must be validated against the actual version's **CEL type/schema**. Stronger requirements, such as verifying `owner` exists in a corporate directory, cannot be safely solved solely by checking for a non-empty string.

### 7.2. Binding Starting with `Warn` and `Audit` Only

~~~yaml
# CLUSTER-SCOPED BINDING EXAMPLE; platform review before use
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: require-pod-owner-label-observe
spec:
  policyName: require-pod-owner-label
  validationActions:
    - Warn
    - Audit
  matchResources:
    namespaceSelector:
      matchLabels:
        admission.example.invalid/owner-label-lab: "true"
~~~

**The Binding is where enforcement actions are chosen.** `Warn` sends warnings to clients on matching violating requests; `Audit` adds details to audit records when audit logging supports it. They **do not reject requests solely from the violation**. When moving to deny, a Binding can use `validationActions: ["Deny"]` or `Deny` + `Audit` per version constraints; **do not combine `Deny` and `Warn` in the same binding when disallowed by API validation**.

Scope in the sample covers only namespaces carrying `admission.example.invalid/owner-label-lab=true`. **Do not add this label to someone else's namespace or `kube-system`**. Mislabeling a namespace can apply the policy unexpectedly to production workloads.

### 7.3. Relationship Between the Two Objects

~~~text
ValidatingAdmissionPolicy "require-pod-owner-label"
  └── spec.matchConstraints: Pods, CREATE/UPDATE
  └── spec.validations: owner label nonempty
          |
          v
ValidatingAdmissionPolicyBinding "require-pod-owner-label-observe"
  └── spec.policyName: require-pod-owner-label
  └── spec.matchResources.namespaceSelector: selected lab only
  └── spec.validationActions: Warn, Audit
          |
          v
Kube API request inside matched scope
  → CEL evaluates
  → warning/audit if violated
~~~

If the Binding isn't created, doesn't match, the cluster API version is unsupported, or the CEL expression is invalid, behavior will differ from expectations. **Never take `kubectl get validatingadmissionpolicy` showing an object as proof the rule is enforcing.**

### 7.4. Inspecting Existing Policies (Read-Only)

~~~bash
kubectl config current-context
kubectl api-resources --api-group=admissionregistration.k8s.io
kubectl get validatingadmissionpolicies.admissionregistration.k8s.io
kubectl get validatingadmissionpolicybindings.admissionregistration.k8s.io
~~~

These commands require RBAC permission to read cluster-scoped resources; `Forbidden` means the principal lacks read access, **not that the cluster has no admission policies**. If the API does not support the resource type, check platform version/feature support rather than installing CRDs or webhook controllers yourself.

## 8. Enforcing Specific Rule Types with CEL

CEL (Common Expression Language) supports conditional checks over object fields conforming to schema. In Kubernetes `ValidatingAdmissionPolicy`, rules can access `object` (the new/submitted object), `oldObject` when applicable, `request`, and API-supported context. Not every field exists in every operation.

**Each expression in this section is an isolated illustration**, not meant to be blindly combined into one policy for all Pods. Every rule must be verified against your Kubernetes version's schema/CRDs and workload traits.

### 8.1. Mandatory Label on Pods and Value Constraints

~~~cel
has(object.metadata.labels) &&
'owner' in object.metadata.labels &&
object.metadata.labels['owner'].matches('^[a-z0-9][a-z0-9-]*$')
~~~

Here:

- `has(...)` checks that the optional field is present.
- `'owner' in ...` checks the map key.
- `matches('^[a-z0-9][a-z0-9-]*$')` applies a sample regex for simple owner values.
- Do not pull `owner` from a user-provided annotation and treat it as a trusted principal. If ownership must verify against a directory, use external mapping/controls beyond plain label maps.

### 8.2. Labels in Deployments: Root and Template

A separate expression for `apps/v1 Deployment`:

~~~cel
has(object.metadata.labels) &&
'owner' in object.metadata.labels &&
has(object.spec.template.metadata.labels) &&
'owner' in object.spec.template.metadata.labels &&
object.metadata.labels['owner'] ==
  object.spec.template.metadata.labels['owner']
~~~

This enforces matching `owner` between Deployment root and Pod template. If the org permits Pod owners to differ from Deployment owners, define explicit policy rather than forcing equality.

**Do not take the expression above and switch `resourceRules` to `pods`**; Pods have no `spec.template`. Similarly, `CronJob` needs `jobTemplate.spec.template`.

### 8.3. Image Registry on Regular Containers

~~~cel
object.spec.containers.all(c,
  c.image.startsWith('registry.example.invalid/approved/')
)
~~~

`object.spec.initContainers` may be present or absent; an illustrative way to check init containers as well:

~~~cel
object.spec.containers.all(c,
  c.image.startsWith('registry.example.invalid/approved/')
) &&
(!has(object.spec.initContainers) ||
  object.spec.initContainers.all(c,
    c.image.startsWith('registry.example.invalid/approved/')
  ))
~~~

In environments using ephemeral containers or special sidecars, also evaluate `ephemeralContainers` and update/subresource logic. Never call `.all` on an optional field without checking for its absence in the schema.

### 8.4. Requiring CPU/Memory Requests for Regular Containers

~~~cel
object.spec.containers.all(c,
  has(c.resources) &&
  has(c.resources.requests) &&
  'cpu' in c.resources.requests &&
  'memory' in c.resources.requests
)
~~~

This requires both CPU and memory requests to exist; **it does not validate min/max values**. Checking quantities requires CEL/Kubernetes schema-supported quantity types/helpers tested directly on your version; never compare strings `"512Mi"` and `"1Gi"` lexicographically.

**Note:** requests can be affected by `LimitRange`, mutations, init containers, `PodOverhead`, and scheduling; if admission defaults values, know the mutation/validation order. Avoid writing rules that deny updating legacy Pods just for adding an annotation.

### 8.5. Requiring Explicit `allowPrivilegeEscalation: false` for Containers

~~~cel
object.spec.containers.all(c,
  has(c.securityContext) &&
  has(c.securityContext.allowPrivilegeEscalation) &&
  c.securityContext.allowPrivilegeEscalation == false
)
~~~

This is a **strict policy** requiring the field on *every container*. PSS evaluates security requirements using effective values and version-specific rules. Organizations should prefer PSA Restricted as the baseline, adding CEL only if internal rules strictly demand explicit declarations.

Extend the rule to init/ephemeral containers when needed; platform-critical Pods may need governed exemptions.

### 8.6. Requiring Non-Root with Pod-Level Fallback

Pseudo-CEL expressing the desired condition:

~~~text
For each container:
  if container.runAsNonRoot is declared → must be true;
  if not declared → Pod-level runAsNonRoot must be true;
  if runAsUser is declared as 0 → reject;
  also inspect init/ephemeral containers;
  incompatible image USERs must be resolved at build/runtime.
~~~

Avoid an expression requiring `securityContext.runAsNonRoot` on every container while ignoring Pod-level fallback. Illustrative logic for regular containers:

~~~cel
object.spec.containers.all(c,
  (has(c.securityContext) && has(c.securityContext.runAsNonRoot)
    ? c.securityContext.runAsNonRoot
    : (has(object.spec.securityContext) &&
       has(object.spec.securityContext.runAsNonRoot) &&
       object.spec.securityContext.runAsNonRoot))
)
~~~

This snippet **does not yet** handle all `runAsUser: 0` cases, Windows nodes, or init/ephemeral containers, and does not replace PSS Restricted. Use PSA or a full policy engine instead of treating this snippet as production-complete.

### 8.7. Requiring Readiness Probes for the Right Workload Types

For Pods **classified as traffic-serving HTTP services**:

~~~cel
object.spec.containers.all(c, has(c.readinessProbe))
~~~

This checks presence only. It cannot tell whether each container serves traffic, whether probe logic is sound, or whether the Pod is a batch job. **Constrain scope** via protected labels/namespaces/controllers, or match rules by workload kind.

A logging sidecar or Job not needing HTTP readiness should not be blocked by an overly broad rule.

### 8.8. Requiring `automountServiceAccountToken: false` for App-Only Pods

~~~cel
has(object.spec.automountServiceAccountToken) &&
object.spec.automountServiceAccountToken == false
~~~

This rule fits **once you identify workloads needing no Kubernetes API access**. Never apply it cluster-wide since operators, controllers, and `kube-system` agents need ServiceAccount tokens. When omitted, token behavior depends on Pod/ServiceAccount defaults; the strict rule above explicitly demands `false` at Pod level.

### 8.9. Bundling Too Many Rules Can Hurt Operability

A `ValidatingAdmissionPolicy` can hold multiple `validations`, yet it is best to group by **owner/threat model and remediation path**. Example:

~~~text
require-business-owner-label:
  owner: platform governance
  message: add a valid owner label

require-approved-image-registry:
  owner: supply-chain security
  message: use approved registry/mirror + digest per process

require-container-resource-requests:
  owner: capacity management
  message: declare CPU/memory requests per workload class

pod-security-restricted:
  owner: platform security
  message: fix Pod securityContext to satisfy PSS
~~~

Splitting policies simplifies debugging denials, rolling back individual rules, and reviewing exceptions. A "mega-rule" combining unrelated conditions leaves app teams knowing their Pod failed without knowing what to fix.

## 9. Scoping Policies: `matchConstraints`, Binding, and `namespaceSelector`

A good policy not only defines **conditions**, it specifies **who, where, when, and what exceptions may apply**.

### 9.1. `resourceRules` and `scope`

~~~yaml
# Excerpt of a ValidatingAdmissionPolicy.spec
matchConstraints:
  resourceRules:
    - apiGroups: [""]
      apiVersions: ["v1"]
      operations: ["CREATE", "UPDATE"]
      resources: ["pods"]
~~~

Points to verify:

- `apiGroups: [""]` covers the core Pod API, whereas Deployments belong to `apps`.
- `apiVersions: ["v1"]` matches served API versions.
- `operations: ["CREATE","UPDATE"]` can block creates/updates; it does not cover `DELETE` or `CONNECT`.
- `resources` can name specific subresources when intended, without carelessly adding `pods/exec`/`pods/ephemeralcontainers`.
- `matchPolicy` and equivalent API version rules must be checked per schema/version.
- `scope` (`Namespaced`/cluster-scoped) also affects matching; avoid applying namespaced rules to cluster-scoped objects.

`UPDATE` operations provide `oldObject`, useful for migration/immutability rules, though expressions must guard against missing `oldObject` on `CREATE`. Never force controllers to modify fields Kubernetes considers immutable.

### 9.2. `namespaceSelector` Is Not a Security Boundary by Itself

If a Binding sets:

~~~yaml
matchResources:
  namespaceSelector:
    matchLabels:
      policy.example.invalid/guardrails: "enforced"
~~~

then the policy applies to resources inside namespaces selected by matching labels. However, if an application team has permission to edit namespace labels and remove `guardrails=enforced`, they can **escape the policy scope**.

Platform teams must protect **permissions to create/modify namespaces and policy-selecting labels** via RBAC/other admission. For truly mandatory cluster-wide rules, prefer broad matching with platform-reviewed exemptions rather than user-editable opt-in labels.

### 9.3. `objectSelector` Can Also Be Spoofed

Policies/webhooks can filter objects via labels. If a label deciding "skip image check" sits in Pod metadata where developers can set it, they can add it themselves to bypass checks. Thus:

- Never let exemption labels be managed by the very users subject to enforcement.
- Tie exemptions to platform-owned namespace/policy objects, ServiceAccounts, or trusted admission context where appropriate.
- Audit changes to protected labels.
- Account for controllers adding or editing labels.

**Selectors determine scope; they do not guarantee who is authorized to change selector metadata.**

### 9.4. Exclusion Rules for `kube-system` and Platform Workloads

A policy banning all `hostNetwork`/privileged Pods cluster-wide can break CNI, CSI, monitoring, or node agents. Better approach:

1. Identify **workload classes** and namespace owners.
2. Assign appropriate PSS levels per namespace.
3. Keep strict policies enforced on application namespaces.
4. Manage platform namespace exceptions through change approvals.
5. Still audit/track privileges and restrict access to privileged namespaces.
6. Test on staging clusters running controllers mirroring production.

Never exempt an entire `production` namespace just because one legacy Pod needs fixing. Exceptions should specify **target object, reason, owner, and expiration**.

### 9.5. Controller-Created Objects and Generated Names

ReplicaSet/Job controllers create Pods with dynamically generated names. Naming rules like `object.metadata.name.startsWith('orders-')` are unreliable for ownership/security classification because names shift across rollouts and `generateName`. Rely on workload classes and **protected** labels/tags, while checking Pod templates for early feedback.

### 9.6. Do Not Leave Gaps Through Newly Created Namespaces

If the requirement is "every new namespace must be protected", verify:

- Who can create namespaces?
- How are PSA enforcement labels defaulted/enforced?
- Do new namespaces get picked up automatically by admission policies?
- Can label selection be altered?
- Can teams deploy workloads before policy activation completes?

A GitOps/platform namespace provisioning pipeline narrows the gap between namespace creation and policy activation, yet **API enforcement is still needed** in case users bypass the pipeline.

## 10. Validation Actions and `failurePolicy`: Block or Observe?

A policy needs more than a CEL expression—it needs an operational strategy:

| Setting | Purpose | Warning |
| --- | --- | --- |
| `Warn` | Warns client on violation | Clients/automation may ignore warnings; does not block requests |
| `Audit` | Records violations into audit annotations/records per pipeline | Requires audit policy/retention to actually observe |
| `Deny` | Rejects violating requests within Binding scope | Can fail rollouts/scaling/recovery |
| `failurePolicy: Fail` | Evaluation/matching errors can reject requests per config semantics | Must test expressions and handle errors carefully |
| `failurePolicy: Ignore` | On evaluation failures, errors can be ignored per API mechanisms | Increases availability at the risk of weakening enforcement |

**Do not confuse `validationActions` and `failurePolicy`.** `Deny`/`Warn`/`Audit` decide how validation violations are handled; `failurePolicy` decides how errors during policy evaluation are handled, not the default allow/block stance for every request.

### 10.1. Four-Step Path to Avoid Incidents

~~~mermaid
flowchart LR
    A["Inventory and sample dry-runs"] --> B["Binding Warn/Audit<br/>narrow scope"]
    B --> C["Fix app templates + policies<br/>and check metrics"]
    C --> D["Enforce Deny in canary scope"]
    D --> E["Expand with control<br/>by namespace/workload class"]
    E -.->|"SLO/rollout error"| R["Rollback binding/policy<br/>per change plan"]
~~~

A responsible path:

1. **Observe:** list existing violations without blocking operations.
2. **Warn/Audit:** gather real feedback from GitOps, `kubectl`, and controllers.
3. **Deny canary:** use a pilot namespace/app and a rollback runbook.
4. **Deny production:** expand gradually as violation rates drop and controllers/namespace permissions are secured.

Observation duration depends on rollout cycles and workload types; there is no universal "wait 24 hours and you're safe" rule.

### 10.2. "Fail-Closed" Trades Off Availability

With an external validating webhook, `failurePolicy: Fail` causes API requests to fail when the webhook Service/CA/network goes down. A policy engine outage can block scale-ups, node recovery, or deployments cluster-wide if matched too broadly.

Conversely, `failurePolicy: Ignore` can let unvalidated objects through when the webhook is unreachable, weakening security guarantees. Weigh:

- Severity of the rule's risk.
- Blast radius if the admission service fails.
- Webhook SLA and high availability.
- Timeout/error monitoring.
- Approved emergency rollback/exceptions.

**Do not flip a webhook `failurePolicy` from `Fail` to `Ignore` to "save the cluster" without verifying authority, impact, and a plan to restore security.** That is an incident/change-control decision.

### 10.3. A Policy Can Cause Lock-Outs on UPDATE

Suppose you require every Pod UPDATE to carry an `owner` label, yet an existing old Pod lacks `owner` and its metadata cannot be edited as desired. Controllers trying to update status/metadata or operators trying to drain/clean up workloads may fail due to policy matches. Before `Deny`, test **full lifecycle operations**, including apply, rolling update, scale, drain, recovery, and deletion paths.

Prepare a narrow, platform-approved, audited, time-bounded **break-glass** process rather than stripping policies cluster-wide for one edge case.

## 11. Webhooks and Policy Engines: Capabilities, Risks, and Ordering

Kubernetes admission webhooks use `MutatingWebhookConfiguration` or `ValidatingWebhookConfiguration` for the API server to call configured HTTPS Services/URLs. Policy engines like Kyverno or Gatekeeper provide admission webhooks, policy CRDs, and reporting tools depending on implementation/version.

### 11.1. Difference Between Mutation and Validation

~~~mermaid
sequenceDiagram
    participant C as API client / controller
    participant API as kube-apiserver
    participant M as Mutating admission
    participant V as Validating admission
    participant ETCD as Persisted object
    C->>API: CREATE Pod
    API->>API: Authenticate + authorize
    API->>M: Request object
    M-->>API: Optional JSONPatch / mutation
    API->>V: Object after relevant mutation/defaulting
    alt Policy satisfied
      V-->>API: Allow
      API->>ETCD: Persist
      API-->>C: Created
    else Policy violated
      V-->>API: Deny with message
      API-->>C: Forbidden / Invalid / policy response
    end
~~~

Example:

- Mutation may add a default label when missing.
- Validation requires the actual label to belong to an allowlist.
- If mutation inserts `"unknown"`, validation can still deny it.

**Do not rely on an uncontrolled fixed ordering across multiple mutating webhooks.** Webhook reinvocation, API defaulting, internal controllers, and policy engines create complex interactions; write **idempotent** mutations without loops and test combinations.

### 11.2. Key Webhook Fields

| Field/Concept | Role |
| --- | --- |
| `rules.operations/resources/apiGroups` | Matches request types |
| `namespaceSelector` | Selects namespaces by labels |
| `objectSelector` | Selects objects by labels; never rely on as standalone security boundary |
| `clientConfig.service/url` | Endpoint called by API server |
| `caBundle` | Verifies TLS of the webhook service |
| `failurePolicy` | Handling on webhook error/timeout |
| `timeoutSeconds` | Call time limit; balance latency vs. availability |
| `sideEffects` | Declares side effects; governs server-side dry-run |
| `admissionReviewVersions` | Compatible `AdmissionReview` API versions |
| `reinvocationPolicy` | For mutating webhooks when supported |
| `matchPolicy` | Handles equivalent API versions during matching |

Webhook Services must have **valid TLS hostnames and CA bundles**, enough replicas for availability, API server → Service network paths, readiness/health checks, and upgrade/rollback procedures. Never assume a `Running` controller Pod means admission is safe.

### 11.3. Server-Side Dry-Run and `sideEffects`

`kubectl apply --dry-run=server` sends requests to the API server to evaluate validation/admission without persisting objects like a normal apply. For admission webhooks, only webhooks with dry-run-compatible `sideEffects`—typically `None` or `NoneOnDryRun`—run under permitted semantics.

If a webhook omits/declares incompatible `sideEffects`, server-side dry-run **can be rejected by webhook config**, not necessarily because the app manifest is wrong. And **dry-run is not a perfect sandbox** if a webhook misimplements side effects: follow platform guidelines and never use dry-run to send confidential data to untrusted webhooks.

### 11.4. Avoid Turning Policy Engines into Single Points of Failure

If running an engine:

- Run multiple replicas/`PodDisruptionBudget` or appropriate HA patterns.
- Validate TLS/CA rotation and service discovery.
- Manage policy versions with GitOps/change control.
- Monitor latency, request error rates, denials, timeouts, and controller restarts.
- Test missing webhook endpoint scenarios in staging.
- Categorize critical cluster controller/namespace exemptions.
- Have rollbacks for bad policy versions, not merely restarting webhooks.

Never install cluster-scoped Gatekeeper/Kyverno from external repos to "try it out" on someone else's cluster. Policy engines install CRDs, webhooks, and cluster-wide permissions requiring platform approval.

### 11.5. Do Not Make Arbitrary Synchronous Network Calls to Registries

A validating webhook checking image signatures may need to call a registry/verification service. If every Pod CREATE blocks on external connections and registry timeouts, admission latency can cause wide outages. Supply-chain security teams must design:

- Trust roots and signature/provenance requirements.
- Digest-keyed caching/timeouts and consistency.
- Registry credentials/CAs and no-leak logs.
- Failure modes, outage budgets, and retries.
- Protections against policy bypass via mirrors/tags/image reference aliases.

Instead of letting a webhook blindly "trust label `signed=true`", verify cryptographic provenance per approved policy.

## 12. Lab A — Observing Admission Without Creating Real Workloads

The goal is understanding **different inspection stages**, not trying to break policies. Learners verify API support, namespace policies, Pod creation permissions, and run **client-side/server-side dry-runs** with **dummy-data** manifests. Do not create cluster-scoped policies or touch other teams' namespaces.

### 12.1. Prerequisites

- Authorized test cluster or dedicated namespace.
- Permission to `get namespace` and at least test `create pods` via API in the lab namespace; cluster-admin is unnecessary.
- Cluster-compatible `kubectl`.
- Never submit real Secret credentials, tokens, or sensitive internal Pod images in samples.
- Remember server-side dry-run **still invokes compatible admission webhooks** and may emit audit/warnings; use authorized namespaces/manifests.
- Never actually create privileged containers, `hostPath`, `hostNetwork`, or high-privilege ServiceAccounts.

### 12.2. Preflight Context and Permissions

~~~bash
kubectl config current-context
kubectl version --client
kubectl get namespace admission-policy-lab
kubectl auth can-i create pods -n admission-policy-lab
kubectl auth can-i get pods -n admission-policy-lab
kubectl auth can-i get namespace admission-policy-lab
~~~

If the namespace does not exist, create it only with approval and after confirming `admission-policy-lab` is unclaimed:

~~~bash
kubectl create namespace admission-policy-lab
~~~

**If the namespace already exists and does not belong to you, do not use or delete it.** Pick another lab namespace name and update paths/names consistently in manifests. If lacking namespace creation rights, use a platform-provided test namespace.

Read namespace policy metadata:

~~~bash
kubectl get namespace admission-policy-lab --show-labels
kubectl get namespace admission-policy-lab \
  -o jsonpath='{.metadata.labels.pod-security\.kubernetes\.io/enforce}{"\n"}'
~~~

The `jsonpath` expression contains dots/special characters in the label key, so escaping varies by shell; if the second command prints unexpected output, verify directly with `--show-labels` or `-o yaml`. **Never add `pod-security.kubernetes.io/enforce=privileged` yourself** just to pass the lab.

### 12.3. Manifest A — Non-Privileged Baseline Pod

Save `admission-good-pod.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: admission-demo-good
  namespace: admission-policy-lab
  labels:
    app.kubernetes.io/name: admission-demo
    owner: demo-platform-team
    environment: lab
    cost-center: demo-only
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  nodeSelector:
    kubernetes.io/os: linux
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

These labels/values are demos only. `busybox:1.36` works when the cluster **allows the default registry**, though if your cluster mandates an internal registry/digest, this manifest **may validly fail policy**. That is an observation point, not a reason to disable policy. If testing on a cluster with its own allowlist, swap the image for an **organization-approved** reference appropriate for the lab.

This Pod omits liveness/readiness probes because it only runs `sleep` and **serves no traffic**. A policy demanding probes on all Pods would reject non-serving workloads, showing why rules must be scoped carefully.

### 12.4. Client Dry-Run vs. Server Dry-Run

~~~bash
# Client-side: local checks/rendering, DOES NOT enforce server admission
kubectl apply --dry-run=client -f admission-good-pod.yaml

# Server-side: sends API request without persisting the new Pod
kubectl apply --dry-run=server -f admission-good-pod.yaml
~~~

Interpreting results:

| Situation | Interpretation |
| --- | --- |
| Client dry-run succeeds | Manifest/command passed local checks; **does not** prove RBAC/admission |
| Server dry-run succeeds | API server accepted the request through applicable checks; **does not** prove image pull, scheduling, or runtime |
| Server dry-run reports RBAC `Forbidden` | Principal cannot create/update that Pod |
| Server dry-run reports PSS violation | Pod Security Admission rejected a rule |
| Server dry-run reports VAP policy violation | Custom validation rejected per match/action |
| Server dry-run reports `webhook does not support dry run` | Webhook `sideEffects` or behavior is incompatible |
| Server dry-run reports webhook TLS/timeout | Admission infrastructure errored; do not jump to blaming Pod YAML |
| Server dry-run reports `AlreadyExists`/patch conflict | Object name already exists; pick another lab name after checking, never overwrite others' objects |

**Never treat a passing server-side dry-run as certification that container security is fully enforced.** No real Pod ran on a scheduler/CRI.

### 12.5. Manifest B — Missing Owner Label to Check Rules

Save `admission-missing-owner.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: admission-demo-missing-owner
  namespace: admission-policy-lab
  labels:
    app.kubernetes.io/name: admission-demo
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
~~~

Test command (**dry-run only**):

~~~bash
kubectl apply --dry-run=server -f admission-missing-owner.yaml
~~~

Outcomes:

- If the cluster has a policy requiring `owner` **bound to the lab namespace** with `Deny`, the request is rejected with a policy message.
- If the binding is `Warn`/`Audit`, dry-run may still succeed alongside warnings/audits.
- If **no custom `owner` policy exists**, the Pod is normally accepted because Kubernetes does not require an `owner` key by default.
- Another controller/webhook might mutate an `owner` label prior to validation; inspect response/mutation behavior and policy architecture.

**Do not report "cluster FAIL" just because missing `owner` passed dry-run.** This lab discovers existing cluster policies rather than assuming the organization installed the lesson's rule.

### 12.6. Manifest C — Intentionally Non-Compliant with Pod Security Restricted, Dry-Run Only

Save `admission-bad-security.yaml`:

~~~yaml
# INTENTIONALLY NON-COMPLIANT. NEVER APPLY WITHOUT --dry-run=server.
apiVersion: v1
kind: Pod
metadata:
  name: admission-demo-bad-security
  namespace: admission-policy-lab
  labels:
    app.kubernetes.io/name: admission-demo
    owner: demo-platform-team
spec:
  restartPolicy: Never
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 600"]
      securityContext:
        privileged: true
        runAsUser: 0
        allowPrivilegeEscalation: true
~~~

**Never run `kubectl apply -f admission-bad-security.yaml`**, even if the test cluster currently has no PSA. This file is solely for observing server-side policy **without creating a privileged Pod**:

~~~bash
kubectl apply --dry-run=server -f admission-bad-security.yaml
~~~

If the namespace sets `enforce: restricted`, you typically see rejection due to `privileged`, non-root, capabilities/seccomp, and/or related constraints. With `warn: restricted`, you receive warnings without a `Deny` from warn mode alone. If the namespace has no enforcement, dry-run may be accepted—**never turn that into an excuse to run it for real**.

### 12.7. Lab A Summary

| Input | What It Checks | Valid Conclusion |
| --- | --- | --- |
| Good Pod + client dry-run | Manifest syntax and local command | Proves nothing about server admission |
| Good Pod + server dry-run | RBAC/admission on live cluster | May pass or be validly rejected by policy |
| Missing owner + server dry-run | Is an owner rule active? | Deny/Warn/Audit/no rule, depending on cluster |
| Bad security + server dry-run | What does PSA/security policy block? | No real privileged Pod created |
| Lacking namespace create rights | Preflight | BLOCKED; do not grant yourself permissions |
| Webhook errors during dry-run | Admission infrastructure | Report to platform owner; do not bypass cluster-wide |

**Lab A PASSES** when you distinguish client vs. server dry-run, inspect existing policies, and create no dangerous resources. A fixed HTTP status is not required since cluster policies vary.

## 13. Lab B — Designing a Warn/Audit Binding for a Platform Sandbox

**Optional, for platform staff or users granted cluster-scoped permissions only.** Not for ordinary app developers in a namespace, because creating `ValidatingAdmissionPolicy` and `Binding` can affect any matching Pods.

### 13.1. Check Capabilities Before Proposing Rollout

~~~bash
kubectl api-resources --api-group=admissionregistration.k8s.io
kubectl auth can-i create validatingadmissionpolicies.admissionregistration.k8s.io
kubectl auth can-i create validatingadmissionpolicybindings.admissionregistration.k8s.io
kubectl get namespace admission-policy-lab --show-labels
~~~

If the API/resources or RBAC are absent, **never install CRDs or grant ClusterRoleBindings yourself**. You can complete the exercise by reviewing the two YAML samples in Section 7 and analyzing Lab A results.

### 13.2. Platform Canary Plan

Platform teams can:

1. Create **uniquely named Policy/Binding revisions** per change ticket and specific test namespace.
2. Select namespace labels **managed solely by platform**, not toggled by apps.
3. Set `validationActions: ["Warn","Audit"]` initially.
4. Test `kubectl apply --dry-run=server` for Pods with and without `owner`.
5. Test a controller-created Pod (Deployment/Job) in **staging**, never production.
6. Gather warnings/audit policy metrics via cluster logging.
7. Fix manifests/labels before flipping `Deny` on the canary namespace.
8. Test behavior on CEL policy errors or expired webhooks.
9. Verify protected namespace labels cannot be modified by app teams.
10. Keep a Binding rollback runbook and monitor controller health.

This is an **approval-gated action plan**, not commands to apply policies automatically.

### 13.3. Example `Deny` Binding After Canary Stabilizes

~~~yaml
# Binding spec EXCERPT per change review
spec:
  policyName: require-pod-owner-label
  validationActions:
    - Deny
    - Audit
  matchResources:
    namespaceSelector:
      matchLabels:
        admission.example.invalid/owner-label-lab: "true"
~~~

Scope must be verified first; **never replace the selector with `{}` or omit it in production** without knowing every matched namespace and system workload exception.

### 13.4. Expected Observed Results

~~~text
Phase 1 — Warn/Audit:
  Pod missing owner → request may be accepted + warning/audit
  Pod with owner    → request evaluated, passes owner rule

Phase 2 — Deny (platform-protected canary namespace only):
  Pod missing owner → admission rejects per policy
  Pod with owner    → passes owner rule, still subject to other policies
~~~

**Do not assume a Pod with `owner` is cleared to run**: it still must pass image policy, PSS, `ResourceQuota`, registry pull, and runtime checks.

## 14. Lab C — Reviewing Deployment Templates and Controller Paths

This exercise is a **manifest review**; no real Deployment needs to be created. The goal is spotting bugs when enforcing Pod rules without checking Pod templates.

### 14.1. Controller Manifest with `owner` in the Wrong Place

~~~yaml
# FOR REVIEW ONLY; image unapproved
apiVersion: apps/v1
kind: Deployment
metadata:
  name: template-owner-demo
  namespace: admission-policy-lab
  labels:
    owner: team-a
spec:
  replicas: 2
  selector:
    matchLabels:
      app: template-owner-demo
  template:
    metadata:
      labels:
        app: template-owner-demo
    spec:
      containers:
        - name: app
          image: busybox:1.36
          command: ["/bin/sh", "-c", "sleep 600"]
~~~

Here `metadata.labels.owner` sits only on the Deployment object; the Pod template lacks `owner`. If the cluster enforces a Pod `owner` policy, Deployment creation succeeds, ReplicaSet tries creating Pods, and **Pods get rejected by admission**, leaving the Deployment Not Ready.

### 14.2. Fix the Pod Template Properly

~~~yaml
# Addition needed under Deployment.spec.template.metadata.labels
template:
  metadata:
    labels:
      app: template-owner-demo
      owner: team-a
~~~

Still insufficient for production if image registries, `securityContext`, and resources are also policy-checked. Fixing one policy violation often reveals the next; systems need clear error messages and CI feedback.

### 14.3. Where to Look When a Rollout Stalls

For **your own real Deployment in an authorized namespace**, inspect:

~~~bash
kubectl -n YOUR_NAMESPACE get deployment YOUR_DEPLOYMENT
kubectl -n YOUR_NAMESPACE describe deployment YOUR_DEPLOYMENT
kubectl -n YOUR_NAMESPACE get replicasets
kubectl -n YOUR_NAMESPACE describe replicaset YOUR_REPLICASET
kubectl -n YOUR_NAMESPACE get events --sort-by=.lastTimestamp
~~~

If the ReplicaSet controller is blocked by admission when creating Pods, Events record `FailedCreate` or the violation message. **Do not run `kubectl delete replicaset` to fix the root cause**; fix the Deployment template/policy and let the controller reconcile desired state.

### 14.4. Comparing Controllers and Early Policy Feedback

| Policy Check | Deployment CREATE Result | ReplicaSet Pod CREATE Result |
| --- | --- | --- |
| Pod `owner` label only | May be accepted | Rejected if template lacks `owner` |
| Deployment root `owner` only | Rejected if root lacks `owner` | Pod `owner` not guaranteed to be checked |
| Deployment template `owner` + Pod `owner` | Early feedback plus fallback guard | Both paths checked within scope |
| PSA Restricted | Controller object may get warning/audit, Pods enforced per PSA | New Pods may be rejected |
| Pod admission image policy | Deployment creation may succeed | Pods lacking approved images rejected |

Good design typically pairs **template validation for early feedback** with **Pod validation to guard direct Pod creation or controller-spawned Pods**. Do not rely on only one when security requires an airtight gate.

## 15. GitOps, Helm, and Policy Ownership

Policy enforcement affects the **delivery workflow** beyond a single `kubectl apply`:

~~~text
Git repository → CI lint → Policy check
              → GitOps controller / Helm operator
              → Kubernetes API + admission
              → Resource stored → controller reconciles
              → Pod admission → scheduler/runtime
~~~

### 15.1. Admission Is the Final Gate; CI Is Early Feedback

CI can run:

- YAML/schema validation.
- Required labels/template checks.
- Registry/digest/attestation verification.
- Policy checks on rendered manifests.
- Unit tests for CEL/policy engine rules when frameworks exist.
- Server-side dry-runs against test clusters to check realistic admission.

However, **CI does not govern all API clients**: an operator can run `kubectl apply` directly, controllers spawn Pods dynamically, or admission mutations alter fields post-CI. Admission inside `kube-apiserver` guards the runtime control-plane entry point.

### 15.2. Helm Charts Generate Secondary Resources

A Helm chart can render:

- Deployments, StatefulSets, DaemonSets.
- CronJobs, Jobs inside Helm hooks.
- ConfigMaps/Secrets.
- ServiceAccounts, RoleBindings.
- Optional sidecars and init containers.

Checking only the main Deployment for an `owner` label while overlooking hook Jobs or init container images can cause `helm install/upgrade` to fail. **Render charts per environment/values** and run policy checks across all generated manifests.

### 15.3. GitOps Reconcile When Admission Denies

If desired state in Git lacks a label or uses an unapproved registry, the GitOps controller retries and receives admission rejections. That triggers alerts/retries, yet **does not mean the controller is broken**. Fix the manifest in the source of truth rather than temporarily dropping policies for a false `Synced` state.

If the controller created a Deployment while Pods are blocked, a `Synced` status on one object does not mean the workload is Healthy. Read **Deployment conditions / ReplicaSet Events / Pod readiness**.

### 15.4. Policy Rollouts Must Also Be Versioned Changes

Admission policies themselves are **critical control-plane resources**. Track:

~~~text
policy_name: require-approved-registry
version: 2026-11-lab-v1
owner: platform-security
target: application-namespaces
action: Warn/Audit -> Deny after approval
tests: compliant + violating manifests, controllers, UPDATE, dry-run
exceptions: list with owner/expiration
rollback: prior binding/version
observability: denied requests, audit, webhook latency
~~~

Never let an app team edit cluster-scoped policy Bindings to bypass image registry reviews. A RoleBinding granting Pod creation must not imply rights to edit admission policies; restrict API permissions on policy resources and scope-selecting namespace labels.

## 16. Handling Exceptions Without Breaking the Policy Model

In real clusters, a rule like "all images must come from internal registries" can conflict with CNI/CSI agents, image signing migrations, or platform-approved diagnostic tools. Allowing everyone to opt out makes the guardrail meaningless; allowing zero exceptions prevents incident recovery.

### 16.1. Criteria for a Valid Exception

Every exception should record:

| Field | Example |
| --- | --- |
| **Policy ID** | `require-approved-image-registry` |
| **Specific workload** | `namespace=platform-storage`, `serviceAccount=csi-controller` |
| **Reason** | Vendor-supplied driver, undergoing registry mirror migration |
| **Approver** | Platform security + storage owner |
| **Expiration date** | Time-bounded per change ticket, never ownerless "forever" |
| **Minimum scope** | Only the approved resource/kind/namespace/image |
| **Compensating controls** | Image digest/signature, node isolation, monitoring |
| **Exit plan** | Upgrade/mirror driver then remove exception |
| **Audit** | Who granted, who uses, count of exempted requests |

**Never let policies opt out via a `policy-skip=true` label set inside developers' own manifests.** If users can set the label, they can self-bypass. Exception identities must rest on platform-controlled sources; namespace selectors/labels must be protected by RBAC and policy.

### 16.2. One Exception Should Not Relax All Policies

For instance, a CSI controller needing `hostPath` and `privileged` may receive a platform-governed exemption from certain PSS checks. That **does not mean** the controller can pull images from arbitrary registries, run with a `cluster-admin` ServiceAccount unnecessarily, or skip image scanning.

Manage exceptions **per policy rule**, rather than "turning off all admission for platform namespaces".

### 16.3. Emergency Rollback Is Not a Silent Bypass

When a new policy prevents controllers from creating Pods:

1. Confirm which policy change matches the error timestamp with evidence.
2. Halt policy rollout; do not keep deleting Pods.
3. Restrict rollback to the faulty Binding/rule/scope per platform incident commander approval.
4. Restore workload/reconciliation; monitor Pod readiness, API errors, and audit.
5. Document the temporary security gap and deadline to restore enforcement.
6. Fix the policy/tests, then roll back out through Warn/Audit/canary.

Never advise someone to run `kubectl delete validatingwebhookconfiguration` or strip all Pod Security labels from production namespaces as a "rescue".

## 17. Why Policies on UPDATE Need a Migration Strategy

Kubernetes has immutable fields, controller-updated fields, and objects created before policies existed. A new rule can accidentally **block safe changes**, such as backfilling an `owner` label onto a legacy Pod or letting a controller update an annotation.

### 17.1. Evaluating CREATE vs. UPDATE Differently

~~~text
CREATE new Pod:
  All mandatory fields can be required immediately.

UPDATE old Pod:
  Old Pod lacks required field.
  If policy demands a state uneditable due to immutability,
  any related UPDATE may be denied.
  Legitimate migration or replacement is needed.
~~~

A validation policy can check `oldObject` during UPDATE for phased rules, while designing conditions carefully: **never allow users to delete an existing label** just because the resource is legacy, and avoid needlessly blocking recovery updates.

### 17.2. Grandfathering Thought Pattern

~~~text
If CREATE:
  - Enforce all new required labels and security constraints.

If UPDATE:
  - If object already compliant: forbid downgrades.
  - If legacy object: allow safe changes toward migration,
    never relax run permissions/images without review.
  - Enforce an expiration date for legacy exemptions.
~~~

This is a **design pattern**, not copy-paste CEL code. Kubernetes does not automatically infer what constitutes a "safe change" for your business; platform engineers must author expressions/tests accounting for `oldObject`, operations, and resource immutability.

### 17.3. UPDATEs on Subresources and Status

Pods/Deployments expose subresources like `status`, `scale`, or other API operations. Policy `resourceRules` must state explicitly whether they match them. Do not assume status updates resemble top-level resource updates or that `oldObject` shares the same shape across subresources.

Accidentally blocking controller status or scale updates breaks autoscaling and monitoring. **Test HPA flows, Deployment rollouts, Jobs, and CronJobs explicitly**, not merely one `kubectl create`.

### 17.4. Policies Blocking Non-Compliant Pods Differ from Policies Fixing Running Pods

Validating admission normally evaluates **newly submitted API requests**. Adding a policy today **does not retroactively delete or fix old Running Pods**. Reaching full compliance requires:

- Inventorying existing objects.
- Fixing desired state in GitOps/Helm.
- Controlled rollouts/Pod recreations when needed.
- Reconciling controllers and validating new requests.
- Auditing/reporting drift on existing objects.

Never treat a new `Deny` Binding as proof that all currently running workloads are compliant.

## 18. Observability: Proving Policies Actually Work

A security control can be declared yet remain inactive due to a Binding mismatch, CRD/version error, unreachable webhook, or wrong namespace label. Gather four types of evidence:

1. **Configuration:** Policy, Binding, match rules, `validationActions`/`failurePolicy`, and webhook configs.
2. **Tests:** one compliant request and one deliberately non-compliant request in an approved scoped environment.
3. **API outcomes:** warning/denial/acceptance with clear policy reason attached.
4. **Operational telemetry:** audit logs, webhook latency/errors, controller Events, workload readiness.

### 18.1. API Policy Objects (Read-Only)

~~~bash
kubectl config current-context
kubectl get validatingadmissionpolicies.admissionregistration.k8s.io
kubectl get validatingadmissionpolicybindings.admissionregistration.k8s.io
kubectl describe validatingadmissionpolicy POLICY_NAME
kubectl describe validatingadmissionpolicybinding BINDING_NAME
~~~

If the cluster lacks VAP or you lack RBAC, commands return errors. Ask the platform owner for the policy inventory; do not create extra objects just to practice readbacks.

### 18.2. Inspecting Webhook Configs If Authorized

~~~bash
kubectl get validatingwebhookconfigurations
kubectl get mutatingwebhookconfigurations
~~~

**Webhook config lists can expose internal Service/CA/URL details.** Never paste raw manifests into public tickets/chats without authorization; never patch/delete webhook configs outside platform duties.

### 18.3. Events and Audit Logs: Do Not Confuse Them

When a Deployment cannot create Pods due to policy:

~~~bash
kubectl -n YOUR_NAMESPACE describe deployment YOUR_DEPLOYMENT
kubectl -n YOUR_NAMESPACE get replicasets
kubectl -n YOUR_NAMESPACE describe replicaset YOUR_REPLICASET
kubectl -n YOUR_NAMESPACE get events --sort-by=.lastTimestamp
~~~

Events typically show controller `FailedCreate` or policy rejection messages. **ValidatingAdmissionPolicy audit annotations reside separately in API audit records** and are not guaranteed to appear in full inside `kubectl get events`. For audit evidence, coordinate with logging/audit pipeline operators.

### 18.4. Metrics to Track

| Metric | Purpose |
| --- | --- |
| Admission request count by operation/resource/namespace | Understand impact scope |
| Policy violations by rule | Identify rules teams struggle to meet |
| Denied requests and reasons | Detect blocked rollouts |
| Warnings/audit annotations | Measure readiness before promoting to `Deny` |
| Webhook latency p95/p99 | Spot admission slowing down the API |
| Webhook timeout/error rate | Separate policy violations from infrastructure errors |
| Pod `FailedCreate` events | Detect controllers unable to reconcile workloads |
| Deployment rollout success/availability | Measure SLO impact when policies turn on |
| Namespace label/exception changes | Detect bypasses or scope drift |
| Image registry policy exception usage | Track supply-chain migration progress |

Never alert solely on raw violation totals: 100 warnings from a canary test and 1 denial blocking `kube-system` carry vastly different severity. Segment by workload criticality, policy action, namespace, owner, and trend.

### 18.5. Error Messages Must Be Actionable

A good denial:

~~~text
Pod rejected by require-pod-owner-label:
metadata.labels['owner'] is required and must not be empty.
See internal policy guide ID: ADMISSION-OWNER-001.
~~~

An unhelpful denial:

~~~text
admission denied
~~~

Policy messages should identify the **field, expectation, and remediation**, without printing entire manifests holding env/Secrets, tokens, or PII. Clear messages let app teams fix issues in one pass rather than blindly retrying.

## 19. Diagnosing Admission Issues: Decision Flow

~~~mermaid
flowchart TD
    A["Apply/rollout failed"] --> B{"Did error occur during API request?"}
    B -->|No, Pod exists| C["Scheduler, kubelet, registry pull,<br/>runtime, app readiness"]
    B -->|Yes| D{"Unauthorized / Forbidden?"}
    D -->|Unauthorized| E["Authentication: kubeconfig/token/expiry"]
    D -->|Forbidden| F{"RBAC or admission message?"}
    F -->|RBAC user/verb/resource| G["Kubernetes authorization"]
    F -->|Policy/webhook deny| H["Read policy ID, rule, namespace scope"]
    D -->|Webhook timeout/TLS| I["Webhook availability/CA/network/failurePolicy"]
    D -->|Unknown/invalid field| J["API schema/version/manifest"]
    H --> K{"Request was Deployment or Pod?"}
    K -->|Deployment| L["Check root/template CEL path"]
    K -->|Controller Pod| M["ReplicaSet/Job Events and Pod template"]
    I --> N["Platform incident & rollback plan"]
~~~

### 19.1. 401 Is Not a Policy Violation

~~~text
error: You must be logged in to the server (Unauthorized)
~~~

This is **Kubernetes authentication** (token, client cert, exec plugin, audience, expiration), not a CEL image/owner rule. Do not try fixing it by adding labels or changing `validationActions`.

### 19.2. RBAC Forbidden Differs from Admission Forbidden

RBAC:

~~~text
deployments.apps is forbidden:
User "developer-a" cannot create resource "deployments"
in API group "apps" in namespace "team-a"
~~~

Admission:

~~~text
admission webhook "policy.example.invalid" denied the request:
Pod must define a non-empty owner label
~~~

**Both can return `Forbidden`**, yet fixes are completely different:

- RBAC: verify principal, verb/resource/namespace, and needed RoleBinding; request permission review.
- Admission: fix manifest/policy rule/Binding scope per security governance.

Never grant `cluster-admin` to fix a CEL owner label denial. Never drop an owner label to fix an RBAC denial.

### 19.3. Webhook Timeout or TLS Failure

Examples:

~~~text
failed calling webhook ...
x509: certificate signed by unknown authority
no endpoints available for service ...
context deadline exceeded
~~~

Platform team investigates:

1. Webhook Service/Endpoints/Pod readiness.
2. Admission webhook `clientConfig`, TLS SAN/CA bundle, and certificate rotation.
3. API server → webhook network path, DNS/service routing.
4. `timeoutSeconds` and controller latency.
5. `failurePolicy`, match rules, namespace/object selectors.
6. Latest upgrade/rollout events.

Do not tell app developers to fix Deployment labels when the admission service has a TLS failure. Never disable webhooks cluster-wide without incident approval.

### 19.4. Pod Rejected by PSS Restricted

Example:

~~~text
violates PodSecurity "restricted":
privileged, allowPrivilegeEscalation, runAsNonRoot, seccompProfile ...
~~~

Fix Pod/container `securityContext` per version/OS constraints, checking privileged/`hostPath`/host namespaces and app compatibility. If a Pod is a CNI/CSI/system component legitimately needing special privileges, the platform team decides namespace/policy exemptions; never downgrade an entire app namespace to `privileged`.

### 19.5. Image Policy Deny Differs from `ImagePullBackOff`

~~~text
Admission Deny:
  Pod CREATE rejected because image reference is disallowed.
  Pod may never exist.

ImagePullBackOff:
  Pod object was created and scheduler/kubelet tried pulling image,
  but registry auth/TLS/tag/digest/availability failed.
~~~

Therefore:

- On admission Deny, fix the image reference/approved policy exception.
- On `ImagePullBackOff`, check registry endpoint, `imagePullSecret`, DNS/TLS, digest existence, rate limits, and kubelet Events.
- **Passing an allowlist policy does not guarantee image pull succeeds.**

### 19.6. Deployment Created, Yet No Pods Appear

If Deployment status stalls:

~~~bash
kubectl -n YOUR_NAMESPACE describe deployment YOUR_DEPLOYMENT
kubectl -n YOUR_NAMESPACE get replicaset -o wide
kubectl -n YOUR_NAMESPACE describe replicaset YOUR_REPLICASET
kubectl -n YOUR_NAMESPACE get events --sort-by=.lastTimestamp
~~~

If ReplicaSet shows `FailedCreate` due to Pod admission, fix **`Deployment.spec.template`** and verify controllers can spawn new Pods. Do not carelessly delete Deployments/PVCs or ReplicaSets when workloads hold data.

### 19.7. Policy Blocks in Production, Not Staging

Possible causes:

- Different namespace labels.
- Binding `namespaceSelector` matches differently.
- Different PSA level/version.
- Different policy engine webhook selectors.
- Environment-specific image registry allowlists.
- Workload template differences from Helm values/Kustomize overlays.

Compare **rendered effective manifests** and platform-managed namespace scopes. Never lower production `pod-security.../enforce` to match staging if staging is weaker.

### 19.8. CEL Policy Evaluation Error

For example, a policy reads `object.spec.template.spec.containers` while `resourceRules` matches `pods`. CEL hits a field path error. Remediation:

1. Verify `resourceRules` and API group/kind.
2. Check typed object shapes for Pod/Deployment/CronJob.
3. Guard optional fields with `has(...)`/proper logic.
4. Test compliant and non-compliant manifests in a test cluster.
5. Inspect `failurePolicy`/Binding actions and audits.
6. Update the policy version through review instead of reflexively disabling it in production.

This is why dedicated policies per resource shape are easier to maintain than one overly complex cross-kind expression.

## 20. Common Misconceptions

**"Admission policies are just RoleBindings."** No. RBAC decides who can call the API; admission checks whether an authorized request meets policy rules.

**"If you can create Pods, any Pod is allowed."** False. PSA, `ValidatingAdmissionPolicy`, and webhooks can reject Pod manifests.

**"Creating a `ValidatingAdmissionPolicy` means the policy is enforcing."** No. You also need a matching Binding/scope/actions.

**"`validationActions: [Warn, Audit]` stops bad manifests."** No. `Warn`/`Audit` are for observation; `Deny` rejects per Binding behavior.

**"`failurePolicy: Fail` means every request is denied."** False. It controls evaluation/webhook error handling per semantics, not policy rules and Bindings.

**"`ValidatingAdmissionPolicy` can automatically add an `owner` label."** No. Validation inspects; mutation/defaulting is a separate mechanism.

**"Labels on a Deployment automatically appear on its Pods."** False. Pods inherit labels from `spec.template.metadata.labels`, not root Deployment metadata labels.

**"A policy checking Pod containers also checks Deployment templates."** No. `Pod.spec.containers` and `Deployment.spec.template.spec.containers` are distinct paths.

**"A Deployment-only policy protects all Pods."** No. Pods can be created directly, by Jobs/CronJobs, or by other controllers.

**"PSA Restricted always denies Deployment CREATE if its Pod template is invalid."** Never assume that; Pod enforcement and workload warn/audit have distinct scopes by PSA/version.

**"If the Deployment exists, Pods will definitely run."** No. ReplicaSet Pod creation can still fail admission, image pull, or scheduling (`Pending`).

**"A registry prefix allowlist proves an image is signed."** False. Prefixes only check the reference string; separate signature/provenance verification is required.

**"Having `@sha256:` in an image reference guarantees safety."** False. You need valid canonical digests, trusted registries, push controls, provenance, scanning, and runtime verification.

**"The `:latest` tag ensures you always run the newest secure image."** False. Tags are mutable and prove nothing about security posture; digests pin versions though aren't sufficient alone.

**"Admission knows in advance whether kubelet can pull the image."** No. `ImagePullBackOff` happens at runtime after the API accepts the Pod.

**"Policies only need to inspect regular containers; init containers are always safe."** False. Init/ephemeral containers carry their own images and security exposure.

**"Setting `runAsNonRoot: true` means a Pod has zero vulnerabilities."** False. Privileged settings, capabilities, syscalls, images, ServiceAccounts, networking, apps, and node runtimes all matter.

**"PSS Restricted requires `readOnlyRootFilesystem: true` on every Pod."** Do not assume that as a built-in Restricted rule; it is usually an additional organizational policy.

**"Requiring probes on every container is always right."** False. Batch Jobs, init containers, and sidecars have different lifecycle/health semantics.

**"VPA will automatically fix missing CPU/memory requests when required by admission."** No. VPA has its own update modes/metrics/setup; mutations/`LimitRange`/policies can conflict.

**"Forcing `automountServiceAccountToken: false` cluster-wide is always safe."** No. Controllers/operators calling `kube-apiserver` will break.

**"Labels like `owner` are always trustworthy when present on a Pod."** No. Developers can set/edit them themselves without guardrails protecting values and ownership.

**"`namespaceSelector` is an unbypassable boundary."** False if users can edit the namespace labels the selector relies on.

**"`objectSelector` exemption labels are safe defaults."** Not if subjects under control can set those labels themselves.

**"Running server dry-run means zero changes or side effects can occur in webhooks."** Dry-run skips normal resource storage, yet still invokes compatible admission webhooks and depends on truthful `sideEffects` implementations.

**"Client dry-run passing means admission passes."** No. Client dry-run cannot substitute for server validation.

**"Webhooks should default to `Ignore` so Kubernetes is never blocked."** No. It is a trade-off between security guarantees and availability requiring a threat model.

**"Webhooks should default to `Fail` without needing HA/monitoring."** Dangerous. Admission service outages can block API operations broadly.

**"A cluster-wide policy is always better than controlled scoping."** No. It can block `kube-system`/platform controllers; scope and exceptions need review.

**"To roll back a policy, just delete all webhook configs."** No. Follow change/incident processes, roll back exact scopes, and restore enforcement.

**"Enabling `Deny` on CREATE today makes old Pods compliant automatically."** No. Admission does not retroactively fix runtime objects.

**"A rule for CREATE always works for UPDATE."** No. Legacy resources, immutability, `oldObject`, and controller updates must be accounted for.

**"Every `Forbidden` error comes from RBAC."** False. Admission can also return `Forbidden`/`Invalid`.

**"Every Pod `Pending` error comes from admission."** No. Admission denials usually prevent Pod creation; `Pending` points to scheduler/storage/capacity.

**"Warnings in `kubectl` always show up in the GitOps UI."** Not guaranteed. Depends on client/controller forwarding, logging, and audit pipelines.

**"If the policy engine Pod is `Running`, the webhook definitely works."** No. Services, TLS, CA bundles, match rules, and API server connectivity can still fail.

**"Image registry allowlists replace image scanning and SBOMs."** No. Source control and content/provenance checks complement each other.

**"If production namespaces have strict policies, staging doesn't need them."** Dangerous. Staging needs representative policies so issues don't surface only during production rollouts.

**"An admission-compliant Pod ensures the app will become Ready."** No. Probes, image pulls, dependencies, filesystems, quotas, and app code can still fail.

## 21. Short Case Studies: Practical Policy Decisions

### 21.1. Case A — Requiring an `owner` Label, Yet Pods Lack It

**Context:** Deployment `orders-api` has `metadata.labels.owner=team-orders`, yet its template omits `owner`. The production namespace enforces a `Deny` Pod policy requiring `owner`.

**Sequence:**

~~~text
Deployment CREATE → stored
ReplicaSet CREATE → stored
Pod CREATE        → denied by policy: missing owner
Deployment Ready  → 0/3 or unable to reach desired replicas
~~~

**Resolution:** fix `Deployment.spec.template.metadata.labels.owner`, verify selectors aren't illegally modified, roll out via GitOps, and inspect ReplicaSet Events/Pod readiness. Also add Deployment template validation for earlier feedback.

### 21.2. Case B — Valid Registry Image, Yet `ImagePullBackOff`

**Context:** Pod specifies `registry.company.example/approved/web@sha256:...`, allowed by the admission prefix policy, yet fails to start.

**Investigation:** check whether the digest exists in the repository, whether kubelet/nodes have valid CA trust/network access/credentials, whether `imagePullSecret` is bound to the right ServiceAccount/Pod, and whether registry rate limits hit. **Do not modify the CEL allowlist** since policy already allowed it; the failure is at image pull/runtime.

### 21.3. Case C — App Requests a Privileged Init Container

**Context:** A legacy migration init container requests `privileged`, while the team namespace enforces PSS Restricted.

**Do not do:** switch `pod-security.kubernetes.io/enforce=privileged` across the entire production namespace.

**Proper design:** investigate why migration needs `privileged`; move migrations into build/controller/node bootstrap or platform-managed workloads; consider narrow exemptions only with threat models, approvals, and expirations. **One app init step is no reason to drop guardrails for an entire namespace.**

### 21.4. Case D — Policy Forces Readiness Probes on a CronJob

**Context:** A generic policy requires `readinessProbe` on every container. A short-lived reporting CronJob exiting 0 without opening an HTTP port gets rejected at admission.

**Cause:** the rule fails to separate serving workloads from batch workloads. Narrow scope/conditions by workload type and health semantics. **Do not add fake readiness probes just to appease policy**, as it falsifies manifests and can distort runtime behavior.

### 21.5. Case E — Users Self-Apply an Exemption Label

**Context:** A webhook skips Pods carrying `metadata.labels.policy-exempt=true`. Users permitted to create Pods add that label themselves.

**Risk:** anyone can bypass registry/privilege policies. Move exemptions to platform-controlled sources, restrict who can edit selection labels, enable auditing, and enforce approvals/expirations.

### 21.6. Case F — Webhook Unavailable During Node Pool Autoscale

**Context:** API server must call a fail-closed webhook; all webhook endpoints are NotReady. Scale-up controllers keep creating Pods, yet requests are rejected.

**Impact:** the bottleneck is not node capacity, it is blocked admission infrastructure. Platform must restore the webhook Service/TLS/replicas or trigger an approved rollback; monitor latency/errors and prevent policies from becoming single points of failure.

### 21.7. Case G — New Policy Only Blocks Updating Old Pods

**Context:** Legacy Pods lack `cost-center`, and a new policy matches CREATE/UPDATE. An automation tries adding a logging annotation and gets rejected.

**Cause:** the policy lacks a legacy migration plan. Fix source manifests, apply time-limited grandfathering via `oldObject` if genuinely needed; never wipe out all running legacy Pods recklessly when stateful data/availability constraints exist.

### 21.8. Case H — Image Reverts to Tag After Webhook Mutation

**Context:** CI rendered a digest-pinned image, yet a mutating webhook rewrites the image reference to route through a registry mirror; validating rules inspect only the post-mutation prefix.

**Questions:** where was the source verified, does mirror mapping preserve digests/signatures, what is the final Pod spec, and do scanners/audits capture provenance? Even syntactically valid image rewrites can break source invariants without an end-to-end verification pipeline.

## 22. Self-Assessment Exercises

1. Which distinct questions do authentication, authorization, and admission answer in the Kubernetes API?
2. Why can a user with RBAC `create deployments.apps` still be rejected when applying a Deployment?
3. How do mutating admission and validating admission differ?
4. What are the common levels and modes of Pod Security Admission?
5. Why does PSA `enforce: restricted` not automatically mean Deployment CREATE fails when its template violates Restricted?
6. Why check both Deployment root labels and Pod template labels?
7. If a Deployment root has `owner` while the template omits it, what happens to the controller?
8. What does `apiGroups: [""]` mean in a VAP rule?
9. At which field paths do Deployments, Pods, and CronJobs declare `containers`?
10. Does a `ValidatingAdmissionPolicy` alone without a matching Binding guarantee enforcement?
11. Does `validationActions: [Warn, Audit]` reject a Pod missing `owner`?
12. When should you promote from `Warn`/`Audit` to `Deny`?
13. What does `failurePolicy: Fail` handle differently from `validationActions`?
14. Why is `startsWith("registry.example")` insufficient for an image registry allowlist?
15. Does an image digest prove the image is signed and free of vulnerabilities?
16. Why can a policy checking only `containers` miss security risks?
17. A policy requires `runAsNonRoot` at container level while a Pod sets it only at Pod level. What happens?
18. Do `allowPrivilegeEscalation: false` and `readOnlyRootFilesystem: true` serve the same purpose?
19. How do PSA Restricted and custom read-only root filesystem rules differ?
20. A batch Job lacks a readiness probe. Should it be blocked by a blanket rule requiring probes on all Pods?
21. What roles do CPU request, memory request, and memory limit play in scheduling and runtime?
22. Why should `automountServiceAccountToken: false` not be forced on all operators?
23. When does admission validating Secret references still fail to guarantee Pod startup?
24. Is a `namespaceSelector` using labels editable by app teams a trustworthy boundary?
25. Why is `objectSelector` with `policy-exempt=true` an anti-pattern if developers can set it themselves?
26. How does client dry-run differ from server-side dry-run?
27. A server-side dry-run fails due to webhook `sideEffects`. Can you conclude the workload manifest is invalid?
28. An app passes admission yet stays in `ImagePullBackOff`. What should you check?
29. A Pod is persisted by the API yet the scheduler reports `Insufficient memory`. Can admission create nodes?
30. Why should you not enable cluster-wide `Deny` right after writing a CEL expression?
31. A new CREATE/UPDATE policy causes updates to old Pods to be denied. What migration strategies exist?
32. Which scenarios can `oldObject` support during UPDATE validation?
33. Why must `status`/`scale` subresources be inspected when designing policies matching UPDATE?
34. What consequences can a webhook timeout with `failurePolicy: Fail` trigger?
35. Which TLS problems prevent the API server from calling a webhook?
36. Why can CI policy linting not replace admission inside `kube-apiserver`?
37. Why is checking only Pods insufficient when ignoring Helm-generated Job hooks?
38. A ReplicaSet reports `FailedCreate` while the Deployment created successfully. Where do you gather evidence?
39. Can a registry control policy replace image scanning/attestation? Why?
40. List eight required fields for a responsible policy exception.
41. `owner` is missing, yet server dry-run succeeds. Give at least three explanations.
42. When can policy enforcement disrupt node recovery/scale-up?
43. If a Pod sets `privileged: true` in a PSA Restricted namespace, what is the right fix?
44. Why does a compliant Pod not guarantee the application meets its SLO?
45. Propose a production rollout plan for label, registry, and run-permission policies.

### Answer Hints

- **Q1:** AuthN identifies the principal; AuthZ checks verb/resource permissions; admission inspects/mutates objects passing prior checks.
- **Q2:** Admission validation/PSA/webhooks can reject manifests even when RBAC allows them.
- **Q3:** Mutation modifies/adds fields; validation allows or rejects based on rules without defaulting.
- **Q4:** Levels Privileged/Baseline/Restricted; modes enforce/warn/audit per version/namespace.
- **Q5:** PSA enforce focuses on Pod admission; controller resources may be persisted while controller-spawned Pods get blocked.
- **Q6:** Root labels describe the Deployment; template labels propagate to Pods for selectors/policies/ownership.
- **Q7:** Deployment/ReplicaSet exist while Pod CREATE is denied, leaving rollout Not Ready.
- **Q8:** Core API group (e.g., Pods/Services), distinct from `apps` and `batch`.
- **Q9:** Pod `spec.containers`; Deployment `spec.template.spec.containers`; CronJob `spec.jobTemplate.spec.template.spec.containers`.
- **Q10:** No; requires a matching Binding and appropriate `validationActions`.
- **Q11:** Not from `Warn`/`Audit` alone; it emits warnings/audits on violations while other policies still apply.
- **Q12:** After inventory and legacy remediation, canary/rollout tests, exception governance, and SLO/rollback readiness.
- **Q13:** Evaluation errors/failure behavior; distinct from deny/warn/audit when rules evaluate false.
- **Q14:** Prefixes lacking delimiters can accept lookalike/attacker hostnames; canonical reference parsing is required.
- **Q15:** No; digests pin manifests, requiring trusted publishers, signing/attestation, scanning, and governance.
- **Q16:** `initContainers`, `ephemeralContainers`, and sidecars carry their own images/privileges; check per schema.
- **Q17:** False denials can occur if the rule ignores Pod-level inheritance.
- **Q18:** No; one limits privilege escalation, the other blocks writes to the root filesystem.
- **Q19:** PSS defines standard versioned checks; read-only rootfs is typically an extra custom policy.
- **Q20:** No; batch jobs do not serve network traffic, so scope by workload class.
- **Q21:** Requests guide scheduler/accounting; memory limits bound usage and OOM behavior.
- **Q22:** Operators/controllers need ServiceAccount tokens to call the Kubernetes API; scope appropriately.
- **Q23:** Secret/key might not exist, or RBAC/kubelet mounts/runtime config may fail; checking references alone is insufficient.
- **Q24:** No; apps could edit/drop the label to leave scope if unprotected.
- **Q25:** Users self-exempt; exemptions must rely on trusted sources and audits.
- **Q26:** Client dry-run skips server admission; server dry-run runs applicable API/admission checks without persisting.
- **Q27:** No; it may reflect webhook dry-run incompatibility or infrastructure errors.
- **Q28:** Registry auth/TLS/DNS, digest/tag existence, `imagePullSecret`, node/kubelet Events.
- **Q29:** No; scheduler/node autoscaler/ResourceQuota are separate mechanisms.
- **Q30:** Can block production controllers, legacy Pods, scale-ups, lifecycle updates, and availability.
- **Q31:** Warn/audit, fix desired manifests, staged migration, time-bounded grandfathering, canary.
- **Q32:** Compare old/new state, forbid downgrades, and support legacy transitions.
- **Q33:** Avoid breaking controller/status/HPA updates from schema mismatches or overly broad scopes.
- **Q34:** API requests rejected; rollouts and controller recovery stalled.
- **Q35:** Wrong CA bundle, expired cert, wrong SAN hostname, Service endpoint/TLS chain failure.
- **Q36:** Users/controllers can call the API outside CI, and mutations can alter objects post-CI.
- **Q37:** Jobs/CronJobs/hooks spawn Pods via controllers; init containers and different resource paths also exist.
- **Q38:** `describe replicaset`, namespace Events, deployment conditions, and policy audit logs.
- **Q39:** No; registry allowlists only constrain source strings, not code/provenance verification.
- **Q40:** Policy ID, scope, reason, owner, approver, expiry, compensating controls, audit, exit plan.
- **Q41:** Missing Binding/match, `Warn`/`Audit` action, mutation added `owner`, or rule excludes namespace/operation.
- **Q42:** Unavailable/fail-closed webhooks or overly broad Pod policies blocking controller Pod creation during node recovery.
- **Q43:** Fix the Pod spec to remove `privileged`; if genuinely needed for platform infra, review a separate exception rather than disabling namespace PSS.
- **Q44:** Image pulls, scheduling, quotas, probes, networking, dependencies, and app code can still fail post-admission.
- **Q45:** Inventory → CI/policy tests → `Warn`/`Audit` → fix templates/exceptions → canary `Deny` → monitor → gradual rollout → rollback plan.

## 23. Checklist Before Enabling Admission `Deny`

A policy can be "security-correct" yet **undeployable** because it stalls workload controllers, stops Pod creation, or blocks operators from recovering incidents. The table below is for policy authors and change reviewers.

| Check Item | Required Evidence |
| --- | --- |
| **Policy owner** | Platform/security lead, on-call rotation, and change ticket |
| **Objective** | Label, registry, run permission, or mandatory config rules clearly stated |
| **Threat model** | Risks mitigated by policy and remaining layers still required |
| **Version support** | Kubernetes server, served admission APIs, policy engine/webhook compatibility |
| **RBAC to create/edit policy** | Only approved principals hold cluster-scoped rights |
| **Rule syntax** | CEL/schema expressions tested against actual API version |
| **Resource kinds** | Pod, Deployment, StatefulSet, Job, CronJob, DaemonSet, and other needed types |
| **Pod template paths** | Matches each kind's shape; never use Pod paths on Deployments |
| **Operations** | CREATE, UPDATE, DELETE/subresources intentionally evaluated |
| **Legacy objects** | Count, migration plan, grandfathering rules, and expiration |
| **Container coverage** | Regular/init/ephemeral containers per appropriate scope |
| **Label rules** | Root/template/selectors aligned and owner values trustworthy |
| **Protected labels** | App teams cannot edit labels to self-exempt |
| **Image references** | Canonical registry host, repository, tag/digest, architecture |
| **Image verification** | Signatures/provenance/scanning when required, beyond prefixes |
| **Run permissions** | PSS/PSA, UID, privilege escalation, capabilities, seccomp |
| **Runtime requirements** | Linux/Windows, kernel/CRI, node admission compatibility |
| **Mandatory resources** | CPU/memory requests/limits aligned with Quota/LimitRange/VPA |
| **Probes** | Required only on serving workloads |
| **ServiceAccount** | Token mounts and RBAC matched to app/controller needs |
| **Storage/network** | `hostPath`/CSI/network policies not inadvertently broken |
| **Namespace scope** | Binding `namespaceSelector`/`matchConstraints` accurate and protected |
| **Object selector scope** | No untrusted labels opening bypasses |
| **System workload exceptions** | `kube-system`/CNI/CSI/monitoring verified with runbooks |
| **Warn/Audit phase** | Violation data, causes, owners, and timelines collected |
| **Compliant test** | At least one valid manifest passes server-side admission |
| **Non-compliant test** | Each rule has violating input producing clear error messages |
| **Controller test** | Deployment → ReplicaSet → Pod, Job/CronJob, and rollouts tested |
| **Dry-run support** | Webhook `sideEffects` compatible; no disallowed side effects |
| **PSA version** | `enforce`/`warn`/`audit` labels and versions pinned/reviewed |
| **Validation action** | `Deny`/`Warn`/`Audit` phased cleanly without invalid combinations |
| **Failure policy** | `Fail`/`Ignore` trade-off approved |
| **Webhook HA** | Replicas, TLS rotation, networking, timeouts, and endpoint readiness |
| **Error messages** | Include policy ID, missing field, and remediation guidance |
| **GitOps integration** | Source manifests, Helm renders, Kustomize overlays, and CI checks |
| **Observability** | Warnings, audits, denial rate, webhook latency, failed Pod creates |
| **SLO impact** | Rollout success, Pod availability, node recovery, and autoscaling |
| **Emergency playbook** | Targeted Binding/rule rollback, on-call, approval, expiry |
| **Post-change review** | No workload/data loss; policy enforces as intended |

### 23.1. Policy Acceptance Tests Should Include Negative Cases

Example for `require-pod-owner-label`:

~~~text
Expected Allow:
  CREATE Pod with non-empty owner, right namespace, valid schema.

Expected Violation:
  CREATE Pod missing owner.
  CREATE Pod with empty owner.
  CREATE Pod with malformed owner, if disallowed by rule.

Expected Not Applicable:
  Objects of other kinds/scopes outside policy match.

Expected Controller Behavior:
  Deployment template has owner → created Pods carry owner.
  Deployment template lacks owner → early feedback via controller policy
  or Pod CREATE denial with ReplicaSet FailedCreate observed.

Expected Recovery:
  Fix manifest to satisfy rule → rollout resumes without disabling policy.
~~~

If a rule enforces registries, include positive/negative tests for:

~~~text
registry.company.example/approved/web@sha256:<valid-digest>
registry.company.example.attacker.invalid/approved/web:latest
docker.io/library/web:latest
registry.company.example/unapproved/web@sha256:<valid-digest>
registry.company.example:5000/approved/web@sha256:<valid-digest>
~~~

These lines are **illustrative reference strings** without guaranteeing real images exist. Tests check parsers/rules only; never pull or run unknown images. Explicitly decide policy for registry ports/aliases/mirrors to prevent false positives and bypasses.

### 23.2. Acceptance and Rejection Tests Must Never Use Sensitive Data

A manifest carrying plaintext Secret values, internal auth tokens, or customer data risks exposure if logged by an admission webhook. Use **dummy/test values**, restrict request body logging, protect audit/trace pipelines, and never echo credentials in error messages.

## 24. Scoped Lab Cleanup

If you only executed **server-side dry-runs** from Section 12 and read-only commands, **no new Pods were stored** by dry-runs. However, namespace `admission-policy-lab` may have been created during setup.

### 24.1. Inspect Before Cleaning Up

~~~bash
kubectl config current-context
kubectl get namespace admission-policy-lab --show-labels
kubectl -n admission-policy-lab get pods,deployments,replicasets,jobs,cronjobs
kubectl -n admission-policy-lab get pvc
kubectl -n admission-policy-lab get secrets,configmaps,serviceaccounts
~~~

If the namespace does not exist, `get` returns `NotFound`; do not create a namespace just to clean it up. If it holds someone else's resources, **do not delete the namespace**.

### 24.2. Delete the Namespace Only If You Are Sole Owner

Only if **you created the namespace for this lab**, no resources need keeping, no one else uses it, and you have permission:

~~~bash
kubectl delete namespace admission-policy-lab
~~~

**Namespace deletion removes Secrets, PVCs, and many resource types omitted by `kubectl get all`.** Never run this on a shared namespace; if unsure, confirm with the platform owner.

If a platform team deployed the **cluster-scoped canary policy/binding** in Section 13, follow a **dedicated platform cleanup runbook**:

1. Identify exact Policy/Binding names and UIDs per change ticket.
2. Verify no namespaces/clients still rely on the rule.
3. Archive audit/monitoring results.
4. Roll back/clean up **only the canary policy/binding**, never shared policies.
5. Verify primary compliance enforcement remains active.

**Never include `kubectl delete validatingadmissionpolicy --all` or `delete validatingwebhookconfiguration --all` in lessons**, as those strip cluster-wide security guardrails. Never alter PSA namespace labels to disable checks.

### 24.3. Evidence-Based Lab Report Without Fabricated Numbers

~~~text
CONTEXT:                    <approved test cluster>
NAMESPACE:                  admission-policy-lab
KUBERNETES_SERVER_VERSION:  <actual value if readable>
CURRENT_USER_CAN_CREATE:    yes / no / blocked
PSA_ENFORCE_LABEL:          <restricted/baseline/none/unknown>
VAP_API_SUPPORTED:          yes / no / cannot read
POLICY_BINDING_SCOPE:       <lab/none/unknown>

CLIENT_DRY_RUN_GOOD:        accepted / rejected / blocked
SERVER_DRY_RUN_GOOD:        accepted / rejected / blocked
SERVER_DRY_RUN_NO_OWNER:    accepted / warn / denied / blocked
SERVER_DRY_RUN_PRIVILEGED:  accepted / warn / denied / blocked

DENIAL_POLICY_ID:           <if observed, never fabricate>
ERROR_LAYER:                RBAC / admission / webhook / schema / unknown
REAL_PRIVILEGED_PODS_RUN:   no
CLUSTER_POLICY_CHANGED:     no (per lab A scope)
WEBHOOK_GLOBAL_EDIT:        no
NAMESPACE_CLEANUP:          completed / owned by platform / not created
RESULT:                     PASS / BLOCKED / FAILED + evidence
~~~

For platform-only Section B, include policy/binding version, actions, approved scope, warning/denial metrics, exception list, rollback owner, and cleanup ticket. Never report "enforced cluster-wide" merely because YAML samples exist in the lesson or a dry-run succeeded.

## 25. Key Takeaways

- **Admission policies protect the `kube-apiserver` write path**, sitting after authentication and authorization, before object persistence and controller reconciliation.
- **RBAC and admission are independent layers:** having permission to create Deployments/Pods does not waive label, registry, run-permission, or configuration rules.
- **Label rules must target both controller metadata and Pod templates**, using protected sources for ownership rather than trusting unverified labels as security identities.
- **Image registry controls require canonical checks and provenance:** naive string prefixes or bare `@sha256:` substrings are insufficient for supply-chain safety; verify both regular and init/ephemeral containers across workload types.
- **Run permissions should leverage Pod Security Standards (`Baseline`/`Restricted`)** alongside `securityContext` inheritance checks and narrow platform exceptions, remembering runtime/node enforcement still matters.
- **Mandatory configs must fit workload classes:** CPU/memory requests/limits, probes, and `automountServiceAccountToken` must distinguish serving apps from batch Jobs and controllers.
- **CEL `ValidatingAdmissionPolicy` + `Binding` reduce external webhook dependencies** for pure object rules, separating rule definitions from `Warn`/`Audit`/`Deny` actions and scopes.
- **Always roll out through `observe → warn/audit → remediate → canary → deny`**, testing CREATE/UPDATE, controller paths, and server-side dry-runs while maintaining scoped rollback and exception governance.
