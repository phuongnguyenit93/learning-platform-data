# Comparing Configuration Inside a Process, Container, and Host Operating System

## Opening Objective and Scenario

An engineer checks a Linux server and sees `curl https://api.example.com` succeed, yet an application running inside a container on that exact same machine still reports `connection timed out`. In another case, an app inside a Kubernetes Pod connects to `http://127.0.0.1:8080` successfully while the same command on the host returns `connection refused`. Both results can be completely valid: **each command is running inside a different network context**.

In the **IP Configuration** chapter of the **NETWORK_TROUBLESHOOTING** module, this lesson guides comparing configurations from **the actual failing process → container or pod → host OS → external network**. The goal is pinpointing the failing segment using IP, routing, DNS, TCP, TLS, HTTP, packet captures, and logs, rather than modifying host config when the issue exists only in one network namespace, or blaming DNS when the real app routes through a proxy.

After this lesson, you will be able to:

- Distinguish **network namespace**, **mount namespace**, process-specific settings, and host settings.
- Read actual IP/interface, routes, DNS, `/etc/hosts`, listening sockets, proxy environment, and access policies where **the app actually runs**.
- Perform controlled checks on a Linux host, system processes, Docker/Podman, and Kubernetes pods; recognize `hostNetwork` or two containers sharing a network namespace.
- Diagnose why the host succeeds while a container fails, why a container reaches `localhost` internally while external callers cannot, or why one pod resolves DNS differently from another.
- Write conclusions backed by evidence and limitations, avoiding inferences based solely on `ping`, `nslookup`, or a single `curl`.

> **Principle:** A test represents the application only when you identify the **execution point, namespace, interface, source address, destination address, domain name, proxy, transport, and timestamp**. "Same physical machine" does not mean "same network path."

## 1. Four Context Layers Frequently Confused

A process may inherit the host's network or live in its own network namespace. Containers typically use multiple namespace types; container and host can share the Linux kernel while having completely separate interfaces, routes, and sockets. In addition, a process carries its own configuration via environment variables, files, DNS caches, or networking libraries.

| Context | Usually Determines What? | What to Cross-Check With? |
| --- | --- | --- |
| **Application process** | Exact target URL/port, HTTP proxy, `NO_PROXY`, runtime resolver, DNS cache, IPv4/IPv6, timeouts, TLS trust, socket bind | PID, app logs, runtime config, redacted env vars, request/trace IDs |
| **Network namespace** | Interfaces, IPs, routing/rule tables, neighbors, listening ports, namespace-scoped netfilter & network state | `readlink /proc/<PID>/ns/net`, `ip addr`, `ip route`, `ip rule`, `ss` inside that namespace |
| **Process filesystem/mount** | `/etc/resolv.conf`, `/etc/hosts`, `/etc/nsswitch.conf`, CA files, app config | Read files **from the exact process's root/mount view** or a shell in the target container |
| **Host and external infrastructure** | Veth/bridge, NAT, firewall, CNI, published ports, VPN, uplink, VLAN, host DNS/routes, network policies | Docker/Podman/container runtime, `ip link`, host routes/firewall/logs, Kubernetes CNI and telemetry |

**A network namespace does not contain everything affecting connectivity.** For example, two processes **sharing a network namespace** share basic interfaces and routing tables, yet can still use different proxies, resolvers, app logic, or CA certificates. Conversely, two containers on the same host usually have separate network namespaces; `127.0.0.1` results in one do not apply to the other.

~~~text
                  Application process P
       URL / DNS cache / proxy / timeout / TLS
                           |
                           v
                  Network namespace N
      lo, eth0, IP, neighbor, route, socket, netfilter
                           |
                     veth / CNI / NAT
                           |
                           v
                  Host network namespace H
      bridge, physical interface, route, policy, firewall
                           |
                           v
               Gateway / target network / service

  DNS and hosts files: also depend on P's mount/root filesystem.
  Every path has exceptions: --network host, hostNetwork,
  user-mode networking, proxies, overlays, or network policies.
~~~

The diagram depicts the **common** path, not a rigid rule across every container runtime. Rootless Docker, Docker Desktop, Kubernetes with CNI/eBPF, service meshes, and Windows/WSL2 environments may forward packets or enforce policies differently from a simple bridge/NAT model.

### Understanding `127.0.0.1` and `0.0.0.0` Properly

- `127.0.0.1` is loopback of the **current network namespace**. A program inside a container normally cannot reach a service on the host's `127.0.0.1` by calling `127.0.0.1`.
- A service binding `127.0.0.1:8080` inside a container accepts only loopback connections within that namespace unless a special forwarding mechanism exists. Publishing a port on the host **does not automatically make** a loopback-bound app inside accessible via the container's interface.
- A service binding `0.0.0.0:8080` typically listens on all eligible **IPv4** addresses in that namespace, yet can still be blocked by firewalls, network policies, routes, or runtime port mappings.
- `::1` and `::` correspond to IPv6 loopback and wildcard listen addresses; dual-stack behavior of an IPv6 socket depends on app and OS settings. Do not assume a `::` socket also accepts IPv4.
- `localhost` is a hostname that may resolve to `127.0.0.1`, `::1`, or another choice per application; always record the actual connected IP.

