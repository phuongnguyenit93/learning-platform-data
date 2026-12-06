# Certificates, Tokens, and Cluster-Configured Identity Provider Integration

An engineer runs `kubectl get pods` successfully on a development cluster but hits `Unauthorized` on the production cluster. Another Pod calls the Kubernetes API using a ServiceAccount token, while a new employee signs in through the corporate browser and receives permissions inside their team's namespace. All three scenarios involve **identity and authentication**, yet they do not necessarily use the same credential type or identity source.

In Kubernetes, the **API server is the identity verification point for requests to the Kubernetes API**. It can authenticate clients using X.509 certificates, bearer tokens, ServiceAccount tokens, JSON Web Tokens (JWTs) from a suitable identity provider, or other configured mechanisms such as an authentication webhook and an authenticating proxy. Only after knowing "who is calling" do **authorization** and **admission** decide whether the request is permitted to proceed.

Key points to keep in mind from the start:

- **TLS server certificate** secures the connection to the API server and lets the client verify it is talking to the right server; it does not grant permissions to the user.
- **X.509 client certificate** can authenticate a human or application if the API server trusts the signing CA; CN/Organization in the subject have special meaning to the Kubernetes X.509 authenticator.
- **Bearer token** is a credential usable by anyone who obtains it; tokens require appropriate audience, issuer, expiration, scope, and protection practices.
- **ServiceAccount token** is meant for workload/service identity; it is not the default way to provision long-term accounts for employees.
- **External identity provider (IdP)** such as a corporate OIDC system can authenticate humans and issue JWTs verified by the API server per cluster configuration; Kubernetes **does not automatically trust** arbitrary JWTs from every identity provider.
- **Authentication ≠ authorization**: a valid token can still receive `Forbidden` if RBAC permissions are missing. Conversely, a properly written RoleBinding will not make the API server trust a token with the wrong issuer/signature.

This lesson belongs to the **Identity and Authentication** chapter of the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module: understand Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; practice deploying, updating, monitoring, and troubleshooting workloads according to the principles of **desired state and safe operations**.

**After this lesson, you will be able to:**

1. Trace the path of an API request: TLS → authentication → authorization → admission → resource handling.
2. Distinguish trusted CAs, API server certificates, kubelet certificates, client certificates, and kubeconfig key material.
3. Explain X.509 username/groups, certificate lifetimes, expired certificates, and risks of ultra-privileged groups.
4. Distinguish ServiceAccount projected bound tokens, TokenRequest tokens, legacy long-lived Secret tokens, and kubeadm/kubelet bootstrap tokens.
5. Understand JWT claims `iss`, `sub`, `aud`, `exp`, `nbf`, `groups` and how the API server uses issuer/JWKS/audience to validate OIDC tokens.
6. Understand configuration by cluster type: OIDC/JWT authenticators or webhooks on self-managed clusters, and IAM/identity integration mechanisms on managed providers.
7. Use kubeconfig/`exec` credential plugins safely without pushing tokens or client private keys to Git, logs, or command history.
8. Separate TLS errors, `401 Unauthorized`, `403 Forbidden`, RBAC denials, JWT validation errors, and IdP connectivity failures.
9. Practice creating a ServiceAccount with a minimal Role and a Pod using a projected token with audience/lifetime constraints, **without printing the token**.
10. Design onboarding/offboarding, rotation, expiry monitoring, and credential-leak incident response workflows.

> **Scope:** this lesson focuses on **identities authenticated with the Kubernetes API**, and does not assume this is also the user login system for applications running inside Pods. An HTTP API behind an Ingress/Gateway requires **application/Gateway-level user authentication**, independent of whether kube-apiserver trusts cluster administrators' credentials.

## 1. Processing Chain of a Kubernetes API Request

~~~mermaid
flowchart LR
    C["kubectl / Controller / Pod"] --> TLS["TLS: verify API server"]
    TLS --> AUTHN["Authentication: identify user + groups"]
    AUTHN --> AUTHZ["Authorization: RBAC/Node/Webhook/..."]
    AUTHZ --> ADM["Admission: validate/mutate policy"]
    ADM --> API["API operation + resource state"]
    AUTHN -.->|"Authentication failed"| U401["401 Unauthorized"]
    AUTHZ -.->|"Not permitted"| F403["403 Forbidden"]
~~~

This diagram illustrates the conceptual logic; admission has stages and details that vary by request/version. What matters is that **authentication identifies the caller and does not automatically authorize operations**.

| Layer | Question | Components / Mechanisms | Error Symptoms |
| --- | --- | --- | --- |
| **Transport/TLS** | Is the client reaching the right API server over a secure channel? | HTTPS, CA trust, server cert, SAN | `x509: certificate signed by unknown authority`, hostname mismatch, expired certificate |
| **Authentication** | Who is the caller and which groups do they belong to? | Client X.509, bearer tokens, SA tokens, JWT/OIDC, webhook/proxy per config | `401 Unauthorized` or invalid authentication config |
| **Authorization** | Is that identity allowed to `get/list/create/delete` this resource? | RBAC, Node authorizer, webhook, enabled mechanisms | `403 Forbidden` / `cannot list ...` |
| **Admission** | Is the request allowed by validation/mutation/policies? | Admission controllers, admission webhooks, Pod Security Admission | Deny message from admission webhook/constraint/quota |
| **Application data** | Does the app user have permission for a specific record/invoice? | In-app authn/authz, API Gateway, OIDC app client | App HTTP 401/403, **not** kube-apiserver RBAC |

### 1.1. A Kubernetes User Is Not Necessarily an API Object

Kubernetes has **ServiceAccount** as a namespaced resource, whereas regular users (human users) **do not have a standard `kind: User` resource created with `kubectl apply`**. The API server receives user info from configured authenticators:

~~~text
username
UID (if provided by the authenticator)
groups[]
extra attributes (if any)
~~~

Example after authentication:

~~~text
username = engineer@example.test
groups   = ["engineering", "system:authenticated"]
~~~

This is **illustrative data**, not an identity for a real account. An RBAC RoleBinding can reference username/group, but that binding neither creates a user nor issues credentials.

### 1.2. Identities Can Come from Multiple Authenticators

A cluster can be configured with multiple authentication methods. An administrator's client certificate, a Pod's ServiceAccount token, an employee's OIDC JWT, and a cloud provider's credential plugin can all call **the same API server**, provided the control plane has enabled and properly configured the respective mechanisms.

**Do not assume** a cluster has OIDC merely because kubeconfig says `auth-provider: oidc` or the cloud console has an SSO login button: kubeconfig plugins, identity brokers, and API server authentication configuration are distinct parts that may differ.

### 1.3. Default Groups and System Identities

After successful authentication, Kubernetes typically assigns the `system:authenticated` group to the authenticated caller. Anonymous requests (if enabled by configuration) receive separate identity/groups such as `system:anonymous`/`system:unauthenticated`; workloads should not rely on anonymous access.

System accounts have names like `system:serviceaccount:<namespace>:<name>` or `system:node:<node>`. Never create employee usernames prefixed with `system:` or map IdP groups to privileged system groups. In particular, `system:masters` holds extreme privileges; **do not use it for daily identification or group claims taken directly from an IdP**.

## 2. TLS and PKI: Which Certificate Proves What?

In a `kubectl` call to kube-apiserver over HTTPS, there is at least a **server certificate**; if client certificate authentication is used, the client also presents a certificate so the API server can authenticate the caller.

~~~mermaid
sequenceDiagram
    participant CLI as kubectl client
    participant API as kube-apiserver
    CLI->>API: Open HTTPS to server URL
    API-->>CLI: TLS server certificate + chain
    CLI->>CLI: Check CA, SAN/hostname, and validity
    Note over CLI,API: If using X.509 client auth
    CLI->>API: X.509 client certificate and proof of private key possession
    API->>API: Check client CA, validity, client auth usage
    API->>API: Extract CN as username, O as groups
    API-->>CLI: Continue to authorization/admission if authenticated
~~~

### 2.1. CA, Server Certificate, and SAN

`certificate-authority-data` or `certificate-authority` in kubeconfig tells the client which CA (or trust chain) verifies the **API server certificate**. The API server certificate must be valid, unexpired, and include a DNS/IP **Subject Alternative Name (SAN)** matching the address the client connects to.

For example, the client calls:

~~~text
https://api.cluster.example.test:6443
~~~

The server certificate needs a SAN matching `api.cluster.example.test`; a certificate issued only for `other.example.test` is not considered valid merely because it belongs to the same organization.

**Never fix certificate errors with `--insecure-skip-tls-verify` or `curl -k` in normal workflows**. That removes server identity verification, allowing a client to send credentials to a spoofed server.

### 2.2. X.509 Client Certificate

When the API server is configured to trust a **client CA** (for instance via `--client-ca-file` in self-managed control planes), clients can authenticate using a certificate/key signed by that CA.

~~~yaml
# Kubeconfig: structural example, contains NO real keys/certs.
apiVersion: v1
kind: Config
clusters:
  - name: demo
    cluster:
      server: https://api.cluster.example.test:6443
      certificate-authority: /approved/path/to/ca.crt
users:
  - name: demo-user
    user:
      client-certificate: /approved/path/to/client.crt
      client-key: /approved/path/to/client.key
contexts:
  - name: demo-context
    context:
      cluster: demo
      user: demo-user
      namespace: demo-namespace
current-context: demo-context
~~~

The paths are **placeholders**; do not apply this kubeconfig to any cluster. The private key `client.key` is a secret—never send it via chat/tickets or commit it to Git. In kubeconfigs with base64-encoded `client-key-data`, the data is still a decodable private key, **not secure encryption**.

### 2.3. Kubernetes Uses CN/O to Map X.509 Client Identity

With standard client certificate authentication:

- **Common Name (CN)** in the X.509 subject becomes the **username**.
- **Organization (O)** in the subject maps to **groups**.
- Kubernetes authorization evaluates permissions for this username/groups after valid authentication.

