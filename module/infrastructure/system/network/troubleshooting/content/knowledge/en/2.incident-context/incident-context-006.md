# Recording Operating System, Application, and Related Network Component Versions

An API unexpectedly returns HTTP 502 after a deployment. One group of users' machines fails while another group works; traceroute and DNS show no clear difference. An engineer checks the logs and says, "There was an OS upgrade yesterday, so it must be the patch." That conclusion lacks two kinds of data: **which versions are actually running at each point along the request path**, and **what evidence links a version difference to the failure mechanism**.

This lesson belongs to the **Incident Context** chapter of the **NETWORK_TROUBLESHOOTING** module. Its goal is to profile the versions, builds, patches, and effective configurations of operating systems, applications, runtimes, containers, routers, firewalls, DNS, VPNs, load balancers, and proxies; and correlate them with DNS, IP, routing, TCP, TLS, and HTTP/gRPC symptoms to isolate failures rather than changing configs by guesswork.

All addresses, hostnames, builds, dates, times, and outputs below are **instructional examples**. Collect information only on systems you are authorized to access; **recording versions does not mean upgrading them**.

## 1. Why Record Versions as Soon as an Incident Opens?

Two hosts on the same IP/subnet hitting the same hostname can behave differently when:

- Clients run different OS, kernel, browser, TLS library, or VPN client versions.
- One set of pods/backends runs a new container image while another set still runs the old image due to a rolling update.
- HA firewalls share the same firmware, yet one node has not received the latest policy revision.
- NIC drivers or firmware behave differently under load even though two hosts run the same OS.
- DNS resolvers, ingress controllers, service mesh sidecars, or reverse proxies differ in build or configuration.
- The application uses a different trust store or runtime than the `curl` tool on the same host.
- A cloud provider updates a managed component that operators cannot inspect directly.

**Key takeaway:** a version difference is a **clue**, not proof of root cause. A release coinciding with errors might overlap with changes to routing, DNS, certificates, NAT, or load. Separate observations, hypotheses, and proven causes.

| Conclusion level | Appropriate phrasing | What evidence is needed next? |
| --- | --- | --- |
| Observation | Node E1 runs build A; E2 runs build B; only requests to E2 fail | Per-request logs, pool routing |
| Hypothesis | Build B may have changed upstream TLS verify name | Effective config and TLS test from E2 |
| Direct mechanism | E2 verifies by IP while backend cert only has DNS SAN; logs show hostname mismatch | Actual cert, SNI, verify name, and timestamped logs |
| Root cause | Template change in release B set wrong verify name; approved rollback removed error | Config diff, change ID, before/after tests |

## 2. Different Attributes Commonly Lumped Together as "Version"

| Attribute | Meaning | Example data to collect |
| --- | --- | --- |
| Product/version | Product line or release | OS name and release, network OS train |
| Build/patch | Specific patch level and build | OS build, package revision, security hotfix |
| Running binary | Executable **currently used by the process** | PID, binary path, build SHA |
| Kernel/driver/firmware | Components directly handling network I/O | Kernel release, NIC driver, router firmware |
| Runtime/library | Components providing TLS, HTTP, DNS client stacks | JDK version, SSL backend, libcurl |
| Image/artifact ID | Immutable identity of deployment package | SHA-256 digest, application commit |
| Configuration revision | Active rule set applied | ACL/NAT version, listener SNI map, route policy |
| Feature flags | Features/behaviors enabled at failure time | HTTP/2 upstream, TLS verification, retry policy |
| Negotiated protocol | Protocol actually used on the wire | TLS 1.3, ALPN h2, HTTP/2, DNS-over-TLS |
| Deployment state | Rollout scope and serving nodes | 2/8 nodes running new revision, active/standby |

**Installed does not necessarily equal running.** A kernel may be installed while the host has not rebooted; a proxy package may be upgraded while the old daemon has not restarted; a container tag may change while pods run the previous image digest. **Desired does not necessarily equal effective.** A controller may request a new policy while the data plane has not received it yet.

