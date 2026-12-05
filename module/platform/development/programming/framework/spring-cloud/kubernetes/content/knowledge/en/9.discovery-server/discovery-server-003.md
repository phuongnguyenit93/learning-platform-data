# Deploying the Server and Defining Resource Read Scope

In the **Discovery Server** chapter of the **SPRING_CLOUD_KUBERNETES** module, deploying the server is not just creating a runnable Deployment. You must also define which identity the server uses, which resource types it is allowed to read, in which namespaces, and who is permitted to receive discovery data over HTTP.

The module aims to integrate Spring applications with Kubernetes through DiscoveryClient, ConfigMap, Secret, Spring Cloud LoadBalancer, and Configuration Watcher. For this lesson, we only enable the parts needed for discovery. The fact that another application needs to read configuration or watch a ConfigMap is not a reason to grant corresponding permissions to Discovery Server.

After this lesson, you can:

- Sketch the flow from HTTP DiscoveryClient to the Kubernetes API.
- Deploy the server with a dedicated ServiceAccount and restricted read permissions.
- Distinguish the namespace hosting the server from the namespaces hosting the services to be discovered.
- Align discovery configuration, RBAC, and the Endpoints/EndpointSlice choice.
- Test both permitted scopes and scopes that must be denied.
- Distinguish a healthy Pod, correct read permissions, and a discovery catalog with accurate data.

## 1. Defining the Server's Responsibilities Properly

