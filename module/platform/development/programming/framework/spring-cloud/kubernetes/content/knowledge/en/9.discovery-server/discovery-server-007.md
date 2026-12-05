# Server Kubernetes Permissions and Application Connection Permissions

> Chapter: Discovery Server — Module: SPRING_CLOUD_KUBERNETES.

When using Spring Cloud Kubernetes Discovery Server, applications query the server over HTTP to retrieve instance lists. The server uses its own identity to read the Kubernetes API. These two relationships require separate permission design: the server's permission to read Kubernetes resources and the application's permission to connect to and use HTTP discovery.

A configuration can have valid RBAC yet broken NetworkPolicy. An application can also call the server successfully while the server fails to read EndpointSlices. To handle this properly, explicitly specify the caller, receiver, identity, resources, and ports for each hop.

This lesson uses an example with two existing namespaces: `platform-system` runs Discovery Server, while `shop` runs `order-service` and the `inventory` backend. The manifests and commands are practice instructions; they do not assume deployment on a specific cluster.

## 1. Three Access Paths and Three Permission Questions

```mermaid
flowchart LR
    O["order-service / namespace shop"] -->|"HTTP discovery, TCP 8761"| D["Discovery Server / namespace platform-system"]
    D -->|"HTTPS, server ServiceAccount identity"| K["Kubernetes API server"]
    O -->|"Business request after obtaining instances"| I["inventory backend / namespace shop"]
```

| Access path | Question to answer | Relevant mechanism |
| --- | --- | --- |
| Discovery Server → Kubernetes API | Is the server allowed to read the required resources in `shop`? | Kubernetes identity, RBAC, TLS, and network connectivity |
| `order-service` → Discovery Server | Can the application connect and is it permitted to use the discovery endpoint? | DNS, Service, NetworkPolicy, TLS, and HTTP authentication/authorization if deployed |
| `order-service` → `inventory` | Can the application call the host and port received from discovery? | Routing, NetworkPolicy, and business API protection mechanisms |

The [Spring Cloud Kubernetes Discovery Server](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-discoveryserver.html) documentation describes that the server needs permission to read Pods, Services, and Endpoints. With the EndpointSlice path, account for the corresponding resource permissions. The server provides discovery data over HTTP, such as `GET /apps/inventory`.

Permissions granted to the server's ServiceAccount do not automatically transfer to applications. Conversely, an application accepted by a gateway to make HTTP calls does not give the server's ServiceAccount additional Kubernetes permissions.

## 2. Distinguishing Identity, RBAC, Networking, and TLS

The following layers can participate in the same connection without replacing one another:

| Layer | Example in this lesson | What that layer determines |
| --- | --- | --- |
| Identity authentication | Kubernetes API receives the server ServiceAccount token | Who the caller is |
| Authorization | Role allows `list services` in `shop` | What the identity is allowed to do |
| Network connectivity | Allow TCP from application Pod to server port 8761 | Whether traffic can reach the destination |
| TLS | Client verifies the server certificate | Channel security and peer identity per TLS config |
| HTTP API usage permission | Gateway allows specific workloads to call `/apps/**` | Which discovery interface the caller may use |

Kubernetes RBAC uses the concepts of resource, API group, and verb. A `get` permission on resource `services` is not permission to make arbitrary HTTP GET calls to every Service in the cluster.

Similarly, a NetworkPolicy allowing port 8761 does not distinguish `GET /apps` from `GET /actuator/env`. Protecting HTTP paths requires an application-layer component or proxy with the appropriate capability.

In the standard model in this lesson, Discovery Server reads the API using the server's own identity. Do not assume the HTTP caller's token is forwarded so Kubernetes authorizes each discovery request individually.

## 3. Creating a Dedicated Identity for Discovery Server

The server runs in `platform-system`, so the ServiceAccount is created in that namespace:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: sck-discovery-server
  namespace: platform-system
```

The server Pod must use this exact ServiceAccount. The snippet below is the Pod template portion of a Deployment, not a complete Deployment:

```yaml
spec:
  template:
    metadata:
      labels:
        app: discovery-server
    spec:
      serviceAccountName: sck-discovery-server
      automountServiceAccountToken: true
