# Testing Permitted and Blocked Access Paths

## 1. Objectives of the Lab Exercise

In the **Network Security Lab Project** chapter of the **SECURITY_NETWORK_SECURITY** module, this lesson guides verification of a core defensive question: **are necessary connections permitted, while policy-violating connections are genuinely denied at the exact control point?**

Testing access does not stop at a successful ping or seeing a firewall rule on screen. Operators must link **expected policy → actual path → connection result → enforcement evidence → monitoring data**. A valid allow rule paired with a broken route still breaks the application. An accurate deny rule on firewall A still fails to protect if another path bypasses firewall A.

This exercise integrates network security capabilities: trust-boundary modeling, network segmentation, firewalls/ACLs, VPN/ZTNA, IDS/IPS, DNS protection, connection authentication, traffic monitoring, and cloud/Kubernetes deployment specifics. The focus is **testing access policies across specific flows**, not exploiting or bypassing external systems.

After this lesson, learners can:

1. Identify **allow** flows, **deny** flows, identity-restricted paths, and approved exceptions.
2. Build a test matrix from assets, zones, protocols, ports, identities, and real network paths.
3. Set up an isolated Linux network namespace lab with a router and stateful firewall to test both legitimate and forbidden connections.
4. Distinguish *connection outcome* from *proof the firewall allowed or blocked*, avoiding false conclusions when a target service is down.
5. Collect logs/counters, trace packet paths, and recognize routing/NAT, DNS, VPN, or telemetry artifacts skewing results.
6. Write a test report with ground truth, pass/fail criteria, risk levels, owners, remediation guidance, and regression steps.

**Scope rules:** run tests only on authorized networks, hosts, workloads, and accounts. Addresses in examples belong to documentation ranges (RFC 5737): `192.0.2.0/24`, `198.51.100.0/24`, and `203.0.113.0/24`. The lab creates fresh network namespaces on a Linux test host; never target these addresses on the Internet.

## 2. Testing Mindset: Proving Both Directions of a Policy

A rigorous result must prove **two independent requirements**:

- **Proper access (availability of authorized paths):** authorized users/workloads reach services over exact protocols and ports along valid paths, properly authenticated and logged per policy.
- **Proper boundaries (enforcement of forbidden paths):** unauthorized sources cannot reach out-of-scope resources, even from other segments, identities, or routes within test scope.

Examples:

| Policy | Positive Test | Negative Test |
| --- | --- | --- |
| APP may call DATA's API on TCP 443 | APP → API:443 connects and returns valid reply | APP → DATA admin port is rejected |
| GUEST barred from internal network | GUEST → Internet works per allowed policy | GUEST → internal API is blocked |
| Authorized employee connects via ZTNA | Valid identity + compliant device posture → app allowed | Unauthorized identity → app denied |
| Internal DNS uses managed resolver only | Query via internal resolver succeeds | Queries to unapproved resolvers cannot take unapproved bypass paths |
| Frontend Pod may connect only to backend | frontend → backend exact port works | Unauthorized namespace → backend denied |

Separate **three types of evidence**:

1. **Test-generation evidence:** source genuinely sent the probe, destination and test service are healthy, timestamps match.
2. **Decision evidence:** enforcement point evaluated the packet/request against which rule/policy, backed by logs, counters, or traces.
3. **Effect evidence:** valid flows work at the application layer, forbidden flows never reach the service, and no unevaluated bypass path exists.

Absence of connectivity does not automatically prove a firewall blocked it; DNS may be broken, the server down, routes missing, or TLS failing. Conversely, `TCP connected` does not prove the API returned valid business data or authorized the account.

## 3. Distinguishing Access Layers

| Layer | Question to Answer | Tools or Evidence |
| --- | --- | --- |
| L2 / access | Did device land in the right VLAN/SSID; did NAC and 802.1X grant access? | Switch/AP/NAC logs, VLAN, interfaces |
| L3 / routing | Do packets have both forward and return routes? | Route tables, bounded traceroute, flow logs |
| L3–L4 / firewall | Do source/destination/protocol/port match exact rules, state, and zones? | Firewall verdicts, ACL hit counts, NAT/sessions |
| L4 / transport | Did TCP handshake or matching UDP exchange occur? | `curl`, `nc`, connection metadata, authorized capture |
| TLS / PKI | Are server identity, chain, SNI, mTLS, and client cert valid? | TLS handshake, certificates, auth logs |
| Application | Do HTTP/API/DB execute intended logic and business rights? | Health checks, request IDs, app logs |
| Telemetry / detection | Did events reach monitoring and generate quality alerts? | SIEM, NDR/IDS, DNS logs, correlation IDs |

Each test must name the layer under test. For instance, a firewall negative test might expect **drop SYN**. Yet if the firewall is configured for **TCP reject** and the client sees `connection refused`, that can still be a valid deny if policy evidence confirms it. Never grade solely on client error codes.

## 4. Defining Scope, Stop Conditions, and Responsibilities

Before running a lab or staging test cycle, prepare a short brief:

| Field | Example in Lesson |
| --- | --- |
| Lab / test run ID | `LAB-ACCESS-013-R01` |
| Environment | Linux practice host, isolated namespaces; no Internet link |
| Owners | Learner and lab host administrator |
| Objective | Verify CLIENT reaches WEB while GUEST is barred from WEB |
| Authorized sources | `lab-client`, `lab-guest` |
| Target | `lab-server`, HTTP port 8080 |
| Tools | `iproute2`, `nftables`, `curl`, Python 3 HTTP server |
| Limits | Single connections, no port scanning, no heavy load |
| Timing | Record UTC time before and after each test |
| Stop triggers | Lab host shows real-network impact, CPU/RAM spikes, or out-of-scope drift |
| Recovery | Stop HTTP servers and delete only lab-created namespaces |

Setup steps below require `sudo` and Linux support for network namespaces, veth, and conntrack/nftables. **Run only on a dedicated lab host**; never use examples to alter a production machine's firewall. Without admin rights or kernel support, complete the design sections, expected/observed tables, and synthetic log checks instead of running live namespaces.

### 4.1. Security Objectives Requiring Sign-Off

- Who decided CLIENT may reach WEB?
- Why must GUEST be prevented?
- Where is enforcement located, and are there alternate paths bypassing it?
- When rules break, who fixes, who approves, and who runs regression checks?
- Are logs sufficient for SOC to detect out-of-policy access?

In real organizations, these belong to policy owners, network/platform owners, app owners, SOC, and risk owners per RACI. In the lab, learners represent these roles and still document ownership explicitly.

## 5. Designing the Isolated Lab Topology

