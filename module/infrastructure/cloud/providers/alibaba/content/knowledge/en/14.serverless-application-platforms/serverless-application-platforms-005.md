# Connecting Functions to a VPC and Private Data Services

## 1. The Problem: Event-Driven Functions Need Access to Internal Data

An online store uses **Alibaba Cloud Function Compute (FC 3.0)** to process events after customers upload product images to **Object Storage Service (OSS)**. The function must read order metadata from **ApsaraDB RDS**, check cache/sessions in **Tair (Redis-compatible)**, store results in OSS, and occasionally call partner APIs. RDS and Tair only expose a **private endpoint** inside a **Virtual Private Cloud (VPC)**; you cannot simply pick a public IP address and expect the function to connect.

To get this right, distinguish four questions:

1. How is the function **triggered/invoked**: HTTP, SDK, OSS/MNS/EventBridge, or schedule?
2. Is the function's runtime allowed to **send outbound connections into the VPC** containing RDS/Tair/NAS?
3. Does the target service **permit the source IP, port, user, and credentials** of the function?
4. When concurrency scales up, can **vSwitch IPs, ENIs, DB connections, Redis clients, NAT, and budget** handle the load?

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build Alibaba Cloud applications spanning RAM, VPC, ECS, OSS, and databases through containers, serverless, and event integration, while practicing security, scalability, monitoring, and cost control. This lesson in the **Serverless and Application Platforms** chapter uses **Function Compute 3.0** as the representative Function-as-a-Service model.

### Learning Objectives

- Explain why **Function Compute network egress**, **VPC access**, **Internet access**, and **VPC-only invocation (ingress)** are distinct controls.
- Choose the proper **Region, VPC, vSwitch, Availability Zone (AZ), security group, and RAM role**.
- Connect functions to **RDS MySQL/PostgreSQL**, **Tair/Redis**, private HTTP services, **NAS**, and **OSS** over the right network paths.
- Design whitelists, TLS, secrets, database authentication, and least privilege.
- Compare Internet egress via **default network interface** vs. **Internet NAT Gateway + static EIP**.
- Size network capacity and IP addresses as function instances/concurrency scale; protect RDS with connection pooling and quotas.
- Test connectivity with a Python probe, diagnose 400/403/429/timeout/DNS errors, and monitor cold starts and costs.
- Build an acceptance, rollback, and hands-on runbook **without exposing databases to the Internet**.

**Scope and assumptions:** Examples assume an authorized account/sandbox in a Region supporting FC/VPC/RDS. Resource IDs, IP addresses, prices, counts, and policies are **illustrative**, not direct production configurations or quotes.

## 2. Distinguishing Functions, VPCs, vSwitches, ENIs, and Private Services

| Component | Role | Common misconception |
| --- | --- | --- |
| **Function Compute** | Runs handlers on events/requests, automatically creating/reusing execution environments | Functions are not ECS instances sitting inside your VPC by default |
| **VPC** | Logical private network within a Region | Having a VPC does not mean every service is reachable |
| **vSwitch** | Subnet inside an AZ within a VPC, allocating private IPs | vSwitches cannot be placed arbitrarily in AZs unsupported by FC |
| **ENI** | Network interface allowing FC private connectivity into a VPC per FC's mechanism | Do not rely on a single ENI IP staying unchanged across invocations |
| **Security group (SG)** | Network traffic rules on ENIs/supported resources | An SG does not replace database usernames/passwords |
| **RDS private endpoint** | Internal domain/address and port to the database | Private endpoints cannot be reached solely over public Internet |
| **Tair/Redis private endpoint** | Cache/KV connectivity over VPC | Still needs whitelist, ACL/password/TLS depending on edition |
| **NAS mount target** | NFS filesystem endpoint inside a VPC | NAS is not built-in local persistent disk inside a function |
| **Function role** | STS credentials for **code** calling Alibaba Cloud APIs | A RAM role does not automatically grant `SELECT` inside RDS |
| **FC service-linked role** | **FC platform** permissions to manage integrated resources like ENIs | Do not grant FullAccess to app users in place of the service role |

A function can be invoked from the Internet while **sending traffic to RDS solely over a private VPC**; conversely, a function restricted to VPC-only invocation **can still** be configured with Internet egress. Both paths can exist independently and must be secured separately.

## 3. Reference Architecture: Event-Driven Function → Private Data

~~~mermaid
flowchart TB
    CLIENT["Client / API / EventBridge / OSS trigger"] --> FC["Function Compute 3.0 handler"]
    FC --> NET{"Network egress configuration"}
    NET -->|VPC enabled| ENI["FC-managed ENI + Function SG"]
    ENI --> VSW["vSwitch-A / vSwitch-B in VPC"]
    subgraph VPC["VPC 10.60.0.0/16 - single Region"]
      VSW --> RDS["RDS private endpoint :3306"]
      VSW --> REDIS["Tair / Redis private endpoint :6379"]
      VSW --> ECS["Internal HTTP API on ECS/ALB"]
      VSW --> NAS["NAS mount target :2049"]
      VSW --> NAT["Internet NAT Gateway + EIP if needed"]
    end
    NET -->|Default NIC Internet enabled| WEB["Public HTTP APIs"]
    NAT --> WEB
    FC -. "Role / STS credentials" .-> API["OSS/KMS/SLS APIs per endpoint and permissions"]
~~~

This diagram shows the **logical flow**, not fixed physical placement of the runtime. FC manages the execution infrastructure; when VPC access is enabled, the service creates and manages ENI links into the configured network. Certain SDK calls to **OSS, SLS, or KMS** can reach service endpoints **without** routing through a custom VPC if network/roles allow; do not force every service through a NAT path unnecessarily.

### 3.1. Access Path Differs from Invocation Path

~~~mermaid
sequenceDiagram
    participant T as OSS / EventBridge trigger
    participant FC as Function Compute
    participant V as ENI - VPC
    participant D as Private RDS
    T->>FC: Invoke event
    FC->>V: DNS resolve + TCP/TLS to private RDS
    V->>D: Connect private endpoint :3306
    D-->>V: Auth/query result
    V-->>FC: Response
    FC-->>T: Function result per invocation mode
~~~

A **trigger** invokes the function via FC's built-in integration and **is not blocked merely by enabling VPC-based HTTP invocation restrictions**. Once invoked, however, the **code** remains governed by VPC/SG egress rules and database permissions.

## 4. Four Egress Connectivity Modes in Function Compute

In the Function Compute Console, the two main switches are:

- **Allow VPC Access / Access to VPC**: can the runtime reach the user-selected VPC network?
- **Allow function to access public network / Allow Default NIC to Access Internet**: can the runtime reach the public Internet via FC's default network interface?

| VPC access | Default NIC Internet access | Typical result | Use case |
| --- | --- | --- | --- |
| **Off** | **On** | Uses public network and supported FC internal services; **cannot** reach private resources in your VPC | Functions calling public APIs/OSS without private RDS |
| **On** | **Off** | Private VPC path; if the VPC has suitable NAT/routes, can still reach Internet **via NAT Gateway** | Private data processing, egress controlled by EIP |
| **On** | **On** | VPC path to private resources plus public Internet via FC default network (typical non-GPU) | Functions needing both private RDS and public APIs without static egress IP |
| **Off** | **Off** | No traffic via customer VPC or default Internet; internal FC networking only per product limits | Compute/internal-integration functions needing no external connections |

**Important:** Internet access = **No** **does not mean the function absolutely cannot reach the Internet** if the VPC already has routes/SNAT through a NAT Gateway. Conversely, Internet access = **Yes** does not mean the public IP used is **static**. Alibaba Cloud docs specify using a NAT Gateway/EIP for **static public egress**.

### 4.1. GPU Functions Have a Datapath Exception

The *Configure network* doc notes that for **GPU functions** with both VPC and public access enabled, certain address ranges (e.g., `100.0.0.0/8`) take a different datapath than CPU functions, and PrivateZone support has limitations. Never apply non-GPU behavior blindly to GPU inference workloads. Verify edition, Region, ACR Enterprise network requirements, and DNS before deploying.

### 4.2. Should VPC Be Enabled for Every Function?

**No.** FC docs note VPC access can increase **cold start latency**. If a function only calls OSS/SLS via **SDK + RAM role** over allowed endpoints, VPC may be unnecessary. Enable VPC only when genuinely needed: private RDS/Tair, ECS internal APIs, NAS mount targets, PrivateZone, or policy-mandated NAT egress.

