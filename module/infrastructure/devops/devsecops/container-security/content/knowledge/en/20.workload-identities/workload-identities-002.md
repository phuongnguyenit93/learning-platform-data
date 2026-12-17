# ServiceAccounts and Tokens Issued to Pods

A Pod running a payment application may be built from a signed image, thoroughly CVE-scanned, run as non-root, drop Linux capabilities, and communicate solely through a NetworkPolicy. However, if the container receives a **ServiceAccount token** with permissions to list Secrets, create Pods, or modify Deployments, a remote code execution (RCE) vulnerability in the application itself can become a Kubernetes API access path reaching far beyond a single Pod. Conversely, an application that has no need to call the Kubernetes API yet automatically receives a token now has an unnecessary **bearer credential** to defend.

This lesson belongs to the **Workload Identities** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module. The module builds container security thinking across the build, distribution, and workload runtime lifecycle, covering vulnerability management, SBOMs, registries, Linux privilege reduction, Secrets, Pod/Kubernetes policies, runtime monitoring, and incident response. On the topic of **ServiceAccounts and Tokens Issued to Pods**, the goal is to answer accurately: **Whom does a Pod represent when calling the Kubernetes API? How does the credential appear inside the container? How long is it valid, for which recipient, and what does RBAC allow it to do? How do we prevent leakage, restrict it, or revoke the token during an incident?**

> **Golden Rule:** The ServiceAccount defines the **identity**, the token proves the identity for **authentication**, and RBAC plus admission/authorization controls decide **permissions**. Do not conflate these three. By default, prefer **a dedicated ServiceAccount per workload needing different permissions, minimal RBAC, short-lived Pod-bound tokens, exact target audiences, and no automatic token mounting for Pods that do not access the API**.

Namespace, ServiceAccount, ConfigMap, and image names below are for educational use only. Never use real credentials; do not print tokens to the screen, commit them to Git, embed them in a Dockerfile, submit them to public JWT decoding services, or screenshot token contents. Only apply manifests and run RBAC tests inside **authorized sandbox clusters/namespaces**. Tools and features depend on the Kubernetes version, admission controllers, CNI, kubelet, OIDC issuer, and cloud integrations; verify against your actual system before applying to production.

## Learning Objectives

After this lesson, the learner can:

1. Distinguish interactive human users, Kubernetes ServiceAccounts, container UIDs, cloud IAM principals, and machine/workload identities outside the cluster.
2. Explain how a Pod is assigned `serviceAccountName`, the `default` ServiceAccount mechanism, and the precedence of `automountServiceAccountToken`.
3. Describe short-lived, Pod-bound **TokenRequest/projected volume** tokens, `iss`/`sub`/`aud`/`exp` claims, kubelet rotation, and CA/namespace projection.
4. Explain the difference between modern projected tokens and long-lived **legacy Secret-based ServiceAccount tokens**; understand why `kubectl get sa` may show no token Secrets.
5. Author minimal ServiceAccounts, Pods/Deployments, Roles, and RoleBindings; avoid accidentally using `ClusterRoleBinding`/`cluster-admin` for ordinary applications.
6. Evaluate a Pod's effective permissions before/after admission using controlled RBAC impersonation without reading or exposing tokens.
7. Design Pods that **do not need the Kubernetes API** with `automountServiceAccountToken: false` and Pods that **need the API** with properly scoped projected tokens.
8. Understand authentication vs. authorization, TokenReview, audience enforcement, and the limitations of offline JWT/OIDC verification when a Pod is deleted.
9. Identify risks of token theft via logs, exec/debug, shared volumes, `hostPath`, kubelet/node compromise, Pod creation permissions, and ServiceAccount selection.
10. Analyze cloud workload identity federation, `imagePullSecrets`, and service-to-service identity without confusing them with Kubernetes RBAC.
11. Execute safe labs, incident runbooks, policy-as-code reviews, and production checklists.

## 1. Workload Identity in the Kubernetes Model

### 1.1. A Pod Has Multiple Distinct Identity Layers

| Concept | Example | Used for what? | Not synonymous with |
| --- | --- | --- | --- |
| **Kubernetes ServiceAccount** | `system:serviceaccount:payments:orders-reader` | Pod authenticates as a principal to the Kubernetes API and systems trusting that token | Linux UID, employee, cloud IAM role |
| **ServiceAccount bearer token** | JWT with issuer/audience/expiry | Cryptographic proof of the principal when the receiving system verifies the token | The RBAC policy itself |
| **RBAC Role/Binding** | `get` a specific ConfigMap | Decides which actions the principal may perform on Kubernetes resources | NetworkPolicy or application authorization |
| **Linux user/UID** | `runAsUser: 10001` | DAC/permissions and process identity inside the container | Kubernetes API identity |
| **Node/kubelet identity** | `system:node:worker-03`, Node authorizer | Kubelet communicating with the control plane for node duties | Pod ServiceAccount |
| **Cloud workload principal** | Federated IAM principal/role | Accessing object storage, KMS, cloud APIs when federation is configured properly | Automatic Kubernetes RBAC |
| **Image registry credentials** | `imagePullSecrets`, credential provider | Kubelet/runtime pulling images | Pod automatically receiving an API token or cloud role |
| **Service mesh workload identity** | SPIFFE ID/mTLS certificate | Peer authentication in service-to-service networking | Default permission to `list secrets` |

**Identity alone does not grant permissions.** Possessing a valid ServiceAccount token is not enough to read Kubernetes Secrets if RBAC/admission/authorization deny it; however, if a RoleBinding accidentally grants broad permissions, that token becomes a sensitive credential.

### 1.2. ServiceAccount Is a Namespaced API Object

A Kubernetes ServiceAccount exists inside a **namespace** and has a name. Its corresponding Kubernetes username typically takes the form:

~~~text
system:serviceaccount:<namespace>:<service-account-name>
~~~

Example:

~~~text
system:serviceaccount:identity-lab:metadata-reader
~~~

Identity groups commonly evaluated during authorization:

~~~text
system:serviceaccounts
system:serviceaccounts:identity-lab
system:authenticated
~~~

RBAC can bind `kind: ServiceAccount` directly or bind a corresponding Group; binding broad groups easily grants unintended permissions to **all ServiceAccounts** in a namespace or cluster. A Pod must not be allowed to arbitrarily choose any high-privilege ServiceAccount simply because it lives in the same namespace; permission to **create/modify Pods** must also be treated as the ability to use the corresponding identity.

### 1.3. ServiceAccount Differs from an Operator Using kubectl

An operator using `kubectl` may authenticate with OIDC, a client certificate, an exec credential plugin, or another mechanism. Those permissions are **not** what the Pod receives. Conversely, an operator having `kubectl get pods` permission does not mean every container has that permission. The Kubernetes API evaluates the identity and authorization of **the credential used on each request**, rather than taking the Deployment creator's permissions and forwarding them intact to the app.

### 1.4. Inside a Pod, the ServiceAccount Applies to the Entire Pod

The Pod spec specifies `serviceAccountName`, rather than assigning completely independent ServiceAccounts per container within the same Pod under the standard model. When auto-mounting tokens, containers may mount the same projected credential; sidecars and the main application share an identity boundary. If a less-trusted sidecar shares a Pod/SA, a vulnerability in the sidecar can open a path to abuse the workload's Kubernetes API rights. For components requiring distinct API permissions, consider **separating Pods/Deployments and ServiceAccounts**.

### 1.5. Kubernetes Identity Is Not Absolute Tenancy

Namespaces help scope names and many policies, but do not on their own isolate an attacker who has permission to create Pods, read Secrets, use RoleBindings, or access the node. API permissions must be evaluated alongside Pod Security Admission, node isolation, NetworkPolicy, Secrets, registry/image provenance, and cloud identity. Even a "read-only" ServiceAccount remains dangerous if permitted to read a Secret containing high-privilege credentials.

## 2. Identity Issuance and Authentication Flow

### 2.1. Diagram from Pod Spec to API Authorization

~~~mermaid
flowchart TD
  SPEC["Pod spec: serviceAccountName"]
  ADMIT["Admission: ServiceAccount validation + projected volume if automount"]
  KUBE["Kubelet TokenRequest API: pod-bound short-lived token"]
  VOL["Token + CA + namespace projected volume"]
  APP["App container using Kubernetes API client"]
  AUTHN["API server authentication: signature, aud, exp, bound object"]
  AUTHZ["Authorization: RBAC + additional controls"]
  RESULT["Allowed / denied"]
  SPEC --> ADMIT --> KUBE --> VOL --> APP --> AUTHN --> AUTHZ --> RESULT
~~~

In modern Kubernetes versions, the **ServiceAccount admission controller** and kubelet cooperate so the Pod receives credentials when automatic token mounting is enabled. The token is obtained via the **TokenRequest API**, typically as a short-lived JWT bound to the Pod. Kubelet maintains the projected volume and proactively refreshes the token before expiration. The application reads the token file when needed; compliant API clients pick up rotated tokens without restarting the Pod.

### 2.2. Three Boundaries to Evaluate Separately

1. **Identity:** Which ServiceAccount is assigned to the Pod, and is the object in the right namespace?
2. **Credential exposure:** Is the token mounted or not, into which containers/paths, and who can read/copy it?
3. **Authorization:** What resources and subresources may a valid token `get`, `list`, `watch`, `create`, `patch`, or `delete`?

Checking only the ServiceAccount name without checking `RoleBinding` or `ClusterRoleBinding` leaves the blast radius unknown. Checking only RBAC without checking Pod automount leaves unknown whether the app has a ready credential on disk to call the API. Disabling token mount while leaving broad permissions on the ServiceAccount still lets anyone able to create Pods using that SA turn those permissions into credentials by other means.

### 2.3. Authentication Does Not Mean Authorization

Suppose a Pod sends a valid JWT for `metadata-reader` to the Kubernetes API:

~~~text
GET /api/v1/namespaces/identity-lab/configmaps/public-settings
=> AuthN: ServiceAccount identity valid
=> AuthZ: Role allows get configmap public-settings
=> 200 if object exists and is not blocked by another policy

GET /api/v1/namespaces/identity-lab/secrets/production-db
=> AuthN: ServiceAccount identity still valid
=> AuthZ: No permission to get secrets
=> 403 Forbidden
~~~

These outcomes are illustrative; objects might not exist and the API has additional admission/authorization layers. **HTTP 403** indicates authentication likely succeeded while authorization denied the operation; **HTTP 401** typically points to missing/invalid credentials, though diagnosis requires inspecting proxies and actual response paths. Never "fix" a 403 by granting `cluster-admin` or disabling RBAC.

## 3. Which ServiceAccount Does a Pod Use by Default?

### 3.1. `serviceAccountName` and the `default` ServiceAccount

A Pod that does not declare `spec.serviceAccountName` is usually bound by admission to the `default` ServiceAccount in that namespace. A controller typically creates the `default` ServiceAccount automatically when a namespace is created (which may take a moment). Example:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: example-worker
  namespace: identity-lab
spec:
  containers:
    - name: worker
      image: registry.example.test/lab/worker@sha256:<APPROVED_DIGEST>
~~~

This illustrative Pod omits SA; after admission it will typically receive `default`. **Do not assume `default` is safe because of its name:** by default Kubernetes generally does not grant read/write permissions beyond API discovery to ServiceAccounts in normal namespaces, but an administrator, Helm chart, or prior RoleBinding may have granted broad permissions to `default`.

### 3.2. Explicit ServiceAccount Configuration Is Easier to Audit

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: metadata-reader
  namespace: identity-lab
automountServiceAccountToken: true
~~~

In the Pod:

~~~yaml
spec:
  serviceAccountName: metadata-reader
  containers:
    - name: api
      image: registry.example.test/lab/api@sha256:<APPROVED_DIGEST>
~~~

On an already-created Pod object, `serviceAccountName` cannot be arbitrarily mutated to change the identity of a running Pod; updating a Deployment template normally rolls out new Pods. When changing a ServiceAccount, review rollout, admission, image pulls, projected tokens, and RBAC together.

### 3.3. Avoid Using One ServiceAccount for All Workloads

Attaching a single `shared-service-account` across 30 applications hinders incident response: which app leaked the token, and how many services are affected? Split ServiceAccounts by **privilege level and trust lifecycle**, for example:

| Workload | Kubernetes API need | ServiceAccount |
| --- | --- | --- |
| Pure HTTP web frontend | None | `web-no-api`, auto-mount false |
| Controller reading one ConfigMap | Yes, `get` exact name | `metadata-reader` |
| Operator managing a custom CRD | Yes, CRUD on required resources | `custom-operator`, strictly reviewed |
| Metrics collector | May read/list/watch Pod metadata | `metrics-observer` minimal scope |
| Database | Typically does not need K8s API | `db-no-api`, auto-mount false |
| Untrusted PR build | Needs no production credentials | `ci-pr-sandbox`, no API mount and network isolation |

Some controllers genuinely require cluster-scoped rights; analyze each resource and controller behavior individually rather than applying a wildcard RoleBinding across all software.

## 4. `automountServiceAccountToken`: When Does a Pod Receive a Token?

### 4.1. Two Places Where the Field Can Be Set

It can be configured on the ServiceAccount:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: web-no-api
  namespace: identity-lab
automountServiceAccountToken: false
~~~

And on the Pod:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: web-no-api-example
  namespace: identity-lab
spec:
  serviceAccountName: web-no-api
  automountServiceAccountToken: false
  containers:
    - name: web
      image: registry.example.test/lab/web@sha256:<APPROVED_DIGEST>
~~~

**The Pod field takes precedence over the ServiceAccount field** when both are specified. If neither sets it, the system typically **auto-mounts the token** via ServiceAccount admission. Cluster-specific admission/policies can alter this behavior; always inspect effective Pod specs/volumes.

### 4.2. Precedence Table

| SA field | Pod field | Resulting automatic token mount under standard rules |
| --- | --- | --- |
| Unspecified | Unspecified | Yes |
| `false` | Unspecified | No |
| `true` | Unspecified | Yes |
| `false` | `true` | Yes, **Pod override** |
| `true` | `false` | No, **Pod override** |
| Unspecified | `false` | No |
| Unspecified | `true` | Yes |

To prevent workloads from accidentally overriding a ServiceAccount's policy, organizations can use admission/policy-as-code checks across **both Pod spec and SA config** and allowlist workloads that truly require tokens.

### 4.3. `automount: false` Does Not Mean the Pod Has No Identity

The Pod still binds to the ServiceAccount in `serviceAccountName`, and kubelet/control plane still know which SA the Pod belongs to. Disabling automatic token mount primarily **reduces placing the API bearer token onto container filesystems**. It does not:

- Delete Roles/RoleBindings or revoke previously issued tokens.
- Block network connectivity from the Pod to the API server.
- Prevent mounting an **explicit projected serviceAccountToken volume** if policy allows it.
- Disable cloud workload identity across all providers (verify webhook/federation setup).
- Prevent a Pod from creating tokens by other means if it holds credentials and sufficient permissions.

This is a useful defense layer, but still requires least-privilege RBAC, restricting arbitrary Pod creation, secrets/host/node hardening, and network isolation.

### 4.4. What Should a Pod That Does Not Call the Kubernetes API Do?

Suggested baseline:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: storefront
  namespace: identity-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: storefront
  template:
    metadata:
      labels:
        app: storefront
    spec:
      serviceAccountName: web-no-api
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: web
          image: registry.example.test/lab/storefront@sha256:<APPROVED_DIGEST>
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
~~~

This is an educational template: the image is fictional, and real apps may require writable mounts, probes, config, and NetworkPolicies. Do not add API permissions just for telemetry/logging when platform-level collection outside the Pod can handle it.

### 4.5. `automount: false` and the Default Volume

In Pods with auto-mount, the volume typically has a name like `kube-api-access-xxxxx`, containing the token, CA certificate, and namespace. When auto-mount is disabled, this volume is typically not automatically injected. **Do not claim "tokens are gone" solely from ServiceAccount YAML**; inspect effective Pod volumes/mounts and explicit projected volumes. If another Secret/token is manually mounted at a different path, credential exposure remains.

## 5. TokenRequest and Projected Tokens Replace Legacy Secrets

### 5.1. How Do Short-Lived Pod-Bound Tokens Work?

In modern Kubernetes, kubelet can request the API server to mint a **time-bound ServiceAccount token** via the TokenRequest API, bound to the Pod. The token is typically a JWT carrying issuer, subject, audience, expiry, and references to bound objects (Pod/ServiceAccount UID and version-appropriate claims).

~~~text
ServiceAccount object:  identity-lab/metadata-reader
Pod object:             identity-lab/api-abc123
Requested audience:     Kubernetes API server
Projected volume:       kube-api-access-xxxxx
Kubelet:                refreshes token before expiry
Application:            uses HTTPS + CA + bearer token when calling API
API server:             verifies JWT + bound object + RBAC
~~~

TokenRequest reached stability in Kubernetes v1.22; automatic mounting of projected bound tokens replaced legacy Secret auto-mounting in modern environments. **Never claim tokens can never be stolen**: it is a bearer credential, and anyone capturing a valid value for the matching audience can impersonate the SA when network path and permissions allow.

### 5.2. What Does the Default Projected Volume Contain?

A Pod automatically mounted with ServiceAccount credentials typically has paths like:

~~~text
/var/run/secrets/kubernetes.io/serviceaccount/
  token      # bearer credential, sensitive
  ca.crt     # CA trust bundle for Kubernetes API, not a secret
  namespace  # namespace name, not a credential
~~~

This is the common mount, not an API contract forcing every runtime/custom client to use this exact path. Projection volume sources can include:

~~~yaml
volumes:
  - name: kube-api-access-example
    projected:
      sources:
        - serviceAccountToken:
            path: token
            expirationSeconds: 3600
        - configMap:
            name: kube-root-ca.crt
            items:
              - key: ca.crt
                path: ca.crt
        - downwardAPI:
            items:
              - path: namespace
                fieldRef:
                  fieldPath: metadata.namespace
~~~

This is simplified to illustrate structure; kubelet/admission generate actual volume names and permissions/mounts. **Do not manually add a duplicate auto-volume** or assume `kube-root-ca.crt` always exists in every customized cluster. Token values are absent from Git and Pod specs because kubelet requests and injects them at runtime.

### 5.3. Auto-Refreshing Projected Tokens vs. Static Secret Volumes

| Attribute | Projected TokenRequest token | Legacy ServiceAccount token in Secret |
| --- | --- | --- |
| Source | TokenRequest API | Kubernetes Secret type `kubernetes.io/service-account-token` |
| Lifetime | Time-limited, typically ~1 hour default; actual policy may differ | Typically long-lived, no projected-token expiry |
| Binding | Can be bound to Pod/object UID, checked by API server on receipt | Legacy not necessarily bound to Pod lifetime |
| Rotation | Kubelet proactively refreshes projected file | No auto-rotation like TokenRequest |
| Audience | Has `aud` per request/policy | Legacy semantics may be less restrictive |
| Exposure risk | Within lifetime/audience, revocable via object lifecycle | Can persist very long, hard to control lifecycle |
| Recommendation | **Preferred** when app needs a token | Avoid creating new ones without special migration need |

Since Kubernetes v1.24, automatic generation of legacy token Secrets for new ServiceAccounts is no longer the default behavior. Therefore `kubectl get serviceaccount` may show **SECRETS 0** while Pods still receive projected API tokens. Do not "fix" this by immediately creating a long-lived Secret.

### 5.4. Time-Bound Tokens Do Not Automatically Revoke Copies

Kubelet refreshes the Pod's token file, but an attacker who copied an earlier token can still use it **until it expires or the bound object/SA is invalidated**, depending on the verifier. You cannot call an API to "erase a JWT string from the world"; containment includes narrowing RoleBindings and Pod/SA lifecycles, checking network reachability, rotating cloud credentials, and investigating where the token was copied.

### 5.5. Kubelet Rotation and Application Token-Caching Bugs

Kubelet updates the projected token file. If an app reads the token once at startup and holds that value in memory forever, after expiration it may receive `401 Unauthorized` even though the file on disk has been refreshed. Use a rotation-compatible Kubernetes API client, or re-read the token from the projected file before requests per policy, avoiding permanent caching. **Do not work around this with long-lived tokens** just because a client reads the file incorrectly.

## 6. JWT: Issuer, Subject, Audience, and Expiration

JWTs are signed; base64url encoding **is not encryption**. A ServiceAccount token typically contains claims: `iss` identifies the issuer, `sub` identifies the ServiceAccount, `aud` identifies the intended receiving system, `exp` is expiration, `nbf` is not-before validity, and custom claims contain Pod/ServiceAccount references. Never use a real JWT as an example because it is an abusable bearer credential.

### 6.1. Illustrative JWT Claims — Strictly Not a Valid Token

~~~json
{
  "iss": "https://issuer.example.test/cluster-a",
  "sub": "system:serviceaccount:identity-lab:metadata-reader",
  "aud": ["example-api-audience"],
  "iat": 1790000000,
  "nbf": 1790000000,
  "exp": 1790003600,
  "kubernetes.io": {
    "namespace": "identity-lab",
    "serviceaccount": {"name": "metadata-reader", "uid": "example-sa-uid"},
    "pod": {"name": "api-demo", "uid": "example-pod-uid"}
  }
}
~~~

This is only a **synthetic payload** to study the fields, not a signed JWT. A real token must have its signature verified against the right issuer/key, timestamps, audience, bound object, and policy. Reading JSON payload alone without signature verification is a security flaw.

### 6.2. `iss` and `sub` Define the Trust Domain

`iss` is the token issuer, typically configured by the Kubernetes API server; `sub` for a ServiceAccount typically has the format `system:serviceaccount:<namespace>:<name>`. Another cluster with an identically named namespace and SA but a different issuer/signing key must not be accepted automatically. Relying parties must pin issuers/trust roots and allowlist namespace/SA identities.

### 6.3. `aud` Restricts Which Systems May Accept the Token

A JWT issued for the Kubernetes API server **should not** be accepted by Vault or a secret broker requiring its own audience. Audience mismatches must fail closed rather than disabling validation to fix a 401 error. Example:

~~~text
Token for Kubernetes API => kube-apiserver checks that audience
Token for secret-broker.example.test => broker checks its own audience
If audience mismatches => reject authentication
~~~

Audience does not prevent network exfiltration; it makes a credential less useful when replayed against the wrong recipient, **provided the verifier actually checks `aud`**.

### 6.4. `exp`, `nbf`, and Lifetime

Projected ServiceAccount tokens have a lifetime; the default is typically around **1 hour** per Kubernetes docs, though actual expiry depends on TokenRequest, API server policy, and tuning. Kubelet refreshes the token before expiry. `expirationSeconds` in an explicit `serviceAccountToken` projection generally must be at least **600 seconds**; the requested value does not replace the actual `exp`. Applications must handle token rotation, transient API errors, and reasonable clock skew; never cache tokens indefinitely.

### 6.5. Pod-Bound Tokens Have Conditional Validity

`kube-apiserver` can verify Pod/ServiceAccount UIDs and lifecycles, so a token can be rejected before `exp` when the bound object is deleted or invalidated. Some deletion/finalizer states have grace behaviors; never claim "the token expires instantaneously at every receiver when the Pod is deleted." Third parties performing **offline** JWT signature verification may not know the Pod was deleted, so TokenReview or live revocation checks are more appropriate when object-lifecycle awareness is required.

### 6.6. Why Not Conflate the Issuer with Employee OIDC Login?

A cluster's ServiceAccount issuer and the identity provider used by operators to log in may differ. Tokens used for `kubectl` via OIDC/exec credential plugins are not necessarily SA tokens. A backend must never treat "any signed JWT" as a Kubernetes workload identity without checking issuer, audience, token class, and trust domain.

## 7. Explicit Projected Tokens with Custom Audiences

### 7.1. When a Client Only Needs a Secret Broker, Not the Kubernetes API

Suppose an application needs to authenticate to `secret-broker.example.test`, which is configured to trust the cluster issuer. Disable **automatic** Kubernetes API token mounting and attach only a token audience dedicated to the broker:

~~~yaml
# TEMPLATE ONLY — broker and image do not exist.
apiVersion: v1
kind: ServiceAccount
metadata:
  name: broker-client
  namespace: identity-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: Pod
metadata:
  name: broker-client-demo
  namespace: identity-lab
spec:
  serviceAccountName: broker-client
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: registry.example.test/lab/broker-client@sha256:<APPROVED_DIGEST>
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: broker-token
          mountPath: /var/run/workload-identity
          readOnly: true
  volumes:
    - name: broker-token
      projected:
        sources:
          - serviceAccountToken:
              audience: secret-broker.example.test
              expirationSeconds: 3600
              path: token
~~~

**Important:** `automountServiceAccountToken: false` disables **automatic mounting**; it does not automatically forbid explicit `serviceAccountToken` projections if admission permits them. With a dedicated token, the default Kubernetes API audience is not necessarily needed. The receiver must verify `aud`/`iss`/`sub`/`exp`, signature, secret path permissions, and optionally object binding via TokenReview.

### 7.2. Restrict Which Container Can Read the Token

In multi-container Pods, mount the volume only into the container calling the broker. Even then, containers within the same Pod are not completely isolated trust domains: shared Pod network/process namespaces per configuration, sidecar privileges, other volume mounts, and runtime exploit paths must be considered. If a sidecar is less trusted and requires markedly different permissions, separate Pods and ServiceAccounts rather than relying on `volumeMount` as an absolute boundary.

### 7.3. Do Not Use `subPath` for Projected Token Files

Kubelet refreshes tokens by updating the projected volume. When mounting a token file via `subPath`, updates from the projected source **are not propagated** like whole-volume mounts; the app may retain the old token until expiry. Mount the entire projected volume, read the path inside, and use a refreshing client. Do not fix 401 errors after long runtimes with a long-lived Secret.

### 7.4. File Permissions and Non-Root

A token is a bearer credential; only the container that genuinely needs it should have read access. File mode/ownership of a projected token depends on kubelet/runtime, Pod `securityContext`, and how the projection is mounted. A `defaultMode: 0400` setting can cause a non-root process to fail reading if ownership is incompatible. **Do not switch to `0777` as a quick fix**; use cluster-supported volume ownership/UID settings, test in a sandbox, and verify the token is inaccessible outside required containers.

### 7.5. Do Not Create a Secret Holding a Token Just Because a File Is Needed

TokenRequest projected volumes have kubelet create the token; there is no need to create a Kubernetes Secret holding a long-lived token. If an external system outside the cluster needs a token, use a managed broker/federation/short-lived TokenRequest mechanism rather than copying a Pod's token file to a laptop disk or CI log.

## 8. RBAC: Granting the Right Permissions to a ServiceAccount

### 8.1. Components of a Role/Binding

Kubernetes RBAC specifies `apiGroups`, `resources`, `verbs`, and optionally `resourceNames`. Rules for core resources use `apiGroups: [""]`; `apps` is the API group for Deployments; `pods/log` or `pods/exec` are subresources requiring separate consideration. Verbs like `get`, `list`, `watch`, `create`, `update`, `patch`, and `delete` are not arbitrarily interchangeable.

A Role/RoleBinding is typically scoped to a single namespace; a ClusterRole can define cluster-scoped or reusable rules; a ClusterRoleBinding can grant permissions cluster-wide. A RoleBinding can reference a ClusterRole, but typically only grants namespaced-resource permissions inside the binding's namespace.

### 8.2. Least-Privilege Pattern: GET Only One ConfigMap

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: metadata-reader
  namespace: identity-lab