We create four network namespaces inside **one Linux machine**, linked by three veth pairs:

- `lab-client`: simulates an authorized application host.
- `lab-guest`: simulates a guest network barred from internal servers.
- `lab-server`: test HTTP server.
- `lab-router`: three-interface router running a stateful firewall.

~~~mermaid
flowchart LR
    C["lab-client\n192.0.2.10/24"] -->|"c0 ⇄ rc0"| R["lab-router\nnftables forward"]
    G["lab-guest\n198.51.100.10/24"] -->|"g0 ⇄ rg0"| R
    R -->|"rs0 ⇄ s0"| S["lab-server\n203.0.113.20/24\nHTTP :8080"]
    R --> L["Counters + flow evidence"]
    L --> O["Tester / SOC"]
~~~

Address table:

| Namespace | Interface | IPv4 | Gateway |
| --- | --- | --- | --- |
| lab-client | c0 | 192.0.2.10/24 | 192.0.2.1 |
| lab-router | rc0 | 192.0.2.1/24 | Not needed |
| lab-guest | g0 | 198.51.100.10/24 | 198.51.100.1 |
| lab-router | rg0 | 198.51.100.1/24 | Not needed |
| lab-server | s0 | 203.0.113.20/24 | 203.0.113.1 |
| lab-router | rs0 | 203.0.113.1/24 | Not needed |

**Policy model:** allow only `lab-client` to `lab-server:8080/tcp`. `lab-guest → lab-server:8080` must be blocked. All other forwarding is blocked by default, while return packets of permitted sessions must pass.

There is no NAT or Internet gateway. Namespaces connect solely via the router namespace within this model. This miniature model teaches segmentation; it does not simulate full Wi-Fi, cloud, VPN, or identity security.

## 6. Building the Linux Network Namespace Environment

Read all commands first and confirm the host has no colliding namespace or interface names. Create only names chosen for this lab. Examples below are meant to run sequentially in the lab host terminal.

### 6.1. Check Prerequisites

~~~bash
# On the dedicated lab Linux host
ip -V
nft --version
python3 --version
curl --version

# Check beforehand to avoid colliding with another running lab
ip netns list
ip link show
~~~

Install `iproute2`, `nftables`, `curl`, and `python3` via valid lab package workflows; never alter host-wide firewalls or corporate segmentation policies.

### 6.2. Create Four Namespaces

~~~bash
sudo ip netns add lab-client
sudo ip netns add lab-guest
sudo ip netns add lab-server
sudo ip netns add lab-router
~~~

On shared hosts, avoid these names if already taken. Never delete someone else's namespace to free a name.

### 6.3. Create Three Veth Connections

~~~bash
# CLIENT <-> ROUTER
sudo ip link add c0 type veth peer name rc0
sudo ip link set c0 netns lab-client
sudo ip link set rc0 netns lab-router

# GUEST <-> ROUTER
sudo ip link add g0 type veth peer name rg0
sudo ip link set g0 netns lab-guest
sudo ip link set rg0 netns lab-router

# SERVER <-> ROUTER
sudo ip link add s0 type veth peer name rs0
sudo ip link set s0 netns lab-server
sudo ip link set rs0 netns lab-router
~~~

Interfaces `rc0`, `rg0`, and `rs0` sit inside `lab-router`; `c0`, `g0`, and `s0` sit in their respective endpoint namespaces.

### 6.4. Assign IPs and Bring Up Interfaces

~~~bash
sudo ip -n lab-client addr add 192.0.2.10/24 dev c0
sudo ip -n lab-router addr add 192.0.2.1/24 dev rc0

sudo ip -n lab-guest addr add 198.51.100.10/24 dev g0
sudo ip -n lab-router addr add 198.51.100.1/24 dev rg0

sudo ip -n lab-server addr add 203.0.113.20/24 dev s0
sudo ip -n lab-router addr add 203.0.113.1/24 dev rs0

sudo ip -n lab-client link set lo up
sudo ip -n lab-client link set c0 up
sudo ip -n lab-guest link set lo up
sudo ip -n lab-guest link set g0 up
sudo ip -n lab-server link set lo up
sudo ip -n lab-server link set s0 up

sudo ip -n lab-router link set lo up
sudo ip -n lab-router link set rc0 up
sudo ip -n lab-router link set rg0 up
sudo ip -n lab-router link set rs0 up
~~~

### 6.5. Configure Routes

~~~bash
sudo ip -n lab-client route add default via 192.0.2.1
sudo ip -n lab-guest route add default via 198.51.100.1
sudo ip -n lab-server route add default via 203.0.113.1

# Enable forwarding ONLY inside namespace lab-router
sudo ip netns exec lab-router sysctl -w net.ipv4.ip_forward=1
~~~

Enabling `ip_forward` in `lab-router` does not mean firewall flows are permitted. Routing determines **paths**, whereas nftables determines **permission to traverse**. Both are checked when verifying allow/deny.

### 6.6. Check Topology Before Placing Firewall Rules

~~~bash
sudo ip -n lab-client address show
sudo ip -n lab-client route
sudo ip -n lab-guest route
sudo ip -n lab-server route
sudo ip -n lab-router address show

# Check connectivity ONLY to each client's local link gateway
sudo ip netns exec lab-client ping -c 2 192.0.2.1
sudo ip netns exec lab-guest ping -c 2 198.51.100.1
~~~

If a client cannot ping its **gateway on its own link**, fix interfaces, IPs, and links first. Never troubleshoot firewall forwarding before local link connectivity works. Ping is used here in the lab because we manage the gateway; real networks often filter ICMP by policy.

## 7. Apply Least-Privilege Firewall Policy

We use **nftables inside namespace `lab-router`**. One rule permits TCP 8080 from CLIENT to SERVER, one explicit deny counts GUEST, and one rule handles established sessions. All other forwarding is dropped.

**Note:** this config belongs strictly to the test namespace; never apply it to the host's real firewall.

~~~bash
sudo ip netns exec lab-router nft -f - <<'NFT'
table inet lab_acl {
  chain forward {
    type filter hook forward priority 0; policy drop;

    # Return traffic for permitted connections
    ct state established,related counter accept

    # Only CLIENT may open new connections to WEB:8080
    iifname "rc0" oifname "rs0" ip saddr 192.0.2.10 ip daddr 203.0.113.20 tcp dport 8080 ct state new counter accept

    # GUEST -> WEB:8080 must be blocked, with a dedicated counter
    iifname "rg0" oifname "rs0" ip saddr 198.51.100.10 ip daddr 203.0.113.20 tcp dport 8080 counter drop

    # All other forwarded flows denied by default
    counter drop
  }
}
NFT
~~~