## 5. Ingress: Restricting Where a Function Can Be Invoked Is Separate

Network settings also include **Allow Only Specified VPCs to Invoke the Function**. This restricts **invocation sources** via Function Compute's **private HTTP(S) endpoints** to the specified VPCs.

| Attribute | **Allow VPC Access** | **Only Specified VPCs Can Invoke** |
| --- | --- | --- |
| Traffic direction | **Function → VPC** (egress) | **Caller/VPC → function** (ingress) |
| Purpose | Reach private RDS/Tair/NAS/ECS | Accept invocations only from bound VPCs |
| Requirements | Select VPC/vSwitch/SG, ENI permissions | Select VPCs permitted to invoke over private HTTP(S) |
| Impact on triggers | Affects code connecting into VPC | **Does not** block trigger invocations per docs |
| Common mistake | Enabling without adding DB whitelist/SG rules | Thinking VPC egress automatically makes HTTP endpoints private |

When VPC-bound invocation is enabled, calls from public sources or unauthorized VPCs can return `403 AccessDenied` with **`Resource access is bound by VPC`**. 2026 docs note a cap on the number of bound VPCs and that the setting applies across all function versions/aliases; verify actual limits before designing multi-VPC access.

**Do not rely on network binding instead of API authentication.** Private endpoints still require RAM/API authorization or application authentication, TLS, rate limiting, and caller auditing. EventBridge/OSS triggers must still have their permissions and inputs validated independently.

## 6. Planning VPC, vSwitch, AZ, and Security Groups

A sound production architecture uses **Custom Configuration** to select the exact VPC holding your data, rather than letting the console auto-create an unrelated VPC. **Automatic Configuration** is handy for labs, but creates/reuses resources under FC conventions that may not match enterprise VPC layouts.

### 6.1. Two-AZ IPAM Example

| Resource | Example | Explanation |
| --- | --- | --- |
| Region | A Region supporting FC 3.0 + RDS/Tair | Function and private DB preferably in **same Region** |
| VPC | `10.60.0.0/16` | Non-overlapping with connected VPN/CEN/IDC ranges |
| FC vSwitch-A | `10.60.10.0/24`, AZ-A | Allocates private IPs for ENIs per FC design |
| FC vSwitch-B | `10.60.11.0/24`, AZ-B | AZ redundancy and IP exhaustion protection |
| RDS vSwitch | `10.60.20.0/24` | Private database subnet inside VPC |
| Redis vSwitch | `10.60.30.0/24` | Private Tair/Redis with dedicated policies |
| FC security group | `sg-fc-app` | Needed egress rules plus ICMP per docs |
| RDS allowlist | `10.60.10.0/24,10.60.11.0/24` | Only FC subnets that genuinely need DB access |
| Redis allowlist | Same FC vSwitch CIDRs if workload requires | Scoped to source, never opened to entire Internet |

These are **illustrative addresses**; not every deployment needs separate vSwitches for FC, RDS, and Redis. vSwitch-A/B belong to AZs supported by Function Compute; configuring multiple vSwitches in a VPC aids scalability/resilience if an AZ fails or a subnet runs out of IPs. FC docs updated 2026-10-15 recommend **at least two vSwitches**, up to the console-indicated maximum per function/network config.

### 6.2. Choosing Product-Supported AZs

- **FC supports only specific AZs in each Region.** A valid VPC vSwitch placed in an AZ unsupported by FC will throw `InvalidArgument`.
- **RDS and the function do not have to sit in the same AZ** if private routing within the VPC/Region works, though latency, cross-zone traffic, and HA policies should be weighed.
- **Two vSwitches do not automatically give database HA**: RDS/Tair must also have proper HA/backup architectures.
- Free IPs must exist in **each FC vSwitch**, not just across the overall VPC.
- Maintain a clear subnet and data-access inventory to avoid using `0.0.0.0/0` in security groups as a "fix" for connectivity timeouts.

### 6.3. Minimum Traffic Matrix

| Source | Destination | Port/protocol | Controls |
| --- | --- | --- | --- |
| FC ENI/vSwitch CIDRs | RDS MySQL private | TCP 3306 | FC SG egress + RDS IP whitelist/DB auth/TLS |
| FC ENI/vSwitch CIDRs | RDS PostgreSQL private | TCP 5432 | FC SG egress + RDS whitelist/role/TLS |
| FC ENI/vSwitch CIDRs | Tair/Redis private | TCP 6379 or instance TLS port | FC SG egress + Redis whitelist/ACL/TLS |
| FC ENI | ECS internal API/ALB | TCP 443 or app port | Function SG egress + backend SG inbound |
| FC ENI | NAS mount target | NFS port per service | SG + NAS permission group/mount target |
| FC ENI | Network reachability test | **ICMP** | FC docs require SG outbound **to allow ICMP** to probe VPC connectivity |
| FC subnet | NAT/Internet when needed | Route/SNAT + TCP 443 | NAT Gateway, EIP, SG egress, app domain policy |

**SG note:** The function's SG attaches to the VPC ENI; outbound rules can be narrowed as needed. Notably, FC docs require **allowing outbound ICMP** so the service can verify network connectivity. Do not apply a "deny all egress" policy without preserving required FC system traffic.

## 7. Permissions: FC Service-Linked Role, Function Role, and DB Credentials

**Networking authorization** and **application authorization** are separate permissions.

| Principal / layer | What is it allowed to do? | Avoid |
| --- | --- | --- |
| Function creator/updater | Configure FC, select VPC/vSwitch/SG per granted permissions | Account-wide `AdministratorAccess` |
| **`AliyunServiceRoleForFC`** | Allows FC to manage VPC/ENI integration, image pulls, and services per system policy | Substituting for SQL/Redis accounts |
| **Function execution role** | Code uses temporary STS credentials to call OSS, KMS/Secrets Manager, SLS, EventBridge... | Global FullAccess or root AccessKeys |
| RDS database user | `SELECT/INSERT` on required schemas/tables | Using SQL `root` for read-only probes |
| Redis credentials/ACL | Run permitted commands over private link | Skipping passwords/TLS just because the VPC is private |
| NAS permission group | Allow mount/read-write by VPC source and UID/GID | Allowing every IP/UID to write the whole filesystem |

### 7.1. Platform Permissions vs. Code Permissions

FC uses the **service-linked role `AliyunServiceRoleForFC`** for platform actions, including attaching VPC/ENIs. Under FC 3.0 docs, this role can be bound to the function per service mechanics. The **Function role** gives STS credentials to **application code** calling Alibaba Cloud APIs. A **VPC role** may also appear in API `vpcConfig` structures.

If a function calls `GetObject` on OSS, the execution role must permit that bucket/key. If a function opens TCP to RDS, an IAM role **does not grant SQL permissions**; you still need a DB account, DB whitelist, and TLS. Also separate **trigger/invoker permissions** from **data access permissions**.

### 7.2. Managing Secrets

**Never** hardcode passwords in source code, container images, sample YAML, commits, logs, or URLs. Use controlled secret management on Alibaba Cloud (such as **KMS Secrets Manager** where appropriate), a least-privilege FC function role to retrieve temporary credentials, and rotation policies. If using environment variables, restrict who can read function config, never print them to logs, and rotate regularly.

For RDS/Tair:

- Create per-function and per-environment accounts (`shop_fc_reader`, `shop_fc_writer`), scoped by operation.
- Enable TLS to databases as supported; validate server certificates with a configured CA.
- Never use `root`/`admin` connections for a read-only event handler.
- Ensure retries cannot execute write transactions **twice** when triggers redeliver events.

## 8. Connecting Privately to ApsaraDB RDS

For a function to reach an **RDS private endpoint**, the simplest setup places the function and RDS in the **same Region/VPC**. Alibaba Cloud docs instruct adding **the function's vSwitch CIDRs** to the **RDS IP address whitelist**; use the exact intranet endpoint from the RDS Console instead of guessing IPs from instance names.

### 8.1. Design Steps

