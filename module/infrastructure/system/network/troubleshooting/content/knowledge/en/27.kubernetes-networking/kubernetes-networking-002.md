# Check That the Application Is Listening Inside the Pod Before Checking the Service

## 1. Scenario: Service Fails, but the Pod Only Listens on Localhost

An API application in namespace `shop` has Service `orders`. Clients report `http://orders.shop.svc:80/healthz` is unreachable; the operations team is about to modify CoreDNS, restart `kube-proxy`, or recreate the Service. However, when inspecting the destination Pod:

~~~text
Pod status: Running
Pod IP: 10.40.2.21
Service port: 80
Service targetPort: 8080

Inside target Pod:
  ss -lnt
  LISTEN 0 128 127.0.0.1:8080 0.0.0.0:*

  curl http://127.0.0.1:8080/healthz
  HTTP 200

  curl http://10.40.2.21:8080/healthz
  Failed to connect
~~~

The app **does have a listening socket**, but it only binds `127.0.0.1` inside the Pod's network namespace. Services normally forward traffic to **PodIP:targetPort**; packets destined for `10.40.2.21:8080` are not automatically delivered to a socket bound only to loopback. Editing selectors or DNS **will not fix a bind error**.

Conversely, if `PodIP:8080` already works from another client Pod while `Service:80` fails, then inspecting the Service, EndpointSlice, and data plane is well-founded.

This lesson belongs to the **Kubernetes** chapter of the **NETWORK_TROUBLESHOOTING** module. The goal is to practice checking DNS, IP, routing, TCP, TLS, and HTTP in order and using logs/captures to isolate faults, **without changing configuration by guesswork**.

### After This Lesson, You Will Be Able To

1. Distinguish Pod `Running`, container `running`, process alive, socket `LISTEN`, readiness, and HTTP response.
2. Find the **right Pod/replica/container**, and confirm whether TCP/UDP sockets bind on `127.0.0.1`, `0.0.0.0`, Pod IP, `::1`, or `::`.
3. Test **localhost inside the Pod → PodIP from the Pod → PodIP from a client Pod → Service** to locate the failing boundary.
4. Use `kubectl get`, `describe`, `logs`, `exec`, `ss`, `curl`, and debug containers with proper authorization.
5. Understand `containerPort`, `Service.spec.ports[].port`, numeric/named `targetPort`, selector, EndpointSlice, and endpoint readiness.
6. Distinguish an unlistening application from CNI/NetworkPolicy, service mesh, kube-proxy/eBPF, DNS, Ingress/Gateway, TLS, and gRPC issues.
7. Form hypotheses, run controls, report evidence, and propose changes with approval and rollback.

> **Safety:** `shop`, `orders`, `10.40.2.21`, and `cluster.local` are illustrative only; cluster domains may differ. Run commands only on authorized clusters/namespaces. Do not delete or restart Pods/Services, edit NetworkPolicy, enable privileged debug containers, or install tools into production images on your own. Pcaps, logs, and YAML can expose secrets or internal addresses: collect minimally and redact before sharing.

## 2. Path Model: The Final Destination Must Have an Application Socket

~~~mermaid
flowchart LR
    A["Client Pod"] --> D["DNS orders.shop.svc"]
    D --> S["ClusterIP 10.96.30.12:80"]
    S --> L["Service data plane<br/>kube-proxy or eBPF"]
    L --> P["Pod IP 10.40.2.21:8080"]
    P --> B["App LISTEN<br/>0.0.0.0:8080"]
~~~

This diagram illustrates a **common ClusterIP TCP case**, not every implementation. A Headless Service may return Pod IPs; CNI/service mesh may add or alter hops. Regardless of the path, there must be a server capable of accepting traffic **on the corresponding address, port, and protocol**.

### 2.1. Six Levels of Evidence

| Observation | Confirms | **Does Not** Prove |
| --- | --- | --- |
| Pod `phase=Running` | Pod has had containers created in its lifecycle | App is currently healthy and listening |
| Container `state.running` | Container's main process is running | App has bound the right port |
| `ps` shows process | Process existed at check time | Socket is open or HTTP handler responds |
| `ss -lnt` shows `127.0.0.1:8080` | TCP listening on Pod loopback | External Pod clients can reach PodIP:8080 |
| `ss -lnt` shows `0.0.0.0:8080` | IPv4 wildcard listener in Pod netns | CNI, TLS, HTTP, Service are all healthy |
| Client Pod gets HTTP 200 from `PodIP:8080` | Direct Pod path and tested HTTP endpoint work | DNS/selector/Service and all replicas are healthy |

**`containerPort: 8080` does not open a TCP listener.** That field only describes the port in the Pod spec and may be used for named `targetPort`/probes. A kernel socket exists only when an **actual process** calls bind/listen.

### 2.2. Four Boundaries for Isolation

~~~text
A. Target Pod -> 127.0.0.1:8080/healthz
B. Target Pod -> 10.40.2.21:8080/healthz
C. Client Pod -> 10.40.2.21:8080/healthz
D. Client Pod -> orders.shop.svc:80/healthz
~~~

- **A** checks loopback and basic socket/app behavior.
- **B** checks whether the app accepts traffic on the Pod IP **from the same netns**.
- **C** adds CNI/inter-Pod routing, source identity, and network policy.
- **D** adds Service DNS name, selector/EndpointSlice, port translation, and Service dataplane.

Match the **protocol, HTTP Host, path, TLS SNI, source namespace, and IPv4/IPv6 family**; these tests are not strictly equivalent if a proxy/sidecar is present.

## 3. Before Inspecting the Pod: Identify the Right Workload, Replica, and Timestamp

### 3.1. Record Symptoms and Scope

~~~text
Time/timezone; cluster/kubectl context, namespace:
App/Service FQDN, URL path, HTTP method, port, TCP/UDP:
Actual client Pod, source namespace/node/IP:
Target Deployment/StatefulSet, Pod name/UID/IP/node:
Replica count, which Pod fails, any rollout/restart:
Error: NXDOMAIN, refused, timeout, TLS alert, 503, gRPC deadline:
Probes, sidecar/service mesh, NetworkPolicy, IPv4/IPv6:
Recent changes, evidence, and execution permissions:
~~~

A Service load-balancing across three Pods can fail intermittently because **just one replica bound the wrong address**. Do not pick a healthy Pod at random and assume all remaining replicas are configured identically.

### 3.2. Read Pod Status and Logs for the Right Container

~~~bash
kubectl get pods -n shop -l app=orders -o wide
kubectl get deployment -n shop orders
kubectl describe pod -n shop orders-abc123

# Actual container names
kubectl get pod -n shop orders-abc123 \
  -o jsonpath='{.spec.containers[*].name}{"\n"}'

# Collect logs from the right app container with window and limit
kubectl logs -n shop orders-abc123 -c app \
  --since=20m --tail=200 --timestamps

# Only when container restarted and previous logs still exist
kubectl logs -n shop orders-abc123 -c app \
  --previous --tail=200 --timestamps
~~~

Label `app=orders` and the Pod name are illustrative. A real Pod may have containers such as `app`, `envoy`, `metrics`, init, or other sidecars. Specify the exact `-c app` name instead of accidentally reading proxy logs. If a Pod disappears and is recreated, its **Pod UID and IP change** even when the workload name looks similar.

### 3.3. Read Instance, Status, and restartCount

~~~bash
kubectl get pod -n shop orders-abc123 \
  -o jsonpath='{.metadata.uid}{"\n"}{.status.phase}{"\n"}{.status.podIP}{"\n"}{.spec.nodeName}{"\n"}{.status.startTime}{"\n"}'

kubectl get pod -n shop orders-abc123 \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" ready="}{.ready}{" restarts="}{.restartCount}{" state="}{.state}{"\n"}{end}'
~~~

`Running` does not guarantee the listener has bound. `CrashLoopBackOff` is a common waiting reason when an app exits/restarts repeatedly, not an indication the app is ready. `Ready=True` is evaluated by Kubernetes from probes/gates and **does not prove every HTTP path or targetPort is right**. If status changes while running commands, record **timestamp + Pod UID** and recheck.

### 3.4. Check Configuration Info Without Treating It as Runtime Truth

~~~bash
# Read the right workload; may contain internal metadata; do not paste into public tickets
kubectl get deployment -n shop orders -o yaml

# containerPorts declared in Pod spec
kubectl get pod -n shop orders-abc123 \
  -o jsonpath='{range .spec.containers[*]}{.name}{": "}{range .ports[*]}{.name}{"="}{.containerPort}{" "}{end}{"\n"}{end}'
~~~

A config listing `containerPort: 8080`, `PORT=8080`, or `HTTP_BIND_ADDR=0.0.0.0` is only **configuration intent**. The process might use a different CLI flag, an outdated ConfigMap, a wrong environment binding, or fail at startup. Verify **logs and actual sockets**.

## 4. Did the Container Process Start and Bind Successfully?

### 4.1. Read Startup Errors Before Suspecting the Service

~~~text
Listening on 127.0.0.1:8080
Bind failed: address already in use
Cannot assign requested address
Configuration loaded: PORT=9090
Startup waiting for database migration
Application process exited with code 1
~~~