**Important characteristics:**

- `ct state established,related` permits established-session packets and related packets in reverse so valid sessions do not break.
- `ct state new` for CLIENT scopes tightly by source, destination, port, and interfaces.
- GUEST's deny rule sits before the catch-all so it maintains a separate counter; everything else is still dropped.
- `forward` handles packets **traversing the router**. Traffic destined for `lab-router`'s own IPs hits the `input` hook, which this lab does not use to prove forwarding policy.
- `counter` displays matching packet/byte counts. It is not a rich flow log with identity; tracing specifics requires scoped capture/logging.
- Netfilter connection tracking lives per namespace. Stateless protocols like UDP behave differently from TCP.

Verify loaded rules:

~~~bash
sudo ip netns exec lab-router nft -a list chain inet lab_acl forward
~~~

If `nft` is missing or the kernel lacks support, **stop execution and document the environment limit**. Never substitute `flush ruleset` on the host, as that impacts real networking.

## 8. Stand Up a Valid Canary Service

Open **Terminal A** on the same lab host and keep it running throughout testing:

~~~bash
sudo ip netns exec lab-server \
  python3 -m http.server 8080 --bind 203.0.113.20
~~~

Python's HTTP server serves the current working directory, so start it only from a lab folder **containing no private data or sensitive files**. In strict labs, create a dedicated empty directory beforehand; never expose personal user directories with this command.

**Expected:** server listens on `203.0.113.20:8080` inside `lab-server`, unreachable from the Internet. Check listener and local responsiveness inside the server namespace from another terminal:

~~~bash
sudo ip netns exec lab-server ss -lnt
sudo ip netns exec lab-server \
  curl --head --max-time 5 http://203.0.113.20:8080/
~~~

HTTP 200 or an expected success code proves the canary is healthy at test time. If the canary fails to respond, **never mark a negative test successful**, since timeouts may come from a dead service.

You may substitute another internal HTTP stub if Python 3 is unavailable; record exact endpoint and health before every test batch.

## 9. Build the Test Matrix Before Running

Minimal template for the configured topology:

| Test ID | Source | Destination | Protocol | Expected | Reason |
| --- | --- | --- | --- | --- | --- |
| T01 | lab-client (192.0.2.10) | lab-server:8080 | TCP/HTTP | **ALLOW** | Approved application flow |
| T02 | lab-guest (198.51.100.10) | lab-server:8080 | TCP/HTTP | **DENY** | Guest barred from internal access |
| T03 | lab-client | lab-guest:8080 | TCP | **DENY** | No rule permitting inter-zone path |
| T04 | lab-client | lab-server:8080 | Return TCP/HTTP | **ALLOW, stateful** | Reply packets belong to T01 session |
| T05 | lab-server | lab-client:8080 | Newly initiated TCP | **DENY** | No permission to initiate in reverse |
| T06 | lab-client | lab-server:8080 | TCP/HTTP post-valid-rule-edit | **ALLOW** | Regression verification |

**Grading conditions:** only T01 and T02 are complete, ready-to-run tests against the current canary; T03 and T05 need an **additional destination listener/canary** to separate firewall deny from “no service listening”. T04 is indirectly proven by T01's response and the `established,related` counter; T06 applies to an approved lab rule change. Never mark T03/T05 PASS from timeout without a listener.

Every test must record: execution ID, UTC, source identity/IP, destination IP/port, expected decision, actual client result, firewall counter/event, server-side evidence, and final verdict.

## 10. Run Positive Test: CLIENT Must Reach WEB

From **Terminal B** on the lab host:

~~~bash
# Record counter state before testing
sudo ip netns exec lab-router nft list chain inet lab_acl forward

# Send HTTP HEAD request from authorized source
sudo ip netns exec lab-client \
  curl --head --connect-timeout 3 --max-time 8 \
  http://203.0.113.20:8080/

# Read counters after test
sudo ip netns exec lab-router nft list chain inet lab_acl forward
~~~

**Technical expectations:**

1. Client establishes TCP to server:8080 through `lab-router`.
2. Firewall matches the specific `rc0` → `rs0` allow rule.
3. Return packets pass via `ct state established,related`.
4. Canary receives request; client receives valid HTTP reply.
5. Allow counter increments compared to before; established counter increments for return/subsequent packets.

**Do not conclude solely from `curl` exit code.** If HTTP returns 404 while TCP/TLS connected, transport may pass while the app endpoint needs fixing. Here `http.server` on `/` expects success when the served directory exists and is readable.

Sample result record:

~~~yaml
test_id: T01
execution_id: LAB-ACCESS-013-T01-001
source: lab-client
destination: 203.0.113.20:8080
expected: ALLOW
observed_transport: CONNECTED
observed_application: HTTP_SUCCESS
enforcement_rule: client-to-server-8080-allow
rule_counter_increased: true
server_received_request: true
result: PASS
~~~

Values in the YAML are **illustrative examples**, not results already executed on the learner's environment.

## 11. Run Negative Test: GUEST Must Not Reach WEB

First confirm the canary is still healthy via `lab-server` or T01. Then execute:

~~~bash
sudo ip netns exec lab-router nft list chain inet lab_acl forward

sudo ip netns exec lab-guest \
  curl --head --connect-timeout 3 --max-time 8 \
  http://203.0.113.20:8080/

sudo ip netns exec lab-router nft list chain inet lab_acl forward
~~~

Because the firewall uses **drop**, the client normally times out. If a policy uses **reject**, error messages differ; the core criterion is *no policy-violating session established* backed by enforcement evidence.

**How to confirm T02 cleanly:**

- T01 still succeeds, proving the server is alive.
- `lab-guest` has valid IP, interface, and route to the router, ruling out local disconnect.
- Counter on deny rule `rg0 → rs0`, source `198.51.100.10`, destination `203.0.113.20:8080` increments when T02 runs.
- HTTP server logs zero T02 requests.
- No alternate path bypasses `lab-router` in the locked topology.

When all evidence aligns, record **PASS (expected DENY)**. If the client times out while the deny counter stays unchanged, investigate routing, source IP, interfaces, nft chain, rule matching, and probe status before claiming proper blocking.

Example inconclusive record:

~~~yaml
test_id: T02
execution_id: LAB-ACCESS-013-T02-001
source: lab-guest
destination: 203.0.113.20:8080
expected: DENY
observed_client: CONNECT_TIMEOUT
deny_rule_counter_increased: false
server_received_request: false
result: INCONCLUSIVE
next_check: Verify source routing, nft policy matching and canary health
~~~

Key lesson: a routing fault or broken link also makes clients fail, yet **does not prove segmentation works properly**.

## 12. Testing Return Traffic: Is a Stateful Firewall Enough?

A stateful firewall must handle more than the initial packet; it must permit replies for accepted sessions. In this lab, `ct state established,related` sits above the new-connection allow rule to carry reverse-direction packets.

During T01:

- Initial SYN from CLIENT to SERVER matches the `new` TCP/8080 rule.
- SYN-ACK from SERVER to CLIENT belongs to the tracked session and is accepted by state.
- Subsequent HTTP packets flow based on session state.

If the allow counter rises while the client still times out, check `established,related` counters, return routes, service health, conntrack, and interface errors. Allowing SYN alone does not prove the return path works.

To inspect without altering policies in the authorized lab:

~~~bash
sudo ip netns exec lab-router nft -a list chain inet lab_acl forward
sudo ip -n lab-router -s link show rc0
sudo ip -n lab-router -s link show rs0
~~~

**Note:** a TCP packet traversing a router does not guarantee every return packet appears in a central log store. Rule counters are local; expanding the lab to SOC requires verifying telemetry ingestion separately.

## 13. Upgrading the Lab: Proving a Port Is Blocked Even When a Service Listens

A common testing flaw is concluding “port 9090 is blocked” when the server was never listening on 9090. To test properly, open **Terminal C** and start a second HTTP listener on the server at port 9090:

~~~bash
sudo ip netns exec lab-server \
  python3 -m http.server 9090 --bind 203.0.113.20
~~~

On the lab host, confirm the new canary responds locally inside the target namespace:

~~~bash
sudo ip netns exec lab-server \
  curl --head --max-time 5 http://203.0.113.20:9090/
~~~

Next, test port 9090 from CLIENT:

~~~bash
sudo ip netns exec lab-client \
  curl --head --connect-timeout 3 --max-time 8 \
  http://203.0.113.20:9090/
~~~

The firewall has no rule permitting port 9090, so the new connection must hit the **catch-all drop**. Use counters and server logs to confirm:

| Observation | Meaning |
| --- | --- |
| Server:9090 replies locally | Target is genuinely listening and ready |
| Client:8080 succeeds | Route and valid allow rule remain healthy |
| Client:9090 fails to connect | Flow denied as expected |
| Catch-all drop counter increments | Enforcement proof for the forbidden branch |
| Server logs no request from CLIENT:9090 | Consistent with router drop decision |

Assign port 9090 its own test ID `T07` so it does not alter the meaning of T01–T06. If missing routes or a dead listener caused failure, record **INVALID_TEST** or **INCONCLUSIVE** depending on evidence, never PASS.

## 14. Packet Observation and Avoiding False Conclusions When Logs Are Missing

In a small lab, you can inspect counters and, if authorized, run bounded captures inside the router namespace. Capturing can collect sensitive addresses/metadata on real networks; here we capture only learner-owned canary traffic.

~~~bash
# On lab host: inspect packets at router's GUEST side, max 30 packets
sudo ip netns exec lab-router \
  tcpdump -ni rg0 -c 30 -s 96 \
  'host 203.0.113.20 and tcp port 8080'
~~~

Capturing on `rg0` can show GUEST's SYN **arriving at the router**. If the firewall drops it before forwarding to `rs0`, the server never receives SYN; verify with a second capture on `rs0` or exact rule counters. Still:

- Absence of packets on an interface does not prove no connection existed; tests may not have run or capture targeted the wrong interface.
- Captures do not replace rule ID/decision logs, especially behind multiple NAT, proxy, or stateful firewall layers.
- Starting capture after a request misses the event.
- Missing SIEM telemetry does not mean the firewall failed to block; it may be a logging/pipeline failure.
- Counters can increment from background noise if the lab is imperfectly isolated; record timestamps and before/after deltas.

In production, check firewall deny logs, flow logs, session tables, and distributed traces before resorting to PCAPs.

## 15. Checking DNS to Avoid Misgrading Access Failures

The core lab uses direct IPs to reduce variables. In real apps, users connect via FQDNs. Testing by hostname brings in DNS protection and risks like split-horizon DNS, wrong resolver views, or cached records.

Suppose intended policy is:

- `app.internal.example.test` resolves to the permitted WEB server.
- CLIENT uses the internal resolver; GUEST is barred from resolving sensitive internal assets per design.
- **Receiving an IP** does not mean TCP access to that IP is allowed.

Procedure:

1. Check resolver and DNS response from the exact network context.
2. Confirm A/AAAA and TTL, matching the resolved IP against policy targets.
3. Run TCP/HTTP tests by hostname and record the hostname → IP mapping at test time.
4. Inspect DNS logs and firewall logs separately. For DNS security, test a policy-blocked canary domain to prove domain filtering works.
5. If DNS fails, never use HTTP timeout as proof of firewall deny. Classify as **DNS_FAILURE** or **INVALID_TEST** for firewall testing purposes.

Read-only verification example on a Linux lab host with a configured resolver:

~~~bash
getent ahosts app.internal.example.test
resolvectl query app.internal.example.test
~~~

It is **not mandatory** to deploy a DNS server for the namespace lab in this section. If DNS is omitted, explicitly state “network access control tested by destination IP only”. Accurate scope reporting is far better than pretending an unbuilt component ran.

## 16. Testing Zone-Based Segmentation, Not Just IP Addresses

In real environments, network security operates by **zone**, **subnet**, **identity**, **security group**, or **workload label**, not solely fixed IPs.

Example decision table for a three-tier system:

| Source Zone | Destination Zone | Service | Expected | Notes |
| --- | --- | --- | --- | --- |
| WEB | APP | TCP 443 | ALLOW | Approved backend flow |
| APP | DATA | TCP 5432 | Bounded ALLOW | App workloads only to database |
| WEB | DATA | TCP 5432 | DENY | Prevent bypassing APP tier |
| GUEST | APP | TCP 443 | DENY | No internal network access |
| ADMIN | NETWORK-MGMT | SSH/TLS admin | Strong-auth ALLOW | Via bastion/ZTNA per procedure |
| APP | INTERNET | Egress to approved service | Policy ALLOW | Via egress firewall/proxy |
| APP | INTERNET | Unapproved egress | DENY | With matching deny logs |

**Check carefully:** WEB can reach APP, yet must not bypass APP to reach DATA; stray routes or rules at intermediate tiers can break segmentation even when individual firewalls look correct.

A good test matrix covers:

- At least one valid connection for every mandatory flow.
- An unauthorized connection to the same destination from a **different source zone**.
- A connection from the same source zone to a **different port or service**.
- An access attempt outside the test identity's privileges.
- Approved or policy-violating alternate paths (VPN, public IP, peering, cloud attachments) within scope.

Never turn testing into full port scanning or out-of-scope probing. Every test needs a hypothesis and a pre-approved target.

## 17. Testing Access Paths Through VPN or ZTNA

VPN/ZTNA adds user, device, and path conditions. Two connections to the same destination IP and port can thus yield opposite results depending on identity, trust posture, or tunnel policy.

Staging example:

| ID | Identity | Device Posture | Resource | Expected |
| --- | --- | --- | --- | --- |
| VPN-01 | Ops group employee | Compliant device | Internal portal | ALLOW |
| VPN-02 | Non-Ops employee | Compliant device | Ops-only portal | DENY |
| VPN-03 | Entitled user, non-compliant device | Failed posture | Internal portal | Policy DENY |
| VPN-04 | Revoked account | No valid session | Internal portal | DENY |
| VPN-05 | Entitled employee | Approved alternate tunnel | Internal portal | ALLOW via approved path |

Steps:

1. Verify test account authorization and explicit group/role state.
2. Confirm VPN session/tunnel, assigned IP, routes, DNS view, and connector health.
3. Reconcile access decisions in ZTNA/IdP and firewall segmentation.
4. Run a minimal request to the resource; verify result without touching business data.
5. Save redacted auth logs, policy IDs, and session IDs.
6. Ensure deny tests do not fail falsely due to down target apps or invalid certs.

**Never disable MFA, spoof identities, or test someone else's account just to force a deny.** Use pre-configured test accounts with defined roles. This lesson does not require installing a live VPN/ZTNA; the above shows how to adapt the test matrix to organization-provided infrastructure.

## 18. IDS/IPS, SOC, and How “Blocking” Differs from “Detecting”

In the firewall lab, counters show packets matched rules. Expanding to IDS/IPS, NDR, and SOC separates three objectives:

1. **Enforcement:** are policy-violating flows blocked at the firewall, NAC, IPS, or ZTNA?
2. **Detection:** do appropriate alerts fire on repeated denies, invalid patterns, or policy violations?
3. **Response:** does SOC ingest, triage, and handle them per runbook?

A **detection-only** IDS fires alerts without blocking connections. An IPS may block packets without its alert reaching SIEM. A normal firewall deny does not automatically warrant a high-severity incident per single packet.

Evidence table:

| Observation | Can Conclude | Cannot Conclude Yet |
| --- | --- | --- |
| Firewall deny counter rises; canary gets nothing | Deny rule matching packets at enforcement point | SOC received an alert |
| IDS fires signature alert | IDS saw traffic matching rule | Connection was blocked |
| SIEM shows deny event | Pipeline ingested the event | Rule works across every path |
| SOC opens case and triages properly | Operational response worked in test | Entire threat scenario is mitigated |
| Gateway shows no logs | Missing evidence at that gateway | Zero traffic existed |

Measuring detection rate requires ground truth and separate positive/negative sets; never use alert counts as the sole metric. Here the primary focus is **access control**, with detection as a supplementary design requirement.

## 19. Checking Paths Outside Firewalls or Proxies

A classic mistake is seeing one firewall block one path and concluding **the destination is unreachable by any path**. In real systems, evaluate:

- Multiple default gateways or policy-based routing.
- Direct Internet access, NAT gateways, VPN split tunnels.
- IPv4 and IPv6 having mismatched policies.
- Cloud VPC/VNet peering, transit hubs, private endpoints, route propagation.
- Workloads with multiple interfaces or network namespaces.
- Proxies enforced only in browsers while background processes bypass them.
- Failovers routing traffic onto backup links with different policies.
- Containers/service meshes where some workloads sit outside CNI/mesh enforcement.

Never build bypasses in production just to “see if it gets through”. First review **read-only effective routes, policy graphs, flow logs, inventories, and enforcement logs**. Then run bounded synthetic canary tests solely within authorized scope.

**Criteria:** if a valid approved alternate path has equivalent controls, mark **APPROVED_ALTERNATIVE**. If a mandatory-controlled flow traverses a path lacking enforcement, open a finding with risk, evidence, and owner rather than altering broad routing without impact analysis.

## 20. IPv4, IPv6, NAT, and Session State

The lab uses IPv4 to isolate basic variables. When applying in reality:

### IPv4 and IPv6

Dual-stack endpoints may connect over IPv6 even when IPv4 rules are tight. Test matrices must track address families, A/AAAA answers, routes, and firewall coverage. Never treat an IPv4 negative test as proof all traffic is blocked.

### NAT and Session Tracking

Post-NAT source IPs differ from app-level IPs. Reconciling logs requires pre/post-NAT IPs/ports, zones, timestamps, and session IDs. A pre-NAT rule matches different addresses than a post-NAT enforcement point, depending on product.

### Proxies and Upstream Connections

When clients use forward proxies, the proxy opens a new connection to the backend. Egress firewalls may see the proxy IP instead of the workstation; correlate proxy request IDs with gateway flows.

### Return Packets

Stateful policies normally permit replies for allowed sessions; stateless firewalls, NACLs, or controls require matching return rules. Never assume “open inbound only” works on every firewall type.

## 21. Cloud Lab: Mapping the Allow/Deny Matrix to a VPC or VNet

In cloud environments, multiple layers interact:

~~~mermaid
flowchart LR
    A["Workload A"] --> SG["Security group / NSG"]
    SG --> RT["Subnet route table"]
    RT --> FW["Network firewall / transit"]
    FW --> B["Workload B / service"]
    A -. "Audit/flow log" .-> L["Central observability"]
    SG -.-> L
    FW -.-> L
    B -.-> L
~~~

The diagram illustrates factors to examine; actual packet evaluation order varies across cloud platforms. Never infer a provider's internal packet pipeline from a conceptual sketch.

Staging flow checklist:

1. Identify exact resource IDs, workload identities, subnets, route tables, and network zones for source/target.
2. Check effective routes, peering/transit, Internet/NAT gateways, and return paths.
3. Review security groups/NSGs, network ACLs, and firewall rules for the target protocol/port.
4. Confirm the VM/process/service actually listens on that port.
5. Run approved positive/negative tests against canary endpoints.
6. Reconcile VPC/VNet flow logs, firewall logs, LB/access logs, and policy change audit trails.
7. Check for drift post-deployment or when creating new subnets/VPCs.

An **ACCEPT** flow log from one layer can still be dropped at another layer; ACCEPT/REJECT meanings depend on vantage point and product. Conversely, missing flow logs may be collection config or sampling, not absence of packets.

## 22. Kubernetes: Checking Ingress and Egress Policies Properly

In Kubernetes, policies apply by namespace, Pod labels, and CNI. Having a NetworkPolicy YAML does not isolate Pods if the CNI ignores it or another policy grants wider access.

Example **default deny ingress** for a test namespace:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: lab-app
spec:
  podSelector: {}
  policyTypes:
    - Ingress
~~~

This selects all Pods in the namespace for **Ingress** only; it sets no default-deny **Egress**. Active Kubernetes NetworkPolicies combine additively across allows rather than evaluating sequentially like traditional firewalls.

Sample test matrix:

| Test | Source | Destination | Expected |
| --- | --- | --- | --- |
| K8S-01 | Same-namespace Pod with matching allow policy | API service | ALLOW |
| K8S-02 | Unauthorized external-namespace Pod | API service | DENY |
| K8S-03 | Permitted Pod | Required DNS service | ALLOW if policy specifies |
| K8S-04 | Pod disallowed egress | External canary | DENY if egress policy enforced |

In a test cluster:

~~~bash
kubectl get pods -n lab-app -o wide
kubectl get services -n lab-app
kubectl get endpointslices -n lab-app
kubectl get networkpolicies -n lab-app
~~~

Also inspect CNI/mesh-specific policies, Service endpoints, DNS, and both source/destination policies. These commands are **read-only** and cannot prove allow/deny by themselves; run ground-truth tests with canary workloads and accurate logs.

With service mesh mTLS, transport connections allowed by CNI can still be rejected by mesh identity/authentication. Record each layer separately so you do not misfix NetworkPolicy.

## 23. Diagnosing a Failed Test

A negative test can fail in two directions:

- **Unexpected allow:** policy-violating access succeeds.
- **False PASS from timeout:** connection fails for reasons outside the tested control.

A positive test can also fail due to missing listeners, DNS, routes, firewalls, TLS, or app faults. Follow this decision tree:

~~~mermaid
flowchart TD
    A["Test has source, dest, policy, ground truth?"] -->|No| X["INVALID_TEST"]
    A -->|Yes| B{"Target canary healthy?"}
    B -->|No| X
    B -->|Yes| C{"Source and route accurate?"}
    C -->|No| R["Fix topology / test setup"]
    C -->|Yes| D{"Enforcement has event/counter for flow?"}
    D -->|No| E["Check bypass, rule matching,\ntelemetry, and sensor placement"]
    D -->|Yes| F{"Decision matches expected?"}
    F -->|No| G["POLICY_FAIL: assess risk,\npropose controlled fix"]
    F -->|Yes| H{"Client/server outcome matches?"}
    H -->|No| I["Diagnose TLS, backend,\nreturn path, or logs"]
    H -->|Yes| J["PASS: save evidence\nand verification scope"]
~~~

### 23.1. Common Causes

| Symptom | Likely Cause | Priority Check |
| --- | --- | --- |
| CLIENT:8080 times out, allow counter flat | Wrong source, wrong route/interface, rule mismatch | Namespace routes/IPs, `iifname`/`oifname` |
| CLIENT:8080 times out, allow counter increments | Return path, server, conntrack, or downstream drop | Server health, established counter, packet path |
| GUEST:8080 succeeds | Alternate route/policy or overly broad allow rule | Effective policy, path, enforcement |
| GUEST:8080 times out, deny counter flat | Routing fault, missing listener, wrong interface | Canary health and routes |
| Deny counter increments yet canary sees request | Different flow hit or alternate path | Source/dest/time correlation, topology |
| HTTP returns 403 while TCP OK | Application/WAF permission denial | Auth, WAF rule, request ID |
| Reachable over IPv6 only | IPv6 policy differs from IPv4 | IPv6 routes/rules, DNS AAAA |
| Bypass appears after failover | Secondary gateway lacks policy or routes diverge | HA, change history, backup path |
| SIEM lacks events while local counter increments | Logging disabled or pipeline broken | Syslog/collector/parser/retention |
| Intermittent outcomes | Timing, route convergence, NAT/state timeout, loss | Metrics, flow logs, test window |

Fix config mistakes through change control and re-test both allow and deny. **Never** add broad allow-any/deny-any rules in production just to test a theory.

## 24. Evaluating Evidence and Classifying Results

Use a clear status for each test execution:

| Status | When Used |
| --- | --- |
| **PASS_ALLOW** | Permitted flow works at required layer and traverses valid enforcement |
| **PASS_DENY** | Forbidden flow rejected, canary healthy, expected control matched |
| **FAIL_UNEXPECTED_DENY** | Valid flow blocked due to misconfigured policy or path |
| **FAIL_UNEXPECTED_ALLOW** | Out-of-policy flow reaches target or bypasses mandatory control |
| **INCONCLUSIVE** | Insufficient data to separate policy from routing/service/telemetry |
| **INVALID_TEST** | Bad test setup, down canary, invalid preconditions, or test did not execute |
| **NOT_RUN** | Not executed; never counted as PASS |

**Grading nuances:**

- `PASS_ALLOW` requires application-level results meeting criteria plus path proof; `TCP handshake` alone is not enough when HTTP is required.
- `PASS_DENY` must prove the intended control blocked it, unless design accepts an approved equivalent control.
- Never mark deny PASS if the target lacks a listener or test lacks a route, even when the client times out.
- Scope unexpected allows carefully; it might be a valid unrecorded exception or a real vulnerability.
- When tests fail due to broken setup, record `INVALID_TEST` or `NOT_RUN` instead of changing expected results.

**Sample test log:**

~~~csv
run_id,test_id,source,destination,protocol,expected,observed,firewall_evidence,canary_evidence,result
R01,T01,lab-client,203.0.113.20:8080,TCP,ALLOW,HTTP_SUCCESS,allow-counter-increased,received,PASS_ALLOW
R01,T02,lab-guest,203.0.113.20:8080,TCP,DENY,TIMEOUT,deny-counter-increased,not-received,PASS_DENY
R01,T07,lab-client,203.0.113.20:9090,TCP,DENY,TIMEOUT,catchall-counter-increased,listener-healthy,PASS_DENY
~~~

The CSV rows are **illustrative expected data**; record as live results only after running and collecting evidence.

## 25. Completion and Test Quality Metrics

### 25.1. Primary Metrics

Across validly executed tests:

\[
\text{Policy pass rate}=\frac{\text{Count of PASS_ALLOW + PASS_DENY}}{\text{Total valid executed tests}}
\]

Separate the two ratios:

\[
\text{Allow success rate}=\frac{\text{PASS_ALLOW}}{\text{Total valid ALLOW tests}}
\]

\[
\text{Deny enforcement rate}=\frac{\text{PASS_DENY}}{\text{Total valid DENY tests}}
\]

If any denominator is 0, report **N/A** rather than 100%.

### 25.2. Coverage and Confidence

**Test matrix coverage** = validly executed test cases / mandatory cases within approved scope.

**Evidence completeness** = valid tests having client result + enforcement evidence + canary/endpoint evidence / total valid tests.

**Policy drift findings** = cases where live configuration diverges from baseline, grouped by zone, asset, path, and owner.

Never equate **100% PASS across 3 tests** with **100% security across the whole network**. Always pair metrics with scope: source/destination, protocol, run count, address family, routing/failover state, and execution time.

### 25.3. Calculation Example

Suppose a batch has 12 mandatory cases; 10 ran, yet 1 was invalid due to a down canary. Across the 9 valid tests:

- 4 ALLOW tests: 3 PASS_ALLOW, 1 FAIL_UNEXPECTED_DENY.
- 5 DENY tests: 4 PASS_DENY, 1 FAIL_UNEXPECTED_ALLOW.

Then:

\[
\text{Policy pass rate}=\frac{3+4}{9}\approx77.8\%
\]

\[
\text{Allow success rate}=\frac{3}{4}=75\%,\qquad
\text{Deny enforcement rate}=\frac{4}{5}=80\%
\]

Valid test coverage of mandatory catalog = 9/12 = **75%**. Invalid tests count as neither PASS nor FAIL and require scheduling a rerun. If reporting “attempted”, 10/12 = 83.3% is a separate metric and must be labeled distinctly.

## 26. Reporting Findings and Remediation Plans

When discovering **FAIL_UNEXPECTED_ALLOW**, report at minimum:

1. **Violating flow:** source asset/identity/zone, target, and protocol/port.
2. **Expected policy:** requirement demanding deny and who approved it.
3. **Observed behavior:** timestamp, client result, server/canary, and enforcement output.
4. **Path/evidence:** routes, NAT, firewall rule ID, events/counters, proxy or cloud flow logs.
5. **Impact scope:** single workload, subnet, multiple zones, or backup paths.
6. **Risk:** unauthorized access exposure, active compensating controls, and impacted data/assets.
7. **Owner/action:** accountable team, fix direction, and approval authority.
8. **Validation:** positive/negative retests, rollback criteria, and collateral impact checks.

Format example:

~~~yaml
finding_id: LAB-013-F01
scenario: GUEST reaches internal WEB service unexpectedly
environment: staging
policy_expected: guest-to-internal-deny
source_zone: GUEST
destination: 203.0.113.20:8080
test_id: T02
observed:
  client: HTTP_SUCCESS
  server: request_received
  enforcement: no_matching_deny_on_expected_path
  timestamp_utc: 2026-11-28T04:00:00Z
classification: FAIL_UNEXPECTED_ALLOW
impact: Unauthorized reachability of internal test service
owner: network-platform
reviewer: security-architecture
action:
  - Confirm effective routing and enforcement
  - Correct scoped policy through approved change
  - Retest T01 and T02
  - Verify logs and alternative paths
status: OPEN
~~~

Data is a **synthetic example**, not a live run. In real environments, never put tokens, PII, private keys, or customer-data PCAPs into open reports.

### 26.1. Fixing the Exact Root Cause

- **Wrong rule:** add a least-privilege rule matching source/zone, destination/service, and product evaluation order; review and prepare rollback.
- **Wrong route:** steer path through enforcement, checking return paths, HA, NAT, and related subnets.
- **Wrong identity:** fix user/device/workload mapping or ZTNA/NAC entitlements; never disable MFA.
- **Wrong DNS:** fix resolver/zone/view when blocking positive tests; never substitute DNS results for firewall conclusions.
- **Missing logs:** fix ingestion/parser/clocks while keeping real enforcement findings intact.
- **Unexpected bypass:** audit all equivalent paths and onboarding guardrails to prevent recurrence.
- **Unhealthy server:** hand to application owner and retest once healthy; never alter firewall rules without evidence.

## 27. Regression Testing After Changes

After fixing a policy, always retest **both directions**:

- Previously failing case meets expected decision.
- Previously working legitimate cases remain permitted without business disruption.
- Other forbidden cases in the same segment remain blocked with no overly broad allow introduced.
- Matching logs, counters, request IDs, and alerts appear.
- Backup/failover paths, IPv6, cloud, or VPN create no new exceptions.

In real projects, integrate checks into CI/CD or policy-as-code:

~~~text
FOR EACH authorized_flow:
    verify source identity and expected destination/protocol
    verify effective route crosses approved enforcement
    simulate policy decision from desired configuration
    run approved synthetic connectivity test where feasible
    collect enforcement and application evidence
    fail change review if required positive test fails

FOR EACH forbidden_flow:
    validate deny expectation and actual enforcement path
    check route alternatives and address families in scope
    run approved negative test against healthy canary
    fail change review if unexpected allow is confirmed

publish coverage, evidence, deviations, owner, rollback decision
~~~

These steps model a workflow, not a script to edit live networks autonomously. Static policy checks catch errors pre-deployment; runtime tests prove packets traverse the intended live path.

## 28. Scenario-Based Extension Exercises

### 28.1. Adding a DATA Zone

Extend the topology into `WEB → APP → DATA` or add a `lab-data` namespace. Proposed policy:

- `lab-client` reaches only the application on its permitted service port.
- An APP workload connects to DATA on the test database port.
- GUEST and CLIENT cannot connect directly to DATA.

**Requirement:** build a matrix adding two positive and three negative tests; check listeners, return paths, DNS, routing, rule counters, and packet paths. Never port-scan; probe only pre-selected canary ports.

### 28.2. Simulating Policy Drift

In an authorized lab, simulate a rule accidentally granting overly broad privileges. **Never create real bypasses in production.** Use sample policies or an approved edit inside an isolated namespace to analyze how a negative test flips from DENY to ALLOW.

**Requirement:** identify which tests fail, which logs/counters change, the rollback plan, and regression checks. Propose a guardrail preventing policy from drifting wider than baseline.

### 28.3. VPN/ZTNA Scenario

Use a list of test identities with varying group memberships. Define expected decisions per user and device; distinguish login failures, post-auth access denials, routing/DNS issues, and app policy denials.

