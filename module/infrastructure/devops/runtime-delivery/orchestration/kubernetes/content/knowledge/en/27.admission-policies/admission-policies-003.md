# Admission Webhooks, TLS Configuration, and Target Scope

> **Chapter:** Admission and Policies  
> **Module Scope:** Kubernetes orchestrates workloads toward desired state, from Pods/Deployments/Services to networking, storage, scheduling, RBAC, and autoscaling. An admission webhook is a control point at the API server that can *transform* or *validate* an object before Kubernetes accepts the corresponding create, update, delete, or connect operation. This lesson focuses on the **admission webhook call path**, **TLS trust between the API server and webhook server**, and **how to accurately select the objects/requests a webhook applies to**, along with operational design that prevents policy from becoming a cluster-wide outage point.

## Learning Objectives

After this lesson, you will be able to:

1. Place **admission** accurately in the API flow: after authentication and authorization, before the object is persisted/executed in the relevant step.
2. Distinguish `MutatingWebhookConfiguration` and `ValidatingWebhookConfiguration`, understanding mutation, validation, reinvocation, and general processing order.
3. Read `AdmissionReview` request/response, `uid`, `operation`, `kind`, `resource`, `subResource`, `object`, `oldObject`, `dryRun`, and `userInfo`.
4. Understand when a webhook is called by the API server and when it is **not**; admission is not a request proxy for every `GET`, `LIST`, and `WATCH`.
5. Configure `clientConfig.service` with `namespace`, `name`, `path`, and `port`; distinguish Service port, `targetPort`, Pod listener, and the network path from the control plane.
6. Explain TLS certificates, private keys, CAs, `caBundle`, DNS SANs, hostname validation, expiration, and certificate rotation.
7. Analyze `rules.operations`, `apiGroups`, `apiVersions`, `resources`, and `scope` to avoid webhooks accidentally catching every object.
8. Distinguish `namespaceSelector`, `objectSelector`, `matchConditions` (CEL), and `matchPolicy`, along with their order and scope.
9. Use `failurePolicy: Fail` or `Ignore` according to safety/availability trade-offs, with reasonable `timeoutSeconds` and error monitoring.
10. Evaluate `sideEffects`, dry-run, `reinvocationPolicy`, interactions across multiple mutating/validating webhooks, and idempotency.
11. Design webhooks so they do not block the very Pods/Services/Secrets/Endpoints needed for the webhook to operate.
12. Practice inspecting existing webhook configurations **read-only**, checking selectors/TLS/reachability per permissions.
13. Describe an illustrative webhook in a lab namespace, verifying Pod label state with valid requests/responses without requiring production changes.
14. Diagnose `x509`, `certificate signed by unknown authority`, `context deadline exceeded`, `no endpoints available`, timeout, and malformed `AdmissionReview` errors.
15. Build runbooks for rollout, canary, observability, HA, break-glass/rollback, and safe CA certificate rotation.

---

## 1. Where Do Admission Webhooks Sit?

Conceptual processing flow for a Pod creation request:

```mermaid
flowchart LR
    C["kubectl / GitOps / controller"] --> TLS["HTTPS to kube-apiserver"]
    TLS --> AUTHN{"Authentication"}
    AUTHN -->|Invalid| R401["401 Unauthorized"]
    AUTHN --> AUTHZ{"Authorization / RBAC"}
    AUTHZ -->|Unauthorized| R403["403 Forbidden"]
    AUTHZ --> MUT["Mutating admission: built-in + webhooks"]
    MUT --> VAL["Validating admission: built-in + webhooks"]
    VAL -->|Denied| REJECT["API request rejected"]
    VAL -->|Allowed| STORE["Object persisted / API action proceeds"]
    STORE --> RECON["Controller/scheduler/kubelet reconcile"]
```

This is a conceptual diagram, not a claim that every API/subresource follows identical persistence steps. Kubernetes has many admission plugins and resources that are not necessarily stored in etcd, such as certain review/connection subresources.

**Admission** does not replace:

- **Authentication:** verifying who the caller is.
- **Authorization (RBAC):** whether the caller can `create pods`, `patch deployments`, `delete secrets`, etc.
- **Runtime enforcement:** Pod Security, Linux capabilities, NetworkPolicy, image policy, node/kubelet protection, etc.
- **Application authorization:** which business records a user can view/edit.

A user may pass RBAC yet be rejected by admission because a Pod violates policy. Conversely, a webhook returning `allowed: true` **does not grant extra RBAC permission** to a user already rejected by the API server at authorization.

### 1.1. Why Use Webhooks When RBAC Already Exists?

RBAC typically constrains **verb/resource/scope**, but cannot express every condition on internal fields inside an object.

Example:

```text
Developer has create deployments in namespace team-a.
```

The operations team wants to add policies:

- Images must come from an approved registry.
- Pods must have reasonable `resources.requests`.
- Containers must not be privileged.
- Only ServiceAccounts on an allowlist may be used.
- Sensitive Secrets must not be mounted.
- Objects must carry governance labels.

These conditions often require **additional admission policies or controllers/pipelines**. Do not grant `cluster-admin` to work around validation errors, and do not treat a single admission webhook as the sole isolation mechanism if other paths exist to create workloads.

### 1.2. Synchronous Nature

Admission webhooks are called while `kube-apiserver` is processing the request. If a webhook is slow, the API request may have to **wait** until it receives a result or times out.

This introduces an operational dependency:

```text
Webhook server Not Ready
  → API server cannot get an admission response
  → depending on failurePolicy, request may be rejected or skip the webhook
```

An overly broad misconfigured webhook can affect Deployment rollouts, Jobs, Service updates, or operations of the cluster itself.

### 1.3. Webhooks Do Not See Every Action

- Ordinary `get/list/watch` operations do not go through admission webhooks.
- A Pod already `Running` is not automatically "re-checked" by a webhook just because a new policy was installed.
- Changing a `MutatingWebhookConfiguration` does not automatically rewrite existing objects.
- Updating a workload template is processed on that API request; subsequent Pods created by controllers also undergo separate admission.
- Webhook allow confirmation does not prove the application runs properly or that the Pod gets scheduled on a node.

---

## 2. Two Types of Admission Webhooks

| Criterion | Mutating webhook | Validating webhook |
| --- | --- | --- |
| Kubernetes configuration | `MutatingWebhookConfiguration` | `ValidatingWebhookConfiguration` |
| Primary goal | Modify object/request content using JSONPatch | Allow or deny the request |
| Can it return a patch? | Yes, in a supported API format | Not used for mutation |
| Examples | Adding labels/annotations, injecting sidecars, controlled field defaults | Forbidding privileged Pods, checking image/ServiceAccount policy |
| When is it called? | During the mutating admission phase | After the mutating phase, during the validating phase |
| Reinvocation? | Has `reinvocationPolicy` per support | No patch/reinvocation mechanism like mutating |
| Risks | Side effects, conflicts, non-idempotent patches | Scope/TLS/failurePolicy errors blocking API writes |

### 2.1. Mutating Webhook: A Small Example

Pod creation request:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: demo
  namespace: admission-lab
spec:
  containers:
    - name: app
      image: nginx:stable
```

A mutating webhook can add:

```yaml
metadata:
  labels:
    platform.example.com/managed: "true"
```

The object seen by the validating admission step may already contain that label. However, mutation does not mean the Pod has been saved or started; another validating admission check can still reject it.

### 2.2. Validating Webhook: A Small Example

Policy:

```text
In managed namespaces,
every new Pod must have label environment=lab.
```

The webhook reads `AdmissionReview` and, if the label is missing, returns:

```json
{
  "uid": "same-as-request-uid",
  "allowed": false,
  "status": {
    "code": 403,
    "message": "Pod must have label environment=lab"
  }
}
```

This is the **`response` object inside `AdmissionReview`**, not a standalone HTTP response body like the JSON above. Webhooks normally return HTTP `200` with `AdmissionReview.response.allowed=false` for a **valid admission denial**.

### 2.3. Processing Order and Multiple Webhooks

Following the conceptual model:

1. Authentication.
2. Authorization.
3. Mutating admission (built-in and dynamic).
4. Relevant object/defaulting/conversion/validation steps depending on the API.
5. Validating admission.
6. API request accepted or rejected.

Do not design dependencies on **a fixed order among all mutating webhooks** or alphabetical webhook names. Validating webhooks may be invoked in parallel in the implementation; policies must **not depend** on webhook A having validated before B.

### 2.4. Which Webhook Should You Choose?

- **Can useful defaults be set without masking user errors?** Mutating.
- **Need to enforce security rules and prevent writing invalid objects?** Validating.
- **Only need simple CEL rules on objects?** Consider API-native **ValidatingAdmissionPolicy** instead of running a webhook server.
- **Does standard Pod Security Admission/ResourceQuota/LimitRange already cover the rule?** Prefer built-in mechanisms before operating a custom webhook.

Custom webhooks should be a **deliberate exception**, as they bring their own TLS, networking, HA, policy versioning, and failure modes.

---

## 3. What Is Sent to the Webhook? `AdmissionReview`

`kube-apiserver` sends an HTTP POST with `AdmissionReview`, using the API version negotiated via `admissionReviewVersions`.

Simplified **illustrative** request:

```json
{
  "apiVersion": "admission.k8s.io/v1",
  "kind": "AdmissionReview",
  "request": {
    "uid": "REQUEST-UID-123",
    "kind": {
      "group": "",
      "version": "v1",
      "kind": "Pod"
    },
    "resource": {
      "group": "",
      "version": "v1",
      "resource": "pods"
    },
    "requestKind": {
      "group": "",
      "version": "v1",
      "kind": "Pod"
    },
    "requestResource": {
      "group": "",
      "version": "v1",
      "resource": "pods"
    },
    "name": "demo",
    "namespace": "admission-lab",
    "operation": "CREATE",
    "userInfo": {
      "username": "system:serviceaccount:admission-lab:deployer"
    },
    "object": {
      "apiVersion": "v1",
      "kind": "Pod",
      "metadata": {
        "name": "demo",
        "namespace": "admission-lab"
      },
      "spec": {
        "containers": [
          {
            "name": "app",
            "image": "nginx:stable"
          }
        ]
      }
    },
    "oldObject": null,
    "dryRun": false,
    "options": {}
  }
}
```

Not every field is always present or has the values shown above; this example highlights the typically useful fields.

### 3.1. `uid` Is the Correlation Key

`request.uid` identifies **a single admission call**, enabling the client to match the corresponding response.

The webhook **must return the exact same UID** in `response.uid`. Not the Pod UID, user UID, or object version.

### 3.2. `operation` Differs from HTTP Method

Admission operations can include:

```text
CREATE
UPDATE
DELETE
CONNECT
```

For example, `kubectl` `PATCH` can enter admission as **`UPDATE`** depending on API semantics; there is no separate `PATCH` operation in admission rules.

`kubectl get pods` is not `CONNECT`. Certain streaming subresources use `CONNECT`, with separate rules if you specifically want to intercept those operations.

### 3.3. `object` and `oldObject`

| Operation | `object` | `oldObject` |
| --- | --- | --- |
| `CREATE` | New object | Usually null |
| `UPDATE` | Proposed new version | Existing object prior to update |
| `DELETE` | May be null | Existing/being-deleted object per API semantics |
| `CONNECT` | May be an options object per subresource | Per request/subresource semantics |

Do not write validation that blindly reads `request.object.metadata.labels` and crashes on `DELETE` when `object=null`. Handle `operation`, nil/null, and request kinds explicitly.

### 3.4. `kind/resource` and `requestKind/requestResource`

When `matchPolicy: Equivalent` and the Kubernetes API has equivalent versions, the API server may convert the object for the webhook; fields like `requestKind/requestResource` describe the client's original resource type, while `kind/resource` describe the type sent to the webhook.

Do not use `requestKind` interchangeably with `kind` in webhook schema logic. Choose supported versions/schemas and test API conversion.

### 3.5. `userInfo` Is Useful but Does Not Replace External Authentication

`userInfo` is information the API server passes to the webhook **after authentication**. However, the webhook itself must protect its endpoint from unauthorized clients spoofing `AdmissionReview`, because an independent HTTP caller could send JSON with forged `userInfo`.

When deploying a webhook:

- Do not expose the webhook endpoint publicly.
- Restrict network access/control-plane reachability.
- Rely on the trust relationship with the API server and appropriate connectivity policies.
- Do not use a webhook HTTP endpoint as a public customer-facing service.

### 3.6. `dryRun`

When a client invokes server-side dry-run:

```bash
kubectl apply --dry-run=server -f pod.yaml
```

`AdmissionReview` may carry:

```json
"dryRun": true
```

The webhook must **not produce side effects altering the outside world** during dry-run. `sideEffects` in the webhook config is the commitment the API server uses to decide whether it can call the webhook or must reject dry-run.

---

## 4. Proper Responses, Denials, and Errors

A validating admission webhook allowing a request:

```json
{
  "apiVersion": "admission.k8s.io/v1",
  "kind": "AdmissionReview",
  "response": {
    "uid": "REQUEST-UID-123",
    "allowed": true
  }
}
```

Denying with an explanation:

```json
{
  "apiVersion": "admission.k8s.io/v1",
  "kind": "AdmissionReview",
  "response": {
    "uid": "REQUEST-UID-123",
    "allowed": false,
    "status": {
      "code": 403,
      "message": "Missing label environment=lab"
    }
  }
}
```

The JSON snippets above use `REQUEST-UID-123` for illustration; production code must extract the UID from the actual request.

### 4.1. Why Is HTTP 200 Still an Admission Denial?

The API server expects a valid **protocol response**. Therefore:

```text
HTTP 200 + AdmissionReview.response.allowed=false
    → request rejected by policy

HTTP timeout/TLS failure/connection refused/malformed response
    → webhook invocation error; failurePolicy decides the outcome
```

This is a critical distinction when reading logs. `failurePolicy: Ignore` does not mean "ignore all webhook denials": if the webhook returns a valid denial, the request is still denied.

### 4.2. `status.message` Is for Operators

A good denial should include:

- Policy/rule name.
- Invalid field.
- Specific corrective action.
- No printed Secret values, bearer tokens, or sensitive data.
- No unnecessary disclosure of internal details.

Example:

```text
policy required-label: Pod requires metadata.labels["environment"] in {lab, staging}
```

is better than a message:

```text
permission denied
```

with no context.

### 4.3. Validating Webhooks Do Not Return JSONPatch

Validating webhooks use `allowed`, `status`, `warnings`, or `auditAnnotations` when supported by the API; if mutation is needed, use a **mutating webhook**.

When patching, a mutating webhook can return:

```json
{
  "response": {
    "uid": "REQUEST-UID-123",
    "allowed": true,
    "patchType": "JSONPatch",
    "patch": "BASE64_ENCODED_JSON_PATCH"
  }
}
```

`patch` is neither YAML nor a raw JSONPatch string; it is the **base64 encoding** of an RFC 6902 JSON Patch list. Webhooks must only patch valid fields and preserve object semantics.

### 4.4. `warnings` Are Not Denials

Warnings can be returned to inform users of upcoming policy changes, such as an image registry soon to be restricted. Warnings do not block a request when `allowed: true`, and do not automatically replace audit policies.

Do not use warnings in place of validation when security requirements demand enforcement.

---

## 5. Structure of `ValidatingWebhookConfiguration`

Illustrative manifest for a **labeled lab namespace**, checking only Pod `CREATE`. Do not apply directly to a shared cluster if the webhook Service/TLS do not exist yet and have not been approved by the platform team.

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingWebhookConfiguration
metadata:
  name: require-lab-label.example.com
webhooks:
  - name: require-lab-label.example.com
    admissionReviewVersions:
      - v1
    sideEffects: None
    timeoutSeconds: 3
    failurePolicy: Ignore
    matchPolicy: Equivalent
    clientConfig:
      service:
        name: admission-policy
        namespace: admission-lab
        path: /validate
        port: 443
      caBundle: BASE64_ENCODED_CA_PEM
    rules:
      - operations: ["CREATE"]
        apiGroups: [""]
        apiVersions: ["v1"]
        resources: ["pods"]
        scope: Namespaced
    namespaceSelector:
      matchLabels:
        admission-policy.example.com/enabled: "true"
```

