# Testing port and address mappings across different manifests

## 1. Objectives and scope

In the **ServiceInstance and Ports** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson builds a test workflow to answer a core question: after changing a manifest, does the calling application receive the right address, the right port, and the right protocol?

A Service existing, a Pod being Running, or `/actuator/health` returning 200 does not prove the business call path works. You must connect the full chain of evidence:

```text
Manifest accepted by the API server
    -> Pod actually listening
    -> Service selects the right backend
    -> EndpointSlice contains the right addresses and port
    -> DiscoveryClient returns matching ServiceInstance
    -> request from caller reaches the right backend
```

This hands-on lesson focuses on DiscoveryClient, RBAC, and Pod readiness; at the end, it further distinguishes the path via Spring Cloud LoadBalancer. ConfigMap, Secret, and Configuration Watcher are not prerequisites for testing network mappings. Only introduce those components into a dedicated test case when they actually participate in changing the application's configuration.

After this lesson, you should be able to:

- Construct test data where `port` differs from `targetPort`, avoiding false passes caused by port numbers matching by coincidence.
- Cross-check each `ServiceInstance` against the exact address group and port of its EndpointSlice.
- Test single-port, multi-port, headless, and NodePort Services.
- Distinguish service discovery errors, API permission errors, network errors, and application errors.
- Wait for data convergence after changes while enforcing timeouts so test cases do not hang.

The manifests, Java snippets, and commands below are materials for learners to deploy in a test cluster; sample outputs represent expectations, not transcripts from an actual run.

## 2. Address–port contract that must be defined upfront

### 2.1. Three commonly confused port layers

Consider a Service exposing port 80 and forwarding to an application listening on 8080:

```yaml
ports:
  - name: http
    port: 80
    targetPort: 8080
    protocol: TCP
```

| Component | Meaning in Test Case | Address–Port Pair to Verify |
| --- | --- | --- |
| Application process | Open socket inside the Pod | `PodIP:8080` |
| `containerPort` | Port declaration in the Pod; port name can be referenced by `targetPort` | Does not open a process socket on its own |
| `Service.spec.ports[].port` | Service port | `ServiceDNS:80` or `ClusterIP:80` |
| `targetPort` | Target port, a number or Pod port name | Resolves to the backend port |
| `EndpointSlice.ports[].port` | Specific port bound to endpoints in that slice | 8080 in the example |
| `nodePort` | Port exposed on nodes when using NodePort | `NodeIP:nodePort` on that access path |