```

Container, image, and remaining fields must be declared in the actual Deployment. Choose an image and HTTP discovery client compatible with the Spring Boot, Spring Cloud, and Spring Cloud Kubernetes versions in use.

According to [Kubernetes Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/), a ServiceAccount is bound to a namespace. A Pod cannot directly reference a ServiceAccount in another namespace. The identity in the example is:

```text
system:serviceaccount:platform-system:sck-discovery-server
```

In the cluster-supported projected token mechanism, the token's lifecycle is managed by Kubernetes. The Kubernetes client must work properly with mounted credentials and token rotation. There is no need to copy a token into a static configuration variable to perform discovery.

Mounting the token only provides credentials to the Pod; it does not grant permission to read Services or EndpointSlices. Permissions live in the Role and binding.

## 4. Granting Read Permissions in the Data Namespace

The server is in `platform-system` but needs to read resources in `shop`. Therefore, the Role is placed in `shop`, and the RoleBinding in `shop` references the server's ServiceAccount in `platform-system`.

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: sck-discovery-read
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["services", "pods", "endpoints"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: sck-discovery-read
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: sck-discovery-server
    namespace: platform-system
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: sck-discovery-read
```

The example includes both Endpoints and EndpointSlice to show both resource paths. This is not a claim that every version or configuration needs both. Once you determine the implementation and active features, keep only the permissions needed for the actual path; also check whether Pods are read.

According to [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/), a RoleBinding grants permissions within the binding's namespace. The subject's namespace identifies the exact ServiceAccount receiving permissions; it does not alter the Role's resource scope.

Key points to read accurately in the example:

- `namespace: shop` on the Role and RoleBinding is where data may be read.
- `namespace: platform-system` in `subjects` is where the server ServiceAccount exists.
- `apiGroups: [""]` denotes the core API group; EndpointSlice belongs to `discovery.k8s.io`.
- `get`, `list`, and `watch` are distinct permissions; having `get` is not enough for a client synchronizing via list/watch.

This Role does not grant permission to write resources, read Secrets, or edit Deployments. Do not add wildcards just to avoid investigating a 403 error.

### Reading Additional Namespaces

If the `billing` namespace also needs to be read, grant corresponding permissions in that namespace to the same ServiceAccount, or design a separate server aligned to trust boundaries. Update both discovery scope and required permissions together.

A ClusterRole can be used as a reusable permission set and bound per namespace. A ClusterRoleBinding has broader scope over namespaced resources; do not use it merely because the server runs in a different namespace from backends.

### Discovery Filtering Does Not Replace Permission Boundaries

Configuring discovery to look up only certain Services or namespaces limits which data is used. However, actual Kubernetes permissions are still determined by the union of all bindings applying to the server identity.

If the server has cluster-wide read permissions yet is configured to expose only `shop`, its credentials remain broader than this lesson's requirement. Examine both layers: behavioral scope and permission scope.

## 5. Configuring the Server to Match RBAC Scope

The example uses EndpointSlice and discovers only the `shop` namespace. The following environment variables are placed in the existing Discovery Server container:

```yaml
env:
  - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_ALLNAMESPACES
    value: "false"
  - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_NAMESPACES_0
    value: shop
  - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_USEENDPOINTSLICES
    value: "true"
```

Namespace configuration for HTTP discovery is set on the server according to [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html). Without explicitly selecting target namespaces, the server may discover a scope different from what operators expect.

Three conditions must align:

```text
Pod identity:
    platform-system/sck-discovery-server

Discovery scope:
    shop

Read permissions:
    Role + RoleBinding in shop granted to the identity above
```

Granting the right Role while the Pod still runs under the `default` ServiceAccount fails the requirement. Similarly, configuring cluster-wide discovery while having permissions only in `shop` can cause synchronization to fail in unauthorized scopes.

Reading the API also requires HTTPS connectivity, trusted certificates, and the right Kubernetes endpoint. A network connectivity error cannot be fixed by adding RBAC permissions.

## 6. What Does the HTTP Discovery Application Need?

`order-service` uses the HTTP discovery starter in a project already managing compatible BOM versions:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-discoveryclient</artifactId>
</dependency>
```

Example configuration:

```yaml
spring:
  application:
    name: order-service
  cloud:
    kubernetes:
      discovery:
        enabled: true
        discovery-server-url: http://discovery-server.platform-system.svc.cluster.local:8761
```

The example uses internal HTTP to illustrate the network path. The cluster domain is assumed to be `cluster.local`; the actual URL must match the deployed Service, port, and HTTP protection setup.

Server-side Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: discovery-server
  namespace: platform-system
spec:
  type: ClusterIP
  selector:
    app: discovery-server
  ports:
    - name: http
      port: 8761
      targetPort: 8761
```