Therefore, do not write merely "Ubuntu 24," "Windows 11," or "Proxy 1.x." Where relevant, capture the exact build/patch, running process proof, and timestamps. Likewise, avoid collecting sprawl of attributes that cannot distinguish between hypotheses.

## 3. Identify the Relevant Components Along the Path

Before collecting versions, map the failing user flow:

~~~mermaid
flowchart LR
    C["Client<br/>OS/App/VPN/NIC"] --> D["DNS stub/resolver"]
    C --> G["Gateway / WAN<br/>Router / Firewall"]
    G --> E["CDN / WAF / Load balancer"]
    E --> P["Ingress / Service mesh"]
    P --> A["Application / Runtime / Pod"]
    A --> B["Downstream backend"]
~~~

This diagram is only a reference frame. Real flows may bypass a CDN or use a corporate proxy, IPv6, or HTTP/3 QUIC/UDP. Record the **observed path**, rather than copying an old topology and assuming all requests take the same branch.

Example initial profile:

~~~text
Incident: INC-LAB-006, 09:15 UTC+7
Client: ws-a, 10.20.1.10, VLAN 120, VPN enabled
URL: https://api.example.test/v1/orders
DNS resolver: 10.20.0.53 -> VIP 192.0.2.10
Path: client -> gateway -> firewall -> edge -> ingress -> app
Symptom: HTTP 502 on ~20% of requests
Control point: ws-b same VLAN, same URL/method, 0% errors
~~~

Record versions of devices **on the failing path and control path**; do not inventory every device in the data center if they are unrelated.

## 4. Standard Fields for Each Version Record

Each component record should contain:

1. **Name/ID, role, location:** client A, DNS R1, firewall F2, ingress I3; management hostname/IP if permitted.
2. **Running version:** OS/kernel/firmware/app/runtime and relevant patches.
3. **Build or artifact:** commit SHA, package revision, image digest.
4. **Effective configuration:** revision/hash and key fields directly affecting the flow.
5. **Deployment state:** pod/node, active/standby, rollout percentage, process start time.
6. **Actual protocol:** IP family, TLS/ALPN, HTTP/gRPC, or DNS transport if relevant.
7. **Timestamp, timezone, and source:** command/API/log, executing host, and node scope.
8. **Certainty/unknowns:** inaccessible data, seen only on controller vs. confirmed on data plane.

| Component | Running version (illustrative) | Config/build | Measured where/when? |
| --- | --- | --- | --- |
| Client A | OS build 226xx, browser 132.x | VPN policy v4 | On host A at 09:30 |
| Resolver R1 | DNS daemon 9.x | Forwarding rev 23 | Resolver currently used by A |
| Firewall F1 | Firmware 10.x | Policy rev 884, HA active | F1 at 09:31 |
| Edge E1 | Proxy 1.2.3 | SNI map rev 40 | Node E1 in pool |
| Edge E2 | Proxy 1.2.4 | SNI map rev 41 | Node E2 in pool |
| Backend B1 | App 4.7.0/runtime 21.x | Image sha256:aaa... | Pod chosen for request ID |

These versions are placeholders and **do not imply any version has a security or compatibility bug**. You cannot conclude version 1.2.4 causes errors simply because a subset of requests on E2 failed.

## 5. Collecting OS and Kernel Versions on Linux

These read-only commands suit most Linux systems; some may be absent inside minimal containers:

~~~bash
date -Is
hostname
cat /etc/os-release
uname -a
uname -r
uname -m
hostnamectl status
~~~

- **/etc/os-release** gives the userland/distribution release.
- **uname -r** gives the **running** kernel release, not the newest installed kernel package.
- **uname -m** shows kernel architecture, useful when checking drivers and binaries.
- **hostnamectl** may be absent on systems without systemd.

To record package revisions (run only the command for the matching distribution family):

~~~bash
# Debian/Ubuntu:
dpkg-query -W curl openssl iproute2

# Fedora/Red Hat and RPM-based systems:
rpm -q curl openssl iproute
~~~

Do not equate the OS OpenSSL package with the TLS library of **every process**: Java has its own TLS stack, Go uses `crypto/tls`, containers may bundle separate libraries, and binaries may be statically linked.

### When the Application Runs in a Container

Inside a Linux container, **uname -r usually reflects the host kernel**, while `/etc/os-release` reflects the **image's userland**. Differing values are not contradictory. To investigate package/runtime issues, run commands inside the exact container; to investigate kernel/NIC issues, inspect the host and real network interface.

## 6. Collecting OS Build and Patches on Windows and macOS

PowerShell on Windows:

~~~powershell
Get-Date -Format o
Get-ComputerInfo | Select-Object OsName, OsVersion, OsBuildNumber, OsArchitecture
Get-CimInstance Win32_OperatingSystem |
  Select-Object Caption, Version, BuildNumber, OSArchitecture, LastBootUpTime
$PSVersionTable.PSVersion
Get-HotFix | Sort-Object InstalledOn -Descending | Select-Object -First 20
~~~

**Get-HotFix is not a complete list of all updates and drivers.** OS build, edition, and patches should be gathered per appropriate inventory policies; mark missing fields as unverified rather than guessing. PowerShell version differs from OS version.

When a specific desktop application is needed, use its verified binary path:

~~~powershell
Get-Process | Select-Object -First 20 Name, Id, Path
(Get-Item "C:\Path\To\Application.exe").VersionInfo |
  Select-Object ProductVersion, FileVersion, ProductName
~~~

That path is a placeholder; read the PID/path of the exact failing process, mindful of permissions and multiple installations. `FileVersion` may differ from the UI-displayed app version or internal distribution build.

On macOS:

~~~bash
sw_vers
uname -r
uname -m
~~~

macOS product version and Darwin kernel release belong to **two different numbering schemes**; record the source clearly without expecting them to match.

## 7. Collecting Application, Runtime, Library, and Diagnostic Tool Versions

Typical read-only version commands:

~~~bash
curl --version
openssl version -a
ip -V
tcpdump --version
java -version
python3 --version
node --version
nginx -v
~~~

Run only for binaries actually present on the host and relevant to the investigation. **curl --version** can show HTTP/2/HTTP/3 support and the build's SSL backend, yet it does not prove live requests used that protocol. **openssl version -a** in the shell is not necessarily the TLS implementation of a JVM or proxy.

For an application serving requests, add:

- **Application version/build SHA** from runtime metadata or CI/CD artifact.
- **PID, binary path, process start time**, verifying whether the new build is actually running.
- **Active runtime and dependencies**: JVM, .NET, Node, Python packages, sidecar proxy if relevant.
- **Config revision and feature flags** tied to the request, not merely sample files.
- **Client SDK and proto schema revision** for gRPC issues, or API version for REST.
- **Deploy ID and rollback target** to compare before/after when approved.

Never paste a process's entire environment into a ticket: it may expose tokens, database credentials, API keys, and secrets. Extract only necessary fields under least-privilege principles.

## 8. Container Images, Kubernetes, and Rolling Deployments

An image tag like `api:stable` is **not an immutable identifier**: the tag may be reassigned in the registry while old pods still run the previous image.

### Docker, with Appropriate Privileges

~~~bash
docker ps --no-trunc
docker inspect --format '{{.Id}} {{.Image}} {{.State.StartedAt}}' <container-id>
docker image inspect --format '{{json .RepoDigests}}' <image-id>
~~~

Items in angle brackets are placeholders. Full `docker inspect` output can expose env vars and secrets; read only specific fields rather than attaching raw JSON indiscriminately.

### Kubernetes, in the Right Cluster/Namespace

~~~bash
kubectl version --client
kubectl get deployments -n <namespace> -o wide
kubectl get pods -n <namespace> -o wide
kubectl get pod <pod-name> -n <namespace> \
  -o jsonpath='{.status.containerStatuses[*].imageID}'
~~~

**kubectl version --client only reports the CLI version**, not the control plane, kubelet nodes, or running application. When checking pod status, verify kubeconfig/context, RBAC, namespace, and how many pods belong to each revision. A running container's `imageID`/digest separates reality from the desired tag in the Deployment spec.

If a pod runs an Envoy/service mesh sidecar, record both **sidecar version + data-plane configuration revision**, since the sidecar may handle mTLS, retries, timeouts, or routing. Do not run rollout restarts, delete pods, or patch Deployments just to "test"; those mutate live state.

## 9. Routers, Switches, Firewalls, VPNs, and Network Devices

For network gear, collect the **exact components processing the flow**:

| Device | Priority fields | Diagnostic relevance |
| --- | --- | --- |
| Switch | Network OS, firmware, line card/ASIC if relevant, config revision | VLAN, STP, link errors, ARP/ND |
| Router | OS build, routing daemon, active route/PBR revision, interfaces | Next hop, ECMP, routing convergence, MTU |
| Firewall/NAT | Firmware, applied ACL/NAT policy, HA state, signature engine | TCP reset, drop, NAT, TLS inspection |
| VPN gateway/client | Gateway firmware, client version, tunnel/policy profile | Split DNS, routes, MTU, sessions |
| DNS resolver/appliance | Software/build, forwarding policy, zone serial/cache settings | Positive/negative cache, DNSSEC, stale answers |
| Load balancer/WAF | Data-plane version, cert serial, SNI mapping, backend pool config | TLS handshake, HTTP 502, gRPC routing |
| Wireless | AP/controller firmware, SSID/VLAN policy | DHCP, roaming, radio loss, client isolation |

Examples of **vendor-specific, read-only** commands depending on platform support:

~~~text
# Some Cisco IOS/IOS XE platforms:
show version
show inventory

# Some Junos platforms:
show version
show system information
~~~

Do not treat these commands as universal syntax across vendors. On multi-supervisor/line-card chassis and HA pairs, check active/standby state, per-module firmware, policy sync, and last-apply time. **An upgraded controller does not mean every data-plane node has upgraded and received config.**

### Version and Effective Policy Are Two Separate Measurements

~~~text
Firewall F1: firmware 10.x, policy rev 884, HA active before failover
Firewall F2: firmware 10.x, policy rev 881, HA active after failover
~~~

If F2 lacks an allow rule and logs a TCP 443 drop, the policy difference is the critical mechanism; matching firmware on both nodes does not rule out an issue. Inspect flow logs, policy hits, and sync state instead of disabling the firewall.

## 10. Managed/Cloud Components Without Exposed Internal Versions

With managed DNS, load balancers, CDNs, WAFs, or cloud networking, you may **not be able to view underlying firmware** or patches. Record clearly:

- Service type, edition/tier, region/zone, and authorized resource ID.
- Config/policy revision, listener/backend pool, and apply timestamp if exposed by API.
- Verifiable provider maintenance events or change history.
- Headers/logs mentioning versions as **hints** only, not authoritative truth; `Server` headers may be set or stripped by proxies.
- Unexposed values as **unknown/not exposed**, never inferred from release dates or assumed architecture.

Do not pull account secrets or dump full cloud metadata when only a few fields are needed for diagnostics.

## 11. Software Version Differs from Negotiated Wire Protocol

| Layer | Versions to know | Evidence of actual behavior |
| --- | --- | --- |
| DNS | Resolver build, forwarder policy, zone serial | RCODE, TTL, A/AAAA, authoritative answer |
| IP/routing | OS/kernel/driver/router OS | Route lookup, next hop, ARP/ND, policy |
| TCP | Kernel stack, NIC firmware, middlebox build | SYN/SYN-ACK/ACK, retransmissions, RTT, counters |
| TLS | TLS library, proxy version, cert/CA revision | ClientHello SNI, negotiated TLS version/ALPN, SAN |
| HTTP | Browser/curl/proxy/app | Actual HTTP/1.1–HTTP/3, Host/:authority, path, status |
| gRPC | SDK, runtime, proto, and gateway revision | HTTP/2 `:path`, `grpc-status`, trailers, GOAWAY |

For example, `curl` supporting HTTP/2 does not prove a Java app uses HTTP/2. A service mesh sidecar might downgrade or re-encrypt upstream. A passive TLS 1.3 PCAP cannot inspect encrypted Certificate messages; actual certificates must be checked via a TLS client or authorized endpoint logs.

An authorized HTTPS check:

~~~bash
curl -v --connect-timeout 5 --max-time 15 \
  https://api.example.test/health
~~~

The URL is illustrative; substitute an approved health endpoint and do not send credentials into logs. Do not pass `--insecure` to bypass hostname/chain verification and declare TLS healthy. If `curl` goes through a proxy, note the proxy and any path difference from the application.

## 12. Timeline of Versions, Configs, and Error Events

A helpful hypothetical history:

~~~text
08:45  Edge pool rev 410, HTTP 502 rate at baseline
09:00  Canary config rev 411 started to 2/8 edge nodes
09:07  Request R-001 first hits HTTP 502 on E2
09:10  E2 runs rev 411; E1 runs rev 410 and control requests are OK
09:20  E2 logs upstream TLS hostname mismatch
09:25  Diff rev 410/411: verify name changed from DNS hostname to IP
09:35  Approved rollback applied; probes from same source show no more errors
~~~

This data supports proposing a cause because **request routing, effective config, and error logs align**, not merely because a new version appeared before the incident. Without the diff or upstream log, state only "suspected rollout-related."

| Condition | Failing group | Healthy group |
| --- | --- | --- |
| URL/method, timestamp | Identical | Identical |
| DNS VIP | 192.0.2.10 | 192.0.2.10 |
| Edge node | E2 | E1 |
| Config revision | 411 | 410 |
| TLS upstream log | Hostname mismatch | Verify OK |
| Backend app build | Same SHA | Same SHA |

Watch for confounding variables such as load, geography, IPv4/IPv6, DNS caches, certificate rotation, routes, NAT, feature flags, proxies, browsers, and traffic weights.

## 13. Reliability and Sources of Version Data

| Source | Value | Limitations |
| --- | --- | --- |
| Runtime endpoint/CLI on **serving node** | Closest to live state | Version string may omit patches or be cached |
| Image digest/artifact checksum | More immutable binary ID than tags | Does not capture external config/secrets/feature flags |
| Running config/policy API | Close to applied state | Controller may be out of sync with data plane |
| CI/CD metadata, config repo | Traces build and change origin | Desired state does not mean process is running it |
| CMDB/inventory | Links devices, owners, topology | May lag behind live state |
| Application `Server` header | Can hint software | Easily hidden/spoofed, or represents a proxy |
| Operator memory | Guides where to check logs | Never replaces timestamped and config evidence |

**Every key version must include timestamp and source.** If access is not permitted, mark unknown or "not verified" with reason; never fabricate a version to make a table look complete.

## 14. Information Security and Evidence Preservation

OS, patch, firmware, internal network, and security policy details are sensitive. When collecting and sharing:

1. Access only devices within incident scope and granted authorization.
2. Extract only needed fields; do not paste full env vars, private keys, tokens, cookies, secrets, or configs containing passwords.
3. Record ISO 8601 timestamps with timezone, command source, node, and read scope.
4. If PCAPs/logs are needed, limit duration, store securely, and redact PII before placing in tickets.
5. Separate raw output from conclusions; never alter logs or timestamps to fit a hypothesis.
6. Do not upgrade, restart, reload, clear caches, flush routes, or swap drivers as part of "collecting versions."
7. If an outdated version needs a security patch, file the risk and change management separately rather than assuming it caused the current network incident.

**Version data is operational evidence, not an invitation to scan or exploit vulnerabilities.** Avoid broad probing or load-inducing checks outside approved scope.

## 15. Ordered Collection and Correlation Process

~~~mermaid
flowchart TD
    A["Identify symptom, scope, timestamp"] --> B["Map actual request path and termination points"]
    B --> C["Select failing node and control node"]
    C --> D["Read running OS/kernel/app/firmware/image/config"]
    D --> E["Record actual DNS/IP/TCP/TLS/HTTP/gRPC"]
    E --> F{"Any difference relevant to failure?"}
    F -->|Not yet seen| G["Check routes, caches, load, logs, time window"]
    F -->|Yes| H["Form hypothesis about specific mechanism"]
    H --> I["Correlate request ID, logs, counters, capture, and diff"]
    G --> I
    I --> J{"Direct mechanism evidenced?"}
    J -->|No| K["Record uncertainty and choose next measurement"]
    J -->|Yes| L["Propose approved remediation, rollback"]
    L --> M["Re-measure same action, source, and conditions"]
~~~

A system may require emergency mitigation to reduce disruption; even then, capture a safe state snapshot beforehand if possible, and record the change ID and timestamp for post-incident root-cause analysis.

## 16. Scenario A — Two Pods with Same Tag but Different Builds

**Context:** 20% HTTP 503 after a rolling update. Both pods show image tag `api:stable`, yet different `imageID`/digests.

| Observation | Healthy pod | Failing pod |
| --- | --- | --- |
| Image tag | api:stable | api:stable |
| Image digest | sha256:aaa... | sha256:bbb... |
| App build SHA | a1b2c3d | b2c3d4e |
| Config revision | 410 | 410 |
| Backend log | Normal | Upstream timeout |

**Observational conclusion:** errors correlate with a specific build in the measurement window. **Unproven mechanism:** the new build may have changed timeouts or dependency connections; compare effective config, request IDs, upstream TCP/TLS, and code diff. Do not claim "Kubernetes is dropping packets" simply because the new pod fails.

## 17. Scenario B — HA Firewalls with Same Firmware but Different Policies

**Context:** after failover, DNS works while TCP 443 over VPN times out. Firmware on both nodes is `10.x`, yet active F2 has policy rev 881 while F1 has rev 884.

**Evidence:** F2 firewall logs drop the exact SYN/5-tuple; F1 has the allow rule in rev 884; routes/next hops are equivalent. **Direct cause:** policy on F2 drops the flow. **Root cause to verify:** HA policy sync failure or incomplete rollout, via sync logs and change history.

There is no reason to upgrade firmware immediately when the issue lies in effective policy; changes require approval and verification of both forward and return paths.

## 18. Scenario C — Curl Works While Java App Fails TLS

**Context:** Java app on host A reports a PKIX/CA error accessing `api.example.test`; `curl` on host A and the Java app on host B succeed.

**How to isolate:** collect the Java runtime **currently used by the process**, the app's trust store, actual served certificate, OpenSSL/curl TLS backend, inspection proxies, and host B's versions. `curl` and Java can use **two different trust stores**, so `curl` succeeding does not rule out an app trust-path failure.

If you prove the proper CA is missing from A's JVM trust store, that is the direct mechanism. The root cause may be a trust-bundle deployment process not applied to runtime A; confirm only after inspecting configuration/history. Never import CAs from untrusted sources.

## 19. Scenario D — Same OS, Different NIC Firmware, Rising TCP Retransmissions

**Context:** two servers run the same Linux release; A suffers TCP retransmissions and NIC errors under high load while B is stable. Different NIC driver/firmware is one candidate.

Read-only commands on a Linux host:

~~~bash
uname -r
ethtool -i eth0
ethtool -k eth0
ip -s link show dev eth0
~~~

**Verification test:** compare interface CRC/drops, offloads, link flaps, two-ended captures, and timestamped load. A different driver version **does not by itself prove** the driver drops packets. Never update production firmware without compatibility checks, a maintenance window, and a rollback plan.

## 20. Scenario E — New Proxy Version, Yet gRPC Fails Due to Config

**Context:** new ingress returns gRPC UNAVAILABLE for one client group; old ingress works. Collect proxy binary, data-plane revision, TLS ALPN, upstream HTTP/2/h2c, `grpc-status`, request ID, `:authority`, and `:path`.

If logs show the new config revision switched upstream to plain HTTP/1.1 incompatible with native gRPC, the **direct mechanism** is upstream protocol mismatch; the new proxy binary does not necessarily have a bug. Root cause may be a rollout template generating the wrong route—verify with config diff and controls.

## 21. Common Misconceptions

| Misconception | What to check instead |
| --- | --- |
| "Same OS means identical network stack." | Kernel, drivers, offloads, VPN, runtime, policies |
| "Installing a new package means the process runs it." | Running PID/binary, start time, container digest |
| "Same image tag means same code." | `imageID`/digest, build SHA |
| "New controller means all nodes upgraded." | Applied config and data-plane version per node |
| "Same firmware means identical firewall behavior." | ACL/NAT/HA state/policy revision |
| "OpenSSL CLI version is the app's TLS stack." | Actual process runtime/library and trust store |
| "A rollout preceded errors, so rollout is root cause." | Request IDs, mechanism, diff, rollback control |
| "Managed service hides version, so guess it." | Record unknown and verifiable metadata |
| "One command on a laptop reflects every cluster node." | Inspect the exact node/namespace and timestamp |
| "Dump full config to make sure we have enough evidence." | Extract only needed fields, mask secrets |

## 22. Incident Version Record Template

~~~text
Incident ID; timestamp and timezone:
Symptom and user action, impact rate:
Source: hostname/IP, OS release/build, kernel, driver/NIC:
Client app/browser, runtime and trust store if relevant:
URL/FQDN, DNS resolver, A/AAAA and actual connected IP:
Route/next hop/VLAN/VPN, TCP port, TLS version/ALPN:
Actual nodes along the request path:
Per node: role, running version/build/patch, firmware:
Binary path/PID or container image digest:
Effective policy/config/feature flags, rollout/HA state:
Source of version (command, API, log), timestamp, and confidence:
Unverified components and reason:
Control group: same request, version/config, and outcome:
Change ID/deploy ID, change history prior to failure:
Logs/PCAP/counters and request ID tied to failing session:
Hypothesis, falsifying tests, and direct mechanism:
Verified root cause (if any):
Mitigation, approval, rollback:
Post-remediation DNS/IP/TCP/TLS/HTTP/gRPC results:
Prevention, owner, and completion criteria:
~~~

### Minimal Attachment Table

| Node/role | Running version | Build/config revision | Observed at | Evidence | Relevance |
| --- | --- | --- | --- | --- | --- |
| Client A | OS + app/runtime | VPN policy vN | ISO timestamp | Local commands | Failing source |
| Resolver R1 | DNS software | Forwarder rev N | ISO timestamp | Query/log | DNS path |
| Firewall F1 | Network OS/firmware | Applied ACL/NAT rev | ISO timestamp | Read-only CLI | TCP path |
| Ingress I2 | Proxy binary | Listener/TLS/route rev | ISO timestamp | Node API/log | Upstream selection |
| App B1 | Build SHA/image digest | Config/flag rev | ISO timestamp | Runtime metadata | Request handling |

Record timestamps in **ISO 8601 with timezone** to avoid mixing UTC and local-time logs. Leave missing data as unknown rather than fabricating entries to fill the table.

## 23. Self-Practice Exercises and Suggested Answers

### Exercise 1 — Tag Is Not a Digest

Two pods both specify `api:stable`, yet only one pod has HTTP timeouts. Which IDs distinguish the actual code?

**Hint:** each pod's `imageID`/digest and app build SHA. Also collect start time, config revision, and request routing; tags are mutable.

### Exercise 2 — Installed Differs from Running

Linux installed a new kernel package, yet `uname -r` shows the old version. When investigating an active TCP issue, which version do you record?

**Hint:** the **running** kernel from `uname -r`, alongside the installed version to document the discrepancy. Do not reboot on your own just to make them match.

### Exercise 3 — Firmware and Effective Policy

Two HA firewalls share identical firmware, yet active F2 holds an older policy revision. TCP fails only after failover. What do you investigate?

**Hint:** applied ACL/NAT, HA sync, rule hits/drops, bidirectional routes, and change history. Matching firmware does not rule out policy mismatch.

### Exercise 4 — Per-Application TLS

A Java app reports a certificate path error while `curl` on the same machine succeeds. Can you state the CA is unrelated?

**Hint:** no. Collect the active JVM version/trust store, certificate chain, and proxy path. `curl` may use a different TLS backend/CA store.

### Exercise 5 — Correlation Is Not Causation

HTTP 502 appeared 3 minutes after an ingress rollout. You only know the new version and deploy time. Can you conclude root cause yet?

**Hint:** not yet. You need request IDs across new/old nodes, effective configs, upstream logs, and the exact mechanism; compare diffs and post-approved-rollback results.

### Exercise 6 — Controller vs. Data Plane

The controller reports the new version, yet one node has not received the policy. Which fields do you add?

**Hint:** running data-plane version, applied config revision, last sync/apply time, HA role, and rollout state of that specific node.

### Exercise 7 — Cloud Without Exposed Firmware

A managed load balancer does not publish firmware versions. Should you fill in a guessed version based on the cloud region?

**Hint:** no. Record unknown/not exposed, authorized service tier/region/resource, config revision, and verifiable maintenance events.

### Exercise 8 — Confounded Comparison

The failing group both enabled VPN and upgraded their browser; the healthy group has no VPN and an older browser. Can you conclude the browser caused the failure?

**Hint:** not yet. Test the same browser with VPN on/off (if permitted), compare DNS/routes/proxy/TLS and request logs to isolate variables.

### Exercise 9 — Managing Secrets in Output

You are about to paste full `docker inspect` and the entire environment into a chat channel. What is wrong with that?

**Hint:** outputs can contain secrets/credentials. Extract only the needed image digest, start time, and build/config revision, mask sensitive data, and use access-controlled incident channels.

### Exercise 10 — Router Causing Retransmissions?

A WAN router is suspected of causing TCP retransmissions; its version changed recently. What extra evidence is needed before assigning cause?

**Hint:** interface/counter errors/drops, routing/PBR/ECMP, captures at both ends of the segment, return path, timestamps, and config diff; the new version is only one hypothesis.

### Exercise 11 — gRPC HTTP 200

After upgrading a proxy, HTTP/2 response is 200 yet `grpc-status` is 12. What should you collect?

**Hint:** `grpc-status`/trailers, `:authority`, `:path` service/method, gRPC SDK/proto revision, proxy/sidecar version, upstream h2/h2c, and backend logs. HTTP 200 does not prove RPC success.

### Exercise 12 — Rewriting the Incident Description

A colleague writes "the network has been slow since the server update." Turn it into a reproducible description.

**Hint:** record timestamps with timezone, source/target/port, action, error rate, before–after versions/builds/configs, path, control group, DNS/TCP/TLS/HTTP logs, and conclusion limits. Do not call the update root cause without a mechanism.

## Key Takeaways

**Collecting versions is collecting context evidence, not looking for the latest release to upgrade immediately.** Record the **running version** and build/patch of components **actually sitting on the failing path**, including OS/kernel, app/runtime, NIC/firmware, image digest, effective configuration, HA/rollout state, and timestamps. Compare failing groups against controls, separating **installed/desired/running**, **version/config**, and **software capability/actual wire behavior**. An update coinciding with an incident only forms a hypothesis; logs, packet captures, counters, change diffs, and before–after DNS–IP–TCP–TLS–HTTP/gRPC measurements are required to confirm mechanism and root cause. Always protect secrets and never alter configs solely to gather evidence.