1. Check **RDS Instance → Basic Information / Connection Details** for Region, VPC, intranet endpoint, port, edition, and AZ.
2. Create/place the function in the **same Region**, enable **Allow VPC Access**, pick **Custom Configuration** → RDS's VPC → two approved FC vSwitches → function SG.
3. Verify FC has **ENI/VPC permissions**; confirm vSwitches reside in FC-supported AZs with free private IPv4 addresses.
4. In **RDS → Whitelist Settings**, add the **CIDRs of all FC vSwitches** needing access (or exact network source ranges). **Never** add `0.0.0.0/0`.
5. Grant FC SG **outbound TCP** to the RDS port and keep required system/ICMP traffic.
6. Create a **least-privilege DB user** and configure SSL/TLS and credential/secret rotation.
7. In code, connect to the **RDS private hostname** and port; set connect timeouts, read timeouts, pool size, and retry/backoff.
8. Test-invoke with dummy data running **`SELECT 1`** or a harmless read query; check both FC logs and RDS connections.
9. Test **across both vSwitches/AZs** per FC behavior, because whitelisting one subnet while missing the other causes intermittent failures during scaling.

### 8.2. RDS Connectivity Does Not Require the Same AZ

Default VPC routing allows vSwitches within the same VPC to communicate privately per rules. FC and RDS can sit in **different AZs within one Region** if supported and policy-approved, accounting for **latency, cross-zone bandwidth, and HA**. Never create a vSwitch in an AZ unsupported by FC just because RDS lives there.

### 8.3. A Read-Only SQL User for Exercises

This is **illustrative permission SQL**, not executed against a live database in this lesson:

~~~sql
-- Only authorized DB administrators should create accounts like this.
-- Host/user syntax and privileges must match the RDS engine/edition.
CREATE USER 'fc_lab_reader'@'%' IDENTIFIED BY '<secret-managed-elsewhere>';
GRANT SELECT ON shop_lab.* TO 'fc_lab_reader'@'%';
-- IP scope must be restricted via the RDS whitelist and private network.
~~~

Note that in MySQL, host pattern `'%'` only governs SQL user matching and **does not replace** the RDS IP whitelist; in production you can also narrow the MySQL account host to match FC's IP allocation. Never save commands containing real passwords in logs or Git.

### 8.4. Common RDS Failure Table

| Symptom | Likely root cause | How to isolate |
| --- | --- | --- |
| DNS lookup failed | Wrong endpoint, DNS/PrivateZone, or VPC unconfigured | Check RDS private endpoint, resolver, Region |
| TCP connection timed out | Bad VPC/vSwitch/route/SG/whitelist, or RDS down | Run network probe, then inspect rules |
| TCP connected, MySQL `Access denied` | Wrong DB username/password/host grant | Check error code/SQL grants; do not just tweak SG |
| TLS handshake failed | TLS version, certificate, hostname, or trust store | Inspect CA/certificate, client version |
| Too many connections | FC scale-out opened too many pools | Cap function instances/concurrency, pool/node |
| `SELECT 1` works, write transaction fails | Read-only DB user or schema constraint | Check business privileges, transaction logs |

## 9. Connecting Privately to Tair (Redis-Compatible)

**Tair (Redis OSS-compatible)**, referred to in some docs as ApsaraDB for Redis, can act as a cache/session store or idempotency store for FC. Network requirements mirror RDS:

- Prefer placing the function and Tair in the **same Region/VPC** using the private endpoint.
- Enable FC VPC access with valid vSwitches/SG.
- Add FC vSwitch CIDRs to the **Tair IP whitelist** as needed.
- Use the instance's endpoint/port/TLS and **password/ACL**; never assume Redis accepts anonymous TCP `6379`.
- Set **timeouts**, sensible retries, `max_connections` caps, and TTLs; **never** treat Redis cache as a durable database without configured persistence/backups.

### 9.1. Using Redis for Idempotency

Event triggers can redeliver events. When processing `order.created`:

~~~text
Event(orderId=O123, eventId=E456)
    ↓
Redis SET idempotency:E456 "processing" NX EX 600
    ├─ OK  → run business logic per workflow
    └─ exists → inspect status; skip duplicate write
    ↓
RDS transaction / outbox per design
    ↓
Finalize idempotency:E456 with appropriate TTL
~~~

**Do not treat a bare `SET NX` as an exactly-once guarantee**: if the function dies after writing Redis but before committing RDS, retries must know how to recover state. Pair with **idempotent transactions, unique constraints, outbox patterns**, or durability matching business criticality.

### 9.2. Preventing Cache Stampedes During FC Scale-Out

Hundreds of function instances hitting a simultaneous cache miss can slam RDS at once. Use TTL jitter, bounded locking/request coalescing, FC concurrency limits, and backpressure. Alert on Redis connections, CPU, memory, hit ratio, and latency.

## 10. NAS: When Functions Need Shared Files Over Private VPC

FC instances have local temporary space scoped only to the execution environment lifecycle; never use `/tmp` as shared persistent storage across instances. When you need a shared filesystem, **File Storage NAS** provides a **VPC mount target**.

Workflow:

1. Create a NAS filesystem and **VPC mount target** in a supported network zone; configure a **permission group**.
2. Enable FC **Allow VPC Access** to that VPC with valid vSwitches/SGs.
3. Configure the **NAS mount** in FC storage settings: mount target, remote path, local directory, UID/GID or permissions as supported.
4. Open required NFS ports/rules, whitelist the NAS mount target, and set POSIX/ACL directory permissions.
5. Invoke the function to test reading a file; use distinct file keys or safe locking if concurrent invocations write.

| Need | What to use | Why |
| --- | --- | --- |
| Shared POSIX files and directories | **NAS** | Mounted filesystem with permissions and sync |
| Images/documents/objects and lifecycles | **OSS** | Object API, event triggers, durability |
| Transactional SQL data | **RDS** | Transactions, constraints, backup/PITR |
| Cache/session/key-value | **Tair** | Low latency, TTL, data structures |
| Single-run scratch files | **Function temp disk** | Unshared, ephemeral |

Mounting NAS can lengthen cold starts and add storage/IO charges; verify **concurrency and filesystem consistency** for your workload. NAS permission groups **do not replace** function code authentication.

## 11. OSS, SLS, KMS, and Cloud Services: Is VPC Mandatory?

Not necessarily. A function can call **OSS SDK, Simple Log Service (SLS), and KMS Secrets Manager** using its **function execution role** and **supported endpoints**, even without attaching a customer VPC. Requirements are:

- The function is **permitted to send traffic** to the service endpoint.
- The chosen **endpoint matches the Region and network type**.
- The function role holds API permissions on the target resources.
- Bucket/key, project/logstore, KMS key/secret resource policies, and encryption permissions do not deny access.

When keeping **traffic on private networks**, consider **OSS intranet endpoints**, VPC gateway endpoints, or PrivateLink **if supported by the service/Region**. Per FC OSS mount docs, **same-Region** buckets should use **internal endpoints**; cross-Region buckets generally require public endpoints and incur transfer fees. If running in **VPC-only mode (default NIC Internet disabled)** while the SDK uses a **public** endpoint, provide NAT/routes for that endpoint or switch to a valid private endpoint.

### 11.1. Endpoint Routing Examples

| Scenario | Sensible path | What to check |
| --- | --- | --- |
| Function only writes OSS objects via SDK | Function role + allowed endpoint | VPC may be **unneeded**, avoiding extra cold-start overhead |
| Function reads private RDS and writes same-Region OSS | VPC access for RDS + internal OSS endpoint if supported | Routing/SG/DNS and separate API role |
| VPC-only function calls public third-party API | NAT Gateway + EIP + SNAT | Default NIC Internet disabled to honor static egress |
| Function mounts NAS | VPC + NAS mount target | SG, permission group, mount path, UID/GID |
| Function calls internal ECS HTTP | VPC + private IP/hostname + SG | Backend port/TLS/application auth |
| Function receives OSS trigger | OSS integration invokes function | Invocation path is distinct from function egress |

**Do not confuse `AccessKey` with private networking:** permission to call OSS APIs does not make a private RDS IP routable; and a route to the database does not supply a SQL password.

## 12. Internet Egress and NAT Gateway When Functions Call Partner APIs

There are two common Internet paths once VPC access is enabled:

1. **Default FC public access**: enable **Allow Default NIC to Access Internet**; non-GPU runtimes can reach the Internet via FC's default network, with no guarantee of a fixed public source IP.
2. **Via Internet NAT Gateway + EIP**: enable VPC, **disable** default public NIC access, and configure NAT/SNAT/routes for FC vSwitches. Partners see a fixed EIP for allowlisting.

~~~mermaid
flowchart TB
    F["FC function calls payment.partner.test:443"] --> SET{"Choose Internet egress"}
    SET -->|Default Internet ON| D["FC default network interface"]
    D --> PUB["Public Internet: source IP may change"]
    SET -->|VPC ON, Default Internet OFF| V["FC VPC ENI"]
    V --> NAT["Internet NAT Gateway: SNAT"]
    NAT --> EIP["Static EIP"]
    EIP --> PARTNER["Partner EIP allowlist"]