Interpretation: the app may be listening on localhost, hitting a port conflict, binding a nonexistent Pod IP, using the wrong port, still waiting on a migration, crashing/OOMing, or failing to load config. **With no TCP listener at the time of failure**, the Service cannot create one for it.

If logs printed `Listening` but the process restarted immediately afterward, an `ss` snapshot might miss it; check container `restartCount`, `lastState`, and `--previous` logs. If the container was killed by a startup/liveness probe, inspect Events to understand the sequence **process start → probe fail → restart**.

### 4.2. Ports Metadata Does Not Create a Socket

~~~yaml
containers:
  - name: app
    image: registry.example.test/orders:v1
    ports:
      - name: http
        containerPort: 8080
        protocol: TCP
~~~

`containerPort` is not normally required for an app to listen on TCP, and Kubernetes does not open the port automatically. It **does matter** when a named Service `targetPort: http` or a named probe port needs to look up `http` in the Pod spec. Still, declaring the right port **does not guarantee the process binds properly**.

### 4.3. Process Sharing and Multiple Containers in a Pod

Containers in a normal Pod share the **network namespace and Pod IP**, so a sidecar can listen on a port in the same namespace as the app—or even occupy the port the app needs to bind. Containers do not share the PID namespace by default; `ss -p` may not show the process owner due to visibility or permissions. **Do not assume a socket belongs to the app just from seeing the port**; check app/sidecar logs and actual PID/runtime ownership.

For a `hostNetwork: true` Pod, the network namespace may be the **node network namespace**, where port collisions and loopback semantics differ from a normal Pod. Check the Pod spec before interpreting `0.0.0.0:8080` or testing from the host.

## 5. Verify Sockets with ss and Check Bind Address

### 5.1. Run Commands Inside the Right Pod and Container

~~~bash
# Run only when the container has ss and RBAC allows exec
kubectl exec -n shop orders-abc123 -c app -- ss -lntp
kubectl exec -n shop orders-abc123 -c app -- ss -lnup
kubectl exec -n shop orders-abc123 -c app -- ss -ntoi state established
~~~

`ss -lntp` lists TCP listeners, `ss -lnup` inspects UDP sockets, and `ss -ntoi` shows TCP connections if present. `-p` may omit PIDs when processes reside in another PID namespace or lack privileges, yet the **socket entry still appears**.

### 5.2. Read the Local Address Correctly

| Local Address:Port in Pod | Meaning | Consequence for Testing |
| --- | --- | --- |
| `127.0.0.1:8080` | IPv4 loopback | Pod localhost may work, PodIP may be refused |
| `0.0.0.0:8080` | IPv4 wildcard **within netns** | Can accept on Pod IPv4 if policy/route allow |
| `10.40.2.21:8080` | Bound specifically to Pod IPv4 | Only that address; IP may change after restart |
| `[::1]:8080` | IPv6 loopback | IPv4 loopback is not served automatically |
| `[::]:8080` | IPv6 wildcard | Dual-stack IPv4 depends on `IPV6_V6ONLY`/socket behavior |
| `0.0.0.0:9090` | Listening on port 9090 | Service targetPort 8080 will fail without an 8080 listener |

`0.0.0.0` in a listener **does not mean public Internet exposure**; it is the IPv4 wildcard inside that namespace. UDP **has no TCP LISTEN/handshake**; to diagnose QUIC, DNS, or UDP apps, inspect UDP binds and protocol-appropriate traffic/responses.

### 5.3. Symptom Interpretation Table

| Observation | Hypothesis | Next Check |
| --- | --- | --- |
| App port absent | Not started, process crashed, wrong container/Pod | Events, logs, restartCount, container command |
| Only `127.0.0.1:8080` | Loopback bind | Compare curl localhost vs. Pod IP |
| Listening on port 9090 | Runtime config differs from spec | Log actual port; check targetPort when moving to Service |
| Listening on `[::]` but IPv4 fails | IPv6-only or stack config | Test IPv6/IPv4 separately, check socket options |
| Sidecar listens on app port | Port collision or proxy | Sidecar and app logs, process ownership |
| Socket LISTEN but HTTP 503 | Handler/app dependencies/backend issue | App trace, HTTP path/Host, readiness |
| LISTEN disappears every minute | Process restart or dynamic binding | Logs `--previous`, readiness/liveness, timeline |

**Do not conclude "no listener" from `ss: not found`.** A `scratch`/distroless image may lack a shell, `ss`, or `curl` while the app is serving normally.

## 6. The A → B → C → D Tests: Narrowing Scope from Pod to Service

### 6.1. A: localhost Inside Target Pod

~~~bash
kubectl exec -n shop orders-abc123 -c app -- \
  curl -sv --connect-timeout 2 --max-time 5 \
  http://127.0.0.1:8080/healthz
~~~

HTTP 200 here proves the handler responds **over Pod loopback**. It does not prove reachability to Pod IP or Service. `curl -v` can print sensitive headers; use a non-sensitive health path and redact output before sharing.

If `wget` is available instead of `curl`:

~~~bash
kubectl exec -n shop orders-abc123 -c app -- \
  wget -S -O - http://127.0.0.1:8080/healthz
~~~

BusyBox `wget`/`curl` options vary by version; a missing binary is not a network failure.

### 6.2. B: Pod IP from Within the Target Pod

~~~bash
kubectl exec -n shop orders-abc123 -c app -- \
  curl -sv --connect-timeout 2 --max-time 5 \
  http://10.40.2.21:8080/healthz
~~~

A OK, B refused, and `ss` showing only `127.0.0.1` is strong evidence of a **bind address mismatch**. A OK / B fail can also happen due to sidecar redirection or IPv6 family mismatch, so verify socket/proxy behavior. B OK only proves the **local PodIP path**; it does not automatically prove inter-Pod connectivity.

### 6.3. C: Pod IP from an Authorized Peer Client Pod

~~~bash
# diag-client is an existing, authorized Pod; do not spin up a new Pod unapproved
kubectl exec -n shop diag-client -- \
  curl -sv --connect-timeout 2 --max-time 5 \
  http://10.40.2.21:8080/healthz
~~~

B OK, C timeout suggests **CNI/inter-Pod routing, NetworkPolicy, host firewall, source identity, or sidecar**. Record client namespace, Pod IP, node, target UID, and same-node vs. cross-node. A client Pod on the same node can follow a different path from one on another node. Do not test from a client with special allow policies and generalize to all Pods.

### 6.4. D: Service FQDN from the Client Pod

Only after app/Pod IP have been verified:

~~~bash
kubectl exec -n shop diag-client -- \
  curl -sv --connect-timeout 2 --max-time 5 \
  http://orders.shop.svc:80/healthz
~~~

If C succeeds against **all relevant Pods** while D fails, move to Service selector/EndpointSlice/targetPort/data plane, or DNS if the hostname fails to resolve. If both C and D fail, there is no reason yet to modify CoreDNS first.

### 6.5. Combining A–D into a Hypothesis Map

| A localhost | B PodIP local | C PodIP peer | D Service | Investigate First |
| --- | --- | --- | --- | --- |
| Fail | Fail | Fail | Fail | Process/socket/port/scheme/app |
| OK | Fail | Fail | Fail | Loopback bind, IPv4/IPv6, local proxy |
| OK | OK | Fail | Fail | CNI, policy, inter-Pod routing |
| OK | OK | OK | Fail | DNS, selector, EndpointSlice, targetPort, VIP |
| OK | OK | OK | OK | Basic path healthy; test business logic/TLS/HTTP |
| Results vary per replica | Varies | Varies | Intermittent | Replica drift, rollout/readiness, or LB |

This table is a guide only: keep **HTTP method/path, Host/SNI, protocol, IP family, timing, and source identity** consistent when comparing. HTTP 404 is not a TCP connect error; 401 can be authentication rather than networking.

## 7. Protocol and Addressing: TCP LISTEN Does Not Equal HTTP OK

### 7.1. HTTP/HTTPS: Scheme and Virtual Host

An app may only accept HTTPS on 8443; testing `http://PodIP:8443` can fail even though the TCP socket is listening. If the app requires an HTTP Host of `orders.shop.svc`, GET by Pod IP may return 404 unlike a real request. Use the right **scheme, Host header, SNI, and CA**. Do not use `curl -k` skipping certificate validation as a production pass criterion.

### 7.2. gRPC

gRPC over HTTP/2 normally has no GET `/healthz` unless explicitly implemented. An HTTP/1.1 curl returning 404/415 does not prove the gRPC listener is dead. When authorized and tools exist, use the gRPC health protocol or `grpcurl` with the right TLS mode and service name. gRPC `DeadlineExceeded` can also come from flow control, server queuing, or sidecar retries; inspect traces/request IDs.

### 7.3. UDP/QUIC

A workload using UDP/443 has no TCP LISTEN socket. Use `ss -lnu` and test datagrams/responses with a UDP/QUIC-capable client. Check `Service.spec.ports[].protocol`; a TCP/443 Service port does not forward UDP/443. Do not use TCP `Test-NetConnection` to conclude QUIC works.

### 7.4. IPv4/IPv6

Dual-stack Pods can have `status.podIPs`; Services have `ipFamilies`/`clusterIPs`. `127.0.0.1` is IPv4 loopback, `::1` is IPv6 loopback. `[::]` may be IPv6-only or also accept IPv4-mapped connections depending on socket flags and OS. Separate A/AAAA, Pod IPv4/IPv6, network policies, routes, and listeners; IPv4 results do not automatically represent IPv6.

## 8. Readiness, Liveness, and Startup Probes Do Not Replace a Socket Check

### 8.1. Each Probe Serves a Different Decision

- **Startup probe:** if configured, gives the app extra initialization time before liveness/readiness take effect per kubelet behavior. Prolonged failure can trigger restarts depending on thresholds.
- **Liveness probe:** failing enough times can trigger container restarts; intended to detect unrecoverable processes, not to substitute for all dependency checks.
- **Readiness probe:** reflects whether the Pod is ready to receive traffic per the configured check; readiness failure **normally** removes the Pod from ready Service endpoints, though exceptions exist such as `publishNotReadyAddresses` or special proxy/headless mechanics.
- **Pod Ready condition:** depends on container readiness and can depend on other **readiness gates**; does not guarantee all user-facing paths return 200.

### 8.2. Example: Probe on Right Port, Wrong Bind

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
  namespace: shop
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      containers:
        - name: app
          image: registry.example.test/orders:v1
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
~~~

This is an **example for reading and analysis**, not a recommendation to apply. Kubelet HTTP probes usually target the **Pod IP**, unlike running `curl 127.0.0.1` inside the container. If the app binds only loopback while the HTTP readiness probe uses Pod IP, the probe can fail even when `curl localhost` returns 200.

Do not change `readinessProbe` `httpGet` to `exec: curl localhost` just to make the Pod Ready while the Service still cannot reach `PodIP:8080`. That **masks the bind bug** and can cause an unserviceable endpoint to be selected.

### 8.3. Probe Succeeds While Business Logic Still Fails

A `tcpSocket` readiness probe only verifies TCP can connect on the checked port—it does not prove the HTTP path, gRPC service, DB dependency, or real client TLS handshake works. An HTTP `/ready` probe can return 200 while `/orders` returns 503 due to a downstream database; therefore, test the **same protocol/Host/SNI/path** reported in the ticket.

If readiness uses HTTP on port 9000 (admin) while the Service routes to port 8080 (app), `Ready=True` **does not prove a listener on port 8080 exists**. That requires `ss` and a separate `PodIP:8080` test.

### 8.4. Inspect Events Before Adjusting Thresholds

~~~bash
kubectl describe pod -n shop orders-abc123
kubectl get pod -n shop orders-abc123 -o yaml
kubectl logs -n shop orders-abc123 -c app --previous --tail=100
~~~

Look for `Unhealthy`, `Readiness probe failed`, `Liveness probe failed`, `Back-off restarting failed container`, `OOMKilled`, startup failures, and event timestamps. Event history can expire past retention; **seeing no event does not prove a probe never failed**. If the Pod UID changed after a rollout, inspect the right instance.

### 8.5. Cases Where Readiness Differs from Endpoint Readiness

For a selector-based Service, the controller normally reflects Pod readiness into the EndpointSlice `ready` condition. However, check `serving` and `terminating` during graceful shutdown, and note that Services with `publishNotReadyAddresses` alter endpoint handling. Never simply count `Running` Pods as active traffic-serving endpoints.

## 9. How to Debug When the Image Has No Shell or ss

### 9.1. Do Not Install Tools into a Running App Image

Distroless and scratch images may lack `/bin/sh`, `curl`, `ss`, or `ping`. Messages like:

~~~text
exec: "ss": executable file not found
exec: "/bin/sh": stat /bin/sh: no such file or directory
~~~

are **missing user-space tool errors**, not proof that Pod networking is broken. Do not rebuild/deploy a production container just to add `tcpdump` during an incident.

### 9.2. Ephemeral Debug Container: Use Only with Authorization

One option in clusters supporting ephemeral containers and appropriate RBAC:

~~~bash
# Has impact: creates an ephemeral container in the Pod; run only after approval
kubectl debug -n shop -it orders-abc123 \
  --image=registry.example.test/approved-netdiag:stable \
  --target=app -- /bin/sh
~~~

`approved-netdiag` is a placeholder for an organization-approved image, not something guaranteed to exist. `kubectl debug` **modifies the Pod spec under `ephemeralContainers`**, so it is not strictly read-only. A debug container shares the Pod network namespace and can run `ss` to view sockets, but **does not guarantee PID namespace sharing**: `--target`/PID visibility depends on the runtime, Kubernetes version, and capabilities. It also has its own filesystem and environment, so `curl`, DNS, or TLS trust stores in the debug image may differ from the app.

Do not enable `--privileged`, `--copy-to`, or host PID/network flags outside process to bypass policy. If permissions are insufficient, document the blocker and rely on app logs, probe results, authorized client Pods, and CNI telemetry.

### 9.3. Diagnostic Client Pod: Preserve Source Identity

If the cluster already has an approved diagnostic Pod, use `kubectl exec` in it to test `PodIP:port`. However, Kubernetes NetworkPolicy can allow or deny by **namespaceSelector/podSelector**; testing from a `diag-client` Pod without matching labels, service account, or node placement may take a different path from the real app client.

A stronger test is **from the failing client Pod itself**, if tools and permissions exist, or from an approved debug container inside **the same client Pod network namespace**. Avoid creating a privileged "allow-all" Pod and claiming the production client path is healthy.

### 9.4. Do Not nsenter into a Node Without Authorization

Node-level `nsenter`, CNI maps, eBPF traces, or host network packet captures may require root/capabilities. Application operators do not always have node access; the first choice is `kubectl get/describe/logs` and RBAC-permitted in-Pod tests. If node veth measurement is truly required, engage an authorized cluster owner; **do not deploy a privileged DaemonSet just to test**.

## 10. Port-Forward Is a Useful Test but Very Easy to Misinterpret

### 10.1. Port-Forwarding a Pod to Check the HTTP Handler

~~~bash
# Creates a local path via kubectl/apiserver/kubelet; run only with permission
kubectl port-forward -n shop pod/orders-abc123 18080:8080

# From another terminal, call the local port on the operator machine
curl -sv --max-time 5 http://127.0.0.1:18080/healthz
~~~

`kubectl port-forward` traverses control-plane/kubelet streaming, not the normal **client Pod → ClusterIP → PodIP** path. Depending on kubelet/runtime, port-forward may connect to **loopback inside the Pod netns**, so it **can succeed when the app only binds `127.0.0.1`**, even while `PodIP:8080` from a peer Pod fails.

**Therefore, successful Pod port-forward does not prove that the Service, PodIP reachability, CNI, or production NetworkPolicy are working.**

### 10.2. Port-Forwarding a Service Also Does Not Test the Full Service Dataplane

~~~bash
kubectl port-forward -n shop service/orders 18080:80
~~~

`kubectl` may **select a Pod by Service selector** and forward the port to the target Pod rather than sending a normal request through the ClusterIP/LB dataplane. For selectorless Services or special setups, port-forward may not even be supported. Success does not verify kube-proxy/eBPF VIP rules, CoreDNS, or production client connectivity.

Port-forward also tests **only a single Pod**. With multiple replicas, one success does not validate the remaining endpoints. You still need tests C and D from a client Pod to differentiate.

### 10.3. Clearly Document Scope and Limitations

A report should state:

~~~text
Pod port-forward -> HTTP 200:
  Confirms app can respond via kubelet-forwarded path to selected Pod.

Direct PodIP from application client Pod -> timeout:
  Indicates direct Pod network path/policy or address bind issue.
  Service dataplane was NOT validated by port-forward result.
~~~

Do not expose port-forward publicly with `--address 0.0.0.0` without authorization; default to local loopback appropriate for testing. Port-forwarding can bypass controls that real application traffic must traverse, so never treat it as a long-term workaround.

## 11. Move to the Service **After** the Pod Is Proven Reachable

### 11.1. Checkpoint Before Moving to the Service Step

Shift focus only after recording:

- Target Pod **exact UID/replica**, process running, socket listening on the right address/port/protocol;
- Tests A/B show the app serves over loopback and Pod IP;
- Test C from an **appropriate client Pod** to PodIP:targetPort succeeds, or if C fails, investigate the CNI/NetworkPolicy path first;
- Health check and request/Host/TLS semantics match;
- Timestamped evidence: logs, `ss`, Pod IP, target port, source Pod.

An app listening only on loopback **is not fixed by changing `Service.port`**. An app that has not started because of a DB migration **is not fixed by recreating the ClusterIP**.

### 11.2. Read Service Configuration Read-Only

~~~bash
kubectl get service -n shop orders -o wide
kubectl describe service -n shop orders
kubectl get service -n shop orders -o yaml
~~~

Record:

~~~text
Service type: ClusterIP / NodePort / LoadBalancer / ExternalName / headless?
Namespace/name:
ClusterIP(s), ipFamilies, ipFamilyPolicy:
spec.selector (if any):
spec.ports: name, port, protocol, targetPort, nodePort (if any):
sessionAffinity, internalTrafficPolicy/externalTrafficPolicy:
publishNotReadyAddresses (if any):
Events and managed components:
~~~

Not every Service has a selector: a **selectorless** Service can have manually managed EndpointSlices and is not necessarily broken. `ExternalName` is a DNS alias that does not use Service endpoints like a standard ClusterIP; `clusterIP: None` (headless) handles discovery differently.

### 11.3. Separate Three Port Concepts

| Concept | Example | Role |
| --- | --- | --- |
| **Application listener** | App `0.0.0.0:8080` | Process actually binding/listening inside Pod netns |
| **Service `port`** | `port: 80` | Port clients call on the Service VIP/DNS |
| **Service `targetPort`** | `targetPort: 8080` | Destination port on endpoint Pod after Service translation |
| **`containerPort`** | `containerPort: 8080` | Pod metadata, used to identify named targetPort/probes |
| **NodePort** | e.g. `nodePort: 32080` | Port allocated for external NodePort path, not the app bind port |

If the app listens on `9090` while Service `targetPort` is `8080`, that is a **port mismatch**; do not change `Service.port: 80` to `9090` just to "make all numbers match" if the client contract expects 80. Fix the `targetPort` corresponding to the app, check all replicas, and deploy with approval.

## 12. Service Selector and EndpointSlice: Is the Pod Selected?

### 12.1. Service Selector Relies on Pod Labels

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: shop
spec:
  selector:
    app: orders
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
~~~

This selector looks for Pods in namespace `shop` with label `app=orders`. A Service can exist and hold a valid ClusterIP even while **selecting zero Pods** because the Deployment template labels changed to `app=orders-v2`.

~~~bash
kubectl get service -n shop orders \
  -o jsonpath='{.spec.selector}{"\n"}'

kubectl get pods -n shop -l app=orders --show-labels -o wide

kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=orders -o wide
~~~

Use the Service's actual label selector; `app=orders` in this example does not substitute for a multi-key Service selector. `kubectl get pods -l` only filters by labels and does not by itself show Pod readiness or listening ports.

### 12.2. EndpointSlice Is the Key Source for Inspecting Endpoints

~~~bash
# Read-only, inspect records with port/IP/conditions
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=orders -o yaml
~~~

Across relevant EndpointSlices, inspect `ports[].name`, `ports[].protocol`, `ports[].port`, `endpoints[].addresses`, `conditions.ready/serving/terminating`, `targetRef`, `nodeName`, and `zone` if present. A Service can have **multiple EndpointSlices**; check all of them before concluding.

Being **listed** as an endpoint does not guarantee `ready=true` or that the actual listener works. An EndpointSlice listing `10.40.2.21:8080` can still point to a Pod bound to loopback. The controller updates EndpointSlices based on Pod readiness/labels and may exhibit short lag after a rollout; compare Pod UID and timestamps.

### 12.3. Why Might Pods Be Ready Yet the Service Has No Suitable Endpoint?

Possible reasons:

- Service selector differs from Pod labels;
- Service and Pods are in **different namespaces** (standard selectors match Pods in the same namespace);
- Pod is `terminating`, unready, or held by a readiness gate;
- Service `targetPort` **is a name not present in the Pod spec** or the port name mismatches;
- EndpointSlice controller had not synced yet at that exact moment;
- Selectorless Service with separately managed EndpointSlices, or headless/ExternalName specifics.

Do not manually create an EndpointSlice to mask a broken selector unless the Service is **intentionally selectorless** and has an endpoint lifecycle owner. Kubernetes controllers may overwrite or reconcile the metadata.

### 12.4. Ready, Serving, and Terminating: Read the Full Context

An EndpointSlice can report these conditions:

- `ready`: indicates the endpoint is ready for normal traffic in most configurations;
- `serving`: reflects that the endpoint can still serve in some termination cases;
- `terminating`: endpoint is in the process of terminating.

Do not equate `ready=false` with "the process is dead": the Pod may still be handling existing connections while shutting down. Conversely, `publishNotReadyAddresses` changes how endpoint readiness is handled. Read the **full Service spec and endpoint conditions**, especially when errors occur only during rollouts.

## 13. Numeric targetPort, Named targetPort, and Per-Replica Port Drift

### 13.1. Numeric targetPort

~~~yaml
spec:
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
~~~

Clients call Service `:80`; the Service data plane forwards to endpoint Pod `:8080`. **The app must listen on Pod IP:8080** with the matching transport protocol. Changing `containerPort: 8080` in the spec will not fix an app actually listening on 9090.

### 13.2. Named targetPort

~~~yaml
# Service
spec:
  selector:
    app: orders
  ports:
    - name: web
      port: 80
      targetPort: http
      protocol: TCP
~~~

~~~yaml
# Container in Pod
ports:
  - name: http
    containerPort: 8080
    protocol: TCP
~~~

`targetPort: http` requires a port named `http` to be declared in the Pod. Kubernetes can resolve a named `targetPort` per Pod—for example v1 workload on port 8080, v2 on port 9090—**provided the declarations and app bindings match**. A typo like `targetPort: htttp` will not open a listener and prevents the endpoint port from resolving as expected.

### 13.3. When targetPort Is Omitted

If `targetPort` is omitted, the Service normally defaults to using the `port` value as the target port for mapping. **Do not assume `containerPort` automatically becomes `targetPort`** when not referenced by name. Read the effective field and compare against `ss`/PodIP tests.

### 13.4. Port/Protocol Names on EndpointSlice Must Match

With a multi-port Service:

~~~yaml
ports:
  - name: http
    port: 80
    targetPort: http
    protocol: TCP
  - name: metrics
    port: 9090
    targetPort: metrics
    protocol: TCP
~~~

The EndpointSlice may contain corresponding `ports[]` entries; metrics port 9090 does not prove HTTP app port 8080 is working. Do not mistake the metrics endpoint port/protocol for the user-facing HTTP endpoint. If UDP and TCP share the same port number, separate the transports.

### 13.5. Rolling Update: Named Port Numbers Can Differ Between Pods

During a rollout, v1 app may listen on 8080 and v2 on 9090. Named `targetPort: http` resolves according to each Pod's container port name; separate EndpointSlices may group different ports. Checking only healthy v1 `orders-abc123` while the Service load-balances to a misbound v2 replica produces intermittent failures.

Correlate **every ready endpoint Pod UID, app process port, EndpointSlice resolved port, and response**. Only conclude a Service bug after ruling out per-replica discrepancies.

## 14. Checking the Service Data Plane After Endpoints Are Verified

### 14.1. Service DNS, VIP, and Direct PodIP Are Different Tests

From the right client Pod:

~~~bash
# DNS for Service FQDN; nslookup/dig binaries may be absent
kubectl exec -n shop diag-client -- \
  nslookup orders.shop.svc

# Call Service by DNS (adds resolver)
kubectl exec -n shop diag-client -- \
  curl --connect-timeout 2 --max-time 5 \
  http://orders.shop.svc:80/healthz

# Call ClusterIP directly (skips DNS name resolution)
kubectl exec -n shop diag-client -- \
  curl --connect-timeout 2 --max-time 5 \
  http://10.96.30.12:80/healthz
~~~

If direct PodIP succeeds, ClusterIP fails, and EndpointSlices are right, inspect the **Service dataplane**: kube-proxy (iptables/IPVS) or CNI eBPF replacement, conntrack/NAT, policies, and IP family. Note that if calling ClusterIP by literal IP when the HTTP handler requires a virtual Host, a 404 may simply be app behavior differing from the FQDN. Keep the Host header/scheme consistent.

### 14.2. Do Not Assume Every Cluster Runs kube-proxy

Some CNIs implement Service VIPs with eBPF and may not run kube-proxy at all. Therefore, "Pod IP works but Service IP fails" **does not automatically mean restart kube-proxy**. First confirm the cluster networking mode managed by the platform team, and inspect metrics, logs, rules, and conntrack on the right node and source flow.

### 14.3. Headless Service and ExternalName Differ from ClusterIP

- `clusterIP: None` (headless): DNS may return endpoint addresses directly, with no ClusterIP VIP to test as usual.
- `type: ExternalName`: Kubernetes DNS maps to another hostname; does not use regular selectors/EndpointSlices the same way.
- `NodePort`/`LoadBalancer`: adds an external path into the node/LB; the app PodIP must still work, while `externalTrafficPolicy`, health checks, provider LB, and network ACLs add variables.

Always **read `spec.type`, `clusterIP`, `selector`, and `ports`** before applying a Service playbook. Do not use `kubectl port-forward service` as proof that the Service VIP path works.

### 14.4. Rules for Separating DNS from Dataplane

| Test from Client Pod | Result | Hypothesis |
| --- | --- | --- |
| Service FQDN fails to resolve, ClusterIP HTTP OK | DNS/resolver/search domain/path | Do not prioritize app socket |
| Service FQDN resolves to ClusterIP, VIP times out, PodIP OK | Service LB/conntrack/policy | Do not prioritize DNS |
| ClusterIP OK, external LB fails | Ingress/LB/NodePort/external TLS path | Do not prioritize Pod listener |
| Direct PodIP fails and VIP fails | App/CNI/direct policy | Cannot conclude Service is broken yet |
| VIP HTTP 503 while TCP connect OK | App/proxy HTTP/readiness/path/backend | Not DNS NXDOMAIN |

