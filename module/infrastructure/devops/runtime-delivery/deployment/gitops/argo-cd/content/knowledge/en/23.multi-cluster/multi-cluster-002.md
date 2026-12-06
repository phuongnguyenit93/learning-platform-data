# Choosing Cluster Authentication Mechanisms and Service Account Permissions

When Argo CD manages multiple clusters, each connection to a Kubernetes API requires an authenticated identity and a set of permissions granted on the target cluster. Argo CD login permissions, Git repository access permissions, and Kubernetes API call permissions are separate layers. Granting the right layer enables application deployment while limiting the blast radius if a configuration is misapplied or a credential is leaked.

This lesson focuses on selecting a target cluster authentication mechanism, designing service account permissions, verifying effective permissions, and operating the credential lifecycle. In a GitOps flow, Git holds the desired state; credentials and Kubernetes authorization determine what changes Argo CD can turn that state into on the cluster.

The examples use namespaces and names for lab purposes. Always verify the actual Argo CD, Kubernetes, CRD, image, and cloud service versions before use.

## 1. Three identities to distinguish

A system may simultaneously have three different service accounts or principals:

| Identity | Where it lives | Role |
|---|---|---|
| Argo CD component service account | Management cluster, e.g., `argocd` namespace | Allows Argo CD Pods to access the management cluster API or participate in workload identity |
| Identity Argo CD uses on the target cluster | ServiceAccount on the target cluster or a cloud principal accepted by the target API | Read state and create, modify, or delete permitted resources |
| Application service account | Workload namespace on the target cluster | Allows application Pods to access the Kubernetes API or other services |

Example:

~~~text
Management cluster:
  argocd/argocd-application-controller

Target cluster:
  argocd-access/argocd-payments      ← deployment identity
  payments/payments-api            ← application runtime identity
~~~

The fact that the `application-controller` Pod runs with the first service account does not mean the target cluster's Kubernetes API recognizes it as that first service account. Argo CD can use a token for `argocd-payments` or use workload identity to obtain credentials for a cloud role.

Similarly, `spec.template.spec.serviceAccountName` in an application Deployment specifies the identity of the application Pods. It does not choose the credential Argo CD uses to apply the Deployment.

~~~mermaid
flowchart LR
    U["User / CI"] -->|Argo CD API and RBAC| A["Application in Argo CD"]
    G["Git / Helm / Kustomize"] --> A
    A --> C["Application controller"]
    C -->|Cluster registration credential| K["Target cluster Kubernetes API"]
    K -->|Authorization + admission| W["Application resources"]
    W --> P["Pod using workload ServiceAccount"]
~~~

A cluster registration is typically a shared connection configuration for Applications selecting that connection. Each user clicking Sync is not translated by default into a separate Kubernetes principal on the target. When auditing is needed, correlate Argo CD audit logs with target audit logs by Application, timestamp, and request; target audit logs generally see the deployment identity.

## 2. Model for evaluating a connection

Evaluate five questions in order:

1. **Network path:** Can the required Argo CD component reach the API endpoint?
2. **TLS:** Does the endpoint present a valid certificate matching the configured CA and hostname?
3. **Authentication:** Which principal does the API accept the credential as?
4. **Authorization:** What is that principal allowed to do in which namespaces and on which resources?
5. **Deployment policy:** Do Argo CD and admission allow the specific manifest?

Do not use `insecure: true` to fix a permission error. Do not grant `cluster-admin` to fix DNS. Do not alter an IAM trust policy when the real fault is a RoleBinding in the wrong namespace.

A request can pass authentication and then be rejected by Kubernetes RBAC, a platform authorizer, or admission. "Token is not expired" does not mean "has permission to sync".

## 3. Choosing an authentication mechanism based on operational capability

### 3.1. Comparison table

| Mechanism | Best fit | Operational requirements |
|---|---|---|
| Target ServiceAccount bearer token | Labs, simple integrations, environments without suitable federation | Know which SA owns the token, expiration, replacement, and revocation path |
| Dynamically fetched short-lived token | Systems with a trusted credential issuer | Re-fetch before/after expiration, handle audience and issuer failures |
| Workload identity and cloud role | Cloud environments supporting Pod identity | Trust the right subject, grant target permissions, configure plugin and refresh |
| Client certificate and private key | PKI with suitable issuance, rotation, and revocation processes | Protect key, track expiration, understand API server revocation behavior |
| Interactive user credential | Administrative operations from a personal workstation | Generally unsuitable for a controller running unattended |

No single choice fits every cluster. A solid federation setup can reduce long-lived secret storage, yet still fail if only one replica has the right token mount or if an IAM role is overly broad.

The deciding question is: "After the current credential expires, is revoked, or the Pod restarts, by what path does the system recover, and who can verify that path?"

### 3.2. Short-lived tokens do not auto-renew when copied into a Secret