## 2. Standardize Tests Before Comparing Host and Container

First describe the **business symptom** along the actual path:

| What to Record | Concrete Example |
| --- | --- |
| Process / workload | Service `payment-api` in container `app` of pod `payment-api-abc` |
| Source vantage | Pod IP, node, Kubernetes namespace, interface, and source address at error time |
| Logical target | `https://api.example.com:443/orders`, HTTP method, and test action |
| Connection target | Actual IP, A/AAAA, TCP vs QUIC/UDP, whether proxy/mesh participates |
| Symptom | Pre-TCP timeout, cert check failure, HTTP 503, wrong response, or business error |
| Timestamp | Date/time, timezone, frequency, last known success |
| Control point | Same endpoint from host, another container, or another pod with differing variables noted |
| Evidence | Exit code, stderr, remote IP, DNS/TCP/TLS timings, logs, request ID |

Hostnames like `example.com` and IPs `203.0.113.10`, `192.0.2.10`, `198.51.100.10`, `2001:db8::10` here are **documentation values**, not real test targets. Only run tests against authorized endpoints, accounts, and environments. For APIs with side effects, use health endpoints or approved safe test requests.

### What Must Be Kept Identical

Between two tests, keep **scheme, hostname, port, path, method, timestamp, expected response**, and where possible proxy/TLS policy identical. If you change `https://api.example.com` on the host to `http://203.0.113.10` in the container, you simultaneously changed DNS, TLS, SNI, HTTP Host, default port, and possibly the backend. The result cannot isolate which variable caused the difference.

**Reporting rule:** "Host succeeds, container fails" is only the starting point. To conclude container networking is at fault, confirm both are hitting the **same logical service** under controlled conditions.

## 3. Reading a Process's Network Namespace on Linux

### 3.1. Identify the Real PID and Namespace

Suppose the application is a systemd-managed service; replace `example.service` with the real name:

~~~bash
# Identify service main PID and systemd-level network isolation settings
systemctl show example.service \
  -p MainPID -p PrivateNetwork -p NetworkNamespacePath

# From host shell, record network namespace of shell and host PID 1
readlink /proc/self/ns/net
readlink /proc/1/ns/net

# Example once PID 4242 is confirmed as the target process
APP_PID=4242
readlink /proc/$APP_PID/ns/net
~~~

Output typically looks like `net:[402653XXXX]`. Two symlinks with the **same namespace inode** show the processes share the same network namespace at measurement time. Different inodes indicate different namespaces. **Never use `/proc/1` inside a container assuming it refers to host PID 1**: container PID namespaces make `/proc/1` the first process inside the container.

Record whether a PID belongs to the host OS or inside a container; PIDs change across restarts. `ip netns list` usually lists only **named network namespaces** managed by iproute2, omitting most container namespaces. An empty list does not prove the machine has no separate netns.

### 3.2. Read IPs/Routes from Host and from the PID's Namespace

~~~bash
# HOST VIEW: read-only current state
ip -br link
ip -br -4 addr
ip -br -6 addr
ip -4 route
ip -6 route
ip rule show
ip -4 route get 203.0.113.10
ss -lnt

# NETWORK NAMESPACE VIEW OF PROCESS 4242
# Requires suitable privileges to enter namespace. Modifies nothing.
APP_PID=4242
sudo nsenter -t "$APP_PID" -n -- ip -br addr
sudo nsenter -t "$APP_PID" -n -- ip -4 route
sudo nsenter -t "$APP_PID" -n -- ip -6 route
sudo nsenter -t "$APP_PID" -n -- ip rule show
sudo nsenter -t "$APP_PID" -n -- ip -4 route get 203.0.113.10
sudo nsenter -t "$APP_PID" -n -- ss -lnt
~~~

`nsenter -n` executes **inspection commands** inside the target process's network namespace, yet does not switch the filesystem, environment variables, user ID, or application logic. Specifically, running `nsenter -n -- getent hosts ...` without entering the mount namespace may still read the host's `/etc/resolv.conf`; that is **not** an equivalent DNS test to the target process.

**A process's routing table differing from the host's is not automatically an error:** bridged containers normally have their own IP and default gateway while the host routes to the bridge and uplink. What must be verified is whether **a valid route exists to the destination IP, the gateway/next hop is reachable, which IPv4/IPv6 source is chosen, and whether policy blocks it**.

If the app explicitly binds a source IP, uses a VRF, policy-routes by UID, packet mark, or socket options, a plain `ip route get <IP>` is only a **prediction for one context** and may not reflect the live socket's route. For deep investigation, supply source address, UID/mark (if known), live connections, and network/app traces. Do not declare routing broken from one generic route command.

### 3.3. DNS Configuration Viewed from the Process's Filesystem

