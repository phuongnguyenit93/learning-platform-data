# Deploying a Firewall Following the Default Deny Principle

## 1. Context and Objectives of the Lab Project

An enterprise has user machines, internal applications, databases, guest Wi-Fi, and management systems. If a firewall defaults to **allowing every connection** and only blocking individual dangerous ports, newly opened services or uninventoried paths can easily become unintended access vectors.

The **default deny** principle reverses the decision model: **only flows identified as necessary and explicitly permitted are allowed to pass**. All traffic not matching an allow rule is denied by policy. This establishes the foundation for network segmentation, *least privilege*, east–west traffic control, and limiting the scope of *lateral movement*.

In the **SECURITY_NETWORK_SECURITY** module, this exercise belongs to the **Network Security Lab Project** chapter and connects with defense layers across firewalls, VPN, IDS/IPS, DNS, authentication, wireless networks, and cloud. The output is not just working configuration commands, but also a **verifiable and recoverable deployment record**.

### What Learners Will Accomplish

1. Clearly describe which flows must be permitted and which must be blocked.
2. Build an isolated network model using Linux network namespaces and deploy an **nftables** firewall.
3. Configure a default `drop` policy on the `input`, `forward`, and `output` chains of the lab firewall.
4. Permit only **one** approved application flow; use conntrack for return traffic of established sessions.
5. Test from an authorized source, a guest source, and out-of-scope ports; use counters to cross-check results.
6. Analyze limitations of relying purely on IP/port, and recognize impacts on DNS, VPN, HA, IPv6, cloud, and management services.
7. Write a report covering policy, tests, evidence, changes, and rollback/cleanup plans.

**Safety scope:** this is a defensive lab. Run commands only on an **isolated Linux VM you are authorized to administer**, never directly on production routers, firewalls, or servers. The addresses `192.0.2.0/24`, `198.51.100.0/24`, and `203.0.113.0/24` belong to documentation ranges used inside an isolated virtual network. Do not scan or attempt connections to systems outside authorized scope.

## 2. Understanding Default Deny Properly

Default deny does not mean “nobody can use the network”. It is the **default condition** when a flow lacks a specific basis for permission.

For example:

- Allow an application server to connect to a database over the exact required protocol/port.
- Block a guest-network device from connecting to the database, even when the guest network can reach the Internet.
- Block administrative SSH/RDP access from the user VLAN; administration passes through an approved jump host.
- Restrict DNS to trusted resolvers instead of letting every host query arbitrary resolvers.
- Permit responses to legitimate connections via connection state tracking instead of opening the entire reverse direction.

### Distinguishing Four Action Types

| Action | Meaning | Caveats |
|---|---|---|
| **Accept/allow** | Lets matching traffic continue processing through the current hook | Does not prove the target service is running or the user is authenticated |
| **Drop** | Discards the packet, usually returning no error reply | Client may time out; does not prove the intended firewall blocked it without logs |
| **Reject** | Refuses and may return a reply such as ICMP or TCP reset depending on config | Aids diagnostics but can leak state; not suitable for every scenario |
| **Log/counter** | Records an event or increments a packet counter | Does not itself block packets without a verdict/policy; log volume must be controlled |

### Stateful vs. Stateless

A **stateful firewall** maintains connection state. If an authorized source opens a TCP session to a permitted destination, return packets can be accepted via `ct state established,related`. This avoids opening all temporary *ephemeral ports* back from the server to the client.

A **stateless ACL** evaluates each packet by declared header fields without inferring session state; when using stateless ACLs, both outbound and return directions and their protocols must be explicitly designed.

Do not interpret `established,related` as “trust all internal packets”: only connections properly tracked by the state engine match. Rules **permitting new sessions** must still tightly constrain source, destination, protocol, and port.

## 3. Topology Design and Flow Matrix

This lab uses one Linux VM with four **network namespaces**. Namespaces share the kernel while keeping separate network interfaces, routing tables, and firewall rulesets; veth pairs form virtual links. This model lets you practice **without altering the host operating system's firewall**.

~~~mermaid
flowchart LR
  C["ns-client\n192.0.2.10"] -->|"veth"| FW["ns-fw\n192.0.2.1 / 198.51.100.1 / 203.0.113.1\nnftables default deny"]
  G["ns-guest\n203.0.113.10"] -->|"veth"| FW
  FW -->|"veth"| A["ns-app\n198.51.100.20\nHTTP lab TCP/8080"]
  C -->|"TCP/8080 allowed"| A
  G -.->|"TCP/8080 blocked"| A
~~~

Direct arrows in the diagram only illustrate **logical relationships to test**; all forwarded packets actually pass through `ns-fw`.

| Component | Lab IP | Role |
|---|---|---|
| `ns-client` | `192.0.2.10/24` | Client permitted to use the service |
| `ns-fw` (client side) | `192.0.2.1/24` | Client gateway |
| `ns-fw` (app side) | `198.51.100.1/24` | Application server gateway |
| `ns-app` | `198.51.100.20/24` | Test web server |
| `ns-fw` (guest side) | `203.0.113.1/24` | Guest network gateway |
| `ns-guest` | `203.0.113.10/24` | Machine prohibited from accessing the application |

In this lab, HTTP/8080 serves only dummy static content inside an isolated namespace network. **Real environments must use HTTPS/TLS, authentication, and proper authorization; opening ports does not replace those mechanisms.**

### Target Policy Matrix

| ID | Source | Destination | Protocol/Port | Expected | Reason |
|---|---|---|---|---|---|
| P1 | `ns-client` | `ns-app` | TCP/8080 | **ALLOW** | Approved test service |
| P2 | `ns-app` | `ns-client` | Return traffic for P1 | **ALLOW when established/related** | Maintain valid session |
| N1 | `ns-guest` | `ns-app` | TCP/8080 | **DENY** | Guest network has no need |
| N2 | `ns-client` | `ns-app` | TCP/8081 | **DENY** | Not in permitted port list |
| N3 | `ns-app` | `ns-client` | New TCP session to 8080 | **DENY** | No permission to initiate in reverse |
| N4 | `ns-client` | `ns-fw` | TCP/22 | **DENY** | No firewall admin SSH in lab |
| N5 | `ns-guest` | `ns-client` | Any new flow | **DENY** | Limit lateral movement |

A production design will include additional flows such as DNS, NTP, syslog, health checks, VPN, backup, application dependencies, and protected management channels. In the lab, **do not open extra paths for convenience**; log them as change requests and add them only when necessity is proven.

## 4. Environment Preparation

### 4.1. Requirements

- A **Linux VM for lab use**, with `root`/sudo privileges and kernel support for network namespaces, veth, nftables, and conntrack.
- Tools `ip` (typically from `iproute2`), `nft`, `python3`, `curl`; package manager per distribution.
- Two terminal windows inside the VM: one to run the lab web server, one to test and manage configuration.
- Do not directly use a VM serving as the organization's router or firewall.

Pre-checks:

~~~bash
command -v ip
command -v nft
command -v python3
command -v curl
uname -r
ip netns list
~~~

If tools are missing, install them from trusted distribution repositories per lab procedure. Never blindly download and run firewall configuration scripts from unknown sources. The commands below use **Linux/bash** syntax and do not run verbatim in Windows PowerShell.

### 4.2. Safeguards Before Practicing

1. Take a VM snapshot or ensure independent VM recovery.
2. Confirm the names `ns-fw`, `ns-client`, `ns-app`, `ns-guest` **are not already in use**. If they exist, stop and choose fresh names for the entire exercise; never delete namespaces belonging to others.
3. Run the lab in a dedicated VM so you do not collide with addresses or routes the host uses.
4. Record start time, OS/kernel/nftables versions, and operator.
5. Confirm test sources reside only in the created namespaces; never run Nmap against real networks.
6. Keep VM console access open; this exercise does not alter the host firewall, yet typos or wrong namespace names can still cause impact.

In the configuration snippets, use a root shell inside the **lab VM** (for example via `sudo -i`) to avoid repeating `sudo`. Exit the root shell when finished. Never run on production.

## 5. Creating an Isolated Network Model with Network Namespaces

### Step 1 — Create Four Namespaces

~~~bash
# Run in the lab Linux VM with root privileges.
# Check names first: do not run if these namespaces already exist.
ip netns list

for ns in ns-fw ns-client ns-app ns-guest; do
  ip netns add "$ns"
  ip -n "$ns" link set lo up
done
~~~

Here, the namespaces have separate routing tables and network stacks. They have no route to the Internet and no bridge connecting them to the host network.

### Step 2 — Create Three Veth Pairs

~~~bash
# client <-> firewall pair
ip link add client0 type veth peer name fwc
ip link set client0 netns ns-client
ip link set fwc netns ns-fw

# application <-> firewall pair
ip link add app0 type veth peer name fwa
ip link set app0 netns ns-app
ip link set fwa netns ns-fw

# guest <-> firewall pair
ip link add guest0 type veth peer name fwg
ip link set guest0 netns ns-guest
ip link set fwg netns ns-fw
~~~

**Checkpoint:** each firewall veth peer resides in `ns-fw`. Do not create a shared bridge between client and guest, because some packets could bypass the firewall. Each veth pair connects only the two designated endpoints.

### Step 3 — Assign Addresses and Bring Up Interfaces

~~~bash
ip -n ns-client addr add 192.0.2.10/24 dev client0
ip -n ns-fw addr add 192.0.2.1/24 dev fwc

ip -n ns-app addr add 198.51.100.20/24 dev app0
ip -n ns-fw addr add 198.51.100.1/24 dev fwa

ip -n ns-guest addr add 203.0.113.10/24 dev guest0
ip -n ns-fw addr add 203.0.113.1/24 dev fwg

ip -n ns-client link set client0 up
ip -n ns-app link set app0 up
ip -n ns-guest link set guest0 up
ip -n ns-fw link set fwc up
ip -n ns-fw link set fwa up
ip -n ns-fw link set fwg up
~~~

Use the following commands to confirm only the expected addresses exist:

~~~bash
ip -n ns-fw -br addr
ip -n ns-client -br addr
ip -n ns-app -br addr
ip -n ns-guest -br addr
~~~

### Step 4 — Configure Routes and Forwarding

~~~bash
ip -n ns-client route add default via 192.0.2.1
ip -n ns-app route add default via 198.51.100.1
ip -n ns-guest route add default via 203.0.113.1

# Enable IP forwarding ONLY inside the firewall network namespace.
ip netns exec ns-fw sysctl -w net.ipv4.ip_forward=1

# Verify expected paths from clients.
ip -n ns-client route get 198.51.100.20
ip -n ns-guest route get 198.51.100.20
~~~

**Why not modify `net.ipv4.ip_forward` on the host?** The lab intends forwarding only inside `ns-fw`; changing the host sysctl could turn the VM into an unintended router. `ip netns exec` applies the change solely within the selected network namespace.

### Step 5 — Run the Test Service

In **Terminal A**, create a directory containing only lab content and start the server inside `ns-app`. Never serve a personal directory or one containing sensitive information.

~~~bash
# On the lab Linux VM:
sudo mkdir -p /tmp/network-fw-lab-004-web
printf 'FW-LAB-004 OK\n' | sudo tee /tmp/network-fw-lab-004-web/index.html

# Keep this terminal running the web server; Ctrl+C when finished.
sudo ip netns exec ns-app python3 -m http.server 8080 \
  --bind 198.51.100.20 \
  --directory /tmp/network-fw-lab-004-web
~~~

In **Terminal B**, before creating firewall rules, verify the topology and baseline. Use `sudo -i` for a root shell as in the setup steps above.

~~~bash
# Before rules are applied, IP forwarding is enabled in ns-fw.
ip netns exec ns-client curl -sS --max-time 3 \
  http://198.51.100.20:8080/

ip netns exec ns-guest curl -sS --max-time 3 \
  http://198.51.100.20:8080/
~~~

Both are expected to return `FW-LAB-004 OK` if connectivity works and no other filtering exists. **The baseline demonstrates the vulnerability:** both client and guest networks can reach the same application when no policy is present. If the baseline fails, fix topology, routes, or the server first; do not apply rules and blame every timeout on the firewall.

## 6. Deploying nftables with Default Deny

### 6.1. Policy Structure

nftables classifies packets by tables, chains, and rules. In this lab:

- `table inet lab_filter`: uses the `inet` family, capable of defining IPv4/IPv6 rules; the lab itself assigns only IPv4.
- `chain input`: packets destined for the firewall `ns-fw` itself; default `drop`.
- `chain forward`: packets traversing the firewall between namespaces; default `drop`.
- `chain output`: new packets initiated by the firewall itself; default `drop`.
- `ct state established,related`: permits traffic belonging to already tracked connections.
- **One allow rule**: client `192.0.2.10` to app `198.51.100.20` TCP/8080, matching exact interfaces and new session state.

**Do not put `accept all` at the top of a chain.** Only add exceptions with clear justification; rules in `forward` must bind to explicit direction, source/destination networks, and service.

### 6.2. Create the Minimal Ruleset

In **Terminal B** (root on the lab VM), load the ruleset **into the `ns-fw` namespace**; do not run `nft flush ruleset` on the host.

~~~bash
ip netns exec ns-fw nft -f - <<'EOF'
table inet lab_filter {
  chain input {
    type filter hook input priority 0;
    policy drop;

    iifname "lo" accept
    ct state invalid drop
    ct state established,related counter accept

    # No rule permitting new sessions to the firewall itself.
  }

  chain forward {
    type filter hook forward priority 0;
    policy drop;

    ct state invalid drop
    ct state established,related counter accept

    # Only the approved client may call the test web server.
    iifname "fwc" oifname "fwa" ip saddr 192.0.2.10 ip daddr 198.51.100.20 tcp dport 8080 ct state new counter accept

    # Count packets not matching allow, then apply default drop.
    counter
  }

  chain output {
    type filter hook output priority 0;
    policy drop;

    oifname "lo" accept
    ct state invalid drop
    ct state established,related counter accept

    # Firewall initiates no new sessions in this lab.
  }
}
EOF
~~~

**Syntax note:** each nftables rule is written on a single line in the configuration passed to `nft -f`. Unlike Bash command lines, do not use Bash line continuations to split a rule inside an nftables file. If loading the ruleset reports an error, inspect the error message and tool version before fixing; never change it to “allow any” to silence errors.

### 6.3. Why Use Conntrack?

When the client opens TCP to the app, the first SYN packet traveling `client → app` matches the `ct state new` rule. The remainder of the session, including SYN-ACK and response data from the app, is recognized by conntrack as **established/related**, eliminating the need for a broad `app → client any port` rule.

A new packet initiated from the app toward the client (not part of an approved session) **will not** match the allow rule; the `forward drop` policy denies it.

Important caveat: connection tracking controls state at the network layer and **does not authenticate users or application privileges**. A request to port 8080 passed by the firewall still requires authorization checks by the application in a real environment.

### 6.4. Inspect the Effective Ruleset

~~~bash
# Read rules ONLY inside the lab firewall namespace.
ip netns exec ns-fw nft -a list table inet lab_filter

# Check firewall veth pairs and routes.
ip -n ns-fw -br addr
ip -n ns-fw route show
~~~

You should see three chains with `policy drop`, `established,related` rules, one allowed `tcp dport 8080` rule, and the trailing counter on `forward`. If the output differs from the objective, stop, inspect the loaded config, and adjust within lab scope.

### 6.5. Limitations of the Test Configuration

Do not deploy this entire ruleset verbatim on a real firewall: the sample `input`/`output` chains would block management services, DNS/NTP, logging, and essential operational connections. In particular, `input policy drop` is not a substitute for administrative authentication; production requires establishing protected, verified management paths before applying default drop.

## 7. Verification with Permitted and Forbidden Tests

Each test must record `test ID`, source/destination, timestamp, client result, logs/counters, and conclusion. **Do not rely solely on timeouts:** a timeout can also happen because the app is stopped or routes are broken.

### 7.1. P1 — Permitted Client Accesses Web Service

~~~bash
ip netns exec ns-client curl -sS --connect-timeout 2 --max-time 5 \
  http://198.51.100.20:8080/
~~~

**Expected:** prints `FW-LAB-004 OK`. Check Terminal A for the HTTP request and confirm the TCP/8080 rule counter in nftables increases. This proves the path is permitted within the **test scope**; it does not prove other controls such as authentication or TLS.

### 7.2. N1 — Guest Network Is Blocked

~~~bash
ip netns exec ns-guest curl -sS --connect-timeout 2 --max-time 3 \
  http://198.51.100.20:8080/
~~~

**Expected:** connection times out or fails per `drop` behavior. The trailing counter in `forward` should increment. Cross-check the server in Terminal A: no completed HTTP request from guest. If guest succeeds, mark **FAIL** and check for an unexpected route, bridge, ruleset, or allow rule.

### 7.3. N2 — Valid Client, Wrong Port

~~~bash
ip netns exec ns-client curl -sS --connect-timeout 2 --max-time 3 \
  http://198.51.100.20:8081/
~~~

**Expected:** connection fails; `8081` is not granted in the allow rule. This case matters because a device allowed to reach one service **must not** by default gain access to every port on the destination.

### 7.4. N3 — Server Initiates New Session Back to Client

For example, a TCP probe from app to client on the same port 8080:

~~~bash
ip netns exec ns-app curl -sS --connect-timeout 2 --max-time 3 \
  http://192.0.2.10:8080/
~~~

Connections are not permitted in the `app → client` direction. However, because `ns-client` runs no web server, this single probe **cannot distinguish a firewall drop from having no listener**. Use counters and (if needed in the advanced section) a harmless listener inside `ns-client` to verify the firewall layer.

### 7.5. N4 — Direct Access to Firewall Is Blocked

~~~bash
ip netns exec ns-client curl -sS --connect-timeout 2 --max-time 3 \
  http://192.0.2.1:22/
~~~

This only probes TCP/22 on `ns-fw`. Because no SSH server runs on the lab firewall, a timeout or connection failure **does not independently prove** the `input drop` policy works. Cross-check the `input policy drop` ruleset, test against a known listening service if extending the lab, and identify the enforcement point.

### 7.6. Read Counters After Testing

~~~bash
ip netns exec ns-fw nft -a list chain inet lab_filter forward
ip netns exec ns-fw nft -a list chain inet lab_filter input
~~~

Record counters before and after each test to determine which rule matched packets. A counted packet does not mean the application served a request, and an incremented `drop` counter does not automatically identify a user. Combine with client and server results.

### Expected Reporting Table

| ID | Expected Outcome | Minimum Evidence | Assessment |
|---|---|---|---|
| P1 | HTTP/8080 from client succeeds | App response + allow counter | PASS if both match |
| N1 | Guest cannot reach app | Guest test + drop counter + no server request | PASS if no bypass path exists |
| N2 | Client cannot reach TCP/8081 | Port 8081 test + drop counter | PASS if no out-of-scope allow exists |
| N3 | Server cannot initiate connections to client | TCP test with suitable listener + log/counter | May be INCONCLUSIVE without a listener |
| N4 | No access to firewall management service | Input ruleset + listener-backed test if extended | May be INCONCLUSIVE without a listener |
| N5 | Guest cannot move laterally to client | Test connection + drop counter | PASS within test scope |

**Tests N3/N4 are flagged with their limitations** so overreaching conclusions are not drawn from timeouts.

## 8. Explaining DROP, REJECT, LOG, and Recording Mechanisms

### 8.1. Drop or Reject?

- `drop` suits policies that provide no feedback to forbidden flows; clients typically wait until timeout.
- `reject` is useful in some internal networks needing fast feedback for troubleshooting. However, you must pick protocol-appropriate rejection messages and avoid leaking unnecessary information.
- With default deny, you can use `policy drop` alongside specific `reject` rules for certain zones **after evaluation**; there is no universal “always drop” or “always reject” rule for every environment.

### 8.2. Rate-Limited Logging

Logging every blocked packet on a busy network can overload CPU, I/O, and SIEM. In the lab, you can enable **rate-limited logging** for observation; enable only on the test VM:

~~~bash
# Append to the end of the forward chain, before the default drop verdict.
ip netns exec ns-fw nft add rule inet lab_filter forward \
  limit rate 2/minute log prefix "FWLAB-DENY " level info
~~~

Kernel logs may appear in the **host VM's** logs depending on syslog/journald configuration, even though packets are processed inside the namespace. This rule **does not change** the chain's `drop` verdict. `limit` only caps log frequency, not the throughput of allowed flows.

Check on the test VM:

~~~bash
journalctl -k -n 50 --no-pager
ip netns exec ns-fw nft -a list chain inet lab_filter forward
~~~

**Note:** kernel logs often contain VM system information, so capture and share only the necessary lines; never publish real network IPs, identifiers, or sensitive data.

### 8.3. How to Evaluate Alerts

A blocked connection may stem from misconfiguration, misbehaving software, a new device, or malicious activity. Do not automatically classify every drop as an intrusion. Higher-priority indicators include unusual source/destination counts, management ports, cross-segment paths, timing, identity, and correlated endpoint events.

## 9. Lab Teardown and Safe Rollback

A major advantage of a network namespace lab is **not needing to touch the host firewall**. After saving evidence and stopping the server in Terminal A with **Ctrl+C**, in Terminal B delete only the namespaces created for this lesson:

~~~bash
# Inspect the list and ensure these are only the lab-created namespaces.
ip netns list

# Run ONLY after confirming these belong to this lesson.
for ns in ns-client ns-app ns-guest ns-fw; do
  ip netns del "$ns"
done

# Re-check: lab names must be gone.
ip netns list
~~~

When deleting a namespace, internal veth interfaces are cleaned up by the kernel with the namespace if no processes still hold references to it. If a process remains, `ip netns del` may not immediately release all resources; stop lab processes first and verify. **Never run `nft flush ruleset` on the host** to “clean up”; it can wipe host firewalls outside the scope of this lesson.

The directory holding the dummy lab web page sits outside the namespaces and can be removed manually once confirmed to contain only lesson artifacts:

~~~bash
# Delete ONLY the test file and directory when no longer needed.
sudo rm -f /tmp/network-fw-lab-004-web/index.html
sudo rmdir /tmp/network-fw-lab-004-web
~~~

Do not run `rm -rf` on other directories. If namespace or directory names already existed before starting, **do not apply sample cleanup commands to those resources**.

### In Production, Rollback Must Differ

On a real firewall, rollback must restore **the exact rule/commit that changed** without overwriting valid changes made by other teams. Before switching a policy to default deny, always ensure:

- Verified configuration backup and revision.
- Console/OOB access or a management VLAN independent of the paths being locked down.
- Dependency list, change window, approvals, and accountable owners.
- Stop/recovery plan if connectivity drops, DNS/VPN breaks, NAT changes, or critical services fail.
- Positive/negative tests from multiple zones, including failover and IPv6 where present.

## 10. Transitioning from Lab to Real Network Design

In a real environment, default deny must be driven by a **business flow matrix**, not by copying this lesson's ruleset.

### 10.1. Inventory Flows and Owners

You need to know:

- Which destinations each asset/application is allowed to open new sessions toward.
- Protocol, port, direction, source identity, certificates, and required permissions.
- Operational flows: DNS, DHCP, NTP, IdP/RADIUS, admin SSH/HTTPS, syslog/SIEM, backup, monitoring, PKI, update repositories.
- Infrequent flows: failover, disaster recovery, scheduled jobs, certificate rotation, backup/restore, scaling.
- Internet paths, internal VLANs, cloud VPCs/VNets, private endpoints, VPN, Wi-Fi, and other tenants.

Seeing no traffic for 15 minutes **does not prove** a service is unneeded; baseline collection must span full operating cycles, combined with system owners and DR plans.

### 10.2. Distinguish Three Traffic Types

1. **Input:** destined for the firewall/router/VM itself; especially sensitive on the management plane. Permit management from an authenticated bastion/management VLAN, never open SSH to all sources.
2. **Forward:** passing through the control device. Design by source–destination–service tuple, segmentation, and identity where supported.
3. **Output:** initiated by the firewall/host itself. Production may need NTP, DNS, syslog, monitoring, and updates; `output drop` without designing required rules can break operations.

**The lab ruleset blocks all new sessions from the firewall itself** because the firewall namespace needs no external services. This is not a default production config suitable for every router/firewall.

### 10.3. IPv4 and IPv6

The lab uses IPv4 addresses; using `table inet` does not mean IPv6 policy is complete. On real networks, address:

- IPv6 addressing, routing, prefix delegation, RA/ND, DNS AAAA, and direct connectivity.
- Matching rules for IPv6 flows so you do not accidentally leave a broader allow than IPv4.
- Necessary ICMPv6 for network operation; **blocking all ICMPv6 can break Neighbor Discovery and Path MTU Discovery**.
- Devices may support IPv6 even if operators only test IPv4.

Do not mechanically copy `ip saddr`/IPv4 rules to IPv6 by swapping address strings; verify IPv6 semantics and control traffic.

### 10.4. DNS, VPN, and Wi-Fi

- **DNS:** clients may query only permitted resolvers; account for TCP/UDP 53, DoT/DoH, return traffic, logging, and DNS filtering. Without DNS, direct-IP tests might succeed while applications still fail.
- **VPN:** passing MFA does not mean an account may access the entire LAN. New flows must be restricted by group/user/device, subnet, application, and session.
- **Wi-Fi/NAC:** guest and IoT require separate zones; when RADIUS/802.1X fails, never fail open into the full corporate VLAN. Guest traffic to management or DB must test negative.
- **IDS/IPS:** default deny removes unneeded paths, yet allowed traffic still needs monitoring and inspection at the proper layer. During failover, the backup path must not bypass mandatory policies.

### 10.5. Cloud and Kubernetes

| Platform | Enforcement Point | Common Pitfall |
|---|---|---|
| Cloud security group | Ingress/egress with platform-specific stateful semantics | A new narrow allow does not replace an old broad allow; inspect **effective policy** |
| Subnet NACL / NSG | Network-zone control, stateless or stateful depending on service | Rule order, return direction, and precedence differ by product |
| Network virtual appliance | Firewall on internal/cloud paths | Failover routing can bypass the appliance if misconfigured |
| Kubernetes NetworkPolicy | Pod ingress/egress rules by selector | Requires CNI support; multiple allow policies combine additively |
| Service mesh/mTLS | Workload/application authentication and authorization | Does not replace routing/security groups at every layer |
| Host firewall | Flows to/from the VM itself | VMs may have multiple NICs, IPv6, containers, and published ports |

In Kubernetes, deploying default-deny ingress/egress for pods requires **adding flows for DNS and real dependencies**. Never apply blanket egress-blocking policies in production without testing resolution, APIs, telemetry, and supporting services.

## 11. Progressive Lab Extensions

### Extension A — Replace Narrow Allow with Broad Range

Try replacing `ip saddr 192.0.2.10` with a larger subnet to observe the risk: guest remains blocked by interface, yet another host appearing in the client subnet gains excessive privileges. Then revert the rule to `/32`.

**Objective:** understand the difference between a single host and an entire CIDR, plus the role of interfaces/zones. There is no need to run against networks outside the lab.

### Extension B — Add Purposeful DNS

Design an isolated lab resolver namespace, grant one necessary UDP/TCP 53 flow, and verify DNS to out-of-scope resolvers is blocked. Contrast applications working by IP versus by domain name.

**Objective:** default deny cannot look only at the primary service port; it must account for dependencies and how services resolve destinations.

### Extension C — Manage the Firewall via a Separate Zone

Create a management namespace with a new veth pair and a separately configured test SSH daemon, allowing only an explicitly identified management source. Verify client and guest cannot log in; the admin account has proper logging and scoped privileges.

**Objective:** separate the management plane from the data plane. Do not accidentally expose the host's SSH or use default passwords.

### Extension D — Light Port-Scan Detection and Drop Observation

Within approved lab scope, initiate a few test TCP connections to disallowed ports; inspect rate-limited counters/logs and distinguish blocked connections from a server with no listener.

**Objective:** move from configuring policy to verification and monitoring. Never scan systems outside the lab.

### Extension E — Verify Failover and Policy Parity

Stand up a backup firewall namespace with identical policies in the planned simulation environment. Fail routes over from firewall A to firewall B, verify P1 still works and N1/N2 stay blocked. Account for session loss, failback capability, and telemetry.

**Objective:** a redundant path must never become a firewall bypass.

## 12. Common Mistakes When Using Default Deny

| Mistake | Consequence | Fix |
|---|---|---|
| Enabling `drop` directly on a production host over SSH without exceptions/OOB | Loss of management access or service outage | Have console/OOB, backups, management rule first, commit-confirmed if supported |
| Using `allow any` to “fix” an outage | Breaks least privilege and opens lateral paths | Identify exact source/destination/port/identity and grant time-bound access |
| Testing only successful connections | Fails to spot guest/user reaching sensitive zones | Run **negative tests** alongside positive tests |
| Assuming timeouts mean firewall blocks | Could be routing, DNS, or stopped host/port | Cross-check listener, route, rule counters, and logs at enforcement point |
| Ignoring established/related | Valid return traffic drops or return path opened too broadly | Use stateful rules carefully and understand protocols |
| Blocking all ICMP/ICMPv6 | Hard diagnostics and IPv6 ND/PMTUD may break | Allow necessary control messages per platform |
| Protecting only north–south | Intra-zone or same-subnet traffic bypasses perimeter firewall | Deploy segmentation/host controls and sensors along internal paths |
| Ignoring NAT, IPv6, containers, cloud peering | Rules look right yet fail to match actual flows | Inspect addresses at enforcement point and alternate paths |
| No logging/expiry | Unknown rule usage and stale exceptions lingering | Assign owners, audits, counters, rate-limited logs, periodic reviews |
| Rolling back via `flush ruleset` on host | Wipes host protection or other application rules | Roll back only the exact modified table/chain/rule per change record |
| Relying purely on IP | Compromised host in allowed range still uses valid connections | Add authentication, TLS/mTLS, app authz, device posture, and EDR |
| Copying lab commands to production | Breaks DNS/NTP/VPN, SSH, and monitoring | Build dependency matrix, stage, get approval, and roll out incrementally |

## 13. Project Results Report Template

Learners submit a concise, evidenced report such as:

~~~yaml
lab_id: "FW-DEFAULT-DENY-004"
environment: "isolated-linux-vm"
objective: "Only approved client can access app TCP/8080"
topology:
  client: "ns-client / 192.0.2.10"
  app: "ns-app / 198.51.100.20"
  guest: "ns-guest / 203.0.113.10"
  firewall: "ns-fw"
policy:
  default_input: "drop"
  default_forward: "drop"
  default_output: "drop"
  allow_new:
    source: "192.0.2.10"
    destination: "198.51.100.20"
    protocol: "tcp"
    destination_port: 8080
  allow_established_related: true
evidence:
  - "nft list table inet lab_filter -a"
  - "P1 client curl output and server request"
  - "N1 guest curl and forward drop counter"
  - "N2 wrong-port test and forward drop counter"
test_results:
  P1: "pending"
  N1: "pending"
  N2: "pending"
  N3: "not-run or inconclusive until extra listener"
  N4: "not-run or inconclusive until service-backed test"
cleanup: "pending"
remaining_risks:
  - "Firewall is IP-based, not user-authenticated"
  - "Application example uses HTTP only inside isolated lab"
  - "IPv6 and production service dependencies are outside base lab"
~~~

`pending` values must be updated from **results observed directly by the learner**; never mark `PASS` before running or without evidence. The report should include timestamps, necessary captures/logs, tool versions, properly access-controlled evidence paths, and any issues encountered during recovery.

### Evaluation Criteria

| Category | Suggested Weight | Passing Condition |
|---|---:|---|
| Topology and baseline | 20% | Namespaces/routes accurate; guest initially observed reaching app |
| Default deny rules | 25% | Three chains have `policy drop`; allow matches exact P1 flow |
| Tests and evidence correlation | 25% | P1 succeeds; N1/N2 blocked with matching rule counters/logs |
| Security analysis | 15% | Explains IP/port limits, stateful tracking, identity/TLS/IPv6 |
| Cleanup and rollback | 15% | Removes only lab namespaces without touching host firewall |

Weights are for learning guidance only; instructors may adjust. A test suite lacking valid negative tests **has not proven** default deny functions as designed.

## 14. Practice Checklist

- [ ] Exercise runs on an isolated Linux VM with admin rights and recovery method.
- [ ] Verified namespace names were unused before creating them.
- [ ] Built three veth pairs and routed through `ns-fw`, with no shortcut bridge.
- [ ] Observed baseline before installing nftables policy.
- [ ] Loaded ruleset only inside `ns-fw` and verified `input/forward/output policy drop`.
- [ ] Allow rule matches only approved source, destination, direction, and TCP/8080.
- [ ] `ct state established,related` permits responses of legitimate sessions.
- [ ] P1 succeeds, N1/N2 blocked with counters and server-side evidence.
- [ ] N3/N4 conclusions stay within method limits without guessing from timeouts.
- [ ] Evaluated IP spoofing, app authorization, TLS, DNS, VPN, IPv6, and supplementary layers.
- [ ] Saved logs/report, stopped web server, and deleted exact lab resources.
- [ ] Separate production rollout plan exists with owner, approval, dependencies, and rollback.

## 15. Self-Check Questions and Exercises

1. Why is default deny more meaningful than “blocking a list of dangerous ports”? What are its limitations if relying only on IP/port?
2. Distinguish `input`, `forward`, and `output` on a Linux firewall. If you block `output` on a real firewall, which operational services might break?
3. Explain why the client may open new TCP/8080 sessions while the server is not allowed to initiate arbitrary sessions back to the client.
4. If guest times out reaching the app, what evidence lets you conclude the firewall blocked it rather than the app being down?
5. When the App subnet grows from 2 hosts to 200 hosts, what is the consequence of granting the entire CIDR as a rule source? What better identification methods exist?
6. If the application also needs DNS and NTP, how will you update the flow matrix and test those dependencies before adding rules?
7. Why does using `table inet` not mean the lesson's IPv6 policy is complete?
8. A failover route shifts traffic onto a router bypassing the main firewall. Which negative test would detect this?
9. In Kubernetes, why does merely creating a NetworkPolicy named “default-deny” not guarantee enforcement? What must you verify about the CNI and other policies?
10. Design a production version of this lab: separate user/guest/app/DB/management, use HTTPS, app authentication, logging, owners, rollback, and pre/post-policy tests.

**Key takeaway:** default deny is **a path-control principle**, not a magic command. A trustworthy firewall requires an approved flow list, minimal allow rules, proper connection state handling, tests proving both **legitimate flows work** and **out-of-scope flows are blocked**, and a safe recovery plan when errors occur.