automountServiceAccountToken: true
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-one-configmap
  namespace: identity-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["public-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: bind-metadata-reader
  namespace: identity-lab
subjects:
  - kind: ServiceAccount
    name: metadata-reader
    namespace: identity-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: read-one-configmap
~~~

This example allows ServiceAccount `metadata-reader` to `get` the ConfigMap named `public-settings` in namespace `identity-lab`. It does **not** grant `list configmaps`, `get secrets`, `create pods`, or `patch deployments`. However, Kubernetes RBAC is **allow-additive**: if another RoleBinding/ClusterRoleBinding grants extra permissions to the same SA/group, effective privileges may be broader. Inspect all bindings and effective authorization, not just the file you just wrote.

### 8.3. `resourceNames` Has Semantic Limits

`resourceNames` is effective for `get` on a named object. For `list`/`watch`, the client generally must supply field selector `metadata.name=<name>` to be authorized by a `resourceNames` rule under RBAC semantics. Do not treat `resourceNames` as an absolute "limit all verbs" mechanism, especially since operations like `create` lack a pre-existing resource name during authorization; select appropriate verbs and test.

### 8.4. Why "Read-Only" Permissions Can Still Be Dangerous

Reading Secrets means accessing passwords, API keys, private keys, or service credentials stored in the Secret. `get pods/log` can expose tokens if an app logs improperly. `list configmaps` can reveal sensitive config due to poor data classification. `pods/exec`/`pods/portforward` allow accessing workload processes/networks, complicating boundaries. **Do not grant `view`, `edit`, or wildcard roles simply because "the app only reads."** Evaluate each resource realistically.

### 8.5. Pod Creation Permission Means Ability to Use Namespace ServiceAccounts/Secrets

An actor with permission to create Pods can select a high-privilege `serviceAccountName` or mount certain Secrets in the namespace, depending on admission guardrails. This can create **privilege escalation** even if the actor cannot `get secret` directly. Restrict Pod create/edit permissions and govern ServiceAccount usage with admission policies/namespace isolation, not just the app's own RBAC.

### 8.6. The `cluster-admin` Anti-Pattern

~~~yaml
# EXTREMELY DANGEROUS CONFIGURATION — FOR RECOGNITION ONLY, DO NOT APPLY.
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: unsafe-app-admin
subjects:
  - kind: ServiceAccount
    name: metadata-reader
    namespace: identity-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: cluster-admin
~~~

An exposed token when an app has `cluster-admin` can give an attacker control over cluster-wide resources and Secrets. Never grant `cluster-admin` when encountering a 403. Analyze actual API calls, create a narrow Role/Binding, and run positive/negative tests.

### 8.7. The `default` ServiceAccount and Broad Groups

Binding permissions to the `default` SA lets every Pod in that namespace without an explicit SA inherit those permissions. Binding `system:serviceaccounts` or `system:serviceaccounts:<namespace>` is even broader. In multi-tenant clusters, review namespace labels, Pod creation, RoleBinding writes, control-plane admission, and ServiceAccount ownership.

### 8.8. Role of Pod Security Admission / NetworkPolicy

RBAC decides API authorization; Pod Security Admission restricts certain dangerous Pod configurations; NetworkPolicy regulates traffic within CNI scope. They **complement** rather than replace each other. A non-root Pod can still use a high-privilege bearer token; a Pod without an API token can still exploit `hostPath` if privileged; egress deny reduces network paths, yet a copied token can still be replayed from elsewhere.

## 9. Deployment Pattern: Token Only for Apps Needing the Kubernetes API

### 9.1. The `settings-watcher` Workload

Suppose app `settings-watcher` needs to read `public-settings` from the Kubernetes API. The Deployment below uses the SA from Section 8 and intentionally enables token auto-mount:

~~~yaml
# SANDBOX CLUSTER TEMPLATE; image/ConfigMap do not yet exist.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: settings-watcher
  namespace: identity-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: settings-watcher
  template:
    metadata:
      labels:
        app: settings-watcher
    spec:
      serviceAccountName: metadata-reader
      automountServiceAccountToken: true
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: watcher
          image: registry.example.test/lab/settings-watcher@sha256:<APPROVED_DIGEST>
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 256Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
~~~

The image must support a non-root UID, CA path/token reload, and require no rootfs writes outside permitted mounts. This educational manifest omits probes, Secrets/config, network policies, and HPA; add them per actual app requirements before production.

### 9.2. A Token May Be Unnecessary If Only Reading a ConfigMap

If the workload only needs static configuration, a ConfigMap can be mounted as a volume instead of giving the app Kubernetes API GET permission. Kubelet handles projection, reducing bearer credentials in the app. However, ConfigMap mounts have their own update semantics: environment variables generally do not auto-refresh, projected volumes may update with some delay, and `subPath` may not receive updates. Weigh real-time/config refresh requirements against the security trade-off.

### 9.3. Do Not Loosen RBAC When API Requests Fail

First distinguish: whether a token is mounted, whether the API audience matches, whether CA/TLS/issuer are valid, whether the ServiceAccount namespace is right, whether the token expired due to app caching, and which exact verb/resource a genuine 403 denied. Only modify a Role when evidence shows the app needs that permission; never bind wildcards or `cluster-admin` to avoid dev errors.

## 10. Inspecting ServiceAccounts and RBAC Without Viewing Tokens

### 10.1. Read-Only Inventory

~~~sh
# Execute only in a namespace where read access is granted.
kubectl -n identity-lab get serviceaccount
kubectl -n identity-lab get serviceaccount metadata-reader -o yaml
kubectl -n identity-lab get role,rolebinding
kubectl -n identity-lab describe role read-one-configmap
kubectl -n identity-lab describe rolebinding bind-metadata-reader
~~~

Do not conclude an SA has no credentials because `kubectl get sa` displays `SECRETS 0`: in modern Kubernetes, Pod projected tokens are typically not stored as long-lived Secrets. SA metadata/annotations/imagePullSecrets may contain internal details; do not include raw output in public reports.

### 10.2. Reading Pod SA and Effective Automount

~~~sh
# Read only targeted fields; avoid dumping container env.
kubectl -n identity-lab get pods -l app=settings-watcher \
  -o custom-columns='POD:.metadata.name,SA:.spec.serviceAccountName,AUTOMOUNT:.spec.automountServiceAccountToken'

kubectl -n identity-lab get pod <LAB_POD_NAME> \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}{range .spec.volumes[*]}{.name}{"\t"}{.projected.sources}{"\n"}{end}'
~~~

If `AUTOMOUNT` prints blank, it may be inheriting the SA value or default behavior; **do not treat blank as false**. Inspect both the ServiceAccount/Pod and post-admission volumes, checking explicit projections elsewhere if needed.

### 10.3. `kubectl auth can-i` with Impersonation

A platform administrator **with impersonation permission** may check an SA's authorization:

~~~sh
# Does not GET real data; only queries the API authorizer.
kubectl auth can-i get configmaps \
  --resource-name=public-settings \
  -n identity-lab \
  --as=system:serviceaccount:identity-lab:metadata-reader

kubectl auth can-i get secrets \
  -n identity-lab \
  --as=system:serviceaccount:identity-lab:metadata-reader

kubectl auth can-i create pods \
  -n identity-lab \
  --as=system:serviceaccount:identity-lab:metadata-reader
~~~

With **only** the Role in Section 8 and no extra bindings: expected answers are `yes`, `no`, `no`. Effective permissions may still differ due to other bindings or additional authorizers. `--as` requires `impersonate` permission; if the command is forbidden, that reflects **insufficient permissions of the tester**, not proof the SA lacks permissions. Do not request broad impersonation rights just to run a lab; evaluate manifests and ask the platform team to perform a read-only review.

### 10.4. Who Does `auth can-i --list` Check by Default?

~~~sh
# This lists permissions of the current kubectl user/context.
kubectl auth can-i --list -n identity-lab
~~~

Without `--as`, it does **not** describe the Pod's SA. Many faulty audit findings stem from an operator checking their own permissions and inferring the workload's permissions.

### 10.5. Checking Mounted Files Without Reading Credentials

When a sandbox Pod includes a shell and the learner is authorized to exec:

~~~sh
# Only check file existence and readability; DO NOT cat the token.
kubectl -n identity-lab exec <LAB_POD_NAME> -c watcher -- \
  test -r /var/run/secrets/kubernetes.io/serviceaccount/token
~~~

Exit code 0 only shows the file exists and is readable by that process/exec. It does not prove the JWT is valid, the `aud` matches, or RBAC allows actions. For distroless images or policies disallowing exec, rely on Pod volume/mount metadata, application status/telemetry, or approved debug workflows; never enable privileged shells in production.

### 10.6. Token Exposure Mistakes to Avoid

~~~text
ANTI-PATTERN — DO NOT EXECUTE / SCREENSHOT / POST TO CHAT:
  cat /var/run/secrets/kubernetes.io/serviceaccount/token
  kubectl get secret <sa-token-secret> -o yaml
  echo "$KUBERNETES_TOKEN"
  curl -H "Authorization: Bearer <real-token>" ...
  kubectl create token metadata-reader    # stdout contains real credential
~~~

`kubectl create token` uses TokenRequest, which is a valid API in approved workflows, but its output contains a **real bearer credential**. Checking permissions with `auth can-i` suffices for this exercise without outputting tokens to terminals, CI logs, or process arguments.

## 11. Calling `kube-apiserver` Safely from an App with an In-Cluster Client

### 11.1. Why Use a Kubernetes Client Library?

An official client such as the Kubernetes Python/Go/Java client can read the projected token/CA, verify TLS, construct API requests with proper auth, and handle rotation appropriately. Never hand-roll a JWT parser, disable TLS verification (`verify=False`), or pass tokens in HTTP URLs, env logs, or command-line arguments.

### 11.2. Python Pseudo-Lab: Reading Only One ConfigMap

~~~python
# APPLICATION SAMPLE: use only a lab image with the kubernetes Python client installed.
# Do not print tokens, disable TLS, or manually manipulate Authorization headers.
from kubernetes import client, config
from kubernetes.client.exceptions import ApiException

config.load_incluster_config()
api = client.CoreV1Api()

try:
    cm = api.read_namespaced_config_map(
        name="public-settings",
        namespace="identity-lab",
    )
    # Print only the resource name, not sensitive data/config contents.
    print("Loaded ConfigMap:", cm.metadata.name)
except ApiException as exc:
    if exc.status == 401:
        print("Authentication failed; check token rotation, CA, audience.")
    elif exc.status == 403:
        print("Authorization denied; review exact RBAC verb/resource.")
    elif exc.status == 404:
        print("ConfigMap is absent or not found as requested.")
    else:
        print("Kubernetes API error status:", exc.status)
~~~

Real applications need timeouts/retries/connection pooling, telemetry free of tokens, and verification that the library version properly **reloads projected tokens**. This example shows only the targeted resource/action, not a production-grade controller. If an app uses a library that does not refresh tokens, fix the credential handling rather than creating static tokens.

### 11.3. What If the App Only Needs a ConfigMap as a File?

Mount the ConfigMap directly as a kubelet-managed volume, remove Kubernetes API permissions from the app, and disable SA token auto-mount. Trade-offs:

- Kubelet manages projection/refresh; the app may observe updates after some propagation delay.
- `subPath` can disable update propagation.
- The Pod still depends on the control plane/kubelet for mounting.
- Does not replace proper ConfigMap/Secret data classification.

Do not grant `list configmaps` just to read a static config file when API polling is unnecessary.

### 11.4. Distroless and No-Shell Do Not Automatically Protect Tokens

A shell-less image reduces attacker convenience, yet an RCE inside the process can still read token files using runtime APIs if file permissions allow. Important layering includes no auto-mount when unneeded, minimal RBAC, memory-safe code, seccomp/non-root, read-only rootfs, network restrictions, and auditing. Never equate the absence of `bash` with immunity from credential theft.

## 12. TokenReview and Authenticating Kubernetes Tokens at External Services

### 12.1. Why TokenReview Exists

A service outside Kubernetes may need to verify that a caller is a Pod belonging to a specific SA. Kubernetes provides the **TokenReview API** so an authorized caller can send a bearer token to `kube-apiserver` for verification. The response reports whether it is authenticated, the user identity, and the audiences per response semantics. The verifier service need not manage signing keys, clock logic, or bound-object lookups itself.

### 12.2. Illustrative Schema — **Contains No Real Token**

~~~yaml
# EXPLANATORY REQUEST SAMPLE; do not submit with a placeholder token.
apiVersion: authentication.k8s.io/v1
kind: TokenReview
spec:
  token: "<REDACTED_BEARER_TOKEN>"
  audiences:
    - secret-broker.example.test
~~~

An actual response contains `status.authenticated`, `status.user.username`, and `status.audiences` as applicable; trust the identity only when authenticated is true, the expected audience is satisfied, and policy permits it. **Never print `spec.token` or the TokenReview request body in application audit or debug logs.**

### 12.3. TokenReview vs. Offline JWT/OIDC Validation

| Mechanism | Benefits | Limitations to consider |
| --- | --- | --- |
| TokenReview | `kube-apiserver` checks signature, audience, and bound object state; can invalidate when object is deleted | Depends on Kubernetes API availability/latency; caller needs create TokenReview permission; does not grant broker permissions itself |
| OIDC discovery/JWKS offline JWT | No need to call the API server per request; scales well | May keep accepting a token until `exp` even if the Pod was deleted; requires key refresh/revocation model |
| Proxy/broker federation | Centralizes policies and short-lived downstream credentials | Adds trust boundaries, caching, monitoring, and rotation |

Do not assume `JWT signature valid` means the token is still accepted by `kube-apiserver`: the bound Pod/SA lifecycle may have changed.

### 12.4. Permission to Use TokenReview Is a Separate Privilege

A verifier needs authorization to create `tokenreviews.authentication.k8s.io` per API semantics, typically cluster-scoped. Never grant that permission to every application Pod; isolate a **trusted identity verifier/broker**, audit requests, and protect raw tokens in memory. Apps typically send tokens over HTTPS to the broker; the broker validates and returns credentials/secrets matching the identity/authorization without passing `cluster-admin` permissions to clients.

### 12.5. Beware of "Confused Deputy"

If a secret broker accepts **any** ServiceAccount token from the issuer without checking `aud`, namespace/SA allowlists, and secret path policies, a Pod with a valid but low-privilege token can request another Pod's secrets. The broker must map Kubernetes issuer+subject+audience to **specific** permissions; JWT claims alone are not the final authorization decision.

### 12.6. Do Not Log or Echo Caller Tokens

Raw bearer tokens in HTTP headers/bodies are sensitive data. The verifier service may log the outcome and authenticated identity (after signature/TokenReview verification), request ID, policy version, and decision, **never the raw JWT**. API gateways/tracing/proxies must also redact Authorization headers and token-bearing bodies; enforce storage retention per policy.

## 13. Legacy Secret-Based ServiceAccount Tokens and Migration

### 13.1. Why Are Legacy Tokens Dangerous?

Kubernetes previously auto-created Secrets of type `kubernetes.io/service-account-token` linked to ServiceAccounts. These legacy tokens could be **long-lived** and not bound to a Pod's lifecycle like modern TokenRequest projected tokens. If written into CI secrets, laptops, Docker images, or tickets, they can remain valid for months or years unless invalidated or revoked via appropriate mechanisms.

### 13.2. Not All Clusters Auto-Create Token Secrets

From Kubernetes v1.24 onward, default automatic generation of long-lived token Secrets for every new ServiceAccount no longer runs as in older versions. Seeing `SECRETS 0` in `kubectl get sa` is normal; kubelet can still inject projected short-lived tokens into Pods. **Do not create a legacy Secret just to make the SECRETS count 1.**

### 13.3. Manually Created Secrets May Still Exist

Administrators can still create Secrets of type `kubernetes.io/service-account-token` with an annotation referencing a ServiceAccount to obtain long-lived credentials in certain Kubernetes releases. This should be **avoided** unless there is a genuine migration/compatibility requirement with clear compensating controls. Never instruct learners to create or print such tokens in real environments.

### 13.4. Legacy Token Cleanup by Version

Kubernetes has controllers/policies for **unused auto-generated legacy tokens**; in newer releases, tracking/cleanup follows specific conditions. However, **do not assume** manually created tokens are automatically cleaned up like auto-generated tokens. During audits, distinguish auto-generated tokens, manually created tokens, actively referenced tokens, and how applications consume them. Do not blindly delete all token-type Secrets, as older controllers may break; build a migration plan.

### 13.5. Safe Migration Process