The manifest assumes the server Pod has the matching label and the container listens on port 8761. A successfully created Service does not prove there are ready endpoints behind it.

### Separating Application Identity from Discovery Read Permissions

Create a dedicated ServiceAccount for the application:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-service
  namespace: shop
automountServiceAccountToken: false
```

The application's Pod template section can declare:

```yaml
spec:
  template:
    metadata:
      labels:
        app: order-service
    spec:
      serviceAccountName: order-service
      automountServiceAccountToken: false
```

No discovery-read RoleBinding is needed for this ServiceAccount solely to make HTTP calls to Discovery Server.

However, `automountServiceAccountToken: false` must be evaluated across the entire Pod. If the application or a sidecar still needs the Kubernetes API, workload identity, or a projected token for another authentication mechanism, design that requirement separately.

Using HTTP discovery does not automatically move ConfigMap or Secret reads to Discovery Server. Configuration Watcher also has its own identity and permissions if deployed. Do not remove credentials solely because the discovery starter was swapped.

## 7. Network Connection Permissions from Application to Server

Assume the cluster's network plugin enforces NetworkPolicy. The following policy is placed in `platform-system`, selects server Pods, and allows TCP 8761 ingress from Pods with `app: order-service` in the `shop` namespace:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: discovery-from-order-service
  namespace: platform-system
spec:
  podSelector:
    matchLabels:
      app: discovery-server
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: shop
          podSelector:
            matchLabels:
              app: order-service
      ports:
        - protocol: TCP
          port: 8761
```

`namespaceSelector` and `podSelector` are inside the **same item** of `from`, so both apply together to the selected source. Splitting them into two separate items changes the meaning to two independent allowed source sets.

According to [Kubernetes Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/), allow policies are additive. The example above does not revoke a path already allowed by another policy.

The illustrative policy only covers ingress to the server. For a connection to work in an environment isolating both ends, the application's egress and the server's ingress must both allow the corresponding path.

This is network control by selected workload, not HTTP-layer user authentication. You must also control who is allowed to create Pods or modify labels in the source namespace.

### Egress Paths to Evaluate Separately

| Source | Destination | Requirement in the example |
| --- | --- | --- |
| `order-service` Pod | Cluster DNS | Resolve Service names; consider both UDP/TCP per actual DNS system |
| `order-service` Pod | Discovery Server | Call HTTP discovery on the exposed port |
| Discovery Server Pod | DNS if needed | Resolve dependent endpoints |
| Discovery Server Pod | Kubernetes API | Connect over HTTPS and maintain required read/watch activity |
| `order-service` Pod | `inventory` backend | Send business requests to received addresses and ports |

No single API server CIDR or port fits every cluster. The Kubernetes Service address and backing control-plane endpoints can differ; check how the network plugin handles Services and NAT before writing egress policies.

If using NodeLocal DNS or a provider-specific network topology, DNS rules must also match that topology. Do not copy a DNS selector and assume it fits every environment.

## 8. HTTP Authentication and Authorization for Applications

An internal URL does not by itself prove callers are permitted to view all discovery information. Depending on trust boundaries, protection can be placed at a gateway, reverse proxy, service mesh, or a security layer implemented by the system.

A concrete design must answer:

1. Which identity does the caller use: workload certificate, application credential, or a token dedicated to this API?
2. Which component verifies credentials and checks permissions?
3. Which discovery paths are permitted to be used?
4. How does the HTTP discovery client attach credentials to requests in a way supported by the running version?
5. How are credentials issued, rotated, and revoked?

These are integration decisions. Do not assume simply adding the starter enables an authentication mechanism or sends tokens as required by a proxy.

### Do Not Confuse Kubernetes Tokens with HTTP Credentials

A token attached to a ServiceAccount has an explicit purpose and intended audience to consider. Do not take the server's token and distribute it to every application to "have permission to call discovery."

If a design deliberately uses ServiceAccount tokens for HTTP authentication, the receiver must properly validate the token, issuer, audience, expiration, and permission mapping. That is a separately implemented architecture, not an automatic consequence of the RoleBinding in section 4.

Granting an application `get services` permission also will not fix an HTTP 401 caused by a gateway missing credentials. Those two errors belong to two different authorization systems.

### TLS and Client Certificates

With HTTPS, the client must trust the right CA and verify the right server name. With mTLS, there is also verification of the caller's certificate and rules authorizing the corresponding workload.