~~~bash
# Host files
cat /etc/resolv.conf
cat /etc/nsswitch.conf
cat /etc/hosts

# Read from the root filesystem seen by the target process.
# May require privileges and files may be absent in minimal images.
APP_PID=4242
sudo cat /proc/$APP_PID/root/etc/resolv.conf
sudo cat /proc/$APP_PID/root/etc/hosts
sudo cat /proc/$APP_PID/root/etc/nsswitch.conf
~~~

`/proc/$APP_PID/root/...` lets you inspect the root filesystem attached to the process, yet an app might still use a different resolver: runtime DNS caches, DoH, custom DNS settings, non-standard files, or a proxy resolving on its behalf. `/etc/resolv.conf` may also be a symlink, bind mount, or runtime-generated file. Combine **config files + name lookup in the real environment + app logs**.

On Linux, `getent ahosts api.example.com` uses the system library resolver (NSS in the applicable context), whereas `dig` queries DNS directly per tool config; both can differ due to `/etc/hosts`, search domains, caches, or app libraries. Java/Go/Node/Python processes may cache or pick resolvers/IPv4/IPv6 differently from `getent`. Check the **actual failing client** before asserting DNS is verified.

## 4. Comparing Docker or Podman Containers Against the Host

### 4.1. Identify the Network Mode First

Example container named `webapp` on Docker:

~~~bash
# Read only needed attributes; avoid printing full inspect
# because broad metadata may expose secret environment variables.
docker inspect --format '{{.State.Pid}} {{.HostConfig.NetworkMode}}' webapp
docker inspect --format '{{json .NetworkSettings.Networks}}' webapp

# View published ports on runtime/host, if any
docker port webapp

# View Docker-managed networks
docker network ls
~~~

Similarly, with Podman use `podman inspect`, `podman port`, and `podman network ls` where supported. Check the exact network mode: bridge, host, none, user-defined network, shared container network namespace, or rootless mode. Running container management tools may require elevated privileges; use only granted permissions.

| Network Type / Component | What Typically Happens | What to Check |
| --- | --- | --- |
| Docker bridge | Container has its own IP and route via bridge/veth; NAT or port publish depending on direction | Container IP/route, veth/bridge, host forwarding/firewall/NAT |
| User-defined bridge | Containers on the same network resolve names via Docker-provided DNS | Network membership, actual DNS inside container, and target port |
| `--network host` on compatible Linux | Container shares host network namespace | Mounts, proxy, DNS files, app settings, and permissions may still differ |
| `--network none` | No external network connectivity by default, usually loopback only | Whether this matches intended design |
| Sharing namespace with another container | Two containers share loopback/interfaces/socket port space | Sidecar and main container can still differ in filesystem, resolver, proxy |
| Rootless, Docker Desktop, WSL2 | A VM or user-mode forwarder may sit between host and container | Clarify whether "host" means Windows/macOS, Linux VM, or which namespace |

Docker may configure an internal resolver `127.0.0.11` on runtime-managed networks; this is a **container-context resolver**, not the host's general DNS server. Never flag `127.0.0.11` as a DNS misconfiguration when it is part of that Docker network's design.

### 4.2. Run Commands Directly Inside the Container

~~~bash
# Commands work only if the image includes a shell and corresponding binaries.
docker exec webapp sh -c 'ip -br addr; ip route; cat /etc/resolv.conf'
docker exec webapp sh -c 'cat /etc/hosts; getent hosts api.example.com'
docker exec webapp sh -c 'ss -lnt'

# Get container's host PID if cross-checking netns from the host
docker inspect --format '{{.State.Pid}}' webapp
~~~

Not every image includes `sh`, `ip`, `ss`, `getent`, or `curl`; distroless images may contain only an application binary. Missing tools **do not** mean container networking is broken. Inspect the namespace via the host PID using host tools, runtime telemetry, or ops-approved debug methods. Never install packages, add privileges, or modify production images merely to run commands.

If the container has `curl`, run the **exact same URL**, method, and checks as on the host:

~~~bash
# From HOST
curl -sS -o /dev/null \
  -w 'status=%{http_code} remote=%{remote_ip} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' \
  --connect-timeout 4 --max-time 15 https://api.example.com/health

# From CONTAINER
docker exec webapp curl -sS -o /dev/null \
  -w 'status=%{http_code} remote=%{remote_ip} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' \
  --connect-timeout 4 --max-time 15 https://api.example.com/health
~~~

Replace `/health` with an authorized path. `status=000` only means `curl` did not receive a valid HTTP status; **exit code and stderr** distinguish name resolution, TCP, TLS, or timeout errors. `curl` timestamps are cumulative from request start; never interpret them as independent per-phase durations.

**Note:** Identical `curl` results do not guarantee the app process uses the same proxy, CA, or DNS cache. `curl` may read shell proxy variables and use a different trust store than the app runtime. The goal is identifying **where equivalent tests match and where they diverge**.

### 4.3. Why Can the Host Reach a Published Port When the Container Cannot (or Vice Versa)?

Suppose the runtime publishes `8080:8080`. These are two distinct perspectives:

~~~text
           Host namespace                      Container namespace
       curl http://127.0.0.1:8080                     ...
                    |                                  |
          publish port / DNAT / proxy                  |
                    |                                  |
                    +--------------------------► 172.x.x.x:8080
                                                   │
                                          App listen 0.0.0.0:8080?

If app listens only on 127.0.0.1:8080 inside the container,
paths from the host to the container interface IP usually miss that listener.
~~~

Check `ss -lnt` inside the container and `docker port` on the host; never infer from a published port that the process listens on the right address. If the app listens on `0.0.0.0:8080` and the host still cannot reach it, inspect port mappings, host bind address, NAT/firewalls, forwarding paths, and runtime logs. Container port and host port can differ, e.g., `127.0.0.1:18080 → container:8080`.

Connecting from inside the container to `127.0.0.1:8080` tests only the listener **inside that container namespace**, not the host-published port. If Docker Desktop or rootless setups use custom forwarding, identify the exact probe point instead of assuming all traffic crosses a standard Linux host Docker bridge.

## 5. Kubernetes: Distinguishing Container, Pod, Node, and Service

### 5.1. Containers in a Pod Share a Network Namespace

In standard Kubernetes architecture, **containers within the same Pod share a network namespace**: they see the same Pod IP, interfaces, and `localhost`. This lets an app and sidecar talk via `127.0.0.1:<port>` when configured properly, while also preventing two processes from binding the same address/TCP port in that namespace.

However, containers still keep separate filesystems, environment variables, credentials, and app configurations. **DNS files or proxy settings can differ by mount/env var** even among containers in the same Pod sharing IP/routes.

| Test Point | What Is Tested | Common Misinference |
| --- | --- | --- |
| Command on **node** | Node's network namespace and DNS/routes | Success does not prove a Pod on this node can reach it |
| `kubectl exec` into **app** container | App container's view: Pod netns plus app shell filesystem/env | May not mimic the app process's internal DNS cache/TLS/proxy |
| `kubectl exec` into **sidecar** | Same Pod netns, possibly different DNS files, env, CA, and egress rules | Sidecar `curl` working does not guarantee the app works |
| Another Pod in same Kubernetes namespace | Different network namespace; possibly different node, labels, policies, DNS | "Same Kubernetes namespace" does not mean same data path |
| Kubernetes **Service** | Name/ClusterIP/virtual service to endpoints after policy/load balancing | Reaching Service does not equal reaching an individual Pod IP, and vice versa |
| Pod `hostNetwork: true` | Uses the node's network namespace | `dnsPolicy` can still differ from host; inspect Pod spec |

A Pod may have multiple interfaces when secondary network plugins are used; this does not change the rule of **checking actual routes/sources inside the namespace**. On clusters with a service mesh, sidecar, or ambient proxy, app requests may undergo traffic interception, mTLS, or mesh policies; `curl` inside a debug container may not represent app traffic if it lacks matching redirects/policies.

### 5.2. Gathering Read-Only Data from Pods and Workloads

Illustrative example: namespace `demo`, pod `web-abc123`, container `app`; replace with actual names:

~~~bash
# Find the Pod and the exact node hosting the workload
kubectl get pod -n demo -o wide

# Inspect Pod configuration (including Pod IP, node, network, DNS policy)
kubectl get pod web-abc123 -n demo -o yaml

# When image supports shell and corresponding tools:
kubectl exec -n demo web-abc123 -c app -- sh -c \
  'ip -br addr; ip route; cat /etc/resolv.conf; cat /etc/hosts'

# Check how hostnames resolve inside the exact container
kubectl exec -n demo web-abc123 -c app -- getent hosts api.example.com

# Inspect listening sockets (when ss is available)
kubectl exec -n demo web-abc123 -c app -- ss -lnt

# Inspect Service and endpoints when issue involves a Service name
kubectl get svc -n demo
kubectl get endpointslice -n demo -l kubernetes.io/service-name=api -o wide
~~~

`kubectl get pod -o yaml` and `describe` can expose internal metadata, addresses, mounts, and references to Secrets. Extract only needed fields and redact sensitive identifiers when sharing; never dump full `env`, tokens, or secrets into reports.

Kubernetes `NetworkPolicy` can restrict traffic by pod labels, namespaces, destinations, and ports, **only when enforced by the CNI plugin** and matching policy selectors. Thus if two pods with different labels behave differently, inspect policies and CNI:

~~~bash
kubectl get networkpolicy -n demo
kubectl get pod web-abc123 -n demo --show-labels
~~~

Note that `NetworkPolicy` is one possibility, not a default answer for every timeout: DNS, CNI routes, NAT, nodes, service proxies, destination apps, or cloud firewalls may also be involved.

### 5.3. DNS and Services in Kubernetes