Kubernetes supports TokenRequest and time-bound projected tokens. Kubelet can rotate a token mounted into a Pod via projection. This does not automatically change a token value copied into `bearerToken` in an Argo CD cluster Secret.

Example:

~~~text
kubectl create token argocd-payments --duration=30m
             ↓
copy JWT value into cluster Secret
             ↓
Argo CD uses that same value
             ↓
token expires: new requests may be rejected
~~~

Using short-lived tokens long-term requires a real refresh path: an exec credential plugin, a federation mechanism, or a controlled Secret-updating service. If the renewal service itself only holds the soon-to-expire token and has no independent re-issuance authority, the design can lock itself out.

The duration requested via `--duration` is not a guarantee that the API server issues a token matching to the exact second. Track actual expiration and re-issuance capability. Audience must match the API receiving the token; a token issued for another service is not automatically valid for the Kubernetes API. [Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/), [kubectl create token](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_create/kubectl_create_token/).

### 3.3. Long-lived tokens are a lifecycle decision

Kubernetes no longer automatically creates a permanent token Secret for every ServiceAccount as in older versions. Manually creating a `kubernetes.io/service-account-token` Secret still exists; do not confuse it with a time-bound TokenRequest.

In the referenced Argo CD `v3.6.0` source code, the CLI branch using a target ServiceAccount invokes a helper that gets or creates a long-lived token Secret. Therefore:

- Do not claim every credential created by `argocd cluster add` expires after one hour.
- Do not claim a newly created ServiceAccount on modern Kubernetes always has `.secrets[0]` containing a token.
- Do not treat "CLI added the cluster successfully" as having a rotation design.

