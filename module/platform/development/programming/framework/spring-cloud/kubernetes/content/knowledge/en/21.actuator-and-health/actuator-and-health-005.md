# Relationship Between Application Health and API Server Reachability

In the **Actuator and Health** chapter of the **SPRING_CLOUD_KUBERNETES** module, it is important to separate two questions: whether the application can serve business requests, and whether the application process can perform a specific operation against the Kubernetes API server. The two answers can differ.

An order service can still process requests when the API server is temporarily unreachable if configuration has already been loaded, business connections remain healthy, and existing discovery data is still usable. Conversely, a controller that must create Kubernetes resources for every request will be directly impacted. That dependency relationship determines how Actuator, liveness, readiness, and alerting should be designed.

## 1. Objectives and Practice Conditions

After this lesson, you can:

- Explain why losing API server connectivity does not mean the JVM is broken or all business processing stops.
- Distinguish liveness, readiness, aggregated health, and Kubernetes API reachability signals.
- Identify the impact on DiscoveryClient, Spring Cloud LoadBalancer, ConfigMap, Secret, and Configuration Watcher.
- Design probes that avoid mass restarts when a shared dependency has an outage.
- Distinguish network, TLS, authentication, and RBAC errors using a well-scoped read check.
- Decide whether to enable or disable the Kubernetes health contributor based on real deployment needs.

The configuration examples follow the Actuator conventions of **Spring Boot 3.5.x**, combined with **Spring Cloud Kubernetes 3.3.x** within a compatible version set managed by the Spring Cloud BOM. This serves as a reference baseline for the examples, not a project upgrade mandate. If using another release line, cross-check its documentation before copying configuration.

The practice application needs Actuator and the Kubernetes integration you are using. The `kubectl` commands assume a `health-lab` namespace, an `orders` Deployment, and an `orders-sa` ServiceAccount. Substitute names from your own lab environment.

## 2. Two Communication Paths That Can Fail Independently

The API server provides the interface to read, write, and watch Kubernetes resources. It belongs to the control plane. Business HTTP traffic between services flows over separate network paths; the API server does not typically sit in the middle of each business request. Component roles are described in [Kubernetes Components](https://kubernetes.io/docs/concepts/overview/components/).

~~~mermaid
flowchart LR
    User["User"] --> Entry["Ingress / Gateway / Service"]
    Entry --> App["Spring Boot Application"]
    App --> Business["Database / business services"]

    Kubelet["kubelet on node"] -->|"HTTP probe"| Actuator["Actuator in application"]
    App -->|"config read / discovery / watch"| API["Kubernetes API server"]
    Watcher["Configuration Watcher"] -->|"watch changes"| API
    Watcher -->|"notify update"| App
~~~

From that separation follows an important scenario: the API server is disrupted, yet running Pods still answer HTTP traffic over established network paths. This is a possibility to verify in your specific architecture, not a guarantee that the entire cluster continues operating normally.

During a control plane disruption, status updates, endpoint set updates, scheduling new Pods, or delivering new configuration may stall or slow down. If CNI, DNS, nodes, or databases also fail simultaneously, the blast radius widens. Thus, claiming "when the API server fails, the application is unaffected" is also too absolute.

One key detail: kubelet issues container HTTP probes from the node. A probe does not need to call the Kubernetes API server merely to send HTTP to the application. However, if the health handler itself calls the API server, you have placed that dependency into the probe path. Propagating readiness status and updating routing through the control plane also incurs latency; do not assume readiness changes are observed instantaneously by every component during a control plane incident.

## 3. Health Is a Set of Signals, Not a Single Variable

Treat application health as independent dimensions:

| Dimension | Question | Appropriate Evidence |
| --- | --- | --- |
| Liveness | Is the process in a state that needs a restart to recover? | Internal state, ability of the process to make progress |
| Readiness | Should this instance receive more business traffic? | Readiness state and essential business conditions |
| API server connectivity | From this location, which Kubernetes operation just succeeded or failed? | API call outcome with defined timeout, identity, and resource |
| Data freshness | Are active configuration or discovery data still valid? | Last successful sync time, config version, watch status |
| Business quality | Can users complete operations within acceptable latency and accuracy? | Error rates, latency, representative transaction checks |

For instance, a Pod can simultaneously show **liveness UP**, **readiness UP**, **Kubernetes API read failing**, and **orders still processing successfully**. That makes sense when existing cached/loaded data suffices to serve.

Another Pod might read the API server successfully yet fail readiness because mandatory configuration is missing or initialization has not finished. Good API connectivity does not prove the application is ready.

## 4. Interpreting the Kubernetes Health Contributor Correctly

Spring Cloud Kubernetes provides a Kubernetes health contributor, typically appearing as `kubernetes` in Actuator when auto-configuration conditions are met. Documentation describes fields such as Pod name, IP, namespace, ServiceAccount, node, and a flag indicating whether the app runs inside or outside Kubernetes. You can disable this contributor via `management.health.kubernetes.enabled=false`. See [Spring Cloud Kubernetes 3.3 Pod Health Indicator](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/pod-health-indicator.html).

Avoid interpreting it beyond that scope:

- Having Pod metadata does not prove all `get`, `list`, and `watch` operations are authorized.
- Reading a Pod successfully does not prove reading Secrets or watching EndpointSlices succeeds.
- A health result does not by itself prove DiscoveryClient data or business configuration is fresh.
- Do not assume every health endpoint call performs a fresh network request to the API server. To conclude that, inspect the implementation, client, and version in use.

During an investigation, name the exact failing contributor. The Kubernetes health contributor, DiscoveryClient health, and a custom API-server check indicator are distinct signals; do not lump them all together as "Kubernetes is down".

The following JSON example merely illustrates how signals might be aggregated; it does not describe a mandatory output of built-in contributors:

~~~json
{
  "status": "DOWN",
  "components": {
    "livenessState": {
      "status": "UP"
    },
    "readinessState": {
      "status": "UP"
    },
    "kubernetesApiAccess": {
      "status": "DOWN"
    }
  }
}
~~~

Here, `kubernetesApiAccess` is an illustrative name for a custom contributor. It is not a default bean present in every Spring Cloud Kubernetes application.

## 5. API Server Dependency Level Determines Impact

Before adding an API server check to readiness, trace the path of a business request.

| How the App Uses Kubernetes | When API Server Access Is Disrupted | What to Observe |
| --- | --- | --- |
| Config loaded and held in memory | Can continue processing with current config | How long that config remains valid and safe |
| ConfigMap or Secret injected via env vars | Values in running process do not change automatically | How new config is rolled out and restart needs |
| Config mounted as files | Reading existing files does not call the API on every read | Volume updates and whether the app re-reads files |
| DiscoveryClient fetches Kubernetes data | Initial sync or subsequent updates may be impacted | Specific client, sync state, and remaining usable data |
| Spring Cloud LoadBalancer uses discovery instances | Target selection depends on the list provided by the supplier | Whether valid targets remain or only stale addresses |
| Calling services via DNS/ClusterIP | App typically does not call API server per request | DNS, Service network path, and endpoint updates |
| Configuration Watcher watches ConfigMap/Secret | Change notifications may arrive late or not at all | Last successful sync and recovery mechanism |
| Request handling must create or modify Kubernetes resources | That business operation may fail immediately | Timeouts, permissions, idempotency, and error responses |

The rows above analyze scenarios rather than asserting that every client shares the same caching or retry mechanism. Spring Cloud Kubernetes' DiscoveryClient has distinct implementations and sync behaviors; see [DiscoveryClient for Kubernetes 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html). DNS, ClusterIP, and endpoint sets also play distinct roles as described in [Kubernetes Service](https://kubernetes.io/docs/concepts/services-networking/service/).

Separate **startup** from **post-startup operation**. A running Pod can rely on already loaded configuration and discovery data. A new Pod may fail to load that same data and never become ready. Consequently, restarting a healthy running Pod during an API server outage can destroy working capacity that was still serving.

Configuration Watcher can also run as a separate component. The watcher losing API access does not mean business HTTP paths in every Pod lose health simultaneously. Watcher signals should be observed on the watcher itself and tied to the impact "not receiving new configuration".

## 6. Distinguishing Aggregated Endpoint, Liveness, and Readiness

Spring Boot provides health groups intended for probes:

| Common Endpoint | Purpose | Impact When Wired to a Probe |
| --- | --- | --- |
| `/actuator/health` | Aggregates selected contributors | Depends on which probe you point to this endpoint |
| `/actuator/health/liveness` | Evaluates liveness | Repeated liveness failures can restart the container |
| `/actuator/health/readiness` | Evaluates readiness | Unready instances are removed from normal Service targets |
| `/actuator/health/platform` | Optional user-configured group | Diagnostic only unless attached to a probe |

By Spring Boot defaults, `DOWN` and `OUT_OF_SERVICE` map to HTTP 503, whereas `UNKNOWN` does not map to an HTTP error by default. When customizing mappings, verify actual behavior. Spring Boot does not automatically include external dependency checks in liveness and readiness; see [Spring Boot 3.5 Actuator Endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html).

A common pitfall is pointing both liveness and readiness to `/actuator/health`. When an API-server-dependent contributor flips aggregated health to `DOWN`, kubelet can restart an application that is still serving properly.

Probe evaluation loops, failure thresholds, and how startup probes defer the other probes are documented in [Kubernetes Configure Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

## 7. Sample Configuration: Keeping Probes Properly Scoped

This example targets an `orders` service where the API server is not a direct dependency of individual business requests. The Kubernetes contributor is present and enabled in the deployment environment.

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health"
  endpoint:
    health:
      show-details: never
      probes:
        enabled: true
        add-additional-paths: true
      group:
        liveness:
          include:
            - livenessState
        readiness:
          include:
            - readinessState
        platform:
          include:
            - kubernetes
  health:
    kubernetes:
      enabled: true
~~~

Meaning of these choices:

- Liveness uses only `livenessState`.
- Readiness uses `readinessState`. If other essential business conditions exist, the application must add or update corresponding state; this configuration does not auto-detect every business fault.
- The `platform` group observes the `kubernetes` contributor separately.
- `add-additional-paths` provides `/livez` and `/readyz` on the main application port.
- `show-details: never` keeps responses free of internal details. For internal diagnostics, you can choose another detail policy with appropriate access controls.

If the `kubernetes` contributor is not created, a `platform` group referencing it can cause group membership validation to fail. Use this group only when the contributor is actually present. If you disable the Kubernetes contributor, also remove or update any group referencing it.

Disabling the contributor is an option when the application does not need that signal:

~~~yaml
management:
  health:
    kubernetes:
      enabled: false
~~~

This is an **alternative configuration**, not something to combine verbatim with the `platform` group above. Disabling the contributor does not fix RBAC errors, restore networking, or disable discovery, config, or watch features that the application still uses.

If you add a custom indicator named `kubernetesApiAccess`, the diagnostic group can select it. Do not reference that name in `include` before the corresponding bean exists.

## 8. Binding Probes to the Actual Serving Port

This is the `spec.template.spec` fragment of a Deployment, not a complete manifest. The application listens on port 8080 and has the additional paths enabled from the previous section.

~~~yaml
serviceAccountName: orders-sa
containers:
  - name: orders
    image: example.invalid/orders:lab
    ports:
      - name: http
        containerPort: 8080
    env:
      - name: POD_NAME
        valueFrom:
          fieldRef:
            fieldPath: metadata.name
    startupProbe:
      httpGet:
        path: /livez
        port: http
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 24
    livenessProbe:
      httpGet:
        path: /livez
        port: http
      periodSeconds: 10
      timeoutSeconds: 2
      failureThreshold: 3
    readinessProbe:
      httpGet:
        path: /readyz
        port: http
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 3
      successThreshold: 1
~~~

Replace the illustrative image with a real image. The startup probe has an approximate 120-second budget under these parameters; this is a lab value and should be tuned against real application startup measurements. A startup probe targeting liveness does not confirm business initialization steps finished; readiness must still hold back traffic until the application is ready.

When Actuator runs on a dedicated management port, probing only that port can miss failures on the business port. Additional paths on the main port test closer to the application's HTTP intake path. With custom Spring Security, ensure kubelet can hit the exact probe paths without logging in.

Even a succeeding HTTP probe does not replace testing a representative business transaction.

## 9. When Should API Reachability Affect Readiness?

Include an API server dependency in readiness only when there is a clear reason tied to the instance's ability to serve.

A sound decision should answer:

1. Which business requests strictly require the Kubernetes API?
2. When the API fails, does the application have a fallback or valid cached data to continue with?
3. Is there a maximum staleness limit for older data?
4. Is pulling the entire instance from traffic appropriate if only one feature group is affected?
5. If all replicas lose connectivity simultaneously, can the system still return controlled errors or serve remaining features?

Two illustrative policies:

| Application | Policy When API Server Temporarily Fails |
| --- | --- |
| Catalog lookup service with valid loaded config | Keep readiness if business requests still meet requirements; alert on sync loss |
| Environment provisioning API where every valid request must create Kubernetes resources | Consider failing readiness when unable to serve; keep liveness independent |

If only provisioning is impaired in a multi-API application, rejecting just that feature can be more accurate than pulling the whole Pod from the Service. Base the decision on the service contract.

For sensitive configuration, stale data is not necessarily safe indefinitely. For instance, an expired access policy might require stopping related operations even though the JVM stays healthy. That is a business condition, not merely "did the API connection succeed".

Do not put the API server into liveness simply because it is important: restarting the process does not fix a down external dependency.

## 10. "Cannot Reach API" Needs Classification

Reachability has multiple layers. A good test records caller location, identity, resource, verb, namespace, timestamp, and timeout bounds.

| Symptom | What Is Known | Direction to Investigate |
| --- | --- | --- |
| Cannot resolve API server hostname | Connection using that name has not started | DNS, resolver config, endpoint name |
| TCP timeout or connection refused | No valid API response received for this request | Network path, egress, firewall, proxy, endpoint |
| TLS certificate error | TLS trust establishment failed | CA, hostname, certificates, and system clock |
| HTTP 401 | Request rejected during authentication | Token, audience, expiration, and client config |
| HTTP 403 | Server responded denying authorization for request | Effective identity, Role, RoleBinding, and scope |
| HTTP 404 | Requested endpoint or resource does not exist per response | Resource name, namespace, API version |
| HTTP 429 | Requests are being rate-limited | Call rate, concurrency, retries, and load |
| HTTP 5xx | Server or intermediary returned a server-side error | Logs, latency, and control plane health |

A `403` proves an HTTP response came back for that request; it proves the network is not severed. At the same time, do not assume a `403` always came from the intended ServiceAccount: verify whether the client sent a token or was authenticated as another identity.

`kubectl` working from an admin workstation does not prove a Pod can reach the API either. The two locations may use different network paths, CAs, proxies, tokens, and permissions.

## 11. RBAC Example for a Pod Read Check

Suppose diagnostics need to read a Pod object in namespace `health-lab`, and ServiceAccount `orders-sa` already exists. Permissions for that illustrative operation can be described as:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-diagnostic-reader
  namespace: health-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-pod-diagnostic-reader
  namespace: health-lab
subjects:
  - kind: ServiceAccount
    name: orders-sa
    namespace: health-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-diagnostic-reader
~~~

This Role permits `get` on Pods in the namespace, not `list` or `watch`. This grants permission for the **Pod read test** in this lesson, not the full permission set for every Spring Cloud Kubernetes feature. If you need name-level restriction, you can use `resourceNames`; Deployment Pod names change across rollouts, so account for that name lifecycle.

Discovery may require permissions on Service, Endpoints, or EndpointSlice depending on configuration. Reading ConfigMaps, reading Secrets, and watching changes require their corresponding permissions. Do not grant Secret permissions just to make a Pod check turn `UP`. How resources and verbs are expressed is specified in [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

From an admin workstation with impersonation privileges, verify each operation separately:

~~~bash
kubectl auth can-i get pods \
  --namespace health-lab \
  --as system:serviceaccount:health-lab:orders-sa

kubectl auth can-i list services \
  --namespace health-lab \
  --as system:serviceaccount:health-lab:orders-sa

kubectl auth can-i watch endpointslices.discovery.k8s.io \
  --namespace health-lab \
  --as system:serviceaccount:health-lab:orders-sa
~~~

This checks authorization, not network connectivity from the Pod. If the caller is not allowed to impersonate, the command error does not by itself prove the ServiceAccount lacks permissions. Furthermore, effective permissions can come from other RoleBindings; do not infer total permissions from a single manifest.

## 12. Testing an Operation from Inside the Container

The test below is for a shell inside the application container that has `curl` and a POSIX shell. It assumes the ServiceAccount token is mounted at the standard path, alongside the `POD_NAME` variable from the Downward API as in the Deployment snippet.

Run manually only in a lab or when diagnostics are authorized. Do not enable shell tracing `set -x`, as that can leak the token.

~~~bash
sa_dir=/var/run/secrets/kubernetes.io/serviceaccount
namespace="$(cat "$sa_dir/namespace")"
api_server=https://kubernetes.default.svc

printf 'Authorization: Bearer %s\n' "$(cat "$sa_dir/token")" |
  curl --silent --show-error \
    --connect-timeout 1 \
    --max-time 3 \
    --cacert "$sa_dir/ca.crt" \
    --header @- \
    --output /dev/null \
    --write-out 'HTTP=%{http_code} total=%{time_total}s\n' \
    "$api_server/api/v1/namespaces/$namespace/pods/$POD_NAME"
~~~

The header is passed via stdin so the token is not printed to the screen. Do not add `-k` to skip certificate verification and treat the result as proof that the real client is configured properly.

How to interpret:

- `200`: this specific Pod read succeeded from this location and identity at the time of testing.
- `403`: inspect the actual token, namespace, and `get pods` permission.
- `404`: inspect `POD_NAME`, namespace, and whether the Pod exists.
- TLS error or timeout: inspect `curl`'s error message and exit code; `HTTP=000` is not an HTTP status code returned by the API server.

The command omits `--fail` so you can observe HTTP error codes; therefore, do not rely solely on `curl`'s zero exit code to conclude the API returned `2xx`. When `automountServiceAccountToken: false` is set, the token path may not exist; that is a deployment condition to address, not proof the API server is down.

If the container lacks a shell or `curl`, use an approved diagnostic tool. A separate diagnostic Pod does not automatically share the same identity or network policy as the application Pod.

## 13. If You Need a Custom API Check Indicator

Avoid having each synchronous HTTP probe call the API server and wait up to timeout. With many replicas, that both slows probes down and adds load to a shared dependency.

One workable design is:

~~~text
Background task with bounded concurrency:
  perform a small read operation matching granted permissions
  set connect timeout and maximum total duration
  store last result, lastAttemptAt, lastSuccessAt, and error type
  space retries with backoff and jitter on failure

HealthIndicator:
  read the stored result
  evaluate whether the result is stale according to policy
  return quickly without opening a new network request
~~~

This is a recommended design for custom code, not a claim that built-in contributors follow this exact algorithm.

Three conditions must be clarified:

1. How is "no initial result yet" represented, and is traffic allowed meanwhile?
2. After how long does an old successful result stop proving serving capability?
3. Do connectivity loss and expired data affect readiness identically, or do they need two separate policies?

If you use `UNKNOWN` for the "not yet checked" state, remember its default HTTP mapping is not 503. To make it block readiness, define an explicit status policy and HTTP mapping, then verify the endpoint response.

As an example of probe load counting only probe calls: 200 replicas, two probes every 10 seconds, each probe calling the API once generates roughly `200 × 2 / 10 = 40` requests per second. That figure grows further with retries, scrapers, or manual checks. Reducing synchronous calls usually helps more than raising timeouts.

Numbers like a 15-second check interval or a 60-second data expiration are purely illustrative design parameters. Choose them according to business requirements, load, and measured recovery times.

## 14. Hands-On Exercise: Demonstrating Two Signals Can Diverge

The goal is to observe the application continuing to serve while a Kubernetes operation is denied, and then observe recovery. Perform RBAC changes or network fault injection only in a lab environment you control.

### Step 1: Record the Baseline State

Observe a representative business request, `/livez`, `/readyz`, and the container's restart count. If you have a `platform` group, record its result too. Run the Pod read check from inside the container for independent evidence.

You can inspect the endpoints from an admin workstation via port-forward:

~~~bash
kubectl -n health-lab port-forward deployment/orders 18080:8080
~~~

In another terminal:

~~~bash
curl --include http://127.0.0.1:18080/livez
curl --include http://127.0.0.1:18080/readyz
curl --include http://127.0.0.1:18080/actuator/health/platform
~~~

Port-forwarding relies on the control plane administrative path. It fits testing ServiceAccount RBAC; during a real control plane outage, port-forward failing does not prove the business port also failed. In that case, an independent observation path is needed.

### Step 2: Introduce a Controlled RBAC Error

In the lab, revoke only the Pod read permission required by the test from the ServiceAccount. Save the configuration beforehand so you can restore it. Do not modify a Role shared with other workloads.

Confirm the read returns `403`; if it still returns `200`, check other bindings before concluding. Repeat the business request, liveness, and readiness checks.

Under the `orders` architecture described, the expectations are:

| Signal | Expectation |
| --- | --- |
| Pod read via ServiceAccount | `403` if no other permission source remains |
| `/livez` | Still succeeds if the process has no internal error |
| `/readyz` | Still succeeds if the app keeps accepting traffic and business flows do not need that permission |
| Representative business request | Continues succeeding under the lesson's assumptions |
| Built-in Kubernetes contributor | Record actual output; do not assume it always flips state immediately |
| Restart count | Does not increase due to an isolated authorization error |

If the Kubernetes contributor remains `UP`, that does not contradict the `403` from the direct read check. The two measurements may differ in scope and capture time. That is why you should not treat "Kubernetes health" as blanket proof of every access permission.

### Step 3: Restore and Observe

Restore the original permissions, confirm the read check succeeds again, and verify business traffic. For active discovery or watcher usage, observe resynchronization separately; one successful Pod read does not prove the watch recovered.

Once you understand RBAC failures, you can run an API connection-blocking test in an isolated lab. That is a different fault class. API target IP, CNI, Service DNAT, and NetworkPolicy enforcement affect the outcome; do not copy an arbitrary egress rule and assume you isolated the API server cleanly.

Your lab record should capture timestamp, fault type, HTTP response of each probe, business request outcome, and restart count delta. Never record tokens or Secret contents.

## 15. Conclusions to Avoid in Operations

| Hasty Conclusion | More Accurate Interpretation |
| --- | --- |
| "Aggregated health is DOWN, must restart immediately" | Identify the failing contributor and check whether restarting fixes its root cause |
| "API server is unreachable, all Pods are dead" | Check control plane, business network, and running processes separately |
| "API server is UP, app is definitely ready" | Verify startup initialization, configuration, and business conditions |
| "Reading a Pod worked so RBAC is complete" | Verify each resource, verb, and namespace required by enabled features |
| "Watch lost connection but health is UP so data is fresh" | Check last successful sync time and stale-data acceptance bounds |
| "Disabling the health contributor fixed the API error" | That only alters the observation signal; the access issue remains |
| "Increasing timeout makes probes more reliable" | Long timeouts tie up resources and delay probe responses |

A sound health policy connects a **signal** to an **action likely to recover it properly**. Liveness is for conditions where restarting the instance can help; readiness reflects ability to receive traffic; API diagnostics reflect specific operations and evidence freshness. With Spring Cloud Kubernetes, enable only the features you truly need, grant tightly scoped permissions, and let a dependency govern probes only when the business contract requires it.
