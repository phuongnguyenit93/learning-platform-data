# IPv6 Connectivity and Dual-Stack Deployment

## 1. Context and Objectives

IPv4 remains widely used in enterprise networks and applications, yet IPv4 address space is finite while many modern access networks and devices already support IPv6. An IPv4-only system can face limitations in reachability, address scaling, or user path optimization. **Dual stack** is a model allowing network components and applications to use both **IPv4 and IPv6** during transition phases.

In **CLOUD_PROVIDERS_ALIBABA**, learners build and operate applications on Alibaba Cloud—from accounts, authorization, VPC, ECS, OSS, and databases to containers, serverless, events, monitoring, and cost governance. This lesson in the **VPC Networking Fundamentals** chapter focuses on designing and operating **IPv6 connectivity in Alibaba Cloud VPC** while preserving service for IPv4 clients. The goal is controlled deployment, independent testing of both address families, and avoiding accidental exposure of extra attack surfaces.

After this lesson, learners can:

- Distinguish IPv4, IPv6, dual stack, IPv6-only, and edge vs. end-to-end dual-stack models.
- Describe relationships among **VPC IPv6 CIDR**, **vSwitch IPv6 CIDR**, **ENI/ECS**, **route tables**, **IPv6 Gateway**, and **IPv6 Internet bandwidth**.
- Design paths for internal IPv6 traffic, Internet inbound, and Internet outbound.
- Distinguish DNS `A` and `AAAA` records, and IPv6 support at the load balancer vs. at the backend.
- Add access policies, testing, monitoring, rollback, and cost optimization per address family.
- Practice transitioning a web/API service from IPv4 to dual stack on Alibaba Cloud while preserving IPv4 paths.

> **Technical scope:** IPv6 settings and capabilities depend on region, instance type, service, endpoint, and runtime version. For Alibaba Cloud VPCs as of the reference documentation, the model is **IPv4-only or IPv4/IPv6 dual stack**, not yet pure IPv6-only VPCs. Hands-on steps must verify support in the active region/account and current pricing schedules.

## 2. Sufficient IPv6 Foundations for Cloud Architecture

### 2.1. How Do IPv4 and IPv6 Differ?

| Characteristic | IPv4 | IPv6 |
|---|---|---|
| Address length | 32 bits | 128 bits |
| Notation | Four decimal octets, e.g., `10.20.1.10` | Eight hexadecimal groups (compressible), e.g., `2001:db8:20:1::10` |
| CIDR | e.g., `10.20.0.0/16` | e.g., `2001:db8:20::/48` |
| Addressing in VPC | Usually private IPv4 ranges | VPC receives an IPv6 prefix; addresses are globally unique yet internal-only by default |
| Internet | May require public IPv4/EIP, NAT Gateway depending on path | Requires IPv6 Gateway and Internet permissions/bandwidth; does not traverse IPv4 NAT by default |
| Name resolution | DNS `A` | DNS `AAAA` |
| Diagnostics | `ping -4`, `curl -4` | `ping -6`, `curl -6` |

Addresses like `2001:db8::/32` in this lesson belong to the **documentation-reserved range per RFC 3849**, not addresses to allocate to real resources. In practice, use IPv6 prefixes assigned by Alibaba Cloud from the system or supported pools.

### 2.2. Terminology to Know

- **CIDR/prefix:** `/64` specifies network bit length; an IPv6 `/64` prefix has an enormous address space. Do not transfer IPv4's "/24 for 254 hosts" mental model.
- **Dual-stack host:** an OS or network interface possessing both IPv4 and IPv6, where network services can use both.
- **Dual-stack service:** clients can connect over both address families. This does **not necessarily** require every internal connection to also use IPv6.
- **Link-local address:** `fe80::/10` addresses used for communication on a single link; never use them as public Internet addresses or stable app endpoints.
- **Neighbor Discovery / ICMPv6:** core IPv6 mechanisms including neighbor resolution and Path MTU Discovery messages. Blocking all ICMPv6 can cause hard-to-diagnose connectivity failures.
- **NAT64 / DNS64:** techniques bridging IPv6-only networks to IPv4 destinations; not enabled automatically when turning on dual stack in Alibaba Cloud.
- **Happy Eyeballs:** mechanism some clients use to pick between IPv4 and IPv6 paths when a hostname has both `A` and `AAAA`. Never rely on it to mask a broken IPv6 setup.

### 2.3. Three Levels of Dual-Stack Support

| Level | Path from Client | Path to Backend | When Suitable |
|---|---|---|---|
| **Edge dual stack** | IPv4 or IPv6 clients → dual-stack load balancer/edge | Can remain IPv4 | Starting to serve IPv6 users with minimal backend changes |
| **End-to-end dual stack** | Dual-stack clients and load balancer | ECS/apps and internal flows also have IPv6 | When internal workloads need IPv6 or deep migration is required |
| **IPv6-only workload** | IPv6 only | IPv6 only | Specialized transition model; **do not assume** Alibaba Cloud VPC natively allows IPv6-only |

For most applications already stable on IPv4, **starting with edge dual stack**, observing traffic, and expanding to backends when needed is the most controllable rollout strategy.

## 3. Alibaba Cloud Components Involved in IPv6 Connectivity

### 3.1. VPC, vSwitch, and IPv6 Addressing

For an ECS instance to communicate over IPv6 in a VPC, configuration spans multiple layers:

1. **Region supports IPv6 dual stack.** Do not assume every region and service offers identical features.
2. **VPC has IPv6 enabled.** With system allocation, a VPC typically receives a **/56** IPv6 CIDR; Alibaba Cloud also offers IPAM-based address management where supported.
3. **vSwitch has IPv6 enabled.** A vSwitch receives a **/64** IPv6 prefix within its VPC's scope. Enabling IPv6 on the VPC does not replace checking prefixes on each vSwitch.
4. **ENI/ECS has an IPv6 address.** Check instance family support, IPv6-per-ENI quotas, and assigned addresses.
5. **OS has valid IPv6 configuration.** Depending on image or allocation mode, verify OS-level IPv6 addresses, routes, and stack settings.
6. **Security groups and network paths permit traffic.** IPv4 rules do not automatically become IPv6 rules.

Illustrative addressing table:

| Resource | Illustrative IPv4 | Illustrative IPv6 | Notes |
|---|---|---|---|
| VPC `commerce-prod` | `10.20.0.0/16` | /56 prefix assigned by system/IPAM | Obtain real IPv6 prefix from console/API |
| App vSwitch zone A | `10.20.1.0/24` | One /64 prefix inside VPC | Resides in one zone |
| App vSwitch zone B | `10.20.2.0/24` | Another /64 prefix | Fault-domain separation |
| ECS API A | `10.20.1.10` | One IPv6 from zone A's /64 | Address on ENI |
| ECS API B | `10.20.2.10` | One IPv6 from zone B's /64 | Keeps IPv4 path in parallel |

IPv6 addresses can be allocated and managed by the platform; the examples above intentionally avoid inventing real IPv6 addresses. Plan early: per IPv6 Gateway limit docs, **an IPv6 CIDR enabled on a VPC/vSwitch cannot normally be removed individually**. This is a critical constraint when considering rollback or renumbering.

### 3.2. Route Tables and IPv6 Gateway

A VPC uses route tables to steer traffic. When IPv6 is enabled, internal vSwitch prefix routes enable IPv6 communication within the network; reaching the IPv6 Internet requires an appropriate default route plus Internet permissions/bandwidth.

- **Internal path:** destinations inside VPC vSwitch prefixes follow the VPC's internal IPv6 routes.
- **Internet path:** destination `::/0` typically points to the **IPv6 Gateway** on properly configured route tables.
- **Custom route tables:** if a vSwitch uses a custom route table, verify whether a `::/0` route to the IPv6 Gateway exists; do not assume system-table routes automatically apply to every custom table.
- **VPC/hybrid interconnects:** IPv6 over peering, Transit Router, Express Connect, or other links depends on feature support, CIDRs, and routes on each end. Enabling IPv6 in one VPC does not automatically advertise routes to every other network.

The **IPv6 Gateway** manages IPv6 Internet connectivity for VPC resources per configuration. Alibaba Cloud documentation specifies one IPv6 gateway per VPC in supported scopes. Having a gateway **does not mean** all instances are open to the Internet.

### 3.3. IPv6 Internet Bandwidth and Egress-Only Rules

Alibaba Cloud defaults resource IPv6 addresses to **internal communication** after enabling IPv6 on a VPC/vSwitch. For an ECS to communicate over the IPv6 Internet, you must enable **IPv6 Internet bandwidth** for that IPv6 address and configure appropriate routes, security groups, and host firewalls.

If a workload only needs to **initiate outbound connections to the Internet** (e.g., calling an IPv6 partner service), you can use an **egress-only rule** on the IPv6 Gateway per product conditions to block Internet-initiated inbound connections. This is not equivalent to NAT66; the instance retains its own IPv6 address while the gateway enforces connection-direction policy.

| Purpose | Approach | Notes |
|---|---|---|
| ECS ↔ ECS IPv6 within VPC | VPC/vSwitch IPv6, ENI, and internal routes | Does not require purchasing IPv6 Internet bandwidth by default |
| ECS calling public IPv6 target | IPv6 Gateway, enable Internet bandwidth for IPv6, `::/0`, proper egress rules | Use egress-only if Internet-initiated inbound should be blocked |
| Internet directly hitting ECS IPv6 | Enable Internet bandwidth, `::/0`, inbound SG/host firewall, app listening on IPv6 | Enable only for genuinely public endpoints |
| Internet reaching website via dual-stack ALB | Provision/configure **dual-stack ALB** and enable ALB IPv6 Internet per instance type | ALB's IPv6 Internet workflow can **differ** from ECS via IPv6 Gateway |
| App only needs IPv6 clients to reach API | Edge dual stack; backend can remain IPv4 | Verify backend path supported by load balancer and product |

## 4. Designing Dual-Stack Architecture for Applications

Suppose a Spring Boot backend on ECS serves an e-commerce API using RDS and OSS, and must accept both IPv4 and IPv6 clients. Conceptual diagram:

```mermaid
flowchart TB
    V4["IPv4 Client"]
    V6["IPv6 Client"]
    DNS["DNS: A and AAAA or CNAME per endpoint"]
    ALB["Dual-stack ALB: HTTPS 443"]
    V4 --> DNS
    V6 --> DNS
    DNS --> ALB

    subgraph VPC["Alibaba Cloud VPC - IPv4 + IPv6"]
        subgraph ZA["vSwitch Zone A"]
            APP1["Spring Boot ECS A - IPv4 + IPv6"]
        end
        subgraph ZB["vSwitch Zone B"]
            APP2["Spring Boot ECS B - IPv4 + IPv6"]
        end
        DB[("RDS - endpoint per actual support")]
        GATE["IPv6 Gateway"]
    end

    ALB --> APP1
    ALB --> APP2
    APP1 --> DB
    APP2 --> DB
    APP1 -. "IPv6 outbound when permitted" .-> GATE
    APP2 -. "IPv6 outbound when permitted" .-> GATE
    GATE --> OUT["External IPv6-capable services"]
```

Three distinct paths appear in this diagram:

1. **Client → ALB:** ALB accepts IPv4 or IPv6 depending on IP version config, listeners, and Internet accessibility. This is **publishing the service**.
2. **ALB → ECS:** may traverse IPv4 or a product-supported mechanism; **do not infer** that backends must accept IPv6 solely because ALB accepts client IPv6.
3. **ECS → IPv6 Internet:** a separate outbound connection requiring `::/0` routing, IPv6 Internet bandwidth, and matching gateway/security group policies. Independent of whether the backend is published via ALB.

When connecting to RDS, OSS, caches, queues, or Alibaba Cloud APIs, check whether **each individual endpoint** supports IPv6 in the selected region and connection mode. Keep IPv4 for dependencies that lack IPv6 support or have no reason to switch. Moving to dual stack does not force migrating every database link to IPv6 in a single release.

### 4.1. Two Deployment Options

**Option A — Dual stack at the public entry tier:**

- Use an ALB or edge product supporting IPv4/IPv6.
- IPv6 clients connect to the edge; backends/DB stay on private IPv4 as before.
- Minimal application changes; ideal for initial rollout.
- Parse logs to capture real client IPs and enforce IPv6 rate limiting/WAF properly.

**Option B — Dual stack extended to the backend tier:**

- Enable IPv6 on VPC, vSwitches, and ENIs/ECS; update security rules and OS settings as needed.
- Applications can listen on IPv4 + IPv6; service discovery and health checks must be compatible.
- Independently test connections to caches, message brokers, databases, observability systems, and partners.
- Higher complexity across network policies, firewalls, dependencies, and monitoring.

Choose Option A if the sole goal is opening connectivity for IPv6 end users. Choose Option B when internal IPv6 communication, IPv6 partner systems, or a long-term network transition strategy requires it.

## 5. DNS: Publishing A/AAAA Without Breaking IPv4

DNS determines **whether clients attempt to connect over IPv6**. Having an IPv6 address on ECS without publishing a hostname does not expose an IPv6 Internet service; conversely, adding `AAAA` too early can break clients if the IPv6 path is incomplete.

| Record Type | Result | Illustrative Example |
|---|---|---|
| `A` | Hostname → IPv4 | `api.example.com → 203.0.113.10` |
| `AAAA` | Hostname → IPv6 | `api.example.com → 2001:db8::10` |
| `CNAME` | Hostname → target hostname | `api.example.com → my-alb.example.net` |

IPs in the table belong to documentation ranges; `example.com` is illustrative. For ALBs and edge services with an **Alibaba Cloud-provided DNS name**, follow product DNS guidance—typically `CNAME` or an equivalent alias mechanism—instead of assuming a static IP will never change. Avoid putting `A`/`AAAA` and `CNAME` on the same hostname where DNS rules forbid it.

A solid publishing workflow:

1. Prepare a test hostname, e.g., `ipv6-test.example.com`, without touching the production hostname.
2. Test IPv4/IPv6 from real clients using `curl -4` and `curl -6`.
3. Measure TLS handshake, HTTP status, latency, and logs for each address family.
4. Confirm the TLS certificate matches the hostname, the listener receives IPv6, and backend health checks stay green.
5. Publish compatible records for the production hostname after verification; track request rates and errors by `ip_family`.
6. To roll back DNS, remove/adjust `AAAA` or public IPv6 settings per plan; account for DNS TTL caching and check both client caches and recursive resolvers.

**Note:** `AAAA` provides only name resolution; it does not replace security groups, Internet bandwidth, listeners, or routes.

## 6. Network Security: Evaluating IPv4 and IPv6 in Parallel

Enabling dual stack adds a second path into the system. An IPv4 rule like `0.0.0.0/0` does not create an equivalent IPv6 rule, and `::/0` means **all IPv6 sources**—exercise caution before putting it into inbound rules.

### 6.1. Suggested Rule Matrix