1. Inventory Services/Pods/CI consumers using legacy tokens via approved metadata/audits; do not dump Secret data.
2. Categorize dependencies: in-cluster Pods, external jobs, integrations/brokers.
3. For Pods, migrate to TokenRequest projected volumes and rotation-aware clients.
4. For external clients, prefer short-lived TokenRequest, OIDC federation, or a broker per threat model.
5. Verify audience/issuer, TLS/CA, token refresh, and RBAC.
6. Perform a canary rollout; monitor 401/403 rates and workload SLOs.
7. Revoke/disable legacy credentials within scope, sequentially with rollback capability.
8. Record audits, owners, and migration deadlines; delete the Secret after confirming no valid consumers remain.

Do not treat removing a Secret from a Pod spec as sufficient if the credential was copied into CI variables or logs; assume **every copy may be exposed** and revoke per security playbook.

## 14. ServiceAccounts, `imagePullSecrets`, and Cloud Workload Identity Differ

### 14.1. An ImagePullSecret Is Not the Pod's API Token

A ServiceAccount can reference `imagePullSecrets` so kubelet can pull container images:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: registry-puller
  namespace: identity-lab
automountServiceAccountToken: false
imagePullSecrets:
  - name: lab-registry-pull
~~~

`lab-registry-pull` is the **name** of a platform-created registry Secret, e.g., `kubernetes.io/dockerconfigjson`. It is typically used to authenticate image pulls by kubelet/runtime, **not automatically mounted as a Kubernetes API JWT into the app**. However, Pod controllers/admission can inject `imagePullSecrets` from the SA when a Pod omits them; a Pod creator/editor in the namespace could impact registry credentials if mounted directly or if Secrets can be read; thus RBAC and namespace policies remain necessary.

### 14.2. Registry Permissions and Cloud Permissions Are Three Separate Axes

| Axis | Permission example | Credential/identity |
| --- | --- | --- |
| Kubernetes API | `get configmaps` | SA JWT + RBAC |
| Container registry | Pull image `orders@sha256:...` | ImagePullSecret/kubelet credential provider/node credential |
| Cloud APIs | Read object bucket, KMS decrypt | Cloud IAM via federation/role/workload identity |

Do not infer that "ServiceAccount can read ConfigMap" means the app can access S3/GCS/Blob, or that "node pulled the image" means the app can read the registry secret. Cloud integrations can use the ServiceAccount as a **federation input**, yet cloud policies remain separate.

### 14.3. Federation Eliminates Static Cloud Keys in Pods

Platforms offer mechanisms such as:

- **GKE Workload Identity Federation for GKE:** maps Kubernetes ServiceAccount/namespace/cluster workload identity to Google Cloud principals/permissions as configured.
- **Amazon EKS IAM Roles for Service Accounts (IRSA)** or **EKS Pod Identity:** distinct mechanisms for supplying AWS credentials to Pods via IAM roles, projected tokens, or agents/associations per implementation.
- **Azure Workload Identity:** uses federated identity credentials and Kubernetes projected ServiceAccount tokens via webhook/SDK as configured.
- **SPIFFE/SPIRE or service mesh:** issues workload identity/SVIDs for mTLS and other policies, not necessarily using the Kubernetes SA JWT directly as an API credential.

These are **conceptual references**, not detailed instructions for specific providers/versions. Always verify official cloud provider documentation: token audience, trust issuer, annotations/labels, federated subjects, allowed IAM actions, SDK credential chains, and revocation behavior all differ.

### 14.4. Cloud IAM Least Privilege Still Matters

Even without storing static cloud access keys, a Pod federated to a role with `s3:*` or `Owner` still carries a huge blast radius under RCE. Grant only exact buckets/paths/actions, KMS permissions, network endpoints, audits, short-lived credentials, and exact namespace/SA bindings.

### 14.5. Guarding Against Confused Deputy via Labels/Annotations

Some cloud identity mechanisms select Pods based on ServiceAccount annotations or Pod labels. If a tenant can alter annotations/labels attached to a high-privilege cloud role, they can escalate privileges. Therefore, permissions to **patch ServiceAccounts, create Pods, mutate workload identity annotations, and change namespace labels** are part of the trust boundary. Use admission/GitOps policies to protect identity mappings, not just IAM role trust policies.

## 15. Threat Model: How Tokens Leak at Runtime

### 15.1. Bearer Tokens Are Credentials — Whoever Holds Them Can Use Them

A token is not a password memorized by a human, yet carries the same critical property: if copied while valid and network reachability exists to a system accepting its audience, an attacker can send requests as that ServiceAccount. Risk rises when RBAC grants `get secrets`, `create pods`, `pods/exec`, RoleBinding edits, or broad cloud federation.

### 15.2. Common Exposure Points

| Surface | Scenario | Protection |
| --- | --- | --- |
| Application RCE | Attacker runs code in process and reads projected token | Patching, input validation, minimal RBAC, no-mount when unneeded |
| SSRF | App calls attacker-controlled URL reaching metadata/API/broker | Egress policy, SSRF validation, cloud metadata restrictions |
| Application logs | Debug dumps request headers/env/files | Log redaction, no-secret logging, secure retention |
| CI images | `COPY` token/Secret into Docker layers | Never bake credentials, build secrets, layer scanning, provenance |
| Pod exec/debug | User with exec reads mounted credentials | Minimal RBAC, auditing, break-glass approvals |
| Shared Pod | Sidecar has token mounted or can read process/volume | Separate Pods/SAs, volume permissions, no unnecessary mounts |
| Node/kubelet | Host root/privileged container reads Pod volumes/credentials | Node isolation, no `hostPath`/runtime socket, kubelet auth |
| Legacy Secret | Long-lived credential copied to many places | TokenRequest migration, Secret audit, revocation |
| Observability pipeline | Trace captures Authorization header/JWT | Sampling & redaction, TLS, data access controls |
| Backup/snapshot | Token written to temp disk/filesystem snapshots | Never write tokens to persistent files, TTL/backup scope |

Disabling automount is valuable protection if the app **needs no token**. If the app needs the API, restrict permissions/rotation/audience and harden the process runtime.

### 15.3. RCE and Local Kubernetes API Service Discovery

In many clusters, Pods can reach the Kubernetes API via `kubernetes.default.svc` when networking/routing permit. Thus if an app suffers RCE and its token has broad permissions, an attacker can use the Kubernetes API to manipulate resources. Egress NetworkPolicies add another barrier, yet a copied token can be used from outside the Pod. **Never treat network deny as a substitute for least-privilege RBAC.**

### 15.4. Pod Creation and Namespace Trust

If a developer can deploy arbitrary Pods into a namespace containing a privileged SA and admission does not restrict SA selection, they can create a new Pod specifying that `serviceAccountName`, receive a token, and exercise its permissions. This is **privilege escalation via workload creation**, not necessarily leaking a mounted token from an existing Pod. Mitigations:

- Namespace isolation for workloads with different trust levels.
- Block creating/editing Pods/Deployments in sensitive namespaces.
- Admission allowing only designated workload selectors/controllers to use privileged SAs.
- Least-privilege RoleBindings/ClusterRoleBindings.
- Monitor Pod SA changes and SA annotation/label modifications.

### 15.5. `get secrets` Is Not Needed to Obtain Credentials via a Pod

An actor with permission to create/modify workloads in a namespace can create a Pod mounting a Secret or attaching a high-privilege SA unless policy blocks it. Thus checking `get secrets=no` **is not enough** to declare a namespace free of Secret-reading paths; analyze effective ability to create Pods, modify workload templates, exec/debug, mount host paths, and admission restrictions.

### 15.6. Token Exposure After Pod Deletion

`kube-apiserver` can reject bound tokens after Pod/SA deletion/invalidation per its semantics. However, a relying party using offline JWT verification may remain unaware the Pod was deleted until `exp`. Furthermore, cloud federation may have exchanged the token for **another credential** with its own expiry. During an incident, never simply delete a Pod and assume all downstream access is revoked: review RoleBindings, IAM session durations, broker-issued secrets, refresh credentials, and logs.

## 16. Diagnosing ServiceAccount and Token Errors

### 16.1. Inspect Errors by Layer

| Symptom | Likely cause | Evidence to inspect |
| --- | --- | --- |
| Pod fails creation because ServiceAccount does not exist | Wrong `serviceAccountName` or SA missing | Pod events, namespace, service account names |
| App reports missing token file | Automount disabled, different volume path, missing projection | Effective Pod spec/volumes, SA/Pod precedence |
| Token file unreadable | UID/GID/file mode/volume mount | Permissions, `runAsUser`/`fsGroup`, mounted projection |
| HTTP 401 from `kube-apiserver` | Token missing/expired/invalid audience/issuer/binding | Client credential refresh, effective token mount, API logs |
| HTTP 403 | Authentication likely valid, lacking RBAC/authorization rights | `auth can-i` for exact SA/verb/resource/namespace, audit |
| TLS verification failed | CA bundle, endpoint hostname/cert/trust chain | `ca.crt` projection, API server DNS, TLS policy |
| 401 occurs after 1 hour of uptime | Client caches token or `subPath` projection fails to refresh | Library/token file rotation, mounts |
| External broker rejects token | Wrong `aud`/`iss`/subject policy, verifier lacks object checks | Broker config, TokenReview results (do not log token) |
| Cloud API 403 despite K8s RBAC PASS | Cloud IAM trust/role policy differs from K8s RBAC | Cloud identity association, IAM policy, SDK credential chain |
| ImagePullBackOff | Registry credentials/pull identity/permissions differ from API token | Pod events, `imagePullSecrets`, registry audit |
| Pod runs with unexpected `default` SA | Template omitted `serviceAccountName` or admission mutated | Effective Pod spec, GitOps template, rollout history |
| SA shows `SECRETS 0` yet token mount exists | TokenRequest projected volume is normal | Pod projected volume and kubelet behavior |

**Key point:** Never resolve a 401 by granting `cluster-admin`: RBAC only evaluates actions **after authentication**. Nor should you fix a 403 by creating a legacy token; a new token for the same identity and permissions will still be denied if RBAC is unchanged.

### 16.2. Triaging `401`

Recommended order:

1. Is the API endpoint the real Kubernetes API or a proxy/secret broker?
2. Does the client have the right TLS CA; have SNI/DNS/proxy env vars altered the path?
3. Is the token mounted into the **right container** and path the app expects?
4. Does the client re-read the projected token after rotation?
5. Does the intended audience match the API server or broker?
6. Do the Pod/SA still exist and are they not revoked/deleting per API server policy?
7. Are the system clock and time validity healthy?
8. What failure category do API server/external broker auth logs show, **without printing the raw token**?

Once identified, fix the client/volume/issuer/trust policy at the proper layer; do not disable TLS verification or extend token lifetimes indefinitely.

### 16.3. Triaging `403`

1. Identify the exact action, e.g., `get configmaps` vs. `list secrets`.
2. Identify resource namespace and subresource (`pods/log`, `pods/exec`).
3. Identify the authenticated SA username/groups.
4. Inspect RoleBindings/ClusterRoleBindings, aggregated roles, and direct grants to the SA/groups.
5. Use `auth can-i --as=...` when authorized to impersonate to verify the exact tuple.
6. Check other authorizers/admission/webhooks if used by the cluster.
7. If the app genuinely needs the action, add only a narrow rule and re-test; if unnecessary, treat 403 as **intended**.

### 16.4. Credential Rotated Yet Client Uses Old Token

An application may:

- Read the token once at process start and cache it in a singleton.
- Mount the token file via `subPath`, preventing content refresh.
- Copy the token from the mount to a writable filesystem at boot.
- Store the token in an environment variable via an init step.
- Use an older client library lacking refresh support.

The proper pattern is using the **original projected path** with a client supporting token/transport credential reload. Never copy tokens into ConfigMaps, Secrets, or build artifacts for "stability."

### 16.5. Why Both Pod and `kube-apiserver` Logs Matter

Pod logs might say "Forbidden" without naming the subject. Kubernetes API audit logs (if enabled) can provide authenticated username, verb, resource, namespace, userAgent, requestURI, and decision; apply access controls since logs also carry sensitive metadata. Correlate using timestamps/Pod UID/image digest; avoid logging request headers containing raw tokens.

## 17. Ten Workload Identity Risk Analysis Scenarios

The scenarios below train **defensive analysis**. Never attempt to steal tokens, exploit APIs, or escalate privileges on someone else's cluster.

### 17.1. Scenario A — Web API Not Using `kube-apiserver` Still Auto-Mounts Token

**Context:** An HTTP web app reads config from environment variables and does not call the Kubernetes API. Its Deployment omits `automountServiceAccountToken`, so it normally receives a projected token.

**Risk:** RCE/SSRF/local file read can expose the bearer token, even if the default SA currently holds only API discovery permissions or later gains a RoleBinding.

**Mitigation:** Assign a dedicated `web-no-api` SA, set `automountServiceAccountToken: false` on both SA and Pod, enforce via admission, inspect effective `volumeMounts`, and restrict egress and RBAC.

**Insufficient:** Disabling mount while still granting `create pods` to untrusted users in a namespace holding privileged SAs.

### 17.2. Scenario B — App Bound to `cluster-admin` to "Fix 403"

**Context:** A controller calling `list pods` hits a 403; the operator adds a `cluster-admin` ClusterRoleBinding to the controller SA.

**Risk:** A vulnerability in the controller gives attackers cluster-wide control, Secret access, and ability to alter admission/network controls.

**Mitigation:** Inspect audited denied actions and author a narrow Role/ClusterRole; grant only needed namespace/resource/verb, separate controller and app, and enforce reviews/approvals/automated regression tests.

### 17.3. Scenario C — Token Logged by HTTP Debugging Middleware

**Context:** Middleware prints all request headers/traces, including `Authorization: Bearer ...`; a log collector ships logs to a central location readable by many users.

**Risk:** The token can be copied to impersonate the SA within its remaining lifetime/audience; if exchanged downstream for cloud access tokens, impact may last longer.

**Mitigation:** Redact `Authorization`/sensitive headers and request bodies; revoke bound Pods/SA/roles as needed, audit log retention/forwarding, rotate downstream credentials, and investigate all copies.

### 17.4. Scenario D — Less-Trusted Sidecar Shares Projected Token

**Context:** An app has `get secrets` permission (which it should not); a third-party metrics sidecar runs in the same Pod and receives the automatically mounted token.

**Risk:** Compromising the sidecar gives access to the same token to call the API.

**Mitigation:** Separate Pods/SAs/permissions when trust levels differ, mount explicit tokens only to containers that need them, tighten RBAC, and verify software provenance and runtime isolation. Volume mounts are not an absolute boundary between containers in the same Pod.

### 17.5. Scenario E — Client Caches Token Causing Periodic 401s

**Context:** The app reads the token file at startup; after running over an hour, API calls fail even though kubelet rotated the token on disk.