~~~

`payment.partner.test` is an illustrative name, not a real endpoint. When implementing static egress, FC docs warn you **must disable Allow Default NIC to Access Internet**, otherwise default Internet routing may bypass the configured EIP.

### 12.1. Is NAT Needed for Private RDS?

**No.** RDS in the same VPC uses its private endpoint; routing from FC ENIs to the private RDS subnet never needs an Internet NAT Gateway. Using NAT to hit RDS's public endpoint is usually **less secure and harder to govern** when a private path exists.

### 12.2. Verification Checklist

- NAT Gateway and EIP in supported Region/AZ, with SNAT entries covering the **exact FC vSwitch CIDRs**.
- Outbound SG rules allowing TCP 443 and required ICMP, plus valid NAT route tables/availability.
- Partner whitelists the **static EIP**, not the private IP of an FC ENI.
- Egress bandwidth and **SNAT port capacity** handle peak concurrency; use connection reuse and proper timeouts.
- NAT/EIP incur ongoing charges even with low function call volume; review billing per configuration.
- Never put partner secrets in URL query strings or logs.

## 13. Different VPCs, Different Regions, or IDC Links: No Default Route

A function attached to VPC-A **cannot automatically reach** a private RDS IP in VPC-B or another Region. Design explicit connectivity (CEN/VPC peering/Transit Router/VPN/Express Connect or private endpoints as supported), bidirectional routes, SGs/whitelists, DNS, and data permissions. Some FC/RDS tutorials show **NAT EIP → public DB endpoint** as a shortcut for cross-VPC/cross-Region access, but do not treat that as optimal production architecture.

| Scenario | Design | Requirements |
| --- | --- | --- |
| FC + RDS same VPC/Region | FC VPC access + RDS private endpoint | Simplest |
| FC VPC-A → ECS private VPC-B | VPC peering/CEN if supported across region/network | Non-overlapping CIDRs, bidirectional routes, SG |
| FC VPC-A → RDS private VPC-B | Supported cross-VPC private link, or endpoint/proxy | DB whitelist, DNS, routing, and permissions |
| FC → IDC via VPN/Express Connect | VPC routes to on-premises | Link bandwidth, HA, firewalls, DNS |
| FC → public DB when no private path exists | NAT + static EIP per policy | Public exposure risk and egress fees; strict review |
| FC Region A → RDS Region B | Prefer co-locating function near DB; else approved cross-region CEN or public path | Latency, fees, compliance, blast radius |

**Never use overlapping CIDRs** between VPCs/IDCs needing direct routing. If both networks use `10.0.0.0/16`, turning on CEN cannot fix ambiguous routing; you need IPAM/renumbering/NAT or a redesigned service tier.

### 13.1. Private DNS

Use the domain-based private endpoint supplied by RDS/Tair rather than hardcoding IPs. When using **Alibaba Cloud PrivateZone/custom DNS**, confirm resolver, records, and FC-supported **VPC DNS** behavior. If the function throws `Name or service not known`, widening the RDS whitelist will **not** fix DNS.

FC has a **Custom DNS** feature, but docs note configuring it can **overwrite `/etc/resolv.conf`** and has restrictions across certain runtimes/GPUs/custom images. Do not swap function-wide DNS just to patch a misspelled hostname without diagnosing first.

## 14. Concurrency, ENI/IP Capacity, and Database Connection Limits

FC can spin up many **function instances** based on requests/events. With VPC enabled, forecast **concurrent instances**, free private IPs, network resources, and database connections. Never configure "max concurrent invokes" while ignoring RDS/Tair capacity.

### 14.1. Estimating Concurrent Invocations

For fairly steady workloads, Little's Law gives:

\[
\text{Average concurrent requests}
\approx \text{RPS} \times \text{average processing time (seconds)}.
\]

If one function instance handles at most **C concurrent requests**, ideal minimum instances:

\[
\text{Instances}_{\mathrm{min}}
\approx
\left\lceil \frac{\text{RPS} \times \text{duration}}{C} \right\rceil.
\]

**Hypothetical example:** peak 300 requests/second, average duration 0.4 seconds, yielding roughly **120 concurrent requests**. At **instance concurrency C=10**, roughly **12 instances minimum** are required before bursts/cold starts. Adding a 50% buffer gives **18 instances** to test.

If each instance holds **at most 4 DB connections** in its pool, max pool demand at 18 instances is about **72 connections**. At concurrency C=1, far more instances are needed, driving DB connections and IP usage much higher.

**This is a planning model, not an official FC quota or scheduling formula.** Runtime isolation, retries, async invocations, reserved/provisioned instances, and actual instance counts change outcomes.

### 14.2. vSwitch IP Addresses Are a Finite Resource

When VPC access is enabled, FC consumes ENIs and network resources in the chosen vSwitches. *How do I access private VPC resources* requires provisioning more free private IPs than expected concurrent instances. *Configure network* warns `ResourceExhausted` occurs when **vSwitches lack free IPs for ENIs**.

| Limit | Symptom | Mitigation |
| --- | --- | --- |
| FC vSwitch out of IPv4 addresses | Cannot create ENI/environment; invokes fail | Two sufficiently sized vSwitches in supported AZs; alert on free IPs |
| ENI or account quotas | Slow provisioning / errors | Check Regional limits; raise quotas before peaks |
| RDS `max_connections` | Too many connections, timeouts | FC concurrency, pool max, SQL tuning |
| Redis client/ops capacity | `maxclients`, rising latency | Reuse connections, bounded retries |
| NAT SNAT ports | Intermittent external API timeouts | Connection reuse, NAT capacity |
| Event bursts | Instances spike rapidly | Function quotas, retries/DLQ |

**Having multiple vSwitches does not guarantee even traffic balancing**; provision enough IPs in every subnet FC might pick. If the second subnet is missing from the RDS whitelist, calls fail sporadically.

### 14.3. Concurrency Controls to Protect RDS

- **Per-instance concurrency** lets one runtime handle parallel requests, lowering instance/IP count and improving DB pool reuse—provided code is **concurrency-safe**.
- **Reserved concurrency / function quotas** reserve or cap capacity per FC mechanics; cap functions prone to heavy bursts.
- **Provisioned instances** cut cold starts for latency-sensitive endpoints, while incurring retention fees.
- **Connection pools** should be reused across the instance lifecycle when supported, handling stale sockets, idle timeouts, and credential rotation.
- Timeouts do not prove SQL rolled back; retries need backoff/jitter and idempotency.

\[
\text{Max potential DB connections}
\approx \text{Max function instances}\times\text{Pool max per instance}.
\]

Compare that figure against the RDS **connection budget** after subtracting other apps, replicas, admin tasks, and system overhead.

## 15. Sample `vpcConfig` API Snippet for Function Compute 3.0

In FC API 2023-03-30, `VPCConfig` has `vpcId`, `vSwitchIds`, `securityGroupId`, and `role`. The example below **illustrates network fields only** with dummy IDs; it is not a complete CreateFunction body:

~~~json
{
  "vpcConfig": {
    "vpcId": "vpc-example123",
    "vSwitchIds": [
      "vsw-example-a",
      "vsw-example-b"
    ],
    "securityGroupId": "sg-example123",
    "role": "acs:ram::1234567890123456:role/example-fc-vpc-role"
  }
}
~~~

Service-linked roles, Internet access, secrets, runtime, code, triggers, function execution role, and logging **cannot be inferred** from `vpcConfig` alone. Use the exact API version/SDK; never copy FC 3.0 payloads to incompatible API versions.

### 15.1. Controlled Configuration Management

Track **non-sensitive** settings in IaC/Deployment Pipelines: Region, VPC/vSwitch/SG IDs, network flags, role ARNs, quotas, and code/image versions. Fetch database passwords from an approved secret store. Whenever changing VPC/vSwitch settings, review and smoke-test whitelists, AZs, NAT, and private endpoints.

## 16. Python Network Probe: Distinguishing DNS, TCP, and Auth

Before authenticating to RDS with a password, test **DNS and TCP** from **inside the function runtime itself**. Running a command successfully from a VPN-connected laptop **does not prove** FC ENIs are wired properly.

This Python 3 example is a **unauthenticated connectivity-probe event handler** that sends no SQL queries or Redis commands. Hosts and ports come from **operator-configured environment variables**, never arbitrary hosts from public events to prevent SSRF/port scanning:

~~~python
import os
import socket
import time

TARGETS = (
    ("rds", "RDS_HOST", "RDS_PORT", 3306),
    ("redis", "REDIS_HOST", "REDIS_PORT", 6379),
)

def probe(name, host, port):
    start = time.monotonic()
    try:
        answers = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        if not answers:
            return {"target": name, "state": "dns_failed"}

        with socket.create_connection((host, port), timeout=3):
            pass
        elapsed_ms = round((time.monotonic() - start) * 1000)
        return {"target": name, "state": "tcp_reachable", "latencyMs": elapsed_ms}
    except socket.gaierror:
        return {"target": name, "state": "dns_failed"}
    except socket.timeout:
        return {"target": name, "state": "tcp_timeout"}
    except ConnectionRefusedError:
        return {"target": name, "state": "connection_refused"}
    except OSError:
        return {"target": name, "state": "network_error"}

def handler(event, context):
    results = []
    for name, host_key, port_key, default_port in TARGETS:
        host = os.environ.get(host_key)
        if not host:
            results.append({"target": name, "state": "not_configured"})
            continue

        port = int(os.environ.get(port_key, str(default_port)))
        results.append(probe(name, host, port))
    return {"checks": results}
~~~

**Lab setup:** `RDS_HOST` and `REDIS_HOST` are real private hostnames in the sandbox; ports come from the RDS/Tair Console. Deploy only inside an **authorized VPC** and never expose network probes to untrusted callers.

### 16.1. Interpreting Probe Results Correctly

| State | Proves | **Does not** prove |
| --- | --- | --- |
| `dns_failed` | Hostname failed resolver lookup | Whether DB is down or port is blocked |
| `tcp_timeout` | TCP failed to open within timeout | Must distinguish route/SG/whitelist/slow target |
| `connection_refused` | Network stack rejected the port | Auth/database permissions |
| `tcp_reachable` | TCP host:port is reachable | TLS, username/password, SQL grants |
| `network_error` | Other network failure | Must inspect logs in authorized environment |

Only after `tcp_reachable` should you verify **TLS handshakes, database authentication, and read-only queries**. Never declare RDS ready from `socket.create_connection()` alone.

## 17. Python Example: Least-Privilege Access to RDS and Tair

Once the network probe passes, test `SELECT 1` on **RDS MySQL** and `PING` on **Tair/Redis** in the sandbox. Package `PyMySQL` and `redis` for the FC Python runtime; never install packages during invocations.

~~~python
import os
import pymysql
import redis

def check_mysql():
    # Values are supplied by an approved secret injection mechanism.
    connection = pymysql.connect(
        host=os.environ["RDS_HOST"],
        port=int(os.environ.get("RDS_PORT", "3306")),
        user=os.environ["RDS_USER"],
        password=os.environ["RDS_PASSWORD"],
        database=os.environ["RDS_DB"],
        connect_timeout=3,
        read_timeout=3,
        write_timeout=3,
        ssl={"ca": os.environ["MYSQL_CA_FILE"], "check_hostname": True},
    )
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            return cursor.fetchone()[0] == 1
    finally:
        connection.close()

def check_redis():
    client = redis.Redis(
        host=os.environ["REDIS_HOST"],
        port=int(os.environ["REDIS_TLS_PORT"]),
        username=os.environ.get("REDIS_USER"),
        password=os.environ["REDIS_PASSWORD"],
        ssl=True,
        ssl_ca_certs=os.environ["REDIS_CA_FILE"],
        ssl_cert_reqs="required",
        socket_connect_timeout=3,
        socket_timeout=3,
    )
    try:
        return bool(client.ping())
    finally:
        client.close()

def handler(event, context):
    # Use only for an authorized internal smoke-test function.
    return {
        "mysqlReadOnlyCheck": check_mysql(),
        "redisPing": check_redis(),
    }
~~~

**Important conditions:**

- Sample assumes RDS MySQL and Tair support **TLS endpoints and ports**, with CA files staged. Adjust for your edition/Region; never disable certificate verification to "fix" production.
- `MYSQL_CA_FILE` and `REDIS_CA_FILE` point to trust CA paths. `RDS_PASSWORD` and `REDIS_PASSWORD` must be injected via an approved secrets mechanism and never logged.
- The demo **opens and closes connections per invocation** for clarity. Production can reuse pools/clients at module scope while handling instance concurrency, idle timeouts, and credential rotation.
- `SELECT 1` verifies TLS/auth and basic queries, **not** write grants or business table contents.
- Redis may use different account/TLS ports; read the **actual endpoint** from the console.

### 17.1. Code Bugs Can Masquerade as Network Errors

`ModuleNotFoundError`, bad passwords, stale pooled connections, SQL query timeouts, or overly short function execution timeouts can all fail even when the network path works. Do not blame the VPC for every timeout.

## 18. Lab 1: Connecting FC to Private RDS/Tair in the Same VPC

**Goal:** Use a sandbox event function to verify private RDS and Redis **without opening database public endpoints**. Instructions only—do not create unapproved resources or touch production data.

### 18.1. Prerequisites

- A Region supporting **Function Compute 3.0**, **RDS MySQL**, and **Tair/Redis**.
- A VPC with **two vSwitches** in FC-supported AZs with sufficient free private IPs.
- RDS/Tair created in the same VPC or over approved private connectivity.
- Permissions to configure FC VPC access, service-linked roles, SGs, RDS/Tair whitelists, and function roles.
- For auth testing, a **read-only** database account and dedicated lab secret; sufficient quota/budget for billable resources.

### 18.2. Network Configuration

1. Open **Function Compute → Function Management → Functions**, pick the Region and a **lab-only event function**.
2. Go to **Configuration → Advanced Settings → Network** (menu names may vary by version) and enable **Allow VPC Access**.
3. Select **Custom Configuration** → VPC containing RDS/Tair → two vSwitches → approved function SG.
4. Ensure FC has VPC/ENI permissions via the service-linked role or configured role; verify AZs.
5. For a private-only lab, set **Allow Default NIC to Access Internet = No**, unless an egress path is approved.
6. Set `RDS_HOST`, `RDS_PORT`, `REDIS_HOST`, `REDIS_PORT` env vars to **real private endpoints** from the console; never embed passwords in source.
7. Allow outbound TCP on the function SG to required ports, keeping ICMP per FC docs; whitelist **all FC vSwitch CIDRs** on RDS/Tair.
8. Deploy the **Python network probe** from Section 16, invoke a test event, and inspect results and execution logs.

The probe only opens and closes TCP; it needs no `INSERT` or `DELETE` privileges.

### 18.3. Testing TLS and Database Auth

Once `tcp_reachable` succeeds, run the `SELECT 1`/Redis `PING` test from Section 17 using TLS, CA, and the scoped test account. Expected output: `mysqlReadOnlyCheck=true`, `redisPing=true`.

| Outcome | Resolution |
| --- | --- |
| DNS failed | Check private endpoint, DNS resolver/PrivateZone, Region |
| TCP timed out | Check VPC/vSwitch/SG, RDS/Tair whitelist, and instance state |
| TCP passes, SQL `Access denied` | Check password/host permissions/SQL grants; do not widen SG |
| TLS failed | Check CA, server name, TLS port, and client runtime |
| Query succeeds but wrong records | Check schema, transactions, replication, and business logic |

Increase invocations only within **quotas and the database connection budget**. If intermittent failures occur with two vSwitches, check whitelists/SNAT on each subnet before adding capacity.

## 19. Lab 2: Comparing Public Egress with NAT Gateway and EIP

**Goal:** Understand why partners requiring a **static public source IP** cannot rely on FC's default public egress.

### Case A – Default Internet

1. Keep FC VPC access enabled for RDS while enabling **Allow Default NIC to Access Internet**.
2. Call a **team-owned HTTPS test endpoint** that logs source IPs.
3. Record the observed source IP and verify: the IP seen in one run **is not guaranteed to stay fixed**.

### Case B – Static NAT Egress

1. Configure an **Internet NAT Gateway + EIP + SNAT entry** covering the FC vSwitches in the sandbox VPC.
2. **Disable** FC's Default NIC Internet access.
3. Call the same HTTPS endpoint again; confirm the server observes the approved **EIP**.
4. Simultaneously confirm the function still reaches private RDS/Tair endpoints.
5. Note NAT/EIP/bandwidth costs, failover behavior, and SNAT connection limits.

**Do not create a real NAT Gateway without cost approval**: documenting the architecture, route tables, and expected outcomes still fulfills the exercise. Never send metadata to third-party public IP-echo sites if disallowed by company policy.