| Location | IPv4 | IPv6 | Purpose |
|---|---|---|---|
| Public ALB inbound HTTPS | Allow TCP/443 from required sources | Allow TCP/443 from required IPv6 sources | Web serving; apply WAF/rate limiting per product |
| Backend API ECS behind ALB | Restrict to LB/backend sources | Open IPv6 only if ALB/service actually sends IPv6 to backends | Avoid direct public exposure of API ECS unnecessarily |
| SSH/RDP/bastion | Specific admin sources only | Specific IPv6 admin sources only, or keep closed | Avoid wide-open public management ports |
| RDS/cache | App private CIDRs/SGs only | Private IPv6 path only if service supports and requires it | Never expose data stores to the Internet |
| ECS outbound Internet | Per use case | IPv6 Internet bandwidth, routes, and egress-only if needed | Block unsolicited inbound, scope egress |

ECS security groups manage `ICMPv4` and `ICMPv6` separately. Never blindly block all ICMPv6, since certain message types handle Neighbor Discovery, Path MTU Discovery, and network operation. Design rules by message type and testing needs; Linux/Windows host firewalls represent yet another layer.

Check **network ACLs** (if deployed), routes, security groups, OS firewalls, and load balancer/WAF rules. Valid security at one layer can still be blocked at another. For VPC peering or hybrid links, check permissions and routes in **both directions**.

### 6.2. Typical Migration Mistakes

- Allowing IPv4 `443` while forgetting IPv6 `443`; IPv6 clients time out.
- Opening `::/0` for SSH just to "test quickly" and forgetting to revoke it.
- Blocking all ICMPv6, causing large-MTU drops or broken connectivity on some paths.
- Logging client IPs in app code without handling IPv6 or proxy headers; anti-abuse systems break.
- Opening direct IPv6 Internet on ECS even though architecture requires all inbound via ALB/WAF.
- Assuming "IPv6 addresses are global so they are public by default"; in Alibaba Cloud VPC, **public Internet access must be enabled and controlled separately**.

## 7. Steps to Deploy Dual-Stack ECS on Alibaba Cloud

The procedure below follows dependency order. Screen/action names may vary; apply only in supported regions, images, and instance families.

### Step 1 — Inventory and Plan

Identify VPC/region, all vSwitches, route tables (system or custom), ECS/ENIs, security groups, ALBs, public DNS, and service dependencies. Clarify requirements: internal IPv6, outbound IPv6, or inbound IPv6. Estimate Internet bandwidth fees, IP/ENI quotas, and observability complexity.

### Step 2 — Enable IPv6 on VPC and vSwitches

In the VPC console, select system or IPAM IPv6 allocation where supported and confirm the VPC prefix. Enable IPv6 on relevant vSwitches, checking `/64` prefixes and clean allocation across zones. Record VPC ID, vSwitch ID, CIDRs, and owner. **Do not treat enabling the prefix as easily reversible**, given the constraint against removing CIDRs once activated described in product docs.

### Step 3 — Assign IPv6 to ECS/ENIs

In the ECS console, assign IPv6 addresses to supported ENIs/instances; check IPv6-per-ENI limits and assigned records in the console. Log into the OS over a secure admin channel and verify `ip -6 addr` or equivalent tools. If the OS has not acquired the address yet, follow Alibaba Cloud documentation for your image/distribution and allocation mode.

### Step 4 — Test Internal Routes

Inspect IPv6 routes for vSwitch prefixes. From ECS A, test IPv6 connectivity to ECS B in the same VPC per permitted security groups. If it fails, distinguish **missing address**, **missing route**, **blocked by policy**, and **app not listening on IPv6** before touching the Internet Gateway.

### Step 5 — Enable IPv6 Internet Only When Needed

For ECS instances requiring IPv6 Internet access, verify the IPv6 Gateway, `::/0` route (especially if the vSwitch uses a custom route table), enable IPv6 Internet bandwidth for target addresses, and configure rules. If outbound-only, evaluate **egress-only rules**. Avoid enabling public IPv6 on databases, admin hosts, or instances that do not need Internet access.

### Step 6 — Configure Application and Public Entry

Determine whether the app needs an IPv6 listener on ECS; if so, configure bind address, TLS, and host firewall. If using a dual-stack ALB, separately inspect the ALB's IPv6 mode: a `DualStack` ALB may not yet expose **public IPv6** if its IPv6 network mode remains private; enable ALB IPv6 Internet per ALB type as needed. Never assume public IPv4 automatically implies public IPv6.

### Step 7 — Test Per Address Family Before Enabling Production DNS

Run `curl -4` and `curl -6` against the test hostname, checking TLS/health, logs, metrics, and timeouts. Add public DNS only once the IPv6 path works. Keep IPv4 active throughout dual-stack operation, managing changes via IaC/change requests.

## 8. Diagnostic Commands on Linux and from Clients

The examples below are for authorized test environments. Interfaces may be `eth0`, `ens*`, or other OS-specific names; never hardcode interface names in automation scripts without checking.

```bash
# 1. Inspect IPv4 and IPv6 on a Linux instance
ip -4 address show
ip -6 address show

# 2. Inspect routing tables for both address families
ip -4 route show
ip -6 route show

# 3. Inspect TCP listening services
ss -lnt

# 4. Check DNS resolution
dig A api.example.com +short
dig AAAA api.example.com +short

# 5. Force HTTPS connections over each address family
curl -4 -I --connect-timeout 5 https://api.example.com/health
curl -6 -I --connect-timeout 5 https://api.example.com/health

# 6. Test ICMPv6 path (meaningful only when peer/rules permit)
ping -6 -c 3 2001:db8::10
```

**Note:** `2001:db8::10` is an RFC 3849 documentation example; do not expect `ping` to succeed outside a simulated lab. `/health` and hostnames are placeholders; replace with valid test endpoints. Some hosts lack `dig` pre-installed or have different `ping`/`curl` flags; adjust per OS.

### 8.1. Layer-by-Layer Result Interpretation

| Observation | What It Tells You | Next Check |
|---|---|---|
| No global IPv6 address visible on ENI/OS | Allocation or host config issue | Check VPC/vSwitch IPv6, ENI assignment, image, instance limits |
| IPv6 exists yet `ip -6 route` lacks destination path | Routing / route table issue | Check vSwitch prefix, `::/0`, custom table, IPv6 Gateway |
| `dig AAAA` is empty | Hostname does not publish IPv6 | Check DNS record / ALB DNS; do not yet blame server IPv6 |
| `curl -4` succeeds, `curl -6` times out | IPv6 path does not reach endpoint | Check ALB public IPv6, security group, bandwidth, route, listener |
| `curl -6` connects yet returns HTTP 5xx | IPv6 infra reaches app; error likely in backend | Check traces, database/downstream, app logs |
| TLS fails on IPv6 while IPv4 succeeds | TLS/SNI/listener configuration may differ | Compare hostnames, certificates, listeners, termination |
| Internal IPv6 OK, public IPv6 fails | Internet path or inbound/outbound permission issue | Check Internet bandwidth, gateway/route/egress-only, SG |
| Fails only for one ISP/client device | External network path, MTU, or resolver issue | Compare access networks and packets/metrics; avoid blaming DNS prematurely |

**Testing tip:** running plain `curl https://api.example.com` without forcing an address family lets the client fall back to IPv4, so the test **does not prove** IPv6 works. Always test both explicitly and record the family in logs.

## 9. Spring Boot and Application Services in Dual Stack

For a Java app to accept IPv6 requests, all of these must hold simultaneously:

- The OS has IPv6 enabled and valid interfaces/routes.
- The listener binds to IPv6 (often `::` or an unrestricted address family depending on Java/OS/server).
- ECS security groups, host firewalls, and load balancers reach the listener.
- The application does not force all outbound connections to IPv4.
- Dependencies such as RDS/Redis/OSS are reached via endpoints supporting the intended address family.

**Do not assume `0.0.0.0` and `::` are identical.** Binding to `0.0.0.0` is an IPv4 wildcard; `::` is an IPv6 wildcard whose ability to accept IPv4-mapped sockets depends on OS/JVM settings. Verify using `ss` and real connection tests rather than guessing from config files alone.

Example Spring Boot port and actuator config—**does not guarantee dual stack on its own**:

```yaml
# application.yml
server:
  port: 8080

management:
  endpoints:
    web:
      exposure:
        include: health,info
```

Check where the app is listening with `ss -lnt`; if setting a custom bind address, re-test both IPv4 and IPv6. Never expose actuator ports to the Internet solely for health checks. For Java HTTP clients, use valid hostnames/URLs so resolvers and libraries select families naturally, and configure explicit timeouts.

### 9.1. Application Issues to Fix When IPv6 Appears

| Issue | Symptom | Fix |
|---|---|---|
| Regex validating only `x.x.x.x` | Rejects users' IPv6 addresses | Use a standard IP parser library; store in proper binary/canonical form |
| IP column too short | Truncates addresses and breaks audits | Design schema to hold both IPv4/IPv6 (e.g., wide enough for canonical IPv6 strings) |
| Concatenating IP and port with `:` | Malformed URLs with IPv6 | Use `[2001:db8::1]:443` syntax in URLs and URI builders |
| String-based IP rate limiting | Bypassed via alternate IPv6 notations | Canonicalize addresses; consider prefix grouping per business policy |
| IPv4-only whitelists | IPv6 clients or partners blocked | Separate IPv4/IPv6 lists and review policy |
| Misreading client IP behind proxy | Logs show ALB IP or trust spoofed headers | Configure trusted proxy/headers per ALB and framework docs |
| IPv4-only health checks | Misses IPv6-only outages | Run synthetic health checks on both families |

Choosing IPv4 vs. IPv6 on outbound calls depends on DNS and library behavior. Do not blindly set `java.net.preferIPv4Stack=true` and assume the app is ready for IPv6; inspect JVM flags and network stack settings when troubleshooting.

## 10. Containers, ACK, and Serverless: Specific Notes

When workloads run on ACK or managed container platforms, extra network layers apply: node addresses, Pods, Services, CNI, Ingress, and LoadBalancers. **An ECS node having IPv6** does not prove **Pods and Services support dual stack**. Verify Kubernetes version, CNI, cluster type, region, and exact Alibaba Cloud ACK capabilities.

For SAE, Function Compute, API Gateway, or serverless services:

1. Verify whether public endpoints support inbound IPv6.
2. Verify whether VPC paths and dependencies support IPv6 or are IPv4-only.
3. Ensure subnets/vSwitches, security policies, and DNS match the actual runtime.
4. Check quotas, runtime lifecycle, logs, and rollback steps before enabling in production.

Likewise, OSS, RDS, Redis/caches, message queues, and event buses vary in IPv6 support **by product and endpoint**. Never conclude "since the VPC has IPv6, every Alibaba Cloud service endpoint accepts IPv6." Keep IPv4 paths for unverified dependencies.

## 11. Phased Production Rollout Process

Production network changes should be staged so faults can be isolated and rolled back within the change window.

```mermaid
flowchart LR
    AUDIT["Inventory & support checks"]
    LAB["Lab VPC / IPv6 test"]
    EDGE["Enable dual stack at edge"]
    PROBE["Synthetic IPv4 & IPv6"]
    DNS["Roll out production DNS/traffic per plan"]
    OBS["Monitor metrics by ip_family"]
    BACK["Rollback & investigate"]
    DONE["Stabilize then expand internally"]
    AUDIT --> LAB --> EDGE --> PROBE
    PROBE -->|"Pass"| DNS --> OBS
    PROBE -->|"Fail"| BACK
    OBS -->|"Errors"| BACK
    OBS -->|"Meets SLO"| DONE
```

### Phase 0 — Define Success Criteria

Pick clear SLOs and criteria—for example, **exercise assumptions**: `p95 HTTPS < 500 ms`, HTTP error rate `< 1%` across both IPv4/IPv6, recovery within the change window. These numbers are **not** default Alibaba Cloud guarantees; measure against your load and client regions. Build a test matrix of devices/ISPs/regions/clients covering IPv4-only, dual-stack, and IPv6-preferred networks.

### Phase 1 — Build and Test in Non-Production

Create/enable a dual-stack VPC in a supported region; allocate prefixes to vSwitches and IPv6 to ENIs, and test security groups, internal routes, and Internet access if needed. Use test endpoints without pulling logs containing real customer data. Test DNS `AAAA`, TLS, host routing, Java outbound, and ICMPv6/path MTU.

### Phase 2 — Enable IPv6 at the Entry Point

Configure a dual-stack ALB or supported edge product. Check exact steps to enable public IPv6 for **ALB**. Keep backends on IPv4 if the goal is solely serving IPv6 clients. Configure WAF, logging, IP allowlists, and rate limiting for both address families. Measure `curl -4`, `curl -6`, and distributed synthetic probes separately.

### Phase 3 — Roll Out Production DNS

Pick an appropriate change window; verify public IPv6 status, TLS certificates, and logging. Publish records using product-supported DNS methods. Keep `A`/IPv4 active and monitor traffic from both IPv4 and IPv6 clients. Save pre-change DNS states and deployed infra parameters for rollback.

### Phase 4 — Expand into the Backend (If Needed)

Only when required: configure ECS/ACK/apps to receive IPv6, update dependencies, and test functionality, performance, and security. Migrate components in dependency order rather than flipping every service at once.

### Phase 5 — Post-Rollout Review

Summarize traffic split across both families, errors by ISP/region, latency, network logs, IPv6 bandwidth charges, open rules, and newly created resources. Finalize ops docs, dashboards, runbooks, and review schedules.

## 12. Rollback and Hard-to-Reverse Changes

Rollback plans must distinguish **public serving paths** from **VPC addressing configurations**:

- If errors occur only on public IPv6, you can **withdraw public IPv6 hostname records**, adjust ALB/public IPv6 config, or restrict access per approved procedures while IPv4 continues serving. Account for DNS TTLs, resolver caches, and active connections.
- If errors lie in the application, roll back the deployment, rules, or listeners to a known-good state; verify recovery with metrics/traces.
- If errors lie in custom route tables, check `::/0`, internal routes, and dependencies before editing. Route changes can affect many instances in the same vSwitch.
- **Do not treat disabling VPC/vSwitch IPv6 as a simple rollback button.** Once activated, IPv6 prefixes carry removal constraints noted in product limit docs; changing addressing architecture may require resource-replacement plans.
- Before major edits, save IaC plans, config snapshots, related data, and backup management access paths.

A rollback is complete only after re-verifying **IPv4 health, updated IPv6 target state, error rates, latency, and real business flows**—not merely seeing green icons in the console.

## 13. System Observability by `ip_family`

Lumping IPv4 and IPv6 into one aggregate metric hides IPv6-only outages. Add an `ip_family=4|6` label to edge measurements, only where log/metric fields reliably identify the family.

| Signal | What to Monitor | How Anomalies Appear |
|---|---|---|
| Traffic | Requests/sec and bandwidth split by IPv4/IPv6 | IPv6 suddenly drops to 0 after DNS update |
| Availability | Synthetic `curl -4` and `curl -6` results | IPv4 OK while IPv6 times out |
| Latency | p50/p95/p99 TLS+HTTP by family and region | IPv6 p95 spikes for one specific ISP |
| HTTP errors | 4xx/5xx by family | 403 from IPv6 allowlist, 5xx from backend |
| Connection errors | DNS, TCP timeout, TLS, retransmissions | Distinguishes DNS from routing/listener issues |
| Security events | Rule edits, deny logs, WAF/rate limits | Unintended `::/0` exposure |
| Infrastructure | IPv6 Gateway Internet bandwidth, quotas, ALB metrics | Bandwidth nearing cap or cost spikes |
| Dependencies | Errors to RDS/OSS/queues by endpoint and family | API healthy yet downstream lacks IPv6 support |

Leverage **CloudMonitor**, **Simple Log Service (SLS)**, **ARMS**, and load balancer logs as supported. Never assume every service metric automatically labels IPv4 vs. IPv6; where missing, run separate synthetic checks or log a normalized family field in app/proxy logs. Never log tokens, cookies, or personal data solely for network debugging.

## 14. Cost and Capacity When Using IPv6

IPv6 expands reachability, yet does not eliminate Internet charges. In Alibaba Cloud, certain capabilities require **enabling IPv6 Internet bandwidth** per address/resource; charges may accrue by bandwidth or data transfer depending on option, alongside ALB, logging, monitoring, and cross-service traffic fees.

| Item | Cost Question | Guidance |
|---|---|---|
| IPv6 Internet bandwidth | Which addresses genuinely need IPv6 Internet? Which billing mode? | Enable only where needed and measure egress |
| IPv6 Gateway | Which configurations fall under billing scope? | Check regional pricing/quotas |
| Public dual-stack ALB | How is ALB public IPv6 billed/limited? | Compare against current edge setup |
| Traffic & data transfer | Did outbound or cross-region volume shift? | Review billing per resource/traffic type |
| Observability | Did log, metric, or trace volume grow? | Tune retention and sampling |
| Availability | Are extra replicas, test endpoints, or multi-region probes needed? | Tie to SLOs and rollout plan |

Never put a fixed price figure into long-term design without confirming date, region, payment method, and resource type. Set budget alerts for test environments and avoid leaving test public-bandwidth allocations running indefinitely.

## 15. Hands-On Scenario: Enabling IPv6 for a Java API

**Context:** an e-commerce app has a Spring Boot API, two ECS instances across two zones behind an ALB, RDS as database, and OSS for images. Currently customers access via IPv4 only. The team wants to serve IPv6 users without altering RDS connectivity in the first phase.

### 15.1. Design Requirements

- Preserve existing stable IPv4 API paths.
- Customers can connect over HTTPS via IPv6 if their network supports it.
- Do not expose direct public IPv6 on RDS, caches, or backend ECS instances.
- Provide dashboards separating IPv4 and IPv6 error rates and latency.
- Have a rollback path if IPv6 errors exceed pilot thresholds.
- Every new IPv6 charge has an owner and budget alert.

### 15.2. Proposed Design

**Initial phase:** configure a **dual-stack ALB at the edge**, enable ALB IPv6 Internet per product guide, and configure HTTPS listeners and networking. Keep ALB → ECS and ECS → RDS/OSS on existing supported paths. Use a test domain to verify real IPv6 traffic, then switch production DNS in a change window. Because ECS instances do not need to initiate direct IPv6 Internet calls, **do not mechanically enable IPv6 Internet bandwidth on every ECS**.

**Later phase (if internal needs arise):** enable IPv6 on VPC/vSwitches, assign addresses to ECS, add SG/OS/firewall rules, and test cross-zone connectivity. Enable IPv6 outbound/egress-only only if the API genuinely needs to call IPv6 partners over the Internet.

### 15.3. Deployment Checklist

- [ ] Region and ALB/ECS products support required IPv6 capabilities.
- [ ] Documented VPC/vSwitch, IPv4 CIDR, IPv6 CIDR, route tables, and owners.
- [ ] Verified ALB type and separate public IPv6 status; HTTPS listener operational.
- [ ] Backends and databases accept only required paths.
- [ ] Test DNS resolves `A`/`AAAA` or `CNAME` properly per ALB.
- [ ] `curl -4` and `curl -6` both succeed from matching test networks.
- [ ] Security groups/WAF/host firewalls and ICMPv6 reviewed appropriately.
- [ ] Synthetic probes, dashboards, and alerts active for traffic/errors/p95 by family.
- [ ] DNS/entry-point rollback plan, executor, and trigger thresholds documented.
- [ ] Costs recorded and lab resources cleaned up after testing.

### 15.4. Sample Test Matrix

| Test | Expected Result |
|---|---|
| IPv4-only client calls API | Continues succeeding |
| IPv6-capable client forces `curl -6` | HTTPS and business response succeed |
| `dig A` and `dig AAAA` | Reflects active DNS/ALB design |
| IPv6 client calls disallowed endpoint | Blocked per policy |
| Backend ECS without public IPv6 | Cannot receive Internet-initiated direct connections |
| Simulated public IPv6 outage | IPv6 alert fires; IPv4 path continues serving |
| Rollback DNS record / ALB config | Restores baseline behavior after TTL, confirmed by probes |

## 16. Common Misconceptions

| Misconception | Accurate Understanding & Fix |
|---|---|
| "Enabling IPv6 on the VPC gives ECS IPv6 Internet access." | Must assign IPv6 to ENIs, configure OS, routes, Internet bandwidth, and security per flow type |
| "An IPv6 global address means the host is already public." | In Alibaba Cloud VPC, IPv6 defaults to internal-only until Internet bandwidth is enabled |
| "IPv4 security groups apply automatically to IPv6." | Must review separate IPv6 rules, especially `::/0` sources |
| "Dual-stack ALB means all backends are dual-stack." | Client-facing protocol family and backend path are two separate scopes |
| "Dual-stack ALB already has public IPv6 when IPv4 is public." | Must check ALB public IPv6 status per product feature |
| "Just add AAAA first and verify later." | DNS `AAAA` makes clients try IPv6; test networking, TLS, and health before publishing |
| "IPv6 doesn't need firewalls." | Requires inbound/outbound restrictions, auditing, and host protection just like IPv4 |
| "Block all ICMPv6 to be safe." | Can break neighbor discovery and MTU; filter by exact message type |
| "If VPC has IPv6, OSS/RDS/ACK automatically support IPv6." | Support per endpoint/service and region must be verified individually |
| "Rollback just means turning off IPv6 everywhere." | VPC/vSwitch IPv6 prefixes have hard-to-reverse removal limits; prioritize rolling back public paths |
| "Plain curl succeeding proves dual stack works." | Must explicitly test both `curl -4` and `curl -6` |

## 17. Review Questions

1. How does dual stack differ from IPv6-only? Why can an application support IPv6 clients while backends still run IPv4?
2. What are the minimum conditions for two ECS instances to communicate over IPv6 in the same Alibaba Cloud VPC?
3. What distinct roles do IPv6 Gateway, the `::/0` route, and IPv6 Internet bandwidth play?
4. Why should you check custom route tables when enabling IPv6 Internet on ECS?
5. What is the difference between an egress-only rule and opening direct inbound IPv6 Internet to ECS?
6. Why can adding `AAAA` to a hostname before configuring ALB/public paths break a subset of users?
7. Does RDS need IPv6 enabled immediately when deploying edge dual stack on ALB? Explain.
8. What happens in a Java app logging client IPs into a 15-character column after switching to dual stack?
9. Why should health checks and alerts separate IPv4 and IPv6 instead of measuring only total requests?
10. During a production IPv6 incident, which component would you roll back first and which signals confirm recovery?

## 18. References and Applicability Limits

The official sources below help verify procedures, regional support, quotas, and current billing schedules:

- [Alibaba Cloud VPC — Enable IPv6 for a VPC](https://www.alibabacloud.com/help/en/ipv6-gateway/user-guide/enable-ipv6-for-a-vpc)
- [Alibaba Cloud ECS — Enable IPv6 for ECS instances](https://www.alibabacloud.com/help/en/ecs/user-guide/step-1-create-a-vpc-that-supports-ipv6-addressing-step-1-create-a-vpc-that-supports-ipv6-addressing)
- [Alibaba Cloud IPv6 Gateway — Create and manage an IPv6 Gateway](https://www.alibabacloud.com/help/en/ipv6-gateway/user-guide/create-and-manage-an-ipv6-gateway/)
- [Alibaba Cloud IPv6 Gateway — IPv6 Internet bandwidth](https://www.alibabacloud.com/help/en/ipv6-gateway/user-guide/enable-and-manage-ipv6-internet-bandwidth)
- [Alibaba Cloud IPv6 Gateway — Egress-only rules](https://www.alibabacloud.com/help/en/ipv6-gateway/user-guide/create-and-manage-an-egress-only-rule)
- [Alibaba Cloud IPv6 Gateway — Limits](https://www.alibabacloud.com/help/en/ipv6-gateway/product-overview/limits)
- [Alibaba Cloud VPC — Route tables](https://www.alibabacloud.com/help/en/vpc/vpc-route-table/)
- [Alibaba Cloud ECS — Security group rules](https://www.alibabacloud.com/help/en/ecs/user-guide/security-group-rules)
- [Alibaba Cloud ALB — EnableLoadBalancerIpv6Internet](https://www.alibabacloud.com/help/en/slb/application-load-balancer/developer-reference/api-alb-2020-06-16-enableloadbalanceripv6internet)
- [Alibaba Cloud DNS — Add DNS records](https://www.alibabacloud.com/help/en/dns/pubz-add-parsing-record)

**Reference date:** November 2026. Product documentation evolves over time; before production deployment, verify availability in your active region, version, quotas, and configuration.

Successful IPv6 connectivity is the result of **right addressing + right routes + right policies + right listeners + right DNS + independent testing of both address families**. Dual-stack design on Alibaba Cloud should start from client and workload requirements, expand in phases, protect Internet paths, measure both IPv4 and IPv6, and prepare rollback plans suited to VPC constraints.