**Root cause:** Stale in-memory token or `subPath` projection.

**Mitigation:** Use a library supporting file reload/rotation; do not extend token lifespans indefinitely or create a legacy Secret for convenience.

### 17.6. Scenario F — External Broker Checks Signature Only, Ignoring Audience

**Context:** A broker accepts any JWT signed by a cluster issuer without verifying `aud` or restricting SA subjects. An unrelated service holds a valid SA token.

**Risk:** The broker may issue secrets to an unauthorized workload (**confused deputy**).

**Mitigation:** Verify issuer, expected audience, subject namespace/SA, and bound lifecycle where required; enforce secret path policies and audit outcomes; check authN and authZ separately.

### 17.7. Scenario G — Pod Creator Can Select a Privileged ServiceAccount

**Context:** A namespace contains a highly privileged `release-operator` SA. Developers only have Deployment/Pod create permission, yet admission does not restrict `serviceAccountName`.

**Risk:** Developers can deploy workloads under the privileged SA, indirectly escalating privileges despite lacking direct RBAC on Secrets or cluster-scoped resources.

**Mitigation:** Separate namespaces/trust domains, protect Pod creation and workload templates, enforce allowed SAs per namespace/controller in admission, and reduce privileges on strong SAs.

### 17.8. Scenario H — Legacy Secret Token Used in CI for Years

**Context:** An external pipeline uses a long-lived Secret token copied into environment variables shared across many jobs.

**Risk:** Hard to rotate and not tied to Pod lifecycle; CI logs/artifacts/integrations may persist credentials.

**Mitigation:** Migrate to OIDC federation or a short-lived token broker, audit consumers, revoke the old token on a plan, reduce permissions, and never bake into images.

### 17.9. Scenario I — Kubernetes SA Token Mistaken for AWS/GCP/Azure Credential

**Context:** An app reads the default Kubernetes token and calls a cloud API; it receives 401/403, and operations considers granting Kubernetes `cluster-admin`.

**Root cause:** Cloud SDK federation/role association and Kubernetes RBAC are separate systems. Token audience/trust mapping is incompatible.

**Mitigation:** Properly configure provider workload identity, least-privilege cloud IAM, SDK credential chains, and expected projected audiences; never grant Kubernetes `cluster-admin`.

### 17.10. Scenario J — Pod Deleted While Offline Broker Still Trusts JWT

**Context:** A Pod is deleted after an incident and the API server rejects the bound token; however, a secret broker verifies JWTs offline with cached keys and accepts the token until `exp`.

**Risk:** Operators assume the credential is completely revoked; an attacker can still exchange the token for downstream secrets within the remaining TTL if broker policy skips lifecycle checks.

**Mitigation:** Use TokenReview or validation/lifecycle policies for the broker, narrow IAM/secret access, revoke downstream sessions, rotate keys/secrets when necessary, and monitor uses after deletion.

### 17.11. Priority Matrix

| Failure pattern | Impact scope | Defense priority |
| --- | --- | --- |
| Non-API app with auto-mounted token | Typically Pod/SA and any grants | No auto-mount + minimal RBAC |
| `cluster-admin` SA | Entire cluster | Remove broad grant, incident audit |
| Token exposed in logs | Anywhere logs are accessible | Redaction + scoped revoke/rotation |
| Untrusted sidecar in same Pod | Entire Pod's SA | Separate trust boundaries/SAs |
| 401 after rotation | Availability | Client reload, projected volume without `subPath` |
| Broker ignores `aud` | Secrets outside cluster | Strong verifier and broker authZ |
| Pod creator selects strong SA | Namespace/cluster escalation | Admission + Pod creation limits |
| Legacy long-lived token in CI | Long-term, hard to revoke | Migration, revocation, audit |
| K8s SA vs. cloud IAM confusion | Cloud API access errors/risk | Federation config & minimal IAM |
| Offline broker stale object state | Revocation delay | TokenReview/lifecycle checking |

**Never infer "compromised" solely from a 401/403 or the presence of auto-mount.** Those are configuration/risk signals; concluding compromise requires evidence of access, token disclosure, unauthorized actions, and a timeline.

## 18. Organizational Policy: GitOps, Admission, and Drift Detection

### 18.1. Baseline by Workload Type

| Workload category | SA strategy | Automatic token | RBAC |
| --- | --- | --- | --- |
| Public web API not calling kube API | Dedicated SA or guarded namespace `default` | **False** | No application API rights |
| Queue-only worker/batch | Dedicated SA with automount false | **False** | None unless needed |
| Controller reading resource metadata | Dedicated SA per controller | True when needed | Specific verbs/resources/namespaces |
| Admission operator | Dedicated SA with pinned trust | True when needed | Only required CRDs/subresources; review cluster-scoped |
| Secret broker identity client | Workload SA, dedicated broker audience | False default + explicit projection | Separate broker policy and IAM |
| Untrusted CI PR | `no-api` SA, isolated namespace/runner | False | No kubelet/registry/production cloud permissions |
| Cluster/system component | Platform-managed SA | Per capability | Least privilege, audited exceptions |

Do not force every Pod to have `automountServiceAccountToken: true` merely because a framework "might need it"; nor force everything to false if controllers legitimately need the API. Use **function-based policy-as-code** with explicit exceptions.

### 18.2. Policies Checkable in Manifests

CI/admission can flag:

- Pod/Deployment omitting `serviceAccountName`, falling back to uncontrolled `default`.
- Pod with no Kubernetes API use case auto-mounting a token.
- Pod setting `automountServiceAccountToken: true` with an SA having `automountServiceAccountToken: false` in high-trust namespaces.
- Role/ClusterRole using wildcard verbs/resources, `get/list/watch secrets`, `create pods`, `pods/exec`, or `bind/escalate/impersonate` without exception.
- ClusterRoleBinding targeting `system:serviceaccounts` or RoleBinding granting broad permissions to `default` SA.
- Untrusted users allowed to create workloads selecting privileged SAs.
- App image from an untrusted registry or running privileged/`hostPath` alongside a high-privilege SA.
- New legacy SA token Secrets created outside migration exceptions.
- Pod mounting projected tokens with unapproved audiences or `subPath` token projections.
- Cloud Workload Identity annotations/labels attached to the wrong SA or an overly broad principal.

Manifest linters only see **desired state**: out-of-repo RoleBindings, admission mutations, webhook injections, namespace grants, or cloud provider configurations may differ. Always inspect **effective Pod/RBAC/IAM** post-deployment.

### 18.3. Identity Policy Check Pseudocode

~~~text
for each workload Pod template:
  require namespace owner + security classification
  resolve serviceAccountName (including defaulting behavior)
  resolve SA automount + Pod automount precedence
  enumerate explicit serviceAccountToken projections and audiences
  if workload does not need Kubernetes API:
      require no automatic API token mount
  if external identity only:
      require approved external audience + verifier policy

  gather all RoleBindings/ClusterRoleBindings for SA and groups
  compute effective permissions for needed verbs/resources
  flag wildcard and credential-sensitive rights
  check Pod creator/controller can select privileged SA
  check Secret mounts, imagePullSecrets and cloud federation associations
  require owner-approved exceptions with expiry

after admission/deployment:
  compare effective SA, mounts and runtime token behavior
  check auth can-i positive/negative test where authorized
  emit PASS / FAIL / UNKNOWN with evidence and owner
~~~

A system that has not collected all RBAC bindings cannot report PASS merely because a local YAML file has a narrow Role. If using Gatekeeper/Kyverno/ValidatingAdmissionPolicy, understand the version, object scope, dry-run/audit/enforce modes, and cluster-admin bypass rules.

### 18.4. Reviewing Identity-Changing Permissions Means Reviewing Privilege Escalation

Do not review only Roles/Bindings; also review:

- `create/update/patch pods` and Pod templates via Deployments/Jobs.
- `patch serviceaccounts`, especially identity annotations and `imagePullSecrets`.
- `create rolebindings`, `escalate`, or `bind` RBAC permissions.
- `impersonate` users/groups/ServiceAccounts.
- `get secrets`, `pods/exec`, and access to nodes/kubelet.
- Namespace creation/labels used for service/workload identity associations.
- Admission webhook modifications and permissions to disable/bypass policies.

Anyone authorized to modify a controller using a strong SA can introduce code running under that identity without release signing/provenance and admission policies.

### 18.5. Drift Detection

Monitor changes to:

~~~text
deployment.spec.template.spec.serviceAccountName
deployment.spec.template.spec.automountServiceAccountToken
serviceaccount.automountServiceAccountToken
serviceaccount.annotations (especially cloud identity)
roles / clusterroles / rolebindings / clusterrolebindings
token-projection audiences and expiration
secret type kubernetes.io/service-account-token
pods/exec and pods/portforward grants
tokenreviews authorization
~~~

Record desired vs. actual revisions, modifier identity, affected Pods, and approvers. A RoleBinding increasing permissions for a running SA **takes effect immediately** on valid tokens' authorization without requiring a redeploy. Rollbacks and alerts must therefore be fast rather than waiting for release schedules.

### 18.6. Auditing Without Logging Credentials

Security monitoring should observe:

- API audit user `system:serviceaccount:namespace:name`, verb/resource/namespace, source IP, and decision.
- Frequency of denied 403s and anomalous API calls relative to the app baseline.
- SA token review/creation events per permission and policy.
- ServiceAccount/RoleBinding/Pod template modifications.
- Cloud IAM token exchanges/role assumptions per workload mapping.

Logging JWT payloads or Authorization headers is unnecessary for measuring activity. Correlate with Pod UID, workload digest, deployment version, and runtime events; enforce data-governance retention.

## 19. Lab A — Observing ServiceAccounts and Automount Safely

### 19.1. Objective

Learners identify which SA a Pod uses and whether a token is mounted per policy **without reading the token**. No token creation, vulnerability creation, or `cluster-admin` permissions are needed.

**Prerequisites:** Sandbox namespace `identity-lab` pre-created by instructor/platform, account with read permissions on SAs/Pods/Deployments. If authorized to create workloads, use only signed/digest-pinned lab images with zero API privileges and baseline Pod Security. Without a cluster, review manifests and expected evidence.

### 19.2. Prepare Two ServiceAccounts for Comparison

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: no-api
  namespace: identity-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: api-identity
  namespace: identity-lab
automountServiceAccountToken: true
~~~

These SAs hold **no RBAC rights** from this lesson; check if the cluster has other default RoleBindings. The instructor may deploy two lab Pods: Pod A using `no-api`/`automountServiceAccountToken: false`, and Pod B using `api-identity` with auto-mount for observation.

### 19.3. Inspect SA and Pod Fields

~~~sh
# Read-only in the lab cluster.
kubectl -n identity-lab get sa no-api api-identity -o yaml
kubectl -n identity-lab get pods \
  -o custom-columns='POD:.metadata.name,SA:.spec.serviceAccountName,AUTOMOUNT:.spec.automountServiceAccountToken'
~~~

Observe that an omitted Pod field may inherit the SA setting; confirm via volume names/mounts in metadata.

### 19.4. Read Volumes and Mount Paths Without Touching Token Bytes

~~~sh
kubectl -n identity-lab get pod <LAB_POD_A> \
  -o jsonpath='{range .spec.volumes[*]}{.name}{"\t"}{.projected.sources}{"\n"}{end}'

kubectl -n identity-lab get pod <LAB_POD_B> \
  -o jsonpath='{range .spec.volumes[*]}{.name}{"\t"}{.projected.sources}{"\n"}{end}'
~~~

**Conditional expectation:** Pod A has no `kube-api-access` projected token volume unless explicitly mounted; Pod B typically has a projected volume containing the SA token and CA/namespace metadata. Output shows volume specs only, no JWT data. If custom admission mutates objects, record actual state rather than forcing an outcome.

### 19.5. Checklist Table

| Check | Pod A (`no-api`) | Pod B (`api-identity`) |
| --- | --- | --- |
| `serviceAccountName` | `no-api` | `api-identity` |
| SA automount | `false` | `true` |
| Pod override | `false` | Unspecified or `true` |
| Default token volume | Not expected | Typically present |
| SA RBAC rights | Cannot conclude from automount | Cannot conclude from automount |
| Need to read raw token? | No | No |
| Ability to call API | Depends on credential+RBAC+network | Depends on authN+RBAC+network |

### 19.6. Questions

1. Does SA `no-api` still have a Kubernetes identity even without a mounted token?
2. If Pod field is `true` while SA field is `false`, how does precedence resolve?
3. If Pod A has an explicit `serviceAccountToken` projection, does that violate "false = no credential"?
4. Why does `SECRETS 0` on SA B not prove no token exists?
5. Does Pod B mounting a token automatically grant it permission to list Secrets?

**Answers:** (1) Yes. (2) Pod `true` overrides. (3) Yes, explicit projection can still inject one. (4) Bound TokenRequest does not require a Secret. (5) No; authorization depends on RBAC and other controls.

### 19.7. PASS and Cleanup

PASS when the learner accurately records SAs and token mounts from metadata, distinguishes API permissions from token presence, and does not read/print credentials. If self-created lab workloads exist, clean up only per the sandbox owner's change process; never delete shared namespaces or SAs.

## 20. Lab B — Verifying Least-Privilege RBAC Using `auth can-i`

### 20.1. Objective

For ServiceAccount `metadata-reader`, verify it **can GET exactly one ConfigMap** while **not allowed to read Secrets or create Pods**, without issuing or copying any bearer token. The goal is mastering **identity → verb → resource → namespace → resourceName** verification, not finding RBAC bypasses.

### 20.2. Lab Data and Safety Rules

- Namespace `identity-lab` and the SA/Role/RoleBinding from Section 8 exist or are pre-created by the platform.
- ConfigMap `public-settings` contains only non-sensitive dummy data.
- Never request creating production Secrets, granting `cluster-admin`, or impersonating out-of-scope users.
- The tester has SA impersonation permission in the sandbox namespace **or** receives redacted `SubjectAccessReview` results from the instructor.

### 20.3. Expected Permission Matrix

| Identity | Verb | Resource | Namespace | Name | Result |
| --- | --- | --- | --- | --- | --- |
| `metadata-reader` | `get` | `configmaps` | `identity-lab` | `public-settings` | `yes` |
| `metadata-reader` | `get` | `configmaps` | `identity-lab` | `other-settings` | `no` |
| `metadata-reader` | `list` | `configmaps` | `identity-lab` | any | `no` |
| `metadata-reader` | `get` | `secrets` | `identity-lab` | any | `no` |
| `metadata-reader` | `create` | `pods` | `identity-lab` | new | `no` |
| `metadata-reader` | `patch` | `deployments.apps` | `identity-lab` | any | `no` |
| `metadata-reader` | `get` | `configmaps` | `prod` | `public-settings` | `no` |