## 20. Lab 3: Restricting Function Ingress to Designated VPCs

To see how ingress differs from egress, use a **test-only sandbox function** with no production triggers:

1. Create a function with a **private HTTP(S) invocation endpoint** and valid invoke permissions.
2. In network settings, enable **Allow Only Specified VPCs to Invoke the Function**, selecting approved VPC-A.
3. Send an invocation from a client inside VPC-A; verify auth and response.
4. Attempt an invocation from public Internet or VPC-B within authorized scope; expect rejection with a binding message like **403 AccessDenied**.
5. Compare error codes/messages to separate network binding errors from missing RAM/API authentication.
6. Check impact on versions/aliases and document rollback steps.
7. For OSS/EventBridge triggers, remember VPC invocation binding **does not automatically block triggers**, so manage trigger permissions separately.

Never expose real endpoints, function signing credentials, or invocation logs containing sensitive data.

## 21. Full-Path Acceptance Matrix

| ID | Test | Expectation |
| --- | --- | --- |
| V01 | Function without VPC calls private RDS | No valid private path; do not fix via DB password |
| V02 | FC VPC enabled with right VPC/vSwitch/SG | Function reaches private network via ENI path |
| V03 | vSwitch selected in FC-unsupported AZ | Configuration/AZ error; replace with supported AZ |
| V04 | SG outbound blocks RDS port | TCP failure; fix SG |
| V05 | SG valid but RDS whitelist omits subnet | Network access blocked |
| V06 | TCP RDS succeeds, wrong SQL password | SQL auth error, not routing error |
| V07 | DB user has SELECT only, tries INSERT in sandbox | Permission denied; write blocked |
| V08 | Tair/Redis whitelist, endpoint, auth, TLS valid | Redis PING succeeds |
| V09 | Wrong Tair password or CA | Auth/TLS error even though TCP passes |
| V10 | NAS mount with valid VPC/permission group | Test file mounted/read per permissions |
| V11 | Function role lacks `oss:GetObject` | OSS returns AccessDenied; do not misdiagnose as network error |
| V12 | VPC on, default Internet off, no NAT | Public HTTPS has no normal Internet route |
| V13 | VPC on, default Internet off, NAT SNAT active | Public test endpoint sees source EIP |
| V14 | Default Internet enabled alongside NAT | Do not assume all traffic exits via EIP |
| V15 | vSwitch IPs exhausted or FC quota hit | Provisioning/ResourceExhausted; alert fires |
| V16 | Function concurrency raised | DB connections stay within budget and error rate meets SLO |
| V17 | Ingress bound to VPC-A only | Clients outside VPC-A rejected |
| V18 | Valid OSS/EventBridge trigger | Trigger still fires via its own integration |
| V19 | One AZ/vSwitch fails during drill | Measure recovery on remaining vSwitch; do not assume zero downtime |
| V20 | Invalid Secret/KMS permissions in sandbox | Function logs auth error without leaking secrets |

Record **timestamp, Region, function version, VPC/vSwitch/SG, request ID, connection source, latency, error class, and instance count**—not just a screenshot saying Deploy succeeded.

## 22. Troubleshooting: From FC Errors to SQL and Redis Errors

| Symptom | Possible cause | Check |
| --- | --- | --- |
| `400 InvalidArgument` | vSwitch in unsupported FC AZ, VPC/vSwitch/SG mismatched or missing | Resource IDs, Region, Supported AZs |
| `403 AccessDenied` creating ENI | Missing FC platform permissions for VPC/ENI | Service-linked/VPC role |
| `403 AccessDenied` invoking HTTP | VPC-bound invocation or RAM/API auth | Read `Resource access is bound by VPC` message |
| `429 ResourceExhausted` | Insufficient vSwitch IPs, concurrency quota, or other limits | Error message, available IPs, quotas |
| DNS `Name or service not known` | Wrong private endpoint, resolver/PrivateZone | Endpoint and DNS config |
| RDS `connect ETIMEDOUT` | VPC path, SG egress, RDS whitelist | Layered network probe |
| MySQL `Access denied for user` | Wrong SQL username/password/host grants | DB account, secret rotation |
| RDS `Too many connections` | FC scale-out created too many pools | FC quotas, per-instance pool max, RDS metrics |
| Redis `NOAUTH` or `WRONGPASS` | Wrong password/ACL | Secret, Redis ACL |
| Redis TLS handshake failed | Port/TLS mode/CA/hostname mismatch | Endpoint/TLS policy |
| NAS permission denied | SG/mount target/permission group/UID GID | NAS network and permissions |
| OSS SDK `AccessDenied` | Function role/bucket policy | RAM role, bucket/key permissions, endpoint |
| Public API misses expected EIP | Default NIC Internet still enabled | Disable default NIC, verify NAT SNAT/routes |
| Cold start increases | VPC/ENI init, DNS, TLS, dependencies, DB handshake | Trace init time and connection setup |
| Intermittent timeouts with two vSwitches | One subnet missing whitelist/SNAT/IP or AZ issue | Inspect each subnet/source range |
| Function succeeds invoke but DB write fails | SQL grants, transaction rollback, code timeout | Function logs, SQL errors, idempotency |

### 22.1. Layered Investigation Runbook

1. **Lock down context:** UTC timestamp, function name/version/alias, request ID, trigger type, Region, error message.
2. **Separate ingress vs. egress:** did the function **fail to invoke**, or did it **invoke and fail to reach the DB**?
3. **Check network mode:** VPC enabled, vSwitch IDs, SG, default Internet setting, VPC-bound invocation, NAT/EIP.
4. **Check platform errors:** `InvalidArgument`, `AccessDenied`, `ResourceExhausted`, supported AZs, ENI/IP quotas.
5. **Probe DNS/TCP** inside the function runtime; never substitute tests from a laptop or separate ECS.
6. **Verify RDS/Tair private endpoints**, ports, whitelists for all FC vSwitches, and SG outbound/ICMP.
7. **Check TLS and auth** once TCP passes; test harmless `SELECT 1`/`PING`.
8. **Inspect concurrency/DB connections**, quotas, and retry budgets if errors spike at peak.
9. **Check external endpoints** with NAT/EIP/routes if only public APIs fail.
10. **Roll back the smallest change** that caused the incident via approved change control; re-run smoke tests.
11. Archive evidence, verify alerts and billing, and update network designs/runbooks.

**Never** "fix" errors by turning on Allow Internet or opening `0.0.0.0/0` in database whitelists.

## 23. Availability: Multiple FC vSwitches Are Not Enough If the DB Has a SPOF

### 23.1. When an AZ Goes Down

FC recommends selecting **two or more vSwitches** in supported AZs so network capacity remains if one subnet runs out of IPs or an AZ fails. However:

- **RDS/Tair** need their own HA/backups; FC does not replicate databases.
- Whitelists must include **every FC vSwitch CIDR** the runtime might use.
- NAS mount targets, NAT/EIP, private endpoints, and DNS carry their own availability constraints.
- Free IPs do not guarantee sufficient database throughput, function quotas, or NAT SNAT capacity.
- Triggers may retry after failover: **idempotency** is mandatory for critical writes.

### 23.2. Transaction Commit Unknown?

If RDS fails over mid-transaction, connections reset. Never unconditionally retry `INSERT payment` without knowing commit status. Use unique business keys, order status, transaction/outbox tables, and re-verify via the idempotency key.

### 23.3. Cross-Region Disaster Recovery

FC in one Region does not create RDS/Redis backups in another Region. Cross-Region RPO/RTO demands database replication/backups, OSS replication, trigger cutover, and CEN/VPN routing plans. Data recovery design must be independent of redeploying function code.

## 24. Layered Security: Networking Is Necessary, Not Sufficient

| Risk | Control |
| --- | --- |
| Unauthenticated public HTTP endpoint | VPC-bound invocation where appropriate, RAM/API auth, custom domain auth/WAF |
| Overly broad RDS/Tair whitelist | Private endpoint, approved FC vSwitch CIDRs, SQL/Redis auth |
| Overly broad function SG outbound | Open only required destinations/ports, keep FC-required ICMP, manage via IaC |
| Secrets leaked in code/env | KMS Secrets Manager, least-privilege role, rotation, no logging |
| Code abuses Alibaba Cloud APIs | Resource/prefix-scoped execution role, never use root AccessKeys |
| SSRF via event input | Fixed host allowlist; never let events pick arbitrary private hosts/ports |
| TLS disabled to "fix errors" | Fix endpoint/CA/hostname and enforce certificate validation |
| Uncontrolled concurrency | Function quotas, rate limits, bounded retries, backpressure |
| Duplicate events double-write orders | DB unique constraints, idempotency keys, transactions/outbox |
| Broad NAS/OSS permissions | NAS permission group/paths, bucket/key policies, encryption |
| Unclear who changed networking | ActionTrail/audit + change approval for VPC/SG/RAM roles |
| Single function holds too many privileges | Split functions/roles by domain to shrink blast radius |