Kubernetes allows `port` to differ from `targetPort`; when `targetPort` is omitted, it defaults to `port`. Names in `targetPort` are matched against Pod port names. This forms the basis for designing the variations below. [Kubernetes Service documentation](https://kubernetes.io/docs/concepts/services-networking/service/).

**Testing rule:** always pair an address with the port belonging to the same call path. Both `PodIP:80` and `ClusterIP:8080` can be wrong even though each number appears legitimately in the manifest.

### 2.2. Locking down the call path under test

This lesson selects DiscoveryClient reading endpoints, with no custom component altering `ServiceInstance`. For selector-based Services in this lesson, the expectation is the resolved backend address and endpoint port, such as `PodIP:8080`.

The Service DNS path is an independent test case:

```text
Service call:  orders-named.<namespace>.svc:80 -> backend:8080
Endpoint call: ServiceInstance.host:ServiceInstance.port -> backend:8080
```

If a project uses a custom supplier, an intermediate Discovery Server, or `SERVICE` load-balancing mode, explicitly document that differing contract before comparing. Do not apply endpoint-path expectations to every client type.

Record for every test run: Kubernetes version, Spring Boot, Spring Cloud BOM, Spring Cloud Kubernetes, client type, namespace, Endpoints/EndpointSlice mode, port-selection config, and image digest. Pick compatible versions via your project BOM; never mix starters from disparate releases arbitrarily.

## 3. Designing an identifiable backend

Use an `orders-backend` application with Spring Web and Actuator. The business endpoint must identify which Pod and port handled the request; that prevents a 200 response from some other service from making the test pass falsely.

Example Java application class in the backend's own package:

```java
package lab.orders;

import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
public class OrdersApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }

    @RestController
    static class IdentityController {
        private final int port;

        IdentityController(@Value("${server.port:8080}") int port) {
            this.port = port;
        }

        @GetMapping("/demo/identity")
        Map<String, Object> identity() {
            return Map.of(
                "app", "orders-backend",
                "pod", System.getenv().getOrDefault("HOSTNAME", "unknown"),
                "port", port
            );
        }
    }
}
```

The manifest sets the business port to 8080, the management port to 9090, and enables Actuator probes. Ensure the process binds to the Pod network interface, not only `127.0.0.1`.

Expected response:

```json
{"app":"orders-backend","pod":"orders-backend-abc12-xyz34","port":8080}
```

Pod names and IPs are assigned dynamically. Tests must read them from live state rather than hardcoding sample values as constants.

## 4. Creating a Spring probe that reads DiscoveryClient and calls each instance

The probe is a separate Spring Boot application with Spring Web and `spring-cloud-starter-kubernetes-fabric8`, using BOM-managed versions. Do not embed probe code inside the backend. The example uses Java supporting `record` and `java.net.http.HttpClient`.

The probe returns discovery data and HTTP call results right from inside the Pod calling the service. This tests the probe's own network path rather than extrapolating from a developer laptop.

```java
package lab.probe;

import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;
import java.util.Set;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.client.ServiceInstance;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.cloud.client.discovery.EnableDiscoveryClient;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@SpringBootApplication
@EnableDiscoveryClient
public class ProbeApplication {
    public static void main(String[] args) {
        SpringApplication.run(ProbeApplication.class, args);
    }

    record Result(String serviceId, String host, int port, boolean secure,
                  String uri, String namespace, Integer httpStatus,
                  String body, String error) {}

    @RestController
    static class ProbeController {
        private static final Set<String> ALLOWED = Set.of(
            "orders-equal", "orders-numeric", "orders-named",
            "orders-default", "orders-multi", "orders-headless",
            "orders-nodeport"
        );
        private final DiscoveryClient discovery;
        private final HttpClient http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        ProbeController(DiscoveryClient discovery) {
            this.discovery = discovery;
        }

        @GetMapping("/lab/ready")
        String ready() {
            return "ok";
        }

        @GetMapping("/lab/instances/{serviceId}")
        List<Result> instances(@PathVariable("serviceId") String serviceId) {
            if (!ALLOWED.contains(serviceId)) {
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
            }
            return discovery.getInstances(serviceId).stream()
                .map(this::inspect)
                .toList();
        }

        private Result inspect(ServiceInstance instance) {
            Integer status = null;
            String body = null;
            String error = null;
            try {
                var target = instance.getUri().resolve("/demo/identity");
                var request = HttpRequest.newBuilder(target)
                    .timeout(Duration.ofSeconds(3))
                    .GET()
                    .build();
                var response = http.send(
                    request, HttpResponse.BodyHandlers.ofString());
                status = response.statusCode();
                body = response.body();
            }
            catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                error = "InterruptedException";
            }
            catch (Exception ex) {
                error = ex.getClass().getSimpleName();
            }
            return new Result(
                instance.getServiceId(), instance.getHost(),
                instance.getPort(), instance.isSecure(),
                instance.getUri().toString(),
                instance.getMetadata().get("k8s_namespace"),
                status, body, error
            );
        }
    }
}
```

`/lab/ready` only indicates that the probe accepts HTTP traffic; it does not prove the backend is ready or that discovery caches have converged. An empty list is still a result requiring assertions, not a default pass.

The probe allows only this lesson's service names and calls only a fixed path. Run it inside the practice namespace and reach diagnostics via port-forward; do not expose this endpoint via a public Ingress. The example keeps just a few replicas because the probe calls each instance sequentially and every request carries a timeout.

Never concatenate `"http://" + host + ":" + port` to build the URI: that breaks easily with IPv6 and ignores `isSecure()`. The probe takes the instance's URI and resolves the path onto it.

## 5. Base manifests and namespace-scoped RBAC

Prepare two images containing the backend and probe applications described above. Replace `registry.example.com/training/...:lab-1` with your actual images; in CI, pin by digest. Illustrative manifests do not build images themselves.

Save the base resources as `base.yaml` in your practice directory:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: port-mapping-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: discovery-probe
  namespace: port-mapping-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: discovery-reader
  namespace: port-mapping-lab
rules:
  - apiGroups: [""]
    resources: ["services", "endpoints", "pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: discovery-reader
  namespace: port-mapping-lab
subjects:
  - kind: ServiceAccount
    name: discovery-probe
    namespace: port-mapping-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: discovery-reader
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-backend
  namespace: port-mapping-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-backend
  template:
    metadata:
      labels:
        app: orders-backend
    spec:
      automountServiceAccountToken: false
      containers:
        - name: app
          image: registry.example.com/training/orders-backend:lab-1
          ports:
            - name: app-http
              containerPort: 8080
            - name: management
              containerPort: 9090
          env:
            - name: SERVER_PORT
              value: "8080"
            - name: MANAGEMENT_SERVER_PORT
              value: "9090"
            - name: MANAGEMENT_ENDPOINT_HEALTH_PROBES_ENABLED
              value: "true"
            - name: MANAGEMENT_ENDPOINTS_WEB_EXPOSURE_INCLUDE
              value: health
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: management
            periodSeconds: 2
            timeoutSeconds: 1
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: discovery-probe
  namespace: port-mapping-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: discovery-probe
  template:
    metadata:
      labels:
        app: discovery-probe
    spec:
      serviceAccountName: discovery-probe
      containers:
        - name: app
          image: registry.example.com/training/discovery-probe:lab-1
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SERVER_PORT
              value: "8080"
            - name: SPRING_APPLICATION_NAME
              value: discovery-probe
            - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_NAMESPACES_0
              value: port-mapping-lab
            - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_USE_ENDPOINT_SLICES
              value: "true"
            - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_INCLUDE_NOT_READY_ADDRESSES
              value: "false"
          readinessProbe:
            httpGet:
              path: /lab/ready
              port: http
            periodSeconds: 2
            timeoutSeconds: 1
```

The Role above supports a lab that may switch between the two endpoint sources. If the deployment uses only EndpointSlices and the client does not need to read Endpoints, narrow permissions to the verified actual requirement. Never grant Secret read, ConfigMap write, or cluster-wide permissions just to test discovery.

If your Spring Cloud Kubernetes version does not support the corresponding EndpointSlice setting, choose a matching version or run a dedicated Endpoints test suite. In that case, inspect `subsets[].addresses` alongside `subsets[].ports` in the same subset rather than treating slice status as proof the client read slices.

Check permissions with an operator account holding impersonation rights:

```powershell
kubectl auth can-i list services -n port-mapping-lab --as=system:serviceaccount:port-mapping-lab:discovery-probe
kubectl auth can-i watch endpointslices.discovery.k8s.io -n port-mapping-lab --as=system:serviceaccount:port-mapping-lab:discovery-probe
```

If the command is denied impersonation permission, that is a limit of the account running the command; you cannot yet conclude the probe ServiceAccount lacks permissions. Inspect the RoleBinding or ask an authorized operator to check.

## 6. Intentional Service manifest suite

Save the following Services as `services.yaml`. All select the same two backends, yet create distinct mapping paths:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-equal
  namespace: port-mapping-lab
spec:
  selector:
    app: orders-backend
  ports:
    - name: http
      port: 8080
      targetPort: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: orders-numeric
  namespace: port-mapping-lab
spec:
  selector:
    app: orders-backend
  ports:
    - name: http
      port: 80
      targetPort: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: orders-named
  namespace: port-mapping-lab
spec:
  selector:
    app: orders-backend
  ports:
    - name: http
      port: 80
      targetPort: app-http
---
apiVersion: v1
kind: Service
metadata:
  name: orders-default
  namespace: port-mapping-lab
spec:
  selector:
    app: orders-backend
  ports:
    - port: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: orders-multi
  namespace: port-mapping-lab
  labels:
    primary-port-name: business
spec:
  selector:
    app: orders-backend
  ports:
    - name: admin
      port: 90
      targetPort: management
    - name: business
      port: 80
      targetPort: app-http
---
apiVersion: v1
kind: Service
metadata:
  name: orders-headless
  namespace: port-mapping-lab
spec:
  clusterIP: None
  selector:
    app: orders-backend
  ports:
    - name: http
      port: 80
      targetPort: app-http
---
apiVersion: v1
kind: Service
metadata:
  name: orders-nodeport
  namespace: port-mapping-lab
spec:
  type: NodePort
  selector:
    app: orders-backend
  ports:
    - name: http
      port: 80
      targetPort: app-http
```

`orders-default` intentionally leaves the port unnamed and omits `targetPort`; it is a single-port Service. Multi-port Services must assign distinct names to each port.

`orders-multi` intentionally places the management port first. The `primary-port-name` label on the **Service**, with value `business`, is the Service port name; `app-http` is the Pod port name referenced by `targetPort`. The two names do not have to match.

NodePort lets the API server allocate a port, avoiding reliance on a fixed port number that might already be taken. A node-access test case, if executed, must read `spec.ports[].nodePort` after applying.

### Expected outcome matrix once the system stabilizes

| Case | Path via Service | Expected from Endpoint-Reading DiscoveryClient | Failure Mode to Catch |
| --- | --- | --- | --- |
| A — `orders-equal` | DNS:8080 | Backend IP:8080 | Baseline; cannot catch port mixups |
| B — `orders-numeric` | DNS:80 | Backend IP:8080 | Mistaking Service port 80 for Pod port |
| C — `orders-named` | DNS:80 | Backend IP:8080 | Misresolving `app-http` name |
| D — `orders-default` | DNS:8080 | Backend IP:8080 | Mishandling an unnamed single port |
| E — `orders-multi` | DNS:80 for business | Backend IP:8080 | Picking admin 9090 because it is listed first |
| F — `orders-headless` | DNS returns endpoint addresses | Backend IP:8080 | Assuming a ClusterIP always exists |
| G — `orders-nodeport` | DNS:80; node path uses nodePort | Backend IP:8080 | Putting `nodePort` into backend instance |

With a selector-based headless Service, there is no Service VIP performing port translation. When DNS returns Pod IPs, an HTTP client calling those addresses directly must use backend port 8080 in this example, not blindly use 80. Succeeding at DNS resolution alone does not verify port mapping.

## 7. Discovery port-selection rules must be tested explicitly

With multiple ports, declare intent explicitly instead of relying on list ordering:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        primary-port-name: business
```

The DiscoveryClient documentation specifies that the Service `primary-port-name` label is checked before the same-purpose application property; next come choices based on `https`/`http` names, and finally the first port. Never use that final fallback as a stable contract. [DiscoveryClient documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

Test run E can be split into three steps:

1. Keep label `primary-port-name: business` and set the app property to `admin`: verify the Service label still selects the business port.
2. Remove the label from the test manifest and keep the app property set to `business`: verify 8080 is selected.
3. Keep either the label or property selecting `business` and swap the order of the two `ports` entries: business results must remain unchanged after convergence.

Each step uses a clean input configuration and restores the baseline before the next step. If changing app configuration via environment variables, roll out the probe so the new process picks up the value; editing a ConfigMap does not update environment variables inside an existing Pod.

A nonexistent selected port name is a separate negative test case. Never build production around an accidentally observed fallback; record the exact version's behavior and fail the test whenever the intended business port is not selected.

## 8. Executing layer-by-layer verification

Run the commands below in the directory containing `base.yaml` and `services.yaml` prepared earlier, against a test cluster with appropriate permissions.

### 8.1. Verifying API acceptance and workload readiness

```powershell
kubectl apply --dry-run=server -f base.yaml
```

If the namespace does not exist yet, a server-side dry-run of all dependent resources may report the namespace as not found: dry-run does not persist the Namespace for subsequent resources to reference. Create the lab namespace first or apply the Namespace manifest, then re-run dry-run against dependent resources. Do not treat that as a port-mapping bug.

```powershell
kubectl apply -f base.yaml
kubectl apply --dry-run=server -f services.yaml
kubectl apply -f services.yaml
kubectl rollout status deployment/orders-backend -n port-mapping-lab --timeout=120s
kubectl rollout status deployment/discovery-probe -n port-mapping-lab --timeout=120s
kubectl get pods -n port-mapping-lab -o wide
kubectl get services -n port-mapping-lab -o wide
```

`--dry-run=server` checks admission and server-accepted schema; it does not open sockets or prove an app is listening on `targetPort`.

### 8.2. Reading live endpoint state

```powershell
kubectl get service orders-named -n port-mapping-lab -o yaml
kubectl get endpointslices.discovery.k8s.io -n port-mapping-lab -l kubernetes.io/service-name=orders-named -o yaml
kubectl get pods -n port-mapping-lab -l app=orders-backend -o wide
```

Read every slice belonging to the Service. Within each slice, pair `ports` with the `endpoints` of that exact slice, recording `addressType`, `addresses`, `conditions.ready`, `conditions.terminating`, and `targetRef` if present.

A named target port can resolve to different port numbers across different Pods; Kubernetes splits them into corresponding slices. Never take all IPs and cross-multiply them with all ports. [EndpointSlice documentation](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

Illustrative state example:

```text
slice A: ports = business:8080; endpoints = 10.20.1.10
slice B: ports = business:8081; endpoints = 10.20.2.11

Correct: (10.20.1.10, 8080), (10.20.2.11, 8081)
Wrong:   (10.20.1.10, 8081), (10.20.2.11, 8080)
```

### 8.3. Querying the probe and issuing requests from the probe Pod

Open a dedicated terminal and keep this running:

```powershell
kubectl port-forward deployment/discovery-probe -n port-mapping-lab 18080:8080
```

In the other terminal:

```powershell
$observed = @(Invoke-RestMethod -Uri 'http://127.0.0.1:18080/lab/instances/orders-named' -TimeoutSec 30)
$observed | Format-Table serviceId, host, port, secure, httpStatus, error
```

Port-forward is solely the channel fetching probe results. HTTP calls to `/demo/identity` are still executed by Java inside the probe Pod to each instance's URI. Port-forward succeeding does not prove the Service VIP path or a path from your personal laptop to Pod IPs works.

For the baseline HTTP cases, every row must show `port = 8080`, `secure = false`, `httpStatus = 200`, empty `error`, and a body identifying `orders-backend`.

## 9. Dynamic assertion for the named targetPort case

The PowerShell snippet below illustrates an integration check: it fetches live endpoints, queries the probe, validates the address–port set, and verifies backend identity. Run it once rollouts finish, no Pods are terminating, and no concurrent manifest edits are occurring.

This check is scoped to single-port `orders-named`, `publishNotReadyAddresses` disabled, non-terminating Pods, and IPv4 addresses. Variants for IPv6, multiple ports, or active rollouts must extend endpoint selection accordingly.

```powershell
function Assert-OrdersNamedMapping {
    $sliceJson = kubectl get endpointslices.discovery.k8s.io `
        -n port-mapping-lab `
        -l kubernetes.io/service-name=orders-named -o json
    if ($LASTEXITCODE -ne 0) {
        throw 'Failed to read EndpointSlice'
    }
    $slices = $sliceJson | ConvertFrom-Json
    $expected = @{}

    foreach ($slice in $slices.items) {
        if ($slice.addressType -ne 'IPv4') {
            throw 'Baseline case only verifies IPv4'
        }
        $ports = @($slice.ports | Where-Object {
            $_.name -eq 'http' -and $_.protocol -eq 'TCP'
        })
        if ($ports.Count -ne 1) {
            throw 'Did not find exactly one http/TCP endpoint port'
        }
        if ([int]$ports[0].port -ne 8080) {
            throw 'Endpoint port does not match 8080 contract'
        }
        foreach ($endpoint in $slice.endpoints) {
            if ($endpoint.conditions.terminating -eq $true) {
                throw 'Snapshot still contains terminating endpoint'
            }
            if ($endpoint.conditions.ready -ne $true) {
                continue
            }
            if (-not $endpoint.targetRef.name) {
                throw 'Selector-based case requires Pod targetRef'
            }
            foreach ($address in $endpoint.addresses) {
                $key = '{0}|{1}' -f $address, $ports[0].port
                $expected[$key] = $endpoint.targetRef.name
            }
        }
    }
    if ($expected.Count -ne 2) {
        throw 'Baseline case requires exactly two Ready backends'
    }

    $instances = @(Invoke-RestMethod `
        -Uri 'http://127.0.0.1:18080/lab/instances/orders-named' `
        -TimeoutSec 30)
    if ($instances.Count -eq 0) {
        throw 'Discovery returned an empty list'
    }
    $actual = @{}
    foreach ($instance in $instances) {
        $key = '{0}|{1}' -f $instance.host, $instance.port
        if (-not $expected.ContainsKey($key)) {
            throw "Instance outside valid endpoint set: $key"
        }
        if ($instance.serviceId -ne 'orders-named' -or
            $instance.namespace -ne 'port-mapping-lab') {
            throw 'Wrong serviceId or namespace'
        }
        if ($instance.secure -ne $false -or
            ([uri]$instance.uri).Scheme -ne 'http') {
            throw 'Wrong protocol for HTTP case'
        }
        if ($instance.error -or $instance.httpStatus -ne 200) {
            throw "Backend call failed: $key"
        }
        $identity = $instance.body | ConvertFrom-Json
        if ($identity.app -ne 'orders-backend' -or
            [int]$identity.port -ne 8080 -or
            $identity.pod -ne $expected[$key]) {
            throw "Response from wrong backend: $key"
        }
        $actual[$key] = $true
    }
    if ($actual.Count -ne $expected.Count) {
        throw 'Discovery is missing Ready endpoints'
    }
}

$deadline = [DateTime]::UtcNow.AddSeconds(60)
$lastFailure = 'No passing snapshot yet'
$stablePasses = 0
while ([DateTime]::UtcNow -lt $deadline) {
    try {
        Assert-OrdersNamedMapping
        $stablePasses++
        if ($stablePasses -ge 2) { break }
    }
    catch {
        $stablePasses = 0
        $lastFailure = $_.Exception.Message
    }
    Start-Sleep -Seconds 2
}
if ($stablePasses -lt 2) {
    throw "Did not converge within 60 seconds: $lastFailure"
}
'PASS: two consecutive snapshots match endpoint and business responses'
```

On each iteration, the script re-reads both expectations from the API and probe results. Set comparison avoids depending on return order and deduplicates address–port pairs when an endpoint appears across multiple slices. If a test specifically aims to detect duplicate instances, add a row-count assertion matching your client's contract.

Two consecutive snapshots provide a practical stability criterion for the lab without creating an atomic transaction between the API server and discovery cache. In CI with continuous rollouts, lock the mutation phase or detect snapshot drift and retry within limits. If probe requests hang, `Invoke-RestMethod` timeouts can push actual runtime slightly past the deadline; set an overall timeout on the CI job.

Generalize the function to other cases with explicit parameters for service, port name, port number, and backend count. Never weaken assertions to just `Count > 0` to make a test green.

## 10. Negative cases the test suite must prove it catches

Change only one factor per run in the practice namespace and restore the baseline manifest before running the next case.

### 10.1. Wrong numeric targetPort

Change `orders-numeric.targetPort` from 8080 to 8088 while the backend still listens on 8080.

- The manifest may still be accepted by the API server.
- The slice may contain port 8088 because that is what was declared.
- Readiness on the management port may still succeed.
- The business-port assertion must fail; requests to 8088 must also fail if nothing listens there.

If a test only compares instances against the slice, both can reflect the same wrong manifest and still match each other. Therefore, keep both the 8080 business contract and the application-response assertion.

### 10.2. Wrong target port name

Change `orders-named.targetPort` to `app-htpt`.

Inspect EndpointSlices after convergence to see whether that name resolved. The test must not report PASS when two valid business backends are missing. Do not hardcode a single exception message across all client/controller versions.

Unlike this case, a multi-port Service declaring duplicate port names may be rejected immediately by the API server. Distinguish manifest validation errors from runtime resolution errors.

### 10.3. Non-matching selector

Change the Service selector to a label carried by no Pods. After convergence, the eligible backend list must be empty and the positive test must fail clearly. Verify selectors and labels before altering RBAC permissions.

### 10.4. Selecting the management port by mistake

Set `primary-port-name: admin` on `orders-multi`. Selecting the management endpoint can lead to port 9090.

`/actuator/health` on 9090 may return 200, yet `/demo/identity` is not a business endpoint on that port. The test must detect that the port is not 8080 or that the identity response fails. This is why you never use a health endpoint as the final assertion for business routing.

### 10.5. Pod Running yet not Ready

In a Deployment copy dedicated to this test case, point the readiness probe to a nonexistent path. Wait for Ready status to change, then inspect slices and discovery. Under this lesson's policy of taking only Ready endpoints, after convergence that Pod must not be treated as a valid serving backend.

Do not set `publishNotReadyAddresses: true` or enable `include-not-ready-addresses` to force a positive test to pass. If the goal is specifically to test those two options, create a separate test case and explicitly document the altered readiness contract. Especially with `publishNotReadyAddresses`, serving readiness cannot be inferred from the published ready flag alone.

### 10.6. Missing RBAC or blocked by NetworkPolicy

| Situation | Data to Inspect | Appropriate Conclusion |
| --- | --- | --- |
| Logs show 403 listing/watching Service or EndpointSlice | ServiceAccount, Role, RoleBinding, and resource/API group | Discovery permission error; mapping cannot be evaluated yet |
| Instance is right yet HTTP times out | NetworkPolicy, CNI, routes, listening port | Valid discovery does not guarantee network reachability |
| HTTP connection refused | Backend's actual socket, bind address, and port | Do not immediately blame broken DNS |
| HTTP 404 | Request path and selected port | May have hit the management port or another app |
| HTTP 200 with wrong identity | Body, `targetRef`, selector labels | Request reached the wrong backend |

RBAC grants access to the Kubernetes API; it does not grant permission to send traffic between two Pods. Conversely, allowing network traffic does not substitute for permission to read discovery resources.

## 11. Testing a rollout when the same port name has different numbers

This case has higher diagnostic discrimination than simply reordering ports.

1. Keep old Pods with port named `app-http` on 8080.
2. Deploy a new backend revision: process listens on 8081 and `containerPort` named `app-http` is also 8081; keep management readiness on 9090.
3. During the window when both revisions are Ready, read all slices for `orders-named`.
4. Verify each instance address is paired with the exact port number of the endpoint group containing that address.
5. Call `/demo/identity` on each instance and verify the returned `port` and `pod` match the expected group.
6. Once the rollout completes, wait for old endpoints to drain and require all valid backends to use 8081.

This case applies to Services with `targetPort: app-http`. Services hardcoding 8080 such as `orders-numeric` do not update automatically with the revision. If running the full matrix during a port migration, specify upfront whether those cases are expected to fail or update in lockstep; do not mislabel that as a discovery regression.

Never assume instance count always equals `replicas` during a rollout: there can be surge Pods, unready Pods, or terminating Pods. Keep the two-backend assertion for steady-state baseline; use an eligible-endpoint snapshot as the expectation during transition tests.

## 12. HTTPS, IPv6, and manifests beyond the baseline

### 12.1. Right scheme alone is not enough for TLS to succeed

To test TLS, you need a backend with TLS actually enabled, the right truststore, and a certificate matching the called address. The port name `https`, the `secured` label, or secure detection rules only tell the client which scheme to pick; they do not configure TLS on the server.

A useful negative case is marking an HTTP port as secure: the URI may switch to HTTPS, yet the TLS handshake must fail. Never switch the probe to trust-all just to make results green. When calling Pod IPs, a certificate valid only for Service DNS can fail hostname verification; that is a design issue to solve, not a reason to disable certificate verification.

### 12.2. Dual-stack and IPv6

Never hardcode IPv4 regexes for all environments. Extend slice parsing by `addressType`, verify which address family the caller supports, and use a proper URI parser. For IPv6, URIs require the form `http://[ipv6-address]:8080/...`; `getHost()` and the URI string cannot be compared as identical raw strings.

A dual-stack Pod can contribute multiple addresses. Therefore, counting addresses is not always equal to counting Pods; count expectations must follow the contract of your test run and client.

### 12.3. Selectorless Services and ExternalName

A selectorless Service does not automatically populate backends from this lesson's Pods. If testing that type, create an EndpointSlice intentionally, attach the right Service label, and verify the data source discovery reads. Never copy random Pod IPs into production and treat that as dynamic registration.

ExternalName belongs to a different contract: `host` can be an external DNS name, and including this Service type in discovery depends on client support options. Tests must verify DNS and connectivity from inside the Pod rather than asserting `host` belongs to the namespace's Pod IP set. [ExternalName scope in DiscoveryClient](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

## 13. Separating Spring Cloud LoadBalancer assertions

With Spring Cloud Kubernetes LoadBalancer, `POD` mode uses DiscoveryClient; `SERVICE` mode builds targets from the Service name and selects the Service port. Port selection on the `SERVICE` path has its own property `spring.cloud.kubernetes.loadbalancer.port-name`. Do not assume the discovery port-selection label controls every load-balancing path. [LoadBalancer documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/load-balancer.html).

Example choosing the `SERVICE` path for a multi-port Service:

```yaml
spring:
  cloud:
    kubernetes:
      loadbalancer:
        mode: SERVICE
        port-name: business
```

The expected target for `orders-multi` under this configuration is the Service name in the namespace and Service port 80; the cluster domain must match your actual cluster configuration. With `POD`/discovery mode, the baseline verifies the 8080 endpoints.

If the application uses a `@LoadBalanced` client, add a business request through that exact client and verify identity in the response. The probe succeeding on direct endpoint calls only confirms the endpoint path; it does not prove a WebClient, RestClient, or Feign client has the right load-balancing wiring, scheme, and configuration.

If the requirement is merely calling `orders-named` through stable Service DNS, Kubernetes handles it without the application discovering individual Pods. Only use DiscoveryClient or client-side load balancing when there is a concrete requirement for instance lists, metadata, or backend selection policies.

## 14. Completion criteria and handover evidence

A mapping test run passes when complete evidence exists for the chosen call path:

- The manifest is valid and post-admission live state matches the test input.
- Pods are ready, the process listens on the right business port, and the Service selects the right backends.
- Expectations are derived per endpoint group with matching namespace, port, and status; IPs from one slice are never crossed with ports from another slice.
- After a bounded convergence window, the instance set matches eligible endpoints and the right protocol.
- Requests from the caller to every target under test return the expected status code, `app`, Pod, and port.
- Negative cases fail assertions at the expected root-cause layer; after restoration, the baseline passes again.

Test reports should record the case ID, versions, port-selection configuration, endpoint source, image digest, Service/EndpointSlice/Pod snapshots, probe output, timestamp, and conclusion. Never record just "curl succeeded", and never store ServiceAccount tokens or Secret contents in test evidence.

Illustrative result entry showing expectations, not an executed run:

```text
C — named targetPort
Service: orders-named, namespace: port-mapping-lab
Service port: 80, targetPort: app-http
Resolved backend: <dynamic Pod IP>:8080
Assertion: exact Ready endpoint set, HTTP 200, identity matches Pod
Conclusion: PASS only after observing and verifying all conditions above
```

When changing configuration via ConfigMap or Secret, prove the application received the new revision before testing mappings. If Configuration Watcher is active, observe the refresh event and application state separately; a refresh notification alone does not prove the listening socket changed ports. For listening-port changes, plan a restart/rollout according to the application's actual capabilities and re-run the same test contract.
