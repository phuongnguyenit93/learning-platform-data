# Authenticating Requests to the Orchestration Platform API

## Why Must an Orchestration Platform Authenticate Requests?

The Kubernetes API is the central interface through which operators, CI/CD systems, controllers, schedulers, and workloads manage resources in a cluster. A request might create a Deployment, read a Secret, delete a Pod, or change network configuration. If the API server cannot identify who is sending a request, the platform cannot apply appropriate access policies and cannot attribute accountability for each operation.

**Authentication** is the step of determining the identity of the requester. The result can be a user, a group of users, a ServiceAccount, or the identity of an integrated system. After authentication, Kubernetes passes the identity and associated attributes to the **authorization** step to decide whether that identity is allowed to perform the action on the resource.

These two steps are related but not interchangeable:

- Authentication answers: **Who is sending the request?**
- Authorization answers: **What is that identity allowed to do?**

A user may authenticate successfully yet still not be allowed to delete a Pod in the production namespace. Conversely, a RoleBinding granting permissions will not help a user log in if the API server cannot authenticate their identity.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners need to understand how the orchestration platform's API identifies users and workloads, how to protect authentication credentials, and how to distinguish authentication errors from authorization errors during cluster operations.

## Processing Flow of a Request to the Kubernetes API

When a client such as `kubectl` or an automation system sends a request, the API server processes it through multiple layers. Conceptually, the flow typically includes:

1. The client establishes a TLS connection to the API server endpoint and verifies the server certificate.
2. The API server checks the client's authentication credentials using one or more configured authentication mechanisms.
3. If authentication succeeds, the API server constructs identity information for the request, including username, groups, and additional attributes.
4. Authorization checks whether the identity has permission to perform the requested verb on the resource, namespace, or scope.
5. Admission control applies additional policies that can mutate or reject the object.
6. The API server validates the object, processes the request, and persists changes to the state store if the request is valid.

~~~mermaid
flowchart TD
    Client[User / kubectl / controller] --> TLS[TLS connection to API server]
    TLS --> Verify[Client verifies server certificate]
    Verify --> AuthN[Authentication: identify caller]
    AuthN -->|Failed| Reject401[Reject: 401 Unauthorized]
    AuthN -->|Succeeded: UserInfo| AuthZ[Authorization: check permissions]
    AuthZ -->|Insufficient permissions| Reject403[Reject: 403 Forbidden]
    AuthZ -->|Allowed| Admission[Admission control]
    Admission -->|Rejected by policy| RejectPolicy[Reject per policy]
    Admission --> Validate[Validate and process API request]
    Validate --> Store[(Persist state)]
~~~

This simplified diagram distinguishes the steps. Authentication, authorization, and admission configurations can vary across clusters. TLS protects the communication channel and helps the client verify the legitimate API server; authentication determines the client's identity. These are two distinct functions.

## TLS: Verifying the API Endpoint and Protecting the Channel

Clients must connect to the legitimate API server and protect data in transit. The Kubernetes API is normally accessed over HTTPS. In TLS, the client checks the server certificate, endpoint name, and trusted certificate chain. This prevents sending tokens or authentication credentials to a spoofed endpoint.

Depending on the authentication mechanism, the client may also present a client certificate during the TLS handshake. This is the mutual TLS (mTLS) model: both client and server prove their identities at the TLS layer. However, not all clusters use client certificates for human users; many environments use OIDC or tokens.

Distinguish clearly:

- **Server certificate:** Proves that the endpoint the client is connecting to is the trusted API server.
- **Client certificate:** Can be used by the API server as client authentication credentials if the corresponding CA and authentication mechanism are configured.
- **Bearer token:** Typically sent in the HTTP `Authorization` header after TLS is established; a token does not replace TLS.
- **TLS trust configuration:** The CA bundle in kubeconfig enables the client to verify the server certificate.

Do not disable server certificate verification as a quick fix for TLS errors. Configurations that skip verification can cause clients to accept a spoofed endpoint and leak tokens. When a certificate expires or the CA changes, update the trust bundle and certificates following cluster administration procedures.

## Common Authentication Mechanisms

The Kubernetes API server can integrate multiple authentication methods. Enabled mechanisms depend on how the cluster is deployed and organizational policy.

### Client Certificate Authentication

With client certificates, a user or system has a public/private key pair and a certificate signed by a CA trusted by the API server. When the client presents the certificate, the API server verifies its signature and validity period. The Kubernetes identity is typically derived from the certificate's Subject:

- Common Name (CN) is typically used as the username.
- Organization (O) can be mapped to groups.