Document the credential owner, storage location, rotation cadence, proof that the old token is unusable, and leak response steps. [Cluster CLI code v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/cmd/argocd/commands/cluster.go), [clusterauth helper](https://github.com/argoproj/argo-cd/blob/v3.6.0/util/clusterauth/clusterauth.go).

### 3.4. Exec credential plugin

Argo CD cluster config supports `execProviderConfig` to run a binary that retrieves credentials. This configures the Argo CD runtime, not just the workstation running the CLI.

Illustrative structure:

~~~json
{
  "execProviderConfig": {
    "command": "approved-k8s-auth",
    "args": ["get-token", "--target", "production-eu"],
    "apiVersion": "client.authentication.k8s.io/v1beta1"
  },
  "tlsClientConfig": {
    "insecure": false,
    "caData": "<BASE64_PEM_CA>"
  }
}
~~~

`approved-k8s-auth` is a placeholder name; this example cannot run unless you build the corresponding binary. The plugin must exist in the image, return an `ExecCredential` matching a version/protocol supported by the client, run non-interactively, and report accurate expiration.

Test all of the following cases:

- Valid credential is reused before expiration.
- Expired credential triggers the client to call the plugin for a fresh one.
- Newly started Pod has no cache yet.
- Another replica needs the same connection.
- Metadata/STS/identity endpoint is temporarily unreachable.
- Plugin is missing its binary, lacks permission to read a token file, or has wrong environment variables.

Do not send stdout containing credentials to centralized debug logs. Anyone allowed to modify a cluster Secret with `execProviderConfig` can influence which binary and arguments run in the runtime; permission to modify that Secret must be treated as sensitive.

The client-go protocol defines `expirationTimestamp` and requires the `ExecCredential` version to match the configuration. Use capabilities Argo CD actually supports rather than copying every field of a user's kubeconfig verbatim. [Kubernetes credential plugins](https://kubernetes.io/docs/reference/access-authn-authz/authentication/#client-go-credential-plugins).

### 3.5. Cloud workload identity

Typical chain:

~~~text
Argo CD Pod ServiceAccount
    → projected identity / platform identity mechanism
    → cloud role or cloud service account
    → credential accepted by the target Kubernetes API
    → authorization on the target cluster
~~~

Different steps are often grouped together as "granting cloud permissions" but must be verified independently:

| Platform | What must be clarified |
|---|---|
| EKS | Pod identity, permission to assume target role, target access entry or mapping, access policy/Kubernetes group, namespace permissions |
| GKE | Identity used to obtain access token, required IAM, API server permissions, and Kubernetes RBAC per the active model |
| AKS | Microsoft Entra authentication, workload federation, whether authorization mode is Azure RBAC or Kubernetes RBAC, and permission scope |

In EKS, access entries can attach access policies or Kubernetes groups. Having an IAM role and being able to call STS does not automatically allow modifying a Deployment. [EKS access entries](https://docs.aws.amazon.com/eks/latest/userguide/access-entries.html).

GKE and AKS also separate identity, API authentication, and authorization functions. [GKE API server authentication](https://docs.cloud.google.com/kubernetes-engine/docs/how-to/api-server-authentication), [AKS access and identity](https://learn.microsoft.com/en-us/azure/aks/concepts-identity).

Argo CD documentation includes specific configurations for `awsAuthConfig` and `argocd-k8s-auth`. Do not mix GitHub App token configuration for repositories with EKS/GKE/AKS credentials: they serve different APIs. [Cluster authentication in Declarative Setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#clusters).

Grant identity to the components that genuinely need to call the target or credential-issuing system according to feature flows and version. `application-controller` is the primary component managing workloads; `argocd-server` may need access for features like logs; other features have their own requirements. Do not assume an annotation on one ServiceAccount automatically applies to every Pod or every component.

### 3.6. Client certificate

If the API server accepts client certificates, cluster config can provide `certData` and `keyData` along with the CA verifying the server.

Distinguish clearly:

- `caData` verifies the API server's certificate.
- `certData/keyData` are the credentials the client presents so the API server authenticates the client.
- The identity and groups inside the client certificate must be granted appropriate permissions.
- Rotating the server CA and rotating the client certificate are two separate tasks.

There must be an expiration date, re-issuance workflow, and revocation mechanism confirmed with the platform. Do not assume you can immediately invalidate any given client certificate merely by deleting a RoleBinding; that action may remove permissions, but it does not necessarily stop the certificate from authenticating.

## 4. Bootstrap permissions and runtime permissions must be separated

When adding a cluster, there are two categories of work:

| Category | Examples | Who should perform it |
|---|---|---|
| Connection bootstrap | Create management namespace, SA, Role/Binding, issue credential, configure trust | Platform admin or a controlled bootstrap pipeline |
| Deployment runtime | List/watch state, apply/patch resources, permitted prunes | The identity Argo CD uses continuously |

Argo CD does not need to keep all permissions used to establish the connection. If a bootstrap pipeline needs to create a ClusterRoleBinding, it does not follow that the runtime service account also needs that permission.

In the default branch of `argocd cluster add` on the referenced release, when an existing SA is not specified, the CLI may create `argocd-manager` with cluster-wide wildcard permissions or wildcard permissions within the selected namespace. Specifying `--namespace` limits the namespace scope of the bootstrap branch, but does not turn an in-namespace wildcard into a minimal permission set for a single application.

If you pre-create the SA and permissions, a command looks like:

~~~bash
argocd cluster add target-payments \
  --name payments-prod \
  --service-account argocd-payments \
  --system-namespace argocd-access \
  --namespace payments
~~~

Here `target-payments` is the kubeconfig context on the operator machine; `--system-namespace` specifies the namespace containing the SA to use; `--namespace payments` is the registered management scope. Verify exact release semantics before running.

In the referenced existing-SA branch, the CLI retrieves a credential for that SA instead of building an application-level wildcard Role. The bootstrap operator still needs the permissions required for the helper to retrieve/create the token Secret and submit the registration configuration to Argo CD. The command itself does not generate a least-privilege permission set tailored to the application manifests. [argocd cluster add](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_add/).

For production using federation, declarative registration with appropriate cloud configuration can avoid the long-lived SA token branch. Choose a single clear source controlling credentials so the CLI and a Secret-managing controller do not continually overwrite each other.

## 5. Building permissions by task, resource, and scope

### 5.1. Role, ClusterRole, and Binding

In Kubernetes RBAC:

- `Role` describes permissions within a single namespace.
- `ClusterRole` can describe cluster-scoped resources, non-resource URLs, or a reusable permission set for namespaced resources.
- `RoleBinding` grants permissions in the binding's namespace, even when it references a ClusterRole.
- `ClusterRoleBinding` grants permissions cluster-wide.

An SA can live in `argocd-access` and be granted permissions via a RoleBinding in `payments`. The binding must record the exact namespace of the SA subject.

RBAC is additive across matching bindings and has no deny rules in the standard RBAC model. Adding a restrictive Role does not narrow a `cluster-admin` permission already present in another binding. [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

### 5.2. Separating state-reading permissions from mutation permissions

An application may require:

| Operation | Commonly involved permissions | Notes |
|---|---|---|
| Observing state | `get, list, watch` | Cache typically requires list/watch, not just single-object get |
| Creating resources | `create` | Only for kinds that need to be managed |
| Applying changes | `patch` and/or `update` | Depends on sync method and operations |
| Prune, hooks, or replace | `delete` and corresponding re-creation permissions | Must also verify the end-of-lifecycle path |
| Viewing Pod logs | `get` on `pods/log` | Do not grant if the feature is unused |
| Pod interaction | Permissions on the corresponding subresource, e.g. `pods/exec` | Sensitive; do not bundle into general observation permissions |
| Creating namespaces | `create` on `namespaces` | Cluster-scoped resource; do not grant just because in-namespace permissions exist |
| Creating CRDs or ClusterRoles | Cluster-scoped permissions on corresponding kinds | Usually belongs to a separate platform pipeline |

Do not grant `update/status` on every kind just to observe health. Typically the controller for that resource updates status. Likewise, do not grant `deletecollection`, `impersonate`, `bind`, or `escalate` by default when the workload does not need them.

A Helm manifest can contain ClusterRoles, Namespaces, webhooks, or CRDs even when the main part is a Deployment. Inspect rendered output to design permissions; looking only at `destination.namespace` is not enough.

### 5.3. Small permissions with large consequences

Evaluate actual impact, not just verb names:

- Reading Secrets allows retrieving credential data within the readable scope.
- Creating or modifying workloads can allow running a container using another SA, mounting Secrets, or mounting sensitive volumes if admission does not block it.
- Permissions to create Roles/Bindings are subject to Kubernetes anti-escalation constraints, but granting `bind/escalate` can widen that capability.
- `create` on `serviceaccounts/token` allows requesting tokens for SAs within the permitted scope.
- Permissions to modify admission, CRDs, or privileged operators can have impact beyond the application namespace.

Therefore, do not claim "without `get secrets`, secrets definitely cannot be retrieved" if the identity can arbitrarily modify Pods/Deployments. Kubernetes RBAC does not restrict individual fields like `serviceAccountName` or `hostPath` inside a Deployment. Combine RBAC with admission, Pod Security, and namespace/identity isolation. [RBAC good practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/).

Restricting `resourceNames` is also not a general solution for the GitOps cache. It has limitations with top-level create, deletecollection, and requires matching field selectors for list/watch. Do not apply a single-name rule and assume every Argo CD list/watch flow will use that selector.

## 6. Argo CD restrictions complementing target permissions

A setup can enforce restrictions on both the Argo CD side and the Kubernetes side:

~~~text
User's Argo CD RBAC
      +
AppProject and source/destination/resource policies
      +
cluster registration scope
      +
target authorization and admission
~~~

These layers are not one single ACL:

| Layer | Primary decision |
|---|---|
| Argo CD RBAC | Which user/API client may operate Applications and Argo CD features |
| AppProject | Which sources, destinations, and resources an Application may use per Argo CD policy |
| Cluster registration | Endpoint, credential, and namespace/resource scope Argo CD is configured to manage |
| Target RBAC/cloud authorization | Which Kubernetes API calls the credential is authorized to make |
| Admission | Whether a specific manifest is accepted under content constraints |

The `namespaces` and `clusterResources` fields in the cluster Secret guide Argo CD's management scope; they do not modify RoleBindings on the target and do not revoke permissions from a token extracted and used directly.

`clusterResources: "false"` only carries registration semantics, particularly when a restricted namespace list is set. Do not use this field as proof that the principal cannot create a ClusterRoleBinding. That proof requires verifying authorization on the target.

Similarly, a project allowing one destination does not reduce the permissions of the target credential. If a token with cluster-wide permissions leaks, anyone holding the token can call the target API outside the Argo CD interface.

With project-scoped clusters, verify the effective policy of the running version. Scoping a registration can add effective destinations to a project; do not infer permissions solely from a visible `spec.destinations` snippet. If strong identity isolation is required between multiple tenants on the same cluster, design and test the corresponding registrations/instances separately; do not assume creating two entries for the same endpoint automatically gives each Application an independent credential as intended.

## 7. Cluster Secret: shape and protection

Structural example for a bearer token:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: target-payments-prod
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: cluster
type: Opaque
stringData:
  name: payments-prod
  server: https://api.payments.example.com:6443
  namespaces: payments
  clusterResources: "false"
  config: |
    {
      "bearerToken": "<INJECTED_CREDENTIAL>",
      "tlsClientConfig": {
        "insecure": false,
        "caData": "<BASE64_PEM_CA>"
      }
    }
~~~

This is a configuration shape, not a file to commit with real credentials. `stringData.config` is a JSON string. `caData` inside JSON base64-encodes the CA PEM content; `Secret.data` encoded by Kubernetes in base64 is another representation layer. Base64 is not security encryption.

Control the following:

- Who can read/list/watch Secrets containing credentials on the management cluster.
- Who can modify the endpoint, CA, project, or exec command of the registration.
- Who can create Pods or exec into Pods that have permission to read or use those credentials.
- Whether management cluster backups and restore workflows protect secrets.
- Whether the secret manager/encryption workflow preserves the rotation cycle.
- How to prevent tokens from appearing in logs, diffs, shell history, CI artifacts, or tickets.

CA and endpoint require integrity even though they are usually not secrets. Modifying the endpoint and trust config can redirect where Argo CD sends requests.

If a real token ever appeared in Git, deleting the file in a new commit does not invalidate the old token. Revoke/rotate the credential and handle Git history according to your organization's procedures.

## 8. Lab: target ServiceAccount managing only ConfigMaps in one namespace

This lab intentionally uses a manually issued short-lived token to clarify identity and permissions. It does not provide a production auto-renewal pipeline. If the token expires during the exercise, re-issue it in a controlled manner using the bootstrap identity and update the registration.

### 8.1. Environment and scope

Prepare:

- An Argo CD lab management cluster and a target lab cluster.
- A target API endpoint reachable by Argo CD Pods with a valid certificate; a localhost endpoint in a personal kubeconfig normally does not meet this requirement.
- Bootstrap permissions on the target to create the lab objects.
- Permissions to manage cluster Secrets, AppProjects, and Applications in the lab Argo CD.
- Bash, `kubectl`, and `jq`.
- A test repository with a `configmap` folder containing one ConfigMap.

Use two explicit contexts:

~~~bash
management_context=argocd-lab
target_context=target-lab

kubectl --context="$management_context" cluster-info
kubectl --context="$target_context" cluster-info
~~~

Do not use a production target. The runtime identity is not granted Namespace creation permissions; bootstrap pre-creates the lab namespaces:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: argocd-access-lab
---
apiVersion: v1
kind: Namespace
metadata:
  name: payments-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: argocd-configmap-lab
  namespace: argocd-access-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: argocd-configmap-lab
  namespace: payments-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: argocd-configmap-lab
  namespace: payments-lab
subjects:
  - kind: ServiceAccount
    name: argocd-configmap-lab
    namespace: argocd-access-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: argocd-configmap-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: argocd-configmap-lab-discovery
rules:
  - nonResourceURLs:
      - /api
      - /api/*
      - /apis
      - /apis/*
      - /version
      - /openapi/*
    verbs: ["get"]
  - apiGroups: ["authorization.k8s.io"]
    resources: ["selfsubjectaccessreviews"]
    verbs: ["create"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: argocd-configmap-lab-discovery
subjects:
  - kind: ServiceAccount
    name: argocd-configmap-lab
    namespace: argocd-access-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: argocd-configmap-lab-discovery
~~~

Save as `target-rbac-lab.yaml` and apply with the bootstrap identity:

~~~bash
kubectl --context="$target_context" apply -f target-rbac-lab.yaml
~~~

The ClusterRole here is for discovery and self-access evaluation. It does not grant write access to cluster-scoped resources or read access to ConfigMaps outside `payments-lab`. Some discovery/self-review permissions may already come from default bindings; the lab states explicitly what needs to be verified.

`automountServiceAccountToken: false` prevents auto-mounting tokens for Pods using the SA by default. It does not prevent bootstrap from requesting a TokenRequest for this SA.

### 8.2. Preparing cache behavior to respect restricted permissions

Argo CD needs to observe resource state. With a kind-restricted SA, list/watch errors can occur on unpermitted kinds if the controller configuration still tries to watch them.

In an isolated lab Argo CD instance, prepare the configuration:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
data:
  resource.respectRBAC: "strict"
~~~

This is a configuration snippet to merge into the existing ConfigMap, not an instruction to replace the entire ConfigMap containing other settings. Apply it through the lab instance's installation source and confirm the controller picked up the value per your version.

`strict` mode can use `SelfSubjectAccessReview` when list is denied; that is why the lab granted self-review create permission to the target principal. It does not grant extra resource permissions, does not prove patch/delete permissions just because list is allowed, and does not replace the checks below. If choosing resource inclusions/exclusions instead, scope kinds and boundaries appropriately for the lab instance. [Auto respect RBAC](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#auto-respect-rbac-for-controller).

Do not alter observation settings of a shared Argo CD instance solely for a lab without evaluating impact on other Applications.

### 8.3. Issuing a token and building a kubeconfig using only the lab identity

In a private terminal without shell tracing enabled, create a private temporary directory:

~~~bash
umask 077
lab_dir="$(mktemp -d)"

kubectl --context="$target_context" \
  -n argocd-access-lab create token argocd-configmap-lab \
  --duration=30m > "$lab_dir/token"
~~~

Check that the command succeeded and the file is non-empty; do not print the token. The lab does not auto-reissue the token; record the issuance timestamp and the actual expiration enforced by the platform.

Extract only the endpoint and CA from the target context without saving the full admin kubeconfig:

~~~bash
kubectl --context="$target_context" config view \
  --minify --flatten --raw -o json |
  jq '{
    server: .clusters[0].cluster.server,
    caData: .clusters[0].cluster["certificate-authority-data"]
  }' > "$lab_dir/target-metadata.json"
~~~

Verify both values are populated, the CA is right, and the endpoint is reachable from Argo CD. Do not copy usernames, client keys, admin certificates, or personal exec logins into the runtime configuration.

Create a dedicated kubeconfig using the lab token:

~~~bash
jq -n \
  --slurpfile metadata "$lab_dir/target-metadata.json" \
  --rawfile token "$lab_dir/token" '
  {
    apiVersion: "v1",
    kind: "Config",
    clusters: [{
      name: "target-lab",
      cluster: {
        server: $metadata[0].server,
        "certificate-authority-data": $metadata[0].caData
      }
    }],
    users: [{
      name: "argocd-configmap-lab",
      user: {
        token: ($token | rtrimstr("\n") | rtrimstr("\r"))
      }
    }],
    contexts: [{
      name: "target-lab",
      context: {
        cluster: "target-lab",
        user: "argocd-configmap-lab",
        namespace: "payments-lab"
      }
    }],
    "current-context": "target-lab"
  }' > "$lab_dir/kubeconfig"
~~~

This file contains a real credential and must be protected like a Secret. Use it to test both authentication and authorization; do not use the admin context as a proxy for runtime permissions.

### 8.4. Positive and negative permission checks

These commands test the actual token:

~~~bash
kubectl --kubeconfig="$lab_dir/kubeconfig" auth can-i \
  list configmaps -n payments-lab

kubectl --kubeconfig="$lab_dir/kubeconfig" auth can-i \
  patch configmaps -n payments-lab

kubectl --kubeconfig="$lab_dir/kubeconfig" auth can-i \
  delete configmaps -n payments-lab
~~~

Expect `yes`. Check ungranted permissions:

~~~bash
kubectl --kubeconfig="$lab_dir/kubeconfig" auth can-i \
  get secrets -n payments-lab

kubectl --kubeconfig="$lab_dir/kubeconfig" auth can-i \
  list configmaps -n default

kubectl --kubeconfig="$lab_dir/kubeconfig" auth can-i \
  create namespaces

kubectl --kubeconfig="$lab_dir/kubeconfig" auth can-i \
  create clusterrolebindings.rbac.authorization.k8s.io

kubectl --kubeconfig="$lab_dir/kubeconfig" auth can-i \
  create serviceaccounts/token -n argocd-access-lab
~~~

Expect `no`. Distinguish `no` from TLS errors, timeouts, or an expired credential. If any negative check returns `yes`, investigate other bindings, principal groups, or platform authorizers; a newly created low-privilege Role does not cancel an existing broad binding.

You can test with impersonation as an admin to diagnose RBAC, but that does not verify the real credential. When impersonating a service account, check corresponding groups and the tester's impersonation rights; a username-only check may differ from the real context. The lab uses the token directly to minimize this confusion.

### 8.5. Registering the cluster via Secret with the right scope

Create the JSON config in a private temporary file:

~~~bash
jq -n \
  --slurpfile metadata "$lab_dir/target-metadata.json" \
  --rawfile token "$lab_dir/token" '
  {
    bearerToken: ($token | rtrimstr("\n") | rtrimstr("\r")),
    tlsClientConfig: {
      insecure: false,
      caData: $metadata[0].caData
    }
  }' > "$lab_dir/cluster-config.json"

target_server="$(jq -r '.server' "$lab_dir/target-metadata.json")"
~~~

Create the registration on the management cluster—do not mistakenly create this Secret on the target:

~~~bash
kubectl --context="$management_context" -n argocd \
  create secret generic target-configmap-lab \
  --from-literal=name=target-configmap-lab \
  --from-literal=server="$target_server" \
  --from-literal=namespaces=payments-lab \
  --from-literal=clusterResources=false \
  --from-file=config="$lab_dir/cluster-config.json" \
  --dry-run=client -o json |
  jq '.metadata.labels = {"argocd.argoproj.io/secret-type":"cluster"}' |
  kubectl --context="$management_context" -n argocd \
    apply --server-side --field-manager=cluster-auth-lab -f -
~~~

The pipeline passes the Secret via stdin without printing the token. Any error in creation or apply must be handled before proceeding; do not treat an empty file or the final command succeeding as proof the entire pipeline succeeded.

Verify the registration through Argo CD and controller logs without dumping `config`. Confirm the URL is right, namespace is right, TLS connection works, and principal is right. A Successful connection state only proves part of the connectivity; you still need to test resource operations.

### 8.6. Deploying a ConfigMap with GitOps

The lab repository contains `configmap/configmap.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: authentication-lab
data:
  lesson: "cluster-auth"
  revision: "one"
~~~

Do not include Secrets, Namespaces, Deployments, Roles, or CRDs in this folder. Use a lab AppProject permitting only that repository, the chosen target endpoint, the `payments-lab` namespace, and the ConfigMap kind. Leave cluster-scoped resources disallowed.

An Application looks like:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: cluster-auth-lab
  namespace: argocd
spec:
  project: cluster-auth-lab
  source:
    repoURL: https://github.com/example/argo-cluster-auth-lab.git
    targetRevision: main
    path: configmap
  destination:
    name: target-configmap-lab
    namespace: payments-lab
~~~

The repository URL is a placeholder; replace it with a real repository and set up Git credentials separately if needed. The target namespace is already bootstrapped, so do not add `CreateNamespace=true`. There is no automated sync so the learner drives each operation deliberately.

Once AppProject and Application are prepared properly:

~~~bash
argocd app get cluster-auth-lab
argocd app diff cluster-auth-lab
argocd app sync cluster-auth-lab

kubectl --kubeconfig="$lab_dir/kubeconfig" \
  -n payments-lab get configmap authentication-lab
~~~

Change Git `revision: "one"` to `revision: "two"`, commit, then diff/sync again. Confirm the runtime token has sufficient permission to update and Argo CD observes the new state.

Perform a negative test at the Application level using a lab branch introducing an out-of-scope kind such as a Secret. Expect the AppProject or target authorization to block the change at the corresponding layer. If blocked by the AppProject first, that proves the AppProject layer works; the earlier `can-i` commands with the token verify target authorization independently.

### 8.7. Proving delete permissions and the credential cycle

To test pruning in the lab, delete the ConfigMap from Git and sync with prune after inspecting the diff:

~~~bash
argocd app diff cluster-auth-lab
argocd app sync cluster-auth-lab --prune
~~~

Depending on the source structure, a folder that completely disappears may cause a render error rather than successfully producing an empty resource set. Keep a valid source structure when designing the test. This is a manual sync with prune in the lab; verify the diff points to the exact ConfigMap to delete.

Confirm the ConfigMap is gone using the runtime token. If delete fails with Forbidden, do not grant a wildcard to bypass it; check the verb, namespace, identity, and effective rules.

Next, rehearse issuing a new token with the bootstrap identity, updating the private/config file, and updating the same registration Secret before the old token expires. Verify new requests and a reconciliation cycle with the new credential. The old short-lived token can usually still authenticate until it expires or is invalidated by a platform mechanism; updating the Secret does not automatically revoke every old copy.

Do not try to build a loop issuing new tokens using the runtime SA itself: the lab intentionally does not grant `create` on `serviceaccounts/token`. In production, the re-issuance path must be designed separately and controlled.

### 8.8. Cleaning up the lab in the right order

Clean up application resources while the target credential and permissions are still active. Wait for related operations/finalizers to finish before removing permissions.

Then:

1. Delete the lab Application and AppProject according to the chosen lifecycle policy.
2. Remove the `target-configmap-lab` registration on the management cluster once no Application or ApplicationSet depends on it.
3. Remove the lab-specific RoleBinding, Role, ClusterRoleBinding, ClusterRole, and SA.
4. Only delete the target namespace if it belongs exclusively to the lab and has been inventoried.
5. Delete every temporary file containing tokens/configs/kubeconfigs and the private temporary directory.

Removing the registration does not revoke the target credential. Removing RBAC may block operations, but the token may still authenticate. Deleting the SA is a different action and affects all tokens of that SA; only do so when certain the SA has no remaining consumers.

The lab is complete when you have evidence that required permissions work, negative permissions are denied, sync/prune stays within scope, and the credential is rotated or terminated in a controlled way.

## 9. Scaling from the lab to real application permissions

Do not take a ConfigMap-only Role and immediately open it to `resources: ["*"]`. Build a permission matrix based on rendered output and actual operations.

For example, a team needing a Deployment, Service, and ConfigMap in `payments`:

| API group | Resource | Read | Write | Reason |
|---|---|---|---|---|
| `apps` | `deployments` | get/list/watch | create/update/patch/delete | Manage Deployment |
| `apps` | `replicasets` | get/list/watch | Not granted by default | Observe child tree, managed by Deployment controller |
| core | `pods` | get/list/watch | Not granted by default | Observe health/child tree |
| core | `services` | get/list/watch | create/update/patch/delete | Manage Service |
| core | `configmaps` | get/list/watch | create/update/patch/delete | Manage non-secret configuration |
| core | `secrets` | By separate decision | By separate decision | Application credentials require protective design |
| core | `pods/log` | get if used | None | Log viewing feature |
| `batch` | `jobs` | As needed | As needed | Hooks/migrations may create Jobs |

This table is a starting point, not a minimal permission set applicable to every Helm chart. HPAs, Ingresses, NetworkPolicies, PDBs, custom resources, hooks, and sync options may require other permissions.

When adding resources requiring cluster-scoped permissions, consider separating a platform Application and dedicated identity. An application should not have cluster-wide CRD installation permissions simply because a chart bundles bootstrap with workload parts.

Test initial creation, updates, mid-flight failures, rollbacks, prunes, and Application deletion. Permissions sufficient for initial deployment may lack permissions for end-of-lifecycle cleanup; overly aggressive narrowing without rehearsal can also leave resources stuck.

## 10. Rotation, revocation, and connection incidents

### 10.1. Rotation workflow

A workflow can consist of:

~~~text
Identify consumers and credential expiration
    → issue new credential or new trust
    → verify new identity/permissions
    → update registration
    → verify all required replicas and new requests
    → revoke old credential
    → verify old credential can no longer operate
~~~

Distinguish three pieces of evidence:

- The new credential **can authenticate**.
- The new credential **has the right permissions**.
- The old credential **has lost permissions or been invalidated per the revocation goal**.

Maintain an independent, controlled, audited emergency bootstrap path. Do not let a broken Argo CD credential simultaneously remove your ability to fix that credential.

For tokens issued via workload identity, rehearse Pod restarts and post-expiry refresh. For client certificates, rehearse re-issuance and trust updates when needed. For long-lived tokens, verify the actual invalidation mechanism on the target instead of just deleting the value from the Argo CD Secret.

### 10.2. Error classification

| Symptom | Initial troubleshooting branch |
|---|---|
| DNS, connection refused, timeout | Network from Argo CD Pod, routes, private endpoint, firewall, proxy |
| `x509: certificate signed by unknown authority` | CA chain, right cluster endpoint, CA rotation |
| Certificate does not match hostname | Endpoint and server name/SAN |
| `Unauthorized` | Expiration, audience, issuer, token file, plugin, target identity mapping |
| `Forbidden` with principal/verb/resource | Authorization, namespace, binding, API group, cloud access policy |
| Connection good but sync Forbidden | Connection-checking request differs from apply/prune permissions needed |
| Cache list/watch Forbidden | Namespace/kind scope and observation configuration |
| Controller syncs fine but UI logs fail | Component/identity and `pods/log` may differ |
| Only one replica fails | Image/plugin, mount, cloud binding, rollout, or cache across Pods |
| Self-resolves then recurs periodically | Token expiry/refresh, clock skew, metadata/STS availability |

A stale watch/cache or previously displayed status can make a dashboard look healthy. Use new requests and post-rotation logs to verify the current authentication path.

When a cluster loses connectivity, do not automatically conclude the workload has stopped running. Existing workloads may keep serving while Argo CD loses the ability to observe or fix drift. Check runtime status via an appropriate operational path.

## 11. Criteria for choosing an approach for a production cluster

Before accepting a registration, answer:

| Category | Required answer |
|---|---|
| Identity | Specific target principal, SA namespace, or cloud role clearly defined |
| Scope | Permitted namespaces, kinds, and operations; negative permissions tested |
| Issuance | Who/what mechanism issues credentials, trust subject, and audience |
| Renewal | How re-runs occur on expiration, Pod restarts, and replica scaling |
| Revocation | How old credentials are invalidated and verification evidence |
| Network and TLS | Endpoint genuinely reachable from Argo CD, right CA and hostname |
| GitOps | Non-secret config reviewed, secrets managed through an appropriate channel |
| Observability | Distinguish authn/authz/cache/sync, alerts before expiration or refresh errors |
| Lifecycle | Bootstrap, sync, rollback, prune, and teardown all rehearsed |
| Responsibility | Owning teams for target permissions, registration, and incidents designated |

Across multiple clusters, standardize templates while keeping identities and scopes appropriate for each environment. Using one broad credential across dev, staging, and production increases the blast radius of a leak or misconfiguration.

## 12. Self-check questions

1. Why is the `application-controller` service account not necessarily the principal on the target cluster?
2. How does a time-bound token copied into `bearerToken` differ from a projected token rotated by kubelet?
3. Why does permission to assume a cloud role not prove permission to patch a Deployment?
4. Does `--namespace` during cluster registration replace RoleBindings on the target?
5. Why does adding a low-privilege Role not narrow an existing broad ClusterRoleBinding?
6. When `get secrets` is not granted but arbitrary Deployment edits are allowed, what other Secret access paths must be evaluated?
7. Why does a Successful connection status not prove sync and prune will succeed?
8. How does `resource.respectRBAC` help handle the cache, and what permissions does it not grant?
9. What must be verified after rotating a credential to avoid only one replica working?
10. Why does removing a cluster registration not equate to revoking the target credential?

## References

- [Argo CD Declarative Setup — Clusters](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#clusters): cluster Secret structure, cloud authentication, and scope configuration.
- [Argo CD Cluster Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-management/): cluster connection registration and lifecycle.
- [argocd cluster add](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_add/): bootstrap options and using an existing SA.
- [Cluster CLI v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/cmd/argocd/commands/cluster.go), [clusterauth v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/util/clusterauth/clusterauth.go): specific behavior of the SA/token branch.
- [Kubernetes Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): TokenRequest, projected tokens, and token Secrets.
- [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/), [RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/): permission model and escalation paths to consider.
- [Kubernetes credential plugins](https://kubernetes.io/docs/reference/access-authn-authz/authentication/#client-go-credential-plugins): ExecCredential protocol.
- [EKS access entries](https://docs.aws.amazon.com/eks/latest/userguide/access-entries.html), [GKE API authentication](https://docs.cloud.google.com/kubernetes-engine/docs/how-to/api-server-authentication), [AKS identity](https://learn.microsoft.com/en-us/azure/aks/concepts-identity): comparing platform identity/authorization models.