# API Server Address and Access Credentials

## 1. Where Does the API Server Fit in the Architecture?

The Kubernetes API server is the central HTTP(S) gateway for clients to read and modify Kubernetes resources. The Kubernetes client in a Spring Cloud Kubernetes application does not call the kubelet or the control plane database directly. It sends requests to the API server, along with authentication credentials and specific resource requests.

Simple flow:

~~~text
Spring Application
    |
    | HTTPS + credential + API path
    v
Kubernetes API server
    |
    +-- verify TLS and identity
    +-- check authentication
    +-- check authorization/RBAC
    '-- read or modify resource
~~~

For a request to succeed, at least four conditions must hold:

1. The client knows the API server address and port.
2. The client establishes a network connection and TLS.
3. The client presents valid credentials.
4. The identity has permissions on the requested resource, verb, and namespace.

A Kubernetes client bean created in the `ApplicationContext` only proves that Spring was able to initialize the client. It does not prove that the API server is reachable or that the ServiceAccount has permissions for discovery, ConfigMap, Secret, or watch operations.

This lesson belongs to the **Kubernetes API Connectivity** section of the **Spring Cloud Kubernetes** module. The goal is to understand the sources of the API server address and access credentials in local environments, CI, and Pods, so you can configure DiscoveryClient, ConfigMap, Secret, or Configuration Watcher with the right scope.

## 2. API Server Address Inside the Cluster

Inside a cluster, the API server is typically exposed through an internal Service commonly named `kubernetes` in the system namespace. A client running inside a Pod can use the corresponding internal DNS, usually in the form:

~~~text
https://kubernetes.default.svc
~~~

Many environments use HTTPS port 443. However, the client should not hard-code the hostname and port based only on a specific cluster. In-cluster configuration libraries can obtain the endpoint from environment variables injected into the Pod by Kubernetes or from deployment configuration.

Some environment variables commonly present in a Pod:

~~~text
KUBERNETES_SERVICE_HOST
KUBERNETES_SERVICE_PORT
~~~

These variables describe the internal API Service address as provided by the platform. A Spring application should let the Kubernetes client or integration read the in-cluster configuration rather than writing custom URL-assembly logic if the library already supports it.

Checking the endpoint is not the same as checking permissions. DNS can resolve and TCP can connect while the API returns 401 or 403. Conversely, a request with valid credentials will still fail if a NetworkPolicy, proxy, or route blocks traffic to the API server.

## 3. API Server Address Outside the Cluster

When running locally or in CI outside the cluster, the client usually reads the server URL from kubeconfig:

~~~yaml
clusters:
  - name: dev-cluster
    cluster:
      server: https://api.dev.example:6443
      certificate-authority-data: <base64-ca>
~~~

Kubeconfig combines three parts:

~~~text
cluster
  -> API server URL + CA

user
  -> token, certificate, or exec credential

context
  -> cluster + user + namespace
~~~

The current context determines which cluster and user a tool or client uses if no override is provided. This is a major source of risk on machines with multiple clusters: the application may call the wrong environment or use broader credentials than intended.

In CI, only use a temporary kubeconfig with least-privilege permissions. Do not bake administrative kubeconfigs into images or commit them to the repository. If the client supports specifying the kubeconfig path or context via an environment variable, document the precedence between that variable, Spring properties, and command-line arguments.

A local kubeconfig does not represent the in-cluster configuration. Successfully calling the API locally with an admin user does not prove that a production Pod can call the API using its ServiceAccount.

## 4. TLS and CA

The API server is typically accessed over HTTPS. The client needs to verify the server certificate using an appropriate CA. The CA answers the question: "Can I trust that this endpoint is the API server I intend to connect to?"

Inside a Pod, the cluster CA is usually provided via the ServiceAccount volume or an equivalent deployment mechanism. Outside the cluster, the CA may reside in kubeconfig as embedded data or a file path.

Common issues:

- The server URL uses a hostname that does not match the certificate.
- The CA is not read or points to the wrong file.
- The client uses a truststore that does not contain the cluster CA.
- A proxy replaces the certificate, but the client does not trust the proxy's CA.
- The local environment uses a different endpoint from the one in kubeconfig.

Do not disable TLS verification to bypass errors:

~~~text
verifySsl=false
trustAll=true
skipTlsVerify=true
~~~

Property names may vary, but all of them weaken server verification protection. If needed for investigation, use them only in an isolated environment for a short period and fix the underlying CA or hostname cause before deployment. Never deploy a trust-all configuration to production.

Distinguish between CA and token:

~~~text
CA
  -> verifies the identity of the server

Client token/certificate
  -> verifies the identity of the caller

RBAC
  -> decides what that identity is allowed to do
~~~

Having the right CA with an invalid token still fails authentication. Having a valid token with the wrong CA still fails to establish a TLS connection.

## 5. Access Credentials Inside a Pod

### 5.1. ServiceAccount

A Pod can use a dedicated ServiceAccount:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-runtime
  namespace: shop
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  namespace: shop
spec:
  template:
    spec:
      serviceAccountName: order-runtime
      containers:
        - name: app
          image: example/order-service:1.0
~~~

A ServiceAccount creates an identity for the Pod; it does not grant permissions on its own. A Role and RoleBinding determine which resources that identity can read or modify.

A client inside a Pod can usually read:

- The ServiceAccount token at the mounted volume location.
- The cluster CA at the corresponding mounted volume location.
- The Pod's namespace via a mounted file or property.
- The API server address via in-cluster detection.

File locations and reading mechanisms may depend on the Kubernetes version, security settings, and Java client. The application should use the mechanism supported by the client rather than assuming every file always exists.

### 5.2. A Token Is Not Permission

A token only helps the API server identify the caller. If the RoleBinding lacks permissions:

~~~text
valid token
    + right identity
    - missing RBAC rule
    = 403 Forbidden
~~~

An application using DiscoveryClient may need to read Services and EndpointSlices. An application reading ConfigMaps or Secrets needs rules on the corresponding resources. Configuration Watcher needs to watch the right API group and namespace.

Do not grant `cluster-admin` just to test a token. Identify the failing request and grant the least privilege possible.

### 5.3. Disabling the Token When the API Is Not Needed

If a Pod only calls Services via DNS, does not read the Kubernetes API itself, and has no sidecar requiring a token, consider disabling automatic ServiceAccount token mounting:

~~~yaml
spec:
  automountServiceAccountToken: false
~~~

Apply this only after checking all containers and sidecars in the Pod. An application might not call the API directly, while an accompanying library or agent still requires the token.

## 6. RBAC Tied to Specific Requests

A Role in a namespace can grant API read permissions:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: order-api-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["services"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
~~~

Binding to the ServiceAccount:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: order-api-reader
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: order-runtime
    namespace: shop
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: order-api-reader
~~~

Checklist table:

| Component | Must Match |
|---|---|
| API group | Group of the resource the client calls |
| Resource | Service, EndpointSlice, ConfigMap, Secret, or actual resource |
| Verb | get, list, watch according to integration behavior |
| Namespace | Namespace the client is reading |
| Subject | ServiceAccount assigned to the Pod |
| roleRef | Role/ClusterRole with matching rules |

`EndpointSlice` belongs to the `discovery.k8s.io` API group, whereas `Service`, `ConfigMap`, and `Secret` belong to the empty core API group. Getting the API group wrong is a common reason why a client with a valid token still receives 403.

## 7. API Server Address and Namespace Are Not the Same Thing

The API server is the control plane endpoint. A namespace is the logical scope of namespaced resources. For example:

~~~text
API server: https://kubernetes.default.svc
Target namespace: shop
Resource: EndpointSlice/inventory-service-abcde
~~~

Changing the namespace does not change the API server. Changing the API server does not automatically grant permissions for a new namespace.

An application can call the same API server while:

- Reading Services in the `shop` namespace.
- Reading ConfigMaps in the `config` namespace.
- Being forbidden from reading Secrets in the `security` namespace.

Each scope needs to be designed and bound accordingly. If discovery spans multiple namespaces, evaluate whether a ClusterRole is truly necessary or whether multiple namespace-scoped RoleBindings can be used. Granting a cluster-wide ClusterRoleBinding increases the blast radius if the application is compromised.

## 8. Configuration in Spring Cloud Kubernetes

Specific properties depend on the release train, but they can be categorized as follows:

~~~yaml
spring:
  cloud:
    kubernetes:
      client:
        # endpoint, namespace, TLS, or credentials depending on the release train
      discovery:
        enabled: true
      config:
        enabled: true
~~~

Do not copy this property example verbatim into every project without checking your dependency metadata. Group names may differ across client lines or integration styles.

When configuring, determine:

- Is the API URL obtained from in-cluster, kubeconfig, or a property?
- Does the client auto-detect the ServiceAccount token?
- Is the CA read from a volume, kubeconfig, or truststore?
- Is the namespace taken from the context, Pod file, or a property?
- Which property overrides which?
- Do discovery and config share the same client bean?
- Which enabled features are actually needed?

An application might use Service/DNS for business calls, mounted ConfigMaps for startup configuration, and Actuator probes for health checks. In that design, the Pod may not need to call the Kubernetes API at all. Do not add RBAC permissions solely because a dependency has discovery capabilities.

If ConfigMap/Secret integration is enabled, clarify whether data is read via the API or mounted files. If DiscoveryClient is enabled, identify the resources and verbs. If Configuration Watcher is used, determine whether the watcher or the application makes the API calls.

## 9. Proxies and Network Paths to the API Server

The API server may sit behind a proxy, load balancer, or private network. The client needs to account for:

- Does the proxy apply to the API server hostname?
- Does `NO_PROXY` include the internal hostname and appropriate service CIDR?
- Does a NetworkPolicy allow the Pod to reach the API server?
- Does DNS for the API Service resolve in the Pod's namespace?
- Is port 443 or the kubeconfig port open?
- Does the proxy replace the TLS certificate?

Timeouts help distinguish network issues from API errors:

| Symptom | Where to Check |
|---|---|
| DNS failure | Resolver, API Service, search domain |
| Connection refused | Port, route, endpoint |
| Timeout | NetworkPolicy, proxy, firewall, high API server load |
| TLS handshake failure | CA, hostname, proxy certificate |
| 401 | Token or credentials |
| 403 | RBAC |
| 404 | API path, resource version, URL, or namespace |

Do not test connectivity by calling a forbidden endpoint and treating 403 as a network error. Use a safe request with a known expected result in the test environment.

## 10. Safely Inspecting Access Credentials

An investigation workflow inside a Pod:

1. Identify `serviceAccountName` on the workload.
2. Check whether the Pod receives in-cluster information.
3. Confirm the endpoint the client selects, logging only non-sensitive hostname/port details.
4. Verify the CA is loaded without printing certificate or private key contents.
5. Confirm token presence using a boolean or safe metadata, without printing the token.
6. Verify the effective namespace.
7. Try a read-only request matching the Role.
8. Cross-check 401, 403, TLS, and timeout errors.
9. Check cache/watch behavior if discovery or config has started.
10. Record the configuration source and active profile without logging secret values.

You can use administrative tooling with the ServiceAccount identity to check permissions:

~~~text
kubectl auth can-i get services \
  --as=system:serviceaccount:shop:order-runtime \
  -n shop

kubectl auth can-i list endpointslices \
  --api-group=discovery.k8s.io \
  --as=system:serviceaccount:shop:order-runtime \
  -n shop
~~~

These commands are examples for external investigation outside the application. Results should be cross-checked against actual integration requests. A successful `can-i` check on `Service` does not prove that `EndpointSlice` or `ConfigMap` is also permitted.

## 11. Kubeconfig, In-Cluster, and Precedence

A client may support multiple sources simultaneously. In that case, you must know the actual precedence order. Common possibilities include:

~~~text
command-line / specific property
    -> environment variable
    -> application configuration
    -> kubeconfig/context
    -> in-cluster detection
~~~

This is only a diagram to verify, not a universal order for every library. Kubeconfig might be chosen first if an explicit path is set. A Spring property might override a default client value. A cluster profile might override the base profile.

Risks of not knowing precedence:

- Local runs use the wrong context while assuming in-cluster mode.
- Production endpoints get overridden by dev properties.
- The namespace in kubeconfig differs from the Pod's namespace.
- Old credentials win over new credentials.
- Tests run using an admin kubeconfig and mask RoleBinding bugs.

Design each environment with a clear primary source and eliminate competing sources. Log the profile name, mode source, or redacted endpoint; avoid printing the entire environment.

## 12. Token and CA Rotation

A cluster may rotate tokens or certificates as part of its security lifecycle. The client must be evaluated for how it reloads them:

~~~text
Credential file changes
    |
    +-- client reloads on each request/reconnect -> can converge
    '-- client reads only at startup -> must know limits and restart/refresh approach
~~~

Do not assume all Java clients handle token rotation identically. Check the library version and test in a non-sensitive environment. If a client holds a long-lived watch, reconnection may be when new credentials are read; if it does not reconnect, the old token may continue being used until a request fails.

When credentials expire:

- Do not log the token to diagnose the failure.
- Check issuance timing and rotation mechanisms.
- Check whether the client reloads files or requires a restart.
- Separate authentication errors from RBAC errors.
- Ensure retries use backoff to avoid many Pods reconnecting simultaneously in a thundering herd.

## 13. Common Misconceptions

### "The API server is the address of the business application"

The API server serves Kubernetes resources. The `inventory-service` Service is a separate business endpoint. Do not send order requests to the API server.

### "Having `kubernetes.default.svc` DNS means any API can be called"

DNS only resolves the address. TLS, tokens, and RBAC still determine whether a request succeeds.

### "A ServiceAccount automatically has permission to read resources"

A ServiceAccount is an identity. A RoleBinding grants permissions; missing the binding or the right rule results in 403.

### "A local kubeconfig can be used as-is inside a Pod"

A kubeconfig may contain overly broad credentials, the wrong context, and an unsuitable CA. Pods should use in-cluster configuration with a scoped ServiceAccount.

### "Disabling TLS verification is the fix for CA errors"

Disabling verification weakens security and hides the root cause. Fix the CA, hostname, or proxy certificate instead.

### "An API server timeout is an RBAC error"

RBAC is only evaluated after the request reaches the API server and passes enough authentication to be processed. For timeouts, investigate endpoints, networking, proxies, and load first.

### "Only `get` permission is needed"

Discovery or watchers may use `list`/`watch`. Grant the exact verbs the integration actually invokes rather than guessing from the feature name.

## 14. Pre-Deployment Checklist Before Running a Client in a Pod

- From which source is the API server endpoint determined in the cluster environment?
- Which kubeconfig and context are used locally and in CI?
- Does the Pod use a dedicated ServiceAccount or `default`?
- Where is the CA provided and read by the client?
- Is the token provisioned securely and capable of rotation?
- What is the effective namespace?
- Do the Role/RoleBinding match the exact resource, API group, and verbs?
- Do NetworkPolicy, proxy, and `NO_PROXY` permit the path to the API server?
- Are 401, 403, TLS, and timeout errors clearly distinguished in logs and metrics?
- Does the client have sensible retries, timeouts, and watch reconnects?
- Do discovery, ConfigMap, Secret, and watchers actually require API calls?
- Do Actuator endpoints and logs avoid exposing sensitive endpoints, tokens, Secrets, and kubeconfigs?
- Are local tests running with broader permissions than production?
- How do readiness and liveness probes behave when the API server is temporarily unavailable?

The API server address is only the starting point of the connection. A reliable Spring Cloud Kubernetes application requires properly combining the endpoint, TLS, credentials, namespace, RBAC, and recovery policies. When each layer is verified with its own evidence, choosing between DiscoveryClient, ConfigMap, Secret, or Configuration Watcher becomes much clearer and avoids introducing unnecessary permissions or access credentials into the workload.