**Warning:** `caBundle: BASE64_ENCODED_CA_PEM` is a placeholder, not a certificate. If applied verbatim, the webhook will fail schema or TLS checks. `failurePolicy: Ignore` is only a blast-radius-limiting choice for **the lab**, not a recommendation for all validating security policies.

### 5.1. Why Are Webhook Names Usually DNS-Formatted?

`webhooks[].name` typically needs a unique, DNS-formatted name, such as:

```text
require-lab-label.example.com
```

Kubernetes uses the name to identify and log errors. `webhooks[].name` is not the webhook server's hostname and not the DNS name that TLS must match.

### 5.2. `metadata.name` Differs from Webhook Name

```text
ValidatingWebhookConfiguration.metadata.name
  = require-lab-label.example.com

webhooks[0].name
  = require-lab-label.example.com
```

The two names have different roles. A single configuration can contain multiple `webhooks` entries, each with its own selectors/rules/failurePolicy.

They are not required to share the same value, though consistent naming with clear ownership helps auditing/debugging.

### 5.3. Namespace Is the Object Scope, Not the Configuration's Scope

`ValidatingWebhookConfiguration` itself is **cluster-scoped**. However, a webhook entry can use:

```yaml
rules:
  - scope: Namespaced
namespaceSelector:
  ...
```

to select only namespaced resources in namespaces with matching labels.

This creates an important distinction:

- Permission to **manage webhook configurations** is a sensitive cluster-level privilege.
- The scope of **requests intercepted by the webhook** can be constrained using selectors/rules.

### 5.4. `clientConfig` Alone Is Not Enough to Guarantee Safe Scope

If configured as:

```yaml
rules:
  - operations: ["*"]
    apiGroups: ["*"]
    apiVersions: ["*"]
    resources: ["*"]
```

the webhook can intercept a huge number of API writes, including unintended resources. A TLS/latency error can have broad impact.

For learning and new applications, prefer an explicit set:

```yaml
operations: ["CREATE", "UPDATE"]
apiGroups: [""]
apiVersions: ["v1"]
resources: ["pods"]
scope: Namespaced
```

and `namespaceSelector`/`matchConditions` as needed.

---

## 6. `MutatingWebhookConfiguration` and JSONPatch

A mutating webhook can add a default label in a lab namespace:

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: MutatingWebhookConfiguration
metadata:
  name: add-lab-label.example.com
webhooks:
  - name: add-lab-label.example.com
    admissionReviewVersions: ["v1"]
    sideEffects: None
    timeoutSeconds: 3
    failurePolicy: Ignore
    reinvocationPolicy: IfNeeded
    clientConfig:
      service:
        name: admission-policy
        namespace: admission-lab
        path: /mutate
        port: 443
      caBundle: BASE64_ENCODED_CA_PEM
    rules:
      - operations: ["CREATE"]
        apiGroups: [""]
        apiVersions: ["v1"]
        resources: ["pods"]
        scope: Namespaced
    namespaceSelector:
      matchLabels:
        admission-policy.example.com/enabled: "true"
```

This manifest is **not runnable** without the corresponding webhook server and TLS CA. Use it to read the structure; do not apply it to a cluster with real workloads.

### 6.1. JSONPatch Performing Add on Labels

A conceptual patch:

```json
[
  {
    "op": "add",
    "path": "/metadata/labels",
    "value": {
      "environment": "lab"
    }
  }
]
```

Is only appropriate when `metadata.labels` does not exist yet. If the object already has labels, replacing the whole map can **delete other labels** and break controller/service selectors.

A well-behaved webhook:

- If `labels` is missing, creates the map.
- If `labels` already exists, adds the specific key with JSON Pointer escaping.
- If the key already has the right value, produces no patch.
- If the key conflicts, applies a clear policy (reject or preserve user value) rather than silently overwriting.
- Does not overwrite `ownerReferences`, namespace, or immutable fields.

### 6.2. `reinvocationPolicy: IfNeeded`

Some mutating webhooks may be reinvoked if other mutators modify the object after the first pass. When configured with `IfNeeded`, the webhook must be **idempotent**: running a second time must not add duplicate sidecars or continuously alter values.

`Never` is the choice when reinvocation is not desired per policy, while `IfNeeded` does not promise the webhook will always be called exactly twice.

### 6.3. Mutating Is Not Always Safe

A sidecar injection webhook can:

- Increase CPU/memory requests, leaving Pods Pending.
- Mount volumes containing unexpected credentials.
- Change readiness/startup behavior.
- Add network proxies and certificate dependencies.
- Cause rollout failures when conflicting with the app.
- Create loops if not idempotent.

Do not deploy a mutating webhook just to "add a minor label" if CI defaulting or a suitable `ValidatingAdmissionPolicy` is sufficient and safer.

---

## 7. Server TLS: How Does the API Server Connect to the Webhook?

With `clientConfig.service`, the typical flow is:

```mermaid
flowchart LR
    API["kube-apiserver process"] -->|"HTTPS (Service DNS/SAN)"| SVC["Service admission-policy.admission-lab.svc :443"]
    SVC -->|"targetPort 8443"| POD["Webhook Pod :8443"]
    POD --> CERT["TLS cert + private key"]
    API --> CA["caBundle in webhook configuration"]
    CA -. "Verifies server certificate chain" .-> CERT
```

`kube-apiserver` is the **TLS client**, and the webhook Pod is the **TLS server**. The API server must trust the CA that signed the server certificate and verify the endpoint's identity properly.

### 7.1. `clientConfig.service`

```yaml
clientConfig:
  service:
    name: admission-policy
    namespace: admission-lab
    path: /validate
    port: 443
```

Meaning:

- `namespace`: namespace containing the Kubernetes Service.
- `name`: Service name, not Pod name.
- `path`: HTTP URL path handled by the webhook server (must start with `/`).
- `port`: **Service port** called by the API server, not necessarily the port the container listens on.

A corresponding Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: admission-policy
  namespace: admission-lab
spec:
  type: ClusterIP
  selector:
    app: admission-policy
  ports:
    - name: https
      port: 443
      targetPort: 8443
```

And the webhook container:

```yaml
ports:
  - name: webhook-https
    containerPort: 8443
```

There must be an actual process **listening for TLS on 8443**. `containerPort` is only metadata/port declaration; it does not start an HTTPS server by itself.

### 7.2. Who Needs Network Reachability?

Not just other Pods in the namespace. **Control-plane `kube-apiserver`** must be able to reach the Service or endpoint in the manner supported by the cluster/network implementation.

Managed control planes may have special routing paths/firewall rules. A successful `curl` from a Pod inside the cluster **is not enough to prove `kube-apiserver`** can reach the webhook Service.

Conversely, NetworkPolicies enforced by the CNI can affect endpoints reached from the control plane depending on topology. Read provider/`kube-apiserver` network docs instead of guessing.

### 7.3. The Service Must Have Ready Endpoints

If the Service selector targets the wrong label:

```yaml
selector:
  app: admission-policy
```

but Pods run with:

```yaml
labels:
  app: other-name
```

then the Service will have no available endpoints. The API server will hit connection errors even if `caBundle` is valid.

Check:

```bash
kubectl -n admission-lab get service admission-policy

kubectl -n admission-lab get endpointslices \
  -l kubernetes.io/service-name=admission-policy

kubectl -n admission-lab get pods -l app=admission-policy -o wide
```

### 7.4. Do Not Require `hostNetwork` or NodePort by Default

Webhooks normally run behind a ClusterIP Service using HTTPS with a proper TLS certificate. Some managed clusters require specific network arrangements, but do not enable `hostNetwork`, `hostPort`, or NodePort just to fix errors without reviewing trust/security implications.

### 7.5. `clientConfig.url` Is an Alternative Option

Instead of a Kubernetes Service reference, `clientConfig` can use an HTTPS URL. The URL must conform to the API schema and the endpoint must be reachable from `kube-apiserver`.

However:

- Service references are usually easier to operate in-cluster.
- Webhooks should not depend on the public Internet without security review.
- `url` and `service` cannot be declared simultaneously.
- TLS hostname validation must match the URL hostname.
- Never use `http://` for an admission webhook.

---

## 8. CA, Certificate, Private Key, and `caBundle`

### 8.1. Four Components Must Align

| Component | Where It Lives | Role |
| --- | --- | --- |
| TLS server certificate | Webhook Pod/Secret mount | Proves server identity |
| TLS private key | Webhook Pod/Secret mount | Used for TLS handshake; must remain secret |
| CA certificate / trust bundle | `webhooks[].clientConfig.caBundle` | Used by API server to verify server certificate |
| DNS/SAN identity | Inside the server certificate | Matches the hostname API server expects from Service/URL |

**Do not confuse** `caBundle` with the server certificate/private key. `caBundle` holds public trust certificates and must never contain a private key.

### 8.2. SANs for a Kubernetes Service

For Service:

```text
admission-policy
namespace: admission-lab
```

the cert normally needs a DNS SAN such as:

```text
admission-policy.admission-lab.svc
```

You can also add:

```text
admission-policy.admission-lab.svc.cluster.local
```

if the cluster DNS domain and actual connectivity require it, though **do not assume all clusters use `cluster.local`**.

The hostname `kube-apiserver` uses to verify the certificate from the Service reference must be covered by the certificate SAN. Installing the right CA with the wrong SAN still causes an x509 hostname validation error.

### 8.3. `caBundle` Is Byte Data in the Kubernetes API

In YAML representation:

```yaml
clientConfig:
  caBundle: BASE64_ENCODED_CA_PEM
```

`caBundle` is a `[]byte` field and appears in JSON/YAML as base64-encoded bytes of PEM CA certificate(s).

It is **not**:

- A certificate private key.
- A Secret name.
- A URL to a CA.
- A SHA256 fingerprint.
- A Kubernetes API token.
- An arbitrary raw PEM string when the API/YAML expects base64-encoded bytes.

If using cert-manager `cainjector` or an operator managing `caBundle`, understand who owns the field and prevent GitOps overwrites from desynchronizing the bundle.

### 8.4. Webhook Signing CA Differs from Kubernetes Cluster Root CA

Different CAs serve different purposes:

```text
Kubernetes API server TLS CA
  ↔ kubectl / in-cluster clients trust API server

Webhook server TLS CA
  ↔ kube-apiserver trusts webhook server
```

Some clusters share the same PKI hierarchy by design, but **never assume** `kube-root-ca.crt` in a namespace is the CA for every webhook certificate.

Do not grab random `ca.crt` files and paste them into `caBundle` via "trial and error until the error stops".

### 8.5. Private Keys Must Be Protected

Server TLS private keys are typically mounted from a Secret dedicated to the webhook workload:

```yaml
volumes:
  - name: serving-cert
    secret:
      secretName: admission-policy-serving-tls
```

Recommendations:

- Dedicated SA and narrow RBAC.
- Secret managed via cert-manager/platform PKI.
- Proper file mode and non-root access configured.
- Do not log key/cert contents.
- Do not put private keys into Git or plaintext Helm values.
- Mount the Secret only into the webhook container that genuinely needs it.
- Rotate keys/certs per policy and monitor expiration telemetry.

---

## 9. TLS Verification: Easily Confused Errors

### 9.1. Right CA, Wrong SAN

```text
API server connects to Service admission-policy.admission-lab.svc
Server certificate SAN only lists other-service.admission-lab.svc
```

The result can be an x509 hostname mismatch. Fix the server certificate SAN to match the real Service DNS or fix the Service reference; **do not disable hostname verification**.

### 9.2. Right SAN, Untrusted CA

The webhook uses a certificate signed by CA A, while `caBundle` contains CA B. The API server may report:

```text
x509: certificate signed by unknown authority
```

Synchronize the CA/serving certificate chain and establish a rotation plan. Do not add unapproved arbitrary root CAs.

### 9.3. Expired Certificate

Even when the Service/Pod is Ready, the TLS handshake fails once the server certificate expires. Admission requests will fail according to `failurePolicy`.

Alert before the expiration date and monitor both the serving cert and CA/cross-sign chain. A simple `200 OK` webhook Pod readiness check may **fail to detect** TLS certificate expiration if the probe does not perform TLS validation.

### 9.4. Updating a Secret Does Not Guarantee the Process Reloads TLS

Some webhook servers only read cert/key at startup. Kubelet eventually updates the Secret volume, yet the process **does not reload automatically**.

Solutions:

- Implement proper server TLS reload logic.
- Or perform a controlled rollout/restart of webhook Pods after the Secret rotates.
- Verify that every replica is serving the **new certificate** before removing the old CA from the bundle.

### 9.5. Do Not Use insecureSkipVerify

The admission webhook API is not a place to bypass TLS verification. Avoid workarounds like proxies that skip cert verification or self-signed certificates without a coherent trust chain.

Proper operations mean fixing DNS, Service, PKI, and `caBundle`—not disabling TLS.

---

## 10. Target Scope: `rules` Is the First Filter

A webhook entry is only considered when a request matches its configured rules and filters. `rules` uses fields:

```yaml
rules:
  - operations: ["CREATE", "UPDATE"]
    apiGroups: [""]
    apiVersions: ["v1"]
    resources: ["pods"]
    scope: Namespaced
```

### 10.1. `operations`

Common values:

| Operation | When It Triggers | Example |
| --- | --- | --- |
| `CREATE` | Creating an object | `kubectl create pod`, controller creating a Pod |
| `UPDATE` | Modifying an object | `kubectl apply` modifying Pod template, `kubectl patch` |
| `DELETE` | Deleting an object | API delete on Pod/Secret matching resource rule |
| `CONNECT` | Subresource connections when API supports | Certain requests for `pods/exec`, `pods/attach`, `pods/portforward` |
| `"*"` | Many operations | Use only with very clear justification, not by default |

**Note:** `PATCH` is not one of the `operations` values in webhook rules. Kubernetes API patches are normally seen by admission as `UPDATE` for the modified resource.

### 10.2. `apiGroups`

This is the API group in the request:

```yaml
apiGroups: [""]
```

for the **core group**, including Pods, Services, ConfigMaps, Secrets...

```yaml
apiGroups: ["apps"]
```

for Deployments, StatefulSets, DaemonSets, ReplicaSets.

```yaml
apiGroups: ["batch"]
```

for Jobs, CronJobs.

```yaml
apiGroups: ["networking.k8s.io"]
```

for NetworkPolicies and Ingresses in applicable versions.

Do not confuse `apiGroups` with labels or namespaces; `apps/v1` has group `apps` and version `v1`.

### 10.3. `apiVersions`

Example:

```yaml
apiVersions: ["v1"]
```

specifies the resource version in admission matching per `matchPolicy`. For APIs with multiple served versions, `Equivalent` and `Exact` behave differently, as analyzed in Section 13.

### 10.4. `resources` Includes Specific Subresources

```yaml
resources: ["pods"]
```

does not automatically catch subresources such as:

```text
pods/status
pods/exec
pods/log
pods/portforward
pods/ephemeralcontainers
```

To also select `pods/status`:

```yaml
resources: ["pods", "pods/status"]
```

To select a subresource instead of the full object:

```yaml
resources: ["deployments/scale"]
```

Do not intercept subresources unrelated to the policy just to "be extra sure nothing slips through". For instance, a policy requiring a label on Pod create usually does not need to intercept `CONNECT` to Pod exec.

### 10.5. `scope`

Values:

```yaml
scope: Namespaced
```

selects namespaced resources.

```yaml
scope: Cluster
```

selects cluster-scoped resources.

```yaml
scope: "*"
```

selects both scopes if other rules also match.

`scope` is a property of the **resource**, not "which namespace the webhook Service lives in". The webhook Service can reside in `admission-system`, while the resources it inspects are Pods in `team-a`.

### 10.6. Do Not Confuse a Deployment `UPDATE` with a Pod `CREATE`

Suppose a user runs:

```bash
kubectl -n app set image deployment/web web=nginx:stable
```

`kube-apiserver` processes an **UPDATE/PATCH on the Deployment**. The Deployment controller may subsequently create a ReplicaSet and Pods in separate requests.

A webhook matching only:

```yaml
resources: ["pods"]
operations: ["CREATE"]
```

will not directly validate **the request modifying the Deployment template itself**. It can intercept subsequent Pod CREATEs issued by the controller, but by then the bad Deployment spec is already stored; the rollout may stall repeatedly.

For good UX and observability, consider validating Pod templates on Deployments/Jobs/StatefulSets/CronJobs per policy while keeping Pod-level guards to prevent bypass via other controllers.

### 10.7. Avoid Wildcards and Webhook Recursion

Do not use overly broad configurations like this without an explicit requirement:

```yaml
rules:
  - operations: ["*"]
    apiGroups: ["*"]
    apiVersions: ["*"]
    resources: ["*"]
    scope: "*"
```

A webhook catching Pods/Services/Endpoints/Secrets/ValidatingWebhookConfigurations can **block its own recovery** when TLS or Service breaks. Select specific resources and exclude recovery paths based on blast-radius review.

### 10.8. Rules Are ORed; Fields Within a Rule Must All Match

Multiple entries in `rules` can apply to different resources. Think of them as **OR** conditions, while fields inside a single rule must all match the request.

Example:

```yaml
rules:
  - operations: ["CREATE"]
    apiGroups: [""]
    apiVersions: ["v1"]
    resources: ["pods"]
    scope: Namespaced
  - operations: ["CREATE", "UPDATE"]
    apiGroups: ["apps"]
    apiVersions: ["v1"]
    resources: ["deployments"]
    scope: Namespaced
```

The webhook can intercept Pod CREATE **or** Deployment CREATE/UPDATE, provided the remaining filters also match.

---

## 11. `namespaceSelector`: Selecting Namespaces Covered by Policy

Example:

```yaml
namespaceSelector:
  matchLabels:
    admission-policy.example.com/enabled: "true"
```

The webhook is considered for **namespaced resources** in namespaces bearing the matching label, when rules also match.

### 11.1. A Practical Example

Namespaces:

```text
admission-lab:
  admission-policy.example.com/enabled=true

team-a:
  admission-policy.example.com/enabled=true

kube-system:
  does not have that label
```

If the webhook only has rules for `CREATE pods` `scope: Namespaced`, it catches Pod CREATEs in `admission-lab` and `team-a`, and **does not** catch Pod CREATEs in `kube-system` under this `namespaceSelector`.

### 11.2. NamespaceSelector Inspects **Namespace Labels**

Do not confuse:

```yaml
namespaceSelector:
  matchLabels:
    environment: "staging"
```

with:

```yaml
metadata:
  labels:
    environment: "staging"
```

on the Pod itself. `namespaceSelector` checks labels of the **Namespace object**, not Pod labels.

For a **Namespace object** itself undergoing admission, `namespaceSelector` has special rules using the evaluated Namespace's labels; do not assume `namespaceSelector` handles other cluster-scoped resources the same way as namespaced resources.

### 11.3. Does `namespaceSelector` Apply to Nodes?

Nodes are cluster-scoped. A `namespaceSelector` does not invent a "namespace of a Node" and is not a Node filter equivalent to filtering namespaced Pods.

If a webhook has rules covering cluster-scoped resources, use `scope`, supported `matchConditions`/resource selectors, and separate policies; **do not rely on `namespaceSelector` to protect Node/cluster-scoped changes**.

### 11.4. Using Opt-In Namespace Labels for Canary

Before turning a policy into broad enforcement, a safer approach:

1. Webhook Service/Pods/TLS are deployed and healthy.
2. Webhook rules are narrow, with appropriate `failurePolicy` and timeout.
3. Label only the **lab namespace** with an opt-in label.
4. Use server-side dry-run and dummy resources.
5. Observe errors/latency/denials.
6. Expand gradually via change review.

Do not immediately select all production namespaces on initial deployment, especially if a fail-closed security policy can block API writes.

### 11.5. Labels Are Part of the Trust Boundary

If a developer has permission:

```text
patch namespaces
```

and can modify the label used by the webhook to select namespaces, they can **toggle policy scope on/off**.

Therefore:

- Protect enforcement-related Namespace `metadata.labels` with RBAC and cluster-level admission/policy.
- Audit changes to opt-in/opt-out labels.
- Do not treat "label absent" as a safe default if users can remove labels.
- For mandatory security policies, consider default coverage and policies preventing arbitrary unlabeling.

### 11.6. Keep the Webhook Server's Own Namespace Out of Harm's Way

If a webhook inspects `CREATE pods` in the very namespace where webhook Pods run, a webhook failure can block creating replacement Pods when the server goes down.

Design typically keeps them separate:

```text
admission-system:
  runs webhook Service/Deployment
  not in opt-in target namespaces

team-a, team-b:
  namespaces to validate
```

However, **excluding the webhook server namespace alone is not enough** if the webhook also matches cluster-scoped webhooks, Services/EndpointSlices, or has wildcard rules. Review all rules/selectors.

---

## 12. `objectSelector`: Selecting by Object Labels

Example:

```yaml
objectSelector:
  matchLabels:
    platform.example.com/injected: "true"
```

Unlike `namespaceSelector`, `objectSelector` evaluates labels on the **object** handled by the webhook. On update/delete, Kubernetes can match if either **`oldObject` or `newObject`** has the matching label, preventing an event from being skipped simply because the object is removing the label.

### 12.1. Object Labels Differ from Namespace Labels

```text
Namespace team-a:
  admission-policy.example.com/enabled=true

Pod web-a:
  platform.example.com/injected=true

Pod web-b:
  does not have that label
```

If the webhook has both:

```yaml
namespaceSelector:
  matchLabels:
    admission-policy.example.com/enabled: "true"
objectSelector:
  matchLabels:
    platform.example.com/injected: "true"
```

then Pod `web-a` can match, while Pod `web-b` may be skipped.

### 12.2. Why Not Use `objectSelector` as the Sole Security Boundary?

If Pod creators can freely add/remove labels, they can submit:

```yaml
metadata:
  labels:
    platform.example.com/injected: "false"
```

or omit the label altogether at `CREATE`.

Result: a webhook configured with `objectSelector` to catch only opt-in labeled objects **never sees the request** that needed protection.

Therefore:

- `objectSelector` is very useful for canaries and opt-in mutation/injection.
- For security rules **mandatory for all workloads**, do not let users exclude requests from policy simply by changing labels.
- You can combine `matchConditions` on immutable namespace/SA/metadata with other admission controls protecting labels.
- Review **`old/new object` matching** on UPDATE so removing a label creates no gaps.

### 12.3. An Easily Misunderstood UPDATE Scenario

Old Pod:

```yaml
metadata:
  labels:
    policy.example.com/validate: "true"
```

An update request tries to change it to:

```yaml
metadata:
  labels:
    policy.example.com/validate: "false"
```

Do not assume the webhook is definitely skipped just because `newObject` no longer matches. Webhook `objectSelector` rules consider old/new appropriately, so an update removing the label may still invoke it.

However, an object **created from the start without the label** can evade the webhook—that is the major risk of using an opt-in `objectSelector` for security enforcement.

### 12.4. Caution When Objects Lack `metadata.labels`

Not every admission request carries a full object with labels; `DELETE` and certain subresources have different representations. When policies use label selectors, understand API server behavior for `object`/`oldObject` and whether other rules/filters are needed.

### 12.5. Empty Selectors vs. Non-Matching Selectors

```yaml
objectSelector: {}
```

and:

```yaml
objectSelector:
  matchLabels:
    key-that-no-one-has: "true"
```

do not mean the same thing. An empty selector normally matches all objects matching the rules, whereas a selector requiring an absent key matches none.

The same applies to `namespaceSelector`. When GitOps misrenders a selector into `{}` due to a template bug, blast radius can grow dramatically.

---

## 13. `matchPolicy`: `Exact` vs. `Equivalent`

A webhook with:

```yaml
matchPolicy: Exact
```

only matches requests with the exact API group/version/resource declared in `rules`, per `Exact` semantics.

With:

```yaml
matchPolicy: Equivalent
```

the API server can treat API versions of the same resource as equivalent per Kubernetes definitions, converting the object to the version the webhook registered when applicable.

### 13.1. Conceptual Example

Suppose a resource has two served API versions:

```text
example.io/v1
example.io/v2
```

Webhook declares:

```yaml
apiGroups: ["example.io"]
apiVersions: ["v1"]
resources: ["widgets"]
```

If the versions are indeed equivalent per Kubernetes API registration/conversion:

- `Exact`: an `example.io/v2` request may not match.
- `Equivalent`: an `example.io/v2` request can be treated as equivalent, and the API server sends the object in the version suitable for the webhook.

**Do not assume all versions in the same group are automatically equivalent**; check the API server's resource conversion support.

### 13.2. Handling `requestKind` Differing from `kind`

When conversion occurs:

```text
client requested: v2 widget
webhook sees converted: v1 widget
```

`AdmissionReview.request.kind` and `request.requestKind` can differ. The webhook should parse the version of the object it actually receives, while using original request metadata for auditing when needed.

### 13.3. Why Is `Equivalent` Usually Helpful?

As API versions evolve, policies continue protecting equivalent versions rather than accidentally letting API writes slip through via another version.

However, conversion has its own cost/semantics. Test served versions in staging and avoid logic relying on fields whose names or meanings changed across versions.

### 13.4. Deprecated/Removed API Versions

When an API version is no longer served, listing the old version in a rule does not always guarantee the webhook gets called for requests in newer versions. `Equivalent` operates according to actual rules/API registration and conversion support.

Update webhook rules/servers promptly when upgrading Kubernetes versions rather than relying permanently on deprecated APIs.

---

## 14. `matchConditions`: Filtering Requests with CEL

Supported Kubernetes versions allow `webhooks[].matchConditions`, using **Common Expression Language (CEL)** to decide whether to invoke the webhook. This feature became standard in newer Kubernetes versions; verify server compatibility before using it on older clusters.

Example:

```yaml
matchConditions:
  - name: only-create
    expression: "request.operation == 'CREATE'"
  - name: only-training-namespace
    expression: "request.namespace == 'admission-lab'"
```

These expressions are **conditions that must hold**, not RBAC grants.

### 14.1. General Logical Flow

A request is evaluated for webhook invocation through:

```text
Rules group/version/resource/operation/scope
        +
NamespaceSelector (when applicable)
        +
ObjectSelector (when applicable)
        +
MatchConditions CEL (if present)
        ↓
Should the webhook be called?
```

Do not assume every condition executes strictly in this textual order in the implementation; this is a conceptual model suitable for verifying scope.

### 14.2. `matchConditions` Can Check Operation/Namespace

Example:

```yaml
matchConditions:
  - name: skip-system-namespace
    expression: "request.namespace != 'kube-system'"
```

This alone is not cluster-wide protection if the webhook has rules covering **cluster-scoped resources** where `request.namespace` does not hold a value like a namespaced request.

For critical policies, **prefer explicit rules/scope/namespaceSelector**, then use CEL for supplementary filtering.

### 14.3. Avoid Null/Errors When Inspecting Object Labels

An expression prone to errors on `DELETE` or objects without labels:

```yaml
matchConditions:
  - name: naive
    expression: "object.metadata.labels['protected'] == 'true'"
```

If `object` is null or the key is missing, evaluation can error. For a rule covering only `CREATE pods`, when inspecting a label, use schema-safe `has`/`in` checks and short-circuiting:

```yaml
matchConditions:
  - name: selected-label
    expression: >
      has(object.metadata.labels) &&
      'policy.example.com/managed' in object.metadata.labels &&
      object.metadata.labels['policy.example.com/managed'] == 'true'
```

Again, a label controlled by the creator **is insufficient for mandatory rules**. This CEL code illustrates conditional filtering only.

### 14.4. `matchConditions` Returning False, True, or Error

Important semantics:

- If **at least one condition** evaluates to **false**, the webhook is skipped.
- If **none are false** and there is an **error**, `failurePolicy` may decide fail/ignore handling.
- If **all are true**, the webhook is invoked when other filters also match.

Do not try to intentionally throw a CEL error to skip a request; error handling can turn the policy itself into API write failures.

### 14.5. `matchConditions` Is Not for HTTP/Network Calls

CEL runs inside the API server over permitted expressions, not arbitrary shell/Python. Expressions cannot fetch registry metadata, query a database, or read Secrets in another namespace.

If validation requires external context, you may need a webhook or **ValidatingAdmissionPolicy** with supported parameter resources, weighing availability/security and trust models.

### 14.6. `matchConditions` vs. `ValidatingAdmissionPolicy`

Both use CEL in different contexts with **different roles**:

| Component | What CEL Is Used For |
| --- | --- |
| Webhook `matchConditions` | Decides **whether to call the webhook** |
| `ValidatingAdmissionPolicy` validation expressions | Evaluates **whether to accept the object**, without an external HTTP webhook |
| `MutatingAdmissionPolicy` (if supported by cluster) | Transforms objects per specific feature/version |
| Custom application CEL | Application-internal logic, not automatically part of API server admission |

A webhook `matchCondition` evaluating to `true` does not mean the object is allowed; it only means the webhook server will be invoked.

---

## 15. How Filters Interact: A Set-Intersection Problem

Suppose:

```yaml
rules:
  - operations: ["CREATE", "UPDATE"]
    apiGroups: [""]
    apiVersions: ["v1"]
    resources: ["pods"]
    scope: Namespaced

namespaceSelector:
  matchLabels:
    admission-policy.example.com/enabled: "true"

objectSelector:
  matchLabels:
    app: "frontend"

matchConditions:
  - name: no-system-sa
    expression: "request.userInfo.username != 'system:serviceaccount:kube-system:controller'"
```

A request typically must satisfy **all simultaneously**:

1. Pod CREATE/UPDATE in `core/v1`, namespaced.
2. Namespace has the opt-in label.
3. Pod old/new object matches `app=frontend`.
4. CEL `matchCondition` evaluates to `true`.

### 15.1. Case Evaluation Table

| Request | Rule | Namespace Selector | Object Selector | CEL | Webhook |
| --- | --- | --- | --- | --- | --- |
| CREATE frontend Pod in labeled namespace | Yes | Yes | Yes | True | Called |
| CREATE backend Pod in labeled namespace | Yes | Yes | No | True | Skipped |
| CREATE frontend Pod in unlabeled namespace | Yes | No | Yes | True | Skipped |
| UPDATE frontend Pod in labeled namespace | Yes | Yes | Yes | True | Called |
| DELETE frontend Pod in labeled namespace | No | Yes | Maybe | True | Skipped |
| CREATE frontend Deployment in labeled namespace | No | Yes | Yes | True | Skipped |
| CREATE frontend Pod by skipped system SA | Yes | Yes | Yes | False | Skipped |

### 15.2. Do Not Let Two Security Conditions Contradict Each Other

If a mandatory policy requires all new Pods to have the `app` label, yet the webhook uses:

```yaml
objectSelector:
  matchExpressions:
    - key: app
      operator: Exists
```

then Pods **missing the `app` label** are skipped from the start. The webhook can never reject Pods it never sees.

A better approach for a **mandatory** requirement:

- Cluster/admin-managed namespace opt-in.
- Rules for `CREATE pods` without an `objectSelector` checking the mandatory label.
- Inside validating webhook code, if `app` is missing → `allowed=false`.
- Or use a properly scoped `ValidatingAdmissionPolicy` to enforce the same rule.

### 15.3. Negative Scope Tests Are as Important as Positive Tests

Do not only test "a compliant Pod creates successfully"; also test:

- A non-compliant Pod in the target namespace **is denied**.
- A non-compliant Pod in an **out-of-scope** namespace is not denied by this policy.
- UPDATEs across other versions/subresources are or are not caught as intended.
- DELETE/Pod rollbacks remain possible when the webhook server fails.
- Whether the webhook Service's own namespace is intercepted by the webhook itself.
- Whether controller-created Pods pass through the policy as designed.

A webhook cannot be considered safe based on a single successful `kubectl apply --dry-run=server`.

---

## 16. `failurePolicy`: Difference Between Denial and Webhook Call Error

`failurePolicy` typically takes two values:

```yaml
failurePolicy: Fail
```

or:

```yaml
failurePolicy: Ignore
```