For example, a client certificate with `CN=dev-reader,O=team-platform` can be recognized as username `dev-reader` in group `team-platform` if the API server trusts the CA and the cert is valid. Certificate values **do not create RoleBindings**; without permissions, the caller still receives `403 Forbidden`.

**Never issue client certificates with `O=system:masters` to regular users**. This is an ultra-privileged group best reserved for strictly controlled break-glass workflows; losing the private key can become a severe security incident.

### 2.4. Client CA and Server CA Can Differ

Do not confuse:

| Trust Relation | Who Trusts Whom? | Purpose |
| --- | --- | --- |
| `kubeconfig.cluster.certificate-authority(-data)` | Client trusts API server cert | TLS server authentication |
| `kube-apiserver --client-ca-file` | API server trusts client certs issued by that CA | X.509 client authentication |
| `kube-apiserver --tls-cert-file/--tls-private-key-file` | API server presents certificate/private key | HTTPS server identity |
| `kubelet client certificates` | Kubelet proves node identity to API server | Node authentication/authorization |
| `front-proxy/requestheader client CA` | API server trusts authenticating proxy per separate config | Request-header authentication; not equivalent to user client CA |
| `etcd CA/certs` | Control plane components trust channel to etcd | Protects API server–etcd; not a default user login |

Clusters managed by cloud providers may not allow viewing or editing these flags or CAs. **Never modify kube-apiserver manifests in `/etc/kubernetes/manifests` or replace production CAs** just to test logging in.

### 2.5. Certificate Expiration, Rotation, and Revocation

X.509 client/server certificates have lifetimes. When expired, errors may look like:

~~~text
x509: certificate has expired or is not yet valid
x509: certificate signed by unknown authority
x509: certificate is valid for ..., not ...
the server has asked for the client to provide credentials
~~~

Messages can stem from TLS server validation or client authentication; determine **which side is being verified**. Check system time, CA trust, SANs, chain, key–cert pair, and expiry.

An issued X.509 certificate does not always have instant per-credential revocation via the Kubernetes API. Reduce risk through **reasonably short lifetimes**, issuance/rotation workflows, CA/trust governance, private key protection, and **break-glass lifecycles**. If a private key leaks, follow incident response per PKI/cluster owner: evaluate revoking trust/CA, rotating credentials, auditing usage, and changing permissions; do not just delete one RoleBinding and assume the credential is invalidated everywhere.

## 3. Kubeconfig: Connection Config Is Not Arbitrary Credential Storage

`kubectl` uses kubeconfig to identify the cluster API server, context namespace/user, and how to obtain credentials. A kubeconfig can mix **non-secret data** (cluster URL/context) with **secrets** (client private key, bearer token, exec plugin environment).

### 3.1. Safe Read Commands

~~~bash
kubectl config current-context
kubectl config get-contexts
kubectl config view --minify
kubectl config view --minify \
  -o jsonpath='{.clusters[0].cluster.server}{"\n"}'
kubectl auth whoami
~~~

`kubectl config view` normally **redacts sensitive data by default**; never add `--raw` and never copy outputs containing `client-key-data`, `token`, or access tokens into tickets/logs. `kubectl auth whoami` requires cluster support for the SelfSubjectReview API and caller access; when unsupported, check `kubectl auth can-i`, request results, and current config.

### 3.2. Distinguishing `current-context` from Actual Credentials

~~~text
current-context: production-team-a
context:
  cluster: production
  user: sso-engineer
  namespace: team-a
~~~

Looking at the context name alone does not prove the actual user authenticated as that name. `users[].name` in kubeconfig is a **local configuration alias**; the API server identity comes from the verified credential, which may differ from the alias. A context can easily be misnamed or point to the wrong cluster; confirm `current-context` and endpoint before making production changes.

### 3.3. `exec` Credential Plugins and Security

With SSO/IdP, kubeconfig often uses `user.exec` to invoke a plugin that fetches short-lived credentials:

~~~yaml
# REFERENCE STRUCTURE, not a real plugin:
users:
  - name: corporate-sso
    user:
      exec:
        apiVersion: client.authentication.k8s.io/v1
        command: /approved/path/to/company-login-plugin
        interactiveMode: IfAvailable
        provideClusterInfo: false
        args:
          - get-credential
          - --cluster=demo
~~~

An `exec` plugin can execute a local program whenever `kubectl` needs credentials. **Never open/run a kubeconfig from an untrusted source**: it can act as a code-execution vector and access your login environment. Use only organization-verified plugins, checking binary paths, OS permissions, caching, and update processes.

A plugin can return an **ExecCredential** containing a short-lived token or suitable certificate. `kubectl` does not generate OIDC JWTs itself without a configured client/plugin/login flow. Some environments still use legacy `auth-provider` configs; during upgrades, compare client/cluster versions and migrate to a platform-supported method rather than copying static tokens.

### 3.4. Do Not Confuse Kubeconfig with an Identity Provider

Kubeconfig only describes **how the client connects and where it obtains credentials**. The IdP (if present) handles login and issues tokens; the API server, authentication webhook, or cloud integration must **trust and verify** that credential type. Editing `users[].name` or adding an `exec` command does not configure the API server to trust a new IdP.

## 4. Bearer Tokens and JWTs: What Gets Verified?

A bearer token is a secret string that the holder presents via:

~~~http
Authorization: Bearer <REDACTED_TOKEN>
~~~

**Never put real tokens in examples, terminal history, URL queries, logs, issue trackers, or Markdown files.** A leaked bearer token can be reused until it expires or revocation takes effect. HTTPS protects the token **over a protected transport channel**, not after it has been printed to stdout or baked into an image.

### 4.1. JWT Is a Format; Not Every JWT Is Accepted by Kubernetes

A JWT typically contains a header, payload, and signature:

~~~text
base64url(header).base64url(payload).base64url(signature)
~~~

The payload can be decoded and read—it is **not encrypted for secrecy**. Example of **mock claims, not a valid token**:

~~~json
{
  "iss": "https://idp.example.test/realms/platform",
  "sub": "opaque-user-id-123",
  "aud": ["kubernetes-api"],
  "exp": 1999999999,
  "nbf": 1900000000,
  "groups": ["team-a:readers"]
}
~~~

| Claim | Meaning | Security Lesson |
| --- | --- | --- |
| `iss` | Issuer that minted the token | Must match an issuer trusted by the API server per config |
| `sub` | Subject ID defined by the issuer | Do not assume it is always an email or Kubernetes username |
| `aud` | Intended audience of the token | Prevents tokens issued for other services from calling the API server when validated properly |
| `exp` | Token expiration time | Reject expired tokens; account for system clock skew |
| `nbf` | Not valid before a certain timestamp | Future-dated tokens are not yet usable |
| `iat` | Issued-at timestamp | Useful for checking token freshness/rotation |
| `groups` | Groups provided by the issuer, if any | Map only trusted groups; prevent privilege escalation |
| `kid` in JWT header | Key identifier for selecting the public key | JWKS/rotation must serve matching keys |

The API server/adapter must verify **signature, issuer, audience, and other required/conditional claims**. Never accept a token merely because decoding the payload yields clean JSON. A token issued by an IdP for **another web app** may lack the `aud` for the Kubernetes API and **must be rejected**, even when the user's SSO login succeeded.

### 4.2. Authentication Tokens Differ from Authorization Policies

A token may prove:

~~~text
username = engineer@example.test
groups   = team-a:readers, system:authenticated
~~~

Yet when calling:

~~~bash
kubectl -n payments get secrets
~~~

RBAC still checks whether that identity has `get/list secrets` in namespace `payments`. If not, the API server returns **Forbidden**, not a signature error. **Never grant `cluster-admin` to "fix" an issuer/audience/signature failure.**

## 5. ServiceAccount: Workload Identity Inside the Cluster

A `ServiceAccount` is a namespaced resource identifying a **process/workload** when it needs to call the Kubernetes API or a service trusting that workload identity. A Pod can specify:

~~~yaml
spec:
  serviceAccountName: audit-reader
~~~

The standard Kubernetes ServiceAccount authenticator maps valid credentials to:

~~~text
username: system:serviceaccount:<namespace>:<serviceaccount-name>
groups:
  - system:serviceaccounts
  - system:serviceaccounts:<namespace>
  - system:authenticated
~~~

**A ServiceAccount name is not a corporate employee login.** A Pod can run under a ServiceAccount while serving HTTP requests from many users; the application must handle authentication/authorization for those users at a separate layer.

### 5.1. Creating a ServiceAccount Does Not Grant Broad API Permissions

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: audit-reader
  namespace: identity-auth-lab
~~~

This ServiceAccount is an identity usable with RBAC. If it only needs to read Pod lists in the lab namespace, create an explicit Role/RoleBinding rather than attaching ClusterRole `cluster-admin`:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-reader
  namespace: identity-auth-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: audit-reader-can-read-pods
  namespace: identity-auth-lab
subjects:
  - kind: ServiceAccount
    name: audit-reader
    namespace: identity-auth-lab
roleRef:
  kind: Role
  name: pod-reader
  apiGroup: rbac.authorization.k8s.io
~~~

This is an example of **least privilege within a namespace**. A `RoleBinding` does not grant access to a ServiceAccount token; it states that once this identity is authenticated, Kubernetes RBAC allows the specified verbs on the specified resources.

### 5.2. Modern ServiceAccount Tokens Come from TokenRequest/Projection

On modern Kubernetes, Pods typically receive a **projected ServiceAccount token** with an expiration, fetched/renewed by kubelet via the **TokenRequest API** and mounted into the Pod's filesystem. The token usually contains claims such as issuer, audience, subject, and binding information to the related object; the cluster validates identity and validity at use time.

~~~mermaid
sequenceDiagram
    participant P as Pod
    participant K as Kubelet
    participant API as kube-apiserver
    participant S as ServiceAccount controller/authenticator
    K->>API: TokenRequest for ServiceAccount / audience / lifetime / binding
    API->>API: Check authorization and token issuer/signing config
    API-->>K: Time-bound, scoped token
    K->>P: Project token into volume, refresh before expiration
    P->>API: HTTPS + Bearer token
    API->>API: Verify signature/issuer/audience/expiry/binding
    API->>S: Resolve identity system:serviceaccount:ns:name
    API->>API: Authorization + admission if needed
~~~

Simplified diagram: API server/ServiceAccount admission, controllers, kubelet, and signers each have version-specific responsibilities. What matters is that **projected tokens do not need to live forever and do not require manually creating Secret tokens**.

### 5.3. Why Avoid Legacy Long-Lived Secret Tokens?

Historically, clusters often created Secrets of type `kubernetes.io/service-account-token` linked to ServiceAccounts. Those **legacy long-lived tokens** could persist indefinitely, were hard to revoke, and were easily copied into CI/CD or leaked in Secret backups. On modern Kubernetes, **Secret tokens are no longer auto-created by default for every ServiceAccount** in the old manner.

Prefer:

1. **Projected, bound, short-lived tokens** for Pods with required audiences.
2. **TokenRequest API** when an approved client genuinely needs a short-lived token.
3. **Workload identity federation** or cloud/secret manager identities if a Pod needs to access services outside Kubernetes.
4. **Do not** create legacy long-lived ServiceAccount tokens merely because an old tutorial asks for a Secret.

If legacy systems still use long-lived Secret tokens, inventory consumers, set replacement deadlines, plan revocation/rotation, and schedule migration per cluster capabilities. Never delete a Secret serving production without knowing which clients rely on it.

### 5.4. `automountServiceAccountToken`

A Pod can disable **automatic** API token mounting:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: worker-no-api
  namespace: identity-auth-lab
spec:
  serviceAccountName: audit-reader
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
~~~

This reduces token exposure when the process has no need to call the Kubernetes API. It **does not strip the workload of its ServiceAccount identity** in metadata and **does not prevent** configuring credentials via another volume or mechanism. The same field on a ServiceAccount can also control defaults, and **Pod-level settings override ServiceAccount-level settings**.

> **Pitfall:** `automountServiceAccountToken: false` does not mean "kubelet is forbidden from projecting any token." A Pod can still configure an **explicit projected `serviceAccountToken` volume** when truly needed and allowed by the cluster. "Disabling automatic mount" and "forbidding the workload from running with an identity" are two distinct decisions.

### 5.5. Explicit Projected Tokens, Audience, and Lifetime

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: client-with-explicit-token
  namespace: identity-auth-lab
spec:
  serviceAccountName: audit-reader
  automountServiceAccountToken: false
  containers:
    - name: client
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: kube-token
          mountPath: /var/run/secrets/tokens
          readOnly: true
  volumes:
    - name: kube-token
      projected:
        sources:
          - serviceAccountToken:
              path: api-token
              expirationSeconds: 3600
              # Omit audience to use the default audience for the Kubernetes API.
~~~

The Pod declares token projection explicitly rather than relying on automatic mounting. `expirationSeconds` is the **requested lifetime**; the server may enforce other bounds. Kubelet automatically rotates projected tokens in the volume; applications should **re-read the token when needed** or use client libraries supporting refresh rather than holding a stale token in RAM forever.

In the example, `audience` is omitted so the token targets the **default API server audience**. If the app needs a token to call an **external service** configured to trust the ServiceAccount issuer and a different audience, specify the **recipient's** audience:

~~~yaml
# Snippet of a projected serviceAccountToken source for an external audience.
- serviceAccountToken:
    path: external-token
    expirationSeconds: 1800
    audience: example-external-api
~~~

Do not use a token with `audience: example-external-api` to call the Kubernetes API and conclude API server authentication is broken: an audience mismatch should be rejected unless the API server is configured to accept that audience.

### 5.6. TokenRequest from `kubectl`: Avoid Spreading Tokens

When permitted by the platform, `kubectl create token` calls the TokenRequest API to fetch a temporary token:

~~~bash
# SYNTAX ILLUSTRATION; DO NOT run without a secure place to handle the token.
kubectl -n identity-auth-lab create token audit-reader --duration=10m
~~~

**This command prints a sensitive credential to stdout.** Do not run it in recorded/logged terminals, paste output into chat/tickets/READMEs, or expose real tokens in history. `--duration` is a requested value with no guarantee the control plane will grant the exact duration; it may be capped by configuration.

Do not use this command to "log in as an employee" via a shared ServiceAccount. For human users, IdP + short-lived credentials + individual-identity RBAC typically provide much better auditing and offboarding.

### 5.7. Bound Tokens and Permission Revocation

TokenRequest can bind a token to a Kubernetes object such as a Pod/ServiceAccount or supported object; tokens projected for Pods typically carry corresponding binding details. When the object is deleted or the token expires, it can become invalid per API server validation semantics and checks. **Never promise that deleting a Pod immediately invalidates every token across all systems outside Kubernetes**: external systems may cache JWTs/JWKS or not check object state for revocation.

If a token leaks:

- Isolate the workload and collect evidence/audit logs per permissions and policy.
- Assess audience/expiry, effective RBAC permissions, and suspicious API calls.
- Revoke/rotate affected credentials and disable consumers by design.
- Shrink blast radius with short-lived tokens, narrow audiences, and minimal RoleBindings.
- Do not indiscriminately delete ServiceAccounts/Secrets if doing so breaks unrelated workloads; follow a runbook.

## 6. Kubelet Bootstrap Tokens and Node Certificates Differ from User Tokens

When adding a node to a self-managed cluster via kubeadm, a workflow commonly uses a **bootstrap token** so the new node can start joining the cluster and request a client certificate. A bootstrap token is neither an employee OIDC token nor a business-application ServiceAccount token.

~~~mermaid
flowchart TD
    JOIN["kubeadm join / kubelet bootstrap"] --> BOOT["Limited-privilege bootstrap credential"]
    BOOT --> CSR["Kubelet submits CertificateSigningRequest"]
    CSR --> APPROVE["CSR signing/approval per cluster policy"]
    APPROVE --> NODECERT["Kubelet client certificate"]
    NODECERT --> ID["Node identity: system:node:<name>"]
    ID --> AUTHZ["Node authorizer + NodeRestriction if configured"]
~~~

### 6.1. Bootstrapping Does Not Equal Granting Operator Access to Staff

Kubeadm-style bootstrap tokens are typically time-limited, managed via `bootstrap.kubernetes.io/token`, and participate in discovery/TLS bootstrap/CSR according to configured RBAC. Never hand cluster join tokens to developers just so they can run `kubectl get pods`.

**Do not print `kubeadm join` tokens in docs, CI logs, or chat**, do not set excessively long TTLs unnecessarily, and do not run `kubeadm token create` on a production control plane to experiment without owner approval.

### 6.2. Kubelet Client Certificates

Kubelet typically authenticates to the API server with node identity `system:node:<nodeName>` and related system groups, and can automatically rotate client certificates per cluster mechanisms. The Node authorizer/NodeRestriction restricts node identity actions when properly enabled. A node certificate is not for use as a personal admin account.

### 6.3. Kubelet Server Certificates Are Not Kubelet Client Certificates

Kubelet may need a **server** certificate for connections from kube-apiserver/metrics-server to kubelet, and a **client** certificate for connections from kubelet to the API server. They have distinct verifiers and purposes; CSR signing/rotation setups vary across clusters and managed providers. When seeing TLS errors between metrics-server and kubelet, do not blame human OIDC configuration.

## 7. OIDC/IdP: Integrating Corporate Login with the Kubernetes API

**OpenID Connect (OIDC)** is an authentication layer built on OAuth 2.0. An IdP can authenticate users via password/MFA/device policy and issue an **ID token JWT** suitable for clients to present to the Kubernetes API, provided the API server has an OIDC/JWT authenticator trusting that issuer/audience.

Organizations may use Keycloak, Dex, cloud IAM/OIDC systems, or other enterprise IdPs. **Kubernetes does not create user accounts in the IdP** and does not integrate with every provider out of the box; support depends on the cluster/control plane and platform architecture.

### 7.1. OIDC Login Flow (Conceptual)

~~~mermaid
sequenceDiagram
    participant U as Engineer
    participant CLI as kubectl + login exec plugin
    participant IDP as OIDC identity provider
    participant API as kube-apiserver
    participant RBAC as Kubernetes RBAC
    U->>CLI: kubectl get pods
    CLI->>IDP: Log in via approved flow
    IDP-->>CLI: Matching JWT/credential with expiry/audience
    CLI->>API: HTTPS + Bearer JWT
    API->>API: Verify iss / aud / exp / signature / claims
    API->>RBAC: Mapped username + groups
    RBAC-->>API: Allow / Deny
    API-->>CLI: Result or 401/403
~~~

**Not every `kubectl` invocation opens a browser**: plugins can cache tokens and refresh them based on expiry. The API server typically verifies JWTs via configured keys/issuer; **it does not necessarily call the IdP on every request**. An IdP outage may impact logins or refreshes before affecting verification of cached, unexpired tokens, depending on architecture.

### 7.2. Components That Must Match

| Component | Illustrative Example | Requirement |
| --- | --- | --- |
| Issuer URL | `https://idp.example.test/realms/platform` | Must match the exact JWT/metadata issuer configured as trusted on the API server |
| OIDC discovery | `.well-known/openid-configuration` | Issuer metadata, JWKS URI, and OIDC endpoints |
| JWKS | Issuer's public signing keys | Signature verification; key rotation must stay synchronized |
| Client ID / audience | `kubernetes-api` | Token `aud` must contain an accepted audience |
| Username claim | `sub` (stable ID preferred) or email per policy | Prevent identity collisions; never use the `system:` namespace |
| Groups claim | `groups` if issued by IdP | Group names/formats must map cleanly across a clear trust boundary |
| Prefix mapping | `idp:` or a governed prefix name | Prevent collisions with Kubernetes system groups |
| RBAC bindings | Approved Group→Role/ClusterRole | Narrow permissions by namespace/cluster |
| Client plugin | `kubectl exec` login executable | Obtains valid tokens and caches/rotates safely |

**Merely creating a group `engineering` in the IdP does not grant Kubernetes permissions** if the API server does not map those groups or no RoleBinding exists. Conversely, a RoleBinding to `idp:engineering` will not make an ID token with the wrong audience accepted.

### 7.3. ID Tokens, Access Tokens, and Opaque Tokens

Some OIDC systems return an **ID token JWT** asserting user identity; OAuth2 **access tokens** may be JWTs or opaque strings with audiences/scopes meant for other APIs. An API server OIDC/JWT authenticator accepts credentials only if **format, issuer, signature, audience, and claim mappings** match its configuration. Never take an access token issued for a cloud management API and put it into `Authorization: Bearer` for the Kubernetes API expecting it to work.

**Never verify a JWT merely by decoding its payload and trusting the contents**; verification requires signature, issuer, audience, expiry, and additional checks. If a token is opaque, a corresponding webhook/provider mechanism is required—never assume the API server knows how to introspect it natively.

### 7.4. Stable Subjects and Permission Groups

An employee's email address can change; `sub` is typically a stable ID managed by the issuer within its scope. When choosing username mappings, consider:

- Using an issuer-scoped stable subject to avoid name collisions or changes when emails change.
- Adding prefixes to identities/groups when multiple authentication sources exist.
- If using email as username, ensuring the claim is trustworthy and verifying the IdP's email-verification policy.
- Never mapping IdP groups directly to `system:masters` or privileged system groups.
- Accepting group memberships only from trusted sources, capping group counts in tokens, and handling departed employees.

Kubernetes RBAC **does not query the IdP for updated groups** beyond the identity provided by the authenticator. If a user is removed from a group in the IdP while an old token remains unexpired, permissions tied to the groups inside that token may persist until the token expires or is revoked via supported mechanisms. Token TTL, caching, and offboarding must therefore be designed together.

## 8. Authentication Config by Cluster Type: No Single YAML Works Everywhere

Kubernetes has no universal "enable IdP" manifest that a user can `kubectl apply` on any cluster. Request authentication at the API server is governed by **control-plane configuration** and installed integrations, often managed by a cloud provider or platform owner.

### 8.1. Self-Managed Clusters: Traditional OIDC Flags

A historical approach still encountered in active clusters uses `kube-apiserver` flags:

~~~text
# ILLUSTRATIVE OPTIONS FOR CONTROL PLANE OWNERS.
# Do not run as shell commands or edit production static Pod manifests.
--oidc-issuer-url=https://idp.example.test/realms/platform
--oidc-client-id=kubernetes-api
--oidc-username-claim=sub
--oidc-username-prefix=idp:
--oidc-groups-claim=groups
--oidc-groups-prefix=idp:
~~~

Meaning:

- `issuer-url` identifies the issuer, matching `iss`/discovery metadata.
- `client-id` specifies the accepted audience/client ID in tokens.
- `username-claim` selects the claim used as the Kubernetes username.
- `groups-claim` selects the groups claim if issued by the IdP in a supported format.
- `username-prefix` and `groups-prefix` prevent collisions with system identities or other IdP sources.

For instance, if a JWT has `sub=dev-42` and `groups=["team-a-readers"]`, mapping produces username `idp:dev-42` and group `idp:team-a-readers`. RoleBindings must reference the **exact post-mapping string**, not the unprefixed group name.

Additional options may be required such as custom CA trust (`--oidc-ca-file`) and required claim rules; exact flags, deprecations, and support depend on version. **Never edit production kube-apiserver config just to test a failing token**, especially on HA clusters with multiple control-plane replicas.

### 8.2. Self-Managed Clusters: Structured AuthenticationConfiguration

On Kubernetes versions supporting structured authentication configuration, the API server can point to a JWT authenticators config file via `--authentication-config`. **Conceptual structural example**—verify schema/API version and feature support before applying:

~~~yaml
# FILE FOR KUBE-APISERVER ON SELF-MANAGED CLUSTERS.
# NOT a namespaced Kubernetes resource for kubectl apply.
apiVersion: apiserver.config.k8s.io/v1
kind: AuthenticationConfiguration
jwt:
  - issuer:
      url: https://idp.example.test/realms/platform
      audiences:
        - kubernetes-api
    claimMappings:
      username:
        claim: sub
        prefix: "idp:"
      groups:
        claim: groups
        prefix: "idp:"
~~~

Supported versions also offer CEL claim/user validation rules and options like certificate authority/discovery settings. `claimMappings` is part of the **policy transforming JWT claims into Kubernetes `user.Info`**, not a RoleBinding. If a group maps to `idp:team-a-readers`, RBAC evaluates that group; groups not provided by the IdP will not appear automatically.

**Operational notes:**

- This file must be read by the API server process per deployment governance; it is **not** a ConfigMap that automatically takes effect just by creating it in a namespace.
- Verify supported Kubernetes and API versions; **never copy illustrative YAML verbatim** into production.
- On versions using `--authentication-config`, do not assume it can be enabled alongside legacy `--oidc-*` flags simultaneously; invalid combinations can prevent the API server from **starting**.
- When changing authentication configs, prepare HA rollout, rollback, API server health monitoring, and a **governed break-glass option** to avoid locking out cluster administration.
- Changing username/group mappings can break matches with existing RoleBindings; audit policies before rollout.

### 8.3. Webhook Token Authentication

Some clusters use an **authentication webhook**: kube-apiserver sends token info via the `TokenReview` protocol to a trusted authentication system, receives username/groups/extra, and continues to authorization. This is helpful when tokens are not handled directly by the JWT authenticator or require custom identity platform integration.

Points to manage:

- TLS/CA and auth for the API server ↔ webhook connection.
- Availability, timeouts, cache TTL, and failure handling.
- Never log bearer tokens in webhook logs.
- Prevent webhooks from returning ultra-privileged system identities or groups from unverified client input.
- Testing/rollback capability if the webhook or IdP fails.

`TokenReview` is an API for validating tokens in suitable integrations; it is not a command that grants tokens or RBAC. Never use TokenReview for debugging by pasting production tokens into docs or untrusted tools.

### 8.4. Authenticating Proxy and Request Headers

Kube-apiserver can trust an **authenticating proxy** configured via request-header authentication. The proxy authenticates the caller and passes username/groups via designated headers.

Crucial security boundary: the API server must trust **only a proxy authenticated via certificates/trust configuration**; never trust `X-Remote-User` headers sent by arbitrary Internet clients. Check the front-proxy CA, restrict trusted certificate names, and block direct bypasses to the API server per organizational design.

**Do not confuse `X-Forwarded-User` from an HTTP application Ingress with Kubernetes request-header authentication.** A header attached by a user does not make that user a Kubernetes user.

### 8.5. Managed Kubernetes: Cloud IAM, SSO, and Identity Brokers

With managed Kubernetes, the provider may control `kube-apiserver` flags, authentication endpoints, or credential admission, while offering **IAM/SSO provider integrations**, access entries/group mappings, or product-specific login plugins. Namespace operators might not be allowed to modify `--oidc-issuer-url` or access control-plane CAs/private keys.

~~~text
User
  → Log into cloud IAM / corporate SSO
  → Cloud CLI/exec plugin obtains short-lived credential
  → kube-apiserver/provider authentication integration
  → Kubernetes user/groups
  → RBAC / provider access management
  → API result
~~~

**Do not infer from a provider's product name that every managed cluster uses the same authentication mode.** Managed services have distinct versions, access modes, IAM plugins, and OIDC capabilities; read the specific cluster/provider docs, group mappings, RBAC bindings, and operator permissions.

If the platform requires managing access through IAM, **do not modify kube-apiserver static Pod manifests** to enable OIDC like a kubeadm tutorial. Those manifests may not exist or may not be the cluster's source of management.

## 9. RBAC After Authentication: Group Mapping and Least Privilege

Suppose the IdP issued a valid token and the API server resolves:

~~~text
username: idp:dev-42
groups:   idp:team-a-readers, system:authenticated
~~~

To let the group read Pod lists in namespace `team-a`, the namespace owner can create:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: team-a-pod-reader
  namespace: team-a
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: allow-idp-team-a-pod-readers
  namespace: team-a
subjects:
  - kind: Group
    name: idp:team-a-readers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: team-a-pod-reader
  apiGroup: rbac.authorization.k8s.io
~~~

This example **does not create namespace `team-a`**, does not configure the IdP, and grants nothing without a matching group mapping. Do not apply it to a production namespace without team/cluster RBAC owner approval.

### 9.1. Authentication OK, RBAC Deny Is a Valid State

Example:

~~~text
User "idp:dev-42" cannot list resource "secrets"
in API group "" in the namespace "team-a"
~~~

This is typically **`403 Forbidden`**, meaning the user identity authenticated successfully yet **was not granted permission to list Secrets**. The proper fix is asking whether that resource/verb is truly needed; if so, request a least-privilege Role/RoleBinding through change control. **Do not change the OIDC issuer or switch the user to an admin certificate** when the issue is purely authorization.

### 9.2. Distinguishing User, Group, and ServiceAccount Subjects

~~~yaml
# Excerpt of different RoleBinding subjects; DO NOT apply standalone.
subjects:
  - kind: User
    name: idp:dev-42
    apiGroup: rbac.authorization.k8s.io
  - kind: Group
    name: idp:team-a-readers
    apiGroup: rbac.authorization.k8s.io
  - kind: ServiceAccount
    name: audit-reader
    namespace: identity-auth-lab
~~~

User/group names come from the authenticator; ServiceAccount is a namespaced API resource. Do not mix all three subjects into one RoleBinding without clear reason: this snippet only illustrates the **three kinds of RBAC subjects**.

### 9.3. Checking Current Permissions Without Collecting Tokens

~~~bash
kubectl config current-context
kubectl auth whoami
kubectl auth can-i get pods -n team-a
kubectl auth can-i list secrets -n team-a
~~~

`can-i` queries the API server on whether the **current identity** is allowed to perform an action; no token printing required. `whoami` shows the identity depending on API server capabilities/version and permissions. Results can also be shaped by authorization modes beyond RBAC if enabled on the cluster, so inspect overall policy rather than just a single RoleBinding.