Pods typically receive `/etc/resolv.conf` generated by kubelet/runtime per `dnsPolicy` and `dnsConfig`. Under standard cluster policy, it points to Cluster DNS (commonly CoreDNS) and includes search suffixes like `<namespace>.svc.cluster.local`. **This is only a common default**; cluster domain, DNS IP, and `ndots` depend on live cluster config.

An app calling `api` in namespace `demo` may expand via search domains to Service name `api.demo.svc.cluster.local`. Running the same command on the node or outside the cluster will not necessarily resolve the short name `api` or reach the ClusterIP.

**Useful discriminating questions:**

1. How was the name expanded and which IP did it return **inside the app container**?
2. Does Pod `dnsPolicy` use Cluster DNS or node DNS? Is `hostNetwork` or custom `dnsConfig` set?
3. Did failure occur resolving the Service name, connecting to the ClusterIP, or connecting to the **endpoint Pod IP**?
4. Does the Service have valid endpoints and are they genuinely ready? Do policies, ports, or app listeners differ?
5. Does behavior depend on which node hosts the Pod, or on workload labels/policies?

A failed `curl` from the node to ClusterIP **is not enough** to declare the Service broken for Pods; not every deployment implements ClusterIP identically from the host. Conversely, `curl` to a Pod IP succeeding does not guarantee Service names, load balancing, or client-side policies work.

## 6. DNS, Proxies, and App Configuration Can Make Two Processes Diverge

Identical network namespaces can still produce opposite results because of **mechanisms the process uses before opening a socket**.

### 6.1. Process-Level Configuration Comparison Table

| Factor | Host Shell | App / Container / Pod | Impact When Different |
| --- | --- | --- | --- |
| `/etc/resolv.conf` | Host resolvers and search domains | Runtime-injected or mounted resolvers/search domains | Same hostname can return a different IP or time out |
| `/etc/hosts` | Manual host entries | Runtime may add hostname/container IP/hostAliases | Resolves without DNS; `dig` and `getent` may differ |
| NSS / runtime resolver | libc and host settings | Go/Java/Node/Python, caches, custom DNS libs | Same DNS file yet different query results or TTLs |
| HTTP(S) proxy | Shell env vars | Proxy in service config, env, sidecar, JVM flags | Traffic exits to proxy IP instead of target; DNS may happen at proxy |
| `NO_PROXY` and internal domains | Direct/bypass path | Different proxy-bypass list | One request uses proxy, the other goes direct |
| TLS trust / SNI | Host CA store, CLI URL | Custom CA bundle/runtime, SNI, client certs | TCP succeeds while HTTPS fails inside the app |
| IPv4 / IPv6 & address choice | Tool chooses one A/AAAA | Runtime or Happy Eyeballs picks differently | Host works over IPv4, app fails over IPv6 or vice versa |
| Timeouts, retries, DNS cache | Per CLI defaults | Per app config and connection pools | App error persists after CLI retry succeeds |
| Bind address and port | Host listener | Container/pod/sidecar listener | `127.0.0.1` and `0.0.0.0` carry different reachability |

### 6.2. Do Not Leak Proxy Credentials or Secrets When Inspecting

When inspecting environment variables, list only variable **names** first without printing full values, because proxy URLs may embed usernames/passwords:

~~~bash
# From the inspected shell: print ONLY variable NAMES, not values
env | cut -d= -f1 | grep -Ei '^(http|https|all|no)_proxy$'

# Check if the app has custom proxy/CA settings via operational docs
# and redacted configuration logs.
~~~

Be careful with full `docker inspect`, `kubectl exec -- env`, `/proc/<PID>/environ`, `curl -v`, and HTTP header dumps: they can expose tokens, proxy credentials, cookies, or secrets. To compare direct vs proxy paths, use test endpoints and connection modes **permitted by policy**; never use `--noproxy '*'` to bypass mandatory production proxies.

### 6.3. Distinguishing DNS Errors from Connecting to a Specific IP

Suppose an app calls `https://api.example.com/health` and a valid endpoint IP is verified as `203.0.113.10`. Within the **same context**, compare:

~~~bash
# Test using hostname with curl's current environment settings
curl -sS -o /dev/null --connect-timeout 4 --max-time 12 \
  -w 'code=%{http_code} ip=%{remote_ip}\n' \
  https://api.example.com/health

# Preserve hostname in URL, TLS SNI, certificate hostname check,
# and HTTP Host; override only the connection IP for this host/port
curl -sS -o /dev/null --connect-timeout 4 --max-time 12 \
  --resolve 'api.example.com:443:203.0.113.10' \
  -w 'code=%{http_code} ip=%{remote_ip}\n' \
  https://api.example.com/health
~~~

**Do not** use `https://203.0.113.10/health` as an equivalent HTTPS control test for the hostname: an IP URL alters TLS SNI, certificate hostname validation, and HTTP Host. `--resolve` is very helpful for direct connections, yet if the client uses an HTTP/HTTPS proxy, **the proxy may resolve the target itself**, so the client-pinned IP may go unused. Verify the proxy/`CONNECT` flow and logs where the outbound connection actually opens.