Use the same Host, transport, and traffic source whenever possible. For headless/ExternalName or service mesh, adjust the matrix accordingly.

## 15. When Direct PodIP from a Peer Fails: NetworkPolicy, CNI, and Routing

### 15.1. Which Direction Does NetworkPolicy Protect?

Standard Kubernetes NetworkPolicy has **ingress/egress policies** selecting Pods by labels and namespace. Policy can block client→server based on source/destination identities, port/protocol; enforcement depends on a supporting CNI and may include vendor-extended policies. **Policy does not create a listener** and cannot fix a wrong bind address.

~~~bash
# Read-only, do not modify policy
kubectl get networkpolicy -n shop
kubectl describe networkpolicy -n shop

# Check exact source/dest Pod labels and namespace labels
kubectl get pods -n shop --show-labels -o wide
kubectl get namespace shop --show-labels
~~~

A Pod not selected by a policy is not necessarily unblocked by a default-deny in another namespace or vendor policy. Seeing an `ingress` `NetworkPolicy` YAML does not prove enforcement is active if the CNI does not support it. Inspect CNI dataplane/flow logs and policy metrics as permitted.

### 15.2. Same-Node vs. Cross-Node

If direct PodIP from a same-node client succeeds while a cross-node client times out:

- Inspect cross-node Pod routes, CNI encapsulation, VTEP, node firewalls, and underlay MTU/PMTUD;
- Capture at source Pod, source node egress, target node ingress, and destination Pod with proper outer/inner filters;
- Check for packet loss, route asymmetry, and return traffic;
- Check source policy before concluding "CNI is broken."

Do not flush conntrack, alter iptables, restart the CNI DaemonSet, or change MTU in production as an experiment. Compare **source/dest/node/time** for the exact failing paths.

### 15.3. Packet Capture Must Target the Right Layer

~~~text
Pod A inner:
  10.40.1.10:51024 -> 10.40.2.21:8080 TCP SYN

Overlay underlay:
  192.0.2.10:ephemeral -> 192.0.2.11:4789 UDP VXLAN
  Encapsulated inner TCP SYN

Target Pod inner:
  10.40.1.10:51024 -> 10.40.2.21:8080 TCP SYN
~~~

If the physical NIC only carries outer UDP, a BPF filter `tcp port 8080` may match nothing. **Do not conclude SYN was lost** if the filter targets the wrong layer or the test Pod has a different source policy. Packet captures may require node admin privileges; always bound duration/bytes and avoid capturing sensitive app payloads.

### 15.4. Source Identity Changes Results

A client Pod with label `role=frontend` may be allowed by NetworkPolicy while `diag-client` is not. If testing from `diag-client` fails while real `frontend` succeeds, the difference is **policy/source identity**, not the Pod app listener. Conversely, a test from an allow-all `diag-client` succeeding does not prove `frontend` will succeed. Always record actual source workload, labels, source IP/node, and policy zone.

## 16. Sidecar, Ingress, Gateway, and TLS: Avoid Blaming the Wrong Layer

### 16.1. A Pod with a Sidecar Still Shares the Network Namespace

A Pod containing an app and an Envoy sidecar normally shares a network namespace while having **two TCP listeners/connections**. The sidecar may terminate mTLS, forward HTTP to `127.0.0.1:8080`, or intercept traffic with iptables/eBPF. In this setup:

- `curl localhost` may bypass the proxy or follow a different proxy path depending on configuration;
- `curl PodIP` may be intercepted by the sidecar;
- `ss` may show the sidecar's port rather than the app's;
- Inbound traffic from a mesh client via the proxy can succeed even if the app **only binds loopback**, though you must not generalize that to all traffic or plain Kubernetes Services.

Always inspect **mesh routing/redirection/inbound configuration** and app/sidecar logs when a mesh is present. The rule "loopback-only is unreachable via PodIP" applies to **direct TCP paths** without proxy/redirection, not intentional service mesh architectures.

### 16.2. Service Success Does Not Prove Ingress/Gateway Success

An external path may look like:

~~~mermaid
flowchart LR
    U["External client"] --> W["WAF / external LB"]
    W --> I["Ingress/Gateway controller"]
    I --> S["Kubernetes Service"]
    S --> P["Pod app"]
~~~

If direct PodIP and Service FQDN both return HTTP 200 from a client Pod while the public hostname fails, check:

- Ingress/Gateway route matchers (Host/Path, `backendRef`/service port);
- TLS termination, certificate, SNI, mTLS, ALPN;
- External LB target health, NodePort/LB provider policy;
- WAF/auth/HTTP redirects/rewrites;
- Controller/gateway logs by request ID.

**Do not restart the application just because a public TLS cert expired.** Separate gateway 502/503/504 responses from Pod TCP/port failures, and read upstream connect/response logs.

### 16.3. HTTP/gRPC Status Does Not Equal TCP Listener Health

HTTP 404 may mean wrong path/Host, 401/403 means auth/policy, 503 can come from app or proxy, and 504 means upstream timeout. A listening TCP socket can also respond slowly due to CPU throttling, connection pool exhaustion, DB migrations, or readiness gates. Finding the cause requires **application logs, request IDs, proxy upstream timings, and CPU/memory/cgroup metrics**, not just `ss -lnt`.

### 16.4. Cluster DNS Is Not the First Variable When Localhost Fails

When A (`localhost`) fails, Service DNS is not involved; editing CoreDNS will not create a listener. When B (`PodIP` local) fails, examine local bind/policy. When C passes but D hostname fails to resolve, DNS becomes a strong hypothesis; when DNS resolves yet VIP fails, inspect the Service dataplane. **Expand scope only after the preceding boundary is proven working.**

## 17. Symptom Matrix: Where to Start and What Remains Unproven

| Symptom or Measurement | Priority Hypothesis | Discriminating Test | Not Yet Proven |
| --- | --- | --- | --- |
| Pod Running, no `ss LISTEN` on port 8080 | App not bound/not started/wrong port | Logs, startup, container state, tool context | Service/ClusterIP broken |
| `ss` only `127.0.0.1:8080`, localhost OK, PodIP refused | Loopback-only app | Test PodIP, app bind config | CoreDNS broken |
| `ss` `0.0.0.0:9090`, Service targetPort 8080 | Port mismatch | PodIP:9090 OK, PodIP:8080 fails | Need to change Service.port 80 |
| Pod Ready=False, probe connection refused | Wrong probe path/port/bind | `describe` Events, kubelet probe, `ss` | Endpoint controller broken |
| Pod Ready=True but app `/orders` 503 | Readiness does not check business path | Same path/Host, backend traces | Network path definitely broken |
| Local PodIP OK, peer PodIP times out | NetworkPolicy/CNI/path/source identity | Test right client, policy, two-point capture | Service selector is the cause |
| Peer PodIP OK, Service VIP refused | EndpointSlice/targetPort/dataplane | Selector, resolved ports, VIP test | Need to restart application |
| Service name NXDOMAIN, VIP OK | DNS/namespace/cluster domain/DNS NetworkPolicy | Resolver settings, DNS query logs | App listener wrong |
| VIP OK, public Ingress 502 | Gateway/upstream/TLS/route matcher | Controller logs, Host/SNI/request ID | Pod socket not listening |
| `kubectl port-forward pod` OK, peer PodIP refused | Forward path bypass, loopback bind/policy | `ss`, peer PodIP test | Service is healthy |
| Some requests OK, some refused | Pod replica config drift, endpoint/rollout | Each Pod UID, `ss`, EndpointSlice | All Service replicas uniform |
| TCP connection OK, HTTPS cert fails | SNI/CA/mTLS/proxy | TLS error, hostname, cert chain | Kubernetes IP routing wrong |
| TCP LISTEN 8443 but curl HTTP fails | Sent HTTP to an HTTPS port | Test matching TLS scheme/SNI | Listener dead |
| UDP/443 fails, TCP/443 passes | UDP/QUIC path or Service protocol | UDP socket, endpoint/Service protocol | Both protocols behave alike |
| Cross-node fails, same-node passes | CNI overlay/underlay/policy/MTU | Two-sided capture/route/node telemetry | DNS always wrong |

Each row gives a **check priority**, not a substitute for evidence: errors tied to a request ID, Pod UID, source identity, and timestamp can shift during a rolling update.

## 18. Ten Diagnostic Cases: Evidence Before Changes

### Case A — App Listens on Localhost, Service 80 Times Out

**Symptom:** Service `orders:80` targets `PodIP:8080`, client times out/refused.

**Evidence:** App container `ss` shows `127.0.0.1:8080`; A curl localhost 200, B curl PodIP refused; logs show `Listening on 127.0.0.1`. Pod/Service DNS and selector appear normal.

**Inference:** The app is not serving on the endpoint address Kubernetes needs. Without intentional sidecar redirection, fix the **app bind address** with approval (`0.0.0.0`/PodIP per design) and retest B, C, D. Do not restart CoreDNS, delete the Service, or add `containerPort` as a fix.

### Case B — App Changed Port 8080→9090, Service targetPort Not Updated

**Symptom:** After deploying v2, health via `localhost:9090` returns 200, Service port 80 fails.

**Evidence:** v2 `ss` listens on `0.0.0.0:9090`; PodIP:9090 OK; PodIP:8080 refused; Service `targetPort` is still 8080. Older replicas may still listen on 8080.

**Inference:** App/Service port contract drifted. Check Deployment template, `containerPort` metadata, readiness probe, and all replica versions; align `targetPort` (or app port) **in sync with the rollout**, avoiding unnecessary changes to the `Service.port` client contract.

### Case C — Named targetPort Misspelled

**Symptom:** `PodIP:8080` from client is OK; Service VIP:80 fails right after changing Service `targetPort` to `httpp`.

**Evidence:** Pod container port has `name: http` and `containerPort: 8080`, while Service says `targetPort: httpp`. EndpointSlice resolved port is wrong/missing.

**Inference:** Port name mismatch prevents the controller from mapping the endpoint port properly. Correct the name per contract and re-verify EndpointSlice, VIP, and request path after approval; do not touch CNI routing.

### Case D — Readiness Passes on Management Port, App Port Not Listening Yet

**Symptom:** Pod reports Ready, EndpointSlice ready, Service returns refused.

**Evidence:** Readiness `httpGet: /ready port 9000` returns 200 from the management server, yet `ss` only shows 9000; app listener 8080 has not started due to migration. EndpointSlice still selects `PodIP:8080`.

**Inference:** Readiness logic does not reflect user-facing traffic readiness. Propose readiness checking valid dependencies/ports by design, without "making it green" via a dummy probe. Fix app/startup and canary, testing `PodIP:8080` before promoting.

### Case E — `port-forward` Returns 200 but Traffic Through Service Fails

**Symptom:** Operator runs `kubectl port-forward pod/... 18080:8080` and receives HTTP 200, concluding the Service is healthy.

**Evidence:** `port-forward` can reach the loopback listener, while `ss` binds only `127.0.0.1` and client Pod→PodIP:8080 is refused.

**Inference:** `port-forward` **does not validate the Kubernetes Service path**. Proceed with B/C direct PodIP from the proper source, then D Service; do not use `port-forward` as monitoring in place of the Service.

### Case F — PodIP from Same Pod OK, Client Pod Fails Due to NetworkPolicy

**Symptom:** App listens on `0.0.0.0:8080`, B curl PodIP inside target Pod returns 200, C from client namespace `frontend` times out.

**Evidence:** Ingress NetworkPolicy in namespace `shop` only allows namespace/pod labels `role=trusted`; the real client does not match; CNI flow telemetry logs denied. Testing from `diag-client` carrying the trusted label succeeds.

**Inference:** **Source identity/policy**, not Service `targetPort`. Update NetworkPolicy only under least-privilege needs and approval; avoid temporary allow-all rules that obscure the cause.

### Case G — One of Three Replicas Fails After Rolling Update

**Symptom:** Calling the Service fails with 503/refused on roughly a fraction of requests, while Pod `orders-v1` always returns 200.

**Evidence:** EndpointSlices list three ready endpoints; v1 listens on 8080, one v2 replica listens on 9090 or its app process died while readiness probes port 9000 and stays Ready. Per-Pod B/C tests show one Pod failing.

**Inference:** Replica drift and mismatched readiness. Check Pod UID, image digest, config, and resolved `targetPort`, and prepare a canary/rollout fix; **never** treat a single VIP 200 as proof every replica is healthy.

### Case H — ClusterIP DNS Fails to Resolve While PodIP and VIP Work

**Symptom:** From client Pod, `http://10.96.30.12:80` returns 200, yet FQDN `orders.shop.svc` fails to resolve.

**Evidence:** Cluster Service has ClusterIP, endpoint ready, direct VIP/PodIP HTTP are both OK; client Pod `/etc/resolv.conf` has wrong search suffixes or CoreDNS/NetworkPolicy DNS traffic fails; DNS query timeline confirms no valid answer.

**Inference:** DNS/resolver path is next. Inspect namespace-qualified names, cluster domain, CoreDNS, NodeLocal DNSCache, and DNS egress; **do not modify an app listener** already proven working.

### Case I — Cross-Node CNI Path Fails, Same-Node Works

**Symptom:** Client Pod on node A times out reaching target PodIP on node B, while a client on node B succeeds; app listens wildcard and local PodIP works.

**Evidence:** A/B/C comparing two sources, outer VXLAN underlay, and CNI policy/route counters show packets not reaching the target node or replies not returning. Service EndpointSlices are accurate.

**Inference:** Inspect CNI cross-node routes/encapsulation, underlay firewall/MTU/return path, and two-sided captures. Do not restart the Service since VIP sits on top of Pod routing; adjust CNI/MTU only with evidence and change owner.

### Case J — Sidecar mTLS and Loopback-Only App by Design

**Symptom:** App only listens on `127.0.0.1:8080`, yet a mesh client calls the Service successfully; plain TCP test to PodIP from a non-mesh client fails.

**Evidence:** Envoy sidecar has an inbound listener forwarding locally to app loopback, with STRICT mTLS policy requiring identity. Sidecar request logs/trace IDs show downstream→upstream mapping; plain client is rejected by policy.

**Inference:** **Do not mechanically label loopback bind a bug** when a service mesh intentionally proxies traffic. Analyze full proxy interception, mTLS identity, client labels, and policies; test the real production client path. Do not relax mTLS just to make plain direct-PodIP probes succeed.

## 19. Ten Practice Exercises with Guided Solutions

### Exercise 1 — Four Tests A–D

~~~text
A: curl 127.0.0.1:8080/healthz  -> 200
B: curl 10.40.2.21:8080/healthz -> connection refused
C: peer Pod -> 10.40.2.21:8080   -> connection refused
D: peer Pod -> orders:80         -> connection refused
ss -lnt: 127.0.0.1:8080
~~~

**Question:** Prioritize fixing DNS, `targetPort`, or app bind?

**Answer:** **App bind**, which is loopback-only; B fails before Service is even involved. Verify app config/Pod restart and, unless intentional sidecar redirection exists, change the bind to IPv4 wildcard/PodIP through proper process and retest B/C/D. Do not conclude DNS is broken solely from D.

### Exercise 2 — Does containerPort Automatically Open a Socket?

~~~yaml
ports:
  - name: http
    containerPort: 8080
~~~

**Question:** Does Kubernetes create a TCP `0.0.0.0:8080` listener?

**Answer:** **No.** `containerPort` is metadata; the app must actively bind/listen. Use `ss` and request tests; the container might listen on 9090 even when metadata says 8080. Named `targetPort: http` resolves to the declared port, yet the app still manages the listener.

### Exercise 3 — Ready Does Not Mean the Service Port Works

~~~text
Pod Ready: True
Readiness probe: GET /ready port 9000 -> 200
ss -lnt: 0.0.0.0:9000
Service: port 80 targetPort 8080
~~~

**Answer:** Readiness is validating management port 9000, not verifying listener 8080. Direct `PodIP:8080` fails without a socket; fix the startup/port/probe contract rather than scaling replicas or restarting kube-proxy.

### Exercise 4 — Typo in Named targetPort

~~~text
Service port: 80
Service targetPort: htttp
Pod container port: name http, number 8080
ss: 0.0.0.0:8080 LISTEN
Peer Pod direct: 10.40.2.21:8080 -> HTTP 200
Service VIP:80 -> fail
~~~

**Answer:** `htttp` in the Service does not match Pod port name `http`, so named `targetPort` cannot map to listener 8080. Inspect Service spec and EndpointSlice ports, and correct the name per contract after approval. **Do not modify the app already listening properly.**

### Exercise 5 — Does Port-Forward Success Prove Service Health?

~~~text
kubectl port-forward pod/orders-abc123 18080:8080 -> local HTTP 200
From client Pod: PodIP:8080 -> refused
ss: 127.0.0.1:8080 LISTEN
~~~

**Answer:** No. Port-forward via control-plane/kubelet can reach Pod loopback and bypasses the production Service VIP dataplane and NetworkPolicy. Direct PodIP tests and app bind inspection are still required.

### Exercise 6 — Separating CNI Issues from Service Issues

~~~text
Target Pod localhost 200
Target PodIP local 200
Client Pod -> target PodIP timeout
Client Pod -> Service timeout
Target ss: 0.0.0.0:8080 LISTEN
~~~

**Answer:** Start with inter-Pod connectivity, policy, and source identity. Service is not the first failing boundary. Record client Pod labels, node, target UID, NetworkPolicy, and two-sided captures. If NetworkPolicy deny is intentional, test from an allowed client; do not change the Service selector first.

### Exercise 7 — One Bad Replica

Service has three ready endpoints. Hitting each PodIP yields 200, 200, refused; Service fails intermittently.

**Answer:** Inspect each replica's PID, image, config, bind port, and EndpointSlice resolved port. Ready only reflects the configured probe; if the probe does not test port 8080, a replica can appear "falsely green." Propose a rollout/canary fix and proper readiness contract; do not measure SLA with a single VIP request.

### Exercise 8 — Service DNS or VIP?

~~~text
PodIP:8080 -> 200
ClusterIP:80 -> 200
orders.shop.svc -> NXDOMAIN
~~~

**Answer:** Direct app and VIP paths work for that test; prioritize resolver, namespace search suffix, cluster domain, and DNS egress. Check the actual Service namespace and `/etc/resolv.conf` inside the client Pod. Do not conclude the Pod is not listening.

### Exercise 9 — TCP LISTEN but HTTP Test Against gRPC Fails

~~~text
ss: 0.0.0.0:50051 LISTEN
curl http://PodIP:50051/healthz -> HTTP error / 404
gRPC client to PodIP:50051 -> succeeds
~~~

**Answer:** HTTP GET health is not equivalent to the gRPC health protocol; use a gRPC-aware probe with the right HTTP/2 settings, TLS mode, and service name. Concluding the app listener is dead from a wrong-protocol curl is a false positive.

### Exercise 10 — Designing a Workflow from Ticket to Conclusion

Ticket: "Service `orders` is unstable, only 20% of requests time out after v2 rollout; app has 5 replicas across 3 nodes, has a sidecar, and client is in another namespace."

**Requirement:** Outline at least ten non-intrusive diagnostic steps.

**Guided Solution:**

1. Record timestamp, namespace, source Pod/labels, URL Host/SNI, HTTP error, and request IDs.
2. Confirm Service type, client path/port, and protocol without modifying the Service.
3. Collect Pod/UID/image/node/container statuses for all five replicas; separate v1 and v2.
4. Read app and sidecar logs by Pod/container, plus probes/events/`restartCount`.
5. Check `ss`/actual listeners inside the Pods to determine app port and bind address.
6. Run A localhost and B local PodIP tests with the right path/protocol on each replica.
7. Run C direct PodIP from the actual client source identity/namespace, including cross-node.
8. Inspect mesh inbound/mTLS/redirection since loopback-only may be intentional.
9. **Only after C succeeds:** inspect Service selector, numeric/named `targetPort`, and EndpointSlice IPs/ports/ready/serving/terminating.
10. Run D Service FQDN and direct ClusterIP tests, separating DNS from VIP path.
11. If C fails, investigate CNI/NetworkPolicy/captures rather than jumping to kube-proxy.
12. Correlate timeouts with Pod/UID/version/node and endpoint transitions during rollout.
13. Form falsifiable H1/H2 hypotheses and propose a canary/change/rollback with owner, then re-verify.

## 20. Playbook: Verify from Application Out to Service

~~~mermaid
flowchart TD
    A["Ticket: Kubernetes Service timeout / 503"] --> B["Identify client, namespace, Pod UID, port, and protocol"]
    B --> C["App process, startup logs, probes, restarts"]
    C --> D{"Is socket LISTEN/bound properly?"}
    D -->|No| E["App config, process start, port/bind errors"]
    D -->|Yes| F["A: localhost inside Pod"]
    F --> G{"B: Pod IP from same Pod succeeds?"}
    G -->|No| H["Loopback bind, IPv4/IPv6, local sidecar"]
    G -->|Yes| I["C: PodIP from source client Pod"]
    I --> J{"Does C succeed?"}
    J -->|No| K["NetworkPolicy, CNI, source identity, route"]
    J -->|Yes| L["Selector, targetPort, EndpointSlices"]
    L --> M{"D: Service DNS/ClusterIP succeeds?"}
    M -->|No| N["DNS, VIP dataplane, EndpointSlice/port"]
    M -->|Yes| O["Business TLS/HTTP/gRPC, dependencies, retries"]
    E --> P["Evidence, change owner, rollback, and retest"]
    H --> P
    K --> P
    N --> P
    O --> P
~~~

### 20.1. Phase 1 — Lock Down the Right Workload and Process

Record cluster/kube context, namespace, client Pod and target Pod/UID, image version, node, PodIP, app container name, runtime status, `restartCount`, and probe events. List **all selected replicas**, especially when failures are intermittent after a rollout. Do not delete Pods to "clean up" before inspecting logs and listeners.

### 20.2. Phase 2 — Sockets and Tests A/B

Read `ss -lntp` and `ss -lnup` if available; verify the actual port/bind address and right HTTP/TLS/UDP/gRPC protocol. Call localhost and then PodIP from the **target Pod**. If localhost works while PodIP is refused, prioritize bind/mTLS redirection before touching the Service. If the app is not listening yet, inspect startup/OOM/restart logs, container config, and health probes.

### 20.3. Phase 3 — C: Client Pod to Each PodIP

Once B succeeds, call each backend `PodIP:targetPort` using the real source or matching security identity. Record source Pod/namespace/labels/node, target Pod UID/IP/node, time, request ID, and response. If C fails, investigate NetworkPolicy/CNI/mesh interception, same-node vs. cross-node, and source/target captures—**do not rush to edit the Service selector**.

### 20.4. Phase 4 — D: Inspect the Real Service After Direct PodIP

Only once C verifies the underlying path:

1. Read Service type, clusterIP, selector, port, `targetPort`, and protocol.
2. Compare labels/port names across **all** ready candidate Pods.
3. Read all EndpointSlices, resolved endpoint ports, `ready/serving/terminating`, and Pod `targetRef`.
4. From the client Pod, call **ClusterIP directly** with the right Host/protocol, then Service FQDN.
5. If VIP fails while endpoints are accurate, inspect the dataplane implementation (kube-proxy/IPVS/iptables or eBPF) and conntrack/policy as permitted.
6. If FQDN fails while VIP works, inspect DNS/client resolver/cluster domain/DNS NetworkPolicy.
7. If VIP works while public ingress fails, shift to the Ingress/Gateway/TLS/LB path.

`kubectl port-forward` **does not substitute for testing ClusterIP/VIP** because it can bypass the dataplane and target only a single Pod.

### 20.5. Phase 5 — Controlled Post-Change Verification

Any change worth making must have a **suspected cause, evidence, owner, approval, canary, rollout/rollback, and before/after metrics**. When fixing an app bind or port, re-verify A/B/C/D on every replica after rollout because Pod UIDs/IPs will change. Never treat one HTTP 200 through the Service as proof all endpoints are healthy.

## 21. Quick Command Reference Table in Order

| Question | Read/Check Command | Evidence Value |
| --- | --- | --- |
| Which Pods exist? | `kubectl get pods -n shop -l app=orders -o wide` | IP/node/status/Ready |
| Which workload containers? | `kubectl describe pod -n shop orders-abc123` | Container states, Events/probes |
| App logs? | `kubectl logs -n shop orders-abc123 -c app --tail=100` | Startup, bind, port, and errors |
| TCP listeners in Pod? | `kubectl exec -n shop orders-abc123 -c app -- ss -lntp` | Address/port |
| UDP bound sockets? | `kubectl exec -n shop orders-abc123 -c app -- ss -lnup` | UDP ports |
| A localhost? | `curl 127.0.0.1:8080/healthz` inside Pod | App loopback |
| B PodIP local? | `curl 10.40.2.21:8080/healthz` inside Pod | App PodIP binding |
| C PodIP from peer? | `curl 10.40.2.21:8080/healthz` in client Pod | CNI/path/source policy |
| Service spec? | `kubectl get svc -n shop orders -o yaml` | Selector/port/targetPort |
| EndpointSlice? | `kubectl get endpointslice -n shop -l kubernetes.io/service-name=orders -o yaml` | IP/port/conditions |
| D ClusterIP? | `curl 10.96.30.12:80/healthz` from client Pod | VIP dataplane |
| D Service DNS? | `curl orders.shop.svc:80/healthz` from client Pod | Resolver + VIP + app |
| NetworkPolicy? | `kubectl get networkpolicy -n shop -o yaml` | Ingress/egress source selectors |
| External gateway? | Ingress/Gateway logs by request ID | Host/path/TLS/upstream |

**Note:** `POD`, `PodIP`, `ClusterIP`, and `client Pod` in the table are contextual placeholders; the `curl` commands in rows A–D must run **in the exact container/Pod** shown in Section 6. If the app image lacks tools, use an authorized debug approach. Do not run commands in unbounded loops or paste full YAML/secrets into public tickets.

### 21.1. Why Prefer EndpointSlice Over Legacy Endpoints?

The legacy `Endpoints` API can truncate or omit details at high endpoint counts and lacks EndpointSlice's detailed metadata/conditions. `kubectl get endpoints` is fine for quick reference, but does not replace reading **all EndpointSlices** with resolved ports and readiness/termination conditions. Selectorless Services may use manually managed EndpointSlices; do not conclude a missing selector is automatically a bug.

### 21.2. Which Point in Time Do the Results Represent?

Pod IPs/names change during rollouts; a Pod can be `Ready` in one read and terminating in the next. Record Pod UID, timestamp, image version, EndpointSlice `targetRef`, and the test window. Do not pair `ss` from a v1 replica with a VIP error from a v2 Pod selected a minute later.

### 21.3. When Permissions Are Missing

`kubectl exec` or `kubectl debug` returning Forbidden is an **RBAC limit**, not proof of a networking failure. Gather permitted `get/describe/logs`, app telemetry, proxy logs, or ask the platform owner for captures. Do not grant yourself a ClusterRoleBinding, add privileged `securityContext`, or run a `hostNetwork` DaemonSet to bypass policy.

## 22. Special Conditions During Rollouts and Long-Lived Traffic

### 22.1. Unsynchronized Startup and Readiness Can Create False Ready

~~~text
T0 New container starts; no listener
T1 Management port 9000 starts
T2 Readiness GET /ready on 9000 -> 200
T3 User-facing port 8080 finally starts
T4 Pod can actually handle user requests on 8080
~~~

If the Pod becomes Ready at T2 while the app only starts listening on 8080 at T3, the **window T2→T3** can receive Service traffic prematurely. Readiness semantics must reflect user-facing readiness, not merely return 200 on an unrelated port. During shutdown, graceful termination and EndpointSlice `serving/terminating` also affect new requests.

### 22.2. HTTP/2 or gRPC Connection Reuse Across Rollouts

A client holding a long-lived HTTP/2 or gRPC connection may continue sending streams over that connection to the backend picked before a rollout. Standard Service load balancing selects endpoints per flow/connection, not per individual request inside an existing TCP connection. EndpointSlice updates do not automatically migrate all streams to new Pods; drain/termination behavior is required. Short `curl` requests opening fresh connections may fail to reproduce stale app streams. Record client library, HTTP version, keep-alive, and request IDs.

### 22.3. Ready Endpoint with Wrong Port Can Coexist

A Pod may have app port 8080, management 9000, and metrics 9090. Readiness succeeding on port 9000 **does not prove 8080**, and a healthy metrics Service on `:9090` does not prove the app Service on `:80` works. Always cross-check named `targetPort`, actual listener, probe port, and EndpointSlice port **for the same protocol/port name**.

### 22.4. HostNetwork Changes the Network Namespace

A `hostNetwork: true` Pod shares the node's network namespace; `127.0.0.1` is node loopback and `0.0.0.0:8080` can collide with host processes. Routing, policy, and Pod IP differ from a standard veth Pod. Read the Pod spec before applying normal Pod bind/PodIP assumptions.

### 22.5. Mesh mTLS Can Intentionally Reject Direct PodIP

With sidecar inbound interception and STRICT mTLS, plain clients calling direct PodIP may fail while mesh-aware clients calling the Service succeed. In that case, test C must use **production-matching source identity, protocol, and mTLS mode**; otherwise, test C is simply being rejected by policy and does not prove the app listener is dead. Use app and sidecar logs correlated by request ID.

### 22.6. Proxies Open a New TCP Stream

A proxy has separate downstream and upstream sockets with independent TCP sequence spaces. Binding the app only to loopback is completely valid **when real traffic enters the sidecar and the sidecar forwards to loopback** by design. Do not call two streams duplicate packets, and do not assume plain PodIP requests will succeed when mTLS interception enforces authentication.

### 22.7. Terminating Endpoints and publishNotReadyAddresses

A terminating Pod can remain in an EndpointSlice with `ready=false` and `serving=true` while the app finishes in-flight requests. `publishNotReadyAddresses` also changes endpoint publication relative to normal readiness. Read the full Service spec, endpoint conditions, and `deletionTimestamp` before blaming kube-proxy or the EndpointSlice controller.

## 23. Misconceptions That Cause Misdiagnosis

| Misconception | Accurate Understanding |
| --- | --- |
| "Pod Running means the app is listening." | Read logs, actual socket/port, and HTTP/gRPC handler |
| "`containerPort` opens the port." | Metadata does not create a socket |
| "Ready=True means every business API is healthy." | Probe may target another port/path |
| "Pod localhost OK means PodIP is definitely OK." | Loopback bind and policies differ |
| "`0.0.0.0` means the app is exposed to the public Internet." | IPv4 wildcard within Pod netns only |
| "IPv6 wildcard always accepts IPv4." | Depends on socket/`IPV6_V6ONLY` |
| "TCP LISTEN means the TLS certificate is right." | TCP and TLS/HTTP are different layers |
| "curl HTTP GET 404 means the gRPC server is dead." | Different protocols/paths |
| "`ss -lnt` will show UDP/QUIC." | Requires UDP socket and protocol tests |
| "One healthy Pod means the Service is healthy." | Check all selected replicas |
| "Pod `port-forward` success validates the Service." | Bypasses ClusterIP dataplane |
| "Service `port-forward` success validates kube-proxy." | May select a Pod directly |
| "Service having a ClusterIP means ready endpoints exist." | Read EndpointSlice conditions |
| "Service port must equal `targetPort`." | Two separate port layers |
| "Named `targetPort` doesn't need a named Pod port." | Must resolve the name properly |
| "EndpointSlice having an IP means the app is listening." | Controller does not open sockets |
| "Direct PodIP failure means fix CNI." | Could be loopback bind, TLS/mesh policy |
| "ClusterIP DNS resolving means TCP is reachable." | VIP dataplane/ACLs can still fail |
| "Local PodIP OK means peer Pod is OK." | CNI/NetworkPolicy/source differ |
| "Restarting kube-proxy always helps." | Cluster may use eBPF replacement; no evidence yet |
| "`kubectl exec` Forbidden is a network error." | Missing RBAC permission |
| "One VIP HTTP 200 proves everything is fixed." | Replica drift and connection reuse |
| "Ingress 502 always means app isn't listening." | TLS/gateway/upstream/HTTP can also fail |
| "Editing the Service selector fixes an unbound app." | Selectors do not create application sockets |

## 24. Handover-Ready Service/Pod Investigation Report Template

~~~text
Incident, severity, owner, timezone, and time window:
Cluster/context, namespace, client Pod/UID/labels/node:
Requested Service name/FQDN/type/port/protocol/path:
Actual source IP, target DNS A/AAAA, TLS Host/SNI:
Observed error/HTTP/gRPC status, request ID:
Workload, desired/ready replicas, image/rollout:
Target Pod list, UID, PodIP, node, Ready, restarts:
App and sidecar container states, startup/previous logs:
Probe definition/events, readiness gates, shutdown state:
Actual ss TCP/UDP listeners and bind addresses per Pod:
A localhost response/status:
B target PodIP local response/status:
C client Pod -> every target PodIP result/source identity:
Service selector, port, named targetPort/protocol:
All EndpointSlices addresses, resolved ports/conditions/targetRef:
D client -> ClusterIP response/status and Host:
D client -> Service FQDN DNS and HTTP results:
CNI/NetworkPolicy/service mesh, hostNetwork, IPv6:
Ingress/Gateway/LB/TLS/proxy evidence if applicable:
Packet capture timing/points, filter, drop, NAT/tunnel mapping:
Competing H1/H2 and confirming/falsifying evidence:
Confirmed failing boundary A/B/C/D and remaining uncertainty:
Proposed fix, approval, canary, and rollback:
Before/after per-replica HTTP success/timeout/error rate:
Saved/redacted logs/pcaps, access control, retention:
~~~

Example of a properly scoped conclusion:

> "Pod `orders-v2` currently listens on `127.0.0.1:8080`. Test A to `localhost:8080` returns HTTP 200, while tests B/C to `PodIP:8080` both return Connection refused. Service `orders:80` targets port 8080, and EndpointSlice includes that Pod. No intentional sidecar interception is present on the test path. Evidence points to an **application bind error**, with no basis yet to modify CoreDNS or the VIP dataplane. Propose a canary bind fix, retest B/C/D across all replicas, with rollback ready."

## 25. Summary: Application First, Service Second

- **Pod Running does not mean the app is LISTENING.** Select the right Pod/UID/container, read logs/startup/probes, and inspect actual sockets.
- **`containerPort` is metadata, not an open port.** The app must listen on the real address/port/protocol; `127.0.0.1` differs from PodIP, and `0.0.0.0` is only the IPv4 wildcard inside the netns.
- **The A→D chain** is the core investigation: localhost in Pod → local PodIP → PodIP from a client Pod with matching identity → Service ClusterIP/FQDN. Find the first failing boundary and stop there to isolate.
- **`kubectl port-forward` does not validate the Service dataplane** and can reach loopback listeners; never use it as proof of Service VIP health.
- **Ready and EndpointSlice do not create sockets**; readiness probes can diverge from business ports. Check every replica during rollouts or intermittent failures.
- **`Service.port` differs from `targetPort`**, and named `targetPort` requires proper declaration in the Pod. EndpointSlice conditions/ports must match.
- **If C fails**, examine app exposure/CNI/NetworkPolicy/mesh source; **if C succeeds while D fails**, prioritize Service selector/EndpointSlices/DNS/VIP, adjusting for headless/ExternalName/mesh.
- **TCP, TLS, HTTP/2, gRPC, and UDP/QUIC** have distinct semantics. Matching port with the wrong scheme/Host/SNI/protocol does not prove a network error.
- Every change needs **scope, evidence, approval, canary/rollback, and post-change verification**. Do not restart CNI/CoreDNS/Service by guesswork.

**Final rule:** Before asking "Where is the Kubernetes Service broken?", answer **"Is the application in the right Pod/replica actually listening and responding on the expected Pod IP, target port, transport protocol, and client path?"** Once that is proven, move on to diagnosing the Service and upper layers.
