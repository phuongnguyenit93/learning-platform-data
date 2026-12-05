# Discovering Unready Pods When Special Requirements Apply

Part of the **Service Discovery** chapter of the **SPRING_CLOUD_KUBERNETES** module.

Spring Cloud Kubernetes supports integrating Spring applications with Kubernetes via DiscoveryClient, ConfigMap, Secret, Spring Cloud LoadBalancer, and Configuration Watcher. In this lesson, we focus on a narrowly scoped option: allowing an observer or cluster-bootstrap component to discover endpoints of unready Pods as well. The content connects that option with readiness, RBAC permissions, and how the discovered instance list is consumed.

After this lesson, you will be able to:

- Explain why a running Pod may still be absent from the instance list used for business traffic.
- Enable discovery of unready addresses specifically for the application that needs observation or peer discovery.
- Distinguish DiscoveryClient configuration from Kubernetes publishing unready endpoints.
- Verify behavior using Pod status, EndpointSlices, and DiscoveryClient results, rather than looking only at instance counts.

## 1. Address existence and application readiness are two different things

Consider a `catalog-api` service with three Pods. Two Pods have finished loading data and serve normally; the remaining Pod is warming its cache. The third Pod already has an IP and may have opened its HTTP port, yet it should not receive product lookup requests yet.

In this design, keeping the initializing Pod out of the serving pool is the intended behavior. However, a monitoring component may still need to reach that Pod to see why initialization is taking a long time.

| Observation | What can be concluded | What cannot yet be concluded |
| --- | --- | --- |
| Pod has an IP | An address exists to reference | Target port is listening |
| Pod has phase `Running` | Pod has entered the running phase | All conditions to accept business traffic are satisfied |
| TCP connection succeeds | Network path and listener responded at check time | Order processing, transactions, or queries will succeed |
| Pod has condition `Ready=True` | Kubernetes marks the Pod ready per configured conditions | Application will always succeed after the check |
| DiscoveryClient returns an instance | Instance belongs to results under current discovery config | Timeouts, auth, or protocol checks can be skipped |

Readiness probes help Kubernetes decide a Pod's ability to receive traffic; liveness probes detect states that require restarting the container. Startup probes cover the startup phase before the remaining probes begin. A failing readiness probe does not by itself restart the container. Therefore, do not switch to liveness or delete readiness just so a tool can see the Pod. [Kubernetes documentation on probe types](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

In this lesson, "discovering Pods" is shorthand for discovering **Service endpoint addresses backed by Pods**. It is not an operation that lists every Pod in the namespace. A Pod that is unscheduled, lacks an IP, or does not belong to the relevant endpoint set will not magically appear just by toggling one property.

## 2. When is it necessary to see unready endpoints?

### 2.1. Observing an initializing or failing instance

An internal observer application may need to find individual instances to check management ports, track warm-up progress, or diagnose connection errors. If it sees only Ready instances, the observer misses the very group needing investigation.

This inspection path should have a specific purpose: reading status without mutating business data. If a process has not opened its port yet, a timeout or connection error is an observation to record rather than a reason to immediately flood it with more requests.

Spring Boot typically exposes health details via `/actuator/health`, along with the `/actuator/health/liveness` and `/actuator/health/readiness` groups. Actual ports and paths depend on application configuration. A Kubernetes probe may also check a different condition than Actuator's readiness group. [Spring Boot documentation on health and Kubernetes probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).

### 2.2. Members needing to find each other before becoming ready

Suppose a distributed processing cluster must exchange peer information before advertising capacity to serve requests. A circular wait can arise:

~~~text
To become Ready -> must discover enough peers
To be discovered by peers -> must be Ready
~~~

Allowing discovery of unready endpoints can help break this deadlock **if the peer protocol is already active during that phase**. It does not form a quorum on its own, complete synchronization, or fix an unopened listener.

If the system uses DNS to locate peers, design at the Kubernetes Service/DNS layer. If the system uses DiscoveryClient against the Kubernetes API, review the discovery configuration. These two lookup paths have different configuration points.

### 2.3. When should the default behavior be kept?

Keep the ready-only endpoint policy for ordering, payment, or public API applications. If the goal is merely calling a normal in-cluster Service, evaluate using DNS and a Service before adding application-side discovery.

Any exception request must specify the consumer of the endpoint list, the permitted protocol, and why contact before readiness is required. "Wanting more instances" is not a clear operational justification.

## 3. Core Spring Cloud Kubernetes configuration