One-way TLS does not authenticate the caller. mTLS authenticating identity must also be paired with a policy authorizing that identity to use the API.

Do not disable certificate verification to fix a SAN mismatch or a truststore missing a CA. Fix the endpoint configuration and trust chain instead.

## 9. Data Boundaries When the Server Serves Multiple Applications

Suppose Discovery Server is granted permission to read `shop` and `billing`. Application A should only know about `shop`, while application B should only know about `billing`.

The RoleBinding granted to the server does not distinguish A from B. If the server provides a combined catalog without per-caller filtering, the fact that A lacks Kubernetes permissions in `billing` still does not prevent A from reading `billing` info through the server.

Options to evaluate:

| Option | Design considerations |
| --- | --- |
| Separate server per namespace group | Each server has its own discovery scope, ServiceAccount, and access path |
| One server with per-caller data access control | That mechanism must genuinely understand the payload and enforce permissions on every API path |
| Applications use direct Kubernetes clients | Each application has narrow permissions and manages API connections itself |
| Use DNS/Service only when sufficient | Reduces application-side need for instance enumeration and metadata |

Blocking only one path such as `/apps/billing-service` may not suffice if callers can still read the combined catalog at `/apps`. Check every path that can expose the same data.

Labels and annotations can contain team names, build info, or internal descriptions. Include only needed fields in discovery data; never put passwords or tokens into metadata distributed to clients.

## 10. Verifying from Identity to Live Connectivity

The steps below are for operators in an environment with appropriate permissions. Do not print or copy tokens for diagnostics.

### 10.1. Confirm the Pod Uses the Right ServiceAccount

```bash
kubectl get pods --namespace platform-system   --selector app=discovery-server   -o custom-columns=NAME:.metadata.name,SERVICEACCOUNT:.spec.serviceAccountName

kubectl get rolebinding sck-discovery-read   --namespace shop -o yaml
```

At this step, compare the subject's name and namespace against the Pod's actual ServiceAccount. Do not check merely that "a RoleBinding exists."

### 10.2. Check the Server's Kubernetes Permissions

The operator running this needs permission to impersonate the tested identity:

```bash
kubectl auth can-i list services   --namespace shop   --as system:serviceaccount:platform-system:sck-discovery-server

kubectl auth can-i watch endpointslices.discovery.k8s.io   --namespace shop   --as system:serviceaccount:platform-system:sck-discovery-server

kubectl auth can-i get secrets   --namespace shop   --as system:serviceaccount:platform-system:sck-discovery-server
```

Per this lesson's intended permission model, the first two checks are allowed and the Secret read check is denied. If the third returns `yes`, look for additional permissions from other bindings; RBAC is additive.

`can-i` does not check whether the Pod has a properly mounted token, trusts the CA, or has connectivity to the API server. Nor does it check whether discovery data returned from a cache is fresh.

### 10.3. Verify the Application Lacks Unexpected API Read Permissions

```bash
kubectl auth can-i list services   --namespace shop   --as system:serviceaccount:shop:order-service
```

In the HTTP-only model without extra bindings for the application, the expected answer is `no`. Afterward, still verify HTTP discovery works. Both outcomes existing together matches the separated-permission design.

### 10.4. Check the Server's Service and Endpoints

```bash
kubectl get service discovery-server --namespace platform-system

kubectl get endpointslices --namespace platform-system   --selector kubernetes.io/service-name=discovery-server

kubectl logs deployment/discovery-server --namespace platform-system
```

The log command assumes the Deployment is named `discovery-server`. Adjust for the actual deployment and inspect necessary replicas.

Cross-check selector, port, targetPort, endpoint addresses, and ready conditions. If the Service has no ready endpoints, granting more permissions to the HTTP client will not fix this connection path.

### 10.5. Test HTTP from the Right Location

From an authorized diagnostic environment with HTTP tools and sharing the application's network path:

```bash
curl --connect-timeout 3 --max-time 10 --fail-with-body   http://discovery-server.platform-system.svc.cluster.local:8761/apps/inventory
```

The illustrative command assumes the internal HTTP path requires no extra credentials. If a gateway or mTLS is in place, use the exact URL and credential provisioning of that design.

Do not use a request from a laptop or port-forward as the sole proof of application Pod connectivity. Those paths can differ in NetworkPolicy, DNS, and authentication mechanisms.

A diagnostic Pod lacking matching labels or identity may also be blocked by design. Clarify test conditions before interpreting results.

## 11. Diagnosing Errors by Originating Side

| Symptom | Side to check first | Remediation |
| --- | --- | --- |
| Server logs report Kubernetes 403 on list/watch | Server identity and RBAC for the named resource/namespace | Cross-check ServiceAccount, API group, verb, and binding |
| Server logs report Kubernetes 401 | Server credentials | Check token provisioning and credential lifecycle |
| Client receives HTTP 401 from gateway | Application–gateway/server relationship | Check HTTP credentials and authentication mechanism |
| Client receives HTTP 403 from gateway | Caller's HTTP permission policy | Cross-check workload, scope, or permitted API paths |
| Connection timeout | DNS, routing, policies, and endpoints on failing path | Identify which hop stops the request |
| Connection refused | Target address/port and listener | Check targetPort, whether server is listening, and endpoint status |
| TLS handshake fails | Client and corresponding TLS endpoint | Check CA, SAN, certificate, and mTLS requirements |
| HTTP 200 but instance list is empty | Discovery scope and data | Check Service name, namespace, readiness, and filters |
| Discovery has data but backend call fails | Application–backend path | Check host, port, network, and business API permissions |

Read both the response and logs of the relevant component. Status 403 can originate from the Kubernetes API, a proxy, or the application; looking only at the number is not enough to conclude a Role must be edited.

A NetworkPolicy failure typically manifests at the connection layer, not as an RBAC missing-permission message. Conversely, receiving a Kubernetes 403 response for a specific request indicates the request reached an appropriate HTTP handler.

### Cached Data When Permissions Change

Revoking read permissions does not guarantee every existing copy of data disappears immediately from all cache layers. If a caller's view must be revoked immediately, enforce it at the caller control point per design.

When testing RBAC changes, distinguish a fresh read from previously synchronized data. Record timestamps, identities, and exact requests; do not treat a cached response as sole proof that permissions still exist.

## 12. Practice Scenarios to Verify Permission Boundaries

Run these in a test environment, changing one condition at a time and saving configurations to restore afterward. Do not grant admin permissions to the application to finish the exercise.

### Scenario A: Application Cannot Read API Yet Still Performs Discovery

1. Server uses ServiceAccount `sck-discovery-server` with permissions in `shop`.
2. Application uses ServiceAccount `order-service`, with no permission to list Services.
3. Allow application–server and server–API network paths.
4. Confirm `can-i list services` for the application returns `no`.
5. Confirm the application still retrieves `inventory` instances over HTTP.

The expected outcome shows discovery permissions sit on the server, rather than being duplicated onto the application.

### Scenario B: Server RBAC Is Right, Yet Application Cannot Reach Server

Keep server permissions unchanged, and alter ingress conditions in the test environment so the application source is disallowed. Observe the connection error while confirming the server still synchronizes Kubernetes data.

Restore the network path and retest. Do not edit RoleBindings to resolve this failure.

### Scenario C: Application Can Connect, Yet Server Lacks Permissions

Allow HTTP requests to the server, but test a server identity missing a needed verb or resource. Observe Kubernetes read logs and the actual behavior of the HTTP client.

Do not assume beforehand that the server always returns an empty list or a fixed HTTP code: behavior may depend on startup stage, existing data, and implementation. The goal is to pinpoint the error on the server–API path.

### Scenario D: HTTP Discovery Works, Yet Backend Is Blocked

Keep both discovery paths intact, and alter only connectivity conditions to the backend in the test environment. The application still sees host/port, yet business calls fail.

This result proves a valid instance list is not enough to consume a service. Even when using Spring Cloud LoadBalancer, selecting an instance does not guarantee the network path or business permissions are right.

### Document the Deployment's Permission Contract

After practicing, describe permissions per component:

| Component | Identity | Required permissions or connection paths | What to prove |
| --- | --- | --- | --- |
| Discovery Server | `platform-system/sck-discovery-server` | Read required discovery resources in `shop`; API connectivity | Synchronizes data using the intended identity |
| HTTP discovery client | `shop/order-service` and HTTP credentials if any | Reach Discovery Server, authorized to use discovery API | Retrieves data without needing API read permissions for this purpose |
| Business caller | Application identity per backend mechanism | Reach `inventory` host/port, authorized to use business API | Business requests succeed |
| Configuration component if used | Separate identity and mechanism | ConfigMap, Secret, or watcher permissions per actual need | Not confused with discovery permissions |

This contract helps decide accurately which permissions belong to the server, which belong to the application, and which path must be inspected during deployment or failures.