If `--resolve` succeeds while normal resolution fails **in the same environment**, suspicion of DNS/resolver issues grows stronger. If only one target IP fails, check CDN/backend, routes, IPv4/IPv6 family, or destination policy; do not call it "DNS server dead" when DNS returned valid answers.

## 7. When Routes and DNS Are Right Yet Connections Still Fail: Expand by Layer

A network namespace having valid IP, default route, and DNS **does not prove** the data path to the target works:

| Observation from Exact Workload | Next Inspection Branch |
| --- | --- |
| No route to IP or invalid source address | Routing/rule tables, interfaces, CNI/bridge, VLAN, route source/policy |
| Resolver times out or returns `SERVFAIL` | DNS from that environment, search domains, CoreDNS/Docker DNS, proxy, forwarder |
| DNS works, TCP SYN receives no SYN-ACK | Outbound/return routes, namespace/veth/bridge, NAT, firewall, CNI/network policy, listener |
| TCP gets `Connection refused` | Target listener/port, RST from target or middlebox, published port, bind address |
| TCP 443 works, TLS fails | SNI, CA/cert, TLS policy, sidecar/inspection, client certificate, clock |
| TLS works, HTTP 401/403 | Auth/role, WAF, mTLS policy, tenant, token/session |
| HTTP 502/503/504 | Ingress/service proxy, backend health, upstream timeout, request IDs and logs |
| HTTP 200 on `/health`, business call fails | Right method/path and secondary APIs? DNS/HTTP of another dependency? |

Mind the **transport**: `Test-NetConnection -Port 443` and `nc -vz` test TCP, whereas HTTP/3 uses QUIC over UDP 443. A successful TCP test does not prove QUIC works identically. In addition, `ping` uses ICMP which may be filtered; ping succeeding does not prove HTTP, and ping failing does not prove the app cannot connect.

### Observing Packets Across Two Namespaces When Needed

In environments where capture is authorized, compare captures on the **source interface inside the namespace**, host veth/bridge, or destination side; limit duration and payload size:

~~~bash
# Example: inside the target process's netns, observe one IP/port
# Replace PID, interface eth0, and example IP per measurement point.
APP_PID=4242
sudo nsenter -t "$APP_PID" -n -- \
  tcpdump -ni eth0 -tttt -s 128 -c 80 \
  'host 203.0.113.10 and (tcp port 443 or udp port 443)'
~~~

If SYN leaves inside the namespace yet does not appear on the host uplink, inspect interfaces/routes, bridge/veth, policies, and capture points. If SYN appears on the uplink without replies, collect captures/logs at the gateway, firewall, and target to determine whether packets drop outbound or on return. Missing SYN-ACK **at one point** does not identify which device dropped it.

Watch NAT: source IP and port can change between netns, host, and destination; correlate conntrack/NAT or pre/post-translation 5-tuples to match the same session. With eBPF, service meshes, overlays, or user-mode networking, capture paths can differ from classic veth diagrams. Never flush iptables/nftables/conntrack, restart CNI, or change routes "to test" without evidence.

## 8. Four Practice Scenarios with Solutions

### Scenario A — Host Resolves DNS, Container Does Not

**Hypothetical context:** Service `billing` runs in a Docker container; the host reaches `https://api.example.com/health` fine, while the app logs "name resolution failed."

| Test | Observation |
| --- | --- |
| Host `getent hosts api.example.com` | Returns valid IP |
| Container `/etc/resolv.conf` | Uses container-network resolver, differs from host |
| Container `getent hosts api.example.com` | Times out |
| Container hits target IP via `curl --resolve` keeping hostname | TCP/TLS/HTTP succeeds via permitted direct path |
| Docker/controller logs | Upstream DNS serving the container network did not reply in time |

**Assessment:** strong evidence pointing to the **name resolution path in the container context**; does not prove the host resolver is broken and does not yet confirm which upstream failed. Compare active resolvers, container network settings, DNS forwarding, firewalls, and timestamped logs. Do not alter the host's `/etc/resolv.conf` or hardcode IPs in the app without verifying container DNS mechanics.

**Caveat to record:** if the app uses a proxy while the control `curl` runs direct, they are not equivalent; re-measure under matching proxy policy.

### Scenario B — Container Reaches Localhost, Host Cannot Reach Published Port

**Hypothetical context:** Container `webapp` publishes port `18080:8080`; inside the container `curl http://127.0.0.1:8080/health` succeeds; host `curl http://127.0.0.1:18080/health` returns `Connection refused`.

**Evidence:** `ss -lnt` **inside the container** shows the app binds only `127.0.0.1:8080`, not the container interface IP. `docker port` confirms host publishes `18080` to container port `8080`.

**Assessment:** the app listens on **the container's own loopback**, explaining why traffic forwarded to the container interface IP misses the listener. Verify app bind requirements and service exposure policies, apply authorized change to listen on the right address, then re-test from container, host, and intended client point. Do not claim Docker NAT is broken solely from initial symptoms.