### 16.1. Fail: Webhook Invocation Errors Can Block Requests

If the API server cannot reach the webhook, times out, or fails to parse a valid protocol response:

```text
Webhook unavailable → request rejected per failurePolicy Fail
```

Advantage: prevents policy bypass when the validation service is down.

Disadvantage: the webhook becomes a dependency for API writes matching its scope, potentially causing a **major outage** if Service/TLS/CA is wrong or server code crashes.

### 16.2. Ignore: Webhook Invocation Errors Can Be Ignored

If the API server fails to call the webhook:

```text
Webhook unavailable → API server may allow the request to continue
                       (through remaining checks)
```

Advantage: less availability disruption for non-critical functions.

Disadvantage: requests can be accepted **without validation by the policy webhook**, so it is unsuitable as the sole enforcement for mandatory security controls.

### 16.3. `allowed=false` Is Not Bypassed by `Ignore`

| Situation | `failurePolicy: Fail` | `failurePolicy: Ignore` |
| --- | --- | --- |
| Webhook returns valid `allowed: true` | Passes this webhook | Passes this webhook |
| Webhook returns valid `allowed: false` | Deny | Deny |
| TLS x509 error | Deny request | May skip webhook, continue |
| Connection refused/no endpoint | Deny request | May skip webhook, continue |
| Timeout | Deny request | May skip webhook, continue |
| Malformed/unparseable AdmissionReview response | Treated as call error/deny per semantics | May skip depending on error class/API semantics |
| `matchConditions` false | Webhook not called | Webhook not called |

Do not look at a single `failurePolicy` and conclude the entire system is "fail-open" or "fail-closed". Other webhooks, built-in admission, RBAC, and Kubernetes validations remain active.

### 16.4. Choosing Based on Threat Model

**Validating policy protecting privilege/Secret usage:** Usually requires fail-closed, yet must have HA, narrow scope, recovery plan, metrics, and approved exemptions so control-plane recovery is not blocked.

**Mutating webhook adding non-critical annotations/sidecars:** May choose `Ignore` when availability outweighs injection completeness, though you must accept workloads running without the injection and have a detect/repair plan.

**Payment/security-critical webhooks:** Do not pick `Ignore` just for easy deployment. At the same time, do not pick `Fail` on `resources: ["*"]` without proven HA/recovery.

### 16.5. Verify Live Values

Do not infer `failurePolicy` from Git chart values when mutating admission or an operator might change the live config. Read:

```bash
kubectl get validatingwebhookconfigurations \
  require-lab-label.example.com -o yaml
```

per granted permissions and compare with the source of truth.

---

## 17. `timeoutSeconds` and Latency Design

Webhook registration allows setting a timeout (typically **1–30 seconds**, per schema/version support; default is typically 10 seconds when omitted).

```yaml
timeoutSeconds: 3
```

does not guarantee a request completes within 3 seconds; it only bounds the wait time for a single webhook invocation per implementation behavior.

### 17.1. Why Is 30 Seconds Too Long for Frequent Policies?

A controller may create hundreds of Pods/Deployments during a rollout. If every request waits for a stalled webhook, controller queues and API latency rise sharply.

Some validating webhooks may be called in parallel; mutating webhooks may undergo sequential passes/reinvocation. Do not mechanically multiply `N * timeoutSeconds` as a latency **guarantee**, though multiple slow webhooks can degrade p99 API write latency.

### 17.2. Do Not Query an External Database per Request Unnecessarily

A policy server querying a registry/database/cloud API for every Pod CREATE:

```text
API create Pod
  → webhook HTTPS
  → external database TLS
  → network timeout
  → Admission timeout
```

creates a long dependency chain that is hard to troubleshoot. Better practices:

- Run simple rules locally/in-memory.
- Cache policy data with an evaluated TTL/staleness policy.
- Use `ValidatingAdmissionPolicy` for suitable CEL checks.
- Put short timeouts/circuit breakers on external dependency calls.
- Limit concurrency, add backpressure, and expose cache miss metrics.
- Do not perform side-effecting business workflows inside admission requests.

### 17.3. Respond Promptly and Consistently

A webhook should:

- Parse requests with appropriate body size limits.
- Validate schema/version.
- Finish policy checks quickly.
- Avoid blocking on non-critical network calls.
- Return protocol-compliant HTTP status and `AdmissionReview`.
- Have request timeouts and graceful shutdown.
- Run multiple replicas if production-critical.
- Expose latency, request totals, errors, and denial metrics **without leaking raw objects/Secrets**.

### 17.4. When Is a Timeout a Policy Error vs. System Error?

If a webhook returns `allowed=false` after 20 ms, that is a **policy denial**, not a timeout.

If the API server logs:

```text
context deadline exceeded
```

that signals the webhook call or a network dependency exceeded its timeout, not proof that an object is missing a label.

Distinguish the two groups for proper remediation: fixing the object/policy vs. fixing webhook connectivity/latency.

---

## 18. `sideEffects`, Dry-Run, and Idempotency

`sideEffects` in the webhook config describes whether the webhook has side effects beyond the API object's state.

Commonly used values in `admissionregistration` v1:

```yaml
sideEffects: None
```

or:

```yaml
sideEffects: NoneOnDryRun
```

### 18.1. `None`

Commits that the webhook **causes no side effects** in external systems while processing admission. Ideal for pure validations and patch-only mutations.

Example:

```text
Validate Pod label → return allowed/deny
```

Do not write a "create account" database transaction when the request is only a dry-run or has not yet passed other admission checks.

### 18.2. `NoneOnDryRun`

Commits that the webhook handles dry-run without side effects. If the webhook has side effects during normal requests, it must ensure `dryRun` mode suppresses them and properly handle concurrency/error cases.

Many security policy webhooks **need no side effects**; choose `None` when truthful.

### 18.3. The API Server Can Call a Webhook Multiple Times

Do not put business side effects such as:

```text
on AdmissionReview CREATE Pod:
  create external account
  bill cloud balance
  send email
```

unless you have a complex, reviewed reconciliation/idempotency architecture. Requests can be denied in a later step, retried, or the webhook reinvoked; side effects could persist even if the Pod was never created.

Lifecycle/auxiliary tasks should be reconciled by a **Kubernetes controller** toward desired state rather than turning an admission webhook into a transaction coordinator.

### 18.4. Server-Side Dry-Run Does Not Run Workloads

```bash
kubectl apply --dry-run=server -f pod.yaml
```

exercises applicable authorization/admission/validation as implemented by the API server, but does not:

- Create an actual Pod for kubelet to run.
- Pull images or run init containers.
- Verify real kubelet volume mounts.
- Prove webhook server HA under load.
- Prove runtime/NetworkPolicy enforcement.

If dry-run is rejected because a webhook declares incompatible `sideEffects`, fix the webhook contract/behavior rather than disabling dry-run testing.

### 18.5. `reinvocationPolicy` and Non-Idempotent Mutation

A mutating webhook adding a sidecar without checking if it already exists can add two sidecars when reinvoked. Under `IfNeeded`, code must detect:

```text
Sidecar already present? → do not add again
```

and avoid re-patching already-correct fields. Avoid patches generating timestamps or random annotations on every admission call, which cause unstable outputs or conflicts.

---

## 19. Lab A — Observing Existing Webhooks Without Altering the Cluster

> **Goal:** Identify which admission webhooks are registered, which Service/URL they call, which resources/operations they intercept, what TLS trust they use, and how they might affect requests. Commands here are **read-only**. Do not export private keys/Secrets; do not edit webhook configurations in production.

### 19.1. Confirm Context and Permissions

```bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info

kubectl auth can-i list validatingwebhookconfigurations.admissionregistration.k8s.io
kubectl auth can-i list mutatingwebhookconfigurations.admissionregistration.k8s.io
```

If you lack `list/get` permissions for these cluster-scoped resources, do not ask for `cluster-admin` to complete the exercise. Ask the platform owner for **sanitized configurations with sensitive metadata redacted** or run Lab B on an isolated personal cluster.

### 19.2. List Names and Entry Counts

```bash
kubectl get validatingwebhookconfigurations

kubectl get mutatingwebhookconfigurations
```

Names may belong to cert-manager, service meshes, Pod Security add-ons, policy engines, or other controllers; do not identify functionality from the name alone without labels/owners/docs.

### 19.3. Inspect a Specific Configuration

```bash
kubectl get validatingwebhookconfiguration \
  WEBHOOK_CONFIGURATION_NAME -o yaml
```

Replace the placeholder with a real name **only after you are permitted to view it**.

Reading checklist:

```text
metadata.name
webhooks[].name
webhooks[].clientConfig.service.name/namespace/path/port
webhooks[].clientConfig.url
webhooks[].clientConfig.caBundle
webhooks[].admissionReviewVersions
webhooks[].rules[].operations/apiGroups/apiVersions/resources/scope
webhooks[].namespaceSelector
webhooks[].objectSelector
webhooks[].matchConditions
webhooks[].matchPolicy
webhooks[].failurePolicy
webhooks[].sideEffects
webhooks[].timeoutSeconds
```

There is no need to decode a CA private key; `caBundle` is public trust data, though it can reveal internal PKI metadata. Avoid pasting full internal configs into public channels.

### 19.4. Identify Service/Endpoints When Permitted in the Namespace

For example, the webhook config points to:

```text
Service: policy-webhook.policy-system.svc
Port: 443
Path: /validate
```

Inspect:

```bash
kubectl -n policy-system get service policy-webhook

kubectl -n policy-system get endpointslices \
  -l kubernetes.io/service-name=policy-webhook

kubectl -n policy-system get pods -o wide
```

If you lack permission to view that namespace, ask the platform owner to verify. Do not use a privileged Pod to inspect internal networks.

### 19.5. Build an Inventory Table

| Field | Sample Value | Significance on Error |
| --- | --- | --- |
| Webhook name | `validate-image.example.com` | Identifies policy and owner |
| Configuration kind | Validating | Deny/allow, does not mutate |
| Service | `policy-webhook.policy-system.svc:443` | TLS/network destination |
| API path | `/validate` | Routes to handler |
| Scope | `CREATE pods` | Which requests are at risk of impact |
| NamespaceSelector | Opt-in label | Which namespaces are targeted |
| ObjectSelector | Empty | Can cover all matching objects |
| MatchConditions | CEL operations/namespace | Supplementary logic and error mode |
| FailurePolicy | `Fail` | Unavailability can block API writes |
| Timeout | `3` seconds | Bound per invocation |
| CA bundle | CA certificate | API server must trust serving chain |
| Owner/rollout | Platform team | Contact for recovery |

### 19.6. Interpreting Multiple Webhooks Matching the Same Resource

Example:

```text
Pod CREATE in team-a
  ↳ mutator sidecar.example.com
  ↳ mutator metadata.example.com
  ↳ validator image.example.com
  ↳ validator security.example.com
```

No "single webhook" solely determines the outcome. If one webhook passes a request and another denies it, the request is still not accepted.

Overall evaluation must account for mutation outputs and all validators, alongside RBAC and built-in admission.

---

## 20. Lab B — Designing an Isolated Sandbox Before Deploying a Webhook

> **Mandatory Scope:** Use only an **isolated test Kubernetes cluster** (such as a personal `kind` cluster you own), never production or a shared cluster. Lab B creates a **cluster-scoped `ValidatingWebhookConfiguration`**, requiring platform owner permission and consent even when matching only one namespace. If you do not have an isolated cluster or appropriate permissions, **stop after Lab A** and read the manifests as documentation only.

### 20.1. Goals of Lab B

1. Create two namespaces: `admission-webhook-system` to run the webhook and `admission-target-lab` to test the policy.
2. Generate a self-signed CA **for the lab only** and a TLS serving certificate with SAN `policy-webhook.admission-webhook-system.svc`.
3. Mount cert/key into the webhook Pod via a Secret.
4. Have the webhook receive `AdmissionReview` and require new Pods to carry label `training.example.com/approved: "true"`.
5. Create a ClusterIP Service port 443 → Pod 8443.
6. Register a `ValidatingWebhookConfiguration` **matching only Pod CREATE in opt-in labeled namespaces**.
7. Run server-side dry-runs for a valid Pod and a Pod missing the label.
8. Inspect logs/Events/latency and clean up in an order that avoids self-blocking.

### 20.2. What Not to Do in the Lab?

- Do not install Ingress, LoadBalancer, `hostNetwork`, or NodePort.
- Do not create privileged Pods or `hostPath`.
- Do not bind ClusterRole/ClusterRoleBinding to the webhook Pod; the webhook does not need to call the Kubernetes API.
- Do not mount the default ServiceAccount token into the webhook Pod.
- Do not use production Secrets or real CA certificates.
- Do not patch system webhook configurations.
- Do not remove/pause admission webhooks managed by another platform team.
- Do not modify `kube-system`, `default` namespace, or Kubernetes API server flags.

### 20.3. Two Separate Namespaces

File `lab-namespaces.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: admission-webhook-system
  labels:
    pod-security.kubernetes.io/enforce: restricted
---
apiVersion: v1
kind: Namespace
metadata:
  name: admission-target-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    admission-policy.example.com/enabled: "true"
```

The namespace running the webhook **does not** have label `admission-policy.example.com/enabled=true`, so the webhook does not block its own deployment/repair under the example's scope.

On an isolated cluster:

```bash
kubectl config current-context

kubectl apply --dry-run=server -f lab-namespaces.yaml

kubectl apply -f lab-namespaces.yaml

kubectl get namespace admission-webhook-system --show-labels

kubectl get namespace admission-target-lab --show-labels
```

If the cluster has stricter security policies than the example, do not override them. Adjust the lab accordingly or stop.

### 20.4. Why `namespaceSelector` Is Not the Only Safety Measure?

A cluster-scoped configuration can still cause failures if:

- You mistype the namespace label.
- Webhook rules contain wildcard resources.
- Template rendering produces an empty `{}` selector.
- Webhook version matching differs from expected.
- Another namespace accidentally bears the same label.
- A script automatically labels many namespaces.

Therefore, before applying, review the live/rendered manifest with the platform owner and test against the intended namespace.

---

## 21. Lab B — Generating a CA and TLS Serving Certificate for the Service

> The commands below are run by the learner **on their own practice machine**, inside a temporary directory for the **sandbox cluster**, not inside a worker's curriculum repository. They generate real private keys valid only for the **lab PKI**. Protect and delete them securely after the lab per procedure. **Do not use a lab self-signed CA as a production root CA.**

### 21.1. Tool Requirements

- Bash-like shell on Linux/macOS or an equivalent environment.
- `openssl` version supporting RSA keys, CSRs, and X.509 extensions.
- `kubectl` pointing to the isolated cluster.
- Permission to create Secrets in `admission-webhook-system`.
- Ability to store private key files with restricted permissions on the workstation.

### 21.2. Create a Dedicated Working Directory

```bash
mkdir -p ./admission-webhook-lab-pki
cd ./admission-webhook-lab-pki

umask 077
```

`umask 077` restricts permissions on newly created files per filesystem capabilities. Do not run these commands inside a source code directory with automated Git sync/push.

### 21.3. Create the Lab CA

```bash
openssl req -x509 -newkey rsa:2048 -nodes \
  -sha256 -days 7 \
  -keyout ca.key -out ca.crt \
  -subj "/CN=admission-webhook-lab-ca" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"
```

This is a short-lived **lab self-signed CA**. In production, use a platform-managed CA/PKI (cert-manager, managed webhook cert provisioning, or enterprise PKI) with proper key rotation and auditing.

### 21.4. Create Serving Key and CSR

```bash
openssl req -newkey rsa:2048 -nodes \
  -keyout tls.key -out tls.csr \
  -subj "/CN=policy-webhook.admission-webhook-system.svc"
```

CN is only part of the certificate subject; modern TLS requires an appropriate **SAN**. Do not rely on CN when a certificate lacks SANs.

### 21.5. Create SAN Extensions

File `server.ext`:

```ini
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:policy-webhook.admission-webhook-system.svc,DNS:policy-webhook.admission-webhook-system.svc.cluster.local
```

The `svc.cluster.local` entry illustrates a common domain in `kind`. The essential element for the Service reference is `policy-webhook.admission-webhook-system.svc`. If a cluster has a different DNS domain or serving name, configuration must match API server connectivity.

### 21.6. Sign the Serving Certificate

```bash
openssl x509 -req -in tls.csr \
  -CA ca.crt -CAkey ca.key -CAcreateserial \
  -out tls.crt -days 7 -sha256 \
  -extfile server.ext
```

Server certificate `tls.crt` is signed by `ca.crt` and private key `ca.key`. **Do not** upload `ca.key` to the cluster for the webhook server; the Pod only needs `tls.crt` and `tls.key`.

### 21.7. Verify Chain and SANs

```bash
openssl verify -CAfile ca.crt tls.crt

openssl x509 -in tls.crt -noout \
  -subject -issuer -dates -ext subjectAltName
```

Expected:

```text
tls.crt: OK
DNS:policy-webhook.admission-webhook-system.svc
```

This command checks the signature chain and displayed fields. It does not prove `kube-apiserver` can reach the Service; network and endpoint readiness still require separate verification.

### 21.8. Create the TLS Secret in the Server Namespace

On the sandbox cluster:

```bash
kubectl -n admission-webhook-system create secret tls \
  policy-webhook-tls \
  --cert=tls.crt \
  --key=tls.key
```

Create the Secret only if it does not already exist; if it exists from an earlier lab, do not overwrite a Secret with an unclear owner. The Secret contains a real **lab** private key, so do not print it:

```bash
# DO NOT use to share/log:
kubectl -n admission-webhook-system get secret policy-webhook-tls -o yaml
```

### 21.9. Why Is `ca.crt` Not Inside the TLS Secret?

The webhook server serves the certificate/private key. The API server trusts the certificate via `clientConfig.caBundle`. The public CA certificate can be distributed separately, and **there is no need to mount the CA private key into the Pod**.

With cert-manager/cainjector, CA bundle injection must follow controller ownership, and the webhook cert/key can be renewed automatically. Do not mix a new CA into the Secret while `caBundle` still holds the old CA.

---

## 22. Lab B — Sample Python HTTPS Webhook Server

> This is **sample code meant to run only in an isolated cluster**. It illustrates the `AdmissionReview` protocol and checking a Pod label, and is not designed as a production webhook with full telemetry, concurrency limits, key reload, request authentication, DoS protection, or release processes. Do not expose the service outside the cluster.

### 22.1. ConfigMap Containing Server Code

File `lab-webhook-code.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: policy-webhook-code
  namespace: admission-webhook-system
data:
  server.py: |
    import json
    import ssl
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            if self.path != "/validate":
                self.send_error(404)
                return

            try:
                size = int(self.headers.get("Content-Length", "0"))
                if size <= 0 or size > 1024 * 1024:
                    self.send_error(413)
                    return

                review = json.loads(self.rfile.read(size))
                if (review.get("apiVersion") != "admission.k8s.io/v1"
                        or review.get("kind") != "AdmissionReview"):
                    self.send_error(400)
                    return

                request = review["request"]
                uid = request["uid"]
                operation = request["operation"]
                obj = request.get("object") or {}
                metadata = obj.get("metadata") or {}
                labels = metadata.get("labels") or {}

                allowed = (
                    operation == "CREATE"
                    and labels.get("training.example.com/approved") == "true"
                )

                result = {
                    "apiVersion": "admission.k8s.io/v1",
                    "kind": "AdmissionReview",
                    "response": {
                        "uid": uid,
                        "allowed": allowed
                    }
                }
                if not allowed:
                    result["response"]["status"] = {
                        "code": 403,
                        "message": (
                            "Lab policy: Pod must have "
                            "training.example.com/approved=true"
                        )
                    }

                data = json.dumps(result).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            except (KeyError, TypeError, ValueError, json.JSONDecodeError):
                self.send_error(400)

        def log_message(self, fmt, *args):
            # Avoid logging AdmissionReview object or bearer data.
            return

    server = ThreadingHTTPServer(("0.0.0.0", 8443), Handler)
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.load_cert_chain(
        certfile="/serving-cert/tls.crt",
        keyfile="/serving-cert/tls.key"
    )
    server.socket = tls.wrap_socket(server.socket, server_side=True)
    server.serve_forever()
```

**Important:** `json.JSONDecodeError` is a subclass of `ValueError`; including both in the tuple is redundant but does not alter logic. The server intentionally does not log the `AdmissionReview` body or raw headers. It is solely for practicing the protocol and scope.

### 22.2. Webhook Server Needs No Kubernetes API Client

The code only:

1. Receives HTTPS `POST /validate`.
2. Parses `AdmissionReview`.
3. Checks that a `CREATE` Pod has label `training.example.com/approved=true`.
4. Returns an `AdmissionReview` response with the same request UID.

It does not need to call the Kubernetes API, so it should use:

```yaml
automountServiceAccountToken: false
```

and no RoleBinding granting read access to Secrets/Pods.

### 22.3. Security Limitations of the Example

- Does not authenticate the HTTP client source with mTLS; relies on sandbox network and Service isolation. **Do not use as a public webhook endpoint**.
- No metric counters/Prometheus, structured error logs, or distributed tracing.
- Does not deeply inspect `kind/resource`; `rules` on `kube-apiserver` act as the first scope filter. Production servers should carefully validate `kind/resource/operation` to guard against direct HTTP spoofed requests.
- No per-IP rate limits and no robust body stream parser.
- No cert hot-reload: Pod restart is needed when the Secret key/cert changes.
- No request deadline cancellation in the handler.
- No HTTP/2 tuning or graceful shutdown.
- Only a simple label rule, not a substitute for Pod Security or RBAC.

### 22.4. Using Another Webhook Server

Go/Kubernetes `admission.Decoder`, `controller-runtime` webhook servers, or policy engines provide better protocol handling, TLS, metrics, and release lifecycles. Do not pick this Python server for production just because it has "few lines of code".

---

## 23. Lab B — Deployment, Service, and Policy Registration

### 23.1. Deployment/Service

File `lab-webhook-runtime.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: policy-webhook
  namespace: admission-webhook-system
  labels:
    app: policy-webhook
spec:
  replicas: 2
  selector:
    matchLabels:
      app: policy-webhook
  template:
    metadata:
      labels:
        app: policy-webhook
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 2000
        fsGroup: 2000
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: webhook
          image: python:3.12-alpine
          command: ["python", "-B", "/app/server.py"]
          env:
            - name: PYTHONDONTWRITEBYTECODE
              value: "1"
          ports:
            - name: https
              containerPort: 8443
          readinessProbe:
            tcpSocket:
              port: https
            initialDelaySeconds: 2
            periodSeconds: 5
          livenessProbe:
            tcpSocket:
              port: https
            initialDelaySeconds: 5
            periodSeconds: 10
          resources:
            requests:
              cpu: "25m"
              memory: "32Mi"
            limits:
              cpu: "150m"
              memory: "96Mi"
          volumeMounts:
            - name: code
              mountPath: /app
              readOnly: true
            - name: serving-cert
              mountPath: /serving-cert
              readOnly: true
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: code
          configMap:
            name: policy-webhook-code
        - name: serving-cert
          secret:
            secretName: policy-webhook-tls
            defaultMode: 0440
---
apiVersion: v1
kind: Service
metadata:
  name: policy-webhook
  namespace: admission-webhook-system
spec:
  type: ClusterIP
  selector:
    app: policy-webhook
  ports:
    - name: https
      port: 443
      targetPort: https
```

### 23.2. Key Points to Understand

- Two replicas provide better availability than one, though **do not guarantee HA** if scheduled on the same node/failure domain or both share a broken cert.
- Default `serviceAccountToken` is disabled; the app does not call the Kubernetes API.
- TLS private key sits in the Secret volume under `/serving-cert`.
- `fsGroup` supports group read access for the Secret depending on volume plugin/OS capabilities; if hitting `Permission denied`, do not switch to `privileged`.
- `readOnlyRootFilesystem` prevents the app from arbitrarily writing to the image filesystem.
- TCP liveness/readiness only prove the port accepts connections, **not that the TLS cert is valid or the admission handler works**.
- If the Python image is blocked by a registry admission policy, use an approved image with an equivalent script rather than altering cluster-wide admission policies.

### 23.3. Apply the Server Workload **Before** Registering the Webhook

```bash
kubectl apply --dry-run=server -f lab-webhook-code.yaml
kubectl apply --dry-run=server -f lab-webhook-runtime.yaml

kubectl apply -f lab-webhook-code.yaml
kubectl apply -f lab-webhook-runtime.yaml

kubectl -n admission-webhook-system rollout status \
  deployment/policy-webhook --timeout=180s

kubectl -n admission-webhook-system get pods -l app=policy-webhook -o wide

kubectl -n admission-webhook-system get service policy-webhook

kubectl -n admission-webhook-system get endpointslices \
  -l kubernetes.io/service-name=policy-webhook
```

**Do not register a fail-closed validating webhook while the Service is not yet Ready.** If you lack permission to view endpoints, ask the platform owner to verify rather than skipping this step.

### 23.4. Policy Configuration Template

File `lab-validatingwebhook-template.yaml`:

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingWebhookConfiguration
metadata:
  name: validate-pod-label.admission.example.com
webhooks:
  - name: validate-pod-label.admission.example.com
    admissionReviewVersions: ["v1"]
    sideEffects: None
    timeoutSeconds: 3
    failurePolicy: Fail
    matchPolicy: Equivalent
    clientConfig:
      service:
        name: policy-webhook
        namespace: admission-webhook-system
        path: /validate
        port: 443
      caBundle: REPLACE_CA_BUNDLE_BASE64
    rules:
      - operations: ["CREATE"]
        apiGroups: [""]
        apiVersions: ["v1"]
        resources: ["pods"]
        scope: Namespaced
    namespaceSelector:
      matchLabels:
        admission-policy.example.com/enabled: "true"
```

**Do not apply verbatim** with the `REPLACE_CA_BUNDLE_BASE64` placeholder.

### 23.5. Why Does the Lab Use `failurePolicy: Fail`?

We want to demonstrate that an invalid Pod **is not created** if the webhook is unavailable. However, scope is restricted solely to Pod CREATE in `admission-target-lab` (and any other namespaces carrying the same opt-in label in the **sandbox cluster**).

If the webhook server fails, matching Pod CREATE API calls will be blocked. This intentionally tests fail-closed behavior; therefore, never deploy this manifest to a shared cluster.

### 23.6. Substitute the CA Placeholder Using Bash

From the directory containing `ca.crt` and the template:

```bash
CA_BUNDLE="$(base64 < ca.crt | tr -d '\r\n')"

sed "s|REPLACE_CA_BUNDLE_BASE64|${CA_BUNDLE}|g" \
  lab-validatingwebhook-template.yaml \
  | kubectl apply --dry-run=server -f -
```

Only when dry-run passes, the Service has endpoints, and the context **is the sandbox cluster**:

```bash
sed "s|REPLACE_CA_BUNDLE_BASE64|${CA_BUNDLE}|g" \
  lab-validatingwebhook-template.yaml \
  | kubectl apply -f -
```

`ca.crt` is a **public CA cert**, though output may reveal internal PKI metadata. Do not put private keys/tokens on the command line; `CA_BUNDLE` contains only the base64-encoded public CA PEM.

### 23.7. Verify Registration

```bash
kubectl get validatingwebhookconfiguration \
  validate-pod-label.admission.example.com

kubectl get validatingwebhookconfiguration \
  validate-pod-label.admission.example.com -o yaml
```

Verify exact settings:

```text
rules = only CREATE core/v1 pods, scope Namespaced
namespaceSelector = admission-policy.example.com/enabled=true
clientConfig.service = policy-webhook.admission-webhook-system:443
clientConfig.service.path = /validate
caBundle = CA that signed tls.crt
failurePolicy = Fail
timeoutSeconds = 3
```

If selectors/rules rendered incorrectly, **remove or fix them in the sandbox cluster before testing**. Do not widen the scope just to "make sure the webhook runs".

### 23.8. Why Does Registration Require Cluster-Level Permission?

`ValidatingWebhookConfiguration` is a cluster-scoped resource. Anyone permitted to modify it can change how **a wide range of API writes** are handled, making it as sensitive as altering admission policy and unsuitable for an app ServiceAccount.

Production deployment pipelines should separate app rollouts from platform webhook registration with approval/auditing.

---

## 24. Lab B — Positive and Negative Tests with Server-Side Dry-Run

### 24.1. Valid Pod

File `lab-pod-valid.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: admission-valid
  namespace: admission-target-lab
  labels:
    training.example.com/approved: "true"
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 2000
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "echo lab-ok"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
```

### 24.2. Pod Missing Required Label

File `lab-pod-invalid.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: admission-invalid
  namespace: admission-target-lab
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 2000
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "echo should-not-run"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
```

### 24.3. Verify Before Sending Admission Requests

```bash
kubectl config current-context

kubectl -n admission-webhook-system get deployment policy-webhook

kubectl -n admission-webhook-system get endpointslices \
  -l kubernetes.io/service-name=policy-webhook

kubectl get validatingwebhookconfiguration \
  validate-pod-label.admission.example.com
```

If webhook Pods are not Ready, do not run fail-closed exercises outside a sandbox cluster. Fix TLS/network first.

### 24.4. Positive Test

```bash
kubectl apply --dry-run=server -f lab-pod-valid.yaml
```

Expect server-side dry-run to be accepted (possibly with warnings from other admission checks), while **creating no real Pod**.

### 24.5. Negative Test

```bash
kubectl apply --dry-run=server -f lab-pod-invalid.yaml
```

Expect an admission error with a message like:

```text
Lab policy: Pod must have training.example.com/approved=true
```

This error comes from `AdmissionReview.response.allowed=false`, proving the webhook was called and the policy took effect in the target namespace.

If the invalid Pod still passes:

- Check `namespaceSelector`/Namespace labels.
- Check whether `rules` match Pod CREATE.
- Check Service/CA/TLS/what the handler returned.
- Check `failurePolicy`: if `Ignore` and the call errored, the object may pass.
- Check that the webhook configuration was registered in the right cluster context.
- Check whether the request belongs to the proper target namespace.

### 24.6. Testing an Out-of-Scope Namespace

Create a **dummy lab Pod** in `admission-webhook-system` or a separate sandbox namespace **without** the opt-in label, then run server-side dry-run.

The webhook `validate-pod-label.admission.example.com` **should not be invoked** for that Pod per `namespaceSelector`. Other built-in admission/Pod Security checks may still reject the Pod for their own reasons.

Do not treat "out-of-scope Pod succeeded dry-run" as sufficient proof by itself that the webhook was definitely not called; verify using webhook invocation counts or appropriate metrics/audits, as other webhooks might exist.

### 24.7. Apply the Valid Pod If You Want to See Running/Succeeded

Only on an **isolated cluster**:

```bash
kubectl apply -f lab-pod-valid.yaml

kubectl -n admission-target-lab get pod admission-valid -o wide

kubectl -n admission-target-lab logs admission-valid -c app
```

Expect the container to print `lab-ok` and the Pod to transition to `Succeeded`. Running a real Pod is not mandatory to learn validation; server dry-run suffices for verifying policies in many scenarios.

### 24.8. Do Not Run a Non-Compliant Pod by Removing Namespace Labels

If the goal is to prove validation works, there is no need to bypass the webhook to create a real invalid Pod. A rejected negative dry-run with the `AdmissionReview` denial message is enough.

When policy bypass testing is needed in staging, it requires a security owner, test scope, and rollback plan.

---

## 25. Lab B — Diagnosing Certificates, Endpoints, and failurePolicy

### 25.1. Inspect Serving Certificate Metadata (Without Exposing Private Key)

From the lab machine holding `tls.crt`:

```bash
openssl x509 -in tls.crt -noout \
  -subject -issuer -dates -ext subjectAltName

openssl verify -CAfile ca.crt tls.crt
```

If errors occur, do not replace TLS certs directly in production. In the sandbox, you can regenerate the lab PKI and update the Secret/`caBundle` **in the proper order** so you do not create a trust mismatch window.

### 25.2. Verify the Registered CA Bundle

In a Bash shell permitted to read `ValidatingWebhookConfiguration`:

```bash
kubectl get validatingwebhookconfiguration \
  validate-pod-label.admission.example.com \
  -o jsonpath='{.webhooks[0].clientConfig.caBundle}' \