**Requirement:** at least three ALLOW/DENY tests and a method to join authorization logs with application logs without exposing account secrets.

### 28.4. Cloud Scenario

Using a hypothetical diagram of two VPCs sharing a firewall, select three subnets: APP, DATA, and GUEST. One new subnet has a route table diverging from baseline.

**Requirement:** show how to use effective routes, security groups, flow logs, failover checks, and canary tests to distinguish a missing route, firewall policy mismatch, or inspection bypass.

## 29. Practice Report Template

~~~markdown
# LAB-ACCESS-013 Report

## Scope
- Environment:
- Test run ID:
- Tester / approver:
- UTC time:
- Zone / IP / protocol diagram:
- Stop conditions and rollback:

## Policy
| Test ID | Source | Destination | Expected | Policy ID |
| --- | --- | --- | --- | --- |

## Results
| Test ID | Client | Enforcement | Server/canary | Result |
| --- | --- | --- | --- | --- |

## Evidence
- IP/route/namespace or cloud resources:
- Firewall rules/counters/events:
- Request IDs / server health:
- SOC logs:
- Screenshots or access-controlled evidence paths:

## Assessment
- Allow success rate:
- Deny enforcement rate:
- Test coverage:
- Invalid / inconclusive:
- Untested paths:

## Findings
- Error / root cause / impact:
- Owner and action:
- Expected retest:
- Residual risk:

## Acceptance
- Positive tests:
- Negative tests:
- Alternate paths:
- Telemetry:
- Tester / approver sign-off:
~~~

This template pairs well with YAML/CSV ground truth; trace evidence by `test_id` or `execution_id` rather than loosely matching nearby timestamps.

## 30. Cleaning Up the Lab and Confirming Normal Host State

After completion, stop **both** HTTP servers in running terminals with `Ctrl+C`. Confirm no processes remain attached to lab namespaces. Then delete only the **four namespaces created for this lesson**, once certain they belong to this lab session:

~~~bash
sudo ip netns del lab-client
sudo ip netns del lab-guest
sudo ip netns del lab-server
sudo ip netns del lab-router

# Re-check list
ip netns list
~~~

Veths disappear with namespaces once no references remain. If a process still holds a namespace open, stop the exact lab process before deleting; never run blanket kills or delete all host namespaces. Never run `nft flush ruleset` in the host namespace as it can wipe network policies outside the lab.

Lab closing checklist:

- [ ] Test HTTP servers stopped.
- [ ] No newly created lab namespaces/interfaces remain.
- [ ] Real host firewall, routes, and DNS untouched.
- [ ] Synthetic evidence saved, redacted, with retention set.
- [ ] Untested limitations explicitly documented.
- [ ] Report includes allow/deny results, counters, root causes, and retest steps.

## 31. Review Questions and Answers

**Question 1.** GUEST cannot reach WEB and curl reports timeout. Can you immediately grade PASS_DENY?

**Answer:** Not yet. Confirm WEB is healthy, GUEST has valid routes, the firewall deny rule matched the flow, and no environment fault invalidated the test.

**Question 2.** Why does T01 need both the HTTP response and firewall counter?

**Answer:** The HTTP response proves the user reached the service; the counter shows traffic hit the allow rule under test. Both are needed when verifying functional connectivity and enforcement effectiveness together.

**Question 3.** When the firewall has an allow rule yet the client times out, is the bug definitely in the firewall?

**Answer:** No. The rule might not match, routing may be wrong, target has no listener, return path is broken, conntrack/another ACL dropped it, or the service is unhealthy. Cross-check flows, logs, and all layers.

**Question 4.** Does one successful IPv4 DENY test prove an entire dual-stack policy?

**Answer:** No. If the environment supports IPv6, verify IPv6 routes, sources/destinations, firewall policies, and corresponding bypass risks.

**Question 5.** If the IPS raises an alert, can you conclude the flow was blocked?

**Answer:** No. Check whether IPS runs in detect or prevent mode, inspect actual action, and verify destination logs. An alert does not mean the connection stopped.

**Question 6.** How do you prove an unauthorized flow was blocked by the firewall rather than an unlistening service?

**Answer:** Verify the listener responds from an authorized vantage point, run a positive control to that exact IP/port, inspect deny rule counters/events, and confirm the server logged zero forbidden requests.

**Question 7.** After editing a rule so GUEST is blocked, do you need to re-run the permitted CLIENT test?

**Answer:** Yes. An overly broad rule could break legitimate traffic too. Re-verify both PASS_ALLOW and PASS_DENY alongside related dependencies.

**Question 8.** A connection traverses a different cloud NAT yet still works. Is that automatically a security bug?

**Answer:** Not necessarily. Compare the live path against approved architecture, equivalent controls, telemetry, and risk. Declare a bypass only when a mandatory-controlled flow skips required enforcement.

**Question 9.** Why record both `INVALID_TEST` and `INCONCLUSIVE`?

**Answer:** `INVALID_TEST` flags unmet preconditions (e.g., canary down); `INCONCLUSIVE` marks an executed test lacking evidence to classify. Folding either into PASS or FAIL distorts metrics.

**Question 10.** What evidence shows network security meets objectives?

**Answer:** Approved policy matrix, verified live paths and enforcement points, working permitted flows, blocked unauthorized flows, traceable telemetry, and no policy-violating alternate paths in scope.

## 32. Project Completion Criteria

A lab is considered technically complete when:

- [ ] Topology and boundaries across CLIENT, GUEST, SERVER, and ROUTER accurately described.
- [ ] IP/route table included with explanation of default gateway roles.
- [ ] Explicit stateful allow and default deny rules exist in the router namespace.
- [ ] Canary verified healthy before negative tests.
- [ ] T01 includes HTTP response and allow/established rule evidence.
- [ ] T02 includes deny rule match and proof server received no request.
- [ ] At least one denial test conducted against an actively listening service.
- [ ] Clear separation of PASS, FAIL, INVALID, and INCONCLUSIVE.
- [ ] Explains DNS, NAT, IPv6, VPN/ZTNA, IDS/IPS, and cloud/Kubernetes when expanding scope.
- [ ] Includes results table, execution-ID-linked evidence, coverage metrics, and finding remediation plans.
- [ ] At least one post-change retest plan included.
- [ ] Cleanup verified touching only lab resources.

**Core message:** secure network testing does not merely ask “can it connect?”—it verifies **exact subject, exact service, exact path, exact policy verdict, and evidence**. Only by testing both **permitted paths** and **blocked paths** can you validate segmentation and firewalls while catching routing, identity, monitoring, or bypass issues that distort conclusions.
