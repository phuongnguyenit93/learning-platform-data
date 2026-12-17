# Distinguishing Static Configuration from Network-Manager-Generated Configuration

When a machine has address `10.30.5.24/24`, gateway `10.30.5.1`, and DNS `10.30.0.53`, we **do not yet know** who created that configuration. A technician may have entered it manually; DHCP may have supplied parameters; NetworkManager or systemd-networkd may have applied a profile; cloud-init may have generated a profile at boot; or a centralized management tool may rewrite the profile after every boot. If you glance at `ip addr` and conclude "this IP is statically configured," troubleshooting easily targets the wrong source and gets overwritten by another agent.

This lesson belongs to the **IP Configuration** chapter of `NETWORK_TROUBLESHOOTING`. We learn how to identify **address provenance, the configuration manager, effective runtime config, and behavior across reconnect/reboot**. This fits into the diagnostic workflow from symptoms to blast radius, DNS, IP, routing, TCP, TLS, and HTTP; the goal is to cross-check real data instead of changing addresses, gateways, or DNS by guesswork.

After this lesson, you will be able to:

- Distinguish manually configured IPs, DHCP/DHCP reservations, IPv6 SLAAC, DHCPv6, and link-local addresses.
- Separate **how an address is obtained** from **which tool applies it** and **which source generates the configuration**.
- Inspect effective configuration and persistence across reboots on Linux, Windows, and macOS.
- Locate the exact profile, lease, route, DNS, and overwriting agent without editing config "to try your luck."
- Write evidence-based conclusions, design discriminating tests, and verify after approved changes.

> All addresses, hostnames, interface names, and logs below are examples. `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` are reserved for documentation; `10.30.0.0/16` is purely a hypothetical private network. Only read data and test traffic within your authorized operational scope.

## 1. Three Independent Questions: How Is It Assigned, Who Applies It, Who Owns It?

### 1.1. Axis A — Method of Network Parameter Assignment

**Static configuration in the assignment-method sense**: address/prefix (and optionally gateway, DNS) are explicitly declared in system config. This can be done by a human **or by automation**.

**Dynamic configuration via protocol**: the device receives one or more parameters through DHCPv4, DHCPv6, or IPv6 Router Advertisement/SLAAC. Each mechanism has its own scope. A DHCP reservation may ensure a machine always receives the same IPv4, yet the machine still uses **DHCP**, not a manually entered local IP.

**Local self-assignment**: the machine can self-create IPv6 link-local `fe80::/10`; systems can fall back to IPv4 link-local `169.254.0.0/16` when no normal IPv4 is available. These addresses do not prove a valid lease or an Internet path.

### 1.2. Axis B — Component Applying the Configuration

The same `static` or `DHCP` method can be managed by:

- **Linux:** NetworkManager, systemd-networkd, ifupdown/ifcfg depending on distro, container/network namespace tools.
- **Windows:** TCP/IP stack and adapter settings, PowerShell/netsh/GUI, and organizational endpoint management agents.
- **macOS:** OS network services, system/MDM/VPN profiles, or management tools.
- **Virtual/cloud environments:** cloud-init, image provisioning, metadata network config, startup scripts, hypervisors, or network controllers.
- **Automation:** configuration management tools or policies that generate or re-enforce profiles for the tools above.

The key is finding the **manager of the exact interface**, not merely checking whether NetworkManager is installed. A host might run NetworkManager for Wi-Fi, systemd-networkd for another NIC, and CNI for container interfaces.

### 1.3. Axis C — Source of Truth and Lifecycle

Distinguish at least four layers:

1. **Intended design:** approved address, prefix, gateway, resolvers, and policies in network management/IPAM, cloud config, or deployment systems.
2. **Declared configuration:** profiles, files, or policies read by the management tool, authored by humans or software.
3. **Effective runtime state:** IPs, routes, DNS, policy routing, and sockets **currently used** by the kernel/OS.
4. **Provisioning state/events:** DHCP leases, RAs, configuration-apply logs, change events, provisioning/MDM history.

An address existing in the kernel does not tell you which file it came from, whether it will survive tomorrow, or whether it matches the design.

| Case | Address Assignment Method | Applying Component | Source Creating/Maintaining Config |
|---|---|---|---|
| Technician enters `192.0.2.20/24` in a NetworkManager profile | Static/manual | NetworkManager | Profile created by technician |
| NetworkManager sets `ipv4.method auto` and gets `192.0.2.20` | DHCPv4 | NetworkManager + built-in DHCP client | Profile chooses DHCP; server grants lease |
| DHCP server holds a reservation for laptop MAC/ID | DHCPv4, usually returns same IP | DHCP client/OS | Reservation on DHCP server |
| cloud-init generates a file declaring fixed addresses | Static address assignment | networkd/NetworkManager or other renderer | Metadata/cloud-init; file on disk may be regenerated |
| IPv6 machine gets prefix from RA and self-generates global IP | SLAAC | IPv6 stack/manager | Router Advertisement; OS policy |
| Technician runs a command adding an IP temporarily to kernel | Ephemeral runtime static | CLI tool and kernel | Temporary command; may vanish when interface/manager reloads |

**Core conceptual takeaway:** "Static or dynamic IP?" and "created by a network manager vs entered by a human?" are **two separate questions**. A machine can easily use a **static address generated by an automated management system**, or use **DHCP enabled manually by a human**.

## 2. What Must Be Observed Before Concluding

An interface must be described by a **set of parameters**, not just an IP address:

| Item | Verification Question | Impact When Wrong |
|---|---|---|
| Interface/namespace | Is this the exact NIC, VLAN, Wi-Fi, VPN, or container namespace in use? | Reading configuration from the wrong interface |
| IP, prefix | Which addresses, IPv4/IPv6, prefix length? Multiple addresses? | Wrong network, duplicate IP, wrong source address chosen |
| Default gateway | Which default routes exist and on which interfaces? Which metric/policy selects them? | Unreachable off-subnet networks even while same-subnet LAN works |
| Specific routes | Are there routes more specific than default for service networks/VPNs? | Failure on one subnet only or traffic taking wrong tunnel |
| DNS resolvers | Where does the effective resolver list come from, how is split DNS applied? | IP connects while domain names fail or return wrong IPs |
| Lease/RA | Is there a valid DHCP lease, server ID, RA prefix/router, and lifetime? | IP changes on renew, routes/DNS change after reconnect |
| Profile/manager | Which tool manages the interface and which profile is active? | Editing a file that isn't the real control source |
| Provisioning/policy | Does cloud-init, MDM, NetworkManager dispatcher, or central config overwrite it? | Changes disappear after reboot or policy sync |

**Do not deduce provenance solely from runtime state.** For example, Linux `ip addr` may show the `dynamic` flag and lease lifetimes, yet flag/lifetime semantics depend on how the kernel and manager installed the address. `valid_lft forever` also does not prove a human configured it statically. To be sure, inspect the manager, profile, and related lease/RA/logs.

## 3. IPv4: Static, DHCP, Reservation, and Fallback

### 3.1. Static IPv4

A manual address configuration may contain:

```text
Address:  192.0.2.20
Prefix:   /24  (= subnet mask 255.255.255.0)
Gateway:  192.0.2.1
DNS:      192.0.2.53
```

Meaning: address/prefix defines the directly attached network; gateway reaches networks not matching more specific routes; DNS resolves names. **Not every static address needs a default gateway or DNS**: isolated storage/management interfaces may use only direct routes. Never add a gateway simply because an interface lacks one.

With `192.0.2.20/24`, the directly attached network is `192.0.2.0/24`. To reach `203.0.113.10`, the system needs an appropriate route, usually via the gateway. However, if a dedicated route or VPN exists, the default gateway may not be used.

### 3.2. DHCPv4

DHCPv4 can supply address, subnet mask, default gateway (Option 3), DNS (Option 6), lease duration, and many other options. The exchange is commonly summarized as:

```text
Client                 DHCP server / relay
  |---- DISCOVER ------------>|
  |<------------ OFFER -------|
  |---- REQUEST ------------->|
  |<------------ ACK ---------|
  |          active lease     |
  |---- REQUEST (renew) ----->|  (varies by path and state)
  |<------------ ACK ---------|
```

This is a typical diagram; **not every DHCP interaction includes all four steps**. Renewals or reboots follow different states and paths, and a DHCP relay may sit between client and server. Merely seeing "DHCP Enabled" in the OS does not prove an ACK arrived during the incident window.

**DHCP reservation:** the server has a policy issuing the same address to a client based on identity. The client still uses DHCP, normally with a lease and renewal cycle. If the server updates the reservation or the client's identifier changes, the received address can change.

### 3.3. Failed DHCP and Link-Local Addresses

When no suitable IPv4 config is received, some OSes self-assign `169.254.x.x/16` (APIPA/IPv4 link-local). That means the machine has an address for link-local communication, **not** a route to public services. Inspect the DHCP exchange, VLAN, relay, firewall, Wi-Fi, and leases; never "slap on a static IP" to paper over a DHCP outage, as that risks IP conflicts or subnet mismatches.

Example distinctions:

- **Machine A:** `192.0.2.20/24` via manual profile, no lease.
- **Machine B:** `192.0.2.20/24` via DHCP reservation, 12-hour lease.
- **Machine C:** `169.254.24.30/16` after DHCP failure.

All three have an IP in the runtime table. **Looking at the IP value alone is insufficient** to know its origin or reachability.

## 4. IPv6: SLAAC, Router Advertisement, DHCPv6, and Manual Addresses

IPv6 often has multiple simultaneous configuration sources. An interface usually carries link-local `fe80::/10`; it can also hold global/ULA addresses, temporary/privacy addresses, and addresses configured by administrators or DHCPv6.

### 4.1. RA and SLAAC

Routers send **Router Advertisements (RA)** containing information such as prefixes/on-link flags, Router Lifetime, and flags. When a prefix permits autonomous address configuration, clients can use **SLAAC** to form addresses from the prefix and an interface identifier per OS policy.

RA is also typically the source of the **default router**. In standard IPv6 architecture, DHCPv6 **does not provide a default gateway** like DHCPv4 Option 3; the default router is learned primarily from RA or static config. DHCPv6 and SLAAC can operate together depending on M/O flags, client behavior, and network policy.

### 4.2. DHCPv6

DHCPv6 can supply addresses or configuration info like DNS depending on mode and client support. Not all OSes/clients implement stateful DHCPv6 identically. On the same interface, one address may come from SLAAC, another from DHCPv6, and DNS from RA RDNSS, DHCPv6, or local settings.

### 4.3. Static IPv6 Does Not Mean Ignoring RA

A manually assigned IPv6 address such as `2001:db8:10::20/64` may coexist with a default route learned from RA and DNS from DHCPv6/RA. Therefore during investigation, record the **source of each component** (address, route, DNS), rather than labeling the entire interface "static" or "auto."

Useful signals:

- Has `fe80::...` but no global/ULA address: check the design and RA/DHCPv6; do not assume IPv6 Internet must work.
- Has multiple global IPv6 addresses, some with finite lifetimes: may be SLAAC, DHCPv6, or privacy extensions; check logs/manager.
- IPv4 connects, IPv6 times out: check address selection, IPv6 route/RA, firewall, and DNS AAAA before changing IPv4.

## 5. Configuration Generation Chain on Linux

### 5.1. Separating Declarative Profiles from Effective Configuration

A common configuration chain:

```text
Design / IPAM / Cloud metadata / Automation
                         |
                 Source file or profile
                         |
             cloud-init / netplan (if present)
                         |
         renderer: NetworkManager / systemd-networkd
                         |
          DHCP client / RA / manual addresses
                         |
              Kernel IPs, routing table
                         |
            DNS resolver / applications / VPN
```

Not every Linux host uses all of these layers; the diagram depicts possibilities. `netplan` is usually a declarative layer generating config for a renderer, not directly managing DHCP leases itself. `cloud-init` may generate files at provisioning time; a configuration management tool may rewrite them later.

**Three levels to check independently:**

1. What IPs/routes does the kernel currently hold?
2. Which service manages the interface, which profile is active, and what does the profile declare?
3. Where did the file/profile originate, and could it be regenerated on boot, renew, or deploy?

### 5.2. Collect Runtime State First, Change Nothing

Replace `enp1s0` with the real interface:

```bash
# Interface and address overview
ip -br link
ip -br addr

# IPv4 and IPv6 details, including kernel-reported scope/lifetime
ip -4 addr show dev enp1s0
ip -6 addr show dev enp1s0

# Routes and path-selection rules
ip -4 route show
ip -6 route show
ip rule show
ip -4 route get 203.0.113.10

# Current DNS if using systemd-resolved
resolvectl status
```

Hypothetical output from `ip -4 addr show`:

```text
2: enp1s0: <BROADCAST,MULTICAST,UP,LOWER_UP> ...
    inet 10.30.5.24/24 brd 10.30.5.255 scope global dynamic enp1s0
       valid_lft 42317sec preferred_lft 42317sec
```

This **suggests** the address has a lifetime and is updated dynamically. Confirming it as a DHCP lease requires manager state and allocation evidence. A manually provisioned address can also have a lifetime set by a tool; conversely, `valid_lft forever` does not prove no automation agent is involved.

### 5.3. NetworkManager: Interface, Active Profile, and Method

If NetworkManager manages the interface:

```bash
# List devices and active connections
nmcli device status
nmcli connection show --active

# Current state of one device
nmcli -f GENERAL,IP4,IP6 device show enp1s0

# Active profile name attached to the device (if managed by NetworkManager)
nmcli -g GENERAL.CONNECTION device show enp1s0
```

Once you have the connection name, e.g., `Office-LAN`, read the **declared profile**:

```bash
nmcli -f ipv4.method,ipv4.addresses,ipv4.gateway,ipv4.dns,ipv4.ignore-auto-dns \
  connection show "Office-LAN"

nmcli -f ipv6.method,ipv6.addresses,ipv6.gateway,ipv6.dns,ipv6.ignore-auto-dns \
  connection show "Office-LAN"
```

Common interpretation:

| Profile Field | Value | Interpretation |
|---|---|---|
| `ipv4.method` | `manual` | Profile declares IPv4 addresses manually |
| `ipv4.method` | `auto` | Profile allows obtaining IPv4 via DHCP |
| `ipv4.addresses` | Specific address present | Additional/declared address exists; compare method and runtime |
| `ipv4.ignore-auto-dns` | `yes` | May get DHCP IP while ignoring auto-assigned DNS to use another source |
| `ipv6.method` | `auto` | Permits IPv6 auto-configuration via appropriate mechanisms, usually RA and optionally DHCPv6 |
| `ipv6.method` | `manual` | Profile declares IPv6 addresses manually |

**Trap:** `ipv4.method auto` does not guarantee DNS comes from DHCP; `ignore-auto-dns`, static DNS in the profile, VPN/split DNS, or another DNS service can determine the active resolver. Conversely, `ipv4.method manual` does not prove a human sat at the keyboard; cloud-init or automation may have created it.

A device marked `unmanaged` in `nmcli device status` is normally not controlled by NetworkManager; find the actual owning tool. Seeing the NetworkManager service running **is not enough** to conclude it manages all NICs.

### 5.4. systemd-networkd: Inspect Link, Matched File, and Lease

If the interface is managed by systemd-networkd:

```bash
# List links, inspect state and Network File info for the interface
networkctl list
networkctl status enp1s0

# networkd status and logs around the incident time
systemctl is-active systemd-networkd
journalctl -u systemd-networkd \
  --since '2026-12-08 09:00:00' \
  --until '2026-12-08 09:30:00' --no-pager
```

Timestamps are examples. In `.network` files, common sections look like:

```ini
# Illustrative static configuration example; not a file to apply here
[Match]
Name=enp1s0

[Network]
Address=192.0.2.20/24
Gateway=192.0.2.1
DNS=192.0.2.53
```

Compared to a DHCP profile:

```ini
[Match]
Name=enp1s0

[Network]
DHCP=ipv4
```

Actual configuration files may live in `/etc/systemd/network/`, `/run/systemd/network/`, or other directories per systemd precedence. Do not assume a file you happened to open is the one **matched or taking precedence**. Check the `Network File` field in `networkctl status` where supported, alongside networkd logs and kernel state.

### 5.5. netplan, cloud-init, and Auto-Generated Configs

On Linux systems using netplan, inspect the declared configuration:

```bash
# Read-only: merged netplan config if supported by the tool
netplan get

# Identify netplan files and their generator before editing
# Common directory: /etc/netplan/
```

Static address YAML example:

```yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: false
      addresses:
        - 192.0.2.20/24
      routes:
        - to: default
          via: 192.0.2.1
      nameservers:
        addresses:
          - 192.0.2.53
```

DHCP declaration example:

```yaml
network:
  version: 2
  renderer: NetworkManager
  ethernets:
    enp1s0:
      dhcp4: true
```

Both snippets only illustrate **static file content** vs address-assignment method. In the first case, the IP is declared `manual`, yet the file may have been generated by **cloud-init** or an IaC pipeline. In the second case, a human may have written the file, yet the machine **obtains its IP via DHCP**.

A comment like "generated by cloud-init" or a timestamp matching provisioning is a clue to **file provenance**; confirm with VM/cloud configuration and deployment history if available. Do not directly edit a generated file as a permanent fix: the next boot or deployment may overwrite it. On the other hand, **do not** automatically assume every file under `/etc/netplan/` is managed by cloud-init.

### 5.6. Four-Layer Distinction Table on Linux

| Observation | What It Tells You | What It Does Not Tell You |
|---|---|---|
| `ip addr` | Kernel IP, prefix, scope, flags/lifetimes | Which file/profile is the source of truth |
| `ip route`, `ip rule` | Routes and rules installed in kernel | Whether route came from DHCP, RA, VPN, or human without extra traces |
| `nmcli device show` | Runtime NetworkManager view on device | Full cause of change or automation source |
| `nmcli connection show` | Saved profile held by manager | Whether provisioning will overwrite that profile |
| `networkctl status` | Link/network file/addresses per networkd | Whether another tool is simultaneously modifying state |
| `netplan get` | Declared netplan config | Full runtime state if renderer hasn't applied or was overridden |
| DHCP lease/logs | Cross-checkable evidence of lease/renewal | Final DNS/routes used by every resolver/OS component |
| Cloud/automation metadata | Intended source, profile-creating agent | Whether live connectivity has applied the config properly |

## 6. Windows: Distinguishing Manual and DHCP Across Multiple Sources

Windows exposes IP configuration data via PowerShell and built-in tools. Inspect the exact failing adapter; physical adapters, Hyper-V virtual adapters, and VPNs can have similar names.

### 6.1. Collect Runtime State and DHCP Traces

In PowerShell:

```powershell
# Adapter name, active IP, gateway, and DNS
Get-NetIPConfiguration

# IPv4 addresses with origin metadata (when exposed by OS)
Get-NetIPAddress -AddressFamily IPv4 |
  Select-Object InterfaceAlias,IPAddress,PrefixLength,PrefixOrigin,SuffixOrigin,AddressState

# DHCP flag on each IP interface
Get-NetIPInterface -AddressFamily IPv4 |
  Select-Object InterfaceAlias,InterfaceIndex,Dhcp,ConnectionState

# DNS servers per adapter and IPv4 routes
Get-DnsClientServerAddress -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv4

# DHCP Enabled, server, and lease details per adapter
ipconfig /all
```

Read together:

- `PrefixOrigin` can show values like `Manual` or `Dhcp` on eligible addresses, indicating address origin according to the OS.
- `Get-NetIPInterface ... Dhcp` reflects whether DHCP is configured on the interface, **not** that a recent DHCP lease succeeded.
- `ipconfig /all` may show `DHCP Enabled`, `DHCP Server`, `Lease Obtained`, and `Lease Expires`; fields may be absent depending on adapter/stack.
- Multiple addresses on one interface must be evaluated individually; mixed configurations or secondary addresses can exist.

**Hypothetical** example:

```text
Ethernet:
  DHCP Enabled: Yes
  IPv4 Address: 10.30.5.24
  Subnet Mask: 255.255.255.0
  Default Gateway: 10.30.5.1
  DHCP Server: 10.30.0.10
  Lease Obtained: [actual timestamp]
  Lease Expires:  [actual timestamp]
```

These fields strongly support that `10.30.5.24` comes from DHCP. Even if the address stays unchanged for months, never relabel it "static config" when a lease/reservation exists.

### 6.2. Organizationally or Service-Managed Configurations

`PrefixOrigin=Manual` does not prove the machine's user typed it in. It may have been applied by a deployment script, endpoint management system, vSwitch setup, VPN, or organizational policy. Find the authoritative source and change logs.

Watch out for `PersistentStore` vs `ActiveStore` (where supported by tools): persistent settings and active runtime settings can differ. If an IP or route "comes back" after reboot, find the managing mechanism instead of repeatedly deleting/re-entering it.

Commands like `New-NetIPAddress`, `Set-NetIPInterface`, `Set-DnsClientServerAddress`, or `netsh interface ip set address` **are mutating configuration commands**, not part of this lesson's read-only checks. They can drop remote management sessions or create competing default routes; run them only with an approved change and recovery plan.

### 6.3. Test Separating IP from DNS and Application Layers

```powershell
# Check route and TCP reachability to exact destination
Test-NetConnection 203.0.113.10 -Port 443 -InformationLevel Detailed

# Check DNS from failing machine
Resolve-DnsName api.example.net -Type A

# Test HTTPS on Windows, using curl.exe to avoid PowerShell alias
curl.exe -v --connect-timeout 3 --max-time 10 https://api.example.net/health
```

If the machine has a valid IP and TCP to the target IP succeeds while name resolution fails, investigate DNS/resolvers/VPN first; do not assume the static IP is wrong. Conversely, if DNS returns the right IP and TCP times out, check routes, ACLs, firewalls, destination host, or intermediate hops.

## 7. macOS: Distinguishing Network Services and Interface State

macOS manages configuration by network service, whereas BSD interfaces are named `en0`, `en1`, etc. Match the **user's active service** to the actual interface before diagnosing.

```bash
# List network services to select the right one
networksetup -listallnetworkservices

# Example reading Wi-Fi service details
networksetup -getinfo "Wi-Fi"
networksetup -getdnsservers "Wi-Fi"

# Runtime data and path
ifconfig en0
route -n get default
scutil --dns

# If en0 uses DHCPv4 and has corresponding packet/lease data
ipconfig getpacket en0
```

`networksetup -getinfo` shows service settings, though effective DNS can be overridden by VPNs and per-domain resolvers in `scutil --dns`. `ipconfig getpacket` may return no data when the interface isn't using DHCP or has no lease yet; **empty output alone does not prove static**.

MDM, corporate profiles, VPNs, and security agents can apply or restore settings. When changes vanish after reconnecting, trace the responsible policy/manager instead of retyping values in the GUI.

## 8. Cloud, VMs, Containers, and VPNs: Where Is It "Static"?

### 8.1. Static at Cloud Layer, DHCP in Guest

A cloud provider may assign a **fixed private IP** to a vNIC in metadata/network control plane while the guest OS still acquires that address via DHCP. In the guest, address origin is DHCP; at the cloud tier, allocation is fixed. Both statements **do not conflict** because they describe two different management layers.

If the guest shows `dhcp4: true` while the cloud console says "static private IP," verify what each term means and inspect leases, metadata, DHCP server, and profiles. Do not switch the guest to manual IP just because the cloud console uses the word "static."

### 8.2. cloud-init Generating Manual Profiles

Conversely, cloud-init can read metadata and **write a netplan/networkd file containing explicit addresses**. The kernel receives the address as manual via the renderer, yet the authoritative declaration still lives in the cloud layer. Editing the file directly can be overwritten by provisioning, image resets, or management automation.

### 8.3. Containers/Pods

Inside a container, `ip addr` describes only the **container's network namespace**. IPs may be assigned by CNI or the runtime rather than standard DHCP inside the container. Modifying interface settings from inside the container is rarely persistent and may violate the orchestrator's network model.

Illustrative example (when permitted and tools exist inside the container):

```bash
# Run inside container/pod or authorized target network namespace
ip -br addr
ip route
cat /etc/resolv.conf
```

`/etc/resolv.conf` may be generated by the runtime/container platform for DNS; reading it does not reveal cluster-wide policy. In Kubernetes, Pod IPs normally change when Pods are recreated; locate the CNI/Service/cluster DNS control point rather than trying to "statically pin a Pod IP" against the design.

### 8.4. VPNs and Multiple DNS/Route Sources

A single laptop may simultaneously obtain:

- Wi-Fi IPv4 via DHCP.
- IPv6 SLAAC from the LAN router.
- Tunnel/VPN address assigned by the VPN client or server.
- Internal network routes and domain-scoped DNS resolvers from the VPN.
- A secondary IP configured manually for lab/testing.

Calling the **entire machine "static IP" or "dynamic IP"** is therefore an oversimplification. Each interface, address, route, and domain may have a different source. For errors occurring only when VPN is active, compare routes and resolvers **before/after VPN** alongside source IP changes, rather than looking solely at the default gateway.

## 9. Eight-Step Read-First Diagnostic Workflow

### Step 1 — Write a Reproducible Symptom Description

Example: "Host `ops-17` after reboot at 09:10 cannot reach `https://api.example.net/health`; worked before reboot. Can ping `10.30.5.1`, yet TCP to `203.0.113.10:443` times out. Deployment logs show a network profile update last night."

Record source, target, port, timestamp, frequency, OS, interface/VLAN/VPN, and a control host. **Do not call this a static IP error** before measuring how the OS selects routes.

### Step 2 — Identify Interface and Network Namespace of the Failing Session

Identify the right interface via the route to the destination IP, not just the first NIC listed. For containers/pods, run tests in the workload's namespace; if using a proxy, the client connection may terminate at the proxy.

### Step 3 — Snapshot Effective State

Collect IP/prefix, gateway/routes, DNS resolvers, kernel-selected source IP, route policies/metrics, and timestamps. Linux example:

```bash
ip -br addr
ip route get 203.0.113.10
ip -6 route
ip rule
resolvectl status
```

If `resolvectl` is absent or systemd-resolved is inactive, inspect what the system/app actually uses, such as `/etc/resolv.conf` plus NSS, stub resolvers, VPN, or DNS proxies. A nameserver entry in a file does not prove every app queries that resolver.

### Step 4 — Identify the Manager Controlling the Interface

On Linux, check NetworkManager or networkd for the **exact interface**. On Windows, read DHCP state and address origins; on macOS, identify the network service. For cloud/containers, inspect the corresponding control layer.

### Step 5 — Compare Declared Profile Against Runtime

Quick comparison table:

| Item | Profile / Desired State | Runtime | Conclusion to Verify |
|---|---|---|---|
| IPv4 address | `10.30.5.24/24` manual | `10.30.5.24/24` | Address matches; file source and routes/DNS still need verification |
| Default route | `10.30.5.1` | `10.30.5.254` lower metric | Another route is winning; find VPN/DHCP/manager adding it |
| DNS | `10.30.0.53` | Active resolver `10.30.0.54` | Another mechanism supplies/prioritizes DNS; trace provenance |
| DHCP method | `auto` | No lease and `169.254.x.x` IP | Suspect DHCP allocation failure or wrong interface/VLAN |
| IPv6 | `auto` | Has `fe80::` but no default route | Check RA/default router and IPv6 design |

When the profile is right yet runtime differs, causes can include an inactive profile, another manager overwriting it, DHCP/RA updates, initialization failure, route metrics, or VPN policy.

### Step 6 — Correlate Leases, RAs, Logs, and Change Timestamps

Look for timestamped events: DHCP ACK/NAK, renewals, lease expirations, RAs, profile application, cloud-init/networkd/NetworkManager logs, MDM/policy deployments, VPN up/down. Logs prove only events at the logging point; verify the **actual applied config** and corresponding application connectivity.

### Step 7 — Test Layer by Layer to Isolate Impact

Run deliberate conditional checks:

1. Address/prefix/gateway and local network reachability.
2. Route/source address to the **destination IP**, not just `ping` gateway.
3. DNS for the real hostname, checking both A/AAAA and resolver.
4. TCP connect to target port, then TLS and HTTP.
5. Results from a healthy/same-network machine or same machine before/after VPN.

Example:

```bash
# Linux: query route to exact target
ip -4 route get 203.0.113.10

# TCP connect (confirms TCP only, not HTTPS)
nc -vz -w 3 203.0.113.10 443

# Measure HTTP/TLS with bounded timeouts
curl -sS -o /dev/null --connect-timeout 3 --max-time 12 \
  -w 'ip=%{remote_ip} http=%{http_code} tcp=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' \
  https://api.example.net/health
```

`curl -w` timings are cumulative from request start. `http=000` usually means no HTTP status was received; inspect stderr. A successful TCP check does not prove TLS certificates or HTTP application behavior work. A 200 response also represents only that endpoint under those test conditions.

### Step 8 — Conclude Within Scope, Fix at the Authoritative Source

Once you identify the responsible manager/profile/automation, propose a **minimal change at the authoritative source** with a session-preservation and rollback plan. Wrong IP/gateway/DNS on a remote host can lock out administrative access; never edit live settings on the active management interface just to experiment. After approved change, re-measure runtime, routes/DNS, TCP/TLS/HTTP, and test across reboot or renewal **if lifecycle behavior is what needs verification**.

## 10. Practice Case A: IP Unchanged for Months, Yet Still DHCP

### 10.1. Context

Laptop `lab-01` has received `10.30.5.24/24` for a long time. The user says "this IP is static because it has never changed." Starting today, the machine cannot reach internal services via DNS.

Hypothetical evidence:

```text
Windows ipconfig /all:
  DHCP Enabled: Yes
  IPv4 Address: 10.30.5.24
  DHCP Server: 10.30.0.10
  Lease Obtained: 2026-12-08 08:00
  Lease Expires:  2026-12-09 08:00
  DNS Servers:   10.30.0.54

DHCP server record:
  Reservation for client identity -> 10.30.5.24
  DNS option recently changed from 10.30.0.53 to 10.30.0.54
```

**Analysis:** the same address comes from a DHCP reservation and active lease. The machine uses **DHCP**; the server keeps the address stable per policy. Name resolution failure aligns with the changed DNS option, though you must verify whether the new resolver answers properly; do not switch locally to a manual IP to "lock the IP."

Discriminating tests:

- Run `Resolve-DnsName` with default DNS and, if authorized, target the old/new resolvers to compare answers.
- Compare effective DNS on a healthy machine vs the failing machine; check caches/VPN/split DNS.
- Read DHCP and DNS logs around 08:00 without assuming every request uses the new DNS solely from Option 6.
- Against a verified destination IP, test TCP/TLS/HTTP to isolate whether the failure lies purely in name resolution.

**Scoped conclusion:** the IP is assigned by DHCP with a reservation; DHCP-supplied DNS changed and must be checked as the source of failure. It is not a manual address.

## 11. Practice Case B: Edited netplan File, Reverted After Reboot

### 11.1. Context

A Linux VM has address `192.0.2.20/24`. A technician saw the netplan YAML listing explicit addresses and edited the file directly to change the gateway. After reboot, the old gateway returned.

Hypothetical evidence:

```text
ip route:
  default via 192.0.2.1 dev enp1s0

netplan get:
  address: 192.0.2.20/24
  default route via 192.0.2.1

File comment:
  # This file is generated from information provided by the datasource.
Provisioning metadata:
  gateway: 192.0.2.1
```

**Analysis:** the IP may be **static at the kernel/renderer layer**, yet the config is **generated by provisioning from the cloud source**. The gateway reverting on reboot signals you must trace the lifecycle and authoritative source. The generated comment is a clue, while cloud-init logs, metadata, and provisioning history confirm it.

Tests:

1. Read the rendered profile and runtime routes right after boot; record timestamps.
2. Cross-check the file, authorized metadata/desired state, and provisioning events.
3. Verify no competing route from DHCP/VPN or another file exists before blaming cloud-init.
4. Submit a gateway change **at the source management system**; after approved application, check runtime routes and connectivity to the exact target IP.

**Do not:** bulk-edit files in `/etc/netplan/` or disable cloud-init before confirming architecture and ownership.

## 12. Practice Case C: Manual IP Correct, Yet Default Route Comes from Elsewhere

### 12.1. Context

A Linux server has a NetworkManager profile:

```text
ipv4.method: manual
ipv4.addresses: 10.30.5.24/24
ipv4.gateway: 10.30.5.1
ipv4.dns:     10.30.0.53
```

When the admin VPN is enabled, the path to `203.0.113.10` becomes slow and times out. Hypothetical output:

```text
ip route get 203.0.113.10:
  203.0.113.10 via 10.40.0.1 dev tun0 src 10.40.0.22
```

**Initial conclusion:** the primary NIC's address is manually declared, yet the **route to the destination currently goes via VPN**. Slow/broken connectivity is not grounds to declare gateway `10.30.5.1` mistyped. Inspect VPN-created routes, policy routing, and metrics, then measure TCP from a control network.

If disconnecting VPN in an authorized test environment shifts the route back to the primary NIC and restores connectivity, that supports the VPN route/policy hypothesis. However, "turning off VPN" on a production/management host may sever admin access or violate security policy; prefer read-only route lookups first and test changes only in authorized sessions.

## 13. Practice Case D: IPv6 Machine Has an Address but Cannot Reach External Networks

### 13.1. Context

A laptop shows:

```text
IPv4: 10.30.5.24/24 (DHCP)
IPv6: fe80::abcd/64 (link-local)
IPv6 global: none
IPv6 default route: none
DNS AAAA query: returns 2001:db8:10::80
```

The user claims "IPv6 is enabled because `ip -6 addr` shows an address."

**Analysis:** `fe80::/10` is link-local, not proof of network-wide IPv6 routing. For a hostname with an AAAA record, apps may attempt IPv6 per address-selection/Happy Eyeballs rules and then fall back or error depending on client. To diagnose:

- Verify whether design requires IPv6 on this VLAN.
- If yes, inspect RA prefixes/default router or DHCPv6 per design, logs, and ICMPv6 firewall rules (RA/ND are critical).
- Compare IPv4 and IPv6 TCP/HTTP for the same service using family-selecting tools.
- Never assume DHCPv6 must supply a default gateway; IPv6 usually uses RA for default routers.

**Accurate conclusion:** only an IPv6 link-local address and no IPv6 default route are present on the observed interface. There is not yet enough evidence to claim a specific DNS server or IPv6 router is broken.

## 14. Evidence to Avoid Wrong Conclusions

| Unfounded or Unsupported Statement | Why Insufficient | Confirming Test |
|---|---|---|
| "The address hasn't changed so it's static" | A DHCP reservation can issue the same IP | Check DHCP enabled, lease, server reservation, and profile |
| "`ip addr` says `dynamic` so cloud isn't involved" | Cloud may control allocation while guest uses DHCP | Compare cloud metadata/control plane with lease/manager |
| "Netplan file lists `addresses` so a human typed it" | File may be generated by cloud-init/automation | Check file generator, renderer, and config history |
| "NetworkManager is running so it manages eth0" | Interface may be `unmanaged` or controlled by networkd | `nmcli device status` and `networkctl status` for that device |
| "IP is right so gateway must be right" | Routes can be overridden by VPN, DHCP, or policy metrics | `ip route get <target>`, `ip rule`, or equivalent |
| "Profile DNS is X so apps always query X" | VPN, split DNS, caches, or stub resolvers can redirect | Check effective DNS and live queries |
| "IPv6 link-local means IPv6 Internet works" | Link-local works only within its link/scope | Check global IPv6, default route, RA/ND, and real TCP |
| "`DHCP Enabled` proves DHCP just succeeded" | DHCP may be enabled without a valid ACK/lease | Check lease, DHCP server/logs, and packet exchange |
| "`ip addr add` is a permanent fix" | Kernel runtime changes can be reset by manager or reboot | Find source profile and apply at owning system |
| "Reverting after reboot is an OS bug" | Provisioning or policy may be re-applying intended design | Correlate timestamps, source-of-truth, and event logs |

## 15. Gathering DHCP/RA Traces Without Altering Configuration

When you need proof that DHCPv4 or IPv6 RA/DHCPv6 actually traverses an interface, use **bounded packet captures** and logs on authorized systems:

```bash
# DHCPv4: typical UDP ports 67/68; run on the right interface
sudo tcpdump -ni enp1s0 -tttt -vv -c 30 'udp port 67 or udp port 68'

# IPv6 Router Advertisement / Router Solicitation use ICMPv6;
# and DHCPv6 uses UDP 546/547. Capture separately if needed, per permissions/tools.
sudo tcpdump -ni enp1s0 -tttt -vv -c 30 'icmp6 or udp port 546 or udp port 547'
```

Interpret results carefully:

- DHCP ACK matching the client and expected IP/options: strong proof lease/options were issued; still check whether the OS **applied** them.
- No DHCP packets in a short capture: **does not prove** the address is static; the client may not be due to renew, may already hold a lease, or capture may be on the wrong interface or miss traffic.
- RA seen: inspect prefix, router lifetime, and flags; do not automatically assume the client configured the right global address or route.
- DHCPv6 reply seen: check contents, timestamp, and client; do not assume DHCPv6 carries a default gateway.

DHCP packets may contain hostnames, client identifiers, MAC addresses, or environment details. Keep captures in access-controlled systems, limit duration, and redact sensitive fields before sharing. Never force DHCP renew/release on a remote management host just to see packets, as it may sever your session or alter active routes/DNS.

## 16. Configuration-Source Diagnostic Report Template

A structured report keeps network, cloud, and OS teams aligned on the same picture:

```text
Incident: gateway resets after VM reboot
Time: 2026-12-08T09:25:00+07:00
Host/interface: vm-app-03 / enp1s0 (host namespace)
IPv4 runtime: 192.0.2.20/24
IPv4 route to service: via 192.0.2.1 dev enp1s0
DNS runtime: 192.0.2.53
Interface manager: systemd-networkd
Active network declaration: netplan profile rendered by networkd
Address method: manual/static in rendered profile
Configuration source: provisioning metadata / cloud-init (correlated logs)
Desired-state gateway: 192.0.2.1
Observed after reboot: 192.0.2.1
Hypothesis: local direct edit was overwritten from provisioning source
Evidence: runtime, network file, metadata, boot log timestamps
Not yet proven: which exact provisioning execution rewrote the file
Next: review controlled source change; validate route/TCP/HTTPS after apply
```

The figures above are **illustrative**. In practice, record both **before and after states**, exact test targets, timezone, responsible admin/owning team where relevant, and corresponding request IDs or logs. Never copy passwords, tokens, or secrets from cloud metadata or config files into reports.

## 17. Self-Check Exercises with Answers

### Exercise 1 — Same Address Retained, Which Source?

A laptop has `DHCP Enabled: Yes`, `PrefixOrigin: Dhcp`, daily lease renewals, yet has received `10.30.5.24` for 90 days.

**Question:** Is this a manual address? What should you read to explain the stability?

**Answer:** No basis to call it manual. It is a DHCP-assigned address. A DHCP reservation or server lease-retention behavior can keep the address unchanged; check server reservations, lease history, and client identifiers per access permissions.

### Exercise 2 — Two "Static" Statements Conflicting?

The cloud console says "Private IP allocation: static." The Linux guest has `ipv4.method auto` and a DHCP lease matching the cloud IP.

**Answer:** No contradiction. Cloud uses "static" to describe allocation in the control plane, while the guest uses DHCP to obtain parameters. Describe both layers accurately instead of changing the guest config just because of the console wording.

### Exercise 3 — Manual IP, DHCP DNS?

A NetworkManager profile declares `ipv4.method auto`, `ipv4.dns=10.30.0.53`, and `ipv4.ignore-auto-dns=yes`. The DHCP server sends DNS `10.30.0.54`.

**Question:** Which DNS will applications necessarily use?

**Answer:** Cannot conclude uniquely from those two sources alone. The profile tells NetworkManager to ignore auto DNS and use the declared DNS, yet VPN/split DNS, stub resolvers, caches, and other mechanisms can alter the effective result. Inspect `resolvectl status`/active resolver and run an actual name-resolution test.

### Exercise 4 — "Static IP" Disappears After Reboot

A technician adds `ip addr add 192.0.2.21/24 dev enp1s0` on Linux; `ip addr` immediately shows it. After reboot, it disappears.

**Answer:** The command added the address to **kernel runtime**; there is no evidence a persistent manager profile was updated. Identify the manager and authoritative declaration source and apply the approved change there. Never treat an ephemeral command succeeding as proof of persistence.

### Exercise 5 — Static IPv6, Yet Route Comes from RA

A server has IPv6 `2001:db8:10::20/64` manually declared, while the IPv6 default route appears via RA from the router.

**Question:** Is calling the interface "completely static" accurate?

**Answer:** No. The **IPv6 address** is manual, whereas the **default router** is learned dynamically via RA. DNS may come from a third source as well. Reports must state the origin of each parameter.

### Exercise 6 — Pick the Next Step, Do Not Fix the Wrong Layer

A machine uses DHCPv4, gets the right IP/prefix, and pings the gateway successfully. Calling `https://api.example.net` reports an expired certificate; `Test-NetConnection` to 443 succeeds.

**Answer:** TCP and IP in this attempt progressed far enough to hit a TLS error. Prioritize checking certificate expiration, hostname, TLS termination point, system clock, and CA; switching from DHCP to static will not fix the observed cause.

### Exercise 7 — Two Default Routes

A machine has a manual IP on Ethernet and DHCP on Wi-Fi. The Ethernet default route has metric 200; Wi-Fi has metric 50. Outbound traffic goes over Wi-Fi.

**Answer:** The system may prefer the Wi-Fi route due to the lower metric when prefixes have equal specificity and no other rules override; check `ip route get <target>`/`Get-NetRoute`, route prefix specificity, policy, and source IP. Do not say the Ethernet gateway is wrong simply because apps aren't using it.

## 18. Checklist for Distinguishing Static, Dynamic, and Manager-Generated Configurations

- [ ] Recorded exact host, interface, namespace, OS, timestamp, and failing application flow.
- [ ] Inspected IP/prefix, multiple addresses, IPv4/IPv6, routes/metrics/policies, and **effective** DNS.
- [ ] Determined the assignment method for **each address**: manual, DHCPv4, SLAAC, DHCPv6, link-local, or other source.
- [ ] Distinguished DHCP reservation from manual IP, and cloud static allocation from guest DHCP.
- [ ] Identified the manager owning the **exact interface**, not just checking running services.
- [ ] Compared declared profiles/files against runtime; traced cloud-init, automation, policy, or human config as needed.
- [ ] For DHCP/RA, collected corresponding leases, logs/captures, or router info; avoided inferring from one snapshot.
- [ ] Identified DNS and default route sources **separately**; checked VPN, split DNS, policy routes, and metrics.
- [ ] Ran control comparisons and real tests across DNS, TCP, TLS/HTTP to see how config affects the service.
- [ ] Avoided reckless runtime changes on remote hosts; modified at the authoritative source with a verification and rollback plan.
- [ ] After changes, re-verified parameters and business flow; checked persistence across the relevant lifecycle (reconnect, renew, reboot) where authorized.

An address appearing in the OS is an **outcome**, not a full answer regarding **provenance and ownership**. By separating the address-assignment method, configuration-applying tool, profile-generating source, and effective state, you can diagnose why IPs, gateways, or DNS change, why edits fail to persist, and which layer truly holds the fault—isolating with tests and evidence instead of modifying settings by guesswork.
