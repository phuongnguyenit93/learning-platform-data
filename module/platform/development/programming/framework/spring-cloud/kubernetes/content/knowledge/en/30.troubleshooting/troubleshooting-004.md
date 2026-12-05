# DiscoveryClient Returns No Services or No Instances

## 1. Context and Objective

A Spring application calls `getServices()` and receives an empty list, or finds the name `inventory` while `getInstances("inventory")` has no elements. These are two distinct symptoms that must be checked against data and configuration at the right layer.

In the **SPRING_CLOUD_KUBERNETES** module, this lesson belongs to the **Troubleshooting** chapter. The goal is to find the specific root cause along the path from the Kubernetes API to `DiscoveryClient`, then verify both instance lookup and service invocation.

After this lesson, you can:

- Distinguish a missing client, an empty list, and a LoadBalancer instance-selection failure.
- Check the exact Service ID, namespace, and filters.
- Cross-check Service, Pod, Endpoints/EndpointSlice, and readiness.
- Check identity, RBAC, API connectivity, and cache state.
- Separate application-side errors from DiscoveryServer-side errors when using the HTTP client.

The examples use `orders` in the `checkout` namespace calling the `inventory` Service in the `commerce` namespace. Commands are guidelines for a test environment; substitute actual Pod and resource names for your real system.

## 2. Identify the Symptom Before Changing Configuration

### 2.1. Initial Classification Table

| Observation | Branch to check first |
| --- | --- |
| Unable to inject DiscoveryClient | Dependencies, auto-configuration, profiles, and enable properties |
| `getServices()` is empty | Actual client, namespace scope, filters, read permissions, and sync |
| `inventory` present but `getInstances("inventory")` is empty | Service ID, endpoints, readiness, and endpoint read path |
| Only a subset of expected instances | Which Pods are Ready, slices, scope, cache, and sampling time |
| DiscoveryClient has instances, LoadBalancer reports no target | LoadBalancer supplier, filters, and cache |
| Host/port present, but requests fail | Port, protocol, network, and target application |
| Only fails at startup or after some time | Initial sync, WATCH, reconnect, token, and cache |
| Admin machine sees resources, application does not | Cluster, identity, namespace, and actual API used by the app |

Do not turn every exception into an empty list in diagnostic probes. If application code catches errors and returns `List.of()`, record the exception type and sanitized cause.

### 2.2. Service Name Differs from DNS Address

