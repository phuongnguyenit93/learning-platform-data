# SSL VPN for Remote Administrative Access on Alibaba Cloud

In the **CLOUD_PROVIDERS_ALIBABA** module, learners explore building and operating applications on Alibaba Cloud—from accounts, permissions, VPCs, ECS, OSS, and databases to containers, serverless, and event integration. A secure infrastructure must allow operations teams to administer systems remotely while **minimizing public exposure of SSH, RDP, or internal ports on the Internet**. This lesson in the **Hybrid and Inter-Region Connectivity** chapter explains how to use **Alibaba Cloud VPN Gateway's SSL-VPN** to connect employee machines to private addresses inside a VPC.

**Scenario:** an engineer working from home needs to SSH into ECS `10.20.1.10` to inspect an application, but the ECS has no public IP. The engineer uses an OpenVPN client and a certificate issued by SSL-VPN to build an encrypted tunnel to the VPN Gateway, then reaches the private IP according to permitted routes and permissions.

> **Lesson scope:** network-layer SSL-VPN for administrators/endpoints. A VPN tunnel **does not replace** RAM, SSH/RDP authentication, OS privileges, security groups, and user account governance.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **client-to-site SSL-VPN** from **site-to-site IPsec-VPN**, bastion hosts, and direct public-IP access.
- Explain the roles of **VPN Gateway**, **SSL server**, **SSL client certificate**, **OpenVPN client**, **Local Network**, **Client CIDR Block**, and bidirectional paths.
- Diagram administrative access from the Internet to a private ECS, identifying the exact source IP seen by the ECS security group.
- Choose a client CIDR that **does not overlap** with the VPC, user networks, or routed networks; size CIDR capacity for concurrent sessions.
- Configure SSL-VPN via the console and verify from tunnel status down to SSH/RDP service connectivity.
- Add user-group access controls, certificates, **two-factor authentication (2FA)**, logging, credential revocation handling, and bandwidth limits.
- Identify causes of TLS handshake errors, route conflicts, security group blocks, DNS failures, custom route table issues, and application port errors.

## 2. What Is SSL-VPN and What Problem Does It Solve?

Alibaba Cloud **SSL-VPN** uses **OpenVPN** to establish an encrypted connection between an Internet-connected device and resources inside a VPC. Endpoints can be Windows, Linux, macOS, or Android devices running compatible client software with configs/certificates issued by the SSL server.

Key advantages for remote administration:

- Employee devices **actively initiate** the tunnel to the VPN Gateway's public IP, so home Internet connections do not need a static public IPv4 address.
- Managed ECS instances keep **private IPs only**; there is no need to attach direct EIPs or open SSH/RDP from `0.0.0.0/0`.
- SSL-VPN routes traffic to configured **Local Networks**, while security groups and firewalls continue enforcing allowed ports.
- Authentication can use client certificates; for stronger security, enable **2FA integrated with IDaaS EIAM** where supported.
- Concurrent sessions and bandwidth depend on VPN Gateway specs; do not assume unlimited concurrent connections.

### 2.1. Comparing Remote Administration Approaches

| Access Method | Best Suited For | Path and Security | Limits to Remember |
| --- | --- | --- | --- |
| **SSL-VPN (client-to-site)** | Employees on laptops needing access to private VPC IPs | Client builds an encrypted tunnel to VPN Gateway; ECS needs no public IP | Requires client software, certs/2FA, routes, session limits, and credential lifecycle management |
| **IPsec-VPN (site-to-site)** | Office/IDC networks needing persistent VPC connectivity | Site VPN device ↔ VPN Gateway; many devices share the site-to-site path | Requires peer config, IKE/IPsec, routes, CIDRs, and on-site equipment |
| **Direct EIP on ECS** | Simple labs or intentionally public services | Client connects to ECS public IP | Expands attack surface; must harden ports, SGs, firewalls, identity |
| **Bastion host / managed bastion** | Auditing, recording, and policy-driven admin session authorization | Access via centralized admin portal | Can pair with SSL-VPN; does not replace VPN routing by default |
| **VPC peering / CEN** | Connecting two or more VPC networks | Private inter-VPC/Region routing per configuration | Does not authenticate remote employee laptops over the Internet like SSL-VPN |

**Geographic compliance note:** Alibaba Cloud documentation specifies that VPN Gateway complies with connectivity policies and supports only connections **not falling under restricted cross-border categories**. When designing for staff and infrastructure in different countries, verify legal requirements, network paths, and product support scope. Never assume Internet access guarantees establishing a cross-border tunnel everywhere.

## 3. Architecture and Components of SSL-VPN

### 3.1. Connectivity Diagram

~~~mermaid
flowchart LR
    Laptop["Admin Laptop\nHome LAN: 192.168.50.23\nTunnel IP: 10.240.240.x"] -->|"Internet: OpenVPN TLS\nTCP/1194 (default example)"| Gateway["VPN Gateway\nGateway public IP"]
    Gateway --> Server["SSL server\nLocal Network: 10.20.0.0/16\nClient Pool: 10.240.240.0/26"]
    subgraph VPC["VPC 10.20.0.0/16"]
        Server --> ECS["Private ECS 10.20.1.10\nSSH 22"]
        Server --> RDS["Private RDS\nopen to apps only"]
    end
    SG["Security group:\nallow SSH from 10.240.240.0/26"] -.-> ECS
    SG2["Security group / DB whitelist:\nclosed to VPN pool"] -.-> RDS
~~~

On the employee's machine, **two different IPs** exist:

- `192.168.50.23`: local home-network private address used to talk to the local Wi-Fi router.
- `10.240.240.x`: **VPN virtual client** address assigned from the **Client CIDR Block** once the tunnel comes up. VPC resources typically see this address as the **source IP** of packets from the VPN user.
- **Employee's public IP** (from ISP/NAT): used to establish the OpenVPN session with the VPN Gateway's public IP—**not** the IP to enter as the security group source for SSH access through the tunnel.

For example, for the laptop to SSH to `10.20.1.10`, permit **TCP/22 from `10.240.240.0/26`** in the ECS security group and host firewall, while the administrator must also hold a valid SSH key or OS account.

### 3.2. Role of Each Component

| Component | Scope / Function | Common Mistakes |
| --- | --- | --- |
| **VPC** | Regional private network containing vSwitches, ECS, and managed systems | Assuming enabling VPN opens all ports in the VPC |
| **VPN Gateway** | Tunnel entry/exit attached to a VPC, with a public IP clients dial into | Attaching EIPs to every ECS despite having a VPC tunnel |
| **SSL server** | Configures routable Local Networks, client pool, protocol/port, encryption, 2FA | Confusing Client CIDR with employees' home IP ranges |
| **SSL client certificate** | Certificate and key authenticating a client, bound to an SSL server | Sharing one certificate/key across all staff |
| **OpenVPN client** | Laptop app using `config.ovpn` and cert/key to build the tunnel | Manually altering `remote`, `proto`, or cert so they mismatch the server |
| **Client CIDR Block** | Pool assigning virtual IPs to VPN connections | Picking a CIDR overlapping the VPC, home Wi-Fi, office LAN, or routed networks |
| **Local Network** | Target CIDRs clients are allowed to reach over the tunnel | Setting it too wide when only an admin subnet is needed |
| **Route table** | Routes forward and return traffic between client pool and VPC resources | Missing return routes when vSwitches use custom route tables |
| **Security group / ACL / OS firewall** | Controls which protocols/ports can reach workloads | Opening SSH to the Internet instead of only the Client CIDR |

### 3.3. Authentication, Routing, and Authorization Are Separate Layers

One access attempt breaks down into three stages:

1. **Tunnel establishment:** client contacts the VPN Gateway's public IP on the right `Protocol` and `Port`; OpenVPN proves possession of certificate/key; if 2FA is enabled, the user also passes IDaaS EIAM authentication.
2. **Routing:** the system assigns a virtual IP from the Client CIDR Block, forwards traffic to configured Local Networks, and establishes the return path from VPC to client.
3. **Service access:** security groups, ACLs, OS firewalls, and application policies determine whether the user can reach `SSH:22`, `RDP:3389`, or internal APIs.

**A client connecting to the VPN successfully proves only that the tunnel works.** It does not prove the user has rights to every ECS/RDS instance or other Alibaba Cloud accounts.

## 4. Designing IPs, Routes, and Capacity Before Configuring

### 4.1. Non-Overlapping CIDRs

Assume a sample deployment in an eligible Region:

| Network | Illustrative CIDR | Role |
| --- | --- | --- |
| VPC | `10.20.0.0/16` | Full private network resources |
| Admin vSwitch | `10.20.1.0/24` | ECS `10.20.1.10` needing SSH |
| App vSwitch | `10.20.2.0/24` | Internal backend |
| Employee home Wi-Fi | `192.168.50.0/24` | Laptop physical network |
| **Client CIDR Block** | **`10.240.240.0/26`** | Virtual addresses assigned to SSL-VPN clients |
| **Local Network** | **`10.20.1.0/24`** | Expose only the admin subnet via tunnel (if matching requirements) |

The **Client CIDR Block** must not collide or overlap with the **Local Network**, VPC CIDR, or any network already routed on the client machine. If an employee's home Wi-Fi uses `10.20.1.0/24`, the OS may prefer the local route and fail to reach private ECS instances in the VPC.

Also avoid overlapping ranges in corporate VPNs, other VPCs, partner networks, and CEN/Express Connect links. A **Local Network** can be a VPC or vSwitch CIDR, or networks reachable from the VPC as supported by the service. Never assume every remote network is reachable simply because you added its CIDR to the SSL server.

### 4.2. Sizing the Pool by Connection Count

Alibaba Cloud SSL-VPN allocates address blocks in **/30 chunks**, i.e., roughly **four IPv4 addresses per concurrent connection**. When creating an SSL server, available addresses in the Client CIDR Block must be **at least four times** the concurrent connection limit configured on the VPN Gateway.

Example:

| Concurrent Connection Limit | Minimum IP Pool Needed | Suitable Example CIDR |
| ---: | ---: | --- |
| 5 | 20 | `10.240.240.0/27`: 32 addresses |
| 10 | 40 | `10.240.240.0/26`: 64 addresses |
| 20 | 80 | `10.240.240.0/25`: 128 addresses |
| 50 | 200 | `10.240.240.0/24`: 256 addresses |
| 100 | 400 | `10.240.240.0/23`: 512 addresses |

Preliminary sizing formula:

\[
2^{32-p} \ge 4 \times N
\]

Here `p` is the prefix length of the Client CIDR and `N` is the **configured concurrent connection count**, not the total headcount of staff with accounts. Current documentation requires Client CIDR Block prefixes between **/16 and /29** and forbids certain reserved ranges (e.g., loopback, link-local, and CGNAT). Always verify regional conditions and product limits during creation.

**Note:** do not use the standard "minus 2" host rule in place of the product's **4 IPs/connection** rule. If a gateway is configured for 50 connections, a `/26` pool with 64 addresses is **insufficient** even if only a few staff are online at once.

### 4.3. Return Route

In Alibaba Cloud SSL-VPN configurations, when an SSL server is created, the system normally **auto-adds a route for the Client CIDR Block to the VPC's system route table**. If the ECS's vSwitch is bound to a **custom route table**, the return route to the Client CIDR might **not be added automatically**. In that case, administrators must inspect and add a route with:

- **Destination CIDR:** `10.240.240.0/26` (client pool).
- **Next hop:** the associated VPN Gateway.
- **Route table:** the custom route table used by the target vSwitch/resources.

Do not create duplicate manual routes or overwrite system routes managed by the VPN Gateway. Add entries only to custom route tables when required, then verify via live path testing.

### 4.4. Split Tunnel vs. Full Tunnel

If the SSL server declares Local Network `10.20.1.0/24`, clients receive routes to that subnet over the tunnel. In **split-tunnel**, Internet addresses outside this network continue using the employee machine's normal Internet connection. In **full-tunnel**, most or all traffic—including Internet traffic—routes through the gateway per configuration.

**Do not assume full-tunnel is active** simply because the VPN connects. Full-tunnel may require extra routes, NAT/egress, and DNS policies, while increasing traffic, cost, and risk of disrupting personal connectivity. For administering private ECS instances in a lab, routing only the required management subnets and checking the actual routes installed by OpenVPN suffices.

## 5. Hands-On: Deploying SSL-VPN to SSH into a Private ECS

### 5.1. Preparing the Environment

Exercise goal: from an Internet-connected laptop, SSH to Linux ECS `10.20.1.10` over VPN; the ECS has **no public IP/EIP**.

Prerequisites:

- An Alibaba Cloud account with permissions to create/manage **VPN Gateway**, **SSL server**, **SSL client certificates**, read VPC/vSwitch details, and edit security groups within assigned scope.
- A VPC with CIDR `10.20.0.0/16`, a vSwitch hosting ECS `10.20.1.10`, SSH running on the ECS, and valid OS authentication credentials.
- A laptop with a compatible OpenVPN client, software installation rights, and secure local storage for certificates.
- Region and client location complying with service/regulatory connectivity rules; avoid restricted cross-border paths.
- Budget for VPN Gateway, concurrent connections, and traffic; set appropriate bandwidth caps.

CIDRs and private IPs here are **practice examples**. Verify real CIDRs before creating resources; never commit real private keys to repositories or support logs.

### 5.2. Step 1 — Create VPN Gateway

In the Alibaba Cloud Console:

1. Open **VPN Gateway** and select the exact **Region** hosting your VPC.
2. Create a VPN Gateway, choosing the VPC and vSwitch per product support. In multi-Zone Regions, prepare two vSwitches in two Zones per current guidelines to improve gateway availability.
3. **Enable SSL-VPN**; enable IPsec-VPN only if you genuinely need site-to-site connectivity.
4. Select **Maximum Bandwidth** and **SSL-VPN Connections** based on concurrent user demand. For the lab, e.g., `10` connections.
5. Authorize creation of the VPN Gateway **service-linked role** if prompted.
6. Complete creation, verify the VPN Gateway reaches **Normal** status, and note the public IP assigned to the gateway.

The VPN Gateway provides a public address dedicated to tunnel establishment. **There is no need to buy and attach EIPs to individual ECS instances** for administration over SSL-VPN.

### 5.3. Step 2 — Create the SSL Server

Under **VPN → SSL Servers → Create SSL Server**, select the newly created VPN Gateway and configure:

| Field | Illustrative Value | Purpose |
| --- | --- | --- |
| Name | `admin-ssl-server` | Easy tracking in operations |
| VPN Gateway | Gateway of VPC `10.20.0.0/16` | Tunnel termination point |
| **Local Network** | `10.20.1.0/24` | Access only the admin ECS subnet |
| **Client CIDR Block** | `10.240.240.0/26` | 64 addresses, sufficient for 10 configured connections |
| Protocol | `TCP` (current default value) | OpenVPN transport; UDP may be selected if suitable |
| Port | `1194` (current default) | Public port on VPN Gateway receiving OpenVPN connections |
| Encryption | Tested client/server compatible cipher | Prefer strong, compatible encryption |
| Two-factor Authentication | Recommended for production admin access with eligible IDaaS EIAM | Adds identity-based verification layer |

You can declare **multiple Local Networks** if required, but restrict them to administrative subnets rather than exposing the whole VPC by default. Current SSL server documentation supports up to **five** Local Networks per server; verify current product limits when configuring.

**Protocol and Port must match the client.** Do not rely on older guides assuming UDP/1194 by default: Alibaba Cloud supports TCP or UDP, and documentation as of 24/08/2026 notes **TCP as default**, port `1194`. Changing protocol or major settings requires updating client config/certificate packages per service rules.

### 5.4. Step 3 — Create an SSL Client Certificate

Under **VPN → SSL Clients**, select the Region and SSL server `admin-ssl-server`, and generate a dedicated SSL client certificate for one admin or device, e.g., `admin-laptop-01`.

Download the configuration bundle to the client machine. An Alibaba Cloud SSL client package typically contains:

~~~text
ssl-client-package/
├── ca.crt                  # CA certificate
├── <client-id>.crt         # Client certificate
├── <client-id>.key         # Client private key: protect strictly
└── config.ovpn             # OpenVPN configuration
~~~

**Never expose `<client-id>.key`**. Never send key files over email/group chat, and never put them in Git, public tickets, container images, or logs. Manage keys per user/device identity and security policy.

**Operational note:** a single SSL client certificate can be used by **multiple clients simultaneously**; concurrency is capped by the VPN Gateway configuration, not by certificate count. Therefore, **never share one certificate** if per-user auditing and revocation are needed. Alibaba Cloud notes that **deleting an SSL client certificate** can disconnect all clients currently connected to that SSL server, forcing them to reconnect—even clients using different certificates. Announce and coordinate revocations in production.

### 5.5. Step 4 — Install and Connect OpenVPN from the Admin Machine

On Windows or macOS, install a compatible OpenVPN client, import `config.ovpn` and the downloaded certs/keys, and click **Connect**. On Linux, an example workflow is:

~~~bash
# Example on Ubuntu/Debian; run on an admin laptop with privileges.
sudo apt-get update
sudo apt-get install -y openvpn

# Place the entire client bundle into an admin-only directory.
sudo install -d -m 700 /etc/openvpn/alibaba-admin

# After extracting and copying SSL client files into that directory:
sudo chmod 600 /etc/openvpn/alibaba-admin/*.key
sudo chmod 600 /etc/openvpn/alibaba-admin/config.ovpn

# Run in foreground to inspect auth/TLS or routing errors.
cd /etc/openvpn/alibaba-admin
sudo openvpn --config config.ovpn
~~~

These commands **do not generate new OpenVPN certs or configs**; they only load the bundle issued by Alibaba Cloud. Once connected, the client typically logs `Initialization Sequence Completed`. Adapter names (such as `tun0`) and assigned settings vary by OS/version.

**If connection fails on Windows with OpenVPN 2.6**, Alibaba Cloud documentation advises checking Data Channel Offload (DCO) compatibility and, where applicable, appending `disable-dco` to the end of `config.ovpn`. Apply this only when encountering that specific compatibility error; do not edit configs before checking logs and client-version docs.

### 5.6. Step 5 — Verify Virtual IP and Routes

On Linux:

~~~bash
# Check assigned interface and IPv4 address after connecting.
ip -4 addr show

# Check which interface routes traffic to the private ECS.
ip -4 route get 10.20.1.10

# Inspect routes installed by OpenVPN.
ip -4 route
~~~

Expected outcomes:

- An active VPN adapter with a virtual IP inside **`10.240.240.0/26`**.
- Traffic to `10.20.1.10` routes through the VPN adapter, not the local Wi-Fi gateway.
- Other routes and DNS remain unchanged unintentionally; Internet access still behaves per split/full-tunnel design.

On Windows, PowerShell can inspect routes:

~~~powershell
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4 | Sort-Object DestinationPrefix
Test-NetConnection -ComputerName 10.20.1.10 -Port 22
~~~

If the adapter shows connected yet no route exists to `10.20.1.10`, check the SSL server's **Local Network**, `config.ovpn` contents, client routes, and CIDR overlaps. If routes are present yet no reply returns, inspect the return route next.

### 5.7. Step 6 — Open Exact Permissions on ECS and SSH

In the **ECS Security Group**, allow:

| Direction | Protocol/Port | Source | Reason |
| --- | --- | --- | --- |
| Inbound | `TCP/22` | **`10.240.240.0/26`** | Only clients holding a VPN IP from the pool may attempt SSH |
| Inbound | `ICMP` (optional) | `10.240.240.0/26` | Solely for ping diagnostics when permitted |
| Inbound to RDS | Add no rule from VPN pool | — | Admin laptops should not automatically access databases |
| Outbound | Per ECS policy | Required targets only | Controlled responses and outbound access |

If the ECS sits in a vSwitch with a custom route table, verify the return route **`10.240.240.0/26 → VPN Gateway`**. If the ECS OS firewall blocks SSH, update the firewall for the client pool IP range per administrative policy.

Once OS login credentials are in place:

~~~bash
# From the VPN-connected admin machine (real SSH key managed separately).
ssh -i ~/.ssh/admin_lab_key cloud-admin@10.20.1.10
~~~

**Do not enter an EIP or public ECS IP** in this test. Success proves the private path from laptop through SSL-VPN to the ECS works and the OS/SSH credentials are valid.

**Negative testing:** from a device outside the VPN, attempt TCP/22 directly to the ECS public IP (if there is no public IP, there is no public target), confirming no unneeded admin ports are exposed to the Internet. Over the VPN, try an unapproved port/resource and confirm it is denied by the right rule.

## 6. Security Controls Required in Production

### 6.1. Per-User and Per-Device Authentication

A client certificate grants tunnel access, but if a private key file is copied, someone else can attempt to use it. Mitigations include:

1. Issue **individual certificates** per user or device for traceability and revocation.
2. Enable **2FA** with **IDaaS EIAM** if supported by edition/Region and backed by an enterprise directory.
3. Store and encrypt keys per endpoint policy using screen locks, full-disk encryption, and endpoint management.
4. Restrict who can download certificates, create SSL servers, or modify client pools using **RAM policies**.
5. Never share one OS `root` account or one SSH key across all staff; use individual accounts, keys, or session-management tools.

Alibaba Cloud notes that client certificates **default to a three-year validity period**; schedule expiration audits and re-issuance before expiry. A long validity does not mean keeping an unchanged credential for three years if exposure risk arises.

### 6.2. Networks and Applications Must Be Controlled Separately

- **Restrict Local Networks** to management subnets; avoid exposing the entire VPC purely for convenience.
- **Restrict security groups** to the VPN Client CIDR and exact ports: e.g., SSH `22`, RDP `3389`, internal dashboard HTTPS `443`.
- **Sensitive resources** like RDS, Redis, internal OSS, and secret stores require their own auth, firewalls/whitelists, IAM, and TLS.
- **Do not open RDS to the whole Client CIDR by default**: restrict to operators who genuinely need access, ideally through a bastion or session-audited portal if policy dictates.
- **Use internal domain names and controlled DNS** if admin tools rely on names. If direct IP tests pass yet FQDN fails, diagnose DNS instead of widening network rules needlessly.

**SSL-VPN is a network connectivity layer into the VPC.** It does not turn an arbitrary laptop into a fully trusted device, nor does it provide row-level database permissions or OSS API authorization.

### 6.3. Certificate Revocation and Session Management

When an employee leaves or a laptop is lost:

1. Disable the user identity in the IdP/IDaaS if 2FA is active and revoke console/RAM permissions.
2. Identify the associated SSL client certificate, replacement plan, and colleagues who could be briefly disconnected upon deletion.
3. Delete/rotate the certificate following Alibaba Cloud procedures, having legitimate devices reconnect.
4. Audit SSH keys, OS accounts, bastion access, application credentials, and existing sessions, because revoking VPN access **does not** automatically revoke internal credentials.
5. Inspect logs and active IPs/sessions; verify the revoked user can no longer establish a tunnel.

Remember: **deleting one certificate on an SSL server can drop all active client connections to that server**, not just the owner of that certificate. Plan revocations with operational impact in mind.

## 7. Availability, Scaling, and Cost

### 7.1. Availability and Performance

- When creating a VPN Gateway, select vSwitches across different Zones in the same VPC where the Region permits to leverage the service's redundancy design. This improves gateway availability, though it does not guarantee zero session interruption.
- Monitor **concurrent SSL connections**, **peak bandwidth**, **actual throughput**, and handshake/connection errors. A few users running RDP sessions or transferring large files can saturate capacity.
- Scale up quotas/specs if demand exceeds purchased limits; lowering quotas below active clients can drop sessions. Clients must handle reconnects.
- When a VPC links via CEN/IPsec/Express Connect to other networks, verify route scope and access sources; **do not treat SSL-VPN in one Region as automatic multi-Region connectivity**.
- A single gateway outage can cut off all remote administrators; define an emergency break-glass path via bastion/console per reliability requirements and test it periodically.

### 7.2. Cost

Per current SSL-VPN billing documentation, billable components may include:

| Fee Category | Cost Drivers | How to Control |
| --- | --- | --- |
| **VPN Gateway / SSL-VPN instance** | VPN Gateway configuration and enabled SSL-VPN capability | Deploy in the right Region based on real need |
| **SSL-VPN connection specification** | Configured concurrent connection limit | Size adequately + headroom; monitor and adjust |
| **Data transfer** | Traffic passing through the connection and billable traffic direction | Limit unnecessary bulk downloads; monitor usage |
| **Gateway bandwidth/config** | Bandwidth tier, IPsec + SSL feature combo, and Region | Check current pricing page before upgrading |

Never assume that **zero connected clients means zero cost**. A provisioned VPN Gateway continues incurring package/hourly/spec charges even with zero traffic. After finishing lab exercises, audit remaining resources and billing items.

## 8. Structured Monitoring and Troubleshooting

### 8.1. Three Main Failure Levels

**Level 1 — Cannot establish VPN tunnel.** Check client Internet connectivity, VPN Gateway public IP, SSL server `Protocol/Port`, certificate and private key, 2FA (if enabled), SSL connection limit, and certificate expiration. Check OpenVPN logs and **SSL-VPN connection logs** in the VPN Gateway Console.

**Level 2 — Tunnel is Connected, yet private IPs are unreachable.** Check virtual client IP, routes to Local Network on the laptop, CIDR overlaps, VPC custom route tables, SGs, ACLs, OS firewalls, and return paths. Use **Network Intelligence Service (NIS) Reachability Analyzer** where applicable; when specifying the SSL client source, enter the **private IP assigned to the client by the VPN Gateway**, not the home public IP.

**Level 3 — IP/port connects, yet the application fails.** Check listening services, SSH/RDP accounts, HTTPS certificates, hostnames, DNS, RAM policies, and application authentication. VPN protects transit; it does not create application permissions.

### 8.2. Common Errors Table

| Symptom | Possible Cause | Investigation / Fix |
| --- | --- | --- |
| `TLS Error` / handshake timeout | Mismatched `Protocol` or port, network blocks TCP/UDP, gateway not Normal | Match `config.ovpn` ↔ SSL server, check laptop firewall and Internet |
| `AUTH_FAILED` / 2FA failure | Wrong IDaaS credential, locked account, unsynced 2FA config | Check IDaaS account, 2FA status, auth logs |
| Certificate expired / verify failed | Expired cert, wrong CA/client key file, or rotated certificate | Check expiration, re-issue and download bundle from the right server |
| VPN `Connected`, yet ping to ECS gets no reply | SG blocks ICMP, OS firewall drops, one-way route | Check SG source = Client CIDR, OS firewall, return route to VPN |
| Ping works, yet SSH/RDP fails | TCP/22 or TCP/3389 closed, daemon not listening, bad OS login | Test with `Test-NetConnection` or `nc`, check `ss -lntp` on ECS |
| Laptop loses local Wi-Fi/printer access on VPN | Client CIDR or Local Network overlaps Wi-Fi route | Change client pool/Local Network cleanly, redistribute configs if needed |
| Only ECS in one vSwitch are reachable | Other vSwitch uses a custom route table missing the return route | Check `Client CIDR → VPN Gateway` route in the custom table |
| Internal DNS fails while IP access works | Client lacks proper DNS server or suffix | Configure DNS per supported features; check resolver/split DNS |
| SSL connection quota full | Low concurrent connection limit; dropped clients holding stale sessions | Inspect active SSL clients, clear idle sessions, increase quota if needed |
| Tunnel gets virtual IP, yet cannot reach another Region | Missing routes/CEN or remote network lacks return route to client pool | Trace full path across VPC, CEN, and remote network policies |
| Old clients fail after editing SSL server | Changing Protocol, Compression, or 2FA invalidated old configs/certs | Re-issue/download new certs/configs and reconfigure clients per docs |
| Deleting one user's cert disconnected multiple users | Deleting an SSL client cert drops sessions on the SSL server | Notify staff, distribute valid certs, have clients reconnect |

### 8.3. Basic Linux Diagnostic Commands

On a laptop with OpenVPN installed and connected:

~~~bash
# Assigned virtual IP and route to private ECS.
ip -4 addr show
ip -4 route get 10.20.1.10

# Test SSH port (requires nc/netcat).
nc -vz -w 5 10.20.1.10 22

# If internal DNS needs testing, query using system resolver tools.
getent hosts admin.internal.example
~~~

On the target ECS, via an approved admin path:

~~~bash
# Check whether SSH daemon is listening on port 22.
sudo ss -lntp | grep ':22'

# Check route to client virtual IP (substitute the real assigned IP).
ip -4 route get 10.240.240.6
~~~

Because `ip route get` on the ECS shows only OS-level routing decisions, you must also inspect the **VPC route table** and **security groups** in the Console; never treat OS output as proof that the entire cloud network path is correct.

## 9. Security Comparison: SSL-VPN, RAM, and OS Accounts

Successful remote administration passes through chained control layers:

~~~mermaid
flowchart TD
  U["Employee and device"] --> V{"Valid client cert\nand 2FA if enabled?"}
  V -->|"No"| DENY["No VPN tunnel"]
  V -->|"Yes"| ROUTE{"Route to target subnet\nand return path valid?"}
  ROUTE -->|"No"| UNREACH["Private IP unreachable"]
  ROUTE -->|"Yes"| SG{"Security group + firewall\nallow pool IP and port?"}
  SG -->|"No"| REFUSED["Connection blocked"]
  SG -->|"Yes"| AUTH{"SSH/RDP/app accepts\nuser and permissions?"}
  AUTH -->|"No"| LOGIN["Rejected by app/OS"]
  AUTH -->|"Yes"| OK["Execute controlled admin tasks"]
~~~

- **RAM** governs which cloud identities can create/edit VPN Gateways, modify security groups, read logs, or manage ECS via APIs. RAM does not grant OS SSH login just because a user has `ecs:DescribeInstances`.
- **SSL-VPN** provides network access to private IPs after tunnel authentication. It does not create Linux/Windows users or grant RDS data access.
- **OS and application accounts** govern resources inside the ECS, such as running `sudo`, reading logs, and opening dashboards.
- **Auditing** should combine ActionTrail for cloud API changes, VPN connection logs, IDaaS logs (if used), SSH/RDP logs, and service logs. Do not assume ActionTrail automatically records every shell command typed inside SSH.

## 10. Scenario Exercise and Evaluation Criteria

### Scenario: Operations Team Accessing Private ECS Across Two Zones

A learning platform on Alibaba Cloud has:

- VPC `10.20.0.0/16` in an eligible Region, with ECS `admin-a` (`10.20.1.10`, Zone A) and `admin-b` (`10.20.2.10`, Zone B).
- Neither ECS **has an EIP**, and SSH/RDP ports are not exposed publicly.
- Two groups: `PlatformOps` needs SSH to both ECS instances; `Auditors` only need to view internal dashboard `10.20.1.20:443`.
- Up to 12 employees may be online simultaneously, requiring an adequately sized IP pool.
- Many staff work from home using various Wi-Fi ranges, including `192.168.1.0/24` or `10.0.0.0/24`.

**Tasks:**

1. Diagram laptop → VPN Gateway public IP → SSL server → private ECS; label the roles of `Local Network` and `Client CIDR Block`.
2. Propose a Client CIDR Block providing at least `4 × 12 = 48` addresses; pick a range that does not collide with the VPC, employee LANs, or other routes.
3. If the SSL server only lists Local Network `10.20.1.0/24`, will `admin-b` at `10.20.2.10` appear in client-pushed routes? What must you change?
4. Write security group rules allowing `PlatformOps` SSH access from the VPN pool. For `Auditors`, explain why **sharing one pool and SG rules alone may be insufficient** to separate permissions between the two groups; propose finer-grained controls (bastion, OS/app accounts, 2FA, and network segmentation).
5. Describe the steps to create the VPN Gateway, SSL server, client certs, install OpenVPN, and verify routes, SGs, and SSH.
6. When the client shows `Connected` yet only `admin-a` is reachable, list three layers to check: Local Network, return route on `admin-b`'s vSwitch, and SGs/OS firewall.
7. An employee loses a laptop holding their client private key. Write an incident response procedure covering the certificate, sessions, SSH/RAM identities, and notifying users who may be disconnected.
8. Finance asks whether charges apply when nobody is online. List the fee types to check and how to delete lab resources safely after verifying dependencies.

### Pass Criteria

| Criterion | Expectation |
| --- | --- |
| **Sound architecture** | ECS use private IPs only; VPN Gateway serves as the public tunnel endpoint |
| **Correct CIDR** | Client pool avoids VPC/LAN overlap; provides at least 4 IPs per concurrent connection |
| **Correct routing** | Routes exist for laptop → Local Network and VPC → Client CIDR, checking custom route tables |
| **Sound security** | Certificates are not shared; SGs open exact ports from client pool; OS/app still authenticate |
| **Sound operations** | Includes logging, quota monitoring, cert issuance/revocation process, and failure testing |
| **Accurate scope** | Does not treat VPN as automatic multi-Region connectivity; checks geographic compliance and billing |

### Self-Check Questions

1. Can a home laptop without a static public IPv4 address initiate an SSL-VPN connection?
2. Is the `Client CIDR Block` the employee's home Wi-Fi range or the virtual IP pool assigned by the SSL server?
3. Why should a gateway configured for 20 SSL connections not use a pool with only 32 addresses?
4. If the VPN shows `Connected` yet SSH to an ECS fails, should you immediately open TCP/22 from `0.0.0.0/0`?
5. When an ECS uses a custom route table, is the return route to the Client CIDR always created automatically?
6. Does a single client certificate automatically restrict connections to only one concurrent machine?
7. Can deleting one person's certificate affect other online clients?
8. Does SSL-VPN automatically grant RDS/MySQL or RAM permissions to administrators?

**Answer guide:** (1) Yes, clients initiate outbound connections over the Internet if routes permit; (2) the virtual IP pool; (3) at least `4 × 20 = 80` addresses are required; (4) no—check routes, VPN-source SGs, and OS/app; (5) no, a manual route may be needed; (6) no; (7) yes, active sessions on the SSL server may be dropped; (8) no.

## 11. Summary and Official Documentation

**SSL-VPN on Alibaba Cloud brings remote administrators into a private VPC through a VPN Gateway and certificate-authenticated OpenVPN tunnels.** Correct setup coordinates **Local Network (destination)**, **Client CIDR Block (virtual source)**, **bidirectional routes**, **security groups**, **service/OS accounts**, and **credential lifecycle**. To operate securely, apply least privilege, add 2FA where appropriate, track connection capacity, and build a certificate revocation workflow mindful of active sessions. This forms the foundation for administering ECS, OSS, RDS, and other services in a cloud system with controlled hybrid connectivity.

### Alibaba Cloud Documentation to Consult Before Deployment

- [VPN Gateway — What is SSL-VPN?](https://www.alibabacloud.com/help/en/vpn/sub-product-ssl-vpn/product-overview/what-is-ssl-vpn)
- [VPN Gateway — Connect a client to a VPC over SSL-VPN](https://www.alibabacloud.com/help/en/vpn/sub-product-ssl-vpn/getting-started/connect-a-client-to-a-vpc)
- [VPN Gateway — Create and manage a VPN Gateway instance](https://www.alibabacloud.com/help/en/vpn/sub-product-ssl-vpn/user-guide/create-and-manage-a-vpn-gateway-for-ssl-vpn/)
- [VPN Gateway — Create and manage an SSL server](https://www.alibabacloud.com/help/en/vpn/sub-product-ssl-vpn/user-guide/create-an-ssl-server)
- [VPN Gateway — Create and manage SSL client certificates](https://www.alibabacloud.com/help/en/vpn/sub-product-ssl-vpn/user-guide/create-an-ssl-client-certificate)
- [VPN Gateway — Troubleshoot SSL-VPN connection issues](https://www.alibabacloud.com/help/en/vpn/sub-product-ssl-vpn/support/troubleshoot-ssl-vpn-connection-issues)
- [VPN Gateway — FAQ about SSL-VPN connections](https://www.alibabacloud.com/help/en/vpn/sub-product-ssl-vpn/support/faq-about-ssl-vpn-connections)
- [VPN Gateway — Use Reachability Analyzer](https://www.alibabacloud.com/help/en/vpn/sub-product-ssl-vpn/user-guide/using-path-analysis-for-ssl-vpn)
- [VPN Gateway — SSL-VPN billing rules](https://www.alibabacloud.com/help/en/vpn/sub-product-ssl-vpn/product-overview/billing-rules-for-ssl-vpn)
- [VPN Gateway — SSL-VPN quotas and limits](https://www.alibabacloud.com/help/en/vpn/sub-product-ssl-vpn/user-guide/quotas-for-ssl-vpn/)
