# Default ServiceAccount and Dedicated Per-Application Identities

## 1. The Problem: Two Pods Run Fine, but Should They Share One Identity?

A team deploys three Kubernetes components: a frontend that only serves HTML, a worker reading a ConfigMap containing feature flags, and an internal controller that needs to read the status of several Pods. All three Pods are created successfully with no `serviceAccountName` in their manifests. Upon inspection, all three are running with the **namespace's `default` ServiceAccount**. One developer remarks: "The Pods already have a Kubernetes identity—let's just use `default` to keep things simple."

This is a risky decision. Kubernetes **assigns a default identity to Pods**, yet that identity does not guarantee suitable permissions, nor should every application share the same permissions. If someone later attaches a RoleBinding granting permission to read Secrets to `default`, **every Pod in the namespace using this ServiceAccount** inherits those permissions. A compromised application could use the credential mounted in its Pod to query the Kubernetes API within whatever privileges have been granted.

A sounder principle is to **provision a dedicated ServiceAccount per application or group of workloads sharing identical permission needs**, grant least-privilege RBAC, and mount API tokens only when needed.

This lesson belongs to the **Identity and Authentication** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. It connects Pod identity with Deployments, namespaces, the Kubernetes API, RBAC, Secrets, Services, networking, workload lifecycles, monitoring, and troubleshooting according to **desired state** and safe-operation principles.

### Learning Objectives

After this lesson, you will be able to:

1. Explain what a ServiceAccount is and how it differs from human user/group accounts in an IAM system.
2. Describe how a Pod receives the `default` ServiceAccount when `serviceAccountName` is omitted.
3. Distinguish **identity**, **authentication**, **authorization**, and the effect of Roles/RoleBindings.
4. State the Kubernetes identity format `system:serviceaccount:<namespace>:<name>` and its associated groups.
5. Understand modern **projected, bounded, time-limited** tokens and why legacy long-lived Secret tokens should not be used out of habit.
6. Decide when to set `automountServiceAccountToken: false` on a Pod or ServiceAccount.
7. Provision a dedicated identity with `get` permission for a single ConfigMap for an app, leaving `default` unprivileged.
8. Verify the difference between a Pod using `default`, a Pod using a dedicated ServiceAccount, and a Pod without a mounted token.
9. Diagnose `Unauthorized` (401), `Forbidden` (403), wrong-audience tokens, expired tokens, unreachable APIs, and mis-scoped RBAC.
10. Design workflows to migrate workloads to dedicated ServiceAccounts, audit access, and roll back safely.

> **Safety boundary:** Never edit RoleBindings/ClusterRoleBindings in production namespaces, never use `cluster-admin` to run labs, and never print/copy ServiceAccount tokens into terminals, Git, chat, or logs. This lab strictly uses a dedicated namespace `identity-sa-lab` and ConfigMaps with mock data. If cluster admission or RBAC blocks a step, record the limitation and stop rather than trying to bypass permissions.

## 2. ServiceAccount Is a Workload Identity, Not a Human User

### 2.1. ServiceAccount Is a Namespaced Resource

A `ServiceAccount` is a Kubernetes object with a name and namespace defining a **non-human identity** for a Pod/workload to interact with the Kubernetes API or integrate with configured authentication mechanisms.

Example:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: payments-api
  namespace: payments
```

This identity is recognized by the Kubernetes API as:

```text
system:serviceaccount:payments:payments-api
```

Typical groups include:

```text
system:serviceaccounts
system:serviceaccounts:payments
system:authenticated
```

A RoleBinding policy can target a specific ServiceAccount directly, or it can target **an entire group**. Therefore, when diagnosing permissions, do not look only for RoleBindings pointing directly to the SA name; also check permissions assigned via groups and ClusterRoleBindings if authorized to read them.

### 2.2. ServiceAccounts Differ from Human Identities

| Identity Type | Typically Used By | Credential Source | Characteristics |
| --- | --- | --- | --- |
| Human user/group | Engineers, authenticated CI operators | OIDC, client certificate, kubeconfig/credential plugin | Governed via IdP/IAM and corporate policies |
| Kubernetes ServiceAccount | Pods/controllers running workloads | Projected ServiceAccount token via TokenRequest or approved issuance | Namespace/name tied to a Kubernetes workload |
| Cloud workload identity | Pods calling cloud APIs | Federation of SA token to cloud IAM, if configured by platform | Requires separate cloud mapping/trust/role |
| Application identity | Services calling other services | mTLS, JWT/OAuth, or application mechanism | Does not arise automatically from Kubernetes RBAC |

**A ServiceAccount is not a Kubernetes User object for managing employees.** Creating SA `payments-api` neither creates a user at the cloud provider nor grants database access.

### 2.3. One ServiceAccount Can Be Used by Multiple Pods

A ServiceAccount is not strictly one-to-one with a Pod. Multiple replicas in a Deployment can use the same `serviceAccountName`; in the modern mechanism, each Pod receives a projected token bound to that specific Pod.

This is appropriate when replicas share the **exact same minimal permissions**. However, if a frontend does not need the Kubernetes API while a worker needs to read a ConfigMap, sharing one SA with combined rights **widens the attack surface**. Separate identities whenever permission requirements diverge.

### 2.4. Namespace Is the Naming Boundary of a ServiceAccount

A Pod can reference a ServiceAccount only by **name within the same namespace**. There is no standard syntax such as `serviceAccountName: other-namespace/reader` to use an SA from another namespace.

However, a RoleBinding in a target namespace can reference a ServiceAccount **in a source namespace** as a subject to grant access to resources in the target namespace. That is **cross-namespace authorization via RBAC**, not a Pod adopting an SA from another namespace. Use it only when backed by specific architectural needs, authorization, and controls.

## 3. The `default` ServiceAccount: Auto-Assignment and Limits

### 3.1. Every Namespace Typically Has an SA Named `default`

When a new namespace is created, the Kubernetes ServiceAccount controller normally creates `ServiceAccount/default` inside that namespace. Creation is asynchronous, so immediately after creating a namespace, the SA might not appear instantaneously.

Check:

```bash
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get serviceaccount default -o yaml
```

Replace `APP_NAMESPACE` with a confirmed namespace. If missing, inspect the namespace and controller status rather than manually creating `default` in system namespaces.

### 3.2. Pods Omitting `serviceAccountName` Use `default`

Manifest:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: frontend
  namespace: shop
spec:
  containers:
    - name: web
      image: nginx:stable-alpine
```

After admission, if the Pod is validly created in namespace `shop`, `spec.serviceAccountName` is normally `default`.

```mermaid
flowchart LR
  POD["Pod frontend omits serviceAccountName"] --> ADM["ServiceAccount admission"]
  ADM --> SA["shop / ServiceAccount default"]
  SA --> ID["Identity: system:serviceaccount:shop:default"]
  ID --> RBAC["API authorization per bound permissions"]
```

**Omitting `serviceAccountName` does not mean running "without a Kubernetes identity."** In typical modern Pods, the default identity can also receive a token via a projected volume unless automounting is disabled or admission/platform policies alter behavior.

### 3.3. `default` Does Not Automatically Have Admin Rights

In a cluster using standard RBAC without broad grants, `default` **is not automatically permitted to read Secrets, create Deployments, or manage all Pods**. It may reach certain API discovery endpoints via `system:authenticated` group permissions, yet **you must never interpret that as workload-reading rights**.

However, effective permissions can change due to:

- RoleBindings in the namespace targeting `default` or `system:serviceaccounts:<namespace>`.
- ClusterRoleBindings targeting the SA or `system:serviceaccounts`/`system:authenticated`.
- Authorization webhooks, ABAC, or admission policies used by the platform.
- Integrations/extensions granting rights outside Kubernetes RBAC.

**Never treat "the default SA currently has no permissions" as a permanent guarantee.** Permissions can expand whenever someone modifies RoleBindings.

### 3.4. Risks of Attaching Permissions to `default`

Suppose three workloads in namespace `shop` all use `default`. A team creates a RoleBinding for `default` granting `get/list secrets` so a controller works quickly.

Consequence: the frontend app, unrelated worker, and controller sharing that SA **all inherit those permissions**. A compromised container can query Secrets it never needed before.

**Better alternative:** create `ServiceAccount/secret-reader` solely for the needed controller, constrain resources/verbs/namespace, and set `serviceAccountName` on the controller's Pod template. Keep `default` free of special grants.

## 4. Pod Authentication and Authorization Path to the API Server

### 4.1. Identity Does Not Automatically Create Permissions

```mermaid
flowchart LR
  APP["Container in Pod"] --> TOK["Projected SA token"]
  TOK --> API["Kubernetes API server"]
  API --> AUTHN{"Authentication: valid token?"}
  AUTHN -->|No| R401["HTTP 401 Unauthorized"]
  AUTHN -->|Yes| AUTHZ{"Authorization: RBAC/webhook permits?"}
  AUTHZ -->|No| R403["HTTP 403 Forbidden"]
  AUTHZ -->|Yes| REQUEST["Execute API request"]
```

- **Identity:** which SA does the Pod represent?
- **Authentication:** is this token valid, with the right issuer/audience/expiration/binding?
- **Authorization:** does the authenticated identity hold `verb` permission on `resource` in `namespace`?
- **Admission:** after authn/authz, API-authorized requests may still pass through admission policies before writing resources.

An HTTP `403` when the token is valid usually means the SA was recognized yet **lacks permission** for that action. HTTP `401` usually points to missing/invalid/expired tokens or authentication issues. Broken network/TLS paths cause timeouts/connection errors—**not** HTTP 401/403.

### 4.2. Identity Format in Audit Logs and RBAC

For example, a Pod running with `ServiceAccount/data-reader` in namespace `analytics` is seen by the API as:

```text
user:   system:serviceaccount:analytics:data-reader
groups: system:serviceaccounts
        system:serviceaccounts:analytics
        system:authenticated
```

API audit logs (when enabled and readable) use this identity to pinpoint who called `get configmaps` or `list pods`. Never log bearer tokens in incident reports; tokens are credentials, not strings for visual comparison.

### 4.3. Kubernetes RBAC Operates on Resources and Verbs

An RBAC permission rule typically includes:

- `apiGroups`: e.g., `""` for core resources `pods`, `configmaps`, `secrets`.
- `resources`: object types.
- `verbs`: `get`, `list`, `watch`, `create`, `update`, `patch`, `delete`…
- `resourceNames` to restrict access to specific named objects for supported verbs.
- Namespace scope when bound via RoleBinding, or cluster scope via ClusterRoleBinding.

Remember that `get` on one ConfigMap **does not** automatically grant `list` on all ConfigMaps. `resourceNames` restricts GET by name, while `list/watch` involves additional field-selector semantics; in the lab we grant only `get` to prevent confusion.

## 5. Provisioning Dedicated ServiceAccounts per Application

### 5.1. Why Separate When Requirements Differ?

| Workload | Needs Kubernetes API? | Identity Design |
| --- | --- | --- |
| Static frontend | No | Low-privilege SA; `automountServiceAccountToken: false` |
| Worker reading one ConfigMap | Yes, `get` by name only | `worker-config-reader` + scoped Role/RoleBinding |
| Controller watching Pods | Yes, `get/list/watch pods` in scope | Dedicated SA for controller, thoroughly reviewed permissions |
| Job processing CSV files in PVC | No | Low-privilege SA, automount disabled |
| Cluster-level operator | May need cluster-scope per function | Dedicated SA, ClusterRole reviewed per rule; never auto-grant `cluster-admin` |

A dedicated SA does not make an app secure if its RoleBinding is overly broad. What makes the difference is **clear identity + least privilege + minimal token exposure + auditing**.

### 5.2. Manifest for an SA and Named-ConfigMap `get` Permission

Exact example in namespace `identity-sa-lab`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: app-config-reader
  namespace: identity-sa-lab
automountServiceAccountToken: true
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-one-configmap
  namespace: identity-sa-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["public-feature-flags"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: app-config-reader-binding
  namespace: identity-sa-lab
subjects:
  - kind: ServiceAccount
    name: app-config-reader
    namespace: identity-sa-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: read-one-configmap
```

Analysis:

1. `app-config-reader` is the app's SA, **not** a human username.
2. The Role allows only `get` on **one ConfigMap** named `public-feature-flags`—no `list configmaps`, no `get secrets`.
3. The RoleBinding targets the exact SA via `subjects[]`, residing in the namespace containing the target resource.
4. No application permissions are granted to `default`.
5. `automountServiceAccountToken: true` on the SA is chosen here to illustrate an API client in the lab; in production, enable it only when the app truly needs API tokens.

If an application does not need to call the API, do not pre-grant Roles "just in case." Grant permissions strictly for confirmed, audited needs.

### 5.3. `Role`, `ClusterRole`, `RoleBinding`, `ClusterRoleBinding`

| Resource | Object Scope | When to Use |
| --- | --- | --- |
| `Role` | Namespace | Defines permissions on namespaced resources within scope |
| `RoleBinding` | Namespace | Grants a Role or ClusterRole **within the binding's namespace** |
| `ClusterRole` | Cluster | Defines rules usable cluster-wide or reusable across namespaces |
| `ClusterRoleBinding` | Cluster | Grants a ClusterRole across appropriate cluster scope, potentially impacting many namespaces |

A `ClusterRole` bound via a **RoleBinding** restricts namespaced permissions to the RoleBinding's namespace; **it does not turn the binding into a cluster-wide grant**. Conversely, a `ClusterRoleBinding` can be a major privilege change requiring careful review.

### 5.4. Referencing an SA in a Pod/Deployment

Direct Pod:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: config-client
  namespace: identity-sa-lab
spec:
  serviceAccountName: app-config-reader
  automountServiceAccountToken: true
  containers:
    - name: client
      image: python:3.12-alpine
      command: ["python", "-c", "print('client starting')"]
```

This snippet illustrates `serviceAccountName` and automounting; a standalone Pod lacks a controller to recreate it.

In a Deployment, place the SA in the **Pod template**:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: worker
  namespace: identity-sa-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: worker
  template:
    metadata:
      labels:
        app: worker
    spec:
      serviceAccountName: app-config-reader
      automountServiceAccountToken: true
      containers:
        - name: worker
          image: example.invalid/worker:version
```

`example.invalid/worker:version` is a fake image—**do not apply** this manifest. The takeaway is the field's placement at `spec.template.spec.serviceAccountName`; do not place it at `Deployment.spec.serviceAccountName`.

### 5.5. The SA Must Exist Before the Pod Uses It

If a Pod references `app-config-reader` when the namespace lacks that SA, Pod creation can be rejected by admission. Never fix that by removing `serviceAccountName` to "fall back to default" when the app requires dedicated permissions; create the SA/RoleBinding cleanly before rolling out the workload.

A Pod's SA name **cannot be edited directly on an already-created Pod** in normal rollouts. To migrate a Deployment from `default` to a dedicated SA, update the **Pod template** so the Deployment creates new Pods via rolling update, monitor the rollout, and roll back if needed.

## 6. ServiceAccount Tokens: Projected, Short-Lived, and Audience-Scoped

### 6.1. How Tokens Enter Modern Pods

Kubernetes typically uses a **projected ServiceAccount token volume** managed by kubelet, issuing tokens via the `TokenRequest` mechanism bound to the Pod's lifecycle. The token is mounted at the standard path:

```text
/var/run/secrets/kubernetes.io/serviceaccount/
├── token
├── ca.crt
└── namespace
```

In reality, the volume is typically named something like `kube-api-access-xxxxx` in the Pod spec, combining `serviceAccountToken` projection, the CA ConfigMap, and Downward API fields. Volume names are generated and **should not be hardcoded** in automation.

- `token` is a bearer credential; anyone holding a valid token can call the API with that SA's permissions.
- `ca.crt` helps clients verify the Kubernetes API's TLS certificate.
- `namespace` contains the Pod's namespace name.
- Kubelet automatically renews tokens as they near expiration/rotation thresholds.
- Tokens are typically time-bound and tied to the Pod; when the Pod is deleted, tokens bound to it become invalid per corresponding validation rules.

**Never treat modern tokens as permanent strings** to copy into ConfigMaps, environment variables, source code, or external tickets.

### 6.2. TokenRequest and Audience

TokenRequest can issue tokens with:

- `audiences[]`: who the intended recipient service is.
- `expirationSeconds`: requested lifetime, subject to API server limits/adjustments.
- `boundObjectRef`: binding to an object such as a Pod per API/controller rules.
- Identity matching the issuing SA.

Illustrative **projection example** for a relying party outside the Kubernetes API:

```yaml
# Pod.spec snippet; not a complete manifest
spec:
  serviceAccountName: app-config-reader
  automountServiceAccountToken: false
  volumes:
    - name: external-identity
      projected:
        sources:
          - serviceAccountToken:
              path: external-token
              audience: inventory.internal.example
              expirationSeconds: 3600
  containers:
    - name: app
      image: example.invalid/app:version
      volumeMounts:
        - name: external-identity
          mountPath: /var/run/identity
          readOnly: true
```

**Illustration only:** a token with audience `inventory.internal.example` is designed for that service and **is not automatically valid for calling the Kubernetes API**. The external service must verify issuer, audience, signature, and lifecycle/token binding per its integration. If using cloud workload identity, separate federation/IAM setup is also required.

### 6.3. Why Are Long-Lived Secret Tokens No Longer Default?

In modern Kubernetes (since changes around v1.24), creating a new ServiceAccount **no longer auto-creates a long-lived Secret token** as older versions did. Tokens backed by TokenRequest/projected volumes are recommended for most workloads.

You may still encounter:

- Legacy clusters/SAs retaining old Secret tokens.
- Secret tokens manually created for compatibility workflows.
- Systems not yet migrated off long-lived credentials.
- Controls/disabling mechanisms for legacy tokens varying by Kubernetes version.

Therefore, **`kubectl get sa ... -o yaml` showing `secrets: []` or listing no Secret token does not mean a Pod lacks a token**. Inspect the Pod spec/projected volumes per read permissions and actual configuration.

### 6.4. `kubectl create token` and Credential Exposure Risks

Common Kubernetes CLI syntax:

```bash
# SYNTAX ILLUSTRATION; DO NOT RUN IN THIS LAB.
kubectl -n identity-sa-lab create token app-config-reader --duration=10m
```

This command normally **prints a credential to stdout**. Never paste output into chat, terminal recordings, shared shell history, CI logs, or tickets; never run it without a genuine need and matching `create serviceaccounts/token` permission.

The upcoming lab **does not use this command**. Instead, the client inside the Pod reads its projected token **in memory**, calls the API over TLS, and prints only HTTP statuses—never tokens or ConfigMap contents.

### 6.5. Rotation and Long-Running Applications

An application that reads the token once at startup and caches it indefinitely in memory can hit `401` once the token expires or rotates. Use a Kubernetes client library with **in-cluster configuration** or logic that re-reads the projected token file for safe rotation.

Never disable expiration or switch to a long-lived Secret just to avoid fixing application code. Inspect client library versions, credential refresh mechanisms, and failure/retry behavior.

## 7. `automountServiceAccountToken`: Disabling Tokens When Unneeded

### 7.1. Two Places It Can Be Configured

On the ServiceAccount:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: no-api-client
  namespace: shop
automountServiceAccountToken: false
```

On the Pod:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: static-web
  namespace: shop
spec:
  serviceAccountName: no-api-client
  automountServiceAccountToken: false
  containers:
    - name: web
      image: nginx:stable-alpine
```

**Precedence rule:** if the Pod explicitly sets `automountServiceAccountToken`, **the Pod-level value takes precedence** over the ServiceAccount. If omitted on the Pod, the SA value is used; if omitted on both, standard behavior automounts the token.

### 7.2. Disabling Automount Does Not Remove the Pod's Identity

The Pod still has `serviceAccountName` and is still identified by admission/controllers under that SA. `automountServiceAccountToken: false` strictly prevents **automatically injecting the standard Kubernetes API token into containers**.

It **does not automatically**:

- Delete the SA or revoke granted Roles/RoleBindings.
- Block TCP network connections to the Kubernetes API server.
- Remove other credentials supplied separately by the application.
- Prevent an **explicitly declared token projection** with a custom audience.
- Disable every cloud workload identity mechanism across all platforms.

If an app does not need the Kubernetes API, both **grant no permissions** and **disable automount** to limit credential theft if a container is compromised.

### 7.3. When Should Tokens Be Enabled?

| Workload | Typical Decision | Notes |
| --- | --- | --- |
| Static frontend or HTTP-only API | `automountServiceAccountToken: false` | Does not need to call the Kubernetes API to serve requests |
| Kubernetes operator/controller | Enable token on dedicated SA | Least-privilege RBAC, audit, and rotation-aware client library |
| Batch job reading only PVCs/data files | Usually disabled | Rarely needs to list Pods or Secrets |
| Pod calling Kubernetes API for dynamic ConfigMaps | Enable on dedicated reader SA | `get/watch` strictly on needed resources |
| Pod using cloud IAM federation | Per platform docs; may use custom-audience projection | Not synonymous with enabling default API token automount |
| Pod debugging auth failures | Do not blindly enable tokens/broad Roles | Document cause; use authorized test namespace/SA |

Do not mechanically mandate "every Pod must have automount false": Pods genuinely calling the Kubernetes API require corresponding credentials. The objective is **the least credentials necessary**.

## 8. Least-Privilege RBAC: Grant Just Enough, Verify Properly

### 8.1. Role of `RoleBinding`

A RoleBinding links a subject to a Role or ClusterRole. For instance, in our lab, `app-config-reader` can only `get configmaps/public-feature-flags` in `identity-sa-lab`.

Expected outcomes in an RBAC cluster without broad grants:

| Identity | `get public-feature-flags` | `get private-config` | `list configmaps` |
| --- | --- | --- | --- |
| `identity-sa-lab/app-config-reader` | **200 / allowed** | **403 / denied** | **403 / denied** |
| `identity-sa-lab/default` | **403 / denied** | **403 / denied** | **403 / denied** |

This is the **clean-test expectation**, not an absolute promise on clusters with broad ClusterRoleBindings/webhooks. If `default` unexpectedly receives HTTP 200, investigate **existing granted permissions** rather than adding extra permissions to the exercise.

### 8.2. Never Grant `get secrets` Just to Read a ConfigMap

Secrets and ConfigMaps are distinct resources:

- `get configmaps` does not imply `get secrets`.
- `get secrets` can expose credentials/passwords/private keys.
- `list/watch secrets` can return sensitive data on a large scale.
- `create pods`, `exec pods`, or modifying workloads can create indirect privilege escalation paths without extra boundaries.
- `create rolebindings` or `escalate/bind` can grant higher privileges.

Never grant `cluster-admin` or a "view everything" ClusterRole just so an app can read one ConfigMap.

### 8.3. Translating Requirements Into RBAC

Suppose an application genuinely needs only one ConfigMap value at startup:

1. Ask whether the ConfigMap can simply be **mounted as a volume/env** without calling the Kubernetes API.
2. If dynamic `watch/get` is unnecessary, **do not provision an API token** merely to fetch data that can be mounted.
3. If runtime queries are required, create a dedicated SA and a Role with `get` on the exact resource name and namespace.
4. If `watch`/`list` is needed, understand RBAC `resourceNames` and field selector limits; never add verbs without review.
5. Verify behavior using a client running with the actual SA, not just by eyeballing YAML.

**Often the best solution requires no Kubernetes API permissions at all.** Mounting a ConfigMap volume in a Pod is handled by kubelet via the control plane, meaning containers do not need API tokens or `get ConfigMap` RBAC rights.

### 8.4. Do Not Rely on Inspecting Only One RoleBinding

When analyzing effective permissions, also inspect:

- Other RoleBindings in the namespace.
- ClusterRoleBindings applying to the SA or SA groups.
- Permissions granted via `system:authenticated`.
- Non-RBAC authorization systems if enabled on the cluster.
- Admission policies that may block requests even when RBAC allows them.

With limited read permissions, the platform/security team can supply an effective-permissions report. **Never assume** the lab's Role/RoleBinding tells the entire story.

## 9. ImagePullSecrets and Cloud API Identities: Common Confusions

### 9.1. ImagePullSecrets Are Not Application RBAC

A ServiceAccount can carry `imagePullSecrets`, e.g.:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: image-reader
  namespace: shop
imagePullSecrets:
  - name: registry-credentials
automountServiceAccountToken: false
```

Here, the credential is used by **kubelet to pull images from a registry** as configured. It does not grant Kubernetes API `get secrets` to processes inside containers, and `automountServiceAccountToken: false` does not disable image pulling.

However, registry credentials remain sensitive data; control who can create Pods using the SA, Secret management rights, and registry access. Never place real credentials in lesson manifests.

### 9.2. A Kubernetes SA Does Not Automatically Become a Cloud IAM Role

If a workload needs to call cloud object storage, managed databases, or message queues:

- Platform-supported workload identity federation/OIDC may be used.
- Trust must be configured between the cluster's token issuer and cloud IAM.
- Minimal cloud roles/policies must be attached to the workload identity.
- A projected token with a specific audience may be required.
- Client SDK/credential rotation and network permissions must be verified.

**Creating a Kubernetes ServiceAccount does not automatically grant access to S3/GCS/Blob storage.** That is a separate identity integration layer and cannot be inferred from an RBAC `RoleBinding`.

### 9.3. Token Audience Must Match the Recipient

A token whose audience targets an external system should not be accepted indiscriminately by the Kubernetes API if the API is not in that audience. Conversely, external services should not accept default Kubernetes API tokens without checking their own audience.

This prevents a token issued for target A from being replayed at target B. Read platform documentation on issuer, audience, JWT verification, JWKS/discovery, and token lifetime before integrating.

## 10. Lab A — Observing the `default` ServiceAccount (Read-Only)

Lab A makes no cluster changes. You need read access for Pods/ServiceAccounts in a dev/lab namespace and a real context. Commands assume context `kind-lab-k8s`: **replace with your actual approved context**.

### 10.1. Confirm Context and Permissions

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s auth can-i get serviceaccounts \
  -n APP_NAMESPACE
kubectl --context=kind-lab-k8s auth can-i get pods \
  -n APP_NAMESPACE
```

Substitute `APP_NAMESPACE`. `kubectl auth can-i` **without `--as`** here evaluates the **person running kubectl**, not the ServiceAccount inside a Pod.

### 10.2. Read `default` and an Existing Pod

```bash
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get serviceaccount default -o yaml
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get pod POD_NAME -o yaml
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get pod POD_NAME \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}{.spec.automountServiceAccountToken}{"\n"}'
```

Substitute a Pod name only if authorized to read it. If `automountServiceAccountToken` does not appear in the Pod spec, the field is **unset directly**; check SA/admission defaults rather than interpreting empty as `false`.

### 10.3. Identify the Projected Volume Without Viewing the Token

In `kubectl get pod -o yaml`, you may see:

```yaml
# Post-admission Pod excerpt; volume name is illustrative
spec:
  serviceAccountName: default
  volumes:
    - name: kube-api-access-abcd1
      projected:
        sources:
          - serviceAccountToken:
              expirationSeconds: 3607
              path: token
          - configMap:
              name: kube-root-ca.crt
          - downwardAPI:
              items:
                - path: namespace
                  fieldRef:
                    fieldPath: metadata.namespace
