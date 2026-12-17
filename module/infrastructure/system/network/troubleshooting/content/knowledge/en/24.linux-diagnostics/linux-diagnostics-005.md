# Cross-Checking nftables or iptables with the Actual System Managing the Firewall

## Lesson Objectives

In the **Linux Diagnostics** chapter of the **NETWORK_TROUBLESHOOTING** module, this lesson builds the skill of **identifying precisely which layer manages firewall policy and which layer actually processes packets**, rather than running `iptables -L` once and declaring "Linux isn't blocking." Linux hosts may enforce rules managed by `nft`, `iptables-nft`, `iptables-legacy`, `firewalld`, `ufw`, Docker, Kubernetes, CNI, eBPF, tc/XDP, cloud firewalls, or external network appliances. These components may **share netfilter**, coexist, insert rules into different tables/hooks, or process packets outside the netfilter path typically inspected.

When a Pod, VM, or service cannot connect, the goal is not adjusting firewall rules by gut feel. The task is answering with verifiable proof: **Which namespace/interface/hook does the packet traverse? Where does the effective policy reside? Who owns and reconciles it? Do logs/counters/PCAPs confirm the exact flow?**

After this lesson, you will be able to:

- Distinguish **kernel netfilter**, **nftables rulesets**, the **iptables-nft** compatibility frontend, **iptables-legacy**, and higher-level managers **firewalld/ufw**.
- Gather a **read-only inventory** revealing binary/backend, policy manager, IPv4/IPv6 families, tables/chains, NAT, and network namespaces.
- Trace packets conceptually through **PREROUTING / INPUT / FORWARD / OUTPUT / POSTROUTING**, distinguishing local `accept`, `drop`, and end-to-end outcomes.
- Distinguish **runtime rules** from **persistent configuration** and explain why directly editing daemon/CNI-managed rules fails.
- Explain differences between **host-local**, **forwarded**, **container/Pod**, **loopback**, proxied traffic, and return paths.
- Correlate **rule order, hook priorities, sets/maps, interfaces/zones, conntrack states, NAT translations, counters, and logs** with packet captures.
- Recognize when **eBPF/XDP/tc, IPVS, cloud security groups/NACLs, or hardware offloads** mean `iptables -S` or `nft list ruleset` does not reflect the full datapath.
- Design a **non-destructive diagnostic workflow** documenting evidence, confidence levels, risks, and change proposals with owner/approval/rollback.

> **Principle:** "Has iptables," "running firewalld," and "packet dropped by kernel at hook X" are **three distinct statements**. Attribute a block to a specific policy only after matching the exact packet, context, and decision evidence.

## 1. Opening Scenario: Empty iptables INPUT Yet HTTPS Still Times Out

An operator tests TCP to `10.30.0.20:8443` from Pod `10.42.1.15` and gets a timeout. On the Linux node, they run:

```bash
sudo iptables -L INPUT -n -v
```

Simulated output:

```text
Chain INPUT (policy ACCEPT 0 packets, 0 bytes)
 pkts bytes target  prot opt in  out  source       destination
```

They conclude: **"The Linux firewall isn't blocking; it must be DNS or the backend."** That conclusion can be wrong because:

1. Pod→Pod or client→backend transit across a node usually traverses **FORWARD**, not host-local `INPUT`.
2. The `iptables` binary on the host might be **iptables-legacy**, while the system actually uses nftables/`iptables-nft`.
3. `firewalld` may place policies in `nftables inet` tables; inspecting `iptables -L INPUT` alone misses them.
4. CNI may enforce policies in **eBPF/tc/XDP** before or outside the hooks being inspected.
5. Traffic may live in the **Pod's network namespace** or undergo DNAT/SNAT, altering source/destination at the evaluated point.
6. The backend host, cloud security group, network ACL, or an external firewall may block traffic.
7. SYN may pass outbound while **SYN-ACK is lost on the return path** due to routing, stateful policy, or NAT mappings.

**Proper investigation:** start from the actual packet, distinguish local vs. forwarded paths, inspect both management tools and the effective datapath, and correlate rules/logs/counters with two-sided captures. Never disable firewalls or insert `ACCEPT all` to test.

## 2. Three Layers to Separate: Kernel, Ruleset, and Manager

### 2.1. Netfilter Is Not the Name of a Daemon

**Netfilter** is the Linux kernel framework of hooks for packet filtering, NAT, connection tracking, and related operations. **nftables** is the modern rule framework and management interface built on these mechanisms. **iptables** is the traditional interface; on many modern distributions, it acts as a compatibility frontend translating rules into nftables.

Tools like `firewalld` and `ufw` are higher-level policy managers that generate rules in the underlying backend. Thus, running such a daemon **does not mean an entirely separate filtering engine** apart from `nftables` or `iptables`.

### 2.2. Conceptual Map

```mermaid
flowchart TB
  APP["Policy management source<br/>firewalld / ufw / container runtime / CNI / scripts"] --> TOOL["API or frontend<br/>nft / iptables-nft / iptables-legacy"]
  TOOL --> NFT["Kernel nf_tables<br/>nftables ruleset"]
  TOOL --> XT["Kernel x_tables/legacy iptables<br/>if legacy is in use"]
  NFT --> K["Packet filtering / NAT / conntrack / hooks"]
  XT --> K
  EBPF["eBPF / tc / XDP / NIC offload<br/>may sit outside standard netfilter path"] --> PATH["Actual packet path"]
  K --> PATH
  CLOUD["Cloud SG / NACL / off-host appliance"] --> PATH
```

This diagram illustrates **management sources and datapaths**, not a fixed hook ordering across eBPF, netfilter, NIC hardware, and cloud layers. Actual order depends on topology, kernel, CNI, and observation point.

### 2.3. Frequently Conflated Concepts

| Concept | Question It Answers | Insufficient to Conclude |
|---|---|---|
| **Binary/tool** `iptables` | Which CLI tool is invoked? | Which backend holds all rules, or who owns them |
| **Backend** `nf_tables`/legacy | Which framework stores the tool's rules? | Every packet traverses only that framework |
| **Policy manager** firewalld/ufw/CNI | Who intends to create, update, load, and remove rules? | Runtime rules match desired state |
| **Effective ruleset** | Which tables/chains/rules currently live in the kernel? | Which rule a specific packet matched |
| **Datapath/hook** | Which processing stages does the real packet hit? | Absence in capture definitely means a rule DROP |
| **Counter/log/trace** | Did an event or packet hit a rule stage? | Business-level HTTP/gRPC definitely succeeded |

When reporting, state specifically **"saw rule in nft chain ..."** instead of vague claims like **"the firewall port is open."**

## 3. Read-Only Inventory: Identify Tools, Backends, and Owners

First gather **non-modifying evidence**. Commands below assume an authorized Linux host; never run them outside your authorized operational scope.

### 3.1. Frontend and Backend Versions

```bash
# Check which backend the current iptables binary uses.
iptables -V
ip6tables -V

# Check nft version if installed.
nft --version

# Some distros provide separate binaries per backend.
iptables-nft -V
iptables-legacy -V
ip6tables-nft -V
ip6tables-legacy -V

# Check binary path/resolution if needed; read-only.
command -v iptables
command -v nft
```

Example:

```text
iptables v1.8.x (nf_tables)
```

This indicates **that `iptables` invocation** uses the nftables backend. If you see:

```text
iptables v1.8.x (legacy)
```

the frontend operates on the legacy backend. **Never assume only one backend holds rules**: both can coexist simultaneously, even registering hooks on the same paths and complicating debugging.

`iptables-nft` or `iptables-legacy` may be absent on some distributions; missing a binary does not prove the kernel has no rules in the corresponding backend.

### 3.2. Services Commonly Managing Rules

```bash
# Returns active if the corresponding service is running.
systemctl is-active firewalld
systemctl is-active nftables
systemctl is-active ufw

# Inspect runtime policy manager if present.
firewall-cmd --state
ufw status verbose
```

Not every machine uses systemd, firewalld, or UFW; "command not found" is an inventory fact, not proof of no firewall. Moreover, an `inactive` service does not prove rules it previously installed **were completely removed**. An `active` service does not prove all traffic is governed by that service alone.

### 3.3. Initial Evidence Table

| Question | Check | How to Record |
|---|---|---|
| Does iptables use nft or legacy? | `iptables -V`, `ip6tables -V` | Backend of each invoked binary |
| What is in the nft ruleset? | `sudo nft -a list ruleset` | Families/tables/chains, priorities, handles |
| What is in iptables? | `sudo iptables -S` and other tables | Rule syntax and default policies per backend |
| Does legacy hold separate rules? | `sudo iptables-legacy -S` if present | Record separately by backend; never merge blindly |
| Who manages policy? | Service status, firewalld/ufw runtime view, config owner | Verified manager or unknown |
| Where is the real packet? | Sockets/routes/netns, PCAP, firewall logs | Interface and flow at exact timestamp |
| Are external layers involved? | CNI/platform/cloud/network owner evidence | Scope outside host-local rules |

**Never treat output from a single command as a complete inventory of "all firewalls" on Linux.**

## 4. Determining Whether Packets Hit INPUT, FORWARD, or OUTPUT

### 4.1. Conceptual Packet Flow

```text
Packet arrives on NIC
       |
       v
PREROUTING / applicable ingress hooks
       |
       v
Routing decision
       |
       +--> Destination is a local host socket?
       |           |
       |           v
       |          INPUT --> local process
       |
       +--> Forwarded to another host/network?
                   |
                   v
                FORWARD --> POSTROUTING --> egress NIC

Local process --> OUTPUT --> routing/postrouting handling --> egress NIC
```

This is a **conceptual IP path**. Real systems also involve XDP/tc ingress, bridge/netdev families, conntrack, NAT at various priorities, local routing lookups, tunnels, VRFs, NIC offloads, or userspace datapaths. Never treat this diagram as an exhaustive guarantee that every packet visits every hook.

### 4.2. Two Similar HTTPS Tests, Different Chains

**Case 1 — Client connects to a service directly on the host:**

```text
client -> host eth0:443 -> INPUT -> local server socket
```

If the host itself runs the server, **INPUT** normally applies and server replies traverse **OUTPUT**. Yet if the server sits in a network namespace, container, or behind a local redirect proxy, forwarding/redirection may apply instead.

**Case 2 — Node routes packets to a Pod/backend elsewhere:**

```text
client -> node eth0 -> PREROUTING/DNAT/route -> FORWARD
       -> CNI bridge/veth -> Pod/backend
```

Here, checking only `iptables -L INPUT` inspects the wrong scope. Verify whether **the node terminates TCP locally or forwards traffic**.

### 4.3. Inspecting the Return Path

If SYN traverses `FORWARD` on firewall A while SYN-ACK returns through firewall B, A's rules/counters cannot explain return-path drops. Stateful firewalls require matching conntrack state, and NAT mappings may live on A rather than B. Inspect both **original and reply tuples**, routing, and bidirectional capture points.

### 4.4. IPv4, IPv6, and Bridge Paths

A rule in the `ip` family does not match IPv6. A rule in `inet` can match both IPv4 and IPv6 depending on its expressions; a rule in `bridge`/`netdev` operates in a distinct hook scope. Bridged traffic does not automatically traverse the same hooks as routed IP traffic: netfilter bridge handling depends on kernel/sysctl settings and CNI implementation.

**Never infer** from "ipv4 INPUT ACCEPT" that IPv6 Pods or bridged traffic are permitted.

## 5. Identifying the Two iptables Backends

### 5.1. iptables-legacy

The `iptables-legacy` CLI interacts with traditional `x_tables`/iptables structures. On compatibility hosts, `INPUT`, `FORWARD`, `OUTPUT`, and standard tables are displayed via the legacy binary.

```bash
# Read-only check of legacy backend if installed.
sudo iptables-legacy -S
sudo iptables-legacy -t nat -S
sudo iptables-legacy -L FORWARD -n -v --line-numbers
```

**Note:** When nftables rules also exist on the host, legacy output **does not show** `nf_tables` rules. Both legacy and nft can register netfilter hooks simultaneously; never assume global evaluation order solely from rules inside one chain.

### 5.2. iptables-nft

`iptables-nft` provides iptables syntax backed by **nf_tables**. Rules added through it normally appear inside `nft list ruleset`.

```bash
# Read-only check of nft-compatible frontend when present.
sudo iptables-nft -S
sudo iptables-nft -t nat -S

# Native view of the nf_tables backend.
sudo nft -a list ruleset
```

**Never assume** `iptables-nft -S` can represent every rule written directly in native nftables syntax; `inet` structures, sets/maps, verdicts, or native chains may not map cleanly to iptables output.

### 5.3. iptables and ip6tables Can Be Aliases/Wrappers

A host may map:

```text
iptables         -> iptables-nft
ip6tables        -> ip6tables-nft
iptables-legacy  -> dedicated legacy binary
nft              -> native nftables CLI
```

This is an example, not a universal layout. Symlinks, `alternatives`, and packages vary by distribution.

**Rule:** Always record `-V` for **the exact binary executed** alongside ruleset data. Never substitute distro assumptions for live host evidence.

### 5.4. When Both Backends Hold Rules

Hypothetical example:

```text
iptables-legacy -S  -> -A FORWARD -s 10.42.0.0/16 -j DROP
iptables-nft -S     -> -P FORWARD ACCEPT
nft list ruleset    -> shows nft-compatible FORWARD accept policy
```

Seeing policy `ACCEPT` in nft-compatible output does not mean packets pass: **a legacy hook may still hold a `DROP`**. The reverse is equally true: an empty legacy table does not rule out an nft `drop`.

**Do not mass-flush rules to "unify backends" during an incident.** Verify ownership, hook ordering, migration plans, and rollback under configuration management.

## 6. Reading nftables Properly: Family, Table, Base Chain, and Priority

### 6.1. Multi-Layered Structure of an nftables Ruleset

Illustrative example, not recommended for production copy-paste:

```nft
table inet fw_demo {
    set allowed_clients {
        type ipv4_addr
        elements = { 10.10.1.15, 10.10.1.16 }
    }

    chain input {
        type filter hook input priority filter; policy drop;
        ct state established,related accept
        iifname "lo" accept
        ip saddr @allowed_clients tcp dport 443 counter accept
    }

    chain forward {
        type filter hook forward priority filter; policy drop;
        ct state established,related accept
    }
}
```

Key points:

- **Family `inet`** covers both IPv4 and IPv6 in one table, though `ip saddr` matches IPv4 only in this example.
- A **base chain** declares `type`, `hook`, `priority`, and `policy`.
- A **set** matches multiple values without writing one rule per IP.
- `ct state established,related` applies to tracked flows meeting conntrack rules; it does not prove app requests succeed.
- `counter` adds per-rule packet/byte counters; not every rule has counters enabled.
- Chain **policy drop** triggers only when packets reach the end of that base chain without a terminating verdict; other base chains/hooks still apply.

### 6.2. Common Families

| Family | Scope | Common Mistake |
|---|---|---|
| `ip` | IPv4 | Treating as proof IPv6 is allowed |
| `ip6` | IPv6 | Treating as proof IPv4 is allowed |
| `inet` | Combined IPv4/IPv6 depending on rule expressions | Assuming every rule in `inet` automatically matches both families |
| `bridge` | Bridge-layer processing | Conflating bridged frames with routed `FORWARD` |
| `netdev` | Device-attached hook, e.g., ingress | Missing rules running prior to other capture points |
| `arp` (if available) | Certain ARP filtering | Mistaking ARP/neighbor rules for TCP/IP filters |

### 6.3. Viewing Hooks and Handles

```bash
# Print ruleset with handle identifiers, read-only.
sudo nft -a list ruleset

# List tables; structure varies by host.
sudo nft list tables

# When family/table/chain are known, e.g.:
sudo nft -a list chain inet fw_demo input
```

**Handles** help correlate rules, events, and counters, though they are not immutable across reloads or recreations. Never delete/edit by handle just because an older rule shares a name.

### 6.4. Priority and Multiple Base Chains

A packet can traverse multiple base chains attached to the same hook at **different priorities**. Priorities evaluate in ascending hook order; chains sharing identical priority should not be relied upon for deterministic ordering.

**Crucial rule:** An **`accept` verdict in one base chain** does not guarantee later base chains on the same hook or subsequent hooks will pass the packet. A `drop` elsewhere terminates processing within netfilter. Therefore:

> "A rule in table A accepted" **does not mean** "the host firewall allowed the packet end-to-end."

Check **every base chain matching the hook/family/priority** and other datapath layers, not just the first matching rule.

### 6.5. Evaluation Order and Sets/Maps

Rules within a chain execute according to control flow including `jump`, `goto`, `return`, verdict maps, and dynamic sets. When reading:

1. Identify which base chain(s) the packet enters.
2. Evaluate each condition against the **actual pre/post-NAT tuple** at that hook.
3. Follow chain jumps and verdict maps to the effective outcome.
4. Inspect dynamic sets/maps for matching entries.
5. Check chain policy if no terminating rule matched.
6. Inspect subsequent base chains at later hooks/priorities.

Do not rely solely on `grep 443`; a set named `service_ports` or an interface map may cover TCP 443 without `443` appearing inline in the rule.

## 7. iptables Tables and Chain Order: Why `-L INPUT` Is Insufficient

### 7.1. Traditional Tables

| iptables Table | Typical Purpose | What to Inspect |
|---|---|---|
| `filter` | Accept/block packets (`INPUT`, `FORWARD`, `OUTPUT`) | Default policy, rule order, chain jumps |
| `nat` | DNAT/SNAT/masquerade/redirect | Original/translated IP:port, hook stage, conntrack |
| `mangle` | Marks/TOS/packet header tweaks | Policy routing, marks, QoS implications |
| `raw` | Pre-conntrack handling, `NOTRACK` | Tracked vs. untracked flows |
| `security` | MAC/security labeling controls | Whether the host uses them |

Not every table is loaded or used on every kernel. Inspect what actually exists rather than assuming.

### 7.2. Inventory per Protocol Family and Table

```bash
# For current iptables binary: filter rules.
sudo iptables -S
sudo iptables -L -n -v --line-numbers

# Other tables if present.
sudo iptables -t nat -S
sudo iptables -t mangle -S
sudo iptables -t raw -S
sudo iptables -t security -S

# IPv6 filter/NAT when tool/kernel supports them.
sudo ip6tables -S
sudo ip6tables -t nat -S

# Full snapshot via current frontend (read-only, sensitive).
sudo iptables-save -c
sudo ip6tables-save -c
```

Outputs may expose internal IPs, address sets, and sensitive topology; avoid pasting raw dumps into broad tickets/chats. `iptables-save` reads the backend chosen by that binary and **does not merge legacy and nft**.

### 7.3. Reading Rules in Live Order

Illustrative example:

```text
-P INPUT DROP
-A INPUT -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT
-A INPUT -s 10.10.1.0/24 -p tcp --dport 443 -j ACCEPT
-A INPUT -p tcp --dport 443 -j DROP
```

TCP 443 from `10.10.1.15` matches the allow rule before the drop; `10.10.2.15` hits the drop. Yet that reflects only **`INPUT`/`filter` with an untranslated source IP**; DNAT, reverse proxies, marks, legacy/nft coexistence, or other chains still require full-path review.

### 7.4. LOG Is Not DROP

In traditional iptables, target `LOG` logs and **continues evaluation**; it is not a blocking verdict. In nftables, statement `log` can likewise sit alongside `accept` or `drop` in a rule.

Example:

```text
-A INPUT -p tcp --dport 443 -j LOG --log-prefix "fw-demo: "
-A INPUT -p tcp --dport 443 -j ACCEPT
```

A log entry with prefix `fw-demo:` **does not prove** the packet was dropped; it may have been logged right before `ACCEPT`. Conversely, a `DROP` default policy may **lack logging**, so no deny log does not prove traffic wasn't blocked.

## 8. firewalld: Policy Manager Using Zones and Services

### 8.1. firewalld Is Not an Independent Per-Packet Engine

`firewalld` manages firewall policy by zone, service, port, rich rule, policy objects, and related constructs. On many modern distros/versions its backend is nftables; others may use a different backend. **Verify on the live host** rather than guessing from distro name.

### 8.2. Runtime vs. Permanent Configuration Differ

`firewalld` distinguishes:

- **Runtime configuration:** rules currently enforced in memory by `firewalld`.
- **Permanent configuration:** configuration meant to survive reloads/restarts.
- Rules injected directly into the kernel by external tools **lie outside `firewalld`'s ownership model**.

Read-only commands:

```bash
# Check if firewalld is running.
firewall-cmd --state

# Zones currently bound to interfaces/sources.
firewall-cmd --get-active-zones

# View default/active runtime zone.
firewall-cmd --list-all

# View all runtime zones if needed.
firewall-cmd --list-all-zones

# View permanent config per firewalld.
firewall-cmd --permanent --list-all

# If rich rules are used in the current zone.
firewall-cmd --list-rich-rules
```

Because zone selection and options vary by `firewalld` version, record **which specific zone** you checked; `--list-all` does not replace `--list-all-zones`. If `firewalld` is inactive, commands will not return runtime views; do not start or reload the daemon just to run commands.

### 8.3. Zone Assignment Can Invalidate Assumptions

Example:

```text
public:
  interfaces: ens160
  services: ssh
  ports: 443/tcp

internal:
  interfaces: ens192
  services: ssh
  ports: 8443/tcp
```

If requests to `8443` enter via `ens160`, seeing `8443/tcp` open in zone `internal` does not prove ingress is allowed. Verify **actual ingress interface/source-to-zone assignment** and routing. When both source-based and interface-based zones exist, check how your `firewalld` version prioritizes zone matching.

### 8.4. Never Edit nft Directly When firewalld Is the Owner

A rule inserted via `nft` outside `firewalld` may:

- Fail to appear in `firewall-cmd --list-all`.
- Be overwritten or wiped on daemon reload/reconciliation.
- Diverge from desired permanent configuration.
- Conflict with zone/policy structure or hook priorities.

**Proper approach:** inspect both `firewall-cmd` and `nft list ruleset`, identify the rule owner, and submit zone/service/rich-rule changes through config management rather than patching native `nft` rules in production.

## 9. UFW: Convenient Frontend That Does Not Replace Kernel Evidence

### 9.1. What Does UFW Manage?

`ufw` (Uncomplicated Firewall) provides a friendly frontend on certain distributions. Depending on distro/version, UFW generates rules via the underlying iptables/backend structures. Never assume UFW is the sole layer or accounts for every rule on the host.

### 9.2. Read-Only Commands

```bash
sudo ufw status
sudo ufw status verbose
sudo ufw status numbered

# Inspect the actual backend simultaneously.
iptables -V
sudo iptables -S
sudo ip6tables -S
sudo nft -a list ruleset
```

`ufw status: inactive` does not guarantee an empty netfilter ruleset, especially when container runtimes/CNIs, `firewalld`, or security tools install rules.

### 9.3. "ALLOW 443" in UFW Is Insufficient Proof

- The rule may apply only to a different interface or source CIDR.
- An IPv4 rule may not cover IPv6 depending on config.
- Forwarded traffic follows a different path than host `INPUT`.
- Rules in another backend may still drop packets.
- The app may not be listening, or return path/NAT state may fail.
- UFW logs may omit flows or be rate-limited.

Read **the effective backend + live flow + packet capture**, not merely `ALLOW` in status output.

## 10. Docker, Podman, Kubernetes: Runtimes Can Alter Rules Anytime

### 10.1. Container Networking Commonly Adds DNAT/Masquerade/Forwarding

A Docker bridge host may route:

```text
Public host:8080
     |
DNAT / port publishing
     |
Container:172.17.0.2:80
     |
veth / bridge / forwarding
```

Depending on version, rootless/network mode, firewall backend, and runtime config, rules may live in iptables-compatible chains, native nftables structures, or userspace mechanisms. **Never assume** a chain named `DOCKER` always exists or that every release shares the same rule layout.

```bash
# Inspect host links/addresses/routes, read-only.
ip -br address
ip -d link show
ip -4 route show

# Inspect rules (if runtime uses these backends).
sudo nft -a list ruleset
sudo iptables -t nat -S
sudo iptables -S FORWARD
```

Do not manually edit chains managed by a container runtime to "open a port" without understanding reconciliation and architecture, as container restarts/recreations can overwrite them.

### 10.2. Kubernetes Is Not Simply iptables-Only

Depending on the cluster:

- **kube-proxy** may run in iptables, IPVS, or other modes/implementations.
- Some CNIs enforce `NetworkPolicy` with **iptables/nftables**.
- Some CNIs use **eBPF/tc/XDP**, replacing or bypassing standard netfilter filtering.
- Service translation, Pod ingress/egress, NodePort, egress gateways, host firewalls, and cloud load balancers are **distinct layers**.

For instance, host `iptables -S` can be empty while a Pod is denied by `NetworkPolicy` in an eBPF datapath; or `nft list ruleset` allows host traffic while a cloud security group drops it before reaching the node.

### 10.3. Inspecting Kubernetes Within Authorized Scope

```bash
# Read Kubernetes policies if RBAC allows.
kubectl get networkpolicy -A

# Inspect Pod IP, node, and namespace within authorized scope.
kubectl -n demo get pod api-0 -o wide

# Inspect services/endpoints to locate target endpoints.
kubectl -n demo get service
kubectl -n demo get endpointslice
```

`NetworkPolicy` is a desired policy object; actual enforcement depends on CNI support, selectors, and traffic paths. Never conclude "a NetworkPolicy object exists so the kernel definitely dropped flow X" without CNI observability, counters, or packet evidence.

### 10.4. eBPF/XDP/tc/Hardware Offload

When a CNI or program attaches BPF to an interface, packets can be dropped, redirected, or NATed **before ever reaching the inspected netfilter chain**. Helpful read-only commands on authorized hosts:

```bash
# Shows links/interfaces and some attachments.
ip -d link show

# Inspect tc filters if tc is installed.
tc filter show dev eth0 ingress
tc filter show dev eth0 egress

# List BPF network attachments if bpftool is installed and authorized.
sudo bpftool net
```

`bpftool net`/`tc` output may not reveal every CNI mechanism or hardware offload, and kernel support varies. Combine with **CNI-specific flow logs/observability**, owner knowledge, and captures before/after the datapath.

**Never detach BPF programs or reset CNI** to test: doing so can break policy across the entire node or cluster.

## 11. Network Namespaces, VRFs, and Rule Visibility

### 11.1. Each Namespace Has Its Own View

A Linux network namespace maintains its own interfaces, routes, sockets, netfilter instances, and conntrack tables. Running:

```bash
sudo nft list ruleset
sudo iptables -S
```

in the **host namespace** does not automatically reveal rules enforced inside a container/Pod namespace.

### 11.2. Reading the Namespace Where the Process Runs

```bash
# Check netns of current shell and verified process PID.
readlink /proc/self/ns/net
readlink /proc/12345/ns/net

# List namespaces registered by name via ip netns.
ip netns list

# When a valid named namespace exists, read-only check of its rules/routes.
sudo ip netns exec demo-ns ip -br address
sudo ip netns exec demo-ns ip route show
sudo ip netns exec demo-ns nft list ruleset

# With verified PID of the right container process:
sudo nsenter -t 12345 -n ip route show
sudo nsenter -t 12345 -n nft list ruleset
```

**Never use literal PID 12345 on a real host**; it is a placeholder. Runtime-created Pod namespaces often **do not appear in `ip netns list`** because they are not registered under `/var/run/netns`. Never treat an empty `ip netns list` as proof that no containers exist.

### 11.3. VRF and Policy Routing

VRFs or policy routing can pick a different route/egress interface than the shell default. Firewall rules matching `iifname`, `oifname`, marks, conntrack zones, or source prefixes evaluate differently when routes shift.

```bash
ip -4 rule show
ip -4 route show table all
ip -6 rule show
ip -6 route show table all
ip -4 route get 203.0.113.80
```

A shell route lookup reflects **only the shell's context**, not sockets bound to another source, mark, VRF, or proxy.

## 12. Conntrack and NAT: Reading the Same Flow on Both Sides

### 12.1. Why a Rule Matches a Different IP Than the Client Packet

NAT translates addresses/ports:

```text
Client side:
  10.10.1.15:51500 -> 203.0.113.80:443

After SNAT:
  198.51.100.25:62011 -> 203.0.113.80:443

Reply before reverse NAT:
  203.0.113.80:443 -> 198.51.100.25:62011

Reply after reverse NAT:
  203.0.113.80:443 -> 10.10.1.15:51500
```

At different hooks/capture points, source or destination may already be translated. Do not compare a rule checking `ip saddr 10.10.1.15` against an outside capture showing `198.51.100.25` and conclude the rule cannot match without checking NAT order and packet path.

### 12.2. Read-Only Conntrack

```bash
# Read TCP conntrack entries; can be large on busy hosts.
sudo conntrack -L -p tcp

# Filter original tuples if tool/kernel supports it.
sudo conntrack -L -p tcp \
  --orig-src 10.10.1.15 --orig-dst 203.0.113.80

# Read conntrack stats (no reset).
sudo conntrack -S

# Check count/max in current namespace (when files exist).
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max
```

Flags such as `[UNREPLIED]` mean conntrack has seen no reply in that context; **they do not prove the server failed to send a reply**. Replies may return via a different path, hit another firewall, or be absent from one-sided visibility. TCP/conntrack `ESTABLISHED` **does not prove HTTP completed**.

### 12.3. NAT Is Per-Flow State, Not Evaluated Identically Per Packet

In typical stateful NAT, NAT rules establish the mapping on the initial connection packet; subsequent packets follow connection tracking state rather than hitting the NAT rule like a per-packet filter counter. **Never use a single NAT rule counter to estimate total application bytes transferred.**

### 12.4. Do Not Flush State to Test

Avoid during production troubleshooting:

```text
conntrack -F             # flush all flow state
iptables -F              # delete rules in default chain/table
nft flush ruleset        # wipe nftables ruleset
systemctl restart ...    # may reconcile/reload firewall
```

These are **dangerous commands to avoid**, not steps to run. Flushing conntrack can break thousands of active TCP sessions and NAT mappings; flushing rules can expose or sever traffic unexpectedly. Apply changes only in approved maintenance windows with backups, rollback, monitoring, and accountable owners.

## 13. Rule Order, Verdicts, and Chain Policy: Verifying Every Condition

### 13.1. ACCEPT Is Not Always Final System-Wide

An nft rule `accept` in `inet filter forward` allows packets past **that base chain**, yet packets may still hit other base chains on the same hook at later priorities or other hooks along the path. An iptables `ACCEPT` in filter `FORWARD` does not rule out drops at bridge/eBPF/cloud layers.

To state "packets are permitted through the firewall," verify:

- The **exact chain/hook** the packet traverses.
- The **exact family** (IPv4/IPv6).
- **Ingress/egress interfaces** and pre/post-NAT source/dest.
- **Conntrack state, marks, set membership, time/rate matches**.
- Processing **before and after the chain**.
- **Packet evidence** showing it exited or arrived at the endpoint.

### 13.2. Drops Can Come from Chain Policy

A base chain with `policy drop` drops packets **that match no allow rule** without necessarily logging anything. When searching a ruleset for "DROP" turns up nothing, check the **base chain policy**.

```text
chain forward {
  type filter hook forward priority filter; policy drop;
  ip saddr 10.42.0.0/16 ip daddr 10.30.0.0/16 tcp dport 8443 accept
}
```

TCP/8443 from another subnet traversing `FORWARD` hits `policy drop` unless another rule or mechanism alters the verdict. Never assume no drops occur merely because no explicit `drop` statement appears.

### 13.3. `log` and `counter` Statements Are Not Verdicts

In nftables, `counter` increments counters for matching packets and `log` emits logs per config. Neither **implies** `drop` or `accept`. In iptables, target `LOG` normally continues rule evaluation.

A log event can occur **before** an `accept` rule, or logging may be rate-limited. Confirm the rule's actual verdict/order alongside PCAPs.

### 13.4. Walking Through a Condition Chain

Consider this illustrative nft chain:

```nft
table inet fw_demo {
    chain forward {
        type filter hook forward priority filter; policy drop;
        ct state established,related accept
        iifname "lan0" oifname "wan0" ip saddr 10.10.1.0/24 tcp dport 443 counter accept
        ip protocol tcp tcp dport 443 log prefix "tcp443-other: " drop
    }
}
```

To evaluate a SYN from `10.10.1.15:51500` to `203.0.113.80:443`:

1. Is the packet actually routed through `FORWARD`?
2. Does it enter `lan0` and route out `wan0` per routing/VRF?
3. Is the source at evaluation time still `10.10.1.15`, or already NATed?
4. Is conntrack state `NEW` or something else?
5. Does the `accept` rule match and increment its counter during the test window?
6. Does any later base chain/hook drop it afterward?
7. Does the packet appear after the firewall and does SYN-ACK return?

A ruleset alone cannot answer without topology and flow context.

## 14. Counters, Logs, Traces, and Packet Captures: Linking Decisions to Packets

### 14.1. Reading Counters at the Right Time

```bash
# nft counters appear on rules configured with counter statements/objects.
sudo nft -a list ruleset

# iptables filter counters; backend depends on the host binary.
sudo iptables -L FORWARD -n -v --line-numbers

# NIC/qdisc drop counters are separate evidence, not rule verdicts.
ip -s link show dev eth0
tc -s qdisc show dev eth0
```

If a rule counter jumps from 1,000 to 1,010 during one minute with ten matching clients, you **cannot be certain** your failing client accounted for one of those hits. Use scoped tests, timestamps, flow-specific logs, or packet captures. Counters can also reset on daemon reloads, rule recreations, hardware flow offloads, or bypass paths.

### 14.2. Collecting Per-Flow Policy Logs

Illustrative event:

```text
timestamp=2026-12-08T09:10:07.355+07:00
device=app-node-a
hook=forward
family=inet
src=10.42.1.15 sport=51500
dst=10.30.0.20 dport=8443
proto=tcp flags=SYN
action=DROP
rule=demo-fw-42
ct_state=NEW
```

To link a log entry to the live request, verify:

- Timestamp within the same window and timezone/clock sync.
- Actual pre/post-NAT source/dest tuple at that hook.
- Relevant interface/zone/namespace/VRF.
- Rule ID/handle and action semantics.
- Where the log sits relative to matching rules: was it merely a `log` statement?
- Ingress/egress packet captures confirming packet arrival/absence.

**Zero deny logs ≠ firewall permits traffic**; logging may be disabled, sampled, rate-limited, or handled in another layer.

### 14.3. nft trace Is Conditional Observation

```bash
# Read-only view of trace events ALREADY enabled for matching packets.
sudo nft monitor trace
```

**Important:** `nft monitor trace` does not enable tracing globally. It only displays events for packets explicitly marked with `meta nftrace set 1` in active configuration. Adding tracing rules is a **configuration change** that can raise CPU/log volume and expose flow metadata; never inject them ad hoc in production. Without active tracing, empty output **does not prove flows missed the firewall**.

### 14.4. iptables TRACE Is Also Not a Read-Only Command

Some setups provide a `TRACE` target or equivalent, yet **inserting a `TRACE` rule** alters rule paths and adds overhead. In this lesson, only **read existing traces** rather than injecting rules or enabling global kernel logging. Enabling trace when genuinely required must be approved by the owner with strict scope, time limits, and rollback.

### 14.5. Capture on Both Sides Instead of Guessing

```bash
# Short example on client-side interface; IPs are documentation examples.
sudo tcpdump -ni lan0 -s 128 -c 120 \
  -w /secure/incident/fw-lan.pcap \
  'host 10.10.1.15 and tcp port 443'

# Capture on WAN side; if SNAT applies, filter by the translated tuple.
sudo tcpdump -ni wan0 -s 128 -c 120 \
  -w /secure/incident/fw-wan.pcap \
  'host 203.0.113.80 and tcp port 443'
```

Run both captures **simultaneously**, start before the test request, confirm actual interfaces, account for NAT filters, record timestamps, and check dropped-packet counts. Path `/secure/incident` illustrates an authorized evidence store; never create files where ACLs forbid it.

Seeing a packet on ingress and not egress does not automatically prove a policy drop: routing may pick a different NIC, NAT/DNAT may change the tuple, eBPF offload may bypass hooks, capture may watch the wrong interface, delivery may be local, or capture drops may occur.

## 15. Combining Routing, rp_filter, and Read-Only Linux sysctl

### 15.1. Not Every Packet Drop Is a Firewall Rule

Linux can reject or fail to forward packets due to:

- No valid route.
- Neighbor resolution (ARP/NDP) failure.
- IPv4 reverse-path filtering (when enabled).
- IPv4 forwarding disabled for transit traffic.
- MTU/PMTUD, source validation, or policy routing.
- Wrong CNI namespace/network interface.
- Unlistening TCP socket or backlog/host resource limits.

All of these can **look like a firewall DROP** to the client: SYN retransmissions followed by timeout. Never stop at reading rulesets; inspect routes, neighbors, interfaces, and reply paths.

### 15.2. Observation Commands

```bash
ip -4 route show table all
ip -4 rule show
ip -6 route show table all
ip -6 rule show

# Expected route for a simple IPv4 flow.
ip -4 route get 203.0.113.80 from 10.10.1.15

# IPv4 forwarding and rp_filter: read-only.
sysctl net.ipv4.ip_forward
sysctl net.ipv4.conf.all.rp_filter
sysctl net.ipv4.conf.eth0.rp_filter

# IPv6 forwarding when needed.
sysctl net.ipv6.conf.all.forwarding

# Neighbor states and counters.
ip -4 neigh show
ip -6 neigh show
ip -s link show dev eth0
```

**Note on `rp_filter`:** Applies to IPv4 source validation via reverse-path routing; the interaction between `all` and per-interface values follows specific kernel max/override semantics. It can affect asymmetric routes, yet **does not replace policy/firewall/conntrack checks**. Never set `rp_filter=0` in production just to test.

### 15.3. Return Paths Must Be Verified Separately

A client SYN may pass `FORWARD` and reach the server, yet SYN-ACK returns through another firewall lacking conntrack state. In that case, `INPUT ACCEPT` on a client-side firewall does not explain the timeout. Check:

1. Did the server capture see SYN and send SYN-ACK?
2. Which gateway does the server's route to the **post-SNAT source IP** select?
3. Does the firewall handling the reply hold matching state/NAT mappings?
4. Are there `DROP`/`INVALID` logs for that 5-tuple?
5. Did the client receive SYN-ACK or an ICMP reject?

**Never** add broad inbound allow rules to work around a return-path failure before proving the cause.

## 16. Separating Kernel Rules from the Daemon Managing Desired State

### 16.1. Runtime and Persistent Are Separate Questions

A rule may be:

- Entered temporarily via CLI.
- Loaded by a service/unit at boot.
- Present in `firewalld` runtime yet **absent from permanent**.
- Created dynamically by a container runtime/CNI when a container/Pod starts.
- Periodically reconciled by automation/agents.
- Left lingering in the kernel after its managing service stopped.
- Present only in another host or namespace.

Therefore:

> "The rule exists in the kernel" does not mean "you found its owner and persistent configuration source."

### 16.2. Policy Source Identification Table

| Clue | What It May Suggest | What Must Be Verified |
|---|---|---|
| `firewall-cmd --state` active, zones/rich rules configured | `firewalld` manages those rules | Compare effective nft rules and zone mappings |
| `ufw status verbose` active | UFW manages the UFW rule set | Check backend, custom rules, and other layers |
| `nftables.service` active | Rules loaded via service/config | Compare runtime ruleset with owner-confirmed config |
| Chains named after runtime/container | Created by container/network tool | Verify runtime version, network mode, and owner |
| `kubectl get networkpolicy` lists policies | Cluster holds desired policy objects | Actual CNI implementation/flow logs |
| eBPF programs attached to NIC/Pod path | Datapath exists outside regular iptables | CNI/network owner, policy maps/counters |
| Only `iptables-legacy` has DROP | Legacy rules may still enforce | Verify packet path/backend coexistence |
| No active manager service | Manual rules, cloud layer, or stopped daemon | Never assume empty rules; inspect kernel and platform |

Never infer management ownership from **chain names alone**, as names can collide, shift across versions, or be created manually.

### 16.3. Why "Fixing with `nft add rule`" Gets Overwritten

If `firewalld`, CNI, or automation owns the ruleset, manually added rules can:

- Vanish on reload/reconciliation.
- Miss other replicas or nodes.
- Conflict with policies in configuration management.
- Land at unintended hook priorities.
- Provide only a temporary patch that causes config drift and audit gaps.

The durable path is **fixing the proper management source**, rolling out through change control, and verifying effective rules and packet outcomes afterward. In a diagnostic role, **never alter the environment directly**.

## 17. Cloud Firewalls, Appliances, and Off-Host Layers

A VM running nftables may also sit behind:

- Cloud security groups / firewall rules.
- Subnet network ACLs.
- Hypervisor / vSwitch distributed firewalls.
- On-prem firewall/router ACLs.
- Load balancer listeners/policies.
- WAF or API gateways at the HTTP layer.

Example: local `nft INPUT` accepts, yet a cloud security group blocks TCP/443 from the source prefix. SYN **never reaches the VM**. Local nft counters cannot prove a cloud rule blocked it without cloud flow logs or boundary captures.

Conversely, a WAF returning **HTTP 403** proves the client reached an HTTP response from that component; you cannot claim that exact TCP connection's "SYN was silently dropped by nft INPUT" unless separate attempts/hops are involved.

### 17.1. Distinguishing Response Types

| Client Observes | Initial Interpretation | Next Step |
|---|---|---|
| TCP connect timeout | Handshake never completed | Two-sided SYN/SYN-ACK, routes, ACLs, state, captures |
| TCP RST after SYN | Endpoint or middlebox actively reset | Locate RST origin with two capture points |
| ICMP unreachable/prohibited | Intermediate or target sent control error | Type/code/source, quoted packet, policy |
| TLS handshake/cert error | TCP succeeded; TLS failed | Client TLS logs, SNI, chain, mTLS, ALPN |
| HTTP 403 | HTTP-level policy/app response | WAF/ingress/request ID, not just nft |
| HTTP 502/504 | Gateway returned HTTP error | Upstream TCP/TLS/HTTP leg/backend |
| gRPC `UNAVAILABLE` | gRPC/transport error per context | Headers/trailers/stream/deadline and proxy logs |

Never collapse errors at every layer into "the Linux firewall closed the port." Each finding must match **the actual stage reached**.

## 18. Quick Check: Why Can an Empty `nft list ruleset` Still Block Traffic?

If `nft list ruleset` is empty, at least these possibilities remain:

1. `iptables-legacy` holds active rules.
2. CNI/eBPF/tc/XDP/hardware offload processes packets outside `nf_tables`.
3. Linux policy routing/`rp_filter`/neighbor/forwarding drops packets before delivery.
4. Cloud SGs/NACLs, firewall appliances, or hypervisors block before the host.
5. Traffic runs inside another host namespace or Pod/container datapath.
6. The process isn't sending where expected: DNS/HTTP proxy/sidecar/connection pool.
7. The backend service isn't listening or its return route is broken.
8. Captures used the wrong interface, filter, IP family, or time window.

**Never report "nft is empty" as "the host has no firewall or all paths are open."** It is evidence solely about **one ruleset in one network namespace**.

## 19. Twelve-Step Read-Only Diagnostic Workflow

### Step 1 — Pin Down Symptom and Affected Flow

Record process/host/Pod/namespace, hostname, IP family, TCP/UDP port, timestamp, verbatim client error, request/attempt ID, and blast radius. E.g., "Pod A TCP SYN to `10.30.0.20:8443` times out" beats "service has no network."

### Step 2 — Verify the Real TCP Endpoint

Is there a forward proxy/sidecar/LB? Did DNS return A or AAAA? Is the socket reused or opening a fresh SYN? Check `ss`, verbose client logs, request IDs, and process routes rather than assuming URL hostname equals TCP destination.

### Step 3 — Verify Network Namespace

Is this host-local, forwarded across a node, or originating in a Pod netns? If host `iptables -S` is empty, are you sure that is the namespace holding the datapath?

### Step 4 — Verify Forward and Return Paths

Inspect `ip route`/`ip rule`, source address, interface/VRF, NAT mapping, and server return route to the post-SNAT source. Sketch the full topology including cloud/firewall/LB/CNI.

### Step 5 — Inventory Frontends and Managers

Run `iptables -V`/`ip6tables -V`, `nft --version`, and check firewalld/UFW/service status and runtime owners. Never change `alternatives` or restart daemons just to probe.

### Step 6 — Collect Effective Rules from Matching Backends

Read `nft -a list ruleset`, nft-compatible iptables, and legacy iptables where present; separate `ip`/`ip6`/`inet`/`bridge`/`netdev`, NAT/filter tables, base chains, and hook priorities.

### Step 7 — Identify Chains and Conditions Hit by the Packet

Local `INPUT`, `FORWARD`, or `OUTPUT`? Any DNAT/SNAT? How do source/port/zone/interface/`ct state` match? Are sets/maps, chain jumps, or policy drops present? Check subsequent hooks rather than stopping at the first `ACCEPT`.

### Step 8 — Inspect Layers Invisible to Netfilter Views

Docker/Kubernetes CNI/eBPF, IPVS, tc/XDP, hardware offloads, cloud security groups, hypervisors, and off-host firewalls. Ask owners or use platform observability; never treat `nft` output as the entire world.

### Step 9 — Take Two Small Boundary Captures

Capture before/after the suspected boundary, matching the exact tuple at each side (with NAT translation), over the same time window, and record capture drops. Avoid capturing full multi-tenant payloads unnecessarily.

### Step 10 — Correlate Counters, Logs, Traces, and State

Check counter deltas, `DROP`/`REJECT` logs matching the 5-tuple, `conntrack -L/-S`, and `nft trace` **if already enabled**. Absent logs do not prove allow; aggregate counters do not prove a single flow matched.

### Step 11 — Falsify Hypotheses

Example: "`nft inet forward` default drop blocks SYN to Pod." Prediction: ingress sees SYN, egress doesn't, policy/counter matches the flow, Pod misses SYN. If the Pod actually sees SYN and emits SYN-ACK, the outbound block hypothesis is refuted; investigate the return path.

### Step 12 — Hand Off Proposed Changes to the Right Owner

If `firewalld` owns it, propose zone/policy updates via `firewalld` workflows; if CNI `NetworkPolicy`, route to the cluster team; if legacy rules, route to legacy owners; if cloud SG, route to cloud owners. Include scope, approval, rollback, and before/after tests, avoiding broad firewall openings.

## 20. Eight Practical Scenarios with Solutions

### Scenario A — iptables Uses nft, Operator Inspects Legacy

**Symptom:** `iptables -V` prints `(nf_tables)`. `iptables -L INPUT` shows `ACCEPT`, yet `iptables-legacy -S` has a legacy `FORWARD DROP`. Container egress times out.

**Reasoning:** Both backends may hold rules simultaneously, and container traffic traverses `FORWARD`. Do not blame the legacy rule purely because it exists; verify the real path/tuple and egress PCAP/logs/counters.

**Verification:** Read both `iptables-nft`/`legacy`, native `nft`, routes/interfaces, `FORWARD` counter deltas, and two-sided captures. If the legacy `DROP` is confirmed matching the flow, remediate through the legacy migration owner rather than inserting an `nft ACCEPT` and assuming it wins.

### Scenario B — firewalld Active, Wrong Zone for Interface

**Symptom:** Server runs `firewalld`; `firewall-cmd --list-all` shows `8443/tcp` in zone `internal`. Clients targeting `8443` time out when packets arrive on `ens160` in zone `public`.

**Analysis:** Port rules in one zone do not apply to other interfaces. Check active zones/source bindings and effective nft/iptables rules. Also confirm the server listens on `8443` and return routing works.

**Verification:** Run `firewall-cmd --get-active-zones`, `--list-all-zones`, `ss -ltnp`, `nft` ruleset, and ingress captures. If `public` drop logs match the flow, engage the zone/policy owner.

### Scenario C — UFW Inactive Yet Container Still Blocked

**Symptom:** `ufw status` is `inactive`. Pod/container fails to reach DB, while the host enforces a CNI eBPF policy or cloud SG.

**Analysis:** UFW is merely one policy manager; `inactive` does not prove absence of other security layers. Check CNI flow logs, policy selectors, node egress, post-NAT source IPs, and SG/NACL evidence.

**Conclusion:** "UFW is inactive" is just an inventory observation, not proof that "the host permits traffic." Never run `ufw enable` or edit iptables blindly.

### Scenario D — nft FORWARD ACCEPT Yet Another Base Chain Drops

**Symptom:** An nft `inet filter forward` chain has an allow rule for TCP 443, while another component's chain on the `forward` hook at another priority has `policy drop`. Client times out.

**Analysis:** `ACCEPT` in one base chain does not bypass other base chains. List **all chains on the hook/path** and their priorities, then trace which chain the packet hits.

**Verification:** Inspect `nft -a list ruleset`, counters/logs/traces if active, and pre/post PCAPs. Never delete an unfamiliar base chain as "redundant"; identify its owner first.

### Scenario E — IPv4 Works, IPv6 Blocked

**Symptom:** `curl -4` to the API returns HTTP 200; `curl -6` never finishes TCP connect. IPv4 iptables has an allow rule.

**Analysis:** IPv4 `iptables`/`ip` rules do not permit IPv6. Inspect `ip6tables`, `nft ip6/inet`, IPv6 routes/RA/NDP, IPv6 cloud SGs/listeners, and source addresses.

**Verification:** Capture IPv6 SYN/SYN-ACK, run `ip -6 route get`, and check IPv6 policies and LB listeners. Do not delete AAAA records as a first fix without understanding IPv6-only clients.

### Scenario F — NAT Mapping Skews Firewall Capture Filter

**Symptom:** Client `10.10.1.15:51500` opens TCP 443; outside capture shows `198.51.100.25:62011`. The investigator filters WAN captures by `ip saddr 10.10.1.15` and sees nothing.

**Analysis:** Source was SNATed; missing packets under the wrong filter do not mean firewall drop. Obtain original/reply tuples from `conntrack` and know where NAT runs.

**Verification:** Read NAT rules/mappings, capture inside and outside with matching filters, and check counters in the same window. If outside shows SYN and server receives SYN, rule out an outbound drop.

### Scenario G — DROP in eBPF Before nft FORWARD

**Symptom:** `nft list ruleset` and `iptables -S` show no relevant `DROP`. CNI flow logs show `EGRESS DENY` for Pod A; node uplink shows no SYN.

**Analysis:** Pod policy ran in the CNI eBPF/tc path before packets reached the expected host netfilter egress chain. Correlate Pod IP/namespace/labels, CNI policy source, timestamps, and Pod/veth captures.

**Conclusion:** When flow logs, CNI counters, and captures align, engage the Kubernetes `NetworkPolicy`/CNI owner rather than editing `nft` without basis.

### Scenario H — Outbound ALLOW Log, Return ACK Dropped by Another Firewall

**Symptom:** Firewall A logs `allow` for SYN; server receives SYN and sends SYN-ACK. Client only retransmits SYN. Firewall B on the return path logs conntrack `INVALID`/drop.

**Analysis:** An allow rule on A does not cover firewall B or the return path. Inspect server→post-SNAT source routing, session state ownership, and FW-B policy. Asymmetry is not always broken, yet stateful inspection lacking state drops replies.

**Conclusion:** Return-path failure is evidenced when logs/PCAPs match the exact flow; do not respond by opening TCP/443 broadly on A.

## 21. Evidence-Based Quick Decision Table

| Available Evidence | Cannot Yet Infer | Valuable Next Check |
|---|---|---|
| `iptables -L INPUT` empty | No firewall exists | `FORWARD`/`OUTPUT`, `nat`, nft/legacy, namespaces |
| `iptables -V (nf_tables)` | No legacy rules exist | `iptables-legacy -S` if available, effective path |
| `nft list ruleset` empty | No host/off-host blocks | Legacy, CNI eBPF, routes, cloud, TCP listener |
| `firewalld` active | Every packet filtered by `firewalld` | Zone mapping, runtime rules, and nft backend |
| UFW inactive | All host traffic permitted | Other managers/kernel/cloud datapaths |
| nft `ACCEPT` rule matched | End-to-end connectivity works | Other base chains, egress PCAP, return path |
| nft/iptables `LOG` event | Packet was dropped | Check action/verdict and rule order |
| `DROP` counter rose | Failing flow caused it | Match 5-tuple/time, isolate via logs/PCAP |
| No `DROP` logs seen | Flow definitely allowed | Log config, sampling, default policy drop, path |
| Ingress PCAP has SYN, egress none | Specific rule dropped it | Route, NAT, offload, interface, state, logs |
| Backend got SYN, sent SYN-ACK | Return path is healthy | Return route, FW-B, NAT state, client PCAP |
| Client gets HTTP 403/502 | Client TCP SYN silently dropped | WAF/LB/upstream/app leg |
| Pod fails, host node succeeds | Host firewall is wrong | Pod netns, CNI/`NetworkPolicy`, SNAT, egress |
| Rule vanishes after reload | Firewall ignores rules | Source manager, runtime/permanent/reconcile |

## 22. Layer-Accurate Incident Report Template

All addresses/names/times below are illustrative:

```text
INCIDENT ID          : LINUX-FW-DEMO-005
Service              : orders-api -> backend tcp/8443
Time                 : 2026-12-08 09:10–09:25 ICT (UTC+07:00)
Symptom              : Pod orders-api connection timeout
Client/source        : 10.42.1.15:51500, Pod netns on node-A
Destination          : 10.30.0.20:8443, TCP/IPv4
Actual route         : Pod veth -> node-A FORWARD -> egress gateway
Proxy/SNAT           : SNAT active, translated tuple recorded in session mapping
Local tool versions  : iptables v1.8.x (nf_tables), nft 1.x (fill actuals)
Policy managers      : CNI eBPF policy + host firewalld (verified)
Host nft inventory   : No matching deny in forwarded chain
CNI flow observation : EGRESS DENY, policy demo-np-17, matching tuple/time
Pod capture          : SYN leaves Pod eth0
Node egress capture  : No matching SYN, filter verified
Capture limitations  : BPF hardware drop counters unavailable; noted as unknown
FW/NAT state         : No NAT mapping created for CNI-denied flow
Observed             : CNI logged deny for flow; SYN exited Pod, missed node egress
Inferred             : Blocked in CNI datapath prior to host egress
Unknown              : Which rule selector was misdeployed against design?
Responsible owner    : Cluster networking / NetworkPolicy manager
Proposed next step   : Audit selector/policy desired state and deployment
Not performed        : Did not flush netfilter/conntrack or disable CNI/firewalld
After-fix proof      : SYN crosses node egress, reply reaches Pod, app TLS/HTTP OK
PCAP/privacy         : Short metadata only, stored under ACL/retention policy
```

### 22.1. Owner Handoff Checklist

```text
Please verify:
- Actual endpoint/flow and request ID, timestamp + timezone
- Host vs. Pod namespace, ingress/egress interfaces, IPv4/IPv6
- iptables -V / ip6tables -V, nft ruleset, and legacy rules if any
- Firewall manager and desired-state configuration source
- Hook/chain/family/priority, NAT, and conntrack state
- Decision/action logs and per-flow counter deltas
- Synchronized two-point captures, capture drops, NAT mapping
- Return path and firewall state ownership
- Change approval, rollback, and end-to-end verification
```

### 22.2. Three Levels of Conclusion

- **Observed:** "`nft -a list ruleset` shows forward base chain policy drop, and ingress PCAP shows SYN."
- **Inferred:** "The flow may be hitting forward policy drop; rule counters/logs are not specific enough yet and not all egress interfaces were checked."
- **Confirmed:** "Explicit `DROP` log matches the packet/flow, chain, and hook; valid two-sided PCAPs show no matching egress packet." Use this level only after ruling out capture/NAT/routing artifacts.

## 23. Very Common Investigation Mistakes

- **"Have iptables so no need to read nft."** `iptables-nft` or native `nft` rules may exist separately.
- **"`nft list ruleset` is the entire firewall across all layers."** Misses eBPF/hardware/cloud rules and legacy.
- **"`iptables -L INPUT` is empty so firewall doesn't block."** Packets can hit `FORWARD`, `OUTPUT`, `netdev`/`bridge`, or off-host layers.
- **"`firewalld` is an isolated firewall engine."** `firewalld` programs underlying backends; inspect the effective datapath.
- **"UFW inactive = everything allowed."** Other managers/kernel/cloud layers can still drop traffic.
- **"`iptables-nft -S` displays every nft rule."** Native nft constructs may not translate cleanly to iptables syntax.
- **"Legacy and nft cannot coexist."** They can coexist and conflict.
- **"ACCEPT in this chain means all hooks accept."** Verify all base chains, priorities, and layers.
- **"Grepping for DROP is enough."** Default `policy drop` or verdict maps/sets can drop silently.
- **"A log entry is a DROP decision."** `log` is not necessarily a terminating verdict.
- **"NAT counter equals bytes per packet."** Stateful NAT mapping evaluation differs from filter counters.
- **"Checked IPv4 so IPv6 is safe too."** Family `ip` differs from `ip6`, and `inet` requires matching expressions.
- **"One zone allows 443 so every interface allows 443."** Active zone/assigned source/interface bindings matter.
- **"Saved ruleset on disk must be active."** Runtime and persistent/desired state can diverge.
- **"Manual nft edits will persist."** Daemons/CNIs/automation can reconcile them away.
- **"Pod eth0 equals host eth0."** Different network namespaces and veth datapaths.
- **"`ip netns list` empty means zero container namespaces."** Runtime netns may be unnamed.
- **"CNI NetworkPolicy always uses iptables."** CNIs can use eBPF/tc/XDP.
- **"Host has iptables rules so Pods must traverse them."** Check direct routing/offload/namespaces/paths.
- **"No DROP logs means no DROPs."** Logging may be off, sampled, or rate-limited, or drops occurred off-host.
- **"`nft monitor trace` empty means packets didn't arrive."** Requires `nftrace` set beforehand.
- **"Total rule counters rose so my client matched."** Many flows can increment the same counter.
- **"Ingress had SYN, egress didn't, so rule definitely dropped it."** Routing, NAT, wrong capture, or offload can hide egress.
- **"Server sent SYN-ACK so client definitely received it."** Return path/stateful FW can drop replies.
- **"HTTP 403 means iptables DROP."** HTTP-layer response differs from silent TCP drops.
- **"TCP connect succeeded so HTTPS/gRPC works."** Still check TLS, HTTP status, and gRPC trailers.
- **"Disable firewall to verify quickly."** Risks outages/exposures and destroys evidence.
- **"Edit multiple policy managers simultaneously."** Destroys attribution and causes drift.
- **"Attach full rulesets/logs/PCAPs publicly."** Leaks IPs, topology, secrets, and customer data.

## 24. Self-Assessment Exercises

### Exercise 1 — Which Backend Does iptables Use?

`iptables -V` prints `iptables v1.8.x (nf_tables)`. What does this mean, and is it enough to conclude no legacy rules exist?

**Answer:** That `iptables` invocation uses the `nf_tables` backend. It is not enough to prove the legacy backend is empty; if supported in the environment, inspect `iptables-legacy` separately alongside the effective packet path.

### Exercise 2 — INPUT ACCEPT Yet Container TCP Times Out

Host `iptables -L INPUT` shows policy `ACCEPT`, yet Pod→backend TCP times out. Which chains/layers may need checking and why?

**Answer:** Possibly `FORWARD`, CNI eBPF/tc, host/Pod network namespaces, NAT/overlays, and return paths, because transit flows are forwarded rather than host-local `INPUT`. `INPUT` does not cover all traffic.

### Exercise 3 — Is nft accept Final?

An nft base chain on the `forward` hook has an `accept` rule, yet another chain on the same hook at a later priority has `policy drop`. Are packets guaranteed to reach the server?

**Answer:** Not yet. `ACCEPT` in one base chain does not bypass subsequent base chains/hooks/layers. Verify hook order, rule matches, and per-flow PCAPs/counters/logs.

### Exercise 4 — firewalld Runtime vs. Permanent

`firewall-cmd --list-all` shows `8443/tcp` allowed, while `firewall-cmd --permanent --list-all` omits it. What could happen after reload?

**Answer:** Runtime and permanent differ; a runtime-only rule can disappear upon reload under `firewalld` semantics. Do not reload to "test"; document the mismatch and propose syncing desired config via the owner/change process.

### Exercise 5 — Does UFW Inactive Mean Firewall Totally Off?

Host returns `Status: inactive` from `ufw status`; can you conclude there is no network blocking on the host/cluster?

**Answer:** No. Native nftables/iptables, CNI eBPF/tc/XDP, cloud SGs/NACLs, hypervisors, and routing/conntrack can still block or drop packets. UFW is only one manager.

### Exercise 6 — Counter Rises Yet Not Same Flow

An nft deny counter increases by 20 packets while you test one request. Can you assert your request was dropped by that rule?

**Answer:** Not yet. Multiple flows can hit that counter. Confirm via timestamps, 5-tuple, NAT/namespace, flow logs or isolated test, and before/after PCAPs; watch for counter resets/reloads.

### Exercise 7 — Log Exists Without Drop?

An iptables `-j LOG` rule logs TCP 443, and the next rule is `-j ACCEPT`. Should that log be called a deny event?

**Answer:** No. `LOG` is usually non-terminating and the packet may be accepted next. Verify chain order/verdict and packet egress.

### Exercise 8 — No TRACE Seen

You run `nft monitor trace` for 30 seconds and see zero lines. Does that prove packets never reached netfilter?

**Answer:** No. Trace only shows packets tagged with `nftrace` by active rules; `monitor` does not turn tracing on. Check logs/counters/PCAPs or request scoped approval to instrument if truly required.

### Exercise 9 — Legacy Has Rules Hidden from nft

`nft list ruleset` shows no `DROP`, yet `iptables-legacy -S` has `FORWARD DROP`. What should you do?

**Answer:** Confirm the real packet traverses `FORWARD` through the legacy hook/chain, matches the tuple, and increments counters/logs, then review owner/migration state; never add native `nft` rules to bypass it without knowing hook order.

### Exercise 10 — IPv6 Fails Separately

HTTPS over IPv4 works; IPv6 SYN times out. Can IPv4 `iptables -S` prove the firewall allows IPv6?

**Answer:** No. Check `ip6tables`, `nft ip6/inet` rules, IPv6 routes/RA/NDP, cloud SGs, and listeners. An IPv4 rule does not allow IPv6.

### Exercise 11 — Source IP After SNAT

Client has IP `10.10.1.15`, yet outside firewall capture shows `198.51.100.25`. Why might an outside filter for source `10.10.1.15` return empty?

**Answer:** SNAT translates IP/port at the NAT boundary. Obtain original/translated tuples from conntrack, apply matching BPF filters on each side, and record timestamps.

### Exercise 12 — NetworkPolicy Exists Without iptables Rules

Cluster has a Kubernetes `NetworkPolicy` deny; node `iptables -S` shows no matching rule. Can you dismiss the `NetworkPolicy`?

**Answer:** No. The CNI may use eBPF/tc/XDP or its own enforcement engine. Check CNI observability/policy implementation, Pod namespace/selectors, and the live packet path.

### Exercise 13 — Zero Logs Yet Timeout

Client TCP times out; firewall shows zero `DENY` logs. Can you confirm the firewall allows it?

**Answer:** No. Logging may be disabled, sampled, or silent default drop; packets may also drop upstream. Compare two-sided captures, counters/traces if available, routes, and owners.

### Exercise 14 — Return Path Hits Wrong Firewall

FW-A allows SYN to server; server sends SYN-ACK via FW-B. FW-B logs `INVALID`/drop. What should you suspect?

**Answer:** Stateful session/NAT ownership and asymmetric return routing. Verify flow tuples, server→translated source routing, FW-A/B conntrack states, and bidirectional captures; never open all inbound ports on FW-A.

### Exercise 15 — nft Service Inactive Yet Rules Present

`systemctl is-active nftables` returns `inactive`, while `nft -a list ruleset` still displays rules. Is that possible?

**Answer:** Yes. Kernel rulesets can be loaded by another tool/daemon or remain resident after the service stops depending on context. Never treat service status as the sole truth of active filtering.

### Exercise 16 — Separating Firewall Errors from TLS Errors

Client finishes TCP, sends `ClientHello`, then fails with certificate hostname mismatch. Should you edit iptables rules to fix this?

**Answer:** No. The TCP path already reached the TLS endpoint; the fault lies in hostname/SNI/certificate chain validation or endpoint selection. Investigate TLS/client/proxy first rather than opening firewalls.

### Exercise 17 — Missing Return Route

Server lacks a route back to the translated source IP. `nft forward` has an accept rule, yet the client times out. Can the nft rule be blamed?

**Answer:** Not yet. A broken return route is a much stronger hypothesis if the server emits SYN-ACK and lacks a valid return path. Inspect routes/neighbors on both sides and PCAPs rather than assuming `ACCEPT` ensures replies.

### Exercise 18 — Directly Patching firewalld Rules

In production, you manually run `nft accept` to fix a flow, and a `firewalld` reload wipes it out. What process needs fixing?

**Answer:** Identify `firewalld` as the policy owner, apply desired runtime/permanent configuration through approved change workflows, verify zone/policy/priority, and handle rollout/rollback. Avoid out-of-band manual patches that cause configuration drift.

---

**Conclusion:** To **cross-check nftables or iptables against the actual system managing the firewall**, follow the chain **affected flow → host/Pod namespace → actual route and hook → iptables/nft frontend/backend → policy manager/desired state → effective rules by family/priority/chain → NAT/conntrack → eBPF/cloud/external layers → bidirectional packet captures and logs → falsifiable conclusion**. An empty `iptables -L` table, a single `ACCEPT` rule, or a service status does not prove end-to-end connectivity. Fixing the right owner, layer, and root cause is safe troubleshooting; **never alter configurations by guesswork**.