For example, a certificate with CN `dev-thao` and O `platform-readonly` can establish a user identity `dev-thao` belonging to group `platform-readonly`. Exact mapping depends on certificate contents and authentication configuration.

The advantage of client certificates is that passwords do not need to be sent with every request, making them suitable for administrative environments with centralized certificate issuance processes. However, the organization must manage issuance, renewal, revocation, and private key protection. If a private key is compromised, an attacker can use the certificate until it expires or a revocation mechanism takes effect.

Do not share a single client certificate across multiple people. Each identity must have distinct identification and lifecycle management for auditing and revocation when personnel or systems change.

### Bearer Tokens

A bearer token is a credential string sent by the client in the HTTP `Authorization` header in `Bearer` format. The API server verifies the token using a configured mechanism, such as ServiceAccount tokens, OIDC tokens, or a webhook authenticator.

Example request format:

~~~http
GET /api/v1/namespaces/shop/pods HTTP/1.1
Host: api.cluster.example.com
Authorization: Bearer <ACCESS_TOKEN>
~~~

Tokens have bearer semantics: whoever possesses the token can use it. Therefore, tokens must be protected like passwords. Do not record tokens in source code, logs, tickets, screenshots, or shareable command histories. Transmit tokens only over HTTPS and issue tokens with appropriate lifetimes, audiences, and scopes when supported by the mechanism.

If a token is leaked, revoke or invalidate it according to the token-issuing mechanism, inspect audit logs, and assess operations performed under that identity.

### OpenID Connect (OIDC)

OIDC allows Kubernetes to integrate with an external identity system such as an organization's identity provider. Users log in through the identity provider; the client receives an OIDC token and sends it to the API server. The API server verifies the signature, issuer, audience, expiration, and required claims as configured.

Commonly used claims include:

- **sub:** Subject identifier in the identity provider.
- **iss:** Issuer that issued the token.
- **aud:** Intended audience for the token.
- **exp:** Token expiration timestamp.
- **email**, **preferred_username**, or a similar claim: can be used as the username if configuration permits.
- **groups:** List of user groups, if the identity provider issues this claim.

OIDC enables organizations to unify login workflows, MFA, account lifecycles, and group management. When a user leaves the organization or an account is locked, the identity provider can stop issuing new tokens. However, already-issued tokens may remain valid until expiration depending on the system's verification and revocation mechanisms. Therefore, token lifetimes and offboarding procedures for disabled accounts must be designed accordingly.

The API server must be configured with the exact issuer and audience. If the audience does not match, the token can be rejected even if its signature is valid. Group claims must also be mapped consistently so the RBAC step uses the exact group names.

### ServiceAccount Tokens for Workloads

Pods often need an identity to call the Kubernetes API, such as a controller reading a Deployment or an operator updating a Custom Resource. Kubernetes provides **ServiceAccounts** as workload identities.

Every namespace has a `default` ServiceAccount, but applications should use dedicated ServiceAccounts with appropriate names and permissions. When a Pod uses a ServiceAccount, Kubernetes can provide a token via a projected volume. With modern mechanisms, kubelet requests a token through the TokenRequest API; the token can be constrained by lifetime and audience, and renewed over its lifecycle.

Example Pod using a dedicated ServiceAccount:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-controller
  namespace: shop
automountServiceAccountToken: false
---
apiVersion: v1
kind: Pod
metadata:
  name: catalog-sync
  namespace: shop
spec:
  serviceAccountName: catalog-controller
  automountServiceAccountToken: true
  containers:
    - name: sync
      image: registry.example.com/shop/catalog-sync:v1.0.0
~~~

The example enables token mounting on the Pod for illustration; in practice, determine whether the container genuinely needs to call the API. If a workload does not need Kubernetes API access, disable automatic token mounting on the ServiceAccount or Pod. If it does, grant only least-privilege RBAC permissions and avoid using the default ServiceAccount for every application.

Projected ServiceAccount tokens typically have an expiration time and are renewed automatically. Do not rely on legacy auto-created long-lived Secret tokens if the cluster supports TokenRequest/projected tokens. Token issuance behavior, lifetime, and audience depend on the Kubernetes version and API server configuration.

### Webhook Token Authentication

The API server can forward tokens to an external authentication service through a webhook authenticator. This service receives a `TokenReview` request and returns the authentication result along with `UserInfo` if the token is valid.

The webhook mechanism is useful when an organization has a proprietary identity system or needs to integrate a token source not handled directly by built-in authenticators. In return, the API server depends on the availability, latency, TLS certificates, and scalability of the webhook service. Proper timeouts, caching, monitoring, and contingency planning for webhook unavailability are required.

A webhook authenticator only verifies identity. Whether that identity is allowed to read or modify resources is still handled by authorization.

### Authenticating Proxy

Some clusters place a reverse proxy or authentication system in front of the API server. The proxy authenticates the user and forwards identity details via designated HTTP headers. The API server must trust these headers only when the connection originates from a proxy authenticated via a client certificate and trusted CA.

Never trust headers such as `X-Remote-User` or `X-Remote-Group` from arbitrary connections. If the API server accepts headers set directly by external clients, callers can spoof user or group identities. Restrict API server access paths, authenticate the proxy, and explicitly configure the list of accepted headers.

## User Identities and ServiceAccounts

Kubernetes distinguishes external user identities from ServiceAccounts used by workloads:

| Attribute | User / Group | ServiceAccount |
| --- | --- | --- |
| Represented Entity | Human or external system | Workload running inside the cluster |
| Identity Source | Client certificate, OIDC, proxy, or webhook | ServiceAccount and issued tokens |
| Management Scope | Typically managed by an identity provider or certificate system | Kubernetes resource inside a namespace |
| Lifecycle | Follows personnel or external system accounts | Follows application, namespace, and deployment workflows |
| Example Username | `dev-thao`, `ci-release` | `system:serviceaccount:shop:catalog-controller` |

Kubernetes does not provide a `User` or `Group` API object for creating users the way Pods or Services are created. The API server receives user identities from authenticators. A ServiceAccount is a Kubernetes resource that can be created and managed via the API.

Upon successful authentication, the API server can provide attributes such as username, UID, groups, and extra fields to authorization and audit steps. Certain system identities have the `system:` prefix, such as `system:anonymous` or `system:serviceaccount:namespace:name`. Do not manually assign names that collide with system identities without understanding the impact.

## Kubeconfig: Configuring Endpoints and Client Credentials

`kubectl` typically reads configuration from kubeconfig. A kubeconfig can contain:

- **clusters:** API server endpoint and CA configuration to verify the server.
- **users:** Authentication credentials, such as client certificates, tokens, or an exec credential plugin.
- **contexts:** Combination of cluster, user, and default namespace.
- **current-context:** Currently selected context.

Abbreviated structural example without real credentials:

~~~yaml
apiVersion: v1
kind: Config
clusters:
  - name: production
    cluster:
      server: https://api.cluster.example.com:6443
      certificate-authority: /etc/kubernetes/ca.crt
users:
  - name: platform-operator
    user:
      exec:
        apiVersion: client.authentication.k8s.io/v1
        command: corp-kubectl-login
        interactiveMode: Never
        args:
          - get-token
contexts:
  - name: production-platform
    context:
      cluster: production
      user: platform-operator
      namespace: platform
current-context: production-platform
~~~

The `exec` field allows `kubectl` to invoke an external program to obtain credentials, such as a token from an identity provider. The plugin must conform to the Kubernetes client authentication protocol and be installed from a trusted source. If the plugin is missing, uses an incompatible API version, or fails login, `kubectl` may fail to obtain a token.

A kubeconfig is sensitive data if it contains tokens or private keys. Restrict file read permissions, never commit production kubeconfigs to public repositories, never send them over insecure chat channels, and revoke credentials if compromise is suspected. When working across multiple clusters, check the active context before high-impact operations to avoid running commands against the wrong environment.

Useful commands:

~~~bash
kubectl config current-context
kubectl config get-contexts
kubectl config view --minify
kubectl auth whoami
~~~

The `whoami` subcommand is available in supported `kubectl` versions; if unavailable, verify identity via the identity provider tool or your organization's authentication mechanism. Do not use options that print raw kubeconfig secrets when sharing output, as that can expose credentials.

## Credential Lifecycle and Identity Protection

Authentication is only secure when credentials are properly issued, stored, renewed, and revoked. A credential management process should cover:

1. **Issuance:** Identities are created from a trusted source and bound to a specific individual or workload.
2. **Distribution:** Credentials are delivered to the client or Pod over a secure channel and only to where needed.
3. **Usage:** Clients send credentials over TLS; applications do not write credentials to logs or responses.
4. **Renewal:** Certificates and tokens are refreshed before expiration via supported mechanisms.
5. **Revocation:** When personnel leave, workloads are decommissioned, or credentials leak, the system must block continued use.
6. **Auditing:** Record identity, timestamp, source, and operations for incident investigation.

Practical measures:

- Prefer OIDC or a centralized identity system for human users where appropriate.
- Use a dedicated ServiceAccount for each workload that needs API access.
- Prefer short-lived tokens with restricted audiences and automatic rotation when supported.
- Protect private keys and CAs; establish certificate renewal schedules.
- Never embed tokens, passwords, or private keys in images, public manifests, or source code.
- Restrict Secret read permissions and use a secret manager if provided by the organization.
- Enable an appropriate audit policy to log administrative operations without recording sensitive contents.
- Maintain a response procedure when tokens, certificates, or kubeconfigs are leaked.

Strong authentication does not imply broad permissions. Once authenticated, grant least-privilege access via RBAC or the cluster's configured authorization mechanism.

## Distinguishing Authentication Errors from Authorization Errors

When a `kubectl` command fails, the HTTP status code and error message help identify which layer to inspect:

| Indicator | Typical Meaning | What to Check |
| --- | --- | --- |
| `401 Unauthorized` | The API server could not authenticate the request | Missing, invalid, or expired credentials; issuer/audience mismatch; untrusted certificate |
| `403 Forbidden` | Identity was established, but lacks permission to perform the action | Role, RoleBinding, ClusterRoleBinding, and namespace scope |
| x509 or TLS handshake error | Client could not establish a trusted TLS channel | Endpoint, CA bundle, hostname, and certificate validity period |
| exec plugin failed | `kubectl` could not obtain credentials from the plugin | Whether plugin is installed, executable permissions, protocol version, and IdP login |
| Token expired or invalid audience | Token is no longer valid for the API server | Re-authenticate/fetch a new token and verify audience configuration |
| Cannot connect to API server | Potential network or endpoint error | DNS, routing, firewall, load balancer, and API server health |

Examples:

~~~bash
# Identify the active context
kubectl config current-context

# List contexts to avoid targeting the wrong cluster
kubectl config get-contexts

# Check identity if supported by kubectl
kubectl auth whoami

# Check permissions once authenticated
kubectl auth can-i get pods -n shop
kubectl auth can-i delete deployments -n production
~~~

`kubectl auth can-i` tests authorization, not authentication directly. If the identity is unauthenticated, the API server may return `401` before evaluating permissions. If the identity is valid but `can-i` returns `no`, review Roles and Bindings.

When encountering `401`, do not rush to modify RoleBindings because the failure occurs before the authorization step. Check credentials, expiration, issuer, audience, client certificates, CA, or the exec plugin. When encountering `403`, first confirm identity and context, then inspect verbs, resources, namespace, and applicable bindings.

## Example Authentication Flow for a CI/CD System

Suppose a pipeline needs to update the `catalog` Deployment in the `shop` namespace. The organization uses OIDC to issue an identity to the pipeline:

1. The pipeline authenticates with the identity provider using workload identity or an organization-supported login mechanism.
2. The identity provider issues a token with appropriate issuer, audience, subject, and expiration.
3. The pipeline sends a request to the API server over HTTPS with the token in the `Authorization` header.
4. The API server verifies the token and maps the subject or claims to a Kubernetes identity.
5. Authorization checks whether that identity has permission to patch Deployments in the `shop` namespace.
6. Admission policies validate image, labels, security context, or deployment rules.
7. If all steps pass, the API server accepts the change and the controller proceeds with the rollout.

The pipeline does not need to use an employee's personal kubeconfig. A dedicated workload identity makes automated actions clear in audit logs and allows independent revocation. Tokens must restrict audience, lifetime, and permissions; never grant `cluster-admin` just so a pipeline can update a single Deployment.

## Principles for Secure API Operations

- Protect the API server with TLS and verify the server certificate on clients.
- Choose the appropriate authentication mechanism: OIDC or certificates for humans, ServiceAccount tokens for workloads, webhook/proxy when specific integration needs apply.
- Separate human identities from workload identities; never share credentials.
- Use short-lived tokens, exact audiences, and rotation mechanisms whenever possible.
- Protect kubeconfigs, private keys, bearer tokens, and Secrets as sensitive data.
- Trust identity headers only from an authenticated proxy; never accept arbitrary client-supplied identities.
- Distinguish `401` from `403` to investigate at the right layer.
- Grant least-privilege permissions after identity is authenticated.
- Monitor audit logs and maintain a credential revocation procedure for incidents.
- Verify the active context before running commands that modify production resources.

API authentication is the first gate determining who is asking the orchestration platform to perform an operation. TLS secures the channel and verifies the endpoint; authenticators translate certificates, tokens, or external identities into `UserInfo`; authorization subsequently decides permissions. By understanding each layer and managing credentials throughout their lifecycle, organizations can control API access, diagnose errors quickly, and protect clusters against unauthorized identity use.