### Scenario C — Two Pods on Same Node, Only One Reaches Service

**Hypothetical context:** Pods A and B are both on node N in the same Kubernetes namespace. A resolves `orders.demo.svc.cluster.local` to the Service IP and connects over TCP successfully; B resolves the same name yet TCP times out.

**Additional observation:** B has different workload labels from A. A CNI-enforced `NetworkPolicy` allows only clients carrying A's label to reach the Service/backend port.

**Assessment:** impact lies in **workload/pod-identity policy**, not "node N networking is broken." Inspect selectors, enforced CNI policies, endpoints, ports, and drop logs; confirm what access B actually requires. Never delete namespace-wide policies just to make a test pass.

**Another possibility:** if B also uses a different `dnsPolicy` or faulty resolver file, it might fail right before TCP. Therefore record DNS results and target IPs in every test rather than skipping steps because Pods share a node.

### Scenario D — Host and Pod Hit Same Target IP, Differ on TLS Error

**Hypothetical context:** Host connects to `https://api.example.com` successfully; a Pod on the same node completes TCP 443 yet the app reports a certificate authority error. `curl` inside the Pod with its own CA fails similarly.

**Assessment:** IP/TCP paths **for that test** worked; priority suspects are **trust store, TLS inspection proxy, sidecar, mTLS, or workload TLS config**, not a default-route error just because Pod and host differ. Check the CA chain, SNI/hostname in URL, runtime config, interception presence, and certificates. Never use `curl -k`/`--insecure` as criteria for a healthy service.

## 9. Common Mistakes

1. **Using host `ip route` as the process's route:** Containers have separate default routes, while the host may traverse bridges/NAT or a different VPN.
2. **Running `nsenter -n getent` and concluding DNS matches the app:** Entering only netns does not change mount namespace, resolver files, or runtime logic. Inspect the actual client and filesystem.
3. **Treating an empty `ip netns list` as proof there are no container namespaces:** Named netns lists omit most runtime namespaces.
4. **Confusing Pod/container `localhost` with the host:** Loopback belongs to each network namespace; in Kubernetes Pods, containers **in the same Pod** share loopback.
5. **Checking only `docker port`/Kubernetes Service and assuming the app listens:** Verify actual bind address/port inside the workload, endpoints, and policies.
6. **Assuming host `dig` success means app DNS is healthy:** Hosts files, NSS, CoreDNS, Docker DNS, DoH, proxies, and runtime caches can differ.
7. **Equating shell `curl` with a production process:** Environment variables, CA stores, proxies, connection pools, timeouts, DNS caches, and HTTP versions may differ.
8. **Assuming Pods in the same Kubernetes namespace share a network namespace:** Only containers **within the same Pod** normally share a network namespace; distinct Pods have distinct IPs/routes/policies.
9. **Concluding a routing fault when `curl` returns 403/503:** An HTTP response means an application/proxy layer responded for that test; inspect policy/backend.
10. **Changing configurations in multiple places at once:** Editing host DNS, restarting containers, altering policies, and swapping images simultaneously destroys root-cause isolation.

## 10. Repeatable Troubleshooting Workflow

Work outward from the **failing execution point** using evidence:

1. **Pin down process and operation:** PID/workload/container/pod, URL/method, timestamp, verbatim error, and request ID. Identify runtime, proxy, service mesh, and owners.
2. **Distinguish namespaces:** check process netns, host netns, container/`hostNetwork` mode, and interface locations.
3. **Inspect exact workload config:** IP, route/rules, source address, `/etc/resolv.conf`/`hosts`, DNS cache, proxy, TLS trust store, bind address/sockets.
4. **Repeat identical test at two points:** once in the failing workload, once on the host or a healthy workload. Record actual IP, status, exit code, DNS/TCP/TLS timings, transport, and proxy.
5. **Pick the diverging layer:** DNS? Route/neighbor? TCP? TLS? HTTP/backend? Inspect logs or captures at that boundary without unnecessary scope creep.
6. **Cross-check infrastructure:** veth/bridge, CNI, NAT/firewall, `NetworkPolicy`, Service/endpoints, proxy, gateway, return routes. Match source/destination over the same time window.
7. **Deliver conditional conclusion and handoff:** document observed facts, unverified items, blast radius, and next discriminating test. Modify configuration only through proper change control after confirming the hypothesis.

### Decision Flow Diagram

~~~text
Application connection failure
        |
        v
Reproduced from the exact process/container/pod?
        | No → identify PID, namespace, runtime config
        | Yes
        v
Do DNS and target match hostname/URL/proxy?
        | No → resolver, hosts, proxy, DNS cache, search domain
        | Yes
        v
Does namespace have valid IP, route, source, and next hop?
        | No → interface, veth/CNI, route/rule, VLAN, NAT
        | Yes
        v