**Assumption:** Only the binding in Section 8 exists with no extra grants. If results differ from expected, do not hastily "fix" by granting/revoking in production; inspect other RoleBindings, cluster-wide group grants, additional authorizers, and impersonation permissions.

### 20.4. Commands to Check Without Creating or Reading Resources

~~~sh
# ONLY for users with matching impersonation permission; does not retrieve contents.
kubectl auth can-i get configmaps \
  --resource-name=public-settings \
  -n identity-lab \
  --as=system:serviceaccount:identity-lab:metadata-reader

kubectl auth can-i get configmaps \
  --resource-name=other-settings \
  -n identity-lab \
  --as=system:serviceaccount:identity-lab:metadata-reader

kubectl auth can-i list configmaps \
  -n identity-lab \
  --as=system:serviceaccount:identity-lab:metadata-reader

kubectl auth can-i get secrets \
  -n identity-lab \
  --as=system:serviceaccount:identity-lab:metadata-reader
~~~

In some clusters, impersonation requires matching user/group permissions; otherwise the test fails because the caller lacks impersonation rights. Never grant individuals extra permissions just to pass an exercise; review manifests and ask an authorized platform operator to run the check.

### 20.5. Reviewing a RoleBinding Change

Suppose a new RoleBinding binds the SA to ClusterRole `edit` in the namespace. Questions:

1. Do effective permissions increase even though Role `read-one-configmap` did not change?
2. Why can `create pods` permission allow access to Secrets/higher-privilege SAs in the namespace?
3. Must Role `read-one-configmap` be deleted to protect the SA?
4. Should the system alert whenever an SA subject is bound to a new Role/ClusterRole?

**Solution approach:** RBAC is additive; permissions increase with the new binding. Remove excess grants and review Pod creation/access rather than only modifying the old narrow Role. Alert on SA subject, group, and ClusterRoleBinding scope.

### 20.6. Evidence Recording Procedure

~~~text
Test ID: RBAC-LAB-B
SA subject: system:serviceaccount:identity-lab:metadata-reader
Checked by: authorized reviewer / dry-run policy analysis
Role/Binding revision:
Action: get configmaps/public-settings in identity-lab
Expected: allowed
Observed: yes/no/unknown
Negative test: get secrets
Expected: denied
Observed: yes/no/unknown
Other grants/authorizers checked: yes/no/unknown
No tokens exported: yes
~~~

### 20.7. PASS Criteria

The learner demonstrates or accurately explains the **positive/negative permissions** matrix, understands privilege expansion from other bindings, and discloses no credentials. Without impersonation permission, PASS applies to the **manifest/policy review** portion, marking runtime authorization tests `UNKNOWN` instead of fabricating output.

## 21. Lab C — Designing Projected Tokens and Verifying Audiences **Without Real Tokens**

### 21.1. Objective

Compare the default ServiceAccount token for the Kubernetes API against an explicit token dedicated to a secret broker. Distinguish `audience`, `expirationSeconds`, client token rotation, and verifier behavior upon Pod deletion, without issuing or printing JWTs.

### 21.2. Manifest Review Exercise

Learners examine two configs:

~~~yaml
# SAMPLE 1: API client needing the Kubernetes API.
spec:
  serviceAccountName: metadata-reader
  automountServiceAccountToken: true
~~~

~~~yaml
# SAMPLE 2: Broker-only workload.
spec:
  serviceAccountName: broker-client
  automountServiceAccountToken: false
  volumes:
    - name: broker-token
      projected:
        sources:
          - serviceAccountToken:
              audience: secret-broker.example.test
              expirationSeconds: 3600
              path: token
~~~

These are **fragments** that cannot be applied as-is; running them requires a Pod/container, `volumeMounts`, SA, image, and real broker. Conclusions:

- Sample 1: kubelet normally creates a token projection for the API server; the Pod app receives a credential if auto-mounted.
- Sample 2: does not auto-mount the default API token, yet projects an **explicit** token for the broker.
- The token in Sample 2 should not be accepted by the API server unless it carries an appropriate API server audience.
- The broker must verify `aud`, issuer, signature, subject, and policy, rather than inspecting only `sub`.
- Both tokens should be short-lived and require client reload when kubelet rotates them.

### 21.3. Four Simulated Verifier Scenarios

| Scenario | Correct outcome |
| --- | --- |
| JWT has valid issuer/signature/exp, but `aud` is `kube-apiserver`, sent to broker accepting only `secret-broker.example.test` | **DENY** due to audience mismatch |
| Broker audience matches, but SA subject is not in allowlist | **DENY** by broker authorization |
| Broker token has all valid claims and Pod exists | Can authenticate; secret access still depends on separate policy |
| Signature/exp remain valid, but bound Pod was deleted and broker verifies JWT offline only | May still be accepted; requires TokenReview/live lifecycle check if policy mandates immediate revocation |

**Never equate "authenticated" with "allowed to read all secrets."** Authentication establishes caller identity; broker authorization still governs secret paths and actions.

### 21.4. Simulating Rotation via Timeline

~~~text
T0      Kubelet projects token A, exp T0+60 min (assumed)
T0+45   Kubelet rotates/prepares rotation A -> B per policy
T0+59   App still caches A; some requests may still succeed
T0+61   App sends stale A -> 401, even though projected file holds B
Fix     App/library reloads from projected mount, avoiding subPath file mount
~~~

Times are illustrative only; kubelet generally attempts refresh once a token ages past a percentage of its lifetime or 24 hours per implementation, without guaranteeing the exact 45-minute mark across every cluster.

### 21.5. Lab C Rubric

| Criterion | Points |
| --- | ---: |
| Distinguish default vs. explicit token projection | 2 |
| Accurate issuer/subject/audience/expiry validation | 3 |
| Distinguish offline JWT vs. TokenReview lifecycle | 2 |
| Client rotation/`subPath` failure identified | 2 |
| No token exposure required in lab | 1 |
| **Total** | **10** |

## 22. Lab D — Tabletop: Token Leaked in Logs and Over-Privileged RBAC

### 22.1. Hypothetical Context

An organization runs Deployment `invoice-api` in namespace `billing-prod` with SA `invoice-writer`. Simulated incident data:

~~~text
09:10 UTC — New release enabled verbose HTTP debug logs.
09:13 UTC — App process logged Authorization header containing a bearer JWT.
09:14 UTC — Logs shipped to central observability backend.
09:19 UTC — Kubernetes audit: invoice-writer identity called list secrets.
09:20 UTC — Security review: ClusterRoleBinding gave invoice-writer broad permissions.
09:21 UTC — App has image digest D, serviceAccountName invoice-writer.
09:24 UTC — Pod still running, JWT exp 10:13 UTC, cloud federation unknown.
~~~

The facts are **hypothetical with no real token**. Never reproduce by logging an Authorization header.

### 22.2. Role-Based Tasks

**App owner:** identify the debug middleware, release version, and redaction path. **Platform/SRE:** identify effective SA/RBAC/mounts and how to isolate the workload without breaking SLOs. **Security:** identify who/what systems have log read access, audit unauthorized API calls, and trace credential copies. **Cloud team:** inspect downstream IAM token exchanges and revoke sessions if any.

### 22.3. Investigation Questions

1. Is a token exposed in logs dangerous even if the JWT is short-lived projected?
2. Why must `aud` and `exp` be determined without printing the raw token?
3. Why is `list secrets` in the audit noteworthy if the app only needs to read a ConfigMap?
4. Which RoleBinding/ClusterRoleBinding granted broad permissions, and when might it have been added?
5. Should the entire app/namespace be shut down immediately? What decides that?
6. Is deleting the Pod enough to revoke all downstream credentials/cloud sessions?
7. Which snapshots/backups/log replicas might hold the leaked token?
8. If the JWT is verified offline by a broker, what is the remaining exposure window?
9. Is there evidence the API operation actually succeeded and read Secrets, or only attempted?
10. What long-term controls should be implemented across app, admission, RBAC, and observability layers?

### 22.4. Answers / Guidance

Preserve evidence IDs and timestamps without disclosing the token; disable debug header logging; narrow overly broad RoleBindings/bindings; evaluate deleting/recreating the Pod and SA/credential lifecycle per incident commander; audit unusual API calls; inspect broker/cloud sessions and rotate actually accessed Secrets; review log retention and access controls. After containment, test token redaction, positive/negative RBAC, runtime automount, monitoring, and deployment approvals.

### 22.5. Lab D Rubric

| Criterion | Points |
| --- | ---: |
| Preserve evidence without exposing token | 2 |
| Distinguish authentication/authorization and audit | 2 |
| Correct scope for revocation/role reduction/Pod lifecycle | 2 |
| Check cloud/broker downstream sessions | 2 |
| Fix app logging + policy regression tests | 2 |
| **Total** | **10** |

### 22.6. Common PASS Conditions Across All Four Labs

None of the labs require creating long-lived tokens, printing JWTs, mounting the Docker socket, escalating cluster RBAC, or exploiting an application. If the environment cannot support a step, record `UNKNOWN`/`NOT EXECUTED` with the reason and perform manifest review instead. **Never fabricate evidence** to satisfy a rubric.

## 23. Incident Response Runbook for Suspected ServiceAccount Token Exposure

### 23.1. Trigger Scenarios

- DLP/log scanner detects a bearer JWT in logs, traces, CI artifacts, or repositories.
- Kubernetes audit shows an SA calling APIs outside baseline behavior: `get/list secrets`, `create pods`, `patch rolebindings`.
- Runtime alert detects an unexpected process/app reading the mounted token or sending requests to the control plane.
- A Pod suffers RCE, runs an unapproved image digest, or abuses `hostPath`/runtime sockets.
- Secret broker/cloud IAM receives identity token exchanges from an unexpected source.
- Namespace/SA/RoleBinding altered to grant elevated privileges.
- A legacy ServiceAccount token Secret appears outside migration exceptions.

These signals require triage; **do not treat a single 403 request or the mere presence of a token file as proof the token was stolen**.

### 23.2. Phase 1 — Verify and Scope

1. Identify cluster, namespace, SA, Pod UID, Deployment, image digest, runtime/node, and time window.
2. Identify token type: Pod-bound projected, explicit audience, or legacy Secret token.
3. Record **redacted claims/metadata from trusted sources**; never copy the raw JWT into tickets.
4. Determine intended `iss`/`aud`/`exp` and effective RBAC resource/action permissions.
5. Analyze audited API calls by SA username, verb, namespace, resource, object, and source network.
6. Trace where the token may have been copied: app logs, CI artifacts, telemetry, snapshots, Pod filesystem.
7. Check RoleBindings/ClusterRoleBindings and other actors' Pod/SA create/edit permissions.
8. If broker/cloud federation is used, identify downstream credentials, session lifetimes, and access logs.
9. Distinguish **token exposure**, **token use**, **successful unauthorized action**, and **data compromise** — four distinct levels of evidence.

### 23.3. Phase 2 — Containment Without Destroying Evidence

Actions depend on risk and approved change control:

| Action | Effect | Notes |
| --- | --- | --- |
| Remove broad RoleBinding/ClusterRoleBinding | Reduces permissions of still-valid tokens calling the Kubernetes API | May break the app if broad grants were actually used; scope narrowly and canary |
| Stop logging raw tokens | Prevents additional copies | Do not delete unpreserved evidence |
| Delete/recreate bound-token Pod | Invalidates old bound token at `kube-apiserver` per lifecycle | May have grace behavior; check consumers, workload availability, and offline verifiers |
| Revoke/replace manually created legacy token Secret | Revokes long-lived token where supported | Check all consumers first; manage outages |
| Block suspicious API/ingress/egress path | Limits abuse | Does not replace RBAC/credential revocation; preserve flow evidence |
| Disable/rotate broker sessions or cloud IAM credentials | Narrows downstream impact | Token exchange may have created independent credentials |
| Modify/reduce SA permissions, namespace/Pod creation | Prevents privilege reuse | Never arbitrarily delete shared SAs |
| Quarantine suspicious image/workload | Reduces ongoing credential leakage | Coordinate with IR to preserve volatile evidence and SLOs |

**Do not assume "deleting Pod = token immediately invalidated at all external OIDC verifiers."** Offline JWT verifiers can still accept the token until expiry. Use TokenReview/live checks or revoke downstream credentials as designed.

### 23.4. Phase 3 — Impact Investigation

- API audit: successful vs. denied requests, object names, response codes, impersonation, and source addresses.
- Secrets: which Secrets could have been accessed, which credentials must rotate, and which systems are affected.
- Kubernetes changes: Deployments, RBAC, admission policies, Pod specs, NetworkPolicies, image pulls.
- Runtime: process execs, outbound network connections, image provenance, and node/host privilege paths.
- External brokers: identity token exchanges, secret issuance/consumption, revocation status.
- Cloud IAM: assumed roles, issued tokens, API actions, bucket/KMS/data access.
- Logs/CI: token copies, authorized readers, retention, and backup/snapshot sources.

Assess risk based on **effective rights during the incident**, not just post-fix policy. An attacker may have read data before the RoleBinding was removed; narrowing permissions afterward does not restore confidentiality of exposed Secrets.

### 23.5. Phase 4 — Recovery and Prevention

1. Patch the app/sidecar/CI vulnerability that leaked the token.
2. Assign a dedicated SA per workload, minimize RBAC, and set `automount: false` if API access is unneeded.
3. Migrate legacy credentials to appropriate projected TokenRequest/federation.
4. Enable log header redaction; audit CI image layers, traces, metrics, and secret handling.
5. Verify client rotation and expiration behavior; never add long-lived tokens to avoid downtime.
6. Audit privileged Pods, `hostPath`, runtime sockets, Pod creation permissions, and namespace boundaries.
7. Establish workload identity/RoleBinding drift alerts and periodic access reviews.
8. Re-run positive/negative authorization checks in authorized environments.
9. Roll out the app under an approved image digest; monitor SLOs, audits, and downstream IAM.

### 23.6. Incident Closure Criteria

Never close solely because a token expired. Ask:

- Have all related SA/Pod/bound tokens and legacy credentials been handled within scope?
- Have excess RBAC grants been removed and tested?
- Are logs/CI/artifacts free of raw credentials per retention/incident policy?
- Have downstream cloud IAM/broker credentials been revoked/rotated if needed?
- Has evidence of successful access/data compromise been classified?
- Does the workload meet SLOs with least privilege and token refresh?
- Are owner, incident RCA, corrective actions, deadlines, and monitoring complete?

### 23.7. Incident Ticket Template

~~~text
INCIDENT: WORKLOAD SERVICEACCOUNT TOKEN
UTC start / detection time:
Cluster / namespace / Pod UID / workload / image digest:
ServiceAccount username:
Token type: bound projected / explicit audience / legacy Secret / unknown
Audience, issuer, expiry (redacted metadata only):
Token value stored in ticket? NEVER
Suspected exposure source:
Observed Kubernetes API operations:
Actual permissions during incident (RBAC snapshots):
Data/Secrets potentially accessed:
Cloud/broker token exchanges:
Evidence references and retention owner:

Containment and approvals:
  RBAC narrowed:
  Pod/ServiceAccount/legacy token lifecycle action:
  Broker/cloud sessions revoked:
  App log redaction:
  Network/isolation change:
  Availability and rollback risks:

Validation:
  Authorized API action still works:
  Forbidden API action denied:
  New token projection/rotation verified:
  Audit shows no abnormal access:
  Cloud/broker access reviewed:

Root cause / owner / due date / follow-up:
~~~

## 24. Misconceptions About ServiceAccounts and Tokens

| Misconception | Reality |
| --- | --- |
| "ServiceAccount is a Kubernetes login user." | SA is a workload principal; interactive users may use IdP/certs/exec plugins. |
| "ServiceAccount name is the Linux UID." | The Kubernetes API principal is distinct from process UID, capabilities, and filesystem permissions. |
| "A Pod with a token definitely has admin rights." | The token authenticates identity; RBAC determines permissions. |
| "A Pod omitting SA means it has no SA." | It is typically assigned the `default` ServiceAccount in the namespace. |
| "The `default` SA always has zero permissions." | Admins/Helm charts/RoleBindings can grant permissions to `default`. |
| "There is only one Kubernetes ServiceAccount cluster-wide." | SA is a namespaced object; the principal binds namespace and name. |
| "Each container in a Pod has an independent `serviceAccountName`." | ServiceAccount is declared at the Pod level; shared trust boundary must be evaluated. |
| "Disabling automount deletes RBAC and identity." | No; it reduces token mounting without deleting SAs/RoleBindings. |
| "Pod `automount: false` guarantees no token at any path." | Explicit projections or other Secret mounts may still exist. |
| "SA `false` always overrides Pod `true`." | The Pod field takes precedence when both are declared. |
| "Seeing `SECRETS 0` means a Pod cannot get an SA token." | Projected TokenRequest tokens do not need a long-lived Secret. |
| "Kubelet projected tokens are stored in Kubernetes Secrets." | Typically no; they are requested via TokenRequest and mounted at runtime. |
| "JWT payloads are base64 so attackers cannot read them." | JWT payloads are not secret-encrypted; raw tokens are bearer credentials. |
| "Decoding a JWT suffices to verify it." | Signature, issuer, audience, expiry, and bound object/policy must all be verified. |
| "Audience is the user's identity." | Audience is the intended recipient, distinct from `sub`. |
| "A `kube-apiserver` token works at any broker if the JWT is valid." | Brokers must enforce their intended audience and subject policies. |
| "A JWT with a future `exp` means the Pod still exists." | Offline JWTs do not check bound object lifecycle; TokenReview can. |
| "Deleting a Pod makes all external verifiers revoke the token immediately." | Offline verifiers may trust the token until expiry; downstream sessions are independent. |
| "Token projections never require rotation." | Kubelet refreshes them; clients must reload the file rather than caching forever. |
| "Mounting a token with `subPath` still refreshes." | `subPath` projections may stop receiving updates. |
| "Shorter token TTL is always safer with no trade-off." | Too short causes availability/rotation failures; apply balanced policy. |
| "Long-lived Secret tokens are the default in modern Kubernetes." | Modern Kubernetes prefers short-lived projected tokens. |
| "Manual Secret tokens are always cleaned up like auto-generated legacy ones." | Cleanup behavior differs; check types and versions. |
| "RoleBinding and ClusterRoleBinding have the same scope." | RoleBinding grants within a namespace; ClusterRoleBinding can grant cluster-wide. |
| "Later RBAC rules override earlier rules." | RBAC allow grants are additive; check all bindings. |
| "A Role to `get` ConfigMap allows `list` Secrets." | No; verbs/resources/namespaces are independent axes. |
| "`resourceNames` strictly restricts every verb." | Must account for `list`/`watch` field selectors and `create` semantics. |
| "`view` permission always grants reading Secrets." | Built-in `view` typically excludes Secrets. |
| "`edit` permission is harmless because it cannot edit RoleBindings." | It can read Secrets and create Pods using strong SAs, creating escalation paths. |
| "A user without `get secrets` cannot obtain a Secret." | They may have permission to create Pods mounting Secrets or exec into another workload. |
| "Non-root Pods render high-privilege tokens harmless." | A bearer token remains usable by a non-root process with read access. |
| "NetworkPolicy deny egress removes the need for least-privilege RBAC." | Copied tokens can be replayed elsewhere; policies have exceptions. |
| "`imagePullSecrets` and API tokens are the same." | Registry pull credentials differ from Kubernetes SA JWTs. |
| "A K8s ServiceAccount token is always a cloud IAM role credential." | Cloud federation/trust mappings require separate configuration. |
| "Adding `cluster-admin` fixes a 401." | 401 is authentication; `cluster-admin` is an authorization grant and extremely dangerous. |
| "Every 403 proves the app is broken." | A 403 on an unapproved operation can be proper policy enforcement. |
| "`kubectl auth can-i --list` shows the Pod's permissions." | By default it checks the current `kubectl` user; use approved impersonation. |
| "`kubectl create token` only prints metadata." | It generates and prints a real bearer credential to stdout. |
| "Debugging requires running `cat` on the projected token." | You can inspect mounts and `can-i` without viewing the raw token. |
| "TokenReview `authenticated=true` lets an app read all secrets." | The broker still must authorize actions/paths under its own policy. |
| "A RoleBinding for an SA is safe even if anyone can edit namespace labels." | Cloud/policy trust bindings can be spoofed; protect labels/annotations. |
| "Disabling logging erases all leaked token copies." | CI artifacts, old logs, backups, and screenshots may still retain copies. |
| "Changing a live Pod's SA needs no rollout." | Pod identity generally cannot be changed in place; template updates create new Pods. |
| "A valid image signature guarantees good SA/RBAC." | Supply-chain artifact trust is distinct from runtime identity/authorization. |

## 25. Forty-Five Review Questions with Explanations

**1. What is a Kubernetes ServiceAccount?**  
A namespaced API object representing the identity of workloads/processes running inside a Pod when authenticating to the Kubernetes API and systems with matching trust.

**2. How does a ServiceAccount differ from a Linux UID?**  
An SA is a Kubernetes API principal; UID is a process/filesystem identity. A non-root Pod does not neutralize an over-privileged RBAC token.

**3. What is a Pod's default ServiceAccount?**  
Usually `default` in the namespace if `serviceAccountName` is omitted. Specific admission/controllers may impose additional policies.

**4. What format does an SA username have?**  
`system:serviceaccount:<namespace>:<name>`, e.g., `system:serviceaccount:identity-lab:metadata-reader`.

**5. Can a Pod have multiple ServiceAccounts, one per container?**  
In the standard model, `serviceAccountName` is set at the Pod level. Explicit token mounts can limit which containers receive credentials, but do not create independent Pod SAs per container.

**6. Does a ServiceAccount token automatically permit reading Secrets?**  
No. Tokens authenticate; RBAC and authorization controls govern Secret read access.

**7. Where is `automountServiceAccountToken` declared?**  
On the ServiceAccount or Pod spec; the Pod setting takes precedence if both are specified.

**8. Does `automount: false` delete the SA's RoleBindings?**  
No. It mainly avoids automatically mounting the API token into containers; grants remain intact.

**9. If Pod field is `true` and SA field is `false`, what happens?**  
The Pod typically overrides and allows automatic token mounting. Enforcing no-mount requires admission/baseline policies.

**10. Why can an SA showing `SECRETS 0` still issue tokens to Pods?**  
Projected TokenRequest tokens are provisioned by kubelet at runtime without needing an auto-generated long-lived token Secret.

**11. How does TokenRequest differ from legacy Secret tokens?**  
TokenRequest is typically time-limited, bound to Pod/object, and audience-scoped; legacy Secret tokens are long-lived and harder to rotate.

**12. What does bearer authentication mean for tokens?**  
Anyone possessing a valid token string can attempt to impersonate that principal to systems accepting the token; raw tokens must therefore be protected like Secrets.

**13. Is Base64url in a JWT encryption?**  
No. The payload can be decoded; token security relies on signature/issuer/expiry/audience and keeping the credential confidential.

**14. What do `iss` and `sub` represent?**  
`iss` is the issuer/trust domain; `sub` is the principal (typically SA namespace/name). Two clusters with identically named SAs do not share trust by default.

**15. Why must `aud` be verified?**  
So a token is accepted only by its intended system; preventing a `kube-apiserver` token from being wrongly accepted by a broker or another app.

**16. What is `exp`?**  
The token's expiration timestamp; clients/verifiers must validate it alongside `nbf` and issuer/signature.

**17. How long does a default projected token live?**  
Typically a requested duration of around one hour in many Kubernetes versions; actual lifetime depends on token/API server policy. Inspect `exp` only via approved secure means if genuinely needed—never paste tokens onto public sites.

**18. Does kubelet rotate tokens?**  
Yes for projected ServiceAccount tokens; apps must re-read the refreshed file or use a client library supporting rotation.

**19. Why is using `subPath` for token projections risky?**  
Files mounted via `subPath` may not receive updates from the projected volume, leaving the app with a stale token and 401 errors.

**20. If a Pod is deleted, is a Pod-bound token still valid?**  
`kube-apiserver` can invalidate the token based on object lifecycle, potentially with grace semantics. An offline JWT relying party does not automatically know the Pod was deleted before `exp`.

**21. What is TokenReview used for?**  
For the API server to verify a bearer token against issuer/signature/audience/lifecycle and return the authentication result to an authorized verifier.

**22. Does TokenReview returning `authenticated=true` automatically grant secret broker permissions?**  
No. The broker must still check secret path/action authorization for the authenticated workload identity.

**23. When is offline JWKS validation used instead of TokenReview?**  
When scaling/trust/latency warrant it, accepting the risk of not seeing bound-object revocation before `exp`, with compensating controls and strict issuer/audience checks.

**24. How do `Role` and `ClusterRole` differ?**  
`Role` defines namespaced rules; `ClusterRole` can hold cluster-scoped rules or be reused via RoleBinding/ClusterRoleBinding.

**25. How do `RoleBinding` and `ClusterRoleBinding` differ?**  
`RoleBinding` grants permissions within its namespace; `ClusterRoleBinding` can grant permissions cluster-wide.

**26. Does RBAC have deny rules to override allows?**  
RBAC is generally allow-additive. Another grant can widen permissions even if the Role you inspected is very narrow.

**27. Why is `resourceNames` useful when reading a ConfigMap?**  
It limits `get` to a specific name; however, understand API semantics constraints for `list`/`watch`/`create`.

**28. Why is `get secrets` dangerous even though it is read-only?**  
Secrets can hold credentials; reading them exposes authentication data usable to pivot to other systems.

**29. Why can someone with `create pods` escalate privileges indirectly?**  
They can run a Pod referencing a sensitive SA/Secret in the namespace if admission/RBAC do not forbid that selection.

**30. Does `pods/exec` permission relate to tokens?**  
Yes. Someone with exec into a Pod can read mounted files/credentials from the process if permissions allow; it requires auditing and least privilege.

**31. Who does `kubectl auth can-i --list` check by default?**  
The current `kubectl` user/context, not a Pod's SA. Checking an SA requires authorized impersonation or appropriate authorization reviews.

**32. Why should `kubectl create token` not be run casually for debugging?**  
Because it prints a real bearer credential to stdout, risking leaks via terminal logs/screenshots/CI; prefer `auth can-i` and metadata reviews where possible.

**33. Why does HTTP 401 differ from 403?**  
401 typically indicates authentication/token/issuer/aud/expiry issues, whereas 403 typically indicates authorization denied after identity recognition. Always check proxy/API response context.

**34. When an app gets 401 after running for a long time, what should be checked?**  
Token projection rotation, file caching, `subPath`, API client refresh, and clock skew; never create a long-lived token as a quick fix.

**35. Is an ImagePullSecret a ServiceAccount token?**  
No. Registry pull credentials let kubelet pull images; Kubernetes API bearer tokens have separate audience/identity and RBAC.

**36. Does Kubernetes RBAC automatically grant AWS S3/GCS/Blob permissions?**  
No. Cloud IAM/workload identity federation is a separate trust/policy system; an SA may serve as an input, but separate association/IAM is needed.

**37. When using GKE/EKS/AKS workload identity, is least privilege still required?**  
Yes. Short-lived federation removes static keys, yet an over-broad cloud role remains dangerous when a Pod is compromised.

**38. Does a NetworkPolicy egress deny replace RBAC?**  
No. Copied Pod tokens can be used from elsewhere; node/host traffic has exceptions; underlying rights must be minimized.

**39. When should `automountServiceAccountToken: false` be used?**  
Whenever a container does not need Kubernetes API credentials; still verify explicit projections, cloud identities, and Pod creation permissions.

**40. Is a service mesh mTLS/SPIFFE identity always a Kubernetes API token?**  
No. SVIDs/certs and SA JWTs may intersect in trust bootstrapping, yet represent distinct credential types and permissions.

**41. Why can a sidecar in the same Pod impact an SA token?**  
A Pod shares its ServiceAccount; auto-mounted tokens generally reach relevant containers, and a compromised sidecar can abuse readable credentials.

**42. Why does a RoleBinding on `default` have a wide blast radius?**  
Any Pod in that namespace omitting an SA generally uses `default` and can inherit those permissions.

**43. When a token is logged, is deleting the Pod enough?**  
Not necessarily. Account for log copies, offline broker checks, IAM sessions, legacy credentials, read Secrets, and downstream revocation.

**44. What is good evidence to determine whether an SA is over-privileged?**  
All Roles/ClusterRoles/Bindings/groups, policy revisions, `auth can-i` for the exact subject by an authorized reviewer, and timestamped Kubernetes audit behavior.

**45. What is the ultimate goal of protecting ServiceAccounts?**  
Each workload has the exact identity/credential and **only** the permissions it needs, with minimal exposure, proper expiry/audience, easy monitoring/revocation, and no escalation path from a Pod to the cluster or cloud.

## 26. Production Readiness Checklist: ServiceAccounts and Tokens

### 26.1. Inventory and Identity Selection

- [ ] Every Deployment/Job/CronJob/Pod has a verified owner, namespace, image digest, and effective ServiceAccount.
- [ ] Workloads **needing** the Kubernetes API are cataloged; those that do not receive no default token per policy.
- [ ] Workloads with different permission sets use separate ServiceAccounts instead of one broad shared SA.
- [ ] The `default` ServiceAccount holds no broad permissions; Pod creators do not implicitly rely on `default` outside policy.
- [ ] Pod/SA `automountServiceAccountToken` has correct precedence, enforced via admission where needed.
- [ ] Explicit `serviceAccountToken` projections are inventoried by audience, mount path, expiration, and containers.
- [ ] No non-API Pod runs `automount: true` merely from an unreviewed Helm chart default.
- [ ] No unowned or workload-less ServiceAccount retains high privileges outside lifecycle policy.
- [ ] System diagrams distinguish API identity, registry pull identity, cloud IAM, and service mesh identity.
- [ ] Cloud workload identity annotations/labels are protected via RBAC/admission and owner approval.

### 26.2. Token Lifecycle and Secret Hygiene

- [ ] Pods use short-lived TokenRequest/projected bound tokens when Kubernetes API access is required.
- [ ] Legacy ServiceAccount token Secrets are inventoried, scheduled for migration, and kept only under documented exceptions.
- [ ] Token issuer, audiences, requested expiration, and kubelet rotation are understood for the cluster version.
- [ ] Apps use Kubernetes API clients with TLS CA verification and projected token reload support.
- [ ] Projected token files are never mounted via `subPath` that prevents updates.
- [ ] Tokens are never copied into ENV, Dockerfiles, Git, ConfigMaps, CI logs, app logs, traces, or artifacts.
- [ ] Token mounts target only required containers, with file permissions/non-root compatibility verified.
- [ ] `insecure-skip-tls-verify`, `verify=False`, or plaintext HTTP are never used to transmit bearer tokens.
- [ ] Authorization headers/JWTs/TokenReview bodies are redacted in applications/gateways/telemetry.
- [ ] JWT verifiers validate `iss`, `aud`, `exp`, `nbf`, signature, and subject allowlists properly.
- [ ] Where Pod-lifecycle revocation is required, TokenReview/live validation or compensating controls for offline JWTs are implemented.
- [ ] Exposed bearer token log retention and downstream cloud/broker credentials have documented revocation strategies.
- [ ] No manually created long-lived SA tokens exist without an owner, expiry exception, or rotation plan.

### 26.3. Kubernetes RBAC Least Privilege

- [ ] Each SA's permissions are specified by exact apiGroup/resource/subresource/verb/namespace/resourceNames.
- [ ] Only `get` for specific resource names is granted when the app does not need `list`/`watch`.
- [ ] `get/list/watch secrets` is never granted without an approved use case.
- [ ] `create pods`, `pods/exec`, `pods/portforward`, and `tokenreviews` are not granted to ordinary apps unnecessarily.
- [ ] No `cluster-admin` RoleBindings or broad ClusterRoleBindings exist for workload SAs.
- [ ] All RoleBindings/ClusterRoleBindings/group grants are reviewed, not just a similarly named Role.
- [ ] `impersonate`, `bind`, `escalate`, and RBAC mutation paths are reviewed.
- [ ] Users/controllers able to create/edit Pods/Deployments cannot arbitrarily pick privileged SAs/Secrets in sensitive namespaces.
- [ ] Admission/namespace segmentation protects high-privilege SAs.
- [ ] Namespace labels/ServiceAccount annotations serving as trust identifiers are protected from tenant self-service changes.
- [ ] Positive authorization tests cover permitted actions and negative tests cover forbidden actions.
- [ ] Reviewers run `auth can-i --as=...` with scoped/approved impersonation rights without issuing raw tokens.
- [ ] RBAC changes require audit/approval and monitoring alerts on unexpected privilege expansion.

### 26.4. Runtime and Network Defenses

- [ ] Pods run non-root, drop capabilities, enable seccomp/LSM, and use read-only rootfs where appropriate.
- [ ] Containers never mount host Docker/CRI sockets, kubelet credentials, or sensitive `hostPath`s.
- [ ] Pod exec/debug/ephemeral container permissions are restricted and audited.
- [ ] Sidecars in the same Pod share compatible trust levels or are separated into distinct Pods/SAs.
- [ ] Secrets/ConfigMaps do not unintentionally inject credentials via volumes/env/logs.
- [ ] NetworkPolicy egress to Kubernetes API/broker/cloud endpoints is managed without replacing RBAC.
- [ ] No public debug/admin listeners exist that could expose tokens or SA identities.
- [ ] Runtime monitoring/cgroups/logging reduce an attacker's ability to extract/exfiltrate credentials via RCE.
- [ ] Image provenance, registry permissions, and vulnerability remediation are maintained alongside identity policy.
- [ ] Untrusted CI PRs cannot use production ServiceAccounts/cloud identities or high-privilege namespaces.

### 26.5. External Brokers and Cloud Identity

- [ ] Secret brokers accept only exact allowlisted issuers, audiences, and SA/namespace subjects.
- [ ] TokenReview is used when current Pod/SA existence must be verified; external verifiers have proper auth, least privilege, and rate limits.
- [ ] If offline OIDC JWT validation is used, revocation gaps and key-rotation/caching policies are documented.
- [ ] Cloud IAM roles/trust subjects/audiences/cluster issuers are no broader than the workload requires.
- [ ] Cloud Owner/Admin/`S3*` are never granted simply because a Kubernetes SA can read a ConfigMap.
- [ ] Alerts fire when workload identity annotations, IAM trust associations, or broker policies change.
- [ ] Downstream sessions/short-lived credentials have appropriate TTLs/revocation/runbooks.
- [ ] `imagePullSecrets` and ServiceAccount API tokens are managed separately, never giving registry push credentials to pull-only apps.

### 26.6. Monitoring, Incident Response, and Availability

- [ ] Kubernetes audits track SA usernames, verbs, resources, decisions, and timestamps without logging raw JWTs.
- [ ] Alerts detect SAs accessing Secrets, creating Pods, or changing RBAC outside baseline behavior.
- [ ] Client metrics distinguish 401s from token rotation, 403s from RBAC, TLS/CA errors, and API outages.
- [ ] Token refresh and 401 handling are tested for Pods outliving a single TTL.
- [ ] Legacy credential migrations avoid random outages using canary rollouts and rollbacks.
- [ ] When token exposure is suspected, designated owners handle RBAC narrowing, Pod replacement, and broker/cloud session revocation.
- [ ] Evidence retention/forensic controls prevent credentials from leaking into public logs/tickets.
- [ ] `PASS/FAIL/UNKNOWN` definitions exist for unverified token issuance/exchange paths.
- [ ] SLOs remain met after reducing permissions, disabling automount, and changing credential providers.
- [ ] Re-reviews trigger upon changing images, namespaces, Helm charts, ServiceAccounts, RBAC, cloud federation, or Kubernetes versions.

### 26.7. ServiceAccount Review Record Template

~~~text
WORKLOAD IDENTITY REVIEW
Review ID / UTC timestamp:
Cluster / namespace / workload / owner:
Image digest / application revision:
Pod UID / ServiceAccount name:
ServiceAccount username:

TOKEN ACCESS:
  Kubernetes API needed? yes/no
  SA automount:
  Pod automount:
  Effective projected volume & mount path:
  Explicit serviceAccountToken audience/path/expiry:
  Legacy Secret-based token present?:
  Applications/sidecars that can access token:
  Token rotation behavior and client library:
  CA/TLS verification:

AUTHORIZATION:
  Required Kubernetes API verbs/resources/namespaces:
  Effective RoleBindings and ClusterRoleBindings:
  Secret read permissions:
  Pod create/exec/portforward permissions:
  Impersonate/bind/escalate permissions:
  Positive/negative auth can-i results:
  Pod creators able to select SA?:

EXTERNAL TRUST:
  Broker issuer/subject/audience and verification method:
  Offline JWT lifecycle caveats:
  Cloud role/federation association:
  ImagePullSecret scope:
  Downstream token/secret TTL and revoke process:

SECURITY / RUNTIME:
  Non-root/capabilities/seccomp/network policy:
  Header/token log redaction:
  Node/hostPath/runtime socket protections:
  Audit alerts and expected API behavior:

VALIDATION:
  Desired config revision:
  Effective Pod metadata and SA YAML:
  Verified Kubernetes version/admission behavior:
  Token presence checked WITHOUT reading its bytes:
  Test scope and results:
  Missing evidence / UNKNOWNs:
  PASS / FAIL / UNKNOWN:

REMEDIATION:
  Policy owner / approver / deadline:
  Exception scope and expiry:
  Rotation/revoke/runbook references:
  Next review trigger:
~~~

Never put tokens or Secret values into the template. Link to records protected by access controls. If lacking permission to inspect cluster-wide RoleBindings or provider IAM associations, record `UNKNOWN` rather than asserting the ServiceAccount holds only the permissions visible in application YAML.

### 26.8. Review Acceptance Criteria

**PASS:** SA identity and effective automount, token type/audience/lifecycle, effective RBAC, and cloud/broker mappings (if any) have been verified; unauthorized actions are denied, permitted paths work, and no tokens are logged.

**FAIL:** Invalid wildcard/`cluster-admin` grants exist, unmanaged legacy credentials remain, unneeded tokens are mounted against policy, verifiers skip audience checks, or untrusted actors can use privileged SAs.

**UNKNOWN:** Lacking permissions to inspect RoleBindings/Cloud IAM, CNI/issuer behavior, or validation not yet run. Unknowns have an owner, deadline, and temporary risk mitigation—never converted to PASS by guessing.

## 27. Official References and Version Verification

This lesson interprets concepts from upstream Kubernetes documentation. The official links below serve as starting points to verify cluster/kubelet/API behavior by version. **Never copy command guidance from another version into production without sandbox testing.**

| Source | Content to verify | Link |
| --- | --- | --- |
| Kubernetes — Service Accounts | ServiceAccount identity, JWT tokens and audiences, authentication options | [Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) |
| Kubernetes — Managing Service Accounts | TokenRequest, projected bound tokens, object lifecycle, legacy Secret token management | [Managing Service Accounts](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/) |
| Kubernetes — Configure Service Accounts for Pods | `serviceAccountName`, `automountServiceAccountToken`, and TokenRequest workflows | [Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/) |
| Kubernetes — Projected Volumes | `serviceAccountToken` projection, `audience`, `expirationSeconds`, `subPath`/update constraints | [Projected Volumes](https://kubernetes.io/docs/concepts/storage/projected-volumes/) |
| Kubernetes — RBAC | Role/ClusterRole/Bindings, `resourceNames`, service account permissions, subresources | [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) |
| Kubernetes — RBAC Good Practices | Least privilege, Pod creation escalation, identity protection, namespace scope | [RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/) |
| Kubernetes — Authorization | How requests are authorized, privilege escalation via workloads | [Authorization](https://kubernetes.io/docs/reference/access-authn-authz/authorization/) |
| Kubernetes — Authentication | Authentication methods and token validation flows | [Authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/) |
| Kubernetes — Pod Security Standards | Baseline/restricted Pod security controls complementing RBAC | [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) |

### 27.1. Behaviors Not to Assume Invariant Across Versions

- **Token lifetime:** Requested `expirationSeconds`, API server maximums/policies, and actual `exp` may differ. Check version/issuer config.
- **Legacy tokens:** Kubernetes v1.24+ does not auto-generate long-lived token Secrets as before; cleaner/tracking behavior varies across releases and token categories.
- **Bound object types:** Pod/Secret/Node and token-bound object support can evolve across Kubernetes releases.
- **Pod deletion/invalidation:** `kube-apiserver` and TokenReview may handle deletion states/grace behaviors differently from an assumption of "instant JWT invalidation."
- **Projected volume permissions:** UID/mode/ownership behavior and features vary with kubelet/kernel versions; test with non-root images.
- **Admission changes:** ServiceAccount admission/defaulting and custom webhooks may add/remove mounts; inspect the effective Pod.
- **RBAC extensions:** Built-in roles, aggregated roles, additional authorizers, and audit configs depend on the cluster.
- **Cloud federation:** GKE/EKS/AKS issuers/audiences/webhooks/agents/SDKs differ; consult matching provider/version docs.

### 27.2. Reference Usage Checklist

1. Record Kubernetes control-plane/node/kubelet versions and runtime distro/vendor.
2. Select documentation matching the release rather than assuming `latest` describes every cluster.
3. Document issuer URL, API audiences, and TokenRequest policy in the trust design.
4. Correlate `automount`/SA/Pod token mounts post-admission.
5. Use `auth can-i` or authorization review **for the exact subject** to check RBAC.
6. For brokers/providers, verify actual trust policies, not just JWT payloads.
7. Retain evidence references and owners so checks are repeatable after upgrades.

### 27.3. Why Reference the Right Layer?

When a Pod gets 403, **RBAC docs** help find the exact verb/namespace; when getting 401 after an hour, **projected volumes/TokenRequest docs** help more; when an external broker fails to revoke a deleted Pod's token, **TokenReview vs. OIDC docs** explain the gap. For cloud API 403s, read **cloud IAM federation** docs rather than granting Kubernetes `cluster-admin`. Consulting the right layer prevents introducing new vulnerabilities while fixing operational errors.

## 28. Conclusion: Workload Identity Requires Boundaries, Evidence, and Lifecycle

**A ServiceAccount is a Pod's Kubernetes identity; a token is the credential proving that identity; RBAC is the mechanism granting API permissions.** These three components must be designed together. For Pods that do not call the Kubernetes API, prefer **disabling automatic token mounting** and keeping ServiceAccounts with minimal or no API permissions. For workloads that genuinely require permissions, assign a **dedicated ServiceAccount**, short-lived **Pod-bound TokenRequest tokens**, a restricted audience, and Roles/RoleBindings limited strictly to needed resources and actions.

Never treat `SECRETS 0`, `serviceAccountName: default`, `automountServiceAccountToken: false`, or a Role named "read-only" as comprehensive proof. Inspect **effective Pod volumes**, Pod/ServiceAccount precedence, all RBAC bindings, Pod creation/SA selection permissions, client-side token refresh, network/API authorization, and cloud/broker trust. An exposed token can create a large blast radius if RoleBindings or cloud federation are overly broad; conversely, withholding tokens from non-API Pods shrinks the attack surface without breaking legitimate Kubernetes API consumers.

During an incident, distinguish **token presence, token exposure, token usage, and successful unauthorized access**. Narrow permissions, fix the leakage source, manage Pod/SA lifecycles, legacy tokens, and downstream sessions, protect audit evidence, and verify recovery. Deleting a Pod may invalidate bound tokens at `kube-apiserver`, yet external offline JWT verifiers or cloud brokers may follow different revocation timelines and mechanisms.

Within **DEVSECOPS_CONTAINER_SECURITY**, workload identity is part of defense in depth alongside **image provenance, vulnerability scanning, registry security, Linux least privilege, Kubernetes Pod policies, NetworkPolicy, secrets management, runtime monitoring, and incident response**. The ultimate goal is that **every Pod receives only the identity and credentials it needs, with least privilege that can be measured, audited, rotated, and revoked—so a compromised container cannot easily become control over the entire cluster or cloud**.