| base64 -d \
| openssl x509 -noout -subject -issuer -fingerprint -sha256
```

This command only prints **metadata/fingerprint of the public CA certificate**, not the private key.

Compare with local `ca.crt`:

```bash
openssl x509 -in ca.crt -noout -subject -issuer -fingerprint -sha256
```

If fingerprints differ, the bundle/serving chain may be out of sync. Note that matching fingerprints **do not yet** prove the SAN is right or that the API server has network reachability.

### 25.3. Inspect Endpoints and Labels

```bash
kubectl -n admission-webhook-system get service policy-webhook -o yaml

kubectl -n admission-webhook-system get endpointslices \
  -l kubernetes.io/service-name=policy-webhook -o wide

kubectl -n admission-webhook-system get pods \
  -l app=policy-webhook -o wide

kubectl -n admission-webhook-system describe deployment policy-webhook
```

If Service endpoints are empty, check Pod readiness/probes/selectors. Never increase timeouts to fix a Service with no endpoints.

### 25.4. Diagnosing x509 Errors

Common errors:

| Error | Possible Source | How to Check |
| --- | --- | --- |
| `certificate signed by unknown authority` | Wrong/missing `caBundle`, new CA not injected yet | Compare certificate chain/fingerprint |
| `certificate is valid for X, not Y` | SAN missing Service DNS/API server expected name | `openssl x509 -ext subjectAltName` |
| `certificate has expired` | Serving cert/CA expired | `-dates`, cert-manager status |
| `tls: private key does not match public key` | Secret cert/key mismatched | Check signing key/cert matching per PKI procedure |
| `remote error: tls: handshake failure` | Cipher/protocol/client auth config | TLS/server logs and cluster compatibility |
| `EOF` or connection reset | Server crash / protocol mismatch | Pod logs, Service port/targetPort, runtime |
| `no endpoints available for service` | Pod NotReady/wrong selector | EndpointSlices/Pods/Deployment |
| `dial tcp: connect: connection refused` | Endpoint not listening on TLS port | Service/targetPort/process listener |
| `context deadline exceeded` | Network/timeout/slow handler | API/webhook latency, firewall, DNS |

### 25.5. Checking the Network Path from `kube-apiserver`

A Pod may be able to reach a Service while **`kube-apiserver`** cannot in a managed control plane. If Service/Endpoints/TLS are all valid yet calls still time out:

- Check provider firewalls/security groups/control-plane egress.
- Check CNI/NetworkPolicy semantics at the Service destination.
- Check routing from control plane to worker/pod CIDRs/Service network per provider docs.
- Check cloud-managed control plane constraints for webhook ports.
- Do not enable `hostNetwork` or expose the webhook API to the Internet to bypass policy without approval.

### 25.6. Do Not Intentionally Shut Down a Production Webhook to Test `Fail`

Running `kubectl scale deployment/policy-webhook --replicas=0` or altering a real TLS Secret can block API writes under `failurePolicy: Fail`. In this lesson, **do not perform outage injection**; rely on theoretical analysis and positive/negative dry-runs while the Service is healthy.

If you want to test fail-open/fail-closed in a staging environment with a runbook, schedule a dedicated game day with strict blast-radius controls.

### 25.7. Why Is Webhook Pod Status Alone Insufficient?

Pod Ready only tells you kubelet's readiness check passed. The following errors can still occur:

- Wrong CA bundle.
- Wrong server cert SAN.
- Incompatible `AdmissionReview` API version.
- TLS listener exists, yet `/validate` returns 404.
- JSON serializer returns a malformed `AdmissionReview`.
- Code denies the wrong resource/version.
- API server cannot route to the Service.
- Handler latency exceeds `timeoutSeconds`.

Therefore, **end-to-end server-side dry-run** and API server metrics/logs are needed to confirm the webhook is actually called and returns expected decisions.

---

## 26. Production Operations: HA, Bootstrap, and Avoiding Self-Blocking Recovery

### 26.1. Webhooks Are a Dependency of the API Write Path

With `failurePolicy: Fail`, matching requests require a validation result from the webhook. Thus, a webhook outage can turn into:

```text
Deployment rollout wants to create a new Pod
  ↓
API server calls validating webhook
  ↓
Webhook Service has no endpoints
  ↓
Pod CREATE is rejected
  ↓
ReplicaSet retries, Deployment rollout stalls
```

Consequences can be worse than a normal service outage: a broken webhook **can prevent objects needed to recover the webhook itself** from being created if `rules`/`namespaceSelector` scope is misconfigured.

### 26.2. Avoiding Self-Deadlock

Measures:

1. Run the webhook server in a dedicated platform-owned namespace.
2. For namespaced rules, exclude the webhook server's namespace from targets using reviewed selectors/policies.
3. Do not match control-plane resource types needed for recovery unless strictly required.
4. Do not intercept update requests for the webhook configuration/Secret/Service/Endpoints themselves without a recovery design.
5. Ensure `Deployment`, `Service`, `Secret`, and CA are ready **before** registering a fail-closed webhook.
6. Maintain a documented emergency disable/rollback path for **the specific configuration**.
7. Verify webhook Pods can restart/recreate even when the policy server itself is unavailable.
8. Test negative cases in staging, including objects missing fields and `DELETE`, before enforcing.
9. Record the webhook owner/on-call and source-of-truth location.
10. Do not assume `namespaceSelector` protects all cluster-scoped resources.

### 26.3. Multiple Replicas and Failure Domains

For production-critical webhooks, consider:

- At least two healthy replicas depending on scale/SLO.
- Pod anti-affinity or topology spread to avoid placing all replicas on one node/zone.
- Readiness checking real handler functionality, not just TCP.
- `PodDisruptionBudget` with realistic targets and actual capacity.
- Proper CPU/memory requests, and HPA if traffic and startup profile suit it.
- Graceful termination/draining to avoid resetting admission connections.
- Saturation monitoring when Kubernetes creates many Pods concurrently.
- Node priority/critical placement only when platform-approved.

**Two replicas are not enough** if both share the same bad certificate, the same crashing container image, or the same failed dependency. Check shared failure modes.

### 26.4. Readiness Should Reflect Real Operating Conditions

A TCP readiness probe:

```yaml
readinessProbe:
  tcpSocket:
    port: https
```

only proves the port is open. In production, the webhook can expose an HTTPS health endpoint reporting readiness, though:

- Do not use that response as a replacement for end-to-end API server TLS validation.
- Readiness should reflect that cert/key are loaded and the handler is ready.
- If readiness depends unnecessarily on the API server or an external dependency, there is a risk of dependency loops/outages.
- During cert rotation, probes and validation tests should catch CA/SAN mismatches.

### 26.5. Do Not Let Webhooks Perform Heavy Work

Admission requests are called synchronously in the API path; they are unsuitable for:

- Scanning full image bytes on every Pod CREATE.
- Provisioning cloud resources inline at request time.
- Calling databases without a latency budget.
- Running multi-minute integration tests.
- Performing data migrations.
- Sending notifications/outbox events that produce side effects.

You can precompute signatures/metadata and cache policy data; use CI supply-chain scanning, image admission metadata, or controller reconciliation for work after the object is created.

### 26.6. API Server Load and Batch Operations

Controllers can create many objects concurrently. Webhooks need:

- Bounded worker concurrency and queueing/backpressure.
- HTTP server deadlines.
- Avoiding redundant requests back to `kube-apiserver` from the webhook itself.
- Limiting memory allocation when parsing large `AdmissionReviews`.
- Sampled and redacted metrics and logs.
- Load testing matching burst rollouts.
- Client/server version compatibility.

Do not assume a Python demo server is suitable for production scale.

---

## 27. Rotating TLS Certificates and CAs Without Causing an Outage

### 27.1. Two Different Rotation Types

| Type | What Changes | What Needs Updating |
| --- | --- | --- |
| **Renew serving cert, keep CA** | New server cert/key signed by same CA | Webhook Secret/server reload; `caBundle` can remain |
| **Rotate CA** | CA trust anchor changes | Multi-step plan updating `caBundle` and serving cert chain |

With cert-manager/operators, a controller may execute these steps, yet the platform team still needs to understand failure modes and ensure GitOps does not overwrite injected CA bundles.

### 27.2. Renewing the Serving Certificate Under the Same CA

Procedure:

1. Verify the current CA is still valid and usable.
2. Issue a new certificate with valid SAN/`serverAuth` and appropriate lifetime.
3. Place the new cert/key into the managed Secret per policy.
4. Have the webhook server reload the certificate or rolling-restart/redeploy Pods.
5. Verify **every replica** is serving the new certificate (via platform-approved checks).
6. Run server-side dry-runs for valid/invalid Pods in a canary namespace.
7. Monitor x509/timeout/denial rates throughout the transition.

Do not swap cert/key out of sync: a Secret containing a new `tls.crt` with an old `tls.key` causes TLS startup/handshake failures.

### 27.3. Rotating the CA via Trust Overlap

A safe conceptual sequence:

```mermaid
sequenceDiagram
    participant P as Platform operator
    participant W as WebhookConfiguration
    participant S as Webhook serving Pods
    participant A as kube-apiserver
    P->>W: Update caBundle to trust old CA + new CA
    W-->>A: Admissionregistration update propagated
    P->>S: Roll serving cert to one signed by new CA
    S-->>A: TLS now validates against new trusted CA
    P->>A: Canary AdmissionReview / monitor errors
    P->>W: Once all replicas use new CA, remove old CA
```

Implementation details vary by cert-manager, managed platform, API server cache propagation, and controller ownership. Avoid removing the old CA **before** webhook Pods stop serving certificates signed by the old CA.

### 27.4. Why Not Update Both Simultaneously in One Step?

If you switch the serving cert to the new CA while the API server only trusts the old CA, you get `unknown authority`. Conversely, replacing `caBundle` with only the new CA while Pods still serve the old cert triggers the same error.

Trust overlap eliminates the mismatch window, provided you account for replica rolling updates, key caching, and propagation time.

### 27.5. Certificate Expiry Alerts

Track at a minimum:

- Serving cert `NotAfter`.
- CA cert expiration.
- Webhook certificate reload state.
- cert-manager `Certificate`/`CertificateRequest` conditions if used.
- `caBundle` mismatch/error counts.
- `x509: certificate has expired` errors.
- Endpoint readiness of the webhook Service.

Do not wait until the expiry date; with `failurePolicy: Fail`, by that point admission can stop serving matching requests.

### 27.6. CA Bundle Ownership Under GitOps

If cert-manager `cainjector` owns `caBundle` while Helm/GitOps keeps applying a placeholder or old CA, the controller can repeatedly fight over the field.

You need to:

- Explicitly designate the field owner.
- Use tool-standard injection annotations.
- Check templates/rendered configs before rollout.
- Avoid committing private keys.
- Configure drift detection so it does not forcibly revert a validly rotating CA.

### 27.7. Do Not Use Production CAs/Keys for Lab Exercises

A cluster's real CA is a PKI asset. All OpenSSL examples in this lesson are for sandboxes only; never copy production private signing keys, admin kubeconfigs, or webhook serving Secrets.

---

## 28. Security Review of the Webhook Server Itself

### 28.1. What Can a Webhook See?

`AdmissionReview.request.object` can contain:

- Pod environment variables, Secret references, image names.
- ConfigMap/Secret **object data** if webhook rules directly intercept those resources.
- Potentially sensitive metadata labels/annotations.
- User identity (`userInfo`) and operation details.
- Proprietary/CRD business payloads.

Thus, a webhook is not merely a "label checker"; it can become a **concentration point for sensitive data** if rule scopes are broad.

### 28.2. Do Not Log Raw AdmissionReviews

Avoid:

```python
# DO NOT use on production requests
print(request_body)
```

or shipping full JSON payloads to a tracing vendor lacking a data protection agreement.

Instead, log minimal fields:

```text
policy_name, operation, resource, namespace,
decision, reason_code, duration_ms,
request_uid (per retention/trace policy)
```

Never log Secret `data`, bearer tokens, private keys, or full object bodies.

### 28.3. Protect the Webhook Endpoint

- Use TLS with accurate server identity.
- Never expose a ClusterIP webhook on a public Ingress.
- Isolate namespaces/node pools when needed.
- Use NetworkPolicy/cluster firewalls to restrict ingress to required sources per CNI/control-plane architecture.
- Set `automountServiceAccountToken: false` if the webhook does not need the Kubernetes API.
- If API access is needed, grant a dedicated ServiceAccount with least-privilege RBAC.
- Run non-root, read-only rootfs, drop capabilities, seccomp RuntimeDefault, and resource limits.
- Use approved/signed images only; scan for vulnerabilities.
- Restrict permissions to `get` Secrets and `exec` into webhook Pods.
- Harden availability and maintain alerting.

### 28.4. Two-Way Webhook Trust Boundary

**API server verifies the webhook:** via server certificate, CA bundle, and hostname/SAN.

**Webhook verifies request origin:** is not guaranteed automatically just because it receives JSON containing `userInfo`. If the endpoint is reachable by outsiders, they can send forged `AdmissionReviews`.

Verify control-plane network isolation and platform-supported client authentication/proxy mechanisms; do not assume mTLS client certificates from `kube-apiserver` exist in every deployment.

### 28.5. DoS Attacks via Admission

If a webhook parses huge inputs or makes slow external service calls per input, an attacker authorized to create objects can:

- Cause webhook CPU/memory exhaustion.
- Flood requests making the API server wait.
- Trigger controller retry storms.
- Cause fail-closed policies to block other valid workloads.

Use request size limits, timeouts, concurrency limits, input validation, rate limits, resource quotas, and capacity planning.

### 28.6. Denial Messages Are Part of the User Interface

Do not include internal endpoint passwords, certificates, private keys, or full application specs in `status.message`. A message only needs to state the policy failure and remediation.

Example:

```text
policy allowed-image-registry:
container "worker" must use an image from an approved registry
```

Avoid exposing credential sources or dumping objects in responses to users who do not need to see them.

### 28.7. Do Not Treat Webhooks as Unbypassable by Cluster Admins

A principal permitted to edit `ValidatingWebhookConfiguration`, Namespace selectors, or admission controllers can alter enforcement scope. Webhooks are not an absolute security boundary against a **cluster administrator**.

Protect update permissions on admission policies, audit changes, and maintain independent controls when needed, especially in multi-tenant clusters.

---

## 29. Troubleshooting: Distinguishing Rule Misses, TLS, Network, and Policy Denials

### 29.1. Ordered Troubleshooting Flow

```mermaid
flowchart TD
    START["API create/update failed or webhook did not run"] --> RBAC{"Does caller have valid RBAC?"}
    RBAC -->|No| AUTH["Fix role/binding per least privilege"]
    RBAC -->|Yes| MATCH{"Do rules/selectors/CEL match?"}
    MATCH -->|No| FILTER["Check operation/group/version/resource/scope/namespace/object labels"]
    MATCH -->|Yes| NET{"Does webhook Service have endpoints and apiserver reachability?"}
    NET -->|No| ENDPOINT["Check Service selector, Pod Ready, CNI, routing, firewall"]
    NET -->|Yes| TLS{"Are TLS trust and SAN valid?"}
    TLS -->|No| PKI["Check caBundle, issuer chain, SAN, expiry, cert/key"]
    TLS -->|Yes| RESP{"Did webhook return AdmissionReview on time?"}
    RESP -->|No| SERVER["Check handler, API version, UID, timeouts, errors"]
    RESP -->|Yes| POLICY{"Webhook allowed?"}
    POLICY -->|false| DENY["Policy denial: fix object/rule with approval"]
    POLICY -->|true| NEXT["Check other admission, API validation, and controller/runtime"]
```

### 29.2. Symptom Table

| Symptom | Likely Cause | First Check |
| --- | --- | --- |
| Pod missing label still gets created | Namespace mismatch, wrong operation/resource, fail-open | `rules`, `namespaceSelector`, `failurePolicy`, lab test |
| Webhook misses Deployment UPDATE | Only registered for `CREATE pods` | `rules.apiGroups/resources/operations` |
| `namespaceSelector` appears not to filter Nodes | Nodes are cluster-scoped, have no namespace | `scope`, rules and selectors matching resource kind |
| CREATE missing label is skipped | `objectSelector` requires that exact label | Remove unsafe `objectSelector`, validate inside handler |
| API reports `no endpoints available` | Wrong Service selector/Pods NotReady | EndpointSlice, Pods, readiness |
| API reports connection refused | Wrong listener/targetPort | Service, container logs, listener |
| API reports context deadline exceeded | Slow network or handler | Timeout, control-plane routing, webhook CPU |
| API reports x509 unknown authority | Wrong `caBundle` or different cert chain | Fingerprints, issuer |
| API reports x509 hostname mismatch | SAN does not match Service host | Certificate SAN |
| API reports cert expired | Cert/CA expired | NotAfter, renewal controller |
| Webhook returns 404 | Wrong `clientConfig.service.path` | Handler routes, Service path |
| Webhook reports unsupported AdmissionReview | API version mismatch | `admissionReviewVersions`, server serializer |
| Webhook returns malformed response | Missing uid/allowed, wrong content-type/body | Log safe protocol errors |
| `allowed=false` even with `failurePolicy=Ignore` | Valid denial, not a call failure | Fix object/policy; do not rely on Ignore |
| Mutating patch creates duplicate sidecar | Non-idempotent / reinvocation | Patch logic, `reinvocationPolicy` |
| Update using new API version bypasses policy | `matchPolicy: Exact`, rules on old version | `Equivalent`, API conversion tests |
| CEL matchCondition reports error | Null object/missing label/syntax/version | CEL guards, `failurePolicy` |
| Server-side dry-run rejected | Incompatible `sideEffects` or policy denial | `sideEffects`, `AdmissionReview.dryRun` |
| Webhook ignores rotated Secret | Process caches old TLS cert/key | Reload/rollout Pods |
| One replica works, another fails | Stale cert/ConfigMap/rollout | Compare serving cert and readiness per Pod |
| Policy changed, requests still hit old rules | Admissionregistration cache/rollout | Check live object, propagation/metrics |
| Webhook stops system namespaces creating Pods | Rules/selectors too broad, fail-closed | Emergency scoped rollback per runbook |
| HPA cannot scale Pods due to webhook | Pod CREATE denied by admission | ReplicaSet events, webhook denial |
| Admission passes, yet Pod stays Pending | Scheduler/volume/image errors | Pod Events, scheduler/kubelet |
| `kubectl get pods` is not intercepted by webhook | GET does not pass through admission webhooks | Expected behavior |

### 29.3. Read-Only Diagnostic Commands

```bash
kubectl config current-context

kubectl get validatingwebhookconfigurations

kubectl get mutatingwebhookconfigurations

kubectl get validatingwebhookconfiguration \
  WEBHOOK_CONFIGURATION_NAME -o yaml

kubectl -n WEBHOOK_NAMESPACE get service WEBHOOK_SERVICE -o wide

kubectl -n WEBHOOK_NAMESPACE get endpointslices \
  -l kubernetes.io/service-name=WEBHOOK_SERVICE

kubectl -n WEBHOOK_NAMESPACE get pods -o wide

kubectl -n WEBHOOK_NAMESPACE get events \
  --sort-by=.lastTimestamp
```

Replace placeholders with verified names. Do not use `kubectl logs` to print raw `AdmissionReview` requests if the webhook application logs Secrets; constrain/enable redaction first.

### 29.4. Reading `Forbidden` Errors Accurately

A Pod create can be rejected because:

- Caller lacks RBAC `create pods`.
- Admission webhook returned `allowed=false`.
- Pod Security Restricted rejected it.
- ResourceQuota/LimitRange.
- Built-in API schema/validation.
- Controller creating the Pod lacked authz or violated policy.

Read the **full error message and Events**. Do not try granting `cluster-admin` when a validation policy requires a valid label or registry.

### 29.5. Diagnosing a Webhook Not Being Called

Checklist:

```text
[ ] Correct resource group? "" vs apps vs batch?
[ ] API version matches Exact/Equivalent?
[ ] operations includes required CREATE/UPDATE/DELETE/CONNECT?
[ ] resources includes exact subresource?
[ ] scope matches Namespaced/Cluster?
[ ] Namespace has labels matching namespaceSelector?
[ ] Object old/new has labels matching objectSelector?
[ ] CEL matchConditions are all true, no errors?
[ ] Live webhook configuration received by API server?
[ ] Not intentionally excluding webhook server namespace?
```

If still unclear, compare request kind/resource/operation from **redacted** audit/AdmissionReview records against the webhook registration. Do not expand rules to cluster-wide wildcards just for easier observation.

---

## 30. Operational Scenarios and Right Choices

### 30.1. Scenario A — CA Bundle Out of Sync After Cert Rotation

**Symptom:** Webhook Pods are Ready, yet Deployments in a namespace cannot create Pods; API reports unknown authority.

**Cause:** New serving cert is signed by CA B, while `caBundle` only contains CA A.

**Action:** Platform owner verifies the trust chain, uses CA overlap per runbook, and updates injection/rollout in a controlled manner. Do not disable TLS or insert unrelated CAs into the bundle.

### 30.2. Scenario B — Webhook Service Renamed

**Symptom:** Helm upgrade renames the Service, while `clientConfig.service.name` still points to the old name.

**Cause:** API server finds no valid endpoint; `failurePolicy: Fail` blocks requests.

**Action:** Inspect rendered manifests, Service/EndpointSlices, and API registration. Roll out Service/cert/SAN and registration changes in a verifiable order.

### 30.3. Scenario C — Pod Policy Misses Deployment Update

**Symptom:** User changes a Deployment image violating policy, API update passes, then rollout Pods are rejected.

**Cause:** Webhook only matches `CREATE pods`; Deployment template `UPDATE` does not match.

**Action:** Validate workload templates on Deployment/Job/StatefulSet/CronJob when fail-fast UX is needed, while retaining Pod-level controls.

### 30.4. Scenario D — ObjectSelector Skips Non-Compliant Objects

**Symptom:** Policy requires Pods to have `security.example.com/checked=true`; a Pod without the label gets created.

**Cause:** `objectSelector` is opt-in; Pods lacking the label never invoke the webhook.

**Action:** Remove the selector conditioned on the mandatory requirement itself, or use an admin-controlled `namespaceSelector` and validate the label inside the webhook.

### 30.5. Scenario E — NamespaceSelector Fails to Protect Cluster Resources

**Symptom:** Wildcard webhook intercepts Node or ClusterRole updates even though it was intended only for namespace `team-a`.

**Cause:** `namespaceSelector` has no namespace meaning for many cluster-scoped resources.

**Action:** Constrain `rules.scope: Namespaced`, specify exact `resources`/`apiGroups`, and add `matchConditions` if needed. Never use wildcard scope.

### 30.6. Scenario F — Dry-Run Blocked Due to `sideEffects`

**Symptom:** `kubectl apply --dry-run=server` fails because the webhook is not declared dry-run-safe.

**Cause:** `sideEffects` is incompatible with dry-run or the webhook creates side effects.

**Action:** Decouple side effects from the admission path; fix the implementation and declare `sideEffects` truthfully rather than faking `None` while still executing external mutations.

### 30.7. Scenario G — Validating Webhook Returns HTTP 403 Instead of AdmissionReview Denial

**Symptom:** API server receives HTTP 403 from the webhook server; clients do not see a clear policy message.

**Cause:** Server confused HTTP transport status with `AdmissionReview.response.allowed=false`.

**Action:** Return HTTP 200 with an `AdmissionReview` response carrying the matching UID and `allowed=false`/`status` on policy denial; reserve HTTP errors for transport/protocol failures.

### 30.8. Scenario H — Mutation Adds Duplicate Sidecars

**Symptom:** Pod template ends up with two containers of the same name or duplicate proxy sidecars after several mutators.

**Cause:** Non-idempotent mutating logic, reinvocation, or concurrent mutation conflicts.

**Action:** Detect existing containers, patch only when needed, verify schemas, and test multiple webhook orderings. Do not rely on fixed order.

### 30.9. Scenario I — FailurePolicy Ignore Enables Rollouts at the Cost of Policy

**Symptom:** Webhook Service is unavailable, yet Pods with invalid images are accepted.

**Cause:** `failurePolicy: Ignore` skips **call errors**.

**Action:** If image policy is mandatory, use fail-closed with HA/monitoring and recovery plans, or equivalent core/native policies; do not ignore admission availability risks.

### 30.10. Scenario J — FailurePolicy Fail Creates a Self-Locking Loop

**Symptom:** Webhook Pods are lost; controllers cannot create replacement Pods because the webhook intercepts its own namespace.

**Cause:** Self-dependency between the webhook workload and admission match scope.

**Action:** Use an emergency runbook executed by a platform admin to restore the config/Service with minimal blast radius; design exclusions for the server namespace and essential recovery resources from the outset.

### 30.11. Scenario K — Webhook Slow Due to Cloud API Queries

**Symptom:** HPA scale-out creates Pods very slowly; webhook p99 latency nears timeout.

**Cause:** Handler depends on external network/registry calls.

**Action:** Cache policies, precompute metadata, limit dependencies and timeouts, and consider native `ValidatingAdmissionPolicy` for simple policies.

### 30.12. Scenario L — Client Only Sees "Internal error"

**Symptom:** Users cannot tell why admission failed.

**Cause:** Malformed `AdmissionReview`, wrong `uid`, response serialization failure, or handler 500.

**Action:** Check protocol handling and redacted error logs, return actionable `status.message` on denials; never print full objects containing Secrets.

### 30.13. Scenario M — Certificate Has Right CN but Missing SAN

**Symptom:** TLS x509 hostname error despite CN matching the Service name.

**Cause:** Modern TLS hostname verification requires a matching SAN.

**Action:** Issue the serving certificate with DNS SAN `service.namespace.svc`; do not rely on CN-only trust assumptions.

### 30.14. Scenario N — Namespace Label Changed Unintentionally

**Symptom:** A production namespace suddenly enters target scope; API writes slow down or get denied.

**Cause:** An actor/automation modified the opt-in namespace label.

**Action:** Audit Namespace label changes and protect permissions to update Namespace/PSA labels; revert via approved scope rollback. Do not blindly change `failurePolicy` when the root cause is namespace selection.

### 30.15. Scenario O — Public Webhook Endpoint Receives Spoofed Requests

**Symptom:** Webhook server receives `AdmissionReview` JSON from external clients.

**Cause:** Endpoint lacks network isolation/source authentication.

**Action:** Use a private Service, network firewall, and mTLS/client authentication where supported; never trust `request.userInfo` from arbitrary HTTP callers.

### 30.16. Scenario P — New CRD Version No Longer Protected by Policy

**Symptom:** CRD object `CREATE` via v2 is no longer caught by the webhook.

**Cause:** Rules match `v1` with `Exact`, API group/version changed, and conversion tests were missing.

**Action:** Review served versions, choose `Equivalent` when supported by the API or explicitly add versions, and test `requestKind`/`kind` after conversion.

---

## 31. Exercises and Self-Assessment Questions

### Exercise 1 — At Which Stage Does Admission Run?

**Question:** Does an admission webhook run before or after RBAC?

**Answer:** Dynamic admission normally runs **after authentication and authorization** on the API write/connect path. A user rejected by RBAC is not "granted permission" by a webhook returning `allowed: true`.

### Exercise 2 — Are GETs Blocked by a Validating Webhook?

**Answer:** Not for ordinary `GET/LIST/WATCH`. Admission webhooks are not read filters for all API requests.

### Exercise 3 — Mutating vs. Validating?

**Answer:** Mutating can return a JSONPatch to modify the object; validating allows/denies. The mutating phase runs before the validating phase in the conceptual admission flow.

### Exercise 4 — Is the UID in `AdmissionReview` the Pod UID?

**Answer:** No. `request.uid` is the correlation ID of the admission request; the response must return the exact same `uid`.

### Exercise 5 — HTTP 200 and `allowed=false`?

**Answer:** The webhook protocol call succeeded, yet **policy denied** admission; HTTP 200 does not mean the object was created.

### Exercise 6 — HTTP 500 and `failurePolicy: Ignore`?

**Answer:** The API server may treat this as a call failure and skip the webhook under `Ignore`, though other checks still apply. Do not use `Ignore` as the sole security enforcement.

### Exercise 7 — Does `failurePolicy: Ignore` Skip Valid Denials?

**Answer:** No. `allowed=false` is a policy decision, not a transport error.

### Exercise 8 — Does a 3-Second Timeout Guarantee a Pod Is Ready in 3 Seconds?

**Answer:** No. It bounds waiting for the webhook call; scheduling/image pull/readiness occur in separate stages.

### Exercise 9 — Service `port` vs. `targetPort`

```yaml
service:
  port: 443
```

and:

```yaml
ports:
  - port: 443
    targetPort: 8443