Spring Cloud Kubernetes Discovery Server provides an HTTP API for applications to retrieve service discovery information. HTTP DiscoveryClient uses this data to implement the DiscoveryClient interface on the application side. The server obtains information from Kubernetes; business applications do not need to register instances themselves into a separate server store. Documented endpoints include GET /apps and GET /apps/{name}. [Spring's Discovery Server documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-discoveryserver.html).

~~~mermaid
flowchart LR
    C["Application using HTTP DiscoveryClient"] -->|"HTTP discovery"| S["Discovery Server Service"]
    S --> D["Discovery Server Pod"]
    D -->|"ServiceAccount and RBAC"| K["Kubernetes API"]
    K --> R["Services, Pods, EndpointSlices in permitted namespaces"]
    C -->|"Business traffic to selected target"| B["Business service"]
~~~

These are two distinct flows:

1. **Discovery flow:** the client queries the server to get a list of services or instances.
2. **Business flow:** the client or load balancer uses that information to call the target.

Deploying Discovery Server does not automatically open a network path from the client to instance addresses. An out-of-cluster application may be able to call the server's HTTP API yet still fail to connect to the Pod IPs returned by the API. Routing, TLS, and network policies for the business flow must be verified separately.

Before adding a server, identify the application's needs. If Kubernetes DNS and Services already satisfy how services are called, an HTTP discovery layer may be unnecessary. If the DiscoveryClient interface over HTTP is needed to centralize Kubernetes API access, the server becomes a read-privileged component that must be operated clearly.

## 2. Three Scopes Not to Conflate

Suppose the server runs in the platform-discovery namespace but needs to discover services of team-orders.

| Scope | Question | Lesson example |
| --- | --- | --- |
| Where the server runs | Where do the Pod and ServiceAccount exist? | platform-discovery |
| Kubernetes API read scope | What is the server identity allowed to read, and where? | Pods, Services, EndpointSlices in team-orders |
| Scope of data returned over HTTP | Which callers are allowed to receive which catalog? | Permitted internal clients calling the server |

The Deployment's namespace does not automatically restrict every query the program can make. Conversely, setting a namespace list in configuration does not automatically grant read permissions.

Intended discovery data can be thought of as objects belonging to selected namespaces, permitted by RBAC for reading, and meeting discovery conditions. This model only describes the intent when reading and synchronization work normally. When permissions are missing, the server may throw errors or fail to start; do not assume it always skips forbidden parts and returns a clean subset.

Examples to distinguish:

- Configured to read only team-orders, while the account has cluster-wide permissions: immediate results might look right, yet permissions remain overly broad.
- Configured to read team-orders and team-payments, while RBAC only allows team-orders: configuration and permissions conflict.
- RBAC only allows team-orders, while the HTTP API is open to all workloads: right Kubernetes permissions do not solve who receives the discovery data.

Kubernetes RBAC checks the identity making the request to the API server. In this architecture, that is Discovery Server's ServiceAccount. Do not assume each HTTP client's Kubernetes permissions will be reused to filter responses for that client.

## 3. Establish a Read Contract Before Writing Manifests

The hands-on exercise uses the following contract:

| Component | Expected value |
| --- | --- |
| Server namespace | platform-discovery |
| ServiceAccount | discovery-reader |
| Initial discovered namespace | team-orders |
| Out-of-scope namespace for testing | team-payments |
| Instance address source | EndpointSlice |
| Resource types read | services, pods, endpointslices |
| Verbs | get, list, watch |
| Secrets and ConfigMaps | Not granted for this discovery task |
| Workload modification permissions | Not granted |
| How HTTP API is exposed on the network | ClusterIP Service |

This is a choice for a hands-on exercise, not a permission list applicable to every image or extended feature.

Spring's server documentation lists Pods, Services, Endpoints, and corresponding read permissions. When enabling EndpointSlice mode, verify the capabilities of the chosen version and adjust the endpoint source read permissions accordingly. Do not lump every possible resource type into one Role just to avoid permission errors. [Discovery Server permissions](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-discoveryserver.html), [discovery properties](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html).

The three read verbs serve different purposes:

| Verb | Role in a resource-watching mechanism |
| --- | --- |
| get | Read a specific object |
| list | Retrieve a collection of objects, typically used to build initial state |
| watch | Receive changes after the watch start point |

Testing a single successful get command does not prove the server can build the catalog and update it when Pods change.

Do not grant Secret read permissions just because the server runs in Kubernetes. If the server is extended with API-based configuration loading, analyze permissions for that feature as a separate requirement. Configuration Watcher is also a separate role, not a default permission to add to the discovery server.

## 4. Choose Consistent Versions and Endpoint Source

Before using the manifests, record:

1. The Spring Cloud Kubernetes versions of the server and HTTP client.
2. The image tag or digest verified by the deployment team.
3. Whether the cluster supports the required EndpointSlice API.
4. Which endpoint mode the server is actually configured to use.
5. The HTTP port, management port, and probe paths of that image.

Do not take an old tag from a documentation example and treat it as a default for every project. In the manifests below, REPLACE_WITH_VALIDATED_TAG is a placeholder that must be replaced with a real compatibility-tested tag. The manifests cannot be used as-is to pull an image successfully.

The property spring.cloud.kubernetes.discovery.use-endpoint-slices selects EndpointSlice instead of Endpoints when supported by the implementation. The lesson example explicitly sets true so permissions and configuration follow the same mode. [Spring Cloud Kubernetes property list](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html).

| Mode | Address source resource | API group in RBAC |
| --- | --- | --- |
| Endpoints | endpoints | Empty string, i.e., core API group |
| EndpointSlice | endpointslices | discovery.k8s.io |

EndpointSlice is a namespaced resource. One Service can be associated with multiple slices; when diagnosing, inspect all relevant slices instead of looking only for an object matching the Service name. [Kubernetes EndpointSlice documentation](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

Do not grant endpointslices under apiGroups: [""] and do not grant services under apiGroups: ["apps"]. The API group name in the rule must match the actual resource; the Deployment's apiVersion does not determine the API group of the resources the server reads.

## 5. Deployment Manifests Scoped to One Business Namespace

The example below is for a practice environment. The platform-discovery and team-orders namespaces must exist beforehand; team-payments must exist if running the out-of-scope checks later. There is no need to move business workloads into the server's namespace.

### 5.1. ServiceAccount, Role, and RoleBinding

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: discovery-reader
  namespace: platform-discovery
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: discovery-resource-reader
  namespace: team-orders
rules:
  - apiGroups: [""]
    resources: ["services", "pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: discovery-resource-reader
  namespace: team-orders
subjects:
  - kind: ServiceAccount
    name: discovery-reader
    namespace: platform-discovery
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: discovery-resource-reader
~~~

Notice that the two namespaces serve different purposes:

- metadata.namespace of the Role and RoleBinding is team-orders: where resource read permissions are granted.
- subjects[].namespace is platform-discovery: where the referenced ServiceAccount exists.

A RoleBinding can grant permissions within its own namespace to a ServiceAccount located in another namespace. The Role referenced by roleRef must reside in the same namespace as the RoleBinding; if referencing a ClusterRole, that is a cluster-level object reused within this namespace. [Kubernetes RoleBinding rules](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

### 5.2. Deployment and Service

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: discovery-server
  namespace: platform-discovery
spec:
  replicas: 1
  selector:
    matchLabels:
      app: discovery-server
  template:
    metadata:
      labels:
        app: discovery-server
    spec:
      serviceAccountName: discovery-reader
      automountServiceAccountToken: true
      containers:
        - name: discovery-server
          image: springcloud/spring-cloud-kubernetes-discoveryserver:REPLACE_WITH_VALIDATED_TAG
          ports:
            - name: http
              containerPort: 8761
          env:
            - name: SPRING_APPLICATION_JSON
              value: |
                {
                  "server": {
                    "port": 8761
                  },
                  "management": {
                    "endpoint": {
                      "health": {
                        "probes": {
                          "enabled": true
                        }
                      }
                    }
                  },
                  "spring": {
                    "cloud": {
                      "kubernetes": {
                        "discovery": {
                          "all-namespaces": false,
                          "namespaces": ["team-orders"],
                          "use-endpoint-slices": true
                        }
                      }
                    }
                  }
                }
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 36
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
          resources:
            requests:
              cpu: "100m"
              memory: "256Mi"
            limits:
              memory: "512Mi"
---
apiVersion: v1
kind: Service
metadata:
  name: discovery-server
  namespace: platform-discovery
spec:
  type: ClusterIP
  selector:
    app: discovery-server
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

SPRING_APPLICATION_JSON is a mechanism for passing a JSON property structure into the Spring Environment. It lets the example directly express the namespace list and hyphenated property names without a separate ConfigMap. This configuration contains no secrets. [Spring Boot externalized configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html).

The namespace configuration lives on the **server**. With HTTP DiscoveryClient, changing the namespace list in the calling application does not cause a remote server to change its own read scope. [Spring discovery scope configuration](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

The server's ServiceAccount needs credentials when calling the Kubernetes API. The example enables mounting the token into the Pod, rather than copying a static token into environment variables or the image. If the environment uses another identity provisioning method, adjust the configuration to match that mechanism. [Kubernetes ServiceAccounts](https://kubernetes.io/docs/concepts/security/service-accounts/).

CPU limits, memory limits, and probe intervals are only starting points for a practice environment. Measure startup duration, the number of watched objects, and HTTP load before choosing values for production operation.

### 5.3. Check Error-Prone Links

Before applying, cross-check:

- The Pod uses the exact serviceAccountName: discovery-reader.
- The Service selects the Pod's exact app label.
- Service port 80 forwards to port http, which is 8761 inside the container.
- The namespace configuration is team-orders, matching the RoleBinding.
- EndpointSlice mode is paired with endpointslices permission in discovery.k8s.io.
- The image provides the Actuator endpoints used by the probes.

ClusterIP is how the server is placed on the cluster-internal network in the example. It is not a caller authentication policy. Design HTTP access permissions according to the system's network model and API security requirements.

## 6. Understanding Probes Correctly

The startup probe gives the process time to start up. Readiness determines when the Pod is ready to receive traffic via the Service. Liveness checks alive status so Kubernetes decides whether to restart the container. [Kubernetes probe types](https://kubernetes.io/docs/concepts/workloads/pods/probes/).

The /actuator/health/liveness and /actuator/health/readiness endpoints reflect health groups provided by Spring Boot. Do not treat successful readiness as proof that the server has read all right namespaces or that the discovery catalog is non-empty. [Spring Boot health probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).

Examples:

- Pod is Ready, yet configuration chose the wrong namespace: HTTP works, catalog is still wrong.
- Pod keeps restarting due to missing permissions when building cache: inspect API errors and configuration, do not merely increase probe timeouts.
- Kubernetes API temporarily loses connectivity: tying every external dependency error into liveness can create a restart loop without resolving the cause.

Deciding whether a degraded discovery state should make the server lose readiness is an operational policy to define. If that requirement exists, use an indicator suited to the implementation; do not infer that the two default probes verify every business condition.

## 7. Verify RBAC Before Concluding Discovery Is Broken

The commands in this lesson are practice instructions for learners to run in an authorized cluster, not results already executed on a specific cluster.

### 7.1. Verify Permissions Using the Server's Exact Identity

~~~powershell
$readerIdentity = "system:serviceaccount:platform-discovery:discovery-reader"

kubectl auth can-i list services -n team-orders --as=$readerIdentity
kubectl auth can-i watch pods -n team-orders --as=$readerIdentity
kubectl auth can-i list endpointslices.discovery.k8s.io -n team-orders --as=$readerIdentity
kubectl auth can-i watch endpointslices.discovery.k8s.io -n team-orders --as=$readerIdentity

kubectl auth can-i list services -n team-payments --as=$readerIdentity
kubectl auth can-i list secrets -n team-orders --as=$readerIdentity
kubectl auth can-i create deployments.apps -n team-orders --as=$readerIdentity
kubectl auth can-i list services --all-namespaces --as=$readerIdentity
~~~

Expectations of the practice contract:

| Check group | Expected result |
| --- | --- |
| Reading granted resources in team-orders | yes |
| Reading Services in team-payments | no |
| Reading Secrets in team-orders | no |
| Creating Deployments in team-orders | no |
| Listing Services cluster-wide | no |

Verify get, list, and watch comprehensively for the resources actually used. The snippet above illustrates key cases, not the entire permission matrix.

The person running commands with --as must be allowed to impersonate the corresponding identity. If the tool reports an impersonation error, that is not proof that the ServiceAccount lacks discovery permissions. Ask someone with check permissions to run the test or use an identity verification mechanism permitted by the environment.

RBAC is additive: a new binding does not revoke permissions already granted by another binding. If a test expected to return no returns yes instead, look for additional permissions applied to that identity or its groups; editing only the newly created Role may not be enough. [RBAC authorization mechanism](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

### 7.2. Verify Deployment Status and Source Data

~~~powershell
kubectl -n platform-discovery rollout status deployment/discovery-server
kubectl -n platform-discovery get pods -l app=discovery-server
kubectl -n platform-discovery logs deployment/discovery-server --tail=100

kubectl -n team-orders get services
kubectl -n team-orders get endpointslices -l kubernetes.io/service-name=orders-api
~~~

orders-api is an illustrative Service name. Replace it with an actual Service in the practice namespace.

The get commands above usually run under the operator's identity. They help verify the source data but do not prove the server has the same permissions as the operator. ServiceAccount permission checks and source data checks must be read together.

For Forbidden errors, record at least: identity, verb, API group, resource, and namespace from the message. For example, permission to list services in team-orders does not compensate for missing permission to watch endpointslices.

### 7.3. Verify HTTP Output

A temporary port can be opened for an authorized verification session:

~~~powershell
kubectl -n platform-discovery port-forward service/discovery-server 18761:80
~~~

Keep this process running, then use another terminal:

~~~powershell
curl.exe --fail http://localhost:18761/actuator/health/readiness
curl.exe --fail http://localhost:18761/apps
curl.exe --fail http://localhost:18761/apps/orders-api
~~~

Port-forward is only for the verification session; do not use it as a production access architecture.

Do not observe only HTTP code 200. Cross-check the expected Service, namespace in the payload if your version's response includes that field, addresses, ports, and instance count. Waiting for synchronization after a workload change may be necessary; a single read immediately after rollout does not describe the full update behavior.

A discriminating test includes:

1. Pick a Service with ready endpoints in team-orders.
2. Confirm the server returns matching data for that Service.
3. Pick another Service in team-payments.
4. Confirm it does not appear in the server's catalog under the initial configuration.
5. In the practice environment, make a controlled change to a workload in team-orders and observe the update.

Out-of-scope cases should not be assumed to return one fixed HTTP status code. What must be verified in this lesson is that out-of-contract data is not published; how a not-found service is represented depends on the API of the version in use.

## 8. Expanding to Two Namespaces Without Opening the Whole Cluster

Suppose a new contract allows the server to also read team-payments.

Two sides must change together:

1. Add team-payments to the namespace list configuration on the server.
2. Grant the exact required read permissions in the team-payments namespace to the same ServiceAccount.

The discovery section in SPRING_APPLICATION_JSON becomes:

~~~json
{
  "all-namespaces": false,
  "namespaces": ["team-orders", "team-payments"],
  "use-endpoint-slices": true
}
~~~

This is the section under spring.cloud.kubernetes.discovery in the full JSON, not the entire environment variable.

Add a Role and RoleBinding:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: discovery-resource-reader
  namespace: team-payments
rules:
  - apiGroups: [""]
    resources: ["services", "pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: discovery-resource-reader
  namespace: team-payments
subjects:
  - kind: ServiceAccount
    name: discovery-reader
    namespace: platform-discovery
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: discovery-resource-reader
~~~

After rolling out the new configuration, verify permissions and data for both namespaces, while keeping a third namespace as an out-of-scope control case.

When multiple namespaces share the same rule set, you can declare a read-only ClusterRole and create a RoleBinding in each approved namespace. ClusterRole defines a reusable permission set; RoleBinding limits where that permission set is granted. There is no need to switch to a ClusterRoleBinding just because there are two or more namespaces. [RoleBinding and ClusterRoleBinding scope](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

If there are Services with identical names across the two namespaces, check how the running version's API and client identify or aggregate results. Adding read permissions does not automatically resolve service name ambiguity. Incorporate naming conventions or server separation into the design before clients depend on the results.

## 9. Why Does all-namespaces Require a Separate Decision?

An explicit namespace list helps describe the intended scope. Enabling all-namespaces can include namespaces created later if the identity also has cluster-wide read permissions. The problem then shifts from managing an approved list to managing cluster-scale resource visibility.

Do not fix a missing-permission error by enabling all-namespaces and granting cluster-admin. Identify which request is failing and whether the server really should read outside the initial list.

Before choosing cluster-wide scope, answer:

- Is the server owner accountable for every namespace it can read?
- Are different teams' catalogs allowed to be shared with the same group of HTTP clients?
- How will growing Service, Pod, and endpoint counts affect memory, synchronization, and startup time?
- Should a newly created namespace automatically become an accepted discovery source?
- Should servers be separated by environment or consumer group?

Label filters or discovery conditions can help select which data to return, but do not replace Kubernetes permission boundaries. If the account still has permission to read all Services in a namespace, an in-application filter does not turn that into permission to read only Services with a selected label.

Similarly, resourceNames in RBAC is not a reliable shortcut for a discovery client to watch individual Services arbitrarily. Name-restricted list/watch requests require a matching field selector; do not simply add this configuration assuming the client will send matching queries. [Resource name restrictions in RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

## 10. Protecting Output and Separating Permissions by Role

Server read permissions are half of the contract. The other half is permission to call the HTTP API and how returned data is used.

| Component | Responsibility to define |
| --- | --- |
| Discovery Server | Read resources for discovery, publish catalog to authorized clients |
| Application using HTTP DiscoveryClient | Call the discovery API; does not by default need Kubernetes API read permissions for this flow alone |
| Spring Cloud LoadBalancer | Use instance list per application configuration; does not guarantee the network path to instances |
| Component reading ConfigMap/Secret | Holds identity and permissions per configuration loading needs |
| Configuration Watcher | Has its own watch scope and update notification mechanism |

A server reading multiple namespaces and returning the same catalog to every client does not automatically provide tenant isolation. If client groups must see different scopes, pick an explicit design: separate servers by scope, or add an access-control layer designed and verified for that API.

Do not put passwords, tokens, or personal data into labels/annotations expecting that blocking Secret read permissions alone is enough. Metadata can flow through the discovery path outside its original store. Only publish fields genuinely needed for service selection and invocation.

The server's need for egress to the Kubernetes API and clients' need for ingress to the server's HTTP API must also be reflected in network policies if the cluster enforces restrictions. A network timeout error differs from an authorization Forbidden error; adding more RBAC will not fix a network timeout.

## 11. Diagnosing by Symptom

| Symptom | What to check first | Remediation |
| --- | --- | --- |
| Forbidden on list/watch | Actual ServiceAccount, API group, resource, namespace | Add the exact missing permission within the approved scope |
| Server running but catalog empty | Configured namespaces, source Service/endpoint data, sync logs | Align configuration with the namespace containing workloads |
| Service appears but no usable instances | EndpointSlice, readiness status, port selection | Inspect workload and source addresses/ports |
| Only sees the server's own namespace | Configuration not set on server or not rolled out | Check effective configuration of the server Pod |
| Can call /apps but business calls fail | Routability to returned addresses | Fix network path and target access model |
| Missing data after switching to EndpointSlice | Version support, effective property, discovery.k8s.io permissions | Align mode and permissions |
| A permission expected to be denied is allowed | Other bindings on the account and related groups | Remove excessive permission grants per operational process |
| Different results across multiple replicas after rollout | Image version, configuration, logs, and sync state of each Pod | Confirm replicas use the same read contract |

Do not scale up replicas to fix a wrong namespace or missing permissions. Each new replica also has to read and synchronize resources. Only scale up once synchronization behavior, resource usage, and server availability needs are understood.

When narrowing scope, remove the namespace from configuration, adjust related bindings, and verify output after state has synchronized or the server has rolled out appropriately. Revoking API permissions does not guarantee every stale copy in caches and clients disappears immediately.

## 12. Practice Completion Criteria

A deployment meets its goal when there is evidence for the following points:

- The image has a verified version; server and client have been tested for compatibility.
- The Deployment uses a dedicated ServiceAccount with the right name and namespace.
- The namespace list on the server matches the read contract.
- The selected endpoint type matches the granted API group and resource permissions.
- Required read checks return allowed results.
- Cross-namespace, Secret-read, and workload-write checks return denied results per contract.
- Probes work, and HTTP data is cross-checked against source resources.
- Endpoint changes within scope are reflected according to expected sync behavior.
- Clients have appropriate network paths to the server and required business targets.
- HTTP API access rights and published data scope have clear ownership.

The operational record to keep is a concrete contract: which server, which identity, which resources read, in which namespaces, and serving which client group. When any of those factors change, update the configuration, permissions, and verification checks before considering the deployment complete.
