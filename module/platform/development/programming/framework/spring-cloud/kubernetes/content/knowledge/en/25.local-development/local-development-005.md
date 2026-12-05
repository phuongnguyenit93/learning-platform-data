# Port-Forwarding and Accessing Endpoints for Verification

A Pod is already in the `Running` state, yet you still need to know whether the Spring application responds to HTTP, whether it loaded the right configuration, and which instance is serving the request. In local development, `kubectl port-forward` creates a temporary access path from your workstation to a Pod's TCP port to answer those specific questions.

This lesson belongs to the **Local Development** chapter of the **SPRING_CLOUD_KUBERNETES** module. The examples tie endpoint access to verifying ConfigMaps, Secrets, `DiscoveryClient`, Spring Cloud LoadBalancer, and Configuration Watcher. The goal is to pick the right check, understand the evidence gathered, and know when you must verify further from inside the cluster.

After this lesson, you will be able to:

- Distinguish the local port, Service port, `targetPort`, and application port.
- Pick the right Pod, Deployment, or Service when opening a forwarding session.
- Call business endpoints and health endpoints on their respective ports.
- Check the permissions of the user running the command separately from the application ServiceAccount's permissions.
- Record results per Pod and avoid drawing conclusions beyond the scope of the test.

## 1. Request Path Through port-forward

A simple observation model:

~~~mermaid
flowchart LR
    C["curl or browser on workstation"] --> L["127.0.0.1:18080"]
    L --> K["kubectl port-forward process"]
    K --> A["Kubernetes API server"]
    A --> P["Forward tunnel to selected Pod"]
    P --> S["Spring app on port 8080"]
~~~

Your workstation needs access to the API server with a valid `kubeconfig`. It does not necessarily need a direct route to Pod IPs or ClusterIPs. The forwarding session depends on the `kubectl` process and cluster connectivity; closing the terminal or losing connectivity can terminate the session.

General syntax:

~~~text
kubectl port-forward TYPE/NAME LOCAL_PORT:REMOTE_PORT
~~~

Example:

~~~powershell
kubectl -n spring-cloud-lab port-forward pod/catalog-example 18080:8080 --address 127.0.0.1
~~~

In this example, `catalog-example` is only an illustrative name and must be replaced with an actual Pod name. The browser visits `http://127.0.0.1:18080`; the Spring process inside the Pod still listens on port `8080`.