### 9.4. Do Not Impersonate Without Authorization

Kubernetes supports impersonation when the caller has matching `impersonate` permissions:

~~~bash
# ONLY FOR USERS GRANTED IMPERSONATE PERMISSIONS;
# this is an inspection query, not a way to obtain a ServiceAccount token.
kubectl auth can-i list pods -n identity-auth-lab \
  --as=system:serviceaccount:identity-auth-lab:audit-reader
~~~

Regular users may be denied before evaluating the target identity because they lack impersonate permission. **Never request `impersonate` on `system:masters` or all users just to debug**; that creates a privilege escalation path.

### 9.5. Warning on Group Collisions

If IdP mappings allow users to set `groups` to `system:masters`, an API server trusting those claims could suffer **severe privilege escalation**. Therefore:

- Enforce explicit **username/group prefixes**, avoiding the `system:` namespace.
- Use trusted issuers and verify signatures/audiences/claims.
- Trust group claims only when managed by IAM governance, never arbitrary client-supplied claims.
- Review RoleBindings/ClusterRoleBindings targeting overly broad groups.
- Restrict `bind`/`escalate` or impersonate rights outside approved administrative roles.

## 10. Comparing ServiceAccount Tokens, OIDC JWTs, and Other Identities

| Criterion | X.509 client cert | ServiceAccount projected token | OIDC/IdP JWT for human user | Bootstrap token |
| --- | --- | --- | --- | --- |
| Intended for | Humans/apps with certs; nodes per purpose | Pod/workload identity | Enterprise users / CLI SSO login | Nodes joining cluster / CSR bootstrap |
| Issuer/trust | Client CA trusted by API server | Kubernetes ServiceAccount token issuer/signing keys | IdP issuer/JWKS or platform integration | Bootstrap authentication configuration |
| Identity | CN=username, O=groups | `system:serviceaccount:ns:name` | Subject/username/groups per mapping | Limited bootstrap identity/groups |
| Credential | Certificate + private key | Signed bearer JWT projected/rotated | Short-lived signed JWT/credential | Bootstrap credential, not for long-term use |
| Lifetime | X.509 NotBefore/NotAfter | TokenRequest expiry/binding | JWT exp + client refresh | Bootstrap TTL and lifecycle |
| Revocation | PKI/trust/expiry/rotation; not always instant | Token expiry/binding and linked objects | Token expiry/revocation via IdP/integration | Delete/expire bootstrap credential per owner |
| RBAC | Per authenticated username/groups | Per ServiceAccount/RoleBinding | Per mapped user/groups/RoleBinding or provider permissions | Minimal bootstrap permissions |
| Exposure risk | Private key reusable for a long time | Bearer token usable until invalid | Bearer JWT reusable while unexpired | Unauthorized party could try join/CSR within permissions |
| Recommendation | Short-lived/managed PKI; avoid shared admin certs | Projected token, right audience, minimal automount | SSO/MFA, short exp, prefixes + least privilege | Rotate/expire; use bootstrap strictly under control |

### 10.1. ServiceAccount Issuer ≠ Employee Login Provider

Kubernetes can publish public signing keys/issuer discovery info for ServiceAccount tokens so external systems can verify workload identity under supported federation models. However, a cluster's **ServiceAccount issuer** is a source for **workloads**, which does not mean **employee OIDC SSO** is configured.

If an external service trusts tokens with the Kubernetes issuer and its own audience, it still must verify claims/expiry/binding per its solution; never just decode the JWT and treat it as Kubernetes authorization. RBAC is the Kubernetes API server's policy and **does not grant permissions on cloud databases or SaaS APIs**.

### 10.2. Cloud Workload Identity Federation

Many platforms allow Pods to use ServiceAccount/projected tokens to exchange for **short-lived cloud API credentials** via workload identity federation. In that model:

~~~text
Pod → projected token with specific audience
    → cloud identity federation/exchange
    → short-lived cloud credentials
    → object store/database/cloud API
~~~

The trust relationship must bind **issuer, audience, and ServiceAccount namespace/name/subject** per provider. Having `serviceAccountName` alone does not grant cloud permissions, and a Kubernetes `RoleBinding` does not replace cloud IAM roles. Keep track of two permission layers: **Kubernetes RBAC** for the Kubernetes API and **cloud IAM/application policy** for the target service.

### 10.3. Do Not Reuse One Token Across Every API

A token issued for the Kubernetes API carries an audience for the API server; presenting it to an external service can be rejected due to a different `aud`. That is a **misuse-prevention control**, not a bug. If a Pod needs to call two services, design credentials with the right audience for **each recipient** rather than disabling audience validation.

## 11. Credential Lifecycle: Provisioning, Refresh, Rotation, and Offboarding

### 11.1. New Employee

~~~text
1. IAM/HR provisions corporate identity, MFA/device policy
2. Assign groups per team/project, permission duration
3. Login plugin fetches credentials from IdP via approved flow
4. API server verifies issuer/audience/signature/claims
5. RoleBinding/ClusterRoleBinding grants least-privilege access
6. kubectl auth whoami and can-i confirm access
7. Audit by username/group; never use a shared admin kubeconfig
~~~

Never send a kubeconfig containing a **shared client private key or bearer token** to an entire team. If a system requires a special access workflow, use SSO/exec plugins and grant permissions per revocable, auditable identity.

### 11.2. Team Transfer or Departure

Update group membership in the IdP/permission mappings, revoke sessions/refresh credentials per policy, check whether RoleBindings still grant access through old groups, monitor unexpired JWTs, and audit access. Because bearer/JWT tokens may be verified offline until expiry, **IdP logout or password change does not guarantee every old token is immediately rejected on every API server**; use short TTLs, revocation mechanisms where available, and emergency procedures.

### 11.3. ServiceAccount Rotation

Projected tokens are automatically managed by kubelet per lifetime; workloads must handle refresh. If an app copies the token once at startup and holds it for days, it may hit `401 Unauthorized` when the old token expires even though kubelet updated the file. Prefer Kubernetes client libraries or logic that re-reads the token from the projected volume on connection/request refresh.

If legacy credentials are static Secret tokens, migrate consumers one by one, manage disruption, and revoke gradually; do not assume deleting Pods alone invalidates all copies of a token.

### 11.4. PKI/Certificate Rotation

Prepare an inventory of certificates and expiries, CA chains, SANs, certificate signers, Kubernetes API/control-plane HA topology, kubelet client/server certificates, etcd/front-proxy certificates, and trust store owners. On kubeadm clusters, dedicated certificate management commands exist, yet **never run control-plane renew/rotate/reset commands** just because a lab mentions certificates.

A CA trust change can prevent all kubeconfigs/kubelets/addons from connecting. Coordinate simultaneous rollover for both **cert issuers** and **cert verifiers**, maintenance windows, safe backups, and rollback plans.

### 11.5. Protecting Secret Material

| Asset | Minimum Protection |
| --- | --- |
| X.509 client private key | Restricted file permissions, encrypted storage, rotation, never commit |
| Client certificate | Monitor expiry/SAN, assign owner and trust policy |
| Bearer JWT/SA token | Short lifetime, narrow audience, never log/copy into artifacts |
| OIDC refresh token | Protected plugin cache, endpoint/token revocation policy |
| ServiceAccount signing key | Platform/control-plane owners only, never distributed to tenants |
| TLS CA trust bundle | Integrity checks and update/rollback procedures |
| Kubeconfig `exec` plugin | Trusted executables only, verify updates/provenance |
| IdP group mappings | IAM ownership, prefixes, least-privilege review |

Never treat **base64** as encryption. JWT payloads and cert metadata are readable; keep sensitive data out of claims and never store real credentials in logs/docs.

## 12. Safe Lab: ServiceAccount, Projected Token, and RBAC in One Namespace

Lab objectives:

1. Create a dedicated namespace with a ServiceAccount `audit-reader`.
2. Grant strictly `get/list pods` **in that namespace**, without cluster-admin or Secret-reading rights.
3. Run a Pod **without an automatic token**, showing how automount can be disabled.
4. Run another Pod **explicitly declaring a projected ServiceAccount token** with an expiration, verifying **file existence without printing contents**.
5. Depending on admin permissions, test authorization via `kubectl auth can-i --as` with permitted impersonation, **without retrieving any token**.
6. Delete the entire lab upon completion.

**Prerequisites:** a test cluster, `kubectl` logged in as a user permitted to create Namespaces/ServiceAccounts/Roles/RoleBindings/Pods and perform `pods/exec` in the lab namespace. The cluster may enforce custom admission policies/Pod Security/ResourceQuotas; if permissions are missing, use a platform-prepared lab namespace or skip that step. **Never escalate privileges to bypass organizational policy.**

### 12.1. Check Context and Current Permissions

~~~bash
kubectl config current-context
kubectl config get-contexts
kubectl auth whoami
kubectl auth can-i create namespaces
kubectl auth can-i create serviceaccounts --namespace=identity-auth-lab
kubectl auth can-i create roles --namespace=identity-auth-lab
kubectl auth can-i create rolebindings --namespace=identity-auth-lab
kubectl auth can-i create pods --namespace=identity-auth-lab
~~~

`can-i` checks the **current caller's** permissions; answers may be `no` because the namespace does not exist yet or due to cluster scope. If not allowed to create Namespaces, ask the platform team for a dedicated namespace per standard process. Never use `--as=system:masters` or a shared admin kubeconfig to bypass restrictions.

Create the namespace if approved:

~~~bash
kubectl create namespace identity-auth-lab
kubectl get namespace identity-auth-lab
~~~

**If the namespace already exists and is not owned by you, do not overwrite or delete it.** Choose another approved name and update the namespace consistently across the manifests below.

### 12.2. Manifest for ServiceAccount, Role, RoleBinding, and Two Pods

Save as `identity-auth-lab.yaml`:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: audit-reader
  namespace: identity-auth-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-reader
  namespace: identity-auth-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: audit-reader-can-read-pods
  namespace: identity-auth-lab
subjects:
  - kind: ServiceAccount
    name: audit-reader
    namespace: identity-auth-lab
roleRef:
  kind: Role
  name: pod-reader
  apiGroup: rbac.authorization.k8s.io
---
apiVersion: v1
kind: Pod
metadata:
  name: no-auto-token
  namespace: identity-auth-lab
spec:
  serviceAccountName: audit-reader
  automountServiceAccountToken: false
  containers:
    - name: client
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: explicit-projector
  namespace: identity-auth-lab
spec:
  serviceAccountName: audit-reader
  automountServiceAccountToken: false
  containers:
    - name: client
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      volumeMounts:
        - name: projected-api-token
          mountPath: /var/run/secrets/tokens
          readOnly: true
  volumes:
    - name: projected-api-token
      projected:
        sources:
          - serviceAccountToken:
              path: api-token
              expirationSeconds: 3600
              # Audience omitted: uses the API server's default audience.
~~~

In this example:

- `audit-reader` has `automountServiceAccountToken: false` at the ServiceAccount level, and both Pods also explicitly disable automatic mounting.
- `no-auto-token` declares no projected volume, so **no automatic API token file should exist**.
- `explicit-projector` still receives an **explicitly requested projected token** at `/var/run/secrets/tokens/api-token`. Disabling automatic mounting does not forbid explicitly declaring a token projection source.
- Permissions for `get/list pods` belong to the **RoleBinding**, not to having a token file.
- The projected token has an expiration, and kubelet handles refresh per semantics; **do not/never `cat` the token file to the terminal**.

Apply:

~~~bash
kubectl apply -f identity-auth-lab.yaml
kubectl -n identity-auth-lab get serviceaccounts,roles,rolebindings,pods
kubectl -n identity-auth-lab wait \
  --for=condition=Ready pod/no-auto-token --timeout=180s
kubectl -n identity-auth-lab wait \
  --for=condition=Ready pod/explicit-projector --timeout=180s
~~~

If a Pod fails to become Ready due to image registry, scheduling, or admission, read `kubectl describe pod` and adjust image/security settings per platform process. Never escalate ServiceAccount permissions or run privileged Pods just to bypass policy.

### 12.3. Verify Token Existence Without Exposing Credentials

**Never run `cat /var/run/secrets/tokens/api-token`.** The test only answers "does a non-empty file exist?":

~~~bash
kubectl -n identity-auth-lab exec explicit-projector -- \
  sh -c 'if test -s /var/run/secrets/tokens/api-token; then echo "projected token present"; else echo "projected token missing"; fi'

kubectl -n identity-auth-lab exec no-auto-token -- \
  sh -c 'if test -e /var/run/secrets/kubernetes.io/serviceaccount/token; then echo "unexpected automatic token"; else echo "automatic token absent"; fi'
~~~

Expect `projected token present` for the explicit Pod and `automatic token absent` for the no-auto-token Pod. No real JWT is printed. If an admission webhook/sidecar injects another volume or platform token projection fails, results may differ; inspect `spec.volumes`, Pod Events, and CSI/kubelet configs within granted read permissions.

### 12.4. Confirm Current Identity Differs from the Pod's ServiceAccount

~~~bash
# Identity and permissions of the current KUBECTL USER, not the Pod ServiceAccount:
kubectl auth whoami
kubectl auth can-i list pods -n identity-auth-lab

# Inspect ServiceAccount state and RBAC config:
kubectl -n identity-auth-lab get serviceaccount audit-reader -o yaml
kubectl -n identity-auth-lab get role pod-reader -o yaml
kubectl -n identity-auth-lab get rolebinding audit-reader-can-read-pods -o yaml
~~~

`kubectl auth whoami` confirms the **credentials of the user running kubectl**—it does not "switch" to the Pod service account just because the Pod was created. The ServiceAccount and RBAC RoleBinding can grant `list pods`, while the current caller holds separate permissions.

### 12.5. Optional: `can-i` Under ServiceAccount Identity with Valid Impersonate Rights

If a platform administrator **already holds impersonate permission** and is authorized to run negative authorization tests in the lab namespace:

~~~bash
# Do not use/request impersonate permission solely to run this lab.
kubectl auth can-i list pods -n identity-auth-lab \
  --as=system:serviceaccount:identity-auth-lab:audit-reader

kubectl auth can-i list secrets -n identity-auth-lab \
  --as=system:serviceaccount:identity-auth-lab:audit-reader
~~~

With RoleBindings matching the lab manifest and **no other grants**, expected outputs are `yes` for `list pods` and `no` for `list secrets`. However, if the cluster has ClusterRoleBindings or authorization modes granting extra rights to `system:serviceaccounts`/anonymous, results may differ. If the caller **lacks impersonate permission**, the API server may deny the check without evaluating the target identity. That is a **protective control**, not a ServiceAccount bug.

### 12.6. Separating Authentication from Authorization by Removing the RoleBinding

To observe **authorization** changes in the lab namespace **without printing tokens**, delete the test RoleBinding:

~~~bash
kubectl -n identity-auth-lab delete rolebinding audit-reader-can-read-pods
kubectl -n identity-auth-lab get serviceaccount audit-reader
kubectl -n identity-auth-lab get pod explicit-projector -o wide
~~~

The Pod and ServiceAccount remain, and the projected token file may still exist; however, `get/list pods` permissions from this RoleBinding are revoked. If running a valid `can-i --as` check, the result flips to `no` once authorization state converges, assuming no other grants exist.

**Lesson:** revoking permissions via RBAC **differs** from revoking/rotating a token. A caller can still authenticate while receiving Forbidden for that action. To continue the demo, re-apply the manifest under control:

~~~bash
kubectl apply -f identity-auth-lab.yaml
~~~

### 12.7. Lab Cleanup

Only when certain the namespace is dedicated to this lesson and contains no workloads or data belonging to others:

~~~bash
kubectl delete namespace identity-auth-lab
~~~

This deletes the ServiceAccount, Role, RoleBinding, and both lab Pods; kubelet will stop serving projected tokens for deleted Pods per lifecycle semantics. **Never treat deleting a namespace as a guarantee that every JWT copied into external systems is invalidated**; token expiry, audience, validation, and recipient caches can still matter.

## 13. Layered Diagnostics: TLS, Authentication, Authorization, and Admission

### 13.1. Read-Only Runbook Before Changing Permissions

~~~bash
kubectl config current-context
kubectl config get-contexts
kubectl config view --minify
kubectl auth whoami
kubectl auth can-i get pods -n <NAMESPACE>
kubectl auth can-i list pods -n <NAMESPACE>
~~~

Then branch:

~~~text
1. Can the client establish HTTPS to the API server?
    No  → DNS, routing, firewall, proxy, TLS handshake
    Yes
    ↓
2. Does the server certificate match CA/SAN/expiry?
    No  → fix trust chain/cert through the PKI owner
    Yes
    ↓
3. Does the API server authenticate the client credential?
    No  → 401: client cert, token, JWT issuer/audience/expiry/signature,
               kubeconfig exec plugin, or identity provider
    Yes
    ↓
4. Is the caller authorized for the resource/verb/namespace?
    No  → 403: RBAC/authorizer, group mapping, impersonation
    Yes
    ↓
5. Do admission/quotas/policies reject the object?
    Yes → validation/admission webhook, Pod Security, ResourceQuota
    No
    ↓
6. API operation accepted; workload still needs reconcile/schedule/Ready.
~~~

**Never place real tokens in debug commands or logs.** All real JWT inspection must use approved internal/IdP/platform tools—avoid uploading credentials to external web utilities.

### 13.2. Common Error Table

| Symptom | Likely Cause | How to Check |
| --- | --- | --- |
| `x509: certificate signed by unknown authority` | Kubeconfig CA does not trust API server or server changed chain | Server URL, CA path/data, PKI owner, certificate chain |
| `x509: certificate is valid for X, not Y` | Server cert SAN does not match URL/IP | Kubeconfig `cluster.server`, certificate SAN, LB endpoint |
| `certificate has expired or is not yet valid` | Client or server cert expired, clock skew | Identify client vs. server side, expiry, system time |
| `You must be logged in to the server` | Authentication failed | Kubeconfig credential, token issuer/audience/expiry, plugin |
| `401 Unauthorized` with SA token | Expired token, wrong audience, SA/Pod binding invalid | Projected volume config, TokenRequest lifetime, `serviceAccountName` |
| `401 Unauthorized` with OIDC | Issuer/audience/signature/claim mapping mismatch | IdP metadata, control-plane config, redacted JWT validation logs |
| OIDC JWT has new `kid` yet API rejects it | Signing key rotation/JWKS cache/discovery issue | IdP JWKS health, API server auth logs, rollout policy |
| `403 Forbidden: cannot list pods` | Authn OK, missing RBAC verb/resource/namespace | `kubectl auth whoami` + `can-i`, RoleBindings |
| User has IdP group, yet RBAC doesn't match | Username/group prefix, claim name, group mapping mismatch | `AuthenticationConfiguration`/flags and RoleBinding subjects |
| Pod has no mounted token | `automountServiceAccountToken: false`, no projection, admission policy | PodSpec/ServiceAccountSpec, Pod volumes |
| Pod has projected token, yet API calls return 401 | Wrong audience, expiry, app caching old token, wrong issuer | Token projection, app refresh, server token config |
| `kubectl exec plugin: executable not found` | CLI missing plugin or wrong kubeconfig path | Kubeconfig `user.exec`, installed plugin, platform setup |
| Browser login succeeds, yet `kubectl` returns 401 | IdP session valid, but token is not for the K8s API | Token audience/issuer, exec plugin output, provider policy |
| Login can `get pods`, cannot `get secrets` | Least-privilege RBAC working as designed | `can-i` and Role/RoleBinding |
| `impersonate users` error when running `--as` | Caller lacks impersonate permission | RBAC impersonate permissions, test as actual user |
| Auth webhook unavailable | Webhook endpoint/TLS/timeout/cache failure | Platform/controller events/logs per permissions |
| Managed cluster cloud CLI credential expired | IAM SSO session/token cache expired | Official provider login/plugin guidance |
| Kubelet cannot join cluster | Bootstrap token expired, discovery/CSR approval/TLS error | Node bootstrap/CSR events per owner |
| Request denied by admission webhook | Authn/RBAC may be OK; admission policy rejected | Webhook/quota/Pod Security message |
| `connect: connection refused` or timeout | API server/LB/firewall/network, not necessarily JWT | API endpoint, DNS, routes, LB/control-plane health |
| Token copied into CI logs | Credential exposure | Incident response/rotation/audit, not merely editing RBAC |

### 13.3. When to Use `kubectl auth whoami`?

Use it when suspecting a kubeconfig plugin is supplying a different identity than expected (especially across multiple contexts, multiple IdPs, or cloud credential caches). Compare the username/groups seen by the API server against RoleBinding subjects. If this command is unsupported/disallowed by the cluster API, do not copy the token to decode manually on an external website; ask an admin to inspect redacted authentication/audit logs.

### 13.4. Investigating OIDC 401 Without Pasting Tokens

Check in order:

1. Are you using the **right cluster context** and right IdP login plugin/profile?
2. Does the IdP issuer URL match the control-plane configuration and `iss` metadata?
3. Does the token audience match the configured Kubernetes API/client ID?
4. Is the token within `exp` and valid for `nbf` without clock skew?
5. Do the JWT header/signature algorithm and `kid` have a matching key in JWKS?
6. Are username/group claim mappings and validation rules valid?
7. Can the API server fetch/refresh issuer discovery/JWKS using the proper trust CA and network?
8. Are the authentication provider/cache/webhook healthy?

Only after the token authenticates should you check RBAC. **Never broaden RoleBindings to fix a JWT issuer or signature failure**.

### 13.5. Investigating 403 After the Token Is Accepted

Inspect:

~~~bash
kubectl auth whoami
kubectl auth can-i list pods -n <NAMESPACE>
kubectl -n <NAMESPACE> get roles,rolebindings
~~~

With suitable read-only permissions, check `ClusterRoleBindings` granting permissions to shared groups. Compare every element: **verb, resource, API group, namespace, subresource**; e.g., `pods/exec` differs from `pods`. For impersonation checks, verify the caller also holds matching impersonate rights.

A Role granting `get/list pods` **does not** grant `get secrets`, `create deployments`, `pods/exec`, or `create serviceaccounts/token`. Never assume all "Pod-related" actions share one RBAC verb.

### 13.6. Distinguishing API Audit Logs from Application Logs

Kubernetes audit logs record user, groups, verb, resource, and response status; audit policy and retention depend on cluster configuration. They show whether the API server saw `system:serviceaccount:...`, `idp:...`, or a client cert user.

Do not turn on full header/body logging in production to "find tokens"; that risks exposing credentials and sensitive data. Access logs of an application API behind a Gateway **are not Kubernetes audit logs** and do not necessarily share the same user identities.

## 14. Case Study: Employee Logs Into SSO Successfully, Yet `kubectl` Remains Unauthorized

**Context:** a new employee signs into the IdP via browser, passing MFA. Kubeconfig runs an exec plugin and sends credentials to the Kubernetes API. The API server returns:

~~~text
error: You must be logged in to the server (Unauthorized)
~~~

**Verified evidence:**

~~~text
IdP issuer: https://idp.example.test/realms/platform
API server JWT audience: kubernetes-api
Credential sent by plugin:
  token type: JWT (verified with internal tool)
  aud: browser-portal
  iss: https://idp.example.test/realms/platform
  exp: valid (unexpired)
~~~

This is **mock information**, containing no real token. The error lies primarily in **audience**: the token was issued for `browser-portal`, not `kubernetes-api`.

### Layer-by-Layer Analysis

1. Browser login/MFA success does not guarantee the CLI receives a token with the audience trusted by Kubernetes.
2. Issuer and expiry look right, yet the API server must also verify `aud` and signature.
3. Because the token did not authenticate, **RoleBindings were not evaluated yet**.
4. Correct fix: adjust the IdP OAuth/OIDC client/plugin flow via the platform owner so the CLI obtains credentials intended for the Kubernetes API—do not edit token JSON or disable audience verification.
5. Once authentication succeeds, use `kubectl auth whoami`/`can-i` to verify group mappings and permissions.

**Do not:** grant a `cluster-admin` ClusterRoleBinding to the user or change `--oidc-client-id` to the web portal's audience just to make the current token "work." Both unintentionally widen the trust boundary.

## 15. Case Study: Pod Has a Valid Token, Yet Lacks Permission to Read a ConfigMap

**Context:** a Deployment in namespace `orders` uses ServiceAccount `orders-reader` with an unexpired projected token. The app calls the Kubernetes API to read ConfigMap `orders-settings` and gets `403 Forbidden`.

~~~text
User "system:serviceaccount:orders:orders-reader"
cannot get resource "configmaps"
in API group "" in the namespace "orders"
~~~

### Analysis

- The token passed **authentication**, letting the API server resolve the exact ServiceAccount username.
- No valid RBAC `get configmaps` permission exists for this subject, so **authorization** denied it.
- No changes to certificates, ServiceAccount issuer, OIDC settings, or TokenRequest lifetime are needed.