The property to use is:

~~~properties
spring.cloud.kubernetes.discovery.include-not-ready-addresses=true
~~~

The default value is `false`. When enabled, discovery can include endpoint addresses not yet marked ready by Kubernetes in its results. Spring cites checking the health of unready instances as a use case for this feature. [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

Example placed in the **observer application's** configuration:

~~~yaml
spring:
  application:
    name: endpoint-inspector
  cloud:
    kubernetes:
      discovery:
        all-namespaces: false
        namespaces:
          - discovery-lab
        include-not-ready-addresses: true
        use-endpoint-slices: true
        primary-port-name: http
~~~

In the example:

- `discovery-lab` is the lab namespace, not a default namespace for every system.
- `include-not-ready-addresses` expands the discovered candidate set.
- `use-endpoint-slices` selects EndpointSlices as the endpoint source; requires a supporting library version and matching API read permissions.
- `primary-port-name` helps select the port when a Service exposes multiple ports; the lab uses a single `http` port to keep cross-checking simple.

Properties and defaults should be checked against the exact Spring Cloud Kubernetes version in use. This lesson does not prescribe a specific Spring Boot, Spring Cloud, or starter version for your project. [Spring Cloud Kubernetes configuration appendix](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html).

You can place the configuration block above in an `inspection` profile of the observer application. Business-serving applications keep their separate configuration:

~~~yaml
spring:
  cloud:
    kubernetes:
      discovery:
        include-not-ready-addresses: false
~~~

This setting affects discovery for the process using it. When the same DiscoveryClient is shared by multiple components inside an application, identify every consumer before enabling it. A profile only organizes configuration; it does not automatically create two DiscoveryClients with independent policies inside the same application context.

Do not assume editing a ConfigMap will immediately change this policy in a running process. How properties reload depends on configuration and bean lifecycle. In the lab, restart the observer application after each property change for clear comparisons. There is no need to enable Configuration Watcher or read Secrets just to demonstrate this discovery option.

## 4. DiscoveryClient and Kubernetes Service act at different layers

~~~mermaid
flowchart TD
    P["Pod and Ready state"] --> E["EndpointSlice or Endpoints"]
    E --> D["Spring Cloud Kubernetes DiscoveryClient"]
    D --> C["ServiceInstance list"]
    C --> O["Observer application or peer protocol"]
    C --> L["Instance selector if configured"]
    L --> B["Business call"]
    E --> K["Kubernetes Service and DNS mechanism"]
    K --> N["Client calling Service name"]
~~~

The `include-not-ready-addresses` property adjusts the DiscoveryClient branch. It does not directly modify Pod conditions, rewrite Services, or configure CoreDNS.

With the traditional Endpoints source, data separates `addresses` and `notReadyAddresses`. With EndpointSlices, the information resides in each endpoint's conditions. This lesson uses EndpointSlices for the lab; when deploying on another system, check the actual backend and discovery version.

EndpointSlice carries `ready`, `serving`, and `terminating` conditions. When `publishNotReadyAddresses` is off, `ready` generally indicates the endpoint is serving and not terminating. A terminating endpoint should be handled according to the application's shutdown protocol rather than treating every unready endpoint as a warming Pod. [Kubernetes documentation on EndpointSlice conditions](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

### 4.1. The publishNotReadyAddresses field

A Kubernetes Service has the field:

~~~yaml
spec:
  publishNotReadyAddresses: true
~~~

This field instructs components processing the Service's endpoints to disregard ready/not-ready distinctions. Kubernetes controllers may publish endpoints as ready even when the backing Pod is not Ready. A primary use case is a StatefulSet headless Service for DNS-based peer discovery. [Kubernetes Service specification](https://kubernetes.io/docs/reference/kubernetes-api/core/service-v1/).

| Configuration | Where configured | Design purpose |
| --- | --- | --- |
| `include-not-ready-addresses: true` | Spring application or discovery component | Allows that component to also fetch unready endpoints |
| `publishNotReadyAddresses: true` | Kubernetes Service | Publishes the Service's endpoints under a policy that ignores readiness |
| Readiness probe | Container spec in Pod | Supplies readiness signal based on check criteria |
| Instance filter or selector | Consumer of discovery results | Decides whether to use a candidate for a specific request type |

Important consequence: when a Service publishes endpoints regardless of readiness, configuring `include-not-ready-addresses: false` in discovery is not enough to infer that Pods are genuinely Ready. Discovery may only see data already published as ready.

If both a peer path and a business path are needed, you can design two Services selecting the same Pod group for two purposes:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: worker-peers
  namespace: discovery-lab
spec:
  clusterIP: None
  publishNotReadyAddresses: true
  selector:
    app: cluster-worker
  ports:
    - name: peer
      port: 7800
      targetPort: peer
---
apiVersion: v1
kind: Service
metadata:
  name: worker-api
  namespace: discovery-lab
spec:
  publishNotReadyAddresses: false
  selector:
    app: cluster-worker
  ports:
    - name: http
      port: 8080
      targetPort: http
~~~

This is an illustrative architecture option, separate from the lab later in this lesson. The corresponding workloads must actually open ports named `peer` and `http`; if it is a StatefulSet, the governing Service configuration must match the design. The peer protocol must tolerate initialization states, enforce authentication, and bound exchange timeouts. Do not enable unready endpoint publication on the business Service merely to solve a peer-protocol bootstrap deadlock.

## 5. A Spring application dedicated to observation

### 5.1. Example requirements

The Java example uses Java 17 or later and Spring Web's Servlet API. The application needs Spring Boot Web, Actuator if exposing health endpoints, and **one** compatible discovery starter, such as `org.springframework.cloud:spring-cloud-starter-kubernetes-fabric8`. Manage versions via your project's compatible BOM.

The sample classes below belong to the same package. There is no need to add Spring Cloud LoadBalancer just to list instances. In the lab, the application runs inside the cluster with the designated ServiceAccount; developer workstations usually do not have a direct network path to Pod IPs.

~~~java
package example.discovery;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.client.discovery.EnableDiscoveryClient;

@SpringBootApplication
@EnableDiscoveryClient
public class EndpointInspectorApplication {

    public static void main(String[] args) {
        SpringApplication.run(EndpointInspectorApplication.class, args);
    }
}
~~~

### 5.2. Reading the address list without sending business requests

~~~java
package example.discovery;

import java.util.List;

import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@Profile("inspection")
public class EndpointInspectionController {

    private final DiscoveryClient discoveryClient;

    public EndpointInspectionController(DiscoveryClient discoveryClient) {
        this.discoveryClient = discoveryClient;
    }

    @GetMapping("/internal/discovery/readiness-demo")
    public List<Target> targets() {
        return discoveryClient.getInstances("readiness-demo")
                .stream()
                .map(instance -> new Target(
                        instance.getHost(),
                        instance.getPort(),
                        instance.getScheme()))
                .toList();
    }

    public record Target(String host, int port, String scheme) {
    }
}
~~~

Hardcoding the path to the lab Service prevents the example from turning into an API that lets arbitrary callers probe any service name. This endpoint still needs access restrictions in real deployment environments.

Suppose the observed output is:

~~~json
[
  {"host": "10.42.1.20", "port": 8080, "scheme": "http"},
  {"host": "10.42.2.31", "port": 8080, "scheme": "http"}
]
~~~

The IPs above are illustrative only. Do not infer that the first instance is Ready and the second is NotReady from array position. List ordering can change; the `ServiceInstance` type is not a contract containing full Pod or EndpointSlice conditions. The example intentionally avoids synthesizing a `ready` field from metadata that is not guaranteed to exist.

To cross-check readiness, use the corresponding Kubernetes data or a purpose-built management contract. A single HTTP call returning 200 only proves that operation succeeded at the moment of the call; it does not substitute for all Pod readiness conditions.

### 5.3. If individual addresses need health inspection

Once you have access and know the right management port, you can check from an in-cluster environment:

~~~bash
curl --connect-timeout 1 --max-time 3 -i   http://10.42.2.31:8080/actuator/health/readiness
~~~

Replace the address with the actual endpoint. This example assumes a Spring Boot application with Actuator on port 8080; the BusyBox workloads in the lab do not expose an Actuator path.

When implementing an observer, separately record at least three outcomes: an HTTP response with health status, a connection error, and a timeout. Bound concurrency, the interval between checks, and total time per sweep. Hammering every initializing Pod can slow down startup even further.

If using HTTPS or a separate management port, use the right scheme, port, certificates, and authentication mechanism. Do not append management paths to every URI returned by discovery without verifying the Service contract.

## 6. RBAC for the observer application

In the lab using EndpointSlices, the application needs read access to Services and EndpointSlices in the `discovery-lab` namespace. Write permissions on these resources are not needed.

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: discovery-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: endpoint-inspector
  namespace: discovery-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: endpoint-inspector-reader
  namespace: discovery-lab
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
  name: endpoint-inspector-reader
  namespace: discovery-lab
subjects:
  - kind: ServiceAccount
    name: endpoint-inspector
    namespace: discovery-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: endpoint-inspector-reader
~~~

The RoleBinding binds the ServiceAccount to the namespace-scoped Role. When multiple namespaces must be read, design permissions for those namespaces; toggling a discovery property does not grant extra permissions automatically. [Kubernetes documentation on Role and RoleBinding](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

These permissions match the illustrative scope. If the discovery version or enabled features also read Endpoints or Pods, verify the specific API requirements and add corresponding read permissions. Do not default to `cluster-admin`; likewise, do not add ConfigMap and Secret read permissions for an application that only needs to list endpoints.

Verify with an operational account allowed to check permissions or impersonate the ServiceAccount:

~~~bash
kubectl auth can-i list services   --namespace discovery-lab   --as system:serviceaccount:discovery-lab:endpoint-inspector

kubectl auth can-i watch endpointslices.discovery.k8s.io   --namespace discovery-lab   --as system:serviceaccount:discovery-lab:endpoint-inspector
~~~

If the account running the command lacks impersonation permission, an error at that check does not prove the application's Role is wrong. Verify under an appropriate authenticated context.

RBAC permits reading the Kubernetes API. Reaching a Pod IP also depends on routing, NetworkPolicies, service meshes, listening ports, and application authentication. These two permission/reachability domains must be verified separately.

## 7. Lab: one Ready Pod and one NotReady Pod

### 7.1. Goals and prerequisites

The lab isolates two phenomena for clear observation:

1. Both containers serve HTTP on port 8080.
2. Only one Pod passes its readiness probe.
3. The Service keeps `publishNotReadyAddresses: false`.
4. The observer application runs sequentially with `include-not-ready-addresses` set to `false` and `true`.

You need a test cluster with the EndpointSlice API, `kubectl`, permission to create the lab resources, and the ability to pull the BusyBox image. The commands below are practical guidance; actual IPs and convergence times depend on your cluster.

Create the namespace and RBAC from the previous section. You can save the YAML blocks into files in your lab environment and run `kubectl apply -f <file>`. Do not apply the peer Service example from section 4 in place of the lab Service, as doing so would introduce another variable into the comparison.

### 7.2. The Service and two test Pods

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: readiness-demo
  namespace: discovery-lab
spec:
  publishNotReadyAddresses: false
  selector:
    app: readiness-demo
  ports:
    - name: http
      port: 8080
      targetPort: http
---
apiVersion: v1
kind: Pod
metadata:
  name: readiness-demo-ready
  namespace: discovery-lab
  labels:
    app: readiness-demo
spec:
  containers:
    - name: http
      image: busybox:1.36
      command: ["sh", "-c"]
      args:
        - |
          mkdir -p /www
          echo "ready-demo" > /www/index.html
          touch /tmp/ready
          exec httpd -f -p 8080 -h /www
      ports:
        - name: http
          containerPort: 8080
      readinessProbe:
        exec:
          command: ["test", "-f", "/tmp/ready"]
        periodSeconds: 2
        failureThreshold: 1
        successThreshold: 1
---
apiVersion: v1
kind: Pod
metadata:
  name: readiness-demo-warming
  namespace: discovery-lab
  labels:
    app: readiness-demo
spec:
  containers:
    - name: http
      image: busybox:1.36
      command: ["sh", "-c"]
      args:
        - |
          mkdir -p /www
          echo "warming-demo" > /www/index.html
          exec httpd -f -p 8080 -h /www
      ports:
        - name: http
          containerPort: 8080
      readinessProbe:
        exec:
          command: ["test", "-f", "/tmp/ready"]
        periodSeconds: 2
        failureThreshold: 1
        successThreshold: 1
~~~

The `readiness-demo-warming` Pod intentionally omits creating `/tmp/ready`. This simulates an incomplete business readiness condition while the HTTP server is still running. The lab does not alter the health indicator or readiness state of a real Spring application.

### 7.3. Verify source data before checking DiscoveryClient

~~~bash
kubectl get pods --namespace discovery-lab --output wide

kubectl get endpointslices   --namespace discovery-lab   --selector kubernetes.io/service-name=readiness-demo   --output yaml
~~~

Wait for the containers to start and the controller to update data. In a stable lab environment, expect:

| Pod | READY column | EndpointSlice |
| --- | --- | --- |
| `readiness-demo-ready` | `1/1` | Corresponding address has `ready: true` |
| `readiness-demo-warming` | `0/1` | Corresponding address has `ready: false` |

The READY column in `kubectl get pods` counts ready containers; when a system uses readiness gates or multiple containers, inspect Pod conditions as well. The lab has only one container per Pod and no extra readiness gates.

Endpoints may span multiple EndpointSlices. When checking, inspect all slices carrying the Service label, checking `addresses` and `targetRef`; do not look only at the first element.

If the warming Pod lacks an IP due to image-pull or scheduling failures, fix those errors first. The test is only meaningful once the NotReady endpoint actually exists in Kubernetes data.

### 7.4. Run the observer application with the first configuration

Package the sample Spring application into an image according to your workflow and run it in the `discovery-lab` namespace. Enable the `inspection` profile, attach the `endpoint-inspector` ServiceAccount, and use the configuration from section 3, setting `include-not-ready-addresses: false` for the first run.

The snippet below shows where to attach the ServiceAccount and profile in the observer Deployment's Pod template; replace container name and image with your own values:

~~~yaml
spec:
  template:
    spec:
      serviceAccountName: endpoint-inspector
      containers:
        - name: endpoint-inspector
          image: your-registry/endpoint-inspector:lab
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: inspection
~~~

This is a snippet to merge into a valid Deployment, not a complete manifest. Assuming the application Deployment is named `endpoint-inspector`, open a path to the HTTP endpoint to observe from your workstation:

~~~bash
kubectl port-forward   --namespace discovery-lab   deployment/endpoint-inspector 18080:8080
~~~

In another terminal:

~~~bash
curl http://localhost:18080/internal/discovery/readiness-demo
~~~

Once Kubernetes data stabilizes, expect one instance whose host matches the Ready Pod's IP. The observer application runs inside the cluster so it can read the API via its ServiceAccount; port-forward simply exposes the listing endpoint to your workstation.

### 7.5. Enable discovery of unready endpoints

Change this single property in the observer application's active configuration and restart or redeploy the application:

~~~yaml
spring:
  cloud:
    kubernetes:
      discovery:
        include-not-ready-addresses: true
~~~

Keep namespace, EndpointSlice, ServiceAccount, and Service settings unchanged. Once the application finishes starting, repeat the HTTP request to list instances. If port-forward disconnected when the observer Pod restarted, reopen the port-forward command.

Expect two addresses now, matching the two Pods. Do not check only `size() == 2`; match each host against the IPs in EndpointSlices to avoid mistaking an endpoint from another workload.

### 7.6. Transition the warming Pod to Ready without changing the Service

~~~bash
kubectl exec   --namespace discovery-lab   readiness-demo-warming -- touch /tmp/ready
~~~

Wait for the readiness probe and endpoint data to update. Afterward, both Pods should satisfy the lab's readiness check.

To test the reverse transition:

~~~bash
kubectl exec   --namespace discovery-lab   readiness-demo-warming -- rm -f /tmp/ready
~~~

The second command simply deletes the flag file created in the lab container. Neither action alters the Service's selector or publication policy.

Expected matrix after components converge:

| Warming Pod state | Discovery property | Expected instance count |
| --- | --- | --- |
| NotReady, endpoint exists | `false` | 1 |
| NotReady, endpoint exists | `true` | 2 |
| Ready | `false` | 2 |
| Ready | `true` | 2 |

The matrix assumes exactly two lab Pods, a single observed namespace, and `publishNotReadyAddresses: false`. Any change to those conditions must be noted before explaining results.

### 7.7. What the lab demonstrates

In the example, the warming Pod can still serve the `warming-demo` page when its Pod IP is called directly from a permitted network environment. The readiness probe checks the flag file; it does not shut down the HTTP listener.

Therefore, expanding discovery's candidate list helps observe NotReady Pods, while also creating the possibility that a client calls into that Pod. Protecting business requests must be part of the application's routing design and handling contract. Do not treat successful HTTP access as proof that readiness is misconfigured: readiness may represent another business condition.

## 8. Impact when the list feeds Spring Cloud LoadBalancer

Trace the request path in a real application:

~~~text
Service name
  -> ServiceInstance list source
  -> instance filter or selector
  -> chosen address
  -> connection to target application
~~~

If the load-balancing component consumes a list that includes unready endpoints without an appropriate filter, those endpoints can become candidates for business requests. This is a consequence of how the list is consumed; not every Spring Cloud Kubernetes LoadBalancer mode fetches instances the same way.

For example, selecting Pods directly versus selecting a Kubernetes Service uses different routing paths. Verify which mode is active and where readiness is enforced, rather than assuming from the library name that Kubernetes filters every request automatically. [Spring Cloud Kubernetes LoadBalancer documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/load-balancer.html).

In a retail system, you might apply this design:

- `endpoint-inspector` enables NotReady discovery to aid diagnostics.
- `checkout-api` keeps default discovery or calls the business Service via DNS.
- Peer protocols use a dedicated Service and bootstrap workflow if genuinely needed.
- Observation data does not automatically become a candidate source for business clients.

If two policies must coexist in the same process, explicitly design the data source and selector for each call path. Do not flip one global property and expect different clients to infer different intents.

Short timeouts, bounded retries, and circuit breakers are still essential for network calls. They handle errors when endpoints change or stop responding, but they do not replace selecting the right endpoint group. Avoid retrying repeatedly onto the same warming Pod.

## 9. Layer-by-layer diagnostics

| Symptom | Check first | Remediation |
| --- | --- | --- |
| Property enabled yet only Ready Pods appear | Active property, profile, restart, discovery backend | Verify the right component is reading config; for intermediate server discovery, check where the list is actually built |
| Zero instances | Namespace, Service name, selector, ports, and EndpointSlices | Verify input data before changing readiness policy |
| Kubernetes API returns 403 | ServiceAccount, RoleBinding, specific API group and verb | Grant read access to the exact resources required |
| IP visible but connection refused | Listener, target port, startup progress | Wait or fix server not listening yet; discovery properties do not open ports |
| Connection timed out | Network path, NetworkPolicy, mesh, response latency | Test from the client's location; distinguish network issues from failed health |
| NotReady Pod appears despite property being false | `publishNotReadyAddresses` and actual endpoint conditions | Inspect Service publication policy, then check the Pod |
| Actuator call returns 404 or 401 | Dependency, path, management port, exposure, and auth | Follow the application's management endpoint contract |
| Output does not change right after editing flag file | Probe, controller, informer, or client cache | Observe convergence; compare timestamps instead of assuming synchronous updates |

An investigation workflow can start with:

~~~bash
kubectl describe pod readiness-demo-warming   --namespace discovery-lab

kubectl get service readiness-demo   --namespace discovery-lab   --output yaml

kubectl get endpointslices   --namespace discovery-lab   --selector kubernetes.io/service-name=readiness-demo   --output yaml
~~~

Then compare against `/internal/discovery/readiness-demo` from the observer application. Record namespace, observation timestamp, addresses, and related resources. Keep enough observational detail to distinguish "endpoint does not exist yet", "endpoint exists but was filtered out", and "endpoint was returned but cannot be connected to".

Do not blame Configuration Watcher for every delay. Watching endpoints for service discovery and refreshing configuration from ConfigMaps/Secrets are distinct functional flows; only add extra components when a requirement for that flow is established.

## 10. Selection criteria before deployment

Before applying a discovery exception, write down a concrete statement, such as:

> An internal observer application in the service namespace needs to see unready endpoints to inspect startup progress; this list is not supplied to order-calling paths.

From that statement, verify these points:

1. The consumer is an observation tool or a peer protocol supporting the startup phase.
2. The endpoint source and Spring Cloud Kubernetes version support the configuration being used.
3. Namespace, Service, and API read permissions are properly scoped.
4. Port, scheme, and authentication for allowed operations are clear.
5. Business Services and load-balancing paths continue following the desired readiness policy.
6. The system tolerates disappearing endpoints, timeouts, rollouts, and update latency.
7. There is a path back to the default configuration and post-change list verification.

These items are operational criteria for the feature, not a requirement to deploy all of Spring Cloud Kubernetes. Enable only the discovery pieces needed, and add other integrations only when configuration or observation problems call for them.

## 11. Things to remember

`spring.cloud.kubernetes.discovery.include-not-ready-addresses=true` expands endpoint visibility for intentional purposes. It does not make a Pod Ready, nor does it guarantee ports or business logic are active.

A sound choice usually starts by keeping default behavior for business traffic, limiting exceptions to observer apps or peer protocols, and cross-checking Kubernetes data alongside DiscoveryClient lists. When using `publishNotReadyAddresses`, assess the impact at the Service layer and how endpoints are published before relying on any client-side readiness filter.