# Using a Diagnostic Pod or Ephemeral Container in the Right Test Context

## Learning Objectives

In the **Kubernetes** chapter of the **NETWORK_TROUBLESHOOTING** module, a familiar situation is: application Pod `shop/web-7a` fails to call Service `api.shop.svc.cluster.local:8080`, so an engineer spins up a `debug` Pod, sees HTTP 200 with `curl`, and concludes “Kubernetes networking has no bug”. That conclusion can be wrong: the new diagnostic Pod has a **different PodIP, node, labels, NetworkPolicy, service account, DNS policy, and service-mesh interception** from the failing Pod.

The reverse also happens: a distroless application image has no `sh`, `curl`, `ss`, or `tcpdump`. Running `kubectl exec ... -- sh` fails with an executable-not-found error—that is **not** evidence the container lacks network connectivity. In that situation, an **ephemeral container** lets you inspect **inside the exact Pod network namespace**, yet it remains a **different container** with its own filesystem, process identity, environment, and certain context aspects.

This lesson guides you on choosing the right approach for each question, gathering evidence from DNS/IP/route/TCP/TLS/HTTP, EndpointSlice, NetworkPolicy, proxies, and logs, and evaluating the limits of each measurement. The goal is not “just attach a debug container and find the cause”, but to **construct a test reflecting the exact failing network path with minimal impact**.

After this lesson, learners can:

1. Distinguish read-only observation, `kubectl exec`, ephemeral containers, standalone diagnostic Pods, copied Pods, and node-level debugging.
2. Explain how **network namespace**, **process namespace**, Kubernetes namespace, PodIP, node, source IP, labels/NetworkPolicy, DNS, service account, volumes, and proxy/TLS environments differ.
3. Choose an **ephemeral container** when you must inspect sockets/routes/DNS in the exact target Pod network namespace whose app image lacks tools, understanding the role and limits of `--target`.
4. Choose a **standalone diagnostic Pod** when you need to compare network zones, namespaces, nodes, DNS/egress, or Services from an independent test source, without mistaking it for an identical replica of the failing Pod.
5. Check RBAC, PodSecurity/admission, image trust, network policies, service mesh, and resource impact before launching a new process/container.
6. Use scoped commands to distinguish DNS NXDOMAIN/SERVFAIL/timeout, routing, TCP refused/timeout, TLS alerts, and HTTP/gRPC timeouts.
7. Design **failing-source vs. control-source** comparisons at the same timestamp, destination address/port/protocol, while explicitly documenting differing attributes.
8. Know when packet captures at the Pod, node, or both add value, without treating missing packets in a drop-prone capture as proof of router drops.
9. Write reports with evidence, competing hypotheses, and canary/rollback conditions for any proposed change.

> **Principle:** “Debugging from the same Kubernetes namespace” is **not synonymous** with “debugging from the same Pod network namespace”. Nor is “same Pod network namespace” **synonymous** with “sharing the same process environment, certificates, proxy, service account, or HTTP client configuration”.

## 1. First, Define the Question the Measurement Must Answer

Do not pick a tool out of habit. Identify what needs to be verified:

| Question to answer | Nearest measurement point | Appropriate check |
| --- | --- | --- |
| What ClusterIP/port/selector does the Service have? | Kubernetes API | `kubectl get/describe svc` |
| Does the backend have ready endpoints? | EndpointSlice/Pod status | `kubectl get endpointslices`, `get pods` |
| What error did the application log? | Application container | `kubectl logs`, metrics/traces |
| What does DNS inside the failing Pod itself return? | Failing Pod network/DNS context | `exec` or ephemeral inside Pod |
| Does the failing Pod have a route to the Service VIP? | Failing Pod netns | `ip route`, `ip route get` with caveats |
| Which IP:port does the backend really listen on? | Backend Pod netns | `ss -lnt`, app startup logs |
| Does another Pod on the same node hit the same error? | Control Pod on same node | Standalone diagnostic Pod controlling differences |
| Does only cross-node traffic fail? | Source Pod + dest Pod + node CNI | Compare endpoints/direct PodIP, telemetry/capture |
| Blocked by policy by labels/namespace? | Exact Pod/labels/policy | API + CNI flow logs + probe from exact source |
| Does traffic traverse a sidecar/mesh and mTLS? | Real Pod, proxy, logs | App/sidecar logs, test in matching context |
| Does SYN leave the Pod without reaching backend? | Both ends of dataplane | Brief capture on valid interfaces/hooks |
| Does failing Pod share CA/trust/proxy with debug shell? | Application container | App config/logs; never infer from debug image |

**Reference scenario:** Pod `web-7a` in namespace `shop`, IP `10.244.1.12` on node `node-a`, times out calling `api:8080`. The system has Service `api` with ClusterIP `10.96.20.50`, backend `api-a` on `node-b`. These are **illustrative** values, not guaranteed cluster parameters.

Before launching any debug container, record **source/destination Pods, actual request, UTC timestamp, and what is already observed**. If HTTP 503 already appeared after TCP connect, proxy logs may be far more informative than a new diagnostic Pod.

## 2. “Contexts” That Are Easily Equated by Mistake

~~~text
                         Kubernetes cluster
  +--------------------------------------------------------------+
  | Namespace: shop                                              |
  |                                                              |
  |  Pod web-7a (node-a)              Pod diag-1 (node-a or b)   |
  |  PodIP 10.244.1.12                PodIP 10.244.2.80          |
  |  Linux network namespace A        Linux network namespace B  |
  |  labels app=web                   labels purpose=triage      |
  |       |                                   |                  |
  |   +---+-----------------------+       +---+----------------+ |
  |   | Container app             |       | Container toolbox | |
  |   | Container ephemeral-debug |       | separate Pod      | |
  |   | (shares netns A)          |       | (netns B)         | |
  |   +---------------------------+       +--------------------+ |
  +--------------------------------------------------------------+
~~~

### 2.1. A Kubernetes Namespace Is Not a Linux Network Namespace

`shop` is a **Kubernetes API/resource and DNS naming scope**. Two Pods in `shop` still normally have **separate network namespaces**, separate IPs, and separate labels. NetworkPolicy can select Pods by labels even within the same namespace.

### 2.2. Containers in the Same Pod Share a Network Namespace

In the standard Kubernetes Pod model, containers in the same Pod share **PodIP, interfaces, routing table, loopback, and TCP/UDP socket table**. When attached to the same Pod, an ephemeral container observes **the PodIP source address and routes** very close to the original app.

However, running `curl` in an ephemeral container is a **new process with a new socket**. It does not replay the failing app's SYN packet, does not reuse the app's TCP connection pool, and does not automatically apply all of the app's HTTP/TLS library parameters.

### 2.3. Process Namespace and Network Namespace Are Different

The process namespace determines which PIDs are visible. An ephemeral container is **not guaranteed by default to see all app processes**, even though it shares the network namespace. `--target=app` requests targeting the app container's process namespace if the runtime supports it; if unsupported, launching the debug container may still succeed while **not showing app PIDs in `ps`**.

### 2.4. Filesystem and Environment Are Not Fully Shared

An ephemeral container has its own filesystem/image, tool binaries, CA store, `/etc/hosts`, environment variables, UID/capabilities, and mount configuration; Pod-level info such as networking and certain DNS settings are provided by the runtime per Pod spec. App volumes may **not be mounted the same way as the app**, and a debug image does not automatically carry app certificates, client credentials, tokens, or proxy variables.

### 2.5. Same Pod Does Not Guarantee Identical Traffic Interception

Some service mesh/iptables/eBPF implementations classify traffic by **UID, cgroup, port, namespace, socket marks, sidecar exclusions, or policy**. An ephemeral container shares the Pod netns yet has a different UID/cgroup/process from the app; therefore a `curl` from it **might** take a different interception path. To draw mesh-related conclusions, cross-check application/sidecar logs and policy, not just toolbox `curl` results.

## 3. Matrix for Choosing a Diagnostic Approach

| Observation method | Same Pod network namespace as app? | Modifies running workload? | When to use |
| --- | --- | --- | --- |
| `kubectl get/describe/logs` | Does not run inside Pod | Creates no process inside Pod | First step to gather status and logs |
| `kubectl exec` into app container | **Yes** | Spawns a process in existing container | Image has tools; need container filesystem/env |
| Ephemeral container in failing Pod | **Yes** | Adds a new container to running Pod | Minimal app image; need network/socket view at exact Pod |
| Standalone diagnostic Pod | **No** | Creates a new Pod if authorized | Test from a control source, different namespace/node/service |
| `kubectl debug --copy-to` | **No**; new Pod | Creates a copied Pod / alters test setup | Suspect startup config; need controlled clone |
| Node-level debug | Not app Pod; may enter host namespaces | Creates debug workload on node, possibly high privilege | CNI/host route/underlay when Pod-level evidence is insufficient |
| `kubectl port-forward` | Creates path over Kubernetes API/control channel | Opens tunnel from observer host | Test service/app via control path; **does not test real Pod-to-Service dataplane** |

**Default order:** API objects/logs → `exec` if tools already exist → ephemeral in same Pod if needed and authorized → control Pod → node-level only with a matching hypothesis and approval.

### 3.1. If You Only Need to Check Selectors or Endpoints, Do Not Create a Pod

If a Service has no ready endpoints due to a label mismatch, `kubectl get svc`, `get endpointslices`, and `get pods --show-labels` already suffice for a strong hypothesis. A debug Pod cannot fix a metadata mismatch and adds extra load/objects to clean up.

### 3.2. When You Must Observe the “Exact Source IP”, Prefer the Same Pod

NetworkPolicy, CNI routing, and source IPs often depend on PodID/PodIP/labels. If the question is **“Is SYN originating from `web-7a` itself blocked?”**, a new diagnostic Pod with a different IP cannot fully substitute for measuring from `web-7a`. Same-Pod ephemeral is usually more valuable here, **subject to UID/mesh/process-setting caveats**.

### 3.3. When Comparing Nodes, a Standalone Pod Has Value

If `web-7a` fails only on `node-a`, creating an **authorized** diagnostic Pod on `node-a` and a control Pod on `node-b` can help isolate CNI/node-route issues. However, you must control for **namespace, labels/NetworkPolicy, image, DNSPolicy, hostNetwork, proxy, and privileges**; otherwise differing results are not purely node-based.

## 4. Lowest-Impact Step: Reading Kubernetes API and Logs

The following commands **only read resources** without creating containers. Replace namespaces/names with real authorized values:

~~~bash
# Check context to avoid inspecting the wrong cluster.
kubectl config current-context

# Source Pod, backend Pods, and nodes/IPs.
kubectl -n shop get pods -o wide

# Service and its ports/selector.
kubectl -n shop get svc api -o wide
kubectl -n shop describe svc api

# Service EndpointSlices (there can be more than one).
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=api -o wide

# Pod labels and readiness.
kubectl -n shop get pods --show-labels
kubectl -n shop describe pod web-7a

# Last 100 log lines within 10 minutes.
kubectl -n shop logs web-7a -c app --since=10m --tail=100

# NetworkPolicies in the namespace.
kubectl -n shop get networkpolicy
~~~

**Safety note:** logs and Pod specs may contain internal addresses, request payloads, secret references, and sensitive metadata. Retain only what is needed; never post raw `kubectl config view`, Pod environments, or tokens.

### 4.1. Reading Status Does Not Prove the Network Path

A `Running` Pod is not guaranteed to be `Ready` or listening on the right port. A `Service ClusterIP` existing does not guarantee backends exist. EndpointSlice conditions update as readiness/termination changes; read them within the **same incident window**.

### 4.2. Do Not Conclude from `get endpoints` Alone

For modern Services, **EndpointSlices** are the primary backend metadata source. There may be multiple slices, multiple address families, and named ports. Do not read only one legacy Endpoints object and conclude all backends are healthy.

### 4.3. Record Timestamps and UIDs

Pod names can be reused across rollouts/reschedules while Pod UID/PodIP/node change. Record **Pod UID, nodeName, PodIP, and UTC** when tracking prolonged incidents; never stitch results from an old Pod and a new Pod into a single flow.

## 5. Using `kubectl exec` When the App Image Has Tools

`kubectl exec` runs a **new process inside an existing container**, generally sharing the network namespace, filesystem, and part of the container-configured environment with the app (though a shell process does not reproduce the app's runtime state or HTTP connection pool).

~~~bash
# Only when authorized and the image contains shell/tools.
kubectl -n shop exec web-7a -c app -- cat /etc/resolv.conf

kubectl -n shop exec web-7a -c app -- ip -br addr
kubectl -n shop exec web-7a -c app -- ip route

kubectl -n shop exec web-7a -c app -- ss -tn state established

# Rate/time-limited health check against an authorized endpoint only.
kubectl -n shop exec web-7a -c app -- \
  curl --connect-timeout 3 --max-time 8 \
  --silent --show-error --output /dev/null \
  --write-out 'http=%{http_code} remote=%{remote_ip} total=%{time_total}\n' \
  http://api.shop.svc.cluster.local:8080/health
~~~

`exec` commands start a short-lived process without altering app config; they still carry overhead and require RBAC. Never run `while true` loops or load tests in production.

### 5.1. An Image Without a Shell Does Not Mean the Network Is Broken

A distroless/scratch image may intentionally omit `sh`, `cat`, `ip`, or `curl`. An `exec` “executable file not found” error indicates a **missing binary**, not a DNS timeout. Prioritize application logs/metrics, or an ephemeral container if external tools are genuinely needed.

### 5.2. `kubectl exec` Is Not SSH Into the Node

The command runs inside the container/Pod context and **does not grant read access to host iptables, CNI maps, or the node firewall**. If investigating underlay/cross-node forwarding, obtain node/CNI data through authorized channels.

### 5.3. HTTP Connect from Shell Differs from Application Requests

`curl` may use a different CA bundle, HTTP proxy environment, DNS cache, and client timeouts from the application. When `curl` returns 200 yet the app still fails, continue comparing **Host/SNI, TLS trust, mTLS client identity, proxy vars, retry budgets, IPv4/IPv6, deadlines, and request paths**; never conclude the network has no issue.

## 6. Ephemeral Containers: Exact-Pod Tools When the App Image Is Minimal

An **ephemeral container** is a container added to an **existing** Pod for diagnostic purposes. It shares the **Pod network namespace** with application containers, making it useful for observing `lo`, `eth0`, routes, DNS settings, socket listeners, and the PodIP source at the failure point.

It is not a new Deployment and creates no new PodIP; however, it is still a **modification to the Pod spec via the `ephemeralcontainers` subresource**, which may be blocked by admission/RBAC and impact resources. Operational procedures require **permission/approval before adding one**.

### 6.1. Ephemeral Container Context Model

~~~text
Pod web-7a (one PodIP 10.244.1.12 and one network namespace)
  |
  +-- container app
  |      app filesystem, app process, app UID, app env
  |      TCP sockets opened by app
  |
  +-- container ephemeral-netdiag
         debug image/tools, debug process, debug UID/env
         SAME: Pod network namespace, PodIP, lo, routing table
         DIFFERENT: root filesystem, process identity, possibly CA/proxy/volumes
~~~

### 6.2. `kubectl debug` Example with an Approved Image

~~~bash
# EXECUTE ONLY AFTER APPROVAL.
# The image below is a placeholder for an organization-approved internal image;
# replace with a real vetted image before use.
kubectl -n shop debug pod/web-7a -it \
  --image=registry.example.invalid/approved/netdiag:v1 \
  --target=app -- /bin/sh
~~~

The command requests attaching an ephemeral container to Pod `web-7a`. `--target=app` targets container `app`'s process namespace when supported by the runtime; it is **not a “select Pod network namespace” option**—an ephemeral container is already in the same Pod.

Clients, runtimes, kubelets, and PodSecurity settings may handle `kubectl debug` or `--target` differently; check `kubectl debug --help` and cluster version before running. If the image only has `sh` without `bash`, specify the matching binary.

### 6.3. Important Lifecycle Limitations

- Ephemeral containers **do not automatically restart** like regular containers.
- You cannot simply **remove one from the Pod spec** once added; the ephemeral container entry typically stays in the spec until the Pod is replaced.
- Do not use ephemeral containers for long-running workloads, production service listeners, or init logic.
- Fields such as probes, resource requests/limits, and ports lack regular container support; since Pod allocations already exist, assess the risk of **CPU/memory contention**.
- Image pull policies, admission, capabilities, UIDs, and resource quotas may restrict the operation.

**Do not propose deleting the Pod or restarting the Deployment** just to “remove a debug container” while a production Pod is serving traffic; that requires its own change process.

### 6.4. `--target` Does Not Guarantee Seeing App PIDs

If the runtime does not support process namespace targeting, `ps` inside an ephemeral container may show only the debug container's processes. That **does not prove the app process died**. You can still inspect network sockets/routes via the shared netns; seeing app PIDs/files requires confirming process namespace support, credentials, and procfs permissions.

### 6.5. Filesystem Differences Can Cause False Negatives

The app may load a CA bundle or mTLS cert from a mounted secret/volume absent from the ephemeral image. When `curl` inside ephemeral reports `certificate verify failed`, it may simply reflect the **debug image's trust store**. Do not blame TLS failures on the app if it uses a different certificate setup.

## 7. RBAC Permissions, PodSecurity, and Image Trust Before Debugging

Adding an ephemeral container is not a pure read operation. Permissions typically involve the **`pods/ephemeralcontainers` subresource**, and the client may issue update/patch requests; `kubectl exec` requires **`pods/exec`**. A new Pod requires permission to create Pods.

~~~bash
# Check only the current user's own RBAC capabilities.
kubectl auth can-i get pods -n shop
kubectl auth can-i get pods/log -n shop
kubectl auth can-i create pods/exec -n shop

# Check subresource permissions (which verb is needed depends on client).
kubectl auth can-i update pods/ephemeralcontainers -n shop
kubectl auth can-i patch pods/ephemeralcontainers -n shop

# A standalone Pod requires Pod creation permission.
kubectl auth can-i create pods -n shop
~~~

`can-i yes` **does not replace operational approval**; admission/PodSecurity/mutating webhooks, image policies, registry access, and runtime support can still deny it.

### 7.1. Docker/Kubernetes Access Is Not Privilege-Escalation Permission

Do not add `privileged`, `hostPID`, `hostNetwork`, `NET_ADMIN`, or host path mounts when the question is just DNS and TCP. Use a **trusted toolbox image with an approved version/digest**, avoiding images containing unvetted shells/debug binaries.

### 7.2. Security Profile Variants

`kubectl debug` may offer `--profile` options depending on CLI version, though the list, defaults, fields, and permitted capabilities vary. Never pass `--profile=sysadmin` or `netadmin` by default just to run `tcpdump`; request only minimum policy-compliant permissions.

### 7.3. Service Accounts and Tokens

A new diagnostic Pod may receive a service account/token if configured, allowing the debug image to see unnecessary files or API permissions. Avoid using a production service account for test Pods when unnecessary, never dump env/volumes/secrets, and avoid guessing `automountServiceAccountToken` configurations.

## 8. Inspecting from an Ephemeral Container in the Same Pod

Once the ephemeral container is **validly created with authorization**, run the following commands inside a debug shell that carries the relevant tools (they may be absent in other images):

~~~bash
# Inside ephemeral shell: confirm IP/route/DNS first.
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'
ip -br addr
ip route
ip -6 route
cat /etc/resolv.conf

# Shared socket tables in the Pod network namespace.
ss -lnt
ss -tan
ss -uan
~~~

### 8.1. Two Things `ss` Proves and Does Not Prove

`ss -lnt` reveals TCP listeners inside the Pod netns: does the app bind only `127.0.0.1:8080` or `0.0.0.0:8080`? However, `ss -p` may fail to map PIDs due to process namespace/permissions; **not seeing a PID does not mean the socket is orphaned**.

`ss` does not prove which CNI/node hops packets traverse, nor whether TLS/HTTP requests succeed. `ESTAB` is solely a TCP transport state.

### 8.2. Route Lookups Do Not Prove Service VIPs Work

~~~bash
# Inspect local route decision only for illustrative Service/Pod IPs.
ip route get 10.96.20.50
ip route get 10.244.2.21
~~~

A ClusterIP may not appear as a regular interface/route entry because Service routing is handled by the dataplane. `ip route get` reveals the stack's routing decision, **not Service DNAT or backend readiness**. Never call it “no route to ClusterIP” merely because the interface table has no explicit Service CIDR route.

### 8.3. Observing Real DNS from the Source Pod

~~~bash
# Depending on the debug image, getent or nslookup may be used.
getent hosts api.shop.svc.cluster.local

# Some images have dig; only if the tool exists.
dig +time=2 +tries=1 api.shop.svc.cluster.local A
dig +time=2 +tries=1 api.shop.svc.cluster.local AAAA
~~~

If `getent` returns a different IP from `dig`, it may stem from NSS/resolver differences, search domains, caching, or address family. The app may use a custom resolver/DoH; **toolbox DNS OK does not guarantee the app runtime resolved the same record/TTL**.

### 8.4. Rate/Time-Limited TCP/HTTP Probes

~~~bash
# Approved health endpoint only, short timeouts.
curl --connect-timeout 3 --max-time 8 \
  --silent --show-error --output /dev/null \
  --write-out 'http=%{http_code} remote=%{remote_ip} total=%{time_total}\n' \
  http://api.shop.svc.cluster.local:8080/health
~~~

This is a **new request from the debug process**, which may differ from the app in proxy, CA, UID, or socket policy. Record HTTP status together with DNS/TCP timing rather than treating one HTTP 200 as proof that all app requests succeed.

## 9. Standalone Diagnostic Pods: A Control Source, Not Equivalent to the Failing Pod

A separate diagnostic Pod is useful when:

- Testing the **same Service from another namespace**.
- Comparing **node-a vs. node-b** and cross-node CNI hypotheses.
- Needing a toolbox **without attaching an ephemeral container to a production Pod**.
- Measuring the path from a Pod without a specific service mesh/NetworkPolicy to isolate which component causes the difference.
- The failing Pod is in CrashLoop and unstable for `exec`/ephemeral, while a standalone Pod can still test shared infrastructure.

**However:** the new Pod has its **own PodIP/netns**, usually different labels (and therefore different NetworkPolicies), a different service account, node, DNSPolicy, admission injection, and may skip the same sidecar egress proxy.

### 9.1. Example Lab Pod Creation Only When Approved

~~~bash
# USE ONLY IN APPROVED LABS/INCIDENTS.
# Creates a new Pod; this is NOT a read-only operation.
# Image is a placeholder to replace with a vetted internal image.
kubectl -n shop run netdiag-case-01 \
  --image=registry.example.invalid/approved/netdiag:v1 \
  --restart=Never --labels='purpose=network-triage' \
  --command -- sleep 120
~~~

Illustrative only. Never spawn Pods in production without approval, quota, and policy compliance. The lifetime of `sleep 120` **does not mean the Pod object disappears automatically**; ensure an owner-approved cleanup plan afterward. Never attach `app=api` if it could cause the Service to select the debug Pod as a backend.

### 9.2. A New Pod Does Not Automatically Land on the Same Node

Without `nodeSelector`, affinity, or scheduling constraints, the debug Pod may land on **node-b** while the app fails on **node-a**. A passing result on node-b does not refute a node-a issue. Check:

~~~bash
kubectl -n shop get pod web-7a netdiag-case-01 -o wide
~~~

Placing a Pod on a specific node to test node-specific causes requires checking scheduling policies, taints, affinity, and authorized change approval; never hardcode `nodeName` or launch privileged Pods without authorization.

### 9.3. Label-Based Policies Can Skew the Test

Suppose an egress NetworkPolicy selects `app=web` and blocks TCP/8080, while the debug Pod has `purpose=network-triage` and is unselected. The debug Pod reaching the Service **does not prove the app's network path is permitted**. Conversely, the debug Pod might hit a different default-deny and fail even when the app is allowed. Always compare policy selectors/labels at **both sources**.

## 10. Other Debugging Methods and Context-Drift Risks

### 10.1. `kubectl debug --copy-to` Creates a New Pod, Not the Original Pod

`kubectl debug --copy-to=...` creates a cloned/modified Pod from a template for testing. It gets a **new UID, PodIP, and start time**, and may differ in node, env, service account, sidecar injection, and runtime state. It fits **startup/configuration hypotheses** under controlled conditions; it does not reflect the live failing Pod's TCP connections, cgroup, or quota.

### 10.2. Copied Pods Can Accidentally Become Production Endpoints

If the copied Pod keeps labels matched by a Service selector, it may enter the backend pool once Ready or affect policies depending on config. Therefore use it only in approved environments, adjust labels/owner constraints deliberately, and inspect Services/EndpointSlices. Never assume “making a copy” is side-effect free.

### 10.3. Node-Level Debugging Requires High Privileges and Exposes Host Files/Processes

`kubectl debug node/...` on some clusters creates a node-attached debug Pod able to access host namespaces/mounts via `/host`, requiring high privileges. It is a **last-resort** option when hypotheses point to host routing, CNI agents, underlay, or kernel counters—not step one for a DNS lookup.

Observing from a node uses a **different network namespace from the Pod** and may follow a different Service translation path. Do not substitute node measurements for source-Pod observation when policies or service meshes act at Pod level.

### 10.4. `port-forward` Does Not Test the Real Pod → Service Path

`kubectl port-forward` tunnels over the Kubernetes API/kubelet control channel to a Pod or chosen backend; it can reach the app even when NetworkPolicy/CNI on **source Pod → Service VIP** is broken. Passing `port-forward` only supports that the **app/listener responds via another path**, and does not refute a Service dataplane failure.

### 10.5. Debug Containers Can Shift Pod Load

Ephemeral processes share the Pod/node's CPU, memory, disk, and network; unbounded packet captures or `tcpdump` can raise latency, cause OOM, or drop captured packets. Always prefer short commands, narrow output, few requests, and monitor impact.

## 11. Deciding Which Approach Fits the Symptom

A short decision tree for runbooks:

~~~text
Observe symptom on Pod web-7a
             |
             v
Do Service/EndpointSlice/Pod/NetworkPolicy logs already explain it?
             |
        +----+----+
       Yes        No
        |          |
        v          v
 Record finding  Does app image have required tools?
                   |
              +----+----+
             Yes        No
              |          |
              v          v
       kubectl exec   Need exact source PodIP/netns?
                           |
                      +----+----+
                     Yes        No, need control source
                      |          |
                      v          v
               Ephemeral     Standalone diagnostic Pod
               in same Pod   (compare labels/node/policy)
                      |
                      v
               Need to identify selected backend?
                      |
                API/flow logs, endpoint traces
                      |
                      v
               Only with host/CNI hypothesis
                      |
                      v
               Approved node telemetry/capture
~~~

This decision tree is a **priority guide**, not a rigid rule. If the Pod is in CrashLoop, the mesh intercepts differently by UID, or RBAC forbids ephemeral containers, pick another observation method and record the limitation.

### 11.1. Real Questions vs. Misleading Tests

| Real question | Misleading test | Better approach |
| --- | --- | --- |
| Is the web Pod denied by egress policy? | Debug Pod without `web` labels | Check policies against `web`'s real labels; probe inside `web` if authorized |
| What routes/DNS does the app container have? | Shell on operator workstation | Exec/ephemeral in exact Pod; cross-check app config |
| Do the app's TCP connections retransmit? | Ping from another debug Pod | Socket/telemetry on source Pod and flow-specific capture |
| Does the backend API listen on `PodIP:9090`? | Curl localhost inside source Pod | Inspect listener/logs inside backend Pod |
| Is cross-node Pod networking broken? | Only testing Service hitting random backends | Compare same-node vs. cross-node endpoints with limited requests |
| Is cluster DNS broken? | `nslookup` from Pod in another namespace/policy | DNS query/RCODE at source Pod + policy check |
| Is the app's CA missing a cert? | Toolbox `curl` reports trusted | Check app trust store, SNI, cert chain, client logs |
| Is NetworkPolicy blocking DNS or backend? | Disabling policy to test | Read policies/CNI flow logs and probe exact destination |

## 12. Diagnosing DNS in the Source Pod Context

Suppose `web-7a` calls `api.shop.svc.cluster.local`. Right sequence:

1. Read `/etc/resolv.conf` from the exact Pod/container under authorized test.
2. Identify base name, namespace, DNS search suffixes, `ndots`, and queried A/AAAA records.
3. Record actual DNS result: NXDOMAIN, SERVFAIL, REFUSED, timeout, or returned IP.
4. If DNS returns the Service ClusterIP, pivot to Service/EndpointSlice/TCP; **stop calling HTTP errors “DNS issues”**.
5. If debug queries differ from app queries, compare custom resolvers, caches, proxies, env, and client retry behavior.

### 12.1. Scoped Read Commands

Inside an ephemeral shell or `exec` when tools exist:

~~~bash
cat /etc/resolv.conf
getent hosts api.shop.svc.cluster.local

# If dig is present: limit retries and timeout.
dig +time=2 +tries=1 api.shop.svc.cluster.local A
dig +time=2 +tries=1 api.shop.svc.cluster.local AAAA
~~~

### 12.2. A Standalone Debug Pod's DNS Can Differ

A new Pod may be in another namespace, have a different `dnsPolicy`, custom `dnsConfig`, `hostNetwork`, or different CNI egress policy. Even within the same Kubernetes namespace, different labels suffice to filter DNS requests differently.

### 12.3. RCODE and Timeouts Have Different Meanings

| Sign | Initial interpretation | Verification path |
| --- | --- | --- |
| NXDOMAIN | Resolver reports name does not exist for query sent | Namespace/FQDN, search path, Service |
| SERVFAIL | Resolver failed to complete processing | CoreDNS/upstream/errors/logs |
| REFUSED | Resolver refused the query | ACL/policy/resolver config |
| Timeout | No timely answer received | Egress NetworkPolicy, UDP/TCP 53, CNI/route, resolver health |
| A returns VIP, TCP times out | DNS already answered | Service/EndpointSlice/NetworkPolicy/route/TCP |
| A OK, AAAA differs | Family/policy/dual-stack | App address selection, IPv6 route/source |

**Do not equate SERVFAIL with timeout**, or NXDOMAIN with dropped Service VIP packets. A Pod may try several search suffixes; record the final queried name where possible.

## 13. Routes, PodIP, Service VIP, and EndpointSlice

Inside the source Pod:

~~~bash
ip -br addr
ip route
ip -6 route

# With illustrative Service/Pod IPs, this is a route lookup, not opening TCP.
ip route get 10.96.20.50
ip route get 10.244.2.21
~~~

### 13.1. Normal Routes Do Not Describe Service Translation

A Service ClusterIP may be translated by kube-proxy iptables/IPVS/nftables or CNI/eBPF; there need not be a specific route bound to an interface. `ip route get` shows the stack's routing decision at that point, **not proof that VIP-to-endpoint mapping works**.

### 13.2. Inspect Service and All EndpointSlices Before Probing PodIPs

~~~bash
kubectl -n shop get svc api -o yaml

kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=api -o wide

kubectl -n shop get pods -l app=api -o wide --show-labels
~~~

Inspect Service type, ClusterIP, `port`, `targetPort`, protocol, selector; EndpointSlice addressType, addresses, ports, ready/serving/terminating conditions, and nodeName. **Do not assume `containerPort` proves the app is listening**.

### 13.3. Two Probes Answering Different Questions

~~~bash
# From exact source Pod (approved health endpoint only):
curl --connect-timeout 3 --max-time 8 \
  -sS -o /dev/null \
  http://api.shop.svc.cluster.local:8080/health

# Directly to backend, bypassing Service VIP and DNS:
curl --connect-timeout 3 --max-time 8 \
  -sS -o /dev/null \
  http://10.244.2.21:9090/health
~~~

When VIP fails and PodIP-direct succeeds, Service translation or endpoint selection is suspect; yet direct IP can **differ in Host header, SNI, mTLS, mesh routing, policy, and backend affinity**. Never treat one different-protocol probe as sole proof.

### 13.4. Services Do Not Always Use One VIP

A Headless Service (`clusterIP: None`) can return endpoint addresses; ExternalName Services use DNS aliases; dual-stack Services have IPv4/IPv6 VIPs. Choose troubleshooting steps matching the **actual Service type** rather than assuming every Service is a ClusterIP load balancer.

## 14. TCP Refused, Timeouts, and Apps Listening on the Wrong Address

### 14.1. When TCP Is Refused

`Connection refused` normally matches a TCP RST or local transport error. Possible causes include the app not listening on the right IP:port, Pod readiness transitions, proxy resets, or policy/dataplane errors. Check **backend listeners**, Service port→targetPort, and packet/log RST sources.

Inside the backend Pod or its ephemeral container, when authorized:

~~~bash
ss -lnt
ss -tn state established

# If the app listens only on 127.0.0.1:9090,
# another Pod calling PodIP:9090 normally will not match that listener.
~~~

### 14.2. When TCP Times Out

Timeouts can result from route/NetworkPolicy drops, CNI underlay, SYN-ACK return paths, no eligible endpoints, or process queue/resource pressure. A single status never pinpoints the hop. Compare:

- Did DNS resolve to VIP or PodIP?
- Does EndpointSlice have ready endpoints on the right port/family?
- Is the source Pod denied by egress policy?
- Is the destination Pod blocked by ingress policy?
- How does a same-node endpoint compare against a remote-node endpoint?
- Are TCP SYN and replies observed on both sides?

### 14.3. ESTABLISHED Does Not Prove HTTP/gRPC Succeeded

An `ESTAB` TCP socket does not prove TLS certificates, ALPN, HTTP status, gRPC methods, or database/upstream completion. If debug `curl` gets 200 while the real app times out calling the API, inspect **request path/size, timeouts, retries, keep-alive, HTTP/2 multiplexing, and application workers**.

### 14.4. Do Not Use `ping` Against a ClusterIP to Conclude

A Service VIP may not reply to ICMP Echo. `ping VIP` failing **does not prove** TCP/8080 fails. Use a low-impact TCP/application probe on the right Service port when permitted; pinging a PodIP likewise does not prove the app is listening.

## 15. TLS, mTLS, and HTTP: When a Toolbox Produces Different Results from the App

Even the right source IP/route is insufficient. At TLS/HTTP layers, a debug image may differ from the application in:

- **SNI/hostname** and HTTP `Host`/`:authority` values.
- **CA trust store** and certificate rotation.
- **Client certificates** for mTLS; an ephemeral container does not automatically get the app's mounted secrets.
- **ALPN**: HTTP/1.1, HTTP/2, gRPC.
- **Proxy settings**: `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`, or runtime proxy config.
- **Connection reuse/timeouts**: HTTP pools, keepalive, deadlines, retry budgets.
- **Service mesh**: workload identities/selectors, UID/cgroup-based outbound sidecar interception, mTLS authorization.
- **IPv4/IPv6 selection**: the app may prefer AAAA or have a different address cache from `curl`.

### 15.1. Testing TLS with Proper SNI Without Disabling Verification

~~~bash
# Approved endpoint only; openssl binary must exist in the image.
openssl s_client -connect api.shop.svc.cluster.local:443 \
  -servername api.shop.svc.cluster.local \
  -verify_hostname api.shop.svc.cluster.local \
  -verify_return_error </dev/null
~~~

If mTLS requires a client identity absent from the debug image, a handshake failure does not automatically prove the app fails. **Never copy private keys/tokens into a debug Pod** or use `curl -k` to ignore TLS validation in official findings.

### 15.2. Pinning an IP While Preserving Hostname to Separate DNS from TLS

~~~bash
# Illustrative only when VIP:443 actually serves HTTPS and testing is permitted.
curl --resolve api.shop.svc.cluster.local:443:10.96.20.50 \
  --connect-timeout 3 --max-time 8 -sS \
  -o /dev/null -w 'http=%{http_code} remote=%{remote_ip}\n' \
  https://api.shop.svc.cluster.local/health
~~~

`--resolve` skips DNS lookup for that hostname/port while preserving the URL hostname for SNI/Host. It **does not disable** NetworkPolicy, Service translation, or TLS verification. The test opens a new connection from the debug process rather than reusing the app's socket.

### 15.3. Debug Pod “HTTPS OK” Cannot Refute an App Failure

If the debug Pod has a different CA, API token, request URL, or bypasses a sidecar, HTTP 200 does not prove **`web-7a`** is authorized and trusts the same certificate. Compare application logs, request IDs, TLS alerts, and backend/proxy logs.

## 16. NetworkPolicy: Why a Successful Debug Pod Says Nothing About the Source Pod

Kubernetes NetworkPolicy can select **Pod labels + namespace labels** and enforce **egress on the source Pod / ingress on the destination Pod**. If the CNI enforces them, two sources with different labels can have **different connectivity permissions**.

~~~text
Pod web-7a:
  labels: app=web
  egress policy: allows only DNS and api:9090

Pod netdiag-case-01:
  labels: purpose=network-triage
  does not match the same policy

Both call api:8080:
  Outcomes may DIFFER despite sharing the same Kubernetes namespace.
~~~

### 16.1. Read Policies Without Modifying Them

~~~bash
kubectl -n shop get networkpolicy -o yaml

# If source and target Pods are in different namespaces, inspect both.
kubectl -n backend get networkpolicy -o yaml
~~~

Do not assume NetworkPolicy is enforced by every CNI, or that a cluster uses only standard Kubernetes NetworkPolicies. **CNI-specific/global policies**, service mesh authorization, and cloud firewalls may also exist.

### 16.2. Be Careful with “Control” Labels

Giving a debug Pod `app=web` might make it match a policy, yet can also cause **Deployments/Services/monitoring/mesh policies** to select the new Pod by mistake. Never arbitrarily add production labels to debug Pods; use **flow telemetry or the source Pod itself** when high fidelity is required, and note policy differences clearly in your report.

### 16.3. DNS and Backend Are Two Separate Flows

A Pod may be blocked on UDP/TCP 53 to DNS even when the backend TCP port is allowed, or resolve DNS yet be blocked on `targetPort` by backend ingress policy. Identify the **real destination at policy evaluation time**, which may differ from VIP:port due to Service mapping and CNI implementation. Do not guess pre/post-DNAT enforcement from a single policy YAML.

## 17. Same-Node vs. Cross-Node: A Debug Pod Must Sit on the Right Node When Needed

Suppose `web-7a` is on `node-a`; backend `api-b` on the same `node-a` responds, whereas `api-a` on `node-b` times out.

There is reason to investigate **node-to-node PodCIDR routes, overlay/underlay, CNI agents, firewalls, and MTU/PMTU**, though the exact failure point is not yet certain.

### 17.1. Why a Randomly Scheduled Debug Pod Skews Conclusions

If a new debug Pod lands on `node-b`, it may reach `api-a` **locally within node-b**, whereas `web-7a` must traverse **node-a → node-b** and fails. Success from node-b **does not refute** a cross-node issue.

### 17.2. Compare Tests via a Node Matrix

| Source | Destination | Same node? | Results to record |
| --- | --- | --- | --- |
| `web-7a` on `node-a` | `api-b` on `node-a` | Yes | TCP/HTTP/timeout |
| `web-7a` on `node-a` | `api-a` on `node-b` | No | TCP/HTTP/timeout |
| Approved diag Pod on `node-a` | `api-a` on `node-b` | No | Control; must compare labels/policy |
| Approved diag Pod on `node-b` | `api-a` on `node-b` | Yes | Control; not equivalent to `web` |

Placing a control Pod on a specific node constitutes **creating a new resource / scheduling constraint**, requiring authorization and assurance against impacting running workloads. Never schedule privileged DaemonSets or node debug Pods just to compare a few packets.

### 17.3. Service Load Balancing Can Mask the Real Endpoint

A long-lived HTTP/2/gRPC connection may stay pinned to one backend; sending multiple requests does not guarantee rotating endpoints. To identify the backend, use request IDs, backend logs, CNI flow telemetry, or connection tuples—never infer from request counts.

## 18. Right-Layer Packet Capture and Limiting Impact

A Pod → Service → Pod flow can change addresses after Service translation:

~~~text
Inside Pod web before/near socket:
  PodIP 10.244.1.12 -> VIP 10.96.20.50:8080

After endpoint mapping:
  PodIP 10.244.1.12 -> Pod api-a 10.244.2.21:9090

On a tunneled underlay:
  NodeIP node-a -> NodeIP node-b (outer headers)
  PodIP -> PodIP (inner headers)

Inside Pod api-a:
  PodIP:9090 receives SYN/HTTP; source may have been SNATed
~~~

Some eBPF implementations rewrite packets at socket/tc/XDP hooks, so tuples seen at each point **differ from classic iptables DNAT**. Before reading a pcap, verify the **actual CNI/dataplane mode and interfaces**.

### 18.1. Brief Capture Inside a Netns When Authorized

If the toolbox includes `tcpdump` and has minimum required privileges; **do not add `NET_ADMIN`/`privileged` by default**:

~~~bash
# RUN ONLY AFTER APPROVAL, with source/destination in authorized scope.
# Capped at 100 packets, 8 seconds, snaplen 128 bytes.
timeout -s INT 8 tcpdump -ni eth0 -c 100 -s 128 \
  'tcp and (host 10.96.20.50 or host 10.244.2.21)'
~~~

Images/PodSecurity may disallow opening packet sockets due to missing capabilities. **Permission denial is not an app connectivity failure**. Use approved node agents/observability instead of ad-hoc privilege escalation.

### 18.2. Node Captures May Miss Pod Inner IPs

The underlay shows only NodeIP-to-NodeIP when encapsulated. Same-node flows may never traverse the physical NIC. Never conclude no request occurred solely because node `tcpdump -i eth0` sees nothing. Pick the right Pod interface/tunnel/tracepoint for the CNI.

### 18.3. Capture Drops and TLS Privacy

`tcpdump` can report `packets dropped by kernel`; NIC/driver/SPAN may also drop copies prior to capture. **A pcap missing SYN-ACK does not prove a router dropped it** if the collector lost packets. Avoid saving payloads/credentials; use small snaplen, tight filters, limited retention, and encrypt files per policy.

### 18.4. Do Not Run Pcap When Metadata Already Proves the Fault

If a Service selector misses Pod labels and EndpointSlices are empty, a broad packet trace adds nothing. Prioritize **discriminating evidence** before creating debug containers or running captures.

## 19. Nine-Step Practical Workflow: Evidence-Based Troubleshooting

### Step 1 — Record the Verbatim Error and the Question to Answer

Record application URL/RPC, original DNS/TCP/TLS/HTTP error, UTC timestamp, request/trace ID, source Pod name/UID/IP/node, and target Service/backend. Choose a concrete question like “Can Pod `web` complete TCP to Service VIP:8080?” or “Do only endpoints on `node-b` time out?” rather than “cluster network slow”.

### Step 2 — Verify Cluster/Namespace and Existing Logs

Use `kubectl config current-context`, `get pods -o wide`, `get svc`, `get endpointslices`, `get networkpolicy`, `logs --tail/--since`. Do not create a debug Pod if selectors, ports, readiness, or logs already point to the issue.

### Step 3 — List Candidate Measurement Points to Reproduce the Request

Record the context axes:

| Axis | Application Pod | Expected measurement point |
| --- | --- | --- |
| Kubernetes namespace | `shop` | Same? |
| Pod UID/IP | `web-7a` / `10.244.1.12` | Ephemeral: same PodIP; new Pod: different |
| Node | `node-a` | Same node for new Pod? |
| Pod labels/NetworkPolicy | `app=web` | Does debug process/Pod policy differ? |
| Network namespace | `web-7a` netns | Exec/ephemeral same; new Pod different |
| DNS | `dnsPolicy`, search, nameserver | Same `resolv.conf` and resolver runtime? |
| Process/filesystem | App binary/CA/secret/proxy | Does ephemeral differ? |
| Service mesh | Sidecar/UID/cgroup policy | Is debug traffic intercepted like the app? |

### Step 4 — Pick the Lowest-Impact Measurement

If the app image has tools, try `kubectl exec` in the exact container. If it lacks tools and you need **exact PodIP/netns**, propose an ephemeral container with approval. If you need a control source, propose a standalone Pod with clear labels/node/SA. If host/CNI proof is needed, read authorized node telemetry before requesting node debug.

### Step 5 — Check DNS, Routes, Then TCP Without Inverting Conclusions

In the right source context, capture DNS name/RCODE, PodIP/routes, Service/EndpointSlice, and TCP connect to Service:port. Probe direct `PodIP:targetPort` only if you account for differences in Host/SNI/mesh. Never disable TLS certificate validation or open NetworkPolicies just to “make tests pass”.

### Step 6 — Compare Application vs. Debug Process

Place results side-by-side: source IP, remote IP, DNS answers, proxy, CA/client certificate, TLS SNI/ALPN, HTTP method/path, timeouts, and responses. A `curl` 200 from an ephemeral container **does not** refute a gRPC deadline in the app process because the two tests have different workloads and client configs.

### Step 7 — When Needed, Verify Forward and Return Paths

Compare source-node and destination-node telemetry, TCP SYN/SYN-ACK, Service translation, CNI policies, and backend listeners. Record capture points/drops. With eBPF CNIs or meshes, address translation and policy enforcement points differ from traditional iptables.

### Step 8 — Assess the Impact of the Debug Tool Itself

Record who created the ephemeral/Pod, image digest, RBAC, timestamp, CPU/memory footprint, request count, and runtime duration. Do not leave debug processes running or deploy out-of-scope debug DaemonSets.

### Step 9 — Conclusion, Approved Cleanup, and Change Proposal

A solid conclusion reads: “Observed X from exact Pod, logs Y on backend, Z unverified.” A **new** debug Pod can be cleaned up with owner approval after archiving evidence; an ephemeral container **cannot be deleted separately from the Pod spec like a temporary Pod**. Never delete a production Pod solely to remove an ephemeral container. Any proposed policy/service/config fix requires an owner, baseline, canary, and rollback.

## 20. Sixteen Diagnostic Scenarios with Solutions

### Scenario A — Distroless Image Lacks a Shell

**Facts:** `kubectl exec web-7a -c app -- sh` reports missing executable. App logs still record an HTTP timeout.

**Analysis:** this is a **missing shell/tool binary**, not proof of DNS/route failure. Prioritize API/logs; if you must inspect the exact Pod netns, use an approved ephemeral image with valid permissions. Do not install a shell into the production image by guesswork.

### Scenario B — Standalone Debug Pod OK, App Pod Times Out

**Facts:** `netdiag-case-01` calls `api:8080` and gets 200, while `web-7a` times out. `web` carries `app=web` selected by an egress NetworkPolicy, whereas `diag` has `purpose=triage`.

**Analysis:** the two sources have **different NetworkPolicy contexts**. Debug Pod OK only proves a path from the debug Pod. Read policy selectors/CNI flow logs and probe from `web` when allowed; do not blame “app code bug” merely because the debug Pod passed.

### Scenario C — Ephemeral Shares PodIP, Yet App PIDs Are Invisible

**Facts:** Debug container in `web-7a` sees `eth0` and routes, yet `ps` lists only the debug shell even with `--target=app`.

**Analysis:** the runtime may not support process namespace targeting, or procfs/permissions restrict visibility. The network namespace can still be shared cleanly. Do not conclude app PIDs died; verify app logs/health and runtime behavior.

### Scenario D — Ephemeral Curl Fails Certificate Verification, App Calls API Fine

**Facts:** App mounts a corporate CA secret; the ephemeral image lacks that volume/cert. Ephemeral `curl` reports `unknown issuer` while app logs show HTTP 200.

**Analysis:** **different trust stores**. Ephemeral failure does not prove the cert chain is broken for the app. Do not disable verification or copy private keys; compare CA/SNI/chains safely.

### Scenario E — Ephemeral Connects, Yet App Is Denied by Service Mesh

**Facts:** App process runs under UID 1000 and sidecar proxy policy blocks outbound; ephemeral process under another UID hits different capture rules and gets `curl` 200.

**Analysis:** same PodIP/netns yet different **UID/cgroup/proxy interception**. Inspect mesh authorization/sidecar logs, identity, and rule matching for the app flow. Do not declare NetworkPolicy ruled out solely from ephemeral `curl`.

### Scenario F — Debug Pod Lands on a Different Node from Failing Pod

**Facts:** `web` runs on `node-a`, `diag` is scheduled onto `node-b`; `diag`→`api-a` on `node-b` succeeds while `web`→`api-a` on `node-b` times out.

**Analysis:** `diag` may use a **same-node path**, while `web` goes cross-node. This is not an equivalent control. Compare node placement and test the exact source/remote-node path when authorized.

### Scenario G — Service Has a VIP, Zero Ready Endpoints

**Facts:** DNS in `web` resolves the Service VIP; EndpointSlices show no eligible backends because readiness failed or Service selector mismatches labels.

**Analysis:** metadata already proves missing backends. No need for a privileged debug Pod or node-wide packet capture; inspect probes, selectors/labels, and rollouts.

### Scenario H — Backend Binds Loopback Only

**Facts:** Backend app listens on `127.0.0.1:9090` inside its Pod. Ephemeral inside the backend can curl `localhost:9090`, whereas `web` calling `PodIP:9090` gets refused.

**Analysis:** local loopback success **does not prove external reachability via PodIP**. Fix the listener bind appropriately with security review before changing.

### Scenario I — DNS Differs Between Diag and Web

**Facts:** `web` uses `dnsPolicy: None` with a custom nameserver; `diag` uses default `ClusterFirst`. `web` gets NXDOMAIN while `diag` gets ClusterIP.

**Analysis:** DNS configurations differ, so `diag` queries cannot prove `web` DNS works. Read `web`'s `resolv.conf` and app resolver, compare DNS policies, and only then check CNI DNS egress.

### Scenario J — DNS Timeout Due to Source Egress Policy

**Facts:** App Pod is selected by egress default-deny; DNS UDP/TCP 53 is not allowed along the cluster DNS path. Same-Pod ephemeral also times out, whereas a differently labeled `diag` Pod resolves fine.

**Analysis:** matches **Pod-level egress policy**. Verify CNI enforcement, DNS target/port, and flow logs. Propose a minimal rule via the owner rather than deleting the policy.

### Scenario K — Port-Forward OK, Yet Web → Service Times Out

**Facts:** An engineer runs `kubectl port-forward` to the backend and gets HTTP 200; `web`→Service VIP times out.

**Analysis:** `port-forward` takes a **different control/tunnel path**, testing neither Service NAT nor `web`'s CNI/Pod policy. The app may be healthy while dataplane/policy fails. Still require a probe from `web` or flow telemetry.

### Scenario L — Copy-To Pod Has Different State and Misleads

**Facts:** `kubectl debug --copy-to` spawns a new Pod on another node without exact env/volumes, yet retains labels matching the Service selector.

**Analysis:** the copied Pod does not match the failing Pod's state/network, and matching labels can inadvertently enroll it as a backend. Isolate labels/side effects, compare Pod UID/node/image/config, and avoid ad-hoc copies in production.

### Scenario M — Ephemeral Raises Memory/Response Latency

**Facts:** In a resource-constrained Pod, a debug image runs packet capture and multiple requests, after which app latency climbs.

**Analysis:** debugging tools can cause **resource contention** and worsen an incident. Stop authorized collection tasks, shorten capture duration/output, and monitor memory/OOM. Never let “debug succeeded” mask process overhead.

### Scenario N — RBAC/Admission Rejects Ephemeral

**Facts:** `kubectl debug` returns `Forbidden` or PodSecurity rejects the security context; `kubectl auth can-i` denies updating the subresource.

**Analysis:** this is an **authorization/policy boundary**, not a network fault of the web Pod. Do not bypass it via `privileged`/`hostPath` or another service account. Fall back to logs/API or ask the owner for approved observability.

### Scenario O — Only the IPv6 Service Path Fails

**Facts:** Dual-stack Service: `curl -4` in `web` succeeds while `-6` times out. The `diag` Pod is IPv4-only and reports inability to reproduce.

**Analysis:** `diag` is no control for IPv6. Check source IPv6 address/route, Service AAAA, EndpointSlice addressType IPv6, dual-stack CNI/policy, and return path. Never declare “Service is completely healthy”.

### Scenario P — HTTP/2/gRPC Deadline in App While Curl `/health` Succeeds

**Facts:** Debug process sends GET `/health` and gets 200; the app uses gRPC HTTP/2 with mTLS client cert and hits `DEADLINE_EXCEEDED` on a heavy method.

**Analysis:** different **protocol, deadline, method, CA/client identity, and workload**. Require gRPC logs, ALPN, TLS/mTLS authorization, backend concurrency/DB dependencies, and request traces—not mere TCP reachability.

## 21. Sample Investigation Report and Test Reliability

~~~text
Incident ID / observer / UTC:
Original error, method/URL/port, request/trace ID:
Cluster/context, Kubernetes namespace:
Source Pod name/UID/IP/node, app container name:
Pod labels, service account, DNS policy, mesh sidecars:
Egress/ingress NetworkPolicy and CNI enforcement:
Service type/ClusterIP/port/targetPort:
EndpointSlice addresses/conditions/backend nodes:
App image/runtime, bind IP:port, proxy/CA/ALPN:
What must be proven (one concrete question):
Method used (API/logs, exec, ephemeral, or standalone Pod):
Approver, image digest, RBAC scope, duration:
Test source (PodIP/netns/node/labels/SA/UID):
CONTEXT ITEMS DIFFERING from app (DNS, env, mesh, TLS):
Command, timestamp, tool version, timeout:
DNS question, RCODE, A/AAAA/result:
IP route/source and target IP:port:
TCP connect/result, TLS/HTTP/gRPC status:
Backend request ID and process logs:
Timestamps across source/destination/sidecar:
Capture point/filter/snaplen/dropped packet stats:
Competing hypotheses H1 and H2:
Evidence supporting and refuting each hypothesis:
Debugging impact (CPU/memory/traffic):
Cleanup plan for control Pod (if any):
Remaining checks and conclusion limits:
If fix needed: owner/approval/baseline/canary/rollback:
~~~

### 21.1. Properly Scoped Example Conclusion

> At 02:10–02:12 UTC, Pod `shop/web-7a` on `node-a` failed to complete TCP connect to `api.shop.svc.cluster.local:8080`. DNS query from an ephemeral container inside that exact Pod returned ClusterIP `10.96.20.50`. The Service has ready endpoints on `node-a` and `node-b`. Probing from the ephemeral container to the `node-a` backend succeeded, whereas the `node-b` backend timed out; an independent debug Pod scheduled on `node-b` succeeded calling the `node-b` backend. These facts **support a cross-node path hypothesis (`node-a`→`node-b`)**, but do not yet pinpoint the failing hop, and ephemeral UID/mesh policy differences remain a caveat. Next step is correlating CNI flow logs, SYN/SYN-ACK, and the return path on both nodes at matching UTC timestamps. No policies modified or CNI restarted.

Report phrasing must separate **observed** (measured), **configured** (metadata), and **hypothesis** (unproven). A fresh debug Pod returning 200 is **insufficient** to write “application network OK” when the source Pod itself fails.

## 22. Twenty Self-Assessment Exercises with Answers

### Exercise 1 — Do Two Pods in the Same Namespace Share a Network Namespace?

`web-7a` and `netdiag-case-01` are both in Kubernetes namespace `shop`. Are the two Pods guaranteed to share `127.0.0.1` and source IP?

**Answer:** no. A Kubernetes namespace organizes API resources; each normal Pod gets its own network namespace/PodIP. Two containers in the **same Pod** typically share loopback/network namespace.

### Exercise 2 — When the Image Has No `sh`

`kubectl exec web-7a -- sh` reports executable not found. Is concluding “Pod has no route” right?

**Answer:** no. The image may be distroless, lacking a shell. Read app logs/Pod status; if exact netns access is needed, request approval for an ephemeral container with a vetted toolbox image.

### Exercise 3 — Does Ephemeral Create a New PodIP?

Adding an ephemeral container to `web-7a` assigns a second PodIP just for the debug container?

**Answer:** in the standard Pod model, no. Ephemeral shares the Pod network namespace/PodIP while bringing its own process and filesystem image.

### Exercise 4 — Does `--target` Mean Selecting a Network Namespace?

`kubectl debug --target=app` selects the app's network namespace, right?

**Answer:** no. Within the same Pod, the network namespace is already shared. `--target` requests process namespace targeting into the app container, subject to runtime support.

### Exercise 5 — App PIDs Invisible in Ephemeral

Ephemeral `ps` shows no app PID, yet `ss` shows a TCP listener. Did the app definitely die?

**Answer:** no. Process namespace/permissions may differ while the socket table remains shared in the Pod netns. Cross-check app/container status and logs.

### Exercise 6 — HTTP 200 from Debug Pod

A new debug Pod gets 200 from the API while Pod `web` times out. Can you rule out NetworkPolicy?

**Answer:** no. The debug Pod differs from `web` in labels, PodIP, node, service account, and policy. Inspect exact source/NetworkPolicy selectors or CNI flow logs.

### Exercise 7 — DNS Differs Due to `dnsPolicy`

Pod `web` has `dnsPolicy: None` and a custom nameserver, while the debug Pod uses `ClusterFirst`. Can you directly compare `nslookup` to conclude CoreDNS is broken?

**Answer:** no. Both Pods query different resolvers. Read `resolv.conf` inside `web` and record actual queries/RCODE.

### Exercise 8 — DNS Returns VIP, Yet HTTP Times Out

An ephemeral container in `web` resolves `api.shop.svc.cluster.local` to ClusterIP, yet `curl` times out. Next step?

**Answer:** read Service `port`/`targetPort`, all EndpointSlices/ready endpoints, policies, CNI path, and backend listener. DNS returned an answer, so you cannot blame DNS right away for the timeout.

### Exercise 9 — PodIP-Direct OK, Service VIP Fails

From the `web` Pod, `PodIP:9090` returns 200 while `Service:8080` times out. Is kube-proxy definitely broken?

**Answer:** not yet. Service mapping/endpoint selection/policy are suspect, though direct requests can bypass Host/SNI/mesh. Compare protocols, request identity, and dataplane telemetry.

### Exercise 10 — Port-Forward Succeeds

Port-forward from an admin workstation to the backend returns 200, while `web` Pod still times out. Does that prove the Pod→Service path is healthy?

**Answer:** no. Port-forward tunnels through the control channel rather than testing `web`'s CNI/Service VIP path.

### Exercise 11 — Debug Container Image Lacks Internal CA

App TLS succeeds while ephemeral `curl` reports unknown CA. Does that mean the app skips TLS validation?

**Answer:** no. The debug container has a different filesystem/trust store; safely compare app TLS settings and cert chains without drawing conclusions from `-k`.

### Exercise 12 — Same Pod Netns, Yet Different Mesh Interception

App UID 1000 is blocked outbound by the sidecar, while ephemeral with another UID succeeds. Are these results contradictory?

**Answer:** no. Meshes can enforce rules by UID/cgroup/process; inspect interception/authorization and app/sidecar logs.

### Exercise 13 — Debug Pod Scheduled onto Another Node

`web` is on `node-a`, debug Pod lands on `node-b`, and the backend is also on `node-b`. Does debug Pod success refute a cross-node issue from `node-a`?

**Answer:** no. The debug Pod takes a same-node path; compare source and destination nodes.

### Exercise 14 — Ephemeral Container Permissions

Which permissions must be verified before adding an ephemeral container to an existing Pod?

**Answer:** permissions on the `pods/ephemeralcontainers` subresource (update/patch depending on operation/client), RBAC, and admission/PodSecurity. Check `kubectl auth can-i`, and still obtain operational approval.

### Exercise 15 — Can Ephemeral Be “Cleanly Removed”?

After debugging, can you delete just the ephemeral entry from the Pod spec and keep the running Pod intact?

**Answer:** normally no. Ephemeral containers do not have a standalone delete lifecycle like a separate debug Pod; the entry persists in the Pod spec until the Pod is replaced. Never restart a production Pod just for cleanup outside change control.

### Exercise 16 — Control Pod Retaining Label `app=api`

Creating a diagnostic Pod labeled `app=api` in the same namespace—what is the risk?

**Answer:** Service selectors, NetworkPolicies, monitoring, and sidecar policies can treat it like an API workload; if ready, it could even enter the endpoint pool. Use approved labels and never imitate production labels lightly.

### Exercise 17 — Does TCP `ESTAB` Prove gRPC Succeeds?

Ephemeral has TCP `ESTAB` to the backend, yet the app hits gRPC deadlines. Is networking definitely innocent?

**Answer:** no. TCP `ESTAB` is transport only; check mTLS/ALPN/HTTP2, request size, backend pool, timeouts, and logs.

### Exercise 18 — Node Capture Sees No Packets

SYN from `web` appeared in backend app logs, yet `tcpdump` on `node-a`'s physical NIC saw no PodIP packet. Can you call it CNI packet loss?

**Answer:** no. Same-node traffic, overlay encapsulation, or eBPF hooks can prevent PodIPs from appearing on the NIC; also check collector drops and interface/filter choice.

### Exercise 19 — Does Ephemeral Need `NET_ADMIN` to Run `curl`?

The goal is checking DNS/TCP/HTTP; a colleague wants `privileged` + `NET_ADMIN` to install `tcpdump`. Is that necessary?

**Answer:** usually no. `curl`, `getent`, `ip route`, and basic socket inspection do not require elevated network privileges in most environments. Request minimal approved capabilities only when packet capture is genuinely required.

### Exercise 20 — Matching the Test to the Question

A user asks “Does the Service have ready endpoints?” and an engineer proposes deploying a debug DaemonSet on every node. Better choice?

**Answer:** read Service, EndpointSlices, and Pod labels/readiness via the Kubernetes API first. No DaemonSet is needed; escalate to Pod/ephemeral/node probes only when metadata and logs cannot answer the question.

## 23. Checklist Before Using a Diagnostic Pod or Ephemeral Container

- [ ] Recorded **verbatim error**, source Pod/namespace/node, UTC timestamp, and request ID.
- [ ] Know the exact **question** the test will confirm or refute.
- [ ] Read logs, Service, EndpointSlices, and NetworkPolicy before creating any debug resource.
- [ ] Remember that a Kubernetes namespace **differs** from a Pod network namespace.
- [ ] Did not confuse a standalone debug Pod's localhost with the app Pod's localhost.
- [ ] Checked whether the app image already has tools for `kubectl exec`.
- [ ] Understand `exec` spawns a new process and does not replay the app's exact TCP connection.
- [ ] If using ephemeral, understand it shares PodIP/netns while differing in container image/filesystem/env.
- [ ] Did not treat `--target` as a network namespace selector.
- [ ] Checked process namespace support when app PIDs must be viewed.
- [ ] Verified RBAC `pods/ephemeralcontainers`, admission, PodSecurity, and approval scope.
- [ ] Used only trusted/approved toolbox images without adding `privileged`/`hostNetwork`/`NET_ADMIN` on my own.
- [ ] Understand ephemeral entries cannot be removed standalone from Pod spec and consume shared resources.
- [ ] When creating a control Pod, recorded its new PodIP, node, labels, service account, and `dnsPolicy`.
- [ ] Did not treat a control Pod in the same Kubernetes namespace as equivalent to the source Pod.
- [ ] Did not copy labels that would cause production Services to select the debug Pod.
- [ ] Checked service mesh interception, proxy vars, and TLS/CA/client-cert differences.
- [ ] Read `resolv.conf` and DNS answers in the exact source context.
- [ ] Distinguished DNS NXDOMAIN/SERVFAIL/REFUSED/timeout from TCP timeout.
- [ ] Recorded Service type, ClusterIP, Service port, and backend `targetPort`.
- [ ] Read **all EndpointSlices** and endpoint readiness/conditions when relevant.
- [ ] Did not treat `ip route get` as proof that Service VIP mapping works.
- [ ] Did not treat `kubectl port-forward` OK as proof the Pod→Service path is healthy.
- [ ] Separated same-node and cross-node when testing different backends.
- [ ] Did not treat debug `curl` 200 as proof that app mTLS/gRPC/HTTP2 are completely healthy.
- [ ] Capped timeouts and request counts, avoiding port scans and load tests.
- [ ] When capturing, picked the exact interface/netns, logged drop stats, and avoided self-escalation.
- [ ] Clearly separated **observed**, **configured**, and **hypothesis**.
- [ ] Prepared an owner-approved cleanup plan for any standalone debug Pod without deleting production Pods.
- [ ] Ensured every proposed Service/NetworkPolicy/CNI/mesh fix has baseline, canary, rollback, and approval.

**Lesson summary:** using a **diagnostic Pod or ephemeral container in the right context** is about choosing a **measurement point matching the real question**, not merely finding somewhere with `curl`. `kubectl exec` inspects inside an existing container; an ephemeral container provides tools in the **same Pod network namespace** when app images are minimal, yet does not replicate process identity, trust stores, or proxy/mesh behavior. A standalone diagnostic Pod serves well as a **control source** while differing in IP, node, labels, and policy; node debug and `port-forward` answer only specialized questions. Combining Kubernetes metadata with DNS/route/TCP/TLS/HTTP logs and brief source-accurate tests locates the failing hop with solid evidence and **without changing infrastructure by guesswork**.