**Rule:** Network connectivity determines whether packets reach a port; TLS and database authorization govern whether the exchange is encrypted and permitted; application authorization decides who can view/modify business records. No layer replaces another.

### 24.1. Encryption in Transit vs. Encryption at Rest

RDS SSL/TLS and Redis TLS protect traffic between the function and backend. **Encryption at rest** in RDS/OSS/NAS protects stored data. These mechanisms are independent; VPC private routing **does not automatically encrypt** every application-layer protocol.

### 24.2. Credential Lifecycle

Retrieve secrets using a minimally scoped function role; if keeping DB clients at module scope, handle connection invalidation when passwords rotate. Never log secrets, STS tokens, or full URLs holding credentials to SLS. Separate IAM permissions for viewing function configs vs. reading logs.

## 25. Observability: Measuring from Function to Backend

A serverless system requires **end-to-end** observability, not just invocation counts:

| Layer | Metrics/logs | Question |
| --- | --- | --- |
| FC invocation | Count, success/error, timeouts, throttling, cold start/init latency, concurrency | Is the runtime invoked and completing? |
| VPC/vSwitch | Available IPs, ENI errors, SG changes, TCP timeouts | Can FC still attach private networking? |
| DNS/PrivateZone | DNS failures, resolution latency | Is the function resolving private endpoints properly? |
| RDS | Connections, max connections, CPU, query latency, locks, failovers | Is scaling overwhelming the DB? |
| Tair/Redis | Connections, maxclients, CPU, memory, hit ratio, command latency | Is the cache working and shielding RDS? |
| NAT/EIP | SNAT usage, bandwidth, source EIP, dropped traffic | Is egress stable and partner-allowlisted? |
| NAS/OSS | Mount errors, SDK errors, throughput, access denials | Is storage reachable with right permissions? |
| Security | Function/role/SG changes, secret/KMS access, ActionTrail | Who modified networking/permissions before an error? |

Use Function Compute logs, **Simple Log Service (SLS)**, CloudMonitor, tracing, and RDS/Tair/NAT metrics. Attach correlation IDs such as `requestId`, `eventId`, and `orderId` (masked if sensitive) to tie function errors to SQL and trigger retries.

### 25.1. Essential Alerts

- FC error/timeout rate or p95 latency breaching SLO.
- `ResourceExhausted`, ENI provisioning failures, or low free IPs in any FC vSwitch.
- RDS connections approaching limits or query latency climbing with function concurrency.
- Tair maxclients, Redis auth/TLS errors, or abnormal latency.
- FC network setting changes, unexpected default Internet egress enabled, or NAT EIP changes.
- Secret rotation or mass KMS permission errors.
- Rising event retry/DLQ backlogs and idempotency conflicts.
- FC/NAT/EIP/provisioned instances and log volumes exceeding budget.

**Never log** SQL/Redis passwords, private keys, STS tokens, KMS secrets, signed URLs, or full payloads containing personal data.

## 26. Performance and Cost: Enabling VPC Has Trade-Offs

Function Compute bills by **billing mode, runtime duration, memory/CPU, invocation count, and concurrency/provisioning**. Adding VPC connectivity also involves RDS/Tair/NAS/OSS/KMS and potentially NAT/EIP.

~~~text
Total serverless application cost (breakdown model) ≈
    Function Compute invocations / resource usage
  + provisioned instances if enabled
  + RDS / Tair / NAS / OSS / KMS
  + Internet NAT Gateway + EIP / bandwidth if used
  + cross-zone / cross-region transfer if incurred
  + SLS / CloudMonitor / tracing
  + retry / reprocessing overhead
~~~

This **is not a price list**; rates vary by Region, edition, billing mode, and real traffic.

| Design choice | Benefit | Trade-off |
| --- | --- | --- |
| Skip VPC when unneeded | Fewer private networking dependencies, simpler | Cannot reach private RDS/NAS |
| Enable FC VPC access | Private RDS/ECS/NAS, tighter network control | IP/ENI/AZ/SG management; cold starts may rise |
| Default public Internet | Easy external API calls | Egress IP is not fixed |
| NAT + static EIP | Easy allowlisting, centralized egress | NAT/EIP fees, SNAT/route management |
| Per-instance concurrency > 1 | Fewer instances/IPs and less connection churn on I/O-bound work | Code must be concurrency-safe |
| Provisioned instances | Cuts cold starts, stabilizes latency | Instance retention charges |
| Reuse DB connections | Fewer TCP/TLS handshakes | Stale connections and secret rotation handling |
| NAS mount | Shared POSIX files | Filesystem throughput/cost/cold-start dependency |

**Optimize total cost**, not unit function price alone. Placing a function in a cheaper Region can increase query latency, cross-region traffic, complexity, and data risks far outweighing compute savings.

## 27. Case Study: Order Processing via FC and Private RDS

**Hypothetical scenario:** An e-commerce company runs its website on ACK/ECS; private RDS MySQL sits in VPC `10.60.0.0/16`, Tair caches data, and OSS stores invoices/images. A function processes new files or order-status events. Peak hits **250 events/second** during sales.

### 27.1. Design

1. FC event function receives OSS/EventBridge triggers per supported integration, **without exposing RDS publicly**.
2. Function enables VPC Access across two vSwitches in FC-supported AZs, SG egress matching RDS/Tair/ICMP.
3. RDS and Tair whitelist only the FC vSwitch CIDRs; never `0.0.0.0/0`.
4. Function execution role only reads the OSS prefix/secret and writes required logs.
5. Dedicated DB account scoped to needed tables; uses idempotency keys and transactions.
6. Timeouts, retries, and concurrency capped to fit the RDS **connection budget**.
7. If external APIs require EIP allowlisting, use VPC + NAT/EIP with Default NIC Internet disabled; otherwise **do not create an unnecessary NAT**.
8. Monitor FC errors/cold starts/latency, RDS connections/slow queries, Tair maxclients, and vSwitch free IPs.
9. Configure retry/DLQ and manual replay with idempotency to avoid duplicate transactions.

### 27.2. Illustrative Capacity Calculation

Peak 250 events/second, average duration 0.2 seconds → **50 concurrent events** in the simple model. At up to **5 concurrent requests/instance**, roughly **10 instances minimum** are needed before headroom. If each instance opens up to 3 DB connections, 10 instances hold about **30 DB connections**. Reality adds retries, fan-out, cold starts, and SQL duration variance; load-test against real quotas.

### 27.3. Incident Matrix

| Incident | Symptom | Response |
| --- | --- | --- |
| FC role lacks VPC/ENI rights | Invoke returns AccessDenied | Check service-linked role and VPC role |
| One FC subnet out of IPs | ResourceExhausted | Adjust supported subnets and IP capacity |
| RDS whitelist misses second subnet | Invocations pass and fail alternately | Add missing CIDR, check SG |
| RDS password rotated | SQL auth errors | Fetch new secret, reconnect clients |
| Peak exhausts RDS connections | Too many connections, p95 climbs | Lower FC concurrency, pool max; tune RDS |
| Event redelivered | Duplicate transactions | DB idempotency/unique constraints |
| NAT EIP not used | Partner allowlist rejects calls | Turn off Default Internet, check NAT SNAT |
| RDS/AZ failover | TCP resets and transient errors | Bounded retries, HA recovery |
| KMS key loses permission | Secret fetch failures | Check KMS policy, roll back change |

**Acceptance criteria:** trigger fires, RDS/Tair traffic traverses private endpoints, passwords never appear in source/logs, minimal whitelists, connection counts stay under budget, events are idempotent, vSwitch IPs suffice, alerts work, and billing is controlled.

## 28. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "Functions automatically sit inside the account VPC." | Cannot reach private RDS/NAS | Enable and configure VPC Access properly |
| "Enabling VPC means only my VPC can invoke it." | Public invocations may still be accepted | Configure ingress VPC binding separately |
| "Enabling VPC kills Internet access." | Default NIC Internet may still be on | Check network toggles and NAT |
| "Disabling Default NIC Internet blocks all Internet." | Forgotten NAT SNAT can still egress | Audit routes and NAT |
| "FC's public IP is always static." | External allowlists break | Static NAT/EIP egress with default NIC off |
| "Private RDS endpoint alone is enough." | SG/whitelist/auth blocks traffic | Verify VPC/vSwitch/SG/DB grants |
| "Function role replaces SQL user." | SQL authentication fails | Create least-privilege DB accounts |
| "Whitelist all of `10.0.0.0/8` for convenience." | Overbroad, breaks IPAM | Whitelist exact FC vSwitch ranges needed |
| "Two subnets exist, so allowlisting one is fine." | Random failures on one subnet | Audit all FC vSwitch CIDRs |
| "Deny-all egress SG is totally safe." | Breaks FC ICMP connectivity checks and DB access | Permit required system traffic and targets |
| "Serverless functions don't need pooling." | DB connection churn and timeouts | Reuse bounded instance-scoped pools |
| "FC scaling doesn't impact the database." | Exceeds `max_connections` | Align function quotas + pool max with DB capacity |
| "TCP connect passed, so SQL queries work." | TLS/auth/SQL grants can still fail | Test DNS/TCP/TLS/auth/query step by step |
| "Different VPCs route automatically." | Timeouts | Use CEN/peering/endpoints per rules |
| "Enabling Internet fixes OSS AccessDenied." | Leaves permissions broken, widens exposure | Fix RAM/bucket policies and endpoints |
| "NAS is a local temp disk." | Wrong lifecycle and cost model | Manage NAS mounts/permissions explicitly |
| "Event retry means exactly-once." | Duplicate transactions | Enforce DB uniqueness/idempotency/outbox |
| "Functions only cost money when invoked." | NAT/EIP/provisioned/RDS still bill | Apply full-architecture FinOps |

## 29. Self-Check Questions

**1. Why can't a function reach private RDS in the same account by default?** Because functions are not attached to a customer VPC by default; VPC Access must be enabled.

**2. How do VPC Access and VPC-only invocation differ?** One controls function → VPC egress; the other restricts caller → function ingress.

**3. Does RDS in the same VPC need an Internet NAT Gateway?** No; use the private endpoint, SGs, and whitelists.

**4. Which addresses belong in the RDS whitelist?** The CIDRs of the FC vSwitches actually needing access, never `0.0.0.0/0`.

**5. Can an SG alone replace passwords and TLS?** No; connectivity, authentication, and encryption are independent layers.

**6. Why can a VPC-enabled function still call public APIs?** Because default FC Internet NIC access may be enabled, or the VPC has NAT/routes.

**7. How do you get a static public IP?** NAT Gateway + EIP/SNAT, disabling default public NIC per docs.

**8. Does `403 AccessDenied` always mean a missing RAM role?** No. It could be VPC-bound invocation or ENI/API permissions; read the error message.

**9. Why doesn't a passing socket probe prove queries work?** It hasn't verified TLS, database auth, or SQL grants.

**10. How can scale-out break RDS?** Many instances open parallel connections and queries exceeding DB capacity.

**11. Do plenty of vSwitch IPs guarantee zero throttling?** No; FC concurrency quotas, backend limits, and network bounds still apply.

**12. Why are two vSwitches recommended?** Reduces IP exhaustion and single-AZ failure risk; remember to whitelist/route both.

**13. Does the OSS SDK strictly require FC VPC access?** Not necessarily; it depends on the endpoint and function role. Private NAS/RDS usually require VPC.

**14. How does NAS differ from function `/tmp`?** NAS has a mount target, shared file storage, and an independent lifecycle; `/tmp` is runtime-scoped temporary disk.

**15. What must be done when FC and a database sit in different VPCs?** Design bidirectional private connectivity with routes/SGs/DNS, or an approved public EIP path if no private link exists.

## 30. Official Alibaba Cloud Documentation

The references below were verified against **2026** versions. Menu names, AZs, quotas, APIs, and billing can change; before production deployment, check live Region/edition/SDK details:

1. [Function Compute – Configure network settings](https://www.alibabacloud.com/help/en/functioncompute/configure-network-settings) – VPC/Internet egress, ingress VPC binding, vSwitch/SG, and network errors; updated 2026-10-15.
2. [Function Compute – Access private VPC resources](https://www.alibabacloud.com/help/en/functioncompute/how-to-access-private-vpc-resources-within-a-function) – enabling VPC and IP planning.
3. [Function Compute – How does FC access RDS?](https://www.alibabacloud.com/help/en/functioncompute/how-does-function-compute-access-rds-1) – RDS private endpoints, whitelists, credentials.
4. [Function Compute – Database IP whitelist configuration](https://www.alibabacloud.com/help/en/functioncompute/how-to-configure-an-ip-address-whitelist-when-i-access-a-database) – whitelisting FC vSwitch CIDRs; updated 2026-09-21.
5. [Function Compute – Access Tair/Redis](https://www.alibabacloud.com/help/en/functioncompute/access-redis-example) – private Redis endpoint, IP whitelist, and permissions.
6. [Function Compute – VPC Internet access options](https://www.alibabacloud.com/help/en/functioncompute/how-do-functions-in-a-vpc-access-the-internet-1) – default Internet vs. NAT.
7. [Function Compute – Configure static public IP](https://www.alibabacloud.com/help/en/functioncompute/configure-static-public-ip-addresses) – NAT Gateway/EIP/SNAT.
8. [Function Compute – Service-linked role](https://www.alibabacloud.com/help/en/functioncompute/service-linked-role-of-function-compute) – `AliyunServiceRoleForFC`, ENI, and VPC permissions.
9. [Function Compute – Use a function role](https://www.alibabacloud.com/help/en/functioncompute/grant-function-compute-permissions-to-access-other-alibaba-cloud-services) – temporary STS credentials for OSS/SLS/KMS.
10. [Function Compute API – VPCConfig](https://www.alibabacloud.com/help/en/functioncompute/api-fc-2023-03-30-struct-vpcconfig) – `vpcId`, `vSwitchIds`, `securityGroupId`, `role`.
11. [Function Compute – Troubleshoot database connection](https://www.alibabacloud.com/help/en/functioncompute/how-to-troubleshoot-database-access-failures) – 400/403/VPC/whitelist.
12. [Function Compute – Unsupported vSwitch zone](https://www.alibabacloud.com/help/en/functioncompute/vswitch-is-in-unsupported-zone) – FC-supported AZs.
13. [Function Compute – Custom DNS](https://www.alibabacloud.com/help/en/functioncompute/configure-custom-dns-settings-for-functions) – DNS resolvers, `/etc/resolv.conf`, runtime limits.
14. [Function Compute – Instance concurrency](https://www.alibabacloud.com/help/en/functioncompute/configure-the-concurrency-of-a-single-instance) – lowering instance/IP count, reusing DB connections.
15. [Function Compute – Function quotas](https://www.alibabacloud.com/help/en/functioncompute/overview-of-configuring-the-maximum-number-of-on-demand-instances) – protecting RDS via concurrency caps.
16. [Function Compute – Handle trigger bursts](https://www.alibabacloud.com/help/en/functioncompute/how-to-ensure-the-function-respond-normally-under-heavy-requests) – instance concurrency and provisioned instances.
17. [Function Compute – Quotas and limits](https://www.alibabacloud.com/help/en/functioncompute/limits-of-usage) – runtime/network/concurrency limits.
18. [Function Compute – Mount OSS file systems](https://www.alibabacloud.com/help/en/functioncompute/configure-an-oss-file-system-1) – internal/public OSS endpoints.
19. [File Storage NAS – Mount scenarios](https://www.alibabacloud.com/help/en/nas/user-guide/usage-notes) – NAS VPC mount target and permission groups.
20. [Virtual Private Cloud – Private access to cloud services](https://www.alibabacloud.com/help/en/vpc/vpc-connection-to-cloud-service) – gateway endpoints and PrivateLink.

**Summary:** To let functions consume private data on Alibaba Cloud, checking **Access to VPC** alone is never enough. Ensure **proper VPC/vSwitch/AZ/SG/ENI roles**, **private endpoints + whitelists + database auth/TLS**, **correct Internet/NAT settings**, plus **concurrency budgets, HA, secrets, auditing, monitoring, and rollback**. Verify along the chain **DNS → TCP → TLS → auth → query → business logic**, confirming that as the function scales under load, both data and costs remain within bounds.