Port-forward operates at the TCP level. It does not automatically convert HTTP to HTTPS, rewrite URL paths, or inject application credentials. Protocol limits and access permissions are described in the [Kubernetes port-forward guide](https://kubernetes.io/docs/tasks/access-application-cluster/port-forward-access-application-cluster/).

## 2. Setting Up a Clear Verification Scenario

The commands in this lesson use PowerShell and assume you already have a Spring application deployed in a development cluster:

| Component | Value used in examples |
| --- | --- |
| Context | `docker-desktop`, replace with your actual cluster |
| Namespace | `spring-cloud-lab` |
| Deployment | `catalog` |
| Pod selector label | `app.kubernetes.io/name=catalog` |
| Service | `catalog`, with selector pointing to the app's Pods |
| Application HTTP port | `8080` |
| Dedicated management port | `8081` |
| Service port | `80`, named `http` |
| Ports on workstation | `18080` for application, `18081` for management |

The application needs the Web starter and Actuator to run the HTTP and health examples. Spring Cloud Kubernetes is only required for features the application actually uses, such as reading ConfigMaps via the API or `DiscoveryClient`. Port-forwarding itself does not require adding a Spring Cloud Kubernetes starter to the application.

This lesson does not assume every project already has diagnostic endpoints. Section 6 provides a small endpoint you can add in a lab profile if needed. Do not call an unimplemented path and treat HTTP 404 as a `port-forward` failure.

### 2.1. Application Port and Health Configuration

Illustrative configuration for a Spring Boot application with Actuator:

~~~yaml
spring:
  application:
    name: catalog

server:
  port: 8080

management:
  server:
    port: 8081
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      show-details: never
      probes:
        enabled: true
        add-additional-paths: true
~~~

With this configuration, the expected paths are:

| Path | Port in Pod | Purpose |
| --- | --- | --- |
| `/actuator/health` | `8081` | Aggregated health status |
| `/actuator/health/liveness` | `8081` | Liveness group |
| `/actuator/health/readiness` | `8081` | Readiness group |
| `/livez` | `8080` | Additional liveness path on main port |
| `/readyz` | `8080` | Additional readiness path on main port |

This example uses the properties described in [Spring Boot Actuator — Kubernetes Probes](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes). When applying them, verify against your project's Spring Boot version. If your project changes the base path, context path, port, or Spring Security rules, URLs and access must match the actual configuration.

If the application does not separate the management port, omit `management.server.port` and access Actuator endpoints on the main port. Do not forward a port `8081` that the application is not actually listening on.

### 2.2. Ports in the Pod Template and Service

Relevant snippet in the application's container spec:

~~~yaml
ports:
  - name: http
    containerPort: 8080
  - name: management
    containerPort: 8081
env:
  - name: POD_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
~~~

Declaring `containerPort` documents the port; it does not start an HTTP server. The application must still bind to the right port per Spring configuration.

Illustrative Service:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: spring-cloud-lab
spec:
  selector:
    app.kubernetes.io/name: catalog
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
~~~

Here, `targetPort: http` references the port named `http` in the Pod, which is `8080`. The Service declares only the application port; it does not declare the management port.

## 3. Locking Context, Namespace, and Permissions

### 3.1. Verify the Right Cluster Before Opening a Session

~~~powershell
kubectl config current-context
kubectl config get-contexts
~~~

Once you identify your development context, declare it explicitly:

~~~powershell
$kubeContext = "docker-desktop"
$namespace = "spring-cloud-lab"

kubectl --context $kubeContext -n $namespace get deployment/catalog
kubectl --context $kubeContext -n $namespace get service/catalog -o yaml
kubectl --context $kubeContext -n $namespace get pods -l app.kubernetes.io/name=catalog -o wide
~~~

Replace `docker-desktop` if your cluster has a different name. In any subsequent terminals running Kubernetes commands, declare these two variables again. PowerShell variables are not shared automatically across terminal windows.

Passing `--context` and `-n` to commands keeps your verification session independent of switching the default context in another window.

### 3.2. Distinguishing Two Kubernetes Identities

There are two independent permission flows:

| Flow | Identity | Related permissions |
| --- | --- | --- |
| Workstation opening `port-forward` | User or identity in `kubeconfig` | Read the target resource and access `pods/portforward` |
| Application calling Kubernetes API | Pod's ServiceAccount, when the app uses that identity | Read/watch the exact ConfigMaps, Secrets, Services, or EndpointSlices needed |

Being able to open a tunnel does not mean the application's ServiceAccount is allowed to read ConfigMaps. Conversely, the application being able to read a Secret does not prove your user account has `port-forward` permissions.

Check permissions for the active identity:

~~~powershell
kubectl --context $kubeContext -n $namespace auth can-i get pods
kubectl --context $kubeContext -n $namespace auth can-i list pods
kubectl --context $kubeContext -n $namespace auth can-i get services
kubectl --context $kubeContext -n $namespace auth can-i get deployments.apps
kubectl --context $kubeContext -n $namespace auth can-i create pods --subresource=portforward
kubectl --context $kubeContext -n $namespace auth can-i get pods --subresource=portforward
~~~

Checking read access on Services or Deployments corresponds to how you select the target resource in Section 4. Depending on protocol and client/server versions, check both `get` and `create` permissions on the subresource. Kubernetes added `create` permission checks for WebSocket requests on interactive subresources; do not assume `get` alone is always enough. See [Kubernetes port-forward permission check change](https://github.com/kubernetes/kubernetes/pull/134577) and [kubectl auth can-i syntax](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

If you receive `Forbidden`, inspect the exact resource, namespace, and verb in the message and update the Role/RoleBinding within your allowed scope. Do not add Secret read permissions just to resolve a tunnel-opening failure. Viewing logs or EndpointSlices, if used in later steps, also requires separate read permissions.

## 4. Choosing the Target Resource and Understanding Port Mapping

### 4.1. Target a Specific Pod for Unambiguous Identity

List Pods and enter the exact name:

~~~powershell
kubectl --context $kubeContext -n $namespace get pods -l app.kubernetes.io/name=catalog -o wide

$podName = Read-Host "Enter exact catalog Pod name to verify"
kubectl --context $kubeContext -n $namespace get pod $podName -o wide
kubectl --context $kubeContext -n $namespace wait --for=condition=Ready "pod/$podName" --timeout=120s
~~~

`wait` is useful when your goal is testing a ready instance. If you are investigating a Pod that is not Ready yet, you can still attempt `port-forward` if the Pod and process allow it, as long as you explicitly note that condition.

In terminal A:

~~~powershell
kubectl --context $kubeContext -n $namespace port-forward "pod/$podName" 18080:8080 18081:8081 --address 127.0.0.1
~~~

Expected output:

~~~text
Forwarding from 127.0.0.1:18080 -> 8080
Forwarding from 127.0.0.1:18081 -> 8081
~~~

Keep terminal A running. Use terminal B to send HTTP requests. The `Forwarding from` line indicates the listener was created; you still need to send requests to test the application behind it.

### 4.2. Target a Deployment When You Only Need One Instance for a Quick Test

~~~powershell
kubectl --context $kubeContext -n $namespace port-forward deployment/catalog 18080:8080 18081:8081 --address 127.0.0.1
~~~

`kubectl` picks one matching Pod. The session does not round-robin across replicas. When the chosen Pod terminates, you must rerun the command; do not treat this as automatic failover to another replica. Pod selection and session termination behavior are documented in the [kubectl port-forward reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_port-forward/).

When investigating a replica with drifted configuration, target a specific Pod name and check the `pod` field in the diagnostic response.

### 4.3. Target a Service and Use the Service Port

With the Service in Section 2:

~~~powershell
kubectl --context $kubeContext -n $namespace port-forward service/catalog 18080:http --address 127.0.0.1
~~~

Or:

~~~powershell
kubectl --context $kubeContext -n $namespace port-forward service/catalog 18080:80 --address 127.0.0.1
~~~

These two commands are alternatives; do not run both simultaneously on the same local port.

| Mapping component | Value |
| --- | --- |
| Port on workstation | `18080` |
| Selected port on Service | `http`, with `port: 80` |
| Target port in selected Pod | `targetPort: http`, corresponding to `8080` |

With `service/catalog`, do not replace the right-hand port with `8080` just because Spring listens on `8080`: the Service in this example has no `port: 8080`. Likewise, `18081:8081` through this Service is invalid because the Service does not declare the management port. To test management, target a Pod or Deployment as shown above.

Port-forwarding to a Service uses Service metadata to pick a Pod and map the port; it does not route requests through `ClusterIP` like an in-cluster client does. Therefore, this test does not verify Service routing, DNS, or load distribution across backends.

Services without selectors and `ExternalName` Services do not work with this Pod selection approach. That limitation is explained in [Kubernetes — Services without selectors](https://kubernetes.io/docs/concepts/services-networking/service/#services-without-selectors).

### 4.4. Using Another Local Port or Letting kubectl Pick One

If `18080` is already in use, you can change it:

~~~powershell
kubectl --context $kubeContext -n $namespace port-forward "pod/$podName" 28080:8080 --address 127.0.0.1
~~~

Or let `kubectl` pick a free local port:

~~~powershell
kubectl --context $kubeContext -n $namespace port-forward "pod/$podName" :8080 --address 127.0.0.1
~~~

Read the actual port from the output and use the matching URL. Do not leave `18080` unchanged in HTTP commands after switching the mapping.

## 5. Sending HTTP Requests and Reading the Right Signals

With the Pod session from Section 4.1 running, open terminal B:

~~~powershell
curl.exe --noproxy "*" --connect-timeout 3 --max-time 10 -i http://127.0.0.1:18081/actuator/health
curl.exe --noproxy "*" --connect-timeout 3 --max-time 10 -i http://127.0.0.1:18081/actuator/health/readiness
curl.exe --noproxy "*" --connect-timeout 3 --max-time 10 -i http://127.0.0.1:18080/readyz
~~~

On Windows, invoke `curl.exe` explicitly to avoid colliding with the PowerShell `curl` alias in some sessions. `--noproxy "*"` keeps these requests from going through a workstation HTTP proxy. Both timeout flags keep the test bounded.

An illustrative response:

~~~http
HTTP/1.1 200
Content-Type: application/vnd.spring-boot.actuator.v3+json

{"status":"UP"}
~~~

Actual HTTP headers and body may differ depending on version and configuration. What you need to verify is the HTTP status code, health payload, and the exact endpoint called.

| Result | Initial meaning |
| --- | --- |
| An HTTP response is received | An HTTP component answered through the opened tunnel |
| `200` with expected health JSON | The corresponding health endpoint reported success |
| `401` or `403` | The request hit an HTTP authentication/authorization policy |
| `404` | An HTTP server answered, but no resource matched that URL |
| `503` from a health endpoint | Inspect health details and logs; do not assume the tunnel is broken |
| Connection error, no HTTP status | Check local listener, forwarding process, and target port |

If a Pod contains a sidecar or proxy, an HTTP response might originate from that component. Verify the business payload and instance identity to be sure the request reached the intended application.

With `curl`, `-i` alone does not treat HTTP 4xx/5xx as a non-zero process exit. When you need a failure condition in an automated step, you can use:

~~~powershell
curl.exe --noproxy "*" --connect-timeout 3 --max-time 10 --silent --show-error --fail http://127.0.0.1:18081/actuator/health/readiness

if ($LASTEXITCODE -ne 0) {
    throw "HTTP readiness check failed"
}
~~~

A zero exit code from the HTTP command still does not replace inspecting the response body or business outcome. For instance, a login page returning HTTP 200 is not proof that a business endpoint succeeded.

## 6. A Small Endpoint to Identify the Pod and Loaded Configuration

A non-sensitive marker helps answer "which instance handled this request?" and "which configuration value is that instance reading?" The example below uses Spring MVC and registers only under the `lab` profile:

~~~java
package com.example.catalog;

import java.util.Map;

import org.springframework.context.annotation.Profile;
import org.springframework.core.env.Environment;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@Profile("lab")
@RestController
public class RuntimeCheckController {

    private final Environment environment;

    public RuntimeCheckController(Environment environment) {
        this.environment = environment;
    }

    @GetMapping("/api/debug/runtime")
    public Map<String, String> runtime() {
        return Map.of(
            "service", environment.getProperty(
                "spring.application.name", "catalog"),
            "pod", environment.getProperty("POD_NAME", "unknown"),
            "configRevision", environment.getProperty(
                "demo.config-revision", "unset"),
            "message", environment.getProperty(
                "demo.message", "unset")
        );
    }
}
~~~

Place the class in a component-scanned package, activate the `lab` profile in the test Pod, and ensure Spring Security permits the verifier to access it per your application's policy. When setting `SPRING_PROFILES_ACTIVE`, retain any other profiles required by the environment.

`POD_NAME` comes from the Downward API in Section 2.2. The two properties `demo.config-revision` and `demo.message` are defined by you in the configuration source being tested. Example non-sensitive data:

~~~yaml
demo:
  config-revision: cfg-001
  message: Hello from ConfigMap
~~~

These values must be loaded by the application through your chosen mechanism. Data existing inside a ConfigMap does not automatically mean Spring has loaded it into `Environment`.

If your project configures Spring Cloud Kubernetes Config to read via the API, verify the exact starter, namespace, source name, ServiceAccount permissions, and configuration import syntax for your version. The Config Data mechanism uses `spring.config.import: "kubernetes:"`; do not simply add the import while overlooking the other prerequisites. See [Spring Cloud Kubernetes — PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html).

Call the endpoint on the application port:

~~~powershell
curl.exe --noproxy "*" --connect-timeout 3 --max-time 10 -i http://127.0.0.1:18080/api/debug/runtime
~~~

Illustrative response, where the actual Pod name will differ:

~~~json
{
  "service": "catalog",
  "pod": "catalog-7b68f9894c-2whtp",
  "configRevision": "cfg-001",
  "message": "Hello from ConfigMap"
}
~~~

This endpoint code is proposed by the lesson, not a built-in Actuator or Spring Cloud Kubernetes endpoint. It reads `Environment` when handling the request. The result does not by itself prove that a previously bound bean or a resource like a connection pool has been updated accordingly.

Do not return the entire `Environment`, tokens, passwords, or Secret contents. For Secrets, prefer verifying behavior that depends on that secret, such as a lab-scoped connectivity check, and return only an appropriate status result. A verification endpoint does not need to display credentials.

## 7. Verifying Pod Health Layer by Layer

Separate three questions:

1. Is the process running and accepting connections?
2. How does the application itself report liveness/readiness?
3. How does Kubernetes record the Pod and include it in the backend set?

Observe from Kubernetes in a terminal where `$kubeContext`, `$namespace`, and `$podName` are set:

~~~powershell
kubectl --context $kubeContext -n $namespace get pod $podName -o wide
kubectl --context $kubeContext -n $namespace describe pod $podName
kubectl --context $kubeContext -n $namespace get endpointslices -l kubernetes.io/service-name=catalog -o yaml
kubectl --context $kubeContext -n $namespace logs "pod/$podName" --all-containers=true --tail=100
~~~

If the Pod has multiple containers, pass `-c` with the exact container name during targeted debugging so logs are easier to follow. Reading these resources requires corresponding permissions.

Cross-check the evidence:

| Evidence | Question it helps answer |
| --- | --- |
| Pod `Running` | The Pod has entered the running phase; insufficient to conclude endpoints are ready |
| `Ready` condition and probe events | How Kubernetes observes Pod readiness |
| `/actuator/health/readiness` | What the application's readiness group returns |
| `/readyz` on main port | Whether the additional health path on the main web server responds |
| Runtime marker | Whether the right Pod and sample config values are being read |
| EndpointSlice and endpoint conditions | Which backends the Service has and in what state |

If management runs on a separate web server, health on the management port can succeed even while the main web server is malfunctioning. That is why this lesson checks the main port as well.

The contents of the readiness group are determined by application configuration; do not assume it checks every downstream dependency automatically. Health grouping and semantics should follow the [Spring Boot health documentation](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.health).

Direct `port-forward` can reach a Pod that is not Ready as long as the Pod and process allow connections. Therefore, "reachable over localhost" and "Pod is eligible to receive Service traffic" are two observations that must be checked separately.

## 8. Using Endpoints to Verify Spring Cloud Kubernetes Features

### 8.1. ConfigMap: Verifying Effective Values

A lab workflow:

1. Identify the configuration source the application reads: API, mounted file, or environment variable.
2. Set an initial marker such as `cfg-001` and record the target Pod.
3. Call `/api/debug/runtime` and compare values against expectations.
4. Update the configuration using the lab environment's workflow.
5. Wait for or recreate Pods according to the chosen update mechanism.
6. Call again, checking both the marker and Pod name.

If configuration is provided via environment variables at container creation, do not expect a ConfigMap edit to automatically update the environment of running containers. If using mounted files, distinguish between the file changing on disk versus Spring reloading it and business objects adopting the new value.

Suppose health is `UP` while `configRevision` stays `unset`: first check property names, loaded sources, active profiles, namespace, import configuration, and logs. Trying a different local port will not fix a missing property source.

### 8.2. Secret: Verify Behavior, Do Not Print Contents

Suppose an application needs a Secret to connect to a downstream service. The expected outcome could be a business operation successfully reading a test record or a dedicated health indicator reporting the connection is up.

Do not use responses containing passwords as proof. Also distinguish:

- Whether the workstation user can open `port-forward`.
- Whether the application received the Secret via the designed mechanism.
- Whether those credentials are still accepted by the target system.

A `Forbidden` error in the application's Kubernetes client logs belongs to the API and ServiceAccount flow. An HTTP 403 you receive from an application endpoint must be investigated in the application's HTTP flow; the two errors can have completely unrelated causes.

### 8.3. DiscoveryClient: Finding an Address Does Not Mean You Can Call It

Spring Cloud Kubernetes `DiscoveryClient` can return instances or endpoints on the cluster network. See [Spring Cloud Kubernetes — DiscoveryClient](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

A Spring application running directly on a laptop might call the Kubernetes API successfully yet have no route to the Pod IPs returned by `DiscoveryClient`. Port-forwarding a single Pod does not rewrite the instance list or create routes to every Pod IP.

Therefore, clarify where the downstream-calling application runs:

- If the caller runs in-cluster, `port-forward` to the caller and call the caller endpoint that triggers the downstream call. The downstream request still originates from the caller Pod.
- If the caller runs on a laptop, use an explicitly configured local base URL for the test or a development environment with appropriate network connectivity.
- When substituting downstream with a local URL, state clearly that the test checks the call path to that URL; it does not prove `DiscoveryClient` instance selection.

### 8.4. Spring Cloud LoadBalancer: Tunnel to the Side You Want to Test

Suppose the business flow is:

~~~text
caller-service -> Spring Cloud LoadBalancer -> a catalog instance
~~~

If you `port-forward` straight to `catalog`, you land on the backend and bypass the caller's instance selection step.

To verify the caller's behavior, open a forwarding session to the caller Pod, call the caller's business endpoint, and cross-check logs or the backend marker returned. Only rely on this approach when that endpoint actually uses a load-balanced client.

Even across multiple requests, observing strict round-robin alternation across every replica is not guaranteed. Load-balancing strategy, instance list caching, retries, and healthy backend count all influence results. Inspect the actual configuration and collect evidence on the caller side.

Spring Cloud Kubernetes supports `POD` and `SERVICE` load-balancing modes, which take different call paths. Check [Spring Cloud Kubernetes — LoadBalancer](https://docs.spring.io/spring-cloud-kubernetes/reference/load-balancer.html) before setting expectations for the test. `port-forward` does not convert one mode into the other.

### 8.5. Configuration Watcher: Observing Updates on Each Instance

`port-forward` is a convenient observation channel when testing Configuration Watcher, but it does not perform the watcher's job.

A meaningful test:

1. Record the Pod UID and current configuration marker.
2. Update the lab ConfigMap with a new marker via an authorized workflow.
3. Observe watcher logs, change detection timing, and notification delivery results.
4. Call the endpoint on each Pod again to confirm the marker changed according to the mechanism the app supports.
5. Verify the feature using that configuration, while checking whether the Pod was replaced.

If you only use a single `port-forward deployment/catalog` session, you are observing one Pod. That result is insufficient to conclude all replicas updated.

Do not call the refresh endpoint manually and use that result as evidence that the watcher delivered the notification automatically. If a test requires manual refresh, record it clearly as a separate test.

The watcher requires watch configuration, access permissions, and a notification mechanism suited to the version in use. If using HTTP-based refresh, the target endpoint must be enabled and reachable by the watcher. Exposing only `health` as in the opening example does not expose `refresh`. See [Spring Cloud Kubernetes — Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

You do not need to install the watcher just to verify an application loads configuration at startup. Choose features based on the behavior you actually need to deploy and verify.

## 9. Troubleshooting by Origin

Working outward from the workstation toward the application isolates issues faster than changing multiple settings at once.

| Symptom | Check next | Appropriate remediation |
| --- | --- | --- |
| `address already in use` | Whether another process is listening on the local port | Stop the old session or pick a different local port |
| `Forbidden` when opening tunnel | `kubeconfig` identity, namespace, resource, and denied verb | Fix `port-forward` permissions within scope |
| Pod or Service not found | Context, namespace, and resource name | Re-list in the right cluster |
| Timed out waiting for Pod to run | Scheduling status, image pull, and startup | Check Pod/events before trying HTTP |
| Service lacks the requested port | `spec.ports`, port name, `port`, `targetPort` | Use the right Service port or switch to a Pod |
| `connection refused` in tunnel terminal | Whether Spring is listening on the expected port | Check startup logs, `server.port`, `management.server.port` |
| Tunnel exited after rollout | Whether the selected Pod still exists | Pick a new Pod, open a new session, and note the new identity |
| HTTP 404 | Port, path, active profile, and context path | Use a URL matching application configuration |
| HTTP 401/403 | Spring Security or HTTP proxy | Supply credentials per lab configuration |
| Management health succeeds, main API fails | Main port, main web server, and business handlers | Inspect endpoints directly on the application port |
| Runtime marker unchanged | Target Pod, configuration source, and update mechanism | Check effective configuration and refresh/rollout |
| Pod reachable directly, in-cluster client fails | DNS, Service, readiness, policies, and real network path | Test from a caller inside the cluster |

If you have permission and need to locate the process using a local port on Windows:

~~~powershell
Get-NetTCPConnection -LocalPort 18080 -State Listen -ErrorAction SilentlyContinue
~~~

Read `OwningProcess` and identify the exact process before stopping it. Avoid randomly killing Java processes to fix a port-forward port conflict.

For API server connection failures, also check VPN, proxy, and `kubeconfig` connectivity before editing application manifests. For HTTP errors that already return a status code, check the URL path and the HTTP layer that responded first.

## 10. HTTP, HTTPS, and Local Listening Scope

Using `--address 127.0.0.1` binds the example strictly to the IPv4 loopback address of the machine running `kubectl`. Using `127.0.0.1` in URLs also avoids confusion when `localhost` resolves preferentially to IPv6.

Port-forward preserves whatever protocol the target process speaks. If the application serves TLS on port `8443`, you can forward `18443:8443`, but the client must still speak HTTPS and verify the certificate against an appropriate hostname. Do not downgrade to HTTP just because access goes through localhost.

If the certificate requires a matching hostname in a lab environment, `curl` can map that hostname to loopback with `--resolve` using a trusted CA or `--cacert`. `port-forward` does not generate certificates for `127.0.0.1` and does not terminate TLS on the application's behalf.

A local listener also does not replace application endpoint security policies. Keep diagnostic endpoints scoped to the lab, return only needed observation data, and close the session once verification is complete.

## 11. Recording Evidence and Ending the Session

A verification record should contain enough detail for someone else to understand what was tested:

~~~text
Context: docker-desktop
Namespace: spring-cloud-lab
Target: pod/catalog-7b68f9894c-2whtp
Pod UID: actual-value-read-from-cluster
Forward: 127.0.0.1:18080 -> 8080; 127.0.0.1:18081 -> 8081
Observed at: execution-timestamp
Request: GET /api/debug/runtime
Observed pod: catalog-7b68f9894c-2whtp
Observed configRevision: cfg-001
Readiness: HTTP 200, status UP
Business check: test-name-and-actual-result
Scope: selected-instance, via-port-forward
~~~

The values above illustrate the record structure, not results executed on your cluster.

You can read the Pod's UID and declared images with:

~~~powershell
kubectl --context $kubeContext -n $namespace get pod $podName -o 'jsonpath={.metadata.uid}'
kubectl --context $kubeContext -n $namespace get pod $podName -o 'jsonpath={.spec.containers[*].image}'
~~~

When done, press **Ctrl+C** in each terminal running `port-forward`. Send a follow-up request with a short timeout to confirm that access path is closed. If the port still responds, check whether another forwarding session or process is still listening. Closing the tunnel does not delete Deployments, Services, Pods, or application data.

## 12. Hands-On Exercise

Run these steps in your prepared development cluster:

1. Record context, namespace, Pod name, and UID.
2. Open a forwarding session covering both Pod ports.
3. Call health, readiness, `/readyz`, and the runtime endpoint if added.
4. Match the Pod in the response against the selected Pod.
5. Stop the session, reopen via the Service using port name `http`, and explain the `18080 -> 80 -> 8080` mapping in terms of port selection.
6. Explain why management cannot currently be accessed through the Service even though the Pod has port `8081`.
7. If there are two replicas, open two sessions to the two Pods on different local ports and compare configuration markers.
8. If studying the watcher, make a lab ConfigMap change and record results from each instance per Section 8.5.
9. Stop all open `port-forward` sessions.

The exercise succeeds when you can provide the right URLs, identify which instance responded, and explain the scope of your evidence. For features requiring service-to-service traffic, add a test from an in-cluster caller to verify the network path that `port-forward` does not observe.