```

**Answer:** The API server calls Service port 443; the Service forwards traffic to Pod listener 8443 via the dataplane.

### Exercise 10 — Which Certificate SAN Is Required?

The Service is `policy-webhook` in `admission-webhook-system`.

**Answer:** Must have a matching DNS SAN, typically `policy-webhook.admission-webhook-system.svc`; do not rely on CN alone.

### Exercise 11 — What Does `caBundle` Contain?

**Answer:** Base64-encoded bytes of CA PEM certificate(s) per API serialization; never contains a private signing key.

### Exercise 12 — Can `kube-root-ca.crt` Serve as Every Webhook's CA?

**Answer:** Not by default; the Kubernetes API server CA and webhook serving CA can be different.

### Exercise 13 — Right CA, Yet x509 Hostname Mismatch?

**Answer:** The cert chain is trusted, but the SAN lacks the expected hostname. Re-issue the serving cert with the right SAN.

### Exercise 14 — Server Pod Ready, Yet Webhook Returns 404?

**Answer:** Check `clientConfig.service.path` and HTTP handler routes; ports/probes can be Ready even if the API path is wrong.

### Exercise 15 — Is `rules.operations: ["PATCH"]` Valid?

**Answer:** No. Admission webhook operations use `CREATE`, `UPDATE`, `DELETE`, `CONNECT`, or wildcard; API patches are normally seen by admission as `UPDATE`.

### Exercise 16 — Does `apiGroups: [""]` Catch Deployments?

**Answer:** No. Deployments belong to group `apps`, typically version `v1`.

### Exercise 17 — Does a Policy Matching Pod CREATE Catch Deployment UPDATE?

**Answer:** Not directly. The controller may create new Pods afterward, but the Deployment update request itself does not match `CREATE pods`.

### Exercise 18 — Does `resources: ["pods"]` Automatically Catch `pods/exec`?

**Answer:** No. Subresource matching must be configured per API rule semantics; they are not included by default.

### Exercise 19 — Does `namespaceSelector` Inspect Pod Labels or Namespace Labels?

**Answer:** Namespace labels for namespaced resources.

### Exercise 20 — Does `objectSelector` Inspect Namespace Labels or Object Labels?

**Answer:** Object labels; on update/delete, old/new object matching must be understood.

### Exercise 21 — Is It Safe to Validate Only Pods with `verified=true`?

**Answer:** No if Pod creators can omit the label; an opt-in `objectSelector` lets policies skip the very Pods needing rejection.

### Exercise 22 — Does `namespaceSelector` Filter Nodes by Namespace?

**Answer:** Nodes are cluster-scoped and have no namespace. Design appropriate rules/scope rather than relying on `namespaceSelector` for Node protection.

### Exercise 23 — How Do `matchPolicy: Exact` and `Equivalent` Differ?

**Answer:** `Exact` matches only the exact API version/resource in the rule; `Equivalent` can match/convert equivalent served versions per Kubernetes semantics.

### Exercise 24 — When Does `requestKind` Differ from `kind`?

**Answer:** They can differ when the API server converts an equivalent request version so the webhook receives the version it registered.

### Exercise 25 — CEL `matchCondition` False vs. Error?

**Answer:** False skips the webhook; when none are false and an error occurs, `failurePolicy` governs handling; all true calls the webhook if other filters match.

### Exercise 26 — Can a `matchCondition` Call an External API?

**Answer:** No. CEL cannot perform arbitrary HTTP/network requests.

### Exercise 27 — What Does `sideEffects: None` Mean?

**Answer:** The webhook commits to producing no side effects outside admission state; appropriate for pure validation/mutation.

### Exercise 28 — What Is `NoneOnDryRun` For?

**Answer:** The webhook may have side effects on normal requests yet guarantees none during dry-run; must honor the contract accurately.

### Exercise 29 — Why Must a Mutating Webhook Be Idempotent?

**Answer:** Reinvocation/retries and other mutators can trigger repeat calls; patches must not duplicate sidecars or infinitely alter objects.

### Exercise 30 — During CA Rotation, Update Bundle or Cert First?

**Answer:** When changing CAs, normally add the new CA to the trust bundle alongside the old CA **first**, then switch the server cert, and finally remove the old CA after verifying all replicas.

### Exercise 31 — Do Two Replicas Mean Webhook HA?

**Answer:** No. If sharing a bad cert, crashing image, single-node placement, or failed downstream dependency, both can fail together. Failure-domain spread, monitoring, and recovery are needed.

### Exercise 32 — Webhook Service Has Endpoints, Yet API Server Times Out?

**Answer:** Check network path/control-plane routing/firewall, listener, DNS, TLS handshake, and handler latency. Pod-to-Pod `curl` success does not prove API server reachability.

### Exercise 33 — Why Shouldn't a Webhook Run in a Namespace Enforced by Itself?

**Answer:** If fail-closed and the server is unavailable, Pod replacement/repair in that namespace can be blocked, creating a self-deadlock.

### Exercise 34 — TLS Certificate Secret Changed, Yet Errors Persist?

**Answer:** The server may not have reloaded cert/key; perform a controlled rollout/reload and verify the certificate on every replica.

### Exercise 35 — Does `kubectl apply --dry-run=server` Run Containers?

**Answer:** No. It evaluates API/admission without running real workloads.

### Exercise 36 — Should Security-Critical Policies Always Use `Ignore` to Avoid Outages?

**Answer:** No. `Ignore` can skip enforcement during webhook call failures. Consider `Fail` + HA + narrow scope + recovery paths, or native policies.

### Exercise 37 — Can a Validating Webhook Reject an Object After a Mutating Webhook Added a Label?

**Answer:** Yes. Mutating only modifies the object; validating can still deny per another policy.

### Exercise 38 — Can a Webhook Trust Every `userInfo` in JSON from the Public Internet?

**Answer:** No. HTTP callers can forge `AdmissionReviews` if the endpoint is public; enforce network/trust protection and do not expose publicly.

### Exercise 39 — Can `roleRef`/RBAC Be Bypassed by a Webhook?

**Answer:** Admission webhooks do not bypass RBAC. If the caller lacks permission to modify the object, an admission allow grants no extra privilege.

### Exercise 40 — Delete the Service or Configuration First When Cleaning Up the Sandbox?

**Answer:** Remove the created **`ValidatingWebhookConfiguration`** first, then Pods/Service/Secrets/namespaces, to avoid leaving a fail-closed webhook registered against a deleted Service.

---

## 32. Pre-Production Webhook Review Checklist

### 32.1. Schema and Matching

| Item | Mandatory Question |
| --- | --- |
| Owner | Who owns the webhook code, configuration, and PKI? |
| Purpose | Which specific policy requires a webhook instead of built-in/CEL? |
| Webhook type | Mutating or validating; any unintended mutations? |
| Resource | Are API groups, versions, resources, and subresources right? |
| Operations | Only strictly necessary CREATE/UPDATE/DELETE/CONNECT? |
| Scope | `Namespaced` or `Cluster`, any accidental wildcards? |
| NamespaceSelector | Admin-controlled labels, opt-in/ring rollout scope? |
| ObjectSelector | Can users bypass by omitting labels? |
| MatchConditions | CEL guards/null safety; `failurePolicy` on evaluation error? |
| MatchPolicy | `Equivalent` conversion tested across served API versions? |
| Review protocol | `admissionReviewVersions`, UID, allowed/status/patch right? |
| Idempotency | Does mutator reinvocation produce duplicate patches? |
| Admission built-ins | Are PSA/ResourceQuota/LimitRange/native policies already sufficient? |
| Backward compatibility | CRD/schema/platform versions during upgrades? |

### 32.2. TLS and Network

```text
[ ] Service name/namespace/path/port accurate with clear owner
[ ] Service port ↔ Pod targetPort ↔ TLS listener aligned
[ ] EndpointSlices reflect actual Pod readiness
[ ] kube-apiserver has route/firewall reachability to webhook
[ ] TLS certificate has DNS SAN matching expected Service hostname
[ ] Certificate chain signed by right CA in caBundle
[ ] Private keys only in protected Secret/PKI; never in Git
[ ] caBundle injection/field ownership clear (cert-manager/GitOps)
[ ] Cert/key reload or controlled restart after rotation
[ ] CA rotation includes overlap and canary verification
[ ] Serving cert/CA expiry alerts configured ahead of expiration
[ ] No public webhook endpoint without security design
[ ] No insecure TLS bypasses used
```

### 32.3. Availability and Performance

```text
[ ] Clear rationale for failurePolicy (Fail vs Ignore)
[ ] timeoutSeconds aligned with API write latency/SLO
[ ] HA replicas and failure-domain spreading in place
[ ] Real readiness checks, graceful termination, PDB if suitable
[ ] Webhook namespace/recovery resources properly excluded
[ ] No dependency loops with API server/Secrets/Endpoints
[ ] External dependencies have timeouts/cache/circuit breakers
[ ] Server enforces concurrency/request size limits
[ ] Monitoring in place for admission duration/denials/errors
[ ] Load tests conducted for burst Pod/Deployment creation
[ ] Emergency rollback tied to exact config/owner
[ ] Rollout strategy and progressive namespace opt-in defined
```

### 32.4. Security and Data

```text
[ ] Accepts AdmissionReview only via approved network/trust path
[ ] Never logs raw objects, Secret data, bearer tokens, or private keys
[ ] Handler validates kind/resource/operation as needed
[ ] Input size, JSON parser, and unexpected null values handled
[ ] Webhook Pod non-root, no privileged/hostPath, drop capabilities
[ ] Webhook ServiceAccount lacks broad RBAC unless needed
[ ] Token automount disabled when server does not call Kubernetes API
[ ] Auditing enabled for webhook configuration and namespace label changes
[ ] Security review conducted for policy bypass cases
[ ] Native authorization/RBAC remains independently designed
```

### 32.5. Before Each Rollout Ring

```text
1. Verify context and cluster-scoped registration permissions
2. Initialize TLS/Service/healthy Pods first
3. Verify rendered webhook config, CA, SANs, and selectors
4. Use a platform-owned canary namespace
5. Test valid Pod with server-side dry-run
6. Test invalid Pod with server-side dry-run (expect deny)
7. Test out-of-scope namespace (not blocked by this policy)
8. Test API versions/UPDATE/DELETE/subresources per contract
9. Monitor availability, latency, errors, audit, and Events
10. Expand namespace rings per change approval
11. Verify self-recovery and cleanup/change rollback paths
12. Document cert rotation and incident response playbooks
```

---

## 33. Cleaning Up Lab B in the Sandbox Cluster

> **Strict order is mandatory to avoid self-blocking:** Delete the registered webhook configuration first, then delete namespaces and the webhook Service. Perform only on an **isolated cluster you own**; never delete any other validating/mutating webhook.

### 33.1. Verify Context

```bash
kubectl config current-context

kubectl get validatingwebhookconfiguration \
  validate-pod-label.admission.example.com

kubectl -n admission-webhook-system get deployment,service,secret,configmap

kubectl -n admission-target-lab get pods
```

Ensure exact names/ownership. If the configuration does not exist, never run wildcard deletions.

### 33.2. Remove Only the Lab Webhook Configuration

```bash
kubectl delete validatingwebhookconfiguration \
  validate-pod-label.admission.example.com \
  --ignore-not-found
```

Once the API server no longer has that webhook registered, it stops calling the lab Service when creating Pods in the target namespace. Allow time for registration updates to propagate if operating multiple API servers.

### 33.3. Delete Test Pod, Then Dedicated Namespaces

If the namespaces belong entirely to the lab and hold no other users' resources:

```bash
kubectl -n admission-target-lab delete pod admission-valid \
  --ignore-not-found

kubectl delete namespace admission-target-lab

kubectl delete namespace admission-webhook-system
```

If a namespace contains other resources that must be kept, **do not** delete the namespace. Delete only the exact Service/Deployment/ConfigMap/Secret/Pods you created per resource ownership.

Do not delete similarly named certificates or Secrets belonging to platform policies in other namespaces.

### 33.4. Handling Lab Private Keys

Local practice files:

```text
ca.key
ca.crt
ca.srl
tls.key
tls.csr
tls.crt
server.ext
```

are for lab PKI only. Never commit them to a source repository, upload them to chat/tickets, or reuse them as a production CA.

Dispose of/delete the files according to your workstation and team's data policy. Do not run recursive shell deletions targeting unverified directories.

### 33.5. Do Not Mistake Cleanup for Production Rollback

In production:

- Webhook registrations may be managed by Helm/cert-manager/GitOps/operators.
- Deleting live configurations can cause GitOps to recreate them.
- Deleting a fail-closed webhook weakens security enforcement.
- Deleting the server Namespace can impact multiple controllers.
- Recreating Services/TLS can alter admission latency/availability.
- Rollbacks must follow change/incident authority, with auditing and post-change policy coverage validation.

Lab cleanup applies only to resources **created by this exercise in a sandbox cluster**.

---

## 34. Summary, Quick Reference, and References

### 34.1. Summary Table

| Attribute | Function | Common Pitfall |
| --- | --- | --- |
| `MutatingWebhookConfiguration` | Modifies objects via patches | Non-idempotent/duplicate patches |
| `ValidatingWebhookConfiguration` | Allows/denies admission | Fail-closed causes outage if webhook dies |
| `AdmissionReview.request.uid` | Correlates request and response | Returning wrong UID or omitting it |
| `AdmissionReview.response.allowed` | Policy decision | Confusing HTTP 200 with `allowed=true` |
| `clientConfig.service` | Service DNS/port/path | Wrong Service selector/endpoints/targetPort |
| `clientConfig.caBundle` | Trusted CA for TLS | Holds wrong CA for serving cert, overwritten on rotation |
| TLS SAN | Verifies webhook server hostname | Right CN but missing SAN |
| `clientConfig.url` | HTTPS endpoint outside Service ref | Unchecked reachability/trust path |
| `rules.operations` | CREATE/UPDATE/DELETE/CONNECT | Using `PATCH` or overly broad wildcard |
| `rules.apiGroups/apiVersions` | API group/version matching | Confusing core group with `apps`; missing new versions |
| `rules.resources` | Resource/subresource matching | Forgetting Pods/Deployments are separate requests |
| `rules.scope` | `Namespaced` or `Cluster` | Letting wildcard catch Nodes/ClusterRoles |
| `namespaceSelector` | Namespace labels | Believing it filters all cluster-scoped resources |
| `objectSelector` | Object labels | Users omit labels to skip policy |
| `matchConditions` | CEL deciding whether to call webhook | Null/error bugs and `failurePolicy` interaction |
| `matchPolicy` | `Exact` vs `Equivalent` version matching | Newer API versions slip past |
| `failurePolicy` | `Fail`/`Ignore` on call error | Thinking `Ignore` skips explicit policy denials |
| `timeoutSeconds` | Per-invocation timeout | Waiting too long on write path |
| `sideEffects` | Dry-run behavior commitment | Declaring `None` while still causing external effects |
| `reinvocationPolicy` | Allows reinvoking mutating webhook | Duplicate sidecars/patches |
| Namespace canary | Limits blast radius | Users allowed to edit namespace labels themselves |
| Certificate rotation | Preserves chain of trust | Dropping old CA before updating all replicas |
| Pod Security/RBAC | Complementary control layers | Treating webhooks as replacing all security controls |

### 34.2. Decision Flow

```mermaid
flowchart TB
    START["Need policy for API writes?"] --> S{"Are built-in PSA/Quota/LimitRange or native CEL sufficient?"}
    S -->|Yes| NATIVE["Prefer native mechanisms, fewer dependencies"]
    S -->|No| T{"Need to mutate or validate?"}
    T -->|Mutate| M["MutatingWebhookConfiguration + idempotent JSONPatch"]
    T -->|Validate| V["ValidatingWebhookConfiguration + allowed/denied"]
    M --> TLS["TLS: Service, SAN, CA bundle, cert rotation"]
    V --> TLS
    TLS --> SCOPE["Scope: rules + selectors + matchConditions"]
    SCOPE --> FAIL["failurePolicy, timeout, sideEffects, HA/recovery"]
    FAIL --> CANARY["Canary namespace + dry-run positive/negative tests"]
    CANARY --> MONITOR["Monitoring + progressive rollout + rollback"]
```

### 34.3. Six Core Principles

1. **Admission webhooks are part of the write/connect API path**; they do not replace RBAC and do not automatically inspect `GET/LIST/WATCH`.
2. **Mutating modifies objects; validating accepts or rejects**. Responses must be valid `AdmissionReviews` with the UID matching the request.
3. **`kube-apiserver` is the TLS client of the webhook Service**: Pod serving cert/key must have the right SAN, `caBundle` must hold the trusted CA, the Service must have endpoints, and the control plane must have reachability.
4. **Scope must be explicit** via `operations/apiGroups/apiVersions/resources/scope`, then refined with `namespaceSelector`, `objectSelector`, `matchConditions`, and `matchPolicy`. Self-controlled labels are not a security enforcement boundary.
5. **`failurePolicy` governs call errors**, never overriding `allowed=false`; choose `Fail`/`Ignore` alongside HA, timeouts, recovery, and threat model.
6. **Never let a webhook block the very actions needed to rescue the webhook**. Bootstrap server/TLS before registration, exclude the server namespace and critical recovery resources, use canaries, and test end-to-end before expanding.

**Conclusion:** A well-designed admission webhook is far more than an `if` statement allowing or rejecting an object. It is a component with authority over Kubernetes API writes, requiring **proper TLS identity**, **accurate target scope**, **valid `AdmissionReview` protocol handling**, **intentional failure/timeout behavior**, and **safe operations/rollback processes**. Only when combined with RBAC, Pod Security, and observability does a webhook protect cluster desired state without becoming a greater failure point than the risk it aims to block.

### Official References

- [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/) — Mutating/validating webhooks, matching, selectors, TLS, failure/side effects, and best practices.
- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) — Position of admission in Kubernetes API processing.
- [Kubernetes — Admission Webhook Good Practices](https://kubernetes.io/docs/concepts/cluster-administration/admission-webhooks-good-practices/) — Availability, idempotency, latency, loops, and security review.
- [Kubernetes — Admissionregistration API Reference](https://kubernetes.io/docs/reference/kubernetes-api/extend-resources/validating-webhook-configuration-v1/) — `ValidatingWebhookConfiguration` schema.
- [Kubernetes — MutatingWebhookConfiguration API Reference](https://kubernetes.io/docs/reference/kubernetes-api/extend-resources/mutating-webhook-configuration-v1/) — `MutatingWebhookConfiguration` schema.
- [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/) — CEL native admission policy.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — Namespace Pod Security modes.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/restricted pod controls.
- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/) — Services, endpoint resolution, and network paths.
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) — Backend discovery/readiness.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Authorization and permissions to edit webhook configurations.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — API request tracing and audit policy.
- [Kubernetes — Certificates](https://kubernetes.io/docs/concepts/cluster-administration/certificates/) — Certificate management fundamentals.
- [cert-manager Documentation](https://cert-manager.io/docs/) — Certificate controllers, renewals, and CA injection when using cert-manager.
- [RFC 5280 — X.509 PKI](https://www.rfc-editor.org/rfc/rfc5280) — Certificate chains, identities, constraints.
- [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902) — `JSONPatch` of mutating admission responses.