Spring Cloud Kubernetes returns Service names from `metadata.name` via `getServices()`; names may be deduplicated when querying across multiple namespaces. [DiscoveryClient and Service IDs](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

For Service `inventory`:

~~~text
getInstances("inventory")                 -> queries Service ID

http://inventory.commerce.svc:8080        -> address used over DNS path
~~~

Do not replace the Service ID with `inventory.commerce.svc` and expect every implementation to understand it as `inventory` in `commerce`.

Similarly, setting `spring.application.name` on an application does not create a Kubernetes Service or alter `metadata.name` of an already deployed Service. Inspect the real resource.

### 2.3. DNS Success Does Not Prove Discovery Success

A plain HTTP client can call a Service via DNS while `DiscoveryClient` lacks API read permissions. Conversely, having an instance list does not guarantee connections to that host/port are permitted.

In particular, a client configured with Spring Cloud LoadBalancer may interpret the URL's host segment as a Service ID. Determine whether the call goes through regular DNS or through instance selection before comparing results.

## 3. Identify the Exact Implementation Running

### 3.1. Two Different Data Paths

~~~text
Direct client inside the application:
orders -> Kubernetes API -> Service/endpoint -> DiscoveryClient

HTTP client:
orders -> DiscoveryServer -> Kubernetes API
               |
               +-> data returned to DiscoveryClient on orders
~~~

Spring Cloud Kubernetes supports Fabric8, the Kubernetes Java Client, and the HTTP client using DiscoveryServer. [Supported implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

With the direct client, check the ServiceAccount, API config, and namespace of the `orders` process. With the HTTP client, those Kubernetes checks belong primarily to the discovery server; `orders` also has a separate HTTP hop.

If a `CompositeDiscoveryClient`, wrapper, or proxy is present, identify which delegate returns results. A proxy class name alone is not enough to identify the underlying implementation.

### 3.2. Check Dependencies and Configuration Conditions

Record:

- Versions of Spring Boot, Spring Cloud, Spring Cloud Kubernetes, and the Kubernetes client.
- Selected starter for discovery functionality.
- Active profiles and overriding configuration sources.
- Whether the business call path uses a blocking or reactive client.
- `discovery.enabled` properties and environment detection conditions.
- Custom `DiscoveryClient` beans or coexisting implementations.

Use the condition evaluation report or a secured `conditions` endpoint when appropriate. Actuator helps inspect conditions and beans, but exposure and access control must be managed carefully. [Actuator endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).

Do not treat the application starting up as proof that Kubernetes discovery is enabled. It may be running with a configuration different from what you expect.

### 3.3. Measure Directly at DiscoveryClient

A helper for the blocking client can take a snapshot as follows:

~~~java
import org.springframework.cloud.client.ServiceInstance;
import org.springframework.cloud.client.discovery.DiscoveryClient;

public final class DiscoveryProbe {

    private DiscoveryProbe() {
    }

    public static void inspect(DiscoveryClient client, String serviceId) {
        var services = client.getServices();
        var instances = client.getInstances(serviceId);

        System.out.printf(
                "client=%s services=%s target=%s instanceCount=%d%n",
                client.getClass().getName(),
                services,
                serviceId,
                instances.size()
        );

        for (ServiceInstance instance : instances) {
            System.out.printf(
                    "serviceId=%s host=%s port=%d secure=%s%n",
                    instance.getServiceId(),
                    instance.getHost(),
                    instance.getPort(),
                    instance.isSecure()
            );
        }
    }
}
~~~

Invoke the helper with the real bean and `serviceId` `inventory` from a controlled internal diagnostic point. The example prints only fields needed for verification; do not dump full metadata or auth configuration.

A snapshot taken at startup may not reflect post-sync state. Record the timestamp and sample again after checking client status.

For the reactive client, use the corresponding reactive API and execution thread; do not insert arbitrary blocking calls onto the event loop just to sample.

## 4. Check Namespace and Filters Before Expanding Scope

### 4.1. Caller Namespace Is Not Automatically the Target Namespace

In the example:

~~~text
orders runs in: checkout
inventory exists in: commerce
~~~

If discovery only searches the default namespace of `orders`, `inventory` in `commerce` may be out of scope.

Example configuration for the direct client when lookup is genuinely needed only in `commerce`:

~~~yaml
spring:
  application:
    name: orders
  cloud:
    kubernetes:
      discovery:
        enabled: true
        all-namespaces: false
        namespaces:
          - commerce
        service-labels:
          discovery-scope: commerce
        primary-port-name: http
        use-endpoint-slices: true
        include-not-ready-addresses: false
        wait-cache-ready: true
~~~

This is an illustrative configuration to cross-check against your chosen version. The namespace, label, EndpointSlice, and cache properties each have specific meanings. [Discovery properties catalog](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html).

If the application uses the HTTP client, Kubernetes read scope must be set on DiscoveryServer per its implementation; changing namespaces on the wrong side will not change the data the server collects.

Do not enable `all-namespaces` just to make one Service appear without evaluating necessity, permissions, and cost. Select the exact needed namespaces and check the result.

### 4.2. Verify the Actual Namespace

On the admin machine:

~~~bash
kubectl config current-context
kubectl get service inventory -n commerce -o yaml
kubectl get pod orders-example -n checkout -o 'custom-columns=NAME:.metadata.name,NAMESPACE:.metadata.namespace,SA:.spec.serviceAccountName'
~~~

Replace `orders-example` with the actual caller Pod. Cross-check the API server the client is configured against; `kubectl` may be viewing a different cluster than the application.

When no namespace is explicitly configured, Spring Cloud Kubernetes resolves one based on client configuration and environment. The default namespace file inside the Pod may also participate. [Namespace resolution](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/namespace-resolution.html).

If token automounting is disabled, the default file set might not exist. Do not only check the namespace name in the Deployment; verify what value the client resolved to and whether initialization errors occurred.

### 4.3. Service Filter Labels Differ from Pod Selector Labels

With `service-labels` in the example, the Service must carry the matching label in `metadata.labels`:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: inventory
  namespace: commerce
  labels:
    discovery-scope: commerce
spec:
  selector:
    app: inventory
  ports:
    - name: http
      port: 8080
      targetPort: 8080
~~~

Two independent selections:

- `metadata.labels.discovery-scope` lets discovery select the Service.
- `spec.selector.app` lets the Service select Pods.

Putting `discovery-scope` only on Pods does not give the Service that label. Conversely, a Service with the right discovery label whose selector fails to match Pods will still have no backends.

Check:

~~~bash
kubectl get services -n commerce -l discovery-scope=commerce --show-labels
kubectl get pods -n commerce -l app=inventory --show-labels
~~~

### 4.4. Check Additional Filters Too

The `discovery.filter` property uses a SpEL expression to filter resources after retrieval; the object type depends on the client. [Filter property](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html).

If the Service exists in the API but not in client results, check `service-labels`, `filter`, and any custom application-side filter layer.

Narrow the diagnosis by checking conditions against one specific Service. When temporarily removing a filter in a controlled environment, change only one factor so you know what altered the outcome.

Do not assume every invalid expression silently returns empty. Evaluation errors or initialization errors may occur and must be recorded.

## 5. Check Whether the Service Has Real Backends

### 5.1. Existing Pods Do Not Mean the Service Selects Them

Inspect the Service selector and Pod labels:

~~~bash
kubectl get service inventory -n commerce -o yaml
kubectl get pods -n commerce --show-labels
kubectl get pods -n commerce -l app=inventory -o wide
~~~

For selector-based Services, Kubernetes uses matching Pods to manage backend data. A typo in the selector or Pod labels can leave backends empty. [Debugging Services and selectors](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/).

Check namespace too: a Service with a selector never selects Pods carrying the same labels in another namespace.

If the Service has no selector, determine what component supplies its endpoints. Do not expect Kubernetes to match a Deployment purely from name similarity.

### 5.2. Read the Exact Resource the Client Uses

When using EndpointSlice:

~~~bash
kubectl get endpointslices -n commerce -l kubernetes.io/service-name=inventory -o yaml
~~~

When the client is configured to read Endpoints:

~~~bash
kubectl get endpoints inventory -n commerce -o yaml
~~~

Cross-check:

| Item | Question |
| --- | --- |
| Associated namespace and Service name | Is it actually `inventory` in `commerce`? |
| Addresses | Are there real backends? |
| Port and protocol | Does it match the port served by the target application? |
| Endpoint conditions | Which addresses are ready or terminating? |
| `targetRef` if present | Which Pod does each address belong to? |
| Multiple slices | Did you inspect the full endpoint set, not just one slice? |

EndpointSlice can split backends across multiple objects by address, protocol, and port combinations. [EndpointSlice structure](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

If the client reads Endpoints while you only checked EndpointSlices, or vice versa, a gap remains in the diagnosis. Confirm the effective configuration and actual API requests.

### 5.3. Not Ready Can Cause Missing Instances

Inspect the target Pods:

~~~bash
kubectl get pods -n commerce -l app=inventory -o wide
kubectl describe pod inventory-example -n commerce
kubectl logs inventory-example -n commerce -c app --tail=100
~~~

Substitute actual Pod and container names. A Pod in `Running` phase is not enough to guarantee `Ready`. Check probes, startup errors, listening ports, and application dependencies.

The Deployment's desired replica count is not the number of discovery-eligible instances at every moment. During a rollout, some new Pods are not ready yet while old Pods are terminating.

`include-not-ready-addresses` may allow unready addresses in results depending on client support. It does not fix the target application or failing probes. Keep the policy aligned with business call semantics and fix the underlying readiness cause. [Not-ready addresses property](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html).

## 6. Check Ports, Service Type, and Instance Count Expectations

### 6.1. Wrong Port Differs from No Instances

In a multi-port Service, identify the business port name and configure `primary-port-name` when needed. Compare the host/port returned by `DiscoveryClient` against endpoint data and the Service definition.

Service `port` and `targetPort` can differ. When calling a Pod IP directly, the corresponding backend port must be used; do not assume every address listens on the same port.

If `DiscoveryClient` already returns instances while requests target the wrong port or protocol, shift to the connectivity branch. A non-empty instance list does not prove business requests will succeed.

### 6.2. ExternalName and Headless Services Have Different Expectations

`ExternalName` represents an external name and has no backend Pod set like a selector-based Service. A headless Service also lacks a normal ClusterIP. [Service types](https://kubernetes.io/docs/concepts/services-networking/service/).

`ExternalName` support in `DiscoveryClient` requires the corresponding Spring Cloud Kubernetes option. [ExternalName in discovery](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

Before concluding "all replicas are missing", determine which model the Service uses and how the client supports it. Do not fix an `ExternalName` Service by adding an unrelated Pod selector.

### 6.3. Fewer Instances Than Pods Is Not Necessarily a Client Bug

Account for:

- Whether the Pods are actually selected by the Service.
- Readiness and termination states.
- Applied namespaces and filters.
- How addresses, ports, and slices are represented.
- When API data and client snapshots were taken.

With multiple namespaces having identically named Services, cross-check namespace in result metadata or supported fields; a single name in `getServices` does not prove there is only one Service source.

## 7. Check Read Permissions Using the Exact Identity

### 7.1. Kubectl's Permissions Are Not the Application's Permissions

An admin machine may be able to list Services while `orders-runtime` in `checkout` still lacks permission to list/watch resources in `commerce`.

Fetch the actual ServiceAccount:

~~~bash
kubectl get pod orders-example -n checkout -o 'jsonpath={.spec.serviceAccountName}'
~~~

If using the HTTP client, run this step against the DiscoveryServer Pod rather than assuming `orders`'s identity is used.

### 7.2. Check Each Resource and Verb

Examples from an admin account with impersonation rights:

~~~bash
kubectl auth can-i list services -n commerce --as=system:serviceaccount:checkout:orders-runtime --as-group=system:serviceaccounts --as-group=system:serviceaccounts:checkout --as-group=system:authenticated
kubectl auth can-i list endpointslices.discovery.k8s.io -n commerce --as=system:serviceaccount:checkout:orders-runtime --as-group=system:serviceaccounts --as-group=system:serviceaccounts:checkout --as-group=system:authenticated
kubectl auth can-i watch endpointslices.discovery.k8s.io -n commerce --as=system:serviceaccount:checkout:orders-runtime --as-group=system:serviceaccounts --as-group=system:serviceaccounts:checkout --as-group=system:authenticated
~~~

Also check `get`/`list`/`watch` for the exact resources the implementation uses. Being able to `list` does not automatically prove `watch` is permitted.

`kubectl auth can-i` checks permissions for the impersonated identity. The caller needs matching impersonation permissions; an impersonation-denied error is not a verdict on the application's permissions. [kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

A `yes` result also does not prove the process has a valid token or can reach the API. Verify those layers separately.

### 7.3. Example Namespace-Scoped Permissions for EndpointSlice

In the example of a direct client using Service and EndpointSlice, a Role and RoleBinding might look like:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: inventory-discovery-reader
  namespace: commerce
rules:
  - apiGroups: [""]
    resources: ["services"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-inventory-discovery
  namespace: commerce
subjects:
  - kind: ServiceAccount
    name: orders-runtime
    namespace: checkout
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: inventory-discovery-reader
~~~

The Role and RoleBinding live in the namespace containing the resources being read; the subject can be a ServiceAccount in another namespace. [RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

These are the permissions for the example's assumptions. If the client uses Endpoints or an extra feature needing Pods, align resources and permissions accordingly. Do not assume discovery needs Secret read permissions.

If the client lists cluster-wide, a Role in `commerce` does not satisfy a cluster-wide request. Scope the client to actual needs or design justified permissions; do not switch to `cluster-admin` just to make errors vanish.

## 8. Check Credentials, TLS, and the API Path

### 8.1. Does the Client Have the Required Credential Set?

A client inside a Pod normally needs an API address, CA, and properly configured credentials. In-cluster mechanisms can use the mounted ServiceAccount file set. [Accessing the API from a Pod](https://kubernetes.io/docs/tasks/run-application/access-api-from-pod/).

Cross-check:

- `serviceAccountName` and `automountServiceAccountToken` on the real Pod.
- Token volume, CA, and paths read by the client.
- API server configuration, proxies, and kubeconfig sources if present.
- How the client picks up a new token after rotation.
- The identity seen by the API in errors or accessible audit logs.

Never print tokens to the terminal or logs to inspect them. File existence also does not prove the token is still valid or carries the right audience.

An open WATCH may continue delivering data while the next authentication attempt fails. Therefore, errors appearing only after reconnect should be correlated with credential lifecycle.

### 8.2. Read Errors at the Right Layer

| Symptom | Layer to investigate |
| --- | --- |
| Client cannot be created or namespace/token not found | Configuration and initialization environment |
| HTTP 401 from API | Credentials rejected, expired, or wrong target |
| HTTP 403 from API | Processed identity lacks matching permissions |
| Certificate verification failure | CA, hostname, or trust material |
| DNS failure, connection timeout | API address, DNS, proxy, egress, or routing |
| HTTP 404 calling resource | Path, name, namespace, or API used |
| HTTP 429 or server error | Server-side pressure and retry/backoff behavior |

Do not assert that every 403 proves the ServiceAccount token is valid. Requests can be evaluated as anonymous depending on configuration; inspect the specific subject and response.

For TLS errors, fix trust configuration and the exact address. Disabling certificate verification does not explain the cause and is not a long-term fix.

### 8.3. Separate the Path to the API from the Path to `inventory`

~~~text
orders -> Kubernetes API
    needed for direct discovery

orders -> inventory endpoint
    needed for business requests
~~~

NetworkPolicy may allow one path while blocking the other. Another Pod reaching the API does not prove `orders` can, because labels, namespace, and network paths may differ.

When using diagnostic tools, ensure they observe the right Pod or network context. A `port-forward` from an admin machine does not simulate the application's API egress path.

## 9. Initial Cache, WATCH, and Stale Results

### 9.1. Temporary Empty State or Persistent Failure?

Some implementations use stores/listers updated asynchronously. Record the sampling timestamp relative to client startup and resource syncs.

`wait-cache-ready` and cache-load timeouts control initialization behavior as supported by your version. [Cache waiting configuration](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html).

If the cache fails to load due to missing permissions or unreachable API, raising timeouts alone will not solve the root cause. Conversely, reading too early and caching an empty result permanently in application code can turn a brief gap into a lasting failure.

Identify who holds the list:

~~~text
Kubernetes resource store
    -> DiscoveryClient result
    -> result cache, if any
    -> ServiceInstanceListSupplier
    -> LoadBalancer cache or state
    -> reference held by application code itself
~~~

Do not assume every layer above is always present or shares the same refresh interval.

### 9.2. Verify Updates After Initial Sync

In a controlled test, change a backend's state and observe:

1. Whether the API reflects the new or removed endpoint.
2. Whether the client receives the change via WATCH or its sync path.
3. Whether `getInstances` reflects the current eligible set.
4. Whether LoadBalancer uses the updated list.
5. Whether calls to stopped instances cease outside the expected transition window.

When a `resourceVersion` history point needed for WATCH is gone, Kubernetes may return `410 Gone`; the client must rebuild state and resume watching per protocol. [LIST/WATCH and recovery mechanism](https://kubernetes.io/docs/reference/using-api/api-concepts/).

A single `410` followed by successful recovery differs from a persistent error loop. Look for reconnects, relists, 401/403, timeouts, or halted error handling.

### 9.3. Bounded Observation

You can temporarily enable DEBUG for the integration:

~~~yaml
logging:
  level:
    org.springframework.cloud.kubernetes: DEBUG
~~~

Underlying HTTP client or Kubernetes client packages may need separate configuration depending on version. Enable only relevant packages and record for long enough to reproduce.

Do not turn on full HTTP TRACE or dump sensitive configuration as a default step. When sharing logs, scrub tokens, auth headers, and unnecessary metadata.

A restart making results reappear is only a lifecycle or cache clue. Continue verifying subsequent updates; a system that only works immediately after restart is not fully fixed.

## 10. Separate Branch When Using DiscoveryServer

### 10.1. Check Hop by Hop

~~~text
orders
  -> URL and HTTP connection to DiscoveryServer
  -> response from the right server/replica
  -> HTTP client-side cache and configuration

DiscoveryServer
  -> namespaces and filters
  -> Kubernetes identity and permissions
  -> Services/endpoints and server-side cache
~~~

DiscoveryServer exposes `/apps` and `/apps/{name}` endpoints to inspect service and instance data. [DiscoveryServer API](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-discoveryserver.html).

Suppose a test environment has Service `discovery-server` in namespace `platform` exposing port 80:

~~~bash
curl --silent --show-error --max-time 5 -i http://discovery-server.platform.svc:80/apps
curl --silent --show-error --max-time 5 -i http://discovery-server.platform.svc:80/apps/inventory
~~~

Address and port are illustrative assumptions; use the real URL from the client's effective configuration. If the endpoint is secured, use an admin tool configured with proper authentication.

Read both the HTTP status and response content. Do not assume every HTTP error was turned into an empty list.

### 10.2. Interpret the Comparison Results

| Kubernetes API / server | `orders` client | Branch to check |
| --- | --- | --- |
| Kubernetes has no matching backends | Empty | Fix Service/Pod/endpoint data |
| Kubernetes has them, DiscoveryServer does not | Empty | Permissions, scope, filters, cache on server |
| DiscoveryServer has `inventory` and instances | Empty | Client URL, connectivity, response handling, or cache |
| Server returns 401/403 | Error or empty due to handler | Server HTTP auth; do not immediately blame Kubernetes RBAC |
| Only one server replica has right data | Intermittent | Compare configuration and state across replicas |

With multiple DiscoveryServer replicas, one request through the Service reflects only the chosen replica. Check individual servers as needed and their sync timestamps.

Do not edit `orders`'s Role if `orders` only uses HTTP and DiscoveryServer is the component missing API permissions. Identify the right subject and grant the right scope.

## 11. DiscoveryClient Has Data, but LoadBalancer Still Has No Target

Spring Cloud LoadBalancer uses `ServiceInstanceListSupplier` and may include caches or extra selection layers. [LoadBalancer instance-fetching flow](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html).

When the helper in section 3 returns instances while load-balanced requests still report no targets, check:

- The actual Service ID passed in by the URL or client configuration.
- Whether the supplier uses the right DiscoveryClient/delegate.
- Filters by health, zone, hint, or metadata depending on configuration.
- Whether a cache holds an older or previously empty result.
- Per-Service-ID custom configurations.
- Context initialization timing and list-update lifecycle.

A filter requiring metadata not populated onto `ServiceInstance` can drop every instance even though discovery found endpoints.

Measure at controllable boundaries:

~~~text
getInstances("inventory") has elements?
    |
    +-- No  -> continue discovery/API branch
    |
    +-- Yes -> pre-filter supplier has elements?
                  |
                  +-> post-filter/cache still has elements?
                         |
                         +-> selected instance has right host/port?
~~~

If an instance was selected and the request only fails when connecting, move to checking ports, TLS, NetworkPolicy, or the target application. Stop calling that "DiscoveryClient returns no instances".

## 12. Three Practical Diagnostic Scenarios

### 12.1. Label Present on Pod but Missing on Service

Observation:

~~~text
kubectl sees Service inventory
inventory Pod has discovery-scope=commerce
getServices does not contain inventory
service-labels requires discovery-scope=commerce
~~~

Inspecting the Service's `metadata.labels` confirms the label is missing on the exact filtered object.

Fix by changing the label or filter per design through the managed deployment source. Then verify the Service matches the discovery selector, the cache updates, and `getInstances` returns eligible endpoints.

Do not slap labels onto every Pod at random and conclude you fixed the Service filter.

### 12.2. Service Exists, but All Backends Are Not Ready

Observation:

~~~text
getServices includes inventory
getInstances("inventory") is empty
Service selector matches Pods
Endpoints have addresses, but readiness is false
~~~

Checking probes reveals the wrong port is being called or the application does not meet readiness criteria. Fix the probe/application per the health contract, wait for Ready state, and re-check endpoints.

Do not treat injecting unready addresses into discovery as proof the backend can serve traffic. Once instances appear, still test business requests.

### 12.3. Has Service List Permission, Lacks EndpointSlice Permission

Observation:

~~~text
Admin kubectl sees complete data
Client ServiceAccount can list services
Client configured with use-endpoint-slices=true
Logs show endpointslices access gets 403
~~~

Identify the exact ServiceAccount, namespace, and `discovery.k8s.io` API group. Update the Role/RoleBinding with required permissions, then re-verify get/list/watch.

Depending on implementation and configuration, this error can cause startup failure, an unready cache, or empty instance reads; do not assume it always produces one fixed symptom.

After fixing, confirm the client both loads the initial endpoint set and receives subsequent changes. One accurate snapshot is not enough to prove WATCH works continuously.

## 13. Short Runbook to Reproduce and Confirm the Fix

### 13.1. Collect a Minimal Evidence Set

Record:

| Group | Content |
| --- | --- |
| Caller | Pod, namespace, ServiceAccount, and implementation |
| Target | Service ID, actual Service name, and namespace |
| Versions | Active Spring Boot/Cloud/Kubernetes client versions |
| Configuration | Scope, filters, endpoint resource, and override sources |
| Kubernetes data | Service labels, selectors, Pods, and eligible endpoints |
| Permissions & connectivity | Required results and sanitized errors |
| Client | `getServices`/`getInstances` snapshot at the same timestamp |
| Downstream layers | Supplier, cache, host/port, and service call outcome |

Collect only data needed for troubleshooting. Do not include tokens, Secrets, or full metadata in reports.

### 13.2. Check in Order

~~~text
Client and Service ID
    -> namespace and filters
    -> Service/selector
    -> endpoint/readiness
    -> API resources and permissions for exact identity
    -> auth/TLS/network
    -> cache/LIST/WATCH
    -> DiscoveryServer, if present
    -> LoadBalancer and actual call path
~~~

Once a step yields clear evidence, move to the next. Do not simultaneously open cluster-wide access, ignore readiness, broaden permissions, and restart all Pods, as it becomes hard to tell which change altered the outcome.

### 13.3. Completion Criteria

The incident is considered resolved when evidence shows:

- The right client is created and effective configuration has the right scope.
- The called Service ID matches the discovery model.
- The Service has eligible backends per readiness policy.
- The actual identity has required permissions and API path.
- `getServices` and `getInstances` reflect expected data after sync.
- Subsequent endpoint changes update in verified behavior.
- LoadBalancer selects suitable instances, if used.
- Business requests to the target succeed on the right port/protocol.
- No diagnostic configurations expanding permissions or logging unnecessarily remain active.

The conclusion should state the identified root cause, the applied fix, and evidence at each relevant layer. One restart or a single successful request is not enough to substitute for that verification chain.