Does TCP/QUIC to IP:port work?
        | No → listener, bridge, firewall/policy, outbound/return path
        | Yes
        v
Is TLS valid and does HTTP return expected response for exact op?
        | No → cert/SNI/proxy/mesh, ingress, backend, auth, API
        | Yes → check intermittent failures, app sessions,
               edge/IP selection, and failure time windows
~~~

This is a **suggested order**, not a mandate to run every tool. If an ingress already returns HTTP 503 with a request ID, start investigating the backend. If the process logs a resolver timeout before opening a TCP socket, investigate DNS and runtime config first.

## 11. Incident Report Template

~~~text
Timestamp/timezone: ...
Application and failing operation: ...
Host/node (sanitized ID): ...
PID/service, container, pod, Kubernetes namespace: ...
Network namespace (inode/mode), hostNetwork/bridge/CNI: ...
Source view: IP/interface/route/source IPv4 or IPv6: ...
URL hostname/method/port, actual IP, transport: ...
Resolver, hosts, search domain, DNS cache (if known): ...
Proxy/NO_PROXY, sidecar/mesh, and TLS trust (sensitive data redacted): ...
Listener/bind address/port: ...
Workload observation: exit code, stderr, DNS/TCP/TLS/HTTP timings/status
Host/healthy-point observation: same endpoint and noted differing variables
Packets/logs/metrics: at netns, veth/bridge, firewall/CNI, target: ...
Tentatively confirmed scope: ...
Priority hypothesis and evidence: ...
Unverified aspects or non-equivalent test conditions: ...
Next discriminating measurement and owning team: ...
~~~

Never put secrets, tokens, cookies, passwords, private keys, raw environment files, or sensitive traffic payloads into tickets. Restrict `nsenter`, `docker exec`, `kubectl exec`, and packet captures per organizational policy; the examples here are for **observation**, not self-granting privileges or changing configs.

## 12. Self-Check

**Question 1.** `ip route` on the host has a healthy default gateway, yet a containerized process reports `Network is unreachable`. Can you claim the container's route is fine?

**Hint:** No. Read IPs/routes/sources inside the **process's network namespace**, checking network mode, bridge/veth, and policies. Host routes do not imply another netns has the same routes.

**Question 2.** Two containers in the same Kubernetes Pod: one accesses `127.0.0.1:9000`, the other fails. What must be checked?

**Hint:** They usually share loopback, yet tools, timing, IPv4/IPv6 protocol, port, proxy, TLS, and app config can differ. Check live listeners with `ss` in the netns, exact URLs, and each client's logs.

**Question 3.** Host `getent` fails to resolve `orders.demo.svc.cluster.local`, while a Pod in namespace `demo` resolves it. Is CoreDNS broken?

**Hint:** Not necessarily. The host may not use Cluster DNS or the Pod's search config. Verify target and DNS inside the Pod, `dnsPolicy`, and query results from the real client.

**Question 4.** `nsenter -t 4242 -n getent hosts api.example.com` returns the same IP as the host. Have you proven process 4242 uses the same DNS?

**Hint:** Not yet. `-n` enters only the network namespace; `getent` may still read the host's mount/`resolv.conf`. Process 4242 may also have a runtime cache, proxy, or custom resolver.

**Question 5.** Docker publishes `18080:8080`; the app inside the container listens only on `127.0.0.1:8080`. Why can't external callers usually reach it?

**Hint:** The service binds loopback inside the container namespace; port forwarding typically targets the container's interface IP. Check bind address, port mapping, and forwarding path; redesign listen settings per need and policy.

**Question 6.** Pod A and Pod B sit on the same node and Kubernetes namespace. A reaches the Service, B gets a TCP timeout. Can you conclude the node is broken?

**Hint:** No. The two Pods can differ in netns, labels, `NetworkPolicy`, and CNI path; compare real DNS/IP, policies, source addresses, endpoints/ports, and captures.

**Question 7.** `curl` on the host succeeds; the containerized app gets a certificate error, both hitting the same target IP. Investigation direction?

**Hint:** Compare hostname/SNI, CA trust store, client certificates, proxy/sidecar, and TLS policy of the **actual app**; working IP and TCP do not prove TLS works.

**Question 8.** `curl --resolve` inside a container does not connect to the pinned IP when using an HTTP proxy. Is the tool broken or is the test non-equivalent?

**Hint:** The proxy may resolve and connect to the target itself; inspect `CONNECT`/proxy behavior and logs, and run an authorized direct control check. Do not immediately blame container DNS.

**End-of-lesson practical exercise:** Use an authorized test environment with a host and at least one container or pod. Call the exact same safe endpoint from **both host and workload**, recording network namespace, IP/routes, DNS files and lookup results, proxy, target IP, TCP/TLS/HTTP status, listening sockets, and related logs. Identify **three real differences**, select **one difference related to a symptom**, and design a control test proving or refuting your hypothesis. The exercise passes when the conclusion clearly separates **observed facts**, **uncertainties**, and **next verification steps** without calling for guesswork production config edits.