If the application genuinely needs to read that exact ConfigMap, a Role can restrict access by object name:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-orders-settings
  namespace: orders
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["orders-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-reader-config-access
  namespace: orders
subjects:
  - kind: ServiceAccount
    name: orders-reader
    namespace: orders
roleRef:
  kind: Role
  name: read-orders-settings
  apiGroup: rbac.authorization.k8s.io
~~~

This example is illustrative only—**do not apply to a production `orders` namespace without review**. `resourceNames` paired with `get` fits reading a single object; do not assume it protects all `list/watch` operations identically. If the app only needs the **ConfigMap contents** without calling the Kubernetes API dynamically, consider mounting the ConfigMap as a volume or injecting environment variables instead of giving the Pod an API token and permissions.

**Lesson:** eliminating unnecessary Kubernetes API calls is often more effective at reducing risk than issuing extra permissions.

## 16. Case Study: Untrusted Kubeconfig `exec` Plugin

**Context:** a colleague sends a "pre-configured production kubeconfig" containing:

~~~yaml
users:
  - name: company-user
    user:
      exec:
        apiVersion: client.authentication.k8s.io/v1
        command: ./helper-from-unknown-source
        interactiveMode: IfAvailable
~~~

If you open the file and run `kubectl`, the client may attempt to execute `./helper-from-unknown-source` to retrieve credentials. This is **code executed on the recipient's machine**, not just connection strings. On a workstation holding cloud credentials, browser SSO caches, or private keys, an untrusted executable can have severe consequences.

### Proper Procedure

1. Verify the kubeconfig's origin and authorization for use; never run unfamiliar plugins.
2. Verify the path/signature/version of platform-approved login plugins.
3. Never copy `client-key-data`/tokens from shared kubeconfigs when SSO is available.
4. Log in with your personal identity and run `kubectl auth whoami` to confirm.
5. If untrusted code may have executed, notify the security owner and rotate potentially exposed credentials per incident response.

**Lesson:** kubeconfig is a **configuration capable of triggering local command execution**, so distribution and review must be treated as part of supply-chain security.

## 17. Case Study: OIDC Group Accidentally Collides with System Group

**Context:** a platform team tests integrating an IdP. The OIDC authenticator takes the `groups` claim directly without a prefix. A token contains a group matching a special Kubernetes system group name while broad ClusterRoleBindings exist for that system group.

### Risk and Prevention

If the group claim source is not strictly governed or lacks a prefix, an external user group can collide with the cluster's reserved identity namespace, creating privilege escalation risk.

Design approach:

- Use prefixes such as `idp:` for usernames and groups with consistent naming conventions.
- Ensure JWT `iss`/`aud`/signature and validation rules are strictly enforced.
- Restrict who can edit group memberships in the IdP and map groups into Kubernetes.
- Never grant `system:masters` or high-privilege system groups to everyday users.
- Audit all RoleBindings/ClusterRoleBindings with broad subjects like `system:authenticated` or multi-tenant groups.
- Run negative access tests: users from the same IdP outside the approved group must **not** be able to modify/delete sensitive resources.

Never craft a fake token to test bypassing production authentication. The lesson's objective is **preventing misconfigured trust at design time**, not simulating attacks.

## 18. Runbook for Safely Changing or Fixing Authentication

### Step 1 — Classify the Current Mechanism

Determine whether the cluster uses kubeadm/self-managed client certs/OIDC flags, structured JWT config, token webhooks, proxy authentication, or managed IAM integration. Never guess from a cloud provider name, kubeconfig user alias, or a video tutorial.

### Step 2 — Audit Trust Anchors and Owners

List API server URL/CA, client CA, ServiceAccount issuer/signing policy, IdP issuer/JWKS, token audiences, and trust roots. Every asset must have an owner, change log, and rotation procedure. Never upload private keys or real tokens into documentation systems.

### Step 3 — Separate Authentication from RBAC

For callers that can connect, use `kubectl auth whoami`, `kubectl auth can-i`, and error messages to separate 401 from 403. Identify the actual username/groups seen by the API server, then inspect RoleBinding subjects and verbs/resources/namespaces. Never grant admin just to "make the error go away."

### Step 4 — Verify Token Lifetimes and Audiences

For ServiceAccounts, prefer TokenRequest/projected tokens and ensure applications refresh them. For OIDC, check IdP discovery/JWKS, `iss`/`aud`/`exp`, username/group mappings, token caches, and system clocks. For certificates, inspect SAN/CA/expiry and private key integrity.

### Step 5 — Roll Out Changes via Staging/Canary

Before modifying production API server authentication config/CAs, test on a suitable cluster/canary, measure login success and `401/403` rates, verify break-glass credentials, and prepare HA rollout/rollback. On managed Kubernetes, follow official provider control-plane tooling.

### Step 6 — Monitor Workload Impact

A ServiceAccount issuer/verification key change can affect Pods using tokens, admission webhooks, CI/CD, operators, or cloud workload identity. An IdP group prefix change can break every RoleBinding referencing old group names. Inventory all consumers before rollout.

### Step 7 — Preserve Evidence While Minimizing Secrets in Logs

Audit operations with user/group/verb/resource/status, timestamp, client IP, and context per policy; never enable debug logs that capture bearer headers or private keys. If credentials leak, scope affected audiences, expiry, RBAC, and IAM permissions, rotate/revoke via owners, and watch for misuse.

### Step 8 — Test and Close the Incident

Test both positive and negative cases: valid authorized user, valid unauthorized user, wrong-audience token, expired token, untrusted certificate, unapproved IdP group, and ServiceAccount denied Secret reads. Close the incident when the **right identity has the right permissions and unauthorized identities are denied**, not merely when one `kubectl get pods` succeeds.

## 19. Self-Check Questions

**1. Does a RoleBinding create a Kubernetes User object for employees to log in?**  
No. User identity comes from an authenticator; a RoleBinding only grants permissions to an authenticated username/group.

**2. Do a TLS server certificate and an X.509 client certificate serve the same purpose?**  
No. The server certificate lets clients verify the API server; the client certificate lets the API server authenticate the caller when a client CA is configured.

**3. In Kubernetes X.509 client authentication, what are CN and O typically used for?**  
CN is the username; Organization (O) provides groups.

**4. Is `O=system:masters` in a client certificate safe for everyday employee use?**  
No. It is an ultra-privileged group and must be protected behind strict break-glass/PKI governance.

**5. If a JWT token has three base64url segments, does Kubernetes accept it automatically?**  
No. The API server must trust the configured authenticator and verify signature, issuer, audience, expiry, and claims.

**6. Why must a token issued for `browser-portal` not be used to call the Kubernetes API?**  
Its audience does not match the API server; cross-purpose token reuse must be rejected under proper validation.

**7. A user logs into SSO successfully, yet `kubectl get secrets` returns Forbidden. Where should you inspect?**  
RBAC/authorizers, username/group mapping, verb/resource/namespace. Do not rush to modify issuers or certificates.

**8. How do `401 Unauthorized` and `403 Forbidden` differ?**  
401 generally indicates authentication failed; 403 generally indicates the caller authenticated yet lacks permission for the operation.

**9. Is a ServiceAccount token meant to be an employee account by default?**  
No. It identifies a namespaced workload/process, typically using short-lived projected tokens.

**10. Why is `automountServiceAccountToken: false` helpful?**  
It avoids automatically placing API credentials inside Pods that do not need the Kubernetes API, reducing token exposure if the app is compromised.

**11. Can a Pod with automount disabled still declare an explicit `serviceAccountToken` projected volume?**  
Yes. Disabling automatic mounting does not prohibit explicit token projection if supported by the cluster/policy.

**12. Do TokenRequest/projected tokens require legacy long-lived Secret tokens?**  
Usually no. Kubelet/API server issue and renew short-lived tokens through the modern mechanism.

**13. If a Pod keeps an old token in RAM after kubelet updates the file, what error tends to happen?**  
The old token expires and the API server returns 401. Apps should use proper client library/refresh logic.

**14. Is it safe to paste `kubectl create token` output into an issue tracker?**  
No. It prints a bearer credential to stdout that can be reused while valid.

**15. Is kubeadm's bootstrap token the standard login method for developers?**  
No. It serves node TLS bootstrap/CSR workflows with limited permissions.

**16. An OIDC IdP issues group `team-a-readers`, while the API server adds prefix `idp:`. Which name goes in the RoleBinding?**  
`idp:team-a-readers` after mapping, provided that is the real username/group resolved by the API server.

**17. Can `exec` in kubeconfig run a local executable?**  
Yes. Use only trusted kubeconfigs/plugins; never execute binaries from unknown sources.

**18. Does managed Kubernetes always let you edit `--oidc-issuer-url`?**  
No. The provider may manage API server authentication and offer separate IAM/SSO integrations.

**19. Does any ReferenceGrant or NetworkPolicy automatically provide Kubernetes authentication?**  
No. They address reference authorization or network traffic in different scopes and do not make the API server trust credentials.

**20. Does `kubectl auth whoami` inspect the newly created Pod's identity or the command runner's identity?**  
The credentials of the **person running kubectl**, unless the client is explicitly configured with different credentials.

**21. Are the ServiceAccount signing key and the human OIDC IdP issuer the same thing?**  
No. They belong to distinct sources and trust models even though both may use JWTs.

**22. If a token leaks and its RoleBinding is deleted, can you declare the incident over immediately?**  
No. Evaluate token expiry, audience, other permissions, recipient caches, credential rotation, and audit logs.

**23. Do JWT group membership changes in the IdP take effect immediately across all API servers?**  
Not necessarily. Already-issued tokens may carry old group claims until they expire/refresh or are revoked per supported mechanisms.

**24. Why does a Role for `get/list pods` not grant `pods/exec`?**  
`pods/exec` is a subresource with its own RBAC permission; it must be granted explicitly if genuinely needed.

**25. Should `--insecure-skip-tls-verify` be enabled to fix a CA mismatch?**  
Not for normal connections; fix CA/certificate trust, hostname/SAN, and certificates via the platform PKI owner.

## 20. Checklist and References

| Goal | Configuration or Check |
| --- | --- |
| Right cluster/context? | `kubectl config current-context`, `config get-contexts` |
| API server endpoint and trust CA | kubeconfig `cluster.server` / `certificate-authority(-data)` |
| No keys/tokens exposed in kubeconfig | Avoid `--raw`, manage file permissions, trusted exec plugins |
| Verify current caller | `kubectl auth whoami` when cluster-supported |
| Caller API permissions | `kubectl auth can-i <verb> <resource> -n <namespace>` |
| X.509 client identity | CN username, O groups, trusted client CA |
| TLS server identity | Trusted CA, certificate SAN, expiry, right API endpoint |
| JWT validation | Issuer, audience, signature/JWKS, exp/nbf, claim mapping |
| Human SSO integration | IdP/exec plugin, OIDC/JWT config or provider IAM |
| Group prefix | Avoid `system:`; RoleBinding subject matches mapped group |
| ServiceAccount identity | `system:serviceaccount:<ns>:<sa>` |
| Reduce default tokens | `automountServiceAccountToken: false` |
| Projected bound token | `volumes[].projected.sources[].serviceAccountToken` |
| Token audience/expiry | `audience`, `expirationSeconds`, TokenRequest policy |
| ServiceAccount permissions | Role/RoleBinding least privilege |
| Node bootstrap | kubeadm bootstrap token, CSR signing/approval per owner |
| Node identity | Kubelet X.509 client cert, Node authorizer/NodeRestriction |
| Authentication 401 | Invalid token/cert, issuer/aud/exp/signature/CA |
| Authorization 403 | RBAC verbs/resources/namespace, groups, impersonation |
| Admission denied | Webhook/Pod Security/ResourceQuota separately |
| Managed control plane | Follow provider IAM/access integration; do not tweak apiserver flags arbitrarily |
| Credential lifecycle | Short-lived, refresh, rotation, offboarding, audit |
| Production change safety | Staging, break-glass, rollback, HA, no secret logs |
| Lab cleanup | Delete only dedicated namespace `identity-auth-lab` |

Official references to verify against **actual Kubernetes versions, cluster mechanisms, IdPs, and providers**:

- [Kubernetes Authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/) — X.509, ServiceAccount, OIDC, webhooks, anonymous, authentication config.
- [Kubernetes Authorization](https://kubernetes.io/docs/reference/access-authn-authz/authorization/) — authorization stage following authentication.
- [RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Roles, RoleBindings, Groups, ServiceAccounts, and impersonation controls.
- [Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — workload identity and related permissions.
- [Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/) — automount, projected tokens, TokenRequest.
- [Service Account Token Volume Projection](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/#serviceaccount-token-volume-projection) — audience and expiration.
- [Managing Service Accounts](https://kubernetes.io/docs/reference/access-authn-authz/service-account-admin/) — ServiceAccount token issuer and lifecycle.
- [Organizing Cluster Access Using kubeconfig Files](https://kubernetes.io/docs/concepts/configuration/organize-cluster-access-kubeconfig/) — contexts, users, and clusters structure.
- [Kubernetes client-go Credential Plugins](https://kubernetes.io/docs/reference/access-authn-authz/authentication/#client-go-credential-plugins) — exec plugins and credential flow.
- [Certificate Signing Requests](https://kubernetes.io/docs/reference/access-authn-authz/certificate-signing-requests/) — CSRs and certificate approval.
- [TLS Bootstrapping](https://kubernetes.io/docs/reference/access-authn-authz/kubelet-tls-bootstrapping/) — kubelet and node identity.
- [Bootstrap Tokens](https://kubernetes.io/docs/reference/access-authn-authz/bootstrap-tokens/) — node bootstrap/join tokens.
- [Kubeadm Certificate Management](https://kubernetes.io/docs/tasks/administer-cluster/kubeadm/kubeadm-certs/) — cert inventory/renewal in kubeadm clusters.
- [Kubernetes Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — auditing request identity and authorization outcomes.
- [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html) — issuer, ID token, and OIDC identity claims.

**Conclusion:** Kubernetes can accept identities via **X.509 client certificates**, **ServiceAccount/TokenRequest tokens**, **JWT/OIDC from an IdP**, webhooks, or managed-provider integrations, yet **only sources properly configured and trusted by the API server** will authenticate successfully. TLS protects the channel and verifies the server; authentication determines **who is calling**; RBAC/authorizers decide **what they may do**; admission determines whether the request satisfies policies. Safe operations require **short-lived credentials, verified audience/issuer/signature, protected client keys, non-escalating group mappings, minimal projected tokens, rotation/offboarding workflows, and separate triage of 401/403**. Never alter the control plane or hand out admin privileges to fix authentication errors, and never treat a valid token as proof that a workload or application is secure.