```

Field order/details depend on cluster version. **Never run `cat /var/run/secrets/kubernetes.io/serviceaccount/token`** and never paste credentials into reports.

If no projected token exists, inspect `automountServiceAccountToken`, admission policies, and how the Pod was created before assuming an error. For workloads not needing the API, having no token may be the **desired** state.

### 10.4. Record Lab A Observations

```text
Context / namespace:
Pod / owner / serviceAccountName:
Does the default ServiceAccount exist:
Does the Pod have an explicit automountServiceAccountToken:
Does the SA have an explicit automountServiceAccountToken:
Is there a projected token volume (metadata only):
Does the app genuinely need the Kubernetes API:
Have RoleBindings for the SA/groups been verified by platform:
Conclusions on identity, credential exposure, and permissions:
```

Do not treat a single Pod as representative of every workload in the namespace; another Deployment may specify its own dedicated SA.

## 11. Lab B — Provisioning a Dedicated Identity and Verifying Permissions with HTTP 200/403

This is the main lab. Create a dedicated namespace, two ConfigMaps **containing no sensitive data**, one dedicated ServiceAccount, scoped Role/RoleBinding, and two API client Pods. Each Pod runs standard Python to send HTTPS requests to the API server **from inside the Pod**, printing only status codes—**never printing tokens or ConfigMap contents**.

### 11.1. Preflight Conditions

- A dev/lab cluster using RBAC or an equivalently verifiable authorization mechanism.
- Permissions to create Namespace, ConfigMap, ServiceAccount, Role, RoleBinding, and Pod in the lab namespace.
- Pods have HTTPS connectivity to `kubernetes.default.svc` per cluster network policies.
- Image `python:3.12-alpine` can be pulled; the lab uses no privileged Pods.
- Namespace `identity-sa-lab` is fresh and holds no other users' workloads/RoleBindings.
- No overly broad ClusterRoleBindings/webhooks grant access to `default` or all ServiceAccounts; if present, negative controls must be re-evaluated and investigated.

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s auth can-i create namespaces
kubectl --context=kind-lab-k8s create namespace identity-sa-lab
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  auth can-i create serviceaccounts
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  auth can-i create roles.rbac.authorization.k8s.io
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  auth can-i create rolebindings.rbac.authorization.k8s.io
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  auth can-i create pods
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  get serviceaccount default
```

If the namespace already exists, **stop** and verify ownership before using it; never `apply` over resources in someone else's namespace.

### 11.2. Manifest for Two ConfigMaps and SA/RBAC

Save as `identity-sa-access.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: public-feature-flags
  namespace: identity-sa-lab
data:
  version: "v1"
  rolloutEnabled: "false"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: private-config
  namespace: identity-sa-lab
data:
  example: "not-sensitive-lab-data"
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: app-config-reader
  namespace: identity-sa-lab
automountServiceAccountToken: true
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-one-configmap
  namespace: identity-sa-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["public-feature-flags"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: app-config-reader-binding
  namespace: identity-sa-lab
subjects:
  - kind: ServiceAccount
    name: app-config-reader
    namespace: identity-sa-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: read-one-configmap
```

These are **resources permitted in the lab namespace** if preflight passes; there are no ClusterRoleBindings, no edits to `default`, and no Secrets or Pods permissions.

Apply:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f identity-sa-access.yaml
kubectl --context=kind-lab-k8s apply \
  -f identity-sa-access.yaml
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  get serviceaccounts,roles,rolebindings,configmaps
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  describe role read-one-configmap
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  describe rolebinding app-config-reader-binding
```

**Note:** `get configmaps` only verifies object existence under the kubectl caller's permissions, not which SA is permitted. You must run Pods using real SA tokens to verify.

### 11.3. API Check Script **Without Printing Tokens**

Save as `identity-sa-script.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: api-access-check-script
  namespace: identity-sa-lab
data:
  check.py: |
    import os
    import ssl
    import sys
    from pathlib import Path
    from urllib.error import HTTPError
    from urllib.request import Request, HTTPSHandler, ProxyHandler, build_opener

    root = Path("/var/run/secrets/kubernetes.io/serviceaccount")
    token = (root / "token").read_text(encoding="utf-8").strip()
    context = ssl.create_default_context(cafile=str(root / "ca.crt"))
    opener = build_opener(ProxyHandler({}), HTTPSHandler(context=context))
    namespace = "identity-sa-lab"
    expected_public = int(os.environ["EXPECT_PUBLIC"])
    cases = [
        ("public-feature-flags", expected_public),
        ("private-config", 403),
    ]
    passed = True

    for name, expected in cases:
        url = (
            "https://kubernetes.default.svc/api/v1/namespaces/"
            + namespace + "/configmaps/" + name
        )
        request = Request(
            url, headers={"Authorization": "Bearer " + token}
        )
        try:
            with opener.open(request, timeout=10) as response:
                status = response.status
        except HTTPError as error:
            status = error.code
        except Exception as error:
            print("Transport/client error:", type(error).__name__)
            sys.exit(2)

        print(name + ": HTTP " + str(status)
              + " (expected " + str(expected) + ")")
        if status != expected:
            passed = False

    print("RBAC_API_TEST=" + ("PASS" if passed else "FAIL"))
    sys.exit(0 if passed else 1)
```

The script reads the token **inside the Pod** and uses it immediately in HTTPS requests. It never prints the token, ConfigMap contents, or HTTP Authorization headers, nor does it write credentials to temp files. `ProxyHandler({})` prevents unintended environment proxy routing for internal requests.

**Important:** code inside the container still holds the token in memory and sends it to a valid Kubernetes API. That is standard credential usage, not an absolute container security guarantee; therefore, run only on a lab cluster with a least-privilege SA.

### 11.4. Two Pods Using Two ServiceAccounts

Save `identity-sa-client-pods.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: dedicated-sa-check
  namespace: identity-sa-lab
  labels:
    lesson: sa-identity
    identity: dedicated
spec:
  serviceAccountName: app-config-reader
  automountServiceAccountToken: true
  restartPolicy: Never
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api-client
      image: python:3.12-alpine
      command: ["python", "/opt/check/check.py"]
      env:
        - name: EXPECT_PUBLIC
          value: "200"
      resources:
        requests:
          cpu: "20m"
          memory: "32Mi"
        limits:
          cpu: "100m"
          memory: "128Mi"
      securityContext:
        allowPrivilegeEscalation: false
        runAsNonRoot: true
        runAsUser: 10001
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: script
          mountPath: /opt/check
          readOnly: true
  volumes:
    - name: script
      configMap:
        name: api-access-check-script
---
apiVersion: v1
kind: Pod
metadata:
  name: default-sa-check
  namespace: identity-sa-lab
  labels:
    lesson: sa-identity
    identity: default
spec:
  # serviceAccountName omitted:
  # ServiceAccount admission assigns the namespace's "default" SA.
  automountServiceAccountToken: true
  restartPolicy: Never
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api-client
      image: python:3.12-alpine
      command: ["python", "/opt/check/check.py"]
      env:
        - name: EXPECT_PUBLIC
          value: "403"
      resources:
        requests:
          cpu: "20m"
          memory: "32Mi"
        limits:
          cpu: "100m"
          memory: "128Mi"
      securityContext:
        allowPrivilegeEscalation: false
        runAsNonRoot: true
        runAsUser: 10001
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: script
          mountPath: /opt/check
          readOnly: true
  volumes:
    - name: script
      configMap:
        name: api-access-check-script
```

**Key control comparison:** both Pods run the **same script and image**, differing only in actual ServiceAccount and expected value. Both use valid projected tokens, so HTTP 200/403 isolates API authorization by identity rather than failing due to unmounted tokens.

`automountServiceAccountToken: true` is set explicitly on both test Pods to ensure the script gets a token even if the namespace SA is configured differently. This is **intentional token enabling for the lab**; do not copy it blindly into every production application.

### 11.5. Apply Manifests and Collect Results

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f identity-sa-script.yaml
kubectl --context=kind-lab-k8s apply \
  -f identity-sa-script.yaml

kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f identity-sa-client-pods.yaml
kubectl --context=kind-lab-k8s apply \
  -f identity-sa-client-pods.yaml

kubectl --context=kind-lab-k8s -n identity-sa-lab \
  get pods -o wide
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  get pod dedicated-sa-check \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}'
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  get pod default-sa-check \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}'
```

Wait for both Pods to reach phase `Succeeded` or `Failed`, then read logs; they are `restartPolicy: Never` Pods, not Deployments:

```bash
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  get pod dedicated-sa-check default-sa-check
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  logs pod/dedicated-sa-check -c api-client
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  logs pod/default-sa-check -c api-client
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  get pod dedicated-sa-check \
  -o jsonpath='{.status.containerStatuses[0].state.terminated.exitCode}{"\n"}'
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  get pod default-sa-check \
  -o jsonpath='{.status.containerStatuses[0].state.terminated.exitCode}{"\n"}'
```

If a Pod is Pending/ContainerCreating, there is no exit code yet; check `describe pod` and Pod Events. Never turn `NotFound` or `ImagePullBackOff` into an RBAC conclusion.

### 11.6. Expected Results

Pod using **dedicated SA**:

```text
public-feature-flags: HTTP 200 (expected 200)
private-config: HTTP 403 (expected 403)
RBAC_API_TEST=PASS
```

Pod using **`default` SA**:

```text
public-feature-flags: HTTP 403 (expected 403)
private-config: HTTP 403 (expected 403)
RBAC_API_TEST=PASS
```

| API Action | Dedicated SA | Default SA | Evidence |
| --- | --- | --- | --- |
| GET ConfigMap `public-feature-flags` | 200 | 403 | Role bound strictly to dedicated SA |
| GET ConfigMap `private-config` | 403 | 403 | No allow rule in the lab |
| Pod phase | Succeeded if checks pass | Succeeded if checks pass | Script exits 0 |
| Token output | Not printed | Not printed | Logs contain only status |

**Do not assume every cluster defaults to this exact output.** If the default SA gets 200, inspect ClusterRoleBindings/group permissions or other authorizers. If both receive 401, check token mounting/authentication/audience; if requests time out or fail TLS, inspect API Service/DNS/CA/network policies.

### 11.7. Why Didn't Either Pod Need `kubectl create token`?

ServiceAccount admission/kubelet supplies a projected token to each Pod per configuration. The script uses the token **inside the Pod** to call the API without issuing tokens onto the learner's machine. This matches real application behavior more closely and avoids copying bearer tokens into external environments.

## 12. Lab C — Disabling Automount While Keeping ServiceAccount Identity

This lab demonstrates that **not auto-mounting a token** differs from **having no ServiceAccount identity**. It can be run after Lab B in the same namespace.

### 12.1. Pod That Does Not Need the Kubernetes API

Save `identity-sa-no-token.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: app-no-api-token
  namespace: identity-sa-lab
  labels:
    lesson: sa-identity
    identity: no-token
spec:
  serviceAccountName: app-config-reader
  automountServiceAccountToken: false
  restartPolicy: Always
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: sleeper
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 36000"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
      securityContext:
        allowPrivilegeEscalation: false
        runAsNonRoot: true
        runAsUser: 10001
        capabilities:
          drop: ["ALL"]
```

The Pod still uses `app-config-reader`. Because `automountServiceAccountToken: false` is set, Kubernetes does not automatically mount the default API token at the standard path.

### 12.2. Apply and Verify the **Absence** of the Token

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f identity-sa-no-token.yaml
kubectl --context=kind-lab-k8s apply \
  -f identity-sa-no-token.yaml

kubectl --context=kind-lab-k8s -n identity-sa-lab \
  wait --for=condition=Ready pod/app-no-api-token \
  --timeout=180s

kubectl --context=kind-lab-k8s -n identity-sa-lab \
  get pod app-no-api-token \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}{.spec.automountServiceAccountToken}{"\n"}'

kubectl --context=kind-lab-k8s -n identity-sa-lab \
  exec pod/app-no-api-token -c sleeper -- \
  sh -c 'if test -e /var/run/secrets/kubernetes.io/serviceaccount/token; then echo "UNEXPECTED: API token path exists"; exit 1; else echo "EXPECTED: API token not automounted"; fi'
```

Expected:

```text
app-config-reader
false
EXPECTED: API token not automounted
```

**Limitation:** this proves the **default auto-mounted** token path does not exist in the lab Pod. It does not prove the Pod cannot hold another credential or make TCP connections to the API server. `app-config-reader`'s `RoleBinding` still exists; truly revoking permissions requires modifying/deleting grants properly.

### 12.3. Comparing Three States

| Pod | `serviceAccountName` | API Token Automount | RBAC Permissions Bound to SA |
| --- | --- | --- | --- |
| `dedicated-sa-check` | `app-config-reader` | Enabled on Pod | Permitted to get one ConfigMap |
| `default-sa-check` | `default` | Enabled on Pod | Granted no lab permissions |
| `app-no-api-token` | `app-config-reader` | **Disabled** on Pod | Still has `app-config-reader`'s RBAC, yet no auto-mounted API token |

Disabling automount reduces credential exposure surface; dedicated SAs help isolate and audit identity; RBAC limits actions. **These three controls complement each other rather than replacing one another.**

## 13. `kubectl auth can-i` and Its Limits When Verifying SA Permissions

### 13.1. Commands Without `--as` Check the Person Running `kubectl`

```bash
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  auth can-i get configmaps
```

This checks the **kubeconfig principal**, not `app-config-reader` or `default`. If the operator is an admin, `yes` does not prove the application has permissions too.

### 13.2. Impersonation When Authorized

Someone with matching Kubernetes **impersonate** permission can check:

```bash
# Use only when authorized for impersonation rights;
# if Forbidden, do not escalate your own privileges.
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  auth can-i get configmap/public-feature-flags \
  --as=system:serviceaccount:identity-sa-lab:app-config-reader

kubectl --context=kind-lab-k8s -n identity-sa-lab \
  auth can-i get configmap/public-feature-flags \
  --as=system:serviceaccount:identity-sa-lab:default
```

This queries authorization using **user impersonation**, which may be denied if the caller lacks impersonate permission or required rights. Never grant `cluster-admin` or broad `impersonate` permissions just to pass a lab.

### 13.3. Why Does a Pod HTTP Test Have Different Value?

- `auth can-i --as` checks authorization decisions for a simulated identity within impersonate rights, **without** proving the Pod holds an unexpired token.
- An HTTP test **from a real Pod** via a projected token also tests token issuance, TLS to the API, authentication, and authorization.
- A passing HTTP test **does not** prove another production workload shares the lab's network policies, runtime, or API server endpoint.
- Token mounting/rotation and RBAC are independent components requiring separate inspection.

Combine static review, `auth can-i` when permitted, and actual behavior from safe test Pods.

## 14. Troubleshooting Authentication and Authorization Failures

### 14.1. Symptom Matrix

| Symptom | Where to Check | Safe Remediation |
| --- | --- | --- |
| Pod reports SA does not exist | `spec.serviceAccountName`, namespace, SA lifecycle | Create SA in the right namespace before the Pod; never fall back to default arbitrarily |
| Pod unexpectedly runs with `default` | Pod/Deployment template missing `serviceAccountName` | Update template, roll out cleanly |
| Pod missing token file | `automountServiceAccountToken` on Pod/SA, admission, volume projection | Enable only if the API client genuinely needs it |
| API returns HTTP 401 | Missing/expired token, wrong audience/issuer/binding, app caching old token | Check token projection config, rotation, authn logs; never print token |
| API returns HTTP 403 | Role/RoleBinding/ClusterRoleBinding missing rights, admission/other authorizer | Identify verb/resource/namespace; grant least privilege |
| API timeout | DNS Service `kubernetes.default.svc`, NetworkPolicy, CNI, API endpoint | Separate network from auth; never open all egress blindly |
| TLS certificate verify failed | CA/projected bundle mismatch, proxy interception | Fix CA/API endpoint; never use `-k` or `insecureSkipVerify` |
| `kubectl auth can-i` returns yes, yet Pod gets 403 | Command checked human principal, different SA/group | Use authorized impersonation or Pod test |
| `default` reads unintended ConfigMap | RoleBinding/ClusterRoleBinding for `default` or broad groups | Audit effective permissions, narrow grants via change process |
| New Pod lacks permissions despite existing RoleBinding | Wrong subject namespace/name, wrong roleRef, binding in wrong namespace | Check metadata, subject, and scope |
| Pod has token, yet external service rejects it | Wrong audience/issuer/federation mapping | Check relying party and trust config |
| Secret token no longer auto-created | Modern cluster uses TokenRequest/projected tokens | Never create long-lived Secret tokens just to revert behavior |
| HTTP 200 to ConfigMap, yet app still fails | App parsing/config logic, other credentials, API rate limits | Check app logs and downstream dependencies |
| Disabled automount, yet app needs Kubernetes API | Deployment config removed needed credential | Restore dedicated SA/token under least privilege and roll out safely |
| Token leaked via logs/CI | Debug accidentally printed credential | Revoke/rotate per incident process, scrub/redact logs per policy |

### 14.2. Ten-Step Runbook

1. **Right context/namespace?** Record Pod name, owner, UID, and error timestamp.
2. **Which SA does the Pod use?** Read `spec.serviceAccountName`, Deployment Pod template, and SA existence.
3. **How is automount set?** Check both Pod and ServiceAccount; Pod wins when explicit.
4. **Is the token present as designed?** Check projected volume metadata or test **existence only**, never reading token content.
5. **Do network/TLS work?** DNS `kubernetes.default.svc`, Service/network policy, and CA.
6. **Distinguish HTTP 401 and 403.** 401 is typically authn; 403 is typically authz/admission.
7. **Find the exact missing permission:** API group, resource, subresource, verb, namespace, name.
8. **Inspect effective grants:** Roles, RoleBindings, ClusterRoleBindings, and group permissions; authorization webhooks may exist.
9. **Fix the source of truth and roll out:** SA/Role/RoleBinding/Pod template via proper owner; never patch temporary admin rights in production.
10. **Verify after fixing:** in-Pod behavior, Kubernetes audit/Events, app readiness, and roll back if permissions exceed expectations.

### 14.3. Safe Read Commands

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  get serviceaccounts -o wide
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  get roles,rolebindings
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  get pods -o wide
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  describe pod dedicated-sa-check
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  get events --sort-by=.metadata.creationTimestamp
```

If authorized to read cluster bindings, platform/security teams can inspect permissions assigned to `system:serviceaccounts`. Worker/app owners should never run `kubectl get secrets -o yaml` or print tokens just to diagnose.

### 14.4. Logging Incidents Without Exposing Credentials

```text
Context / namespace / Pod UID:
Deployment/Pod template version:
ServiceAccount name:
Automount value on Pod / SA:
Projected token metadata present?:
API endpoint / target verb-resource-name:
HTTP status or network/TLS error:
Related Role / RoleBinding / ClusterRoleBinding:
Authorization group/namespace scope:
Other conditions (admission, NetworkPolicy, token audience):
Fix applied via source of truth:
Post-fix verification results:
```

**Never record bearer tokens, raw Authorization headers, secret data, or credential-bearing kubeconfigs** in tickets/reports.

## 15. Protecting ServiceAccounts in Production

### 15.1. Applying Least Privilege

- Create dedicated SAs for apps with distinct API needs.
- Never bind application permissions onto the `default` SA just for convenience.
- If an app needs one ConfigMap, grant `get` by exact name; never grant `list secrets`.
- Prefer namespaced `RoleBindings`; use ClusterRoleBindings only when cluster scope is genuinely needed.
- Review group grants; a ClusterRoleBinding for `system:serviceaccounts` has massive blast radius.
- Set `automountServiceAccountToken: false` on containers/Pods not needing API tokens.
- Restrict who can create Pods or exec into Pods using privileged SAs; those rights can become paths to use the SA's token.
- Use admission/policies to govern SA names and require token mounts only when warranted.
- Audit RoleBinding changes and API-calling identities; watch for anomalous permissions.

### 15.2. Defense Layers When a Pod Is Compromised

If an attacker compromises a container mounting a token, they can use it to call the API within the credential's and RBAC's limits. Defenses should include:

```mermaid
flowchart LR
  ATT["Container compromise"] --> TOKEN{"API token auto-mounted?"}
  TOKEN -->|No| S1["Eliminates one credential exposure path"]
  TOKEN -->|Yes| SA["Dedicated ServiceAccount identity"]
  SA --> RBAC["Least-privilege RBAC"]
  RBAC --> API["API audit + admission + network policy"]
  API --> DET["Detection / credential rotation / incident response"]
```

No single control replaces all others. `automount false` reduces default credential exposure; RBAC limits damage if a token leaks; Pod Security, NetworkPolicy, admission, monitoring, and secret hygiene lower overall risk.

### 15.3. Token Audience/Expiration and Credential Hygiene

- Never create/record long-lived tokens without an approved compatibility requirement.
- Never copy tokens from one Pod to another; bound tokens have specific lifecycles/bindings.
- Never store tokens in ConfigMaps, image layers, Dockerfiles, or CI artifacts.
- Use rotation-aware client libraries; never hold old tokens indefinitely.
- For external integrations, use dedicated audiences and secure federation rather than letting cloud SDKs guess credentials.
- When a token leak is detected, follow incident policy: reduce privileges, revoke credentials/bound Pods if needed, inspect audit logs and impact; **never** delete a log file and assume the risk is gone.

### 15.4. API Tokens May Be Unneeded Even When ConfigMaps Are Needed

If a frontend only needs feature flags at startup, mount the ConfigMap:

```yaml
# Pod.spec excerpt for an app not calling the Kubernetes API
spec:
  serviceAccountName: static-app
  automountServiceAccountToken: false
  containers:
    - name: app
      image: example.invalid/app:version
      volumeMounts:
        - name: flags
          mountPath: /etc/app/flags
          readOnly: true
  volumes:
    - name: flags
      configMap:
        name: public-feature-flags
```

This is an **excerpt**, not a complete Pod. The app reads mounted files rather than issuing `GET configmaps` over the API. Check how ConfigMap volume updates propagate and how the app reloads if needed; environment variables populated from ConfigMaps generally do not auto-update inside running processes when the ConfigMap changes.

## 16. Safely Migrating a Deployment from `default` to a Dedicated SA

### 16.1. Change Workflow

Plan for a production workload:

1. Inventory workloads currently using `default` and the API operations they genuinely require.
2. Analyze audit logs/metrics to observe actual Kubernetes API calls; never grant permissions by guesswork.
3. Create the dedicated SA and minimal Role/RoleBinding **before** updating the Pod template.
4. If the workload does not need the API, evaluate `automountServiceAccountToken: false` starting in staging.
5. Dry-run manifests and verify namespace/subject/roleRef.
6. Test in staging with a real API client, including negative tests for out-of-scope access.
7. Update `Deployment.spec.template.spec.serviceAccountName` and automount in GitOps/Helm.
8. Perform a controlled rollout and monitor Pod creation, readiness, API 401/403s, and app SLOs.
9. Roll back the Pod template if the app loses needed permissions; never immediately grant cluster-admin.
10. After migration, review old `default` bindings and revoke them **only when** no valid workload depends on them.

### 16.2. Avoid Two Controllers Fighting Over Replicas/Pod Templates

The Deployment controller creates Pods from its template; patching `serviceAccountName` directly on existing Pods is not a safe migration path. Update the template to roll out, avoiding live Pod edits and manual changes that GitOps will overwrite.

For StatefulSets/Jobs/CronJobs, the SA field similarly sits in their respective Pod templates; however, rollout/replacement behaviors differ from Deployments. Remember that running Jobs may finish using the old SA until their Pods terminate.

### 16.3. Rollback vs. Temporary Privilege Expansion

If rolling out with a new SA triggers `403`:

- Read the exact denied verb/resource/namespace.
- Confirm whether the app changed its API calls or the Role missed a rule.
- Consider adding a reviewed **minimal** allow rule, or rolling back the template.
- Never alter `default`'s `RoleBinding` to "fix all Pods."
- Never strip all token mounts/active SAs in production to test fixes.

If missing permissions cause an outage, rollbacks must restore service without expanding the security surface beyond requirements.

## 17. Controlled Cleanup of the Lab Namespace

Clean up only if namespace `identity-sa-lab` **was created strictly for this lesson** and holds no one else's data/workloads.

Check first:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n identity-sa-lab \
  get pods,serviceaccounts,roles,rolebindings,configmaps
kubectl --context=kind-lab-k8s get namespace identity-sa-lab
```

If confirmed owner and permitted to clean up all namespaced resources:

```bash
kubectl --context=kind-lab-k8s delete namespace identity-sa-lab
```

**Warning:** deleting a namespace deletes **every namespaced resource inside it**, not just those from this lesson. If the namespace is shared, **do not delete it**; remove strictly the ConfigMaps, Pods, Role, RoleBinding, and SA whose ownership you verified.

**Do not delete** `ServiceAccount/default` or modify cluster-level ClusterRoleBindings/ServiceAccount controllers during cleanup. Cluster-wide resources were not created by this lab.

## 18. Exercises and Scenarios

### Exercise 1 — Default Does Not Mean Anonymous

A Pod omits `serviceAccountName` yet runs normally. Which identity does it use? Why shouldn't you conclude the Pod lacks API credentials? Which two fields must be checked to inspect automounting?

### Exercise 2 — `default` Permissions Expanded

Three Deployments share `default`. A developer binds `get/list secrets` to `default` to fix a worker. Analyze the impact on the frontend and an unrelated job. Propose a replacement SA/RoleBinding design.

### Exercise 3 — HTTP 401 and 403

A Pod has an auto-mounted token yet gets `401` calling the API. Another Pod uses a dedicated SA and gets `403` on GET ConfigMap. How do the failure layers and diagnostic steps differ? Why shouldn't both be fixed by granting `cluster-admin`?

### Exercise 4 — Pod Overrides SA Automount

`ServiceAccount/reader` sets `automountServiceAccountToken: false`, yet a Pod selects that SA and sets `automountServiceAccountToken: true`. Can the Pod receive an auto-mounted token? Which field takes precedence?

### Exercise 5 — RBAC by Resource Name

A Role grants only `get configmaps/public-feature-flags`. The app calls `get configmaps/private-config` and `list configmaps`. Predict the outcomes under standard RBAC. If the app needed `watch` instead of `get`, what limits of `resourceNames` must be considered?

### Exercise 6 — Disabling Token While Retaining Permissions

A Pod has `serviceAccountName: app-config-reader` and `automountServiceAccountToken: false`. Which SA does it still use? Is the SA's RBAC deleted? If the container holds another credential, what does `automount false` guarantee and not guarantee?

### Exercise 7 — Cloud Identity Does Not Appear Automatically

A Pod has SA `payments-worker` and a RoleBinding to read a ConfigMap. Can it automatically call cloud object storage? Describe the federation, audience, cloud IAM policy, and SDK credential handling also required.

### Exercise 8 — Legacy Secret Tokens and TokenRequest

A legacy app demands `ServiceAccount.secrets[0].name` to read a long-lived bearer token. On a modern cluster, this field is empty. Does that mean Pods cannot use the Kubernetes API? Propose migrating to projected tokens and token rotation.

### Exercise 9 — Impersonation Testing

`kubectl auth can-i get configmaps` returns `yes` with an admin kubeconfig, yet a Pod running SA `worker` receives 403. Why do these results not contradict? When is `--as=system:serviceaccount:...` useful, and what permission does it require?

### Exercise 10 — Overly Broad Group Permissions

A ClusterRoleBinding targets `system:serviceaccounts` and grants `list secrets`. Why is every SA, including new SAs in test namespaces, affected? Propose an investigation and narrowing plan that avoids breaking valid controllers.

### Exercise 11 — Not Printing Tokens in the Lab

Explain why the lab script uses `ssl.create_default_context`, reads the token in memory, does not log Authorization headers, uses two control ConfigMaps, and compares HTTP 200/403. If the Pod returns a timeout, what should be checked before evaluating RBAC?

### Exercise 12 — ConfigMap Volume Instead of API Calls

A frontend only needs to read a configuration file. Compare (A) mounting the ConfigMap without a token vs. (B) granting the SA `get configmaps` and calling the Kubernetes API. Contrast pros/cons, config update lifecycle, and credential exposure surface.

### Exercise 13 — Rolling Out to a New SA

A production Deployment currently uses `default` with broad permissions. Plan a migration: inventory API calls, create a dedicated SA and Role, update the Pod template, test in staging, roll out, monitor 401/403s, roll back if needed, and revoke old permissions. Why not patch `serviceAccountName` directly on running Pods?

### Exercise 14 — Least-Privilege Design for Three Workloads

Given three apps: (1) an nginx frontend not calling the Kubernetes API, (2) a controller that only `watch`es Pods in a namespace, and (3) a worker needing to `get` one ConfigMap. Propose SA, automount, Role/RoleBinding, positive/negative tests, and audit alerts for each.

## 19. Key Takeaways and References

- **A ServiceAccount is a namespaced workload identity**. Pods omitting `serviceAccountName` normally use the namespace's `default`.
- **Identity does not equal permissions.** Authentication verifies the SA/token; authorization/RBAC determines which verbs/resources/namespaces are allowed.
- **`default` does not have admin rights by default**, yet any RoleBinding/ClusterRoleBinding granted to it or SA groups can expand permissions across many sharing Pods.
- **Provision dedicated ServiceAccounts per permission need**, rather than granting broad app permissions to the default SA for convenience.
- **Namespaced Roles/RoleBindings are ideal for minimal namespaced rights**. `ClusterRoleBinding` carries broader impact and should be used only when genuinely required.
- **Modern tokens are typically projected, time-bound, and tied to Pod lifecycles**; an SA having no auto-generated Secret token does not mean Pods lack API credentials.
- **`automountServiceAccountToken: false` reduces credential exposure**, but does not delete the SA, RBAC, or all other credential paths. Pod settings override SA settings when explicit.
- **ImagePullSecrets and cloud workload identities are separate mechanisms**; creating an SA does not automatically grant registry, Kubernetes Secrets, or cloud API access.
- **Never print bearer tokens** for debugging. Inspect SA/Pod state, projected volume metadata, API status, RBAC, and Events; verify via in-Pod clients when authorized.
- **Always pair expected 200 and expected 403** when designing authorization labs; if Pods hit network/TLS errors, the result does not prove RBAC.
- **Safe operations:** verify context, update Pod templates via rollouts, never grant cluster-admin casually, maintain audits/rollbacks, and clean up strictly owned lab namespaces.

### References

- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/)
- [Kubernetes — Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/)
- [Kubernetes — ServiceAccount Token Projection](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/#serviceaccount-token-volume-projection)
- [Kubernetes — ServiceAccount Token Security Improvements](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/)
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Kubernetes — Authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/)
- [Kubernetes — Authorization](https://kubernetes.io/docs/reference/access-authn-authz/authorization/)
- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/)
- [Kubernetes — Good Practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/)
- [Kubernetes — Use an ImagePullSecret](https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/)
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/)
