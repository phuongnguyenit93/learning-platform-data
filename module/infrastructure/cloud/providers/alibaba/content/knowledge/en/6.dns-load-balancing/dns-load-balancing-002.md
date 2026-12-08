# PrivateZone and Private Network DNS Resolution on Alibaba Cloud

> **Chapter:** DNS and Load Balancing
>
> **Module:** `CLOUD_PROVIDERS_ALIBABA`
>
> **Context:** Building and operating applications on Alibaba Cloud from accounts, RAM, VPC, ECS, OSS, and databases to containers, serverless, and event integration; designing secure, scalable, observable, and cost-controlled infrastructure.

A Spring Boot service inside a VPC frequently needs to locate internal applications, RDS MySQL, an internal-facing ALB, or monitoring system endpoints. If every application relies on hardcoded IP addresses, every ECS replacement, database failover, or environment migration requires configuration changes. **Alibaba Cloud DNS PrivateZone** (often referred to as **Private Zone / Private DNS** in the newer console) lets you manage domain names that resolve only within selected private network scopes.

This lesson walks through VPC resolution mechanics, creating a **user-defined zone**, adding DNS records, assigning **effective scope** to VPCs, verifying results from ECS, and integrating with hybrid networks. Examples use the test domain `lab.example.test` and RFC 1918 private IPs strictly for learning.

## 1. Learning Outcomes

After this lesson, learners can:

1. Distinguish between **public DNS**, **private authoritative DNS**, **recursive resolver**, **zone**, **record**, and **effective scope**.
2. Explain how an ECS instance inside an Alibaba Cloud VPC uses the default resolver addresses `100.100.2.136` and `100.100.2.138` to look up domain names.
3. Create a Private Zone, add A/CNAME/TXT records, and assign the exact VPCs permitted to resolve them.
4. Explain how private records can **override public DNS answers** within a VPC, along with the risk of breaking resolution for undeclared names.
5. Distinguish **being able to resolve a name** from **being allowed to connect**: DNS does not replace routes, Security Groups, RDS whitelists, RAM, or application policies.
6. Design resolution across multiple VPCs, Alibaba Cloud accounts, and on-premises data center DNS via inbound/outbound endpoints.
7. Verify TTL, cache, query flows, service charges, observability, and common errors such as `NXDOMAIN` or `UnknownHostException`.

## 2. Fundamentals: Domains, DNS Queries, and Private Networks

**DNS** maps a meaningful name for applications to other technical information. For example, `api.lab.example.test` can return the private IPv4 `10.42.10.20`; the name `db.lab.example.test` can be a CNAME alias pointing to the internal endpoint of RDS.

Three components must be distinguished:

| Component | Role | Example |
|---|---|---|
| **DNS client / stub resolver** | Application/OS needing to look up a domain | Spring Boot, `dig`, `getent hosts` |
| **Recursive DNS resolver** | Receives queries, checks cache, forwards or finds answers | Default DNS inside an Alibaba Cloud VPC |
| **Authoritative DNS zone** | Stores canonical records for a namespace | Private Zone `lab.example.test` |

Common record types:

| Record | Purpose | Example in lab network |
|---|---|---|
| **A** | Name → IPv4 address | `api.lab.example.test → 10.42.10.20` |
| **AAAA** | Name → IPv6 address | Used only when workloads have corresponding IPv6 |
| **CNAME** | Alias → another DNS name | `db.lab.example.test → internal RDS endpoint` |
| **TXT** | Stores text strings for defined purposes | Internal verification metadata, no secrets |
| **SRV** | Describes service, port, priority/weight | Some service discovery applications |
| **PTR** | Reverse lookup IP address → name | Requires appropriate reverse lookup zone |

**TTL (Time To Live)** is the duration a record may be cached at a resolver. A TTL such as `60` seconds allows changing IPs relatively quickly at the cost of more DNS queries; a large TTL reduces some queries but can prolong the time a client sees an old address. TTL does not guarantee every application updates at the exact second: OS, JVM, SDK, connection pools, or proxies may maintain their own caches.

### 2.1. How Does PrivateZone Differ from Public DNS?

| Criterion | Public DNS | Alibaba Cloud DNS Private Zone |
|---|---|---|
| Who can query | Machines using public Internet DNS infrastructure | Clients within **effective scope** using a valid private DNS path |
| Data source | Public zone of the domain | User-defined zone or cloud service-defined zone |
| Example record | `www.example.com → public ALB` | `api.internal.example.com → private ALB` |
| How it applies | Published via Internet DNS | Associated with VPCs or supported private DNS scopes |
| Purpose | Accessing public services | Service discovery, internal names, split-horizon, hybrid DNS |
| Security | Names visible via public DNS per Internet queryability | Limits name exposure; **not a firewall or authentication** |

**Private** here means **resolution scope**, not a guarantee that TCP/HTTPS packets will automatically be blocked from other sources. For example, Internet users cannot look up `api.lab.example.test` via public DNS, but if an administrator accidentally exposes the application's IP/port publicly, private DNS **cannot** block that direct connection.

## 3. Default Resolution Mechanics in an Alibaba Cloud VPC

ECS instances launched from standard images typically receive DNS configuration via DHCP. Alibaba Cloud provides default internal DNS addresses:

```text
100.100.2.136
100.100.2.138
```

These addresses serve domain resolution for ECS, Alibaba Cloud services, and private names managed via Private DNS. For a **user-defined zone**, you must activate Private Zone, create records, and associate VPCs. You do not need to replace the entire `/etc/resolv.conf` on ECS to use a zone: keeping the default DNS is the standard choice.

These are **DNS server addresses**, not application IP ranges and not DNS servers you deploy yourself inside a vSwitch. They are system addresses and must not be reassigned to ECS or used as forward rule targets contrary to product constraints.

### 3.1. Query Flow Inside a VPC

```mermaid
sequenceDiagram
    actor App as Spring Boot / ECS
    participant R as DNS resolver 100.100.2.136
    participant P as Private Zone lab.example.test
    participant B as Backend 10.42.10.20
    App->>R: A api.lab.example.test?
    R->>R: Check cache, scope, and resolution rules
    R->>P: Look up record in effective zone
    P-->>R: A = 10.42.10.20, TTL = 60
    R-->>App: Address 10.42.10.20
    App->>B: Connect HTTP/HTTPS on returned IP
    B-->>App: Response if routes and policies allow
```

The diagram clearly separates **DNS query** from **service connection**: DNS does not transmit HTTP requests to the backend, open Security Groups, or verify database passwords. Once the application has the IP, traffic follows routes/SG/NACL and the target service's permissions.

### 3.2. Two Current Types of Private Zones

Alibaba Cloud distinguishes:

- **User-defined zone:** created and managed by users for record contents; used for names like `lab.example.test`, `svc.internal.example.com`. Billed per zone and queries depending on plan/zone type.
- **Cloud service-defined zone:** created and managed by Alibaba Cloud services for internal endpoints of products. Typically records are read-only and cannot be manually edited in Private Zone; this part incurs no Private DNS zone fee.

Even before activating paid features, default DNS resolution for ECS/containers and cloud service names works. Activating Private Zone is required when you want to add custom zones, forwarding, or advanced management features.

## 4. Effective Scope: The Condition for a Zone to Actually Take Effect

**Creating a zone and records is not enough.** DNS records in a user-defined zone take effect only inside VPCs to which the zone is **associated** (linked via **Effective Scope**), or other scopes supported by the product. Each VPC can have a different DNS view.

Suppose the same name `api.lab.example.test`:

| Client location | Zone `lab.example.test` attached? | Resolver | Expected outcome |
|---|---|---|---|
| ECS in `vpc-app` | Yes | Default Alibaba Cloud DNS | Returns private record `10.42.10.20` |
| ECS in `vpc-analytics` | Not yet | Default Alibaba Cloud DNS | Does not receive private record from this zone |
| Machine on the Internet | Outside scope | Internet resolver | Cannot query the zone's private record |
| ECS in `vpc-app` using third-party DNS | VPC is associated, but queries bypass default resolver | Public/other custom DNS | PrivateZone records may **not** apply |
| ECS in another additionally associated VPC | Yes | Default Alibaba Cloud DNS | Returns private record, but still needs routes/SG to connect |

**Important:** associating a zone with VPC B enables **resolution** but does not automatically establish network connectivity between VPC A and VPC B. If the record returns an IP in VPC A, VPC B needs CEN, VPC peering, or a supported interconnect and allowing policies to call the service. Conversely, CEN connecting two VPCs does **not automatically** allow VPC B to resolve VPC A's zone without configuring effective scope.

A zone can be associated with multiple VPCs across one or multiple Regions/accounts within product limits. For cross-account setups, grant permissions/identities following Alibaba Cloud's verification process, then inspect the actual list of associated VPCs; never assume every VPC in the organization is covered automatically.

## 5. Choosing Domains and Designing Records

### 5.1. Intentional Naming

The examples use `lab.example.test` — the `.test` suffix is reserved for testing; users must substitute an internal domain from their organization's naming plan in real deployments. A common pattern is creating an **internal subdomain** under a company-owned domain, such as `internal.example.com`.

Reference record table:

| FQDN | Record | Sample value | Usage |
|---|---|---|---|
| `api.lab.example.test` | A | `10.42.10.20` | Lab app ECS with static/stable IP |
| `api-b.lab.example.test` | A | `10.42.11.20` | ECS in a second Zone |
| `gateway.lab.example.test` | CNAME | DNS name of a real **internal-facing ALB** | Internal gateway for multiple backends |
| `db.lab.example.test` | CNAME | Actual RDS internal DNS endpoint | Keeps app decoupled from DB IP changes |
| `check.lab.example.test` | TXT | `"dns-lab-ok"` | Used to test record administration |
| `_svc._tcp.lab.example.test` | SRV | Service record with appropriate priority/weight/port | Only when clients support SRV lookups |

If an application uses RDS, use the **DNS endpoint provided by RDS** or a CNAME to that endpoint rather than pinning RDS's current IP. RDS can change IPs after failover or maintenance; hardcoding IPs defeats self-healing.

For HTTP(S) applications behind ALB, using a **CNAME to the internal ALB's DNS name** is usually more resilient than an A record pointing to an ALB IP. Check CNAME restrictions at the zone apex and product alias capabilities; in our examples we use the hostname `gateway`, not the apex.

### 5.2. DNS Records Do Not Perform Automatic Health Checks

Creating two A records for the same name can cause resolvers to return multiple IPs or apply round-robin/weighted policies depending on zone type and product capability. **This does not automatically guarantee removing an unhealthy backend.** When application load balancing, health checks, and backend replacement are needed, use an **internal-facing ALB/NLB/CLB** or a service discovery mechanism with proper health checking.

| Design approach | Strengths | Limitations |
|---|---|---|
| A record to one ECS | Simple, easy to verify | Coupled to IP/host |
| Multiple A records | Simple DNS answer distribution | Clients/caches may pick different IPs; no built-in health guarantee |
| CNAME to internal ALB | Decouples app hostname from backend list | Requires LB configuration/cost and VPC connectivity |
| Platform service discovery | Suitable for dynamic Pods/apps | Requires integrating platform mechanisms and dedicated DNS rules |

Avoid using PrivateZone to replace all traffic routing, API authentication, or L7 load balancing. DNS solves **name → destination**, while ALB solves **connection/request distribution**.

### 5.3. Choosing TTL

Set TTL according to actual change cadence:

- **60 seconds**: suitable for labs or cutovers needing quick adjustments; increases query/cache refresh volume.
- **300 seconds**: can fit infrequently changing records; lowers queries but transitions may be slower.
- **High TTL**: only for sufficiently stable records with incident controls already in place.

These are illustrative values; verify TTL ranges supported by Alibaba Cloud and how **accelerated/regular** zone types handle billing/caching. In the accelerated zone model, client queries may be billed regardless of TTL; OS/JVM caching still affects actual query volume generated.

## 6. Private DNS and Public DNS with the Same Name: Split-Horizon, Overrides, and Cache

A company owning `example.com` might create:

- **Public DNS**: `api.example.com → 203.0.113.10` (documentation example IP).
- **Private Zone** also named `example.com`: `api.example.com → 10.42.10.20`.
- Inside associated VPCs, queries via Private DNS return the private record; Internet users see the public record.

This is **split-horizon DNS**: the same FQDN yields results depending on scope/resolver. Useful when internal apps must stay on private networks while Internet clients go through public gateways, though it requires thorough testing.

### 6.1. Risk of Shadowing Public Records

A broad private zone like `example.com` can prevent undeclared hostnames from **resolving via public DNS** from associated VPCs, depending on the **recursive resolution proxy for subdomains** setting. For example, after adding `api.example.com` to a Private Zone, an app in the VPC querying `payments.example.com` may get `NXDOMAIN` if no record exists and the appropriate proxy is not enabled.

Alibaba Cloud provides the **Subdomain Recursive Resolution Proxy** option: when enabled, subdomains not matching private records can continue resolving via public recursive DNS per product rules. Enabling it can cause an internally undeclared hostname to return a public IP, so do not assume every missing record is blocked; test carefully against your actual zone type and configuration.

To minimize conflicts:

1. Prefer narrow zones like `svc.internal.example.com` instead of occupying all of `example.com` if only internal service names are needed.
2. Audit public hostnames currently used by applications inside the VPC.
3. Check the **Recursive Resolution Proxy** status before changing scope.
4. Create necessary records **before** associating the zone with a VPC carrying live traffic.
5. Test both existing and undeclared hostnames to understand fallback behavior.
6. Prepare a scope rollback plan if DNS affects running services.

### 6.2. Lookup Order and Caching

A query from ECS may traverse: **authoritative private record → cache → forward rule (if matched) → recursive DNS**. Exact lookup details and when an authoritative zone blocks fallback depend on proxy configuration. CNAMEs can trigger additional queries; a CNAME pointing to itself can cause loops.

When updating records, not all clients see the new result at once. Beyond the DNS record's TTL, consider:

- OS DNS cache or local caching daemon.
- Caches inside JVM/Java runtime, Java apps, and HTTP clients.
- DNS cache in intermediate proxies or load balancers.
- Connection pools keeping open connections to old IPs.
- Negative caching for `NXDOMAIN` answers.

**Operational lesson:** when migrating IPs, lower TTL before cutover, observe actual caching, and keep old backends running during an appropriate transition window. Do not treat record updates as instantaneous failover.

## 7. Lab 1 — Creating a User-Defined Zone and Resolving Within One VPC

### 7.1. Environment and Prerequisites

- An Alibaba Cloud account/RAM identity with assigned permissions to manage Private DNS and VPC.
- A test VPC `vpc-app-lab`, e.g., CIDR `10.42.0.0/16`; one client ECS inside the VPC.
- A server ECS with a private IP such as `10.42.10.20` or a validly allocated private IP in the VPC.
- DNS zone `lab.example.test`, for lab use only. Do not configure customer names or production domains.
- A plan to monitor and delete the zone when no longer needed, as custom zones and queries can incur charges.

No public DNS record is needed for this name. If no real server exists yet, you can still test the **resolution** step using an A record pointing to a lab private IP; the `curl` step succeeds only when a service is running and networking allows it.

### 7.2. Step 1 — Check the Active Resolver

On the Linux client ECS:

```bash
# View DNS servers used by the machine
cat /etc/resolv.conf

# Check if the OS runs systemd-resolved
resolvectl status

# Test internal resolvers directly, even if the OS uses a stub resolver
dig @100.100.2.136 example.com A
dig @100.100.2.138 example.com A
```

`resolvectl` only runs on systems with this tool; skip if unavailable. An ECS instance may display nameserver `127.0.0.53` due to a local stub resolver while upstream remains `100.100.2.136`/`100.100.2.138`. In that case, use `resolvectl status` or the corresponding DNS tool to view upstreams rather than immediately assuming misconfiguration.

If an ECS had its DNS changed to a public Internet resolver, PrivateZone records may not appear. Restore resolution to Alibaba Cloud DNS or configure valid conditional forwarding; do not blindly change DNS across the entire host without checking environment impact.

### 7.3. Step 2 — Activate and Create the Private Zone

1. Go to **Alibaba Cloud DNS → Private DNS / Private Zone** in the console.
2. Activate Private Zone if custom user-defined zones are not yet enabled. Review terms and billing per lab requirements.
3. Choose **Authoritative Zone → User Defined Zones → Add Zone**.
4. Enter `lab.example.test`; choose the zone type and the **Subdomain Recursive Resolution Proxy** option per test needs. Record the proxy setting.
5. Save the zone and open **Settings** to add records.

**Do not attach effective scope while the zone has no records** if it is a domain actively used by systems. Alibaba Cloud recommends adding records before attaching the zone to a VPC to avoid resolution failures while the zone is empty.

### 7.4. Step 3 — Create DNS Records

Under **Settings → Add Record**, create:

| Hostname in zone | Type | Value | Sample TTL |
|---|---|---|---|
| `api` | A | `10.42.10.20` | 1 minute |
| `api-b` | A | `10.42.11.20` if a valid second ECS exists | 1 minute |
| `check` | TXT | `dns-lab-ok` | 1 minute |

If a real internal ALB and RDS exist, you can add:

- `gateway` CNAME to the **internal ALB's DNS name**.
- `db` CNAME to the **RDS internal endpoint**.

Do not use the same hostname for both a CNAME and another A record in violation of DNS rules. Do not enter fake IPs for production records: `10.42.11.20` is meaningful only if a resource with that exact IP exists.

### 7.5. Step 4 — Associate the VPC via Effective Scope

1. Return to the **User Defined Zones** list.
2. Select `lab.example.test` → **Effective Scope**.
3. Under **Effective in VPCs**, select the exact `vpc-app-lab` in the relevant Region/account.
4. Save and verify the VPC appears in the scope table.
5. Do not test-associate production VPCs or another team's VPC without management authorization.

**Resolution first, connectivity second:** if an ECS in another unassociated VPC queries `api.lab.example.test`, it does not receive private records from this zone; if another VPC is associated, it can receive `10.42.10.20` yet still lacks an automatic route to the lab VPC.

### 7.6. Step 5 — Verify DNS and HTTP

On the client ECS in `vpc-app-lab`:

```bash
# Verify A record via Alibaba Cloud resolvers
dig @100.100.2.136 api.lab.example.test A +noall +answer
dig @100.100.2.138 api.lab.example.test A +noall +answer

# Check via the OS default resolution path
getent hosts api.lab.example.test
dig api.lab.example.test A

# Check TXT record
dig @100.100.2.136 check.lab.example.test TXT +short

# Test connection if the server ECS serves HTTP/8080
curl --connect-timeout 5 http://api.lab.example.test:8080/health
```

Expected DNS response for the illustrative A record:

```text
api.lab.example.test. 60 IN A 10.42.10.20
```

Actual TTL values may be lower than `60` because part of the cache lifetime has elapsed. `dig` returning the right A record while `curl` fails **does not prove DNS is broken**: check whether the service listens on port 8080, routes, Security Groups, and application policies.

Do not rely on `ping` as the sole way to conclude a service is working; ICMP may be blocked while TCP/HTTP still works.

### 7.7. Step 6 — Test Scope and Record Updates

- If permitted to create a second ECS in an **unassociated** VPC, verify `api.lab.example.test` does not resolve private records from this zone.
- Spin up a real API B ECS at a new IP (e.g., `10.42.11.20`), then update the `api` A record to the new IP.
- Record the update timestamp and when clients begin seeing the new result, comparing against TTL/cache.
- Run both HTTP tests and check application logs after updating the record.
- Clean up test records/zones upon completion and check for any remaining billable charges.

Before deleting a zone, remember to disassociate scope and confirm no services still depend on that name; deleting a zone in production can break name resolution for applications.

## 8. Lab 2 — Using Internal DNS for Spring Boot, RDS, and ALB

In Java applications, avoid hardcoding internal addresses when stable names exist. Illustrative configuration, where `db.lab.example.test` is a CNAME created to point to the actual RDS internal endpoint:

```yaml
spring:
  datasource:
    url: jdbc:mysql://db.lab.example.test:3306/appdb?sslMode=REQUIRED
    username: <DB_USER_FROM_SECRET_MANAGER>
    password: <DB_PASSWORD_FROM_SECRET_MANAGER>

app:
  internal-api:
    base-url: https://gateway.lab.example.test
```

In production, retrieve credentials from Secrets Manager or an organization-managed secret store; do not commit real values into YAML. TLS configuration for MySQL must verify certificates and hostnames per the actual JDBC driver/engine rather than just setting `sslMode` and assuming server spoofing protection.

When Spring Boot calls `gateway.lab.example.test`, DNS returns the internal ALB's name/IP; then **ALB** decides which backend receives the request based on listener/server group config and health checks. DNS does not replace authorization at ALB, RAM, security groups, or service authentication.

For Docker/ACK workloads, DNS usually passes through CoreDNS or the platform's resolver layer before reaching Alibaba Cloud DNS. Check upstream DNS and cluster conditional forwarding configuration if services do not resolve PrivateZone; do not assume directly editing `/etc/resolv.conf` inside containers is the answer.

### 8.1. Warning About Java DNS Caching

The JVM can cache DNS answers at the runtime level. Some applications also reuse sockets in HTTP pools or JDBC pools after DNS has updated. When changing a record to switch to a new backend, check:

1. Which resolver the JVM/OS uses and its actual cache lifetime.
2. Whether TTL/negative TTL is overridden by Java security settings or libraries.
3. Whether connection pools continue holding connections to the old IP.
4. Whether load balancers/RDS use their own DNS-endpoint-based failover mechanisms.
5. Whether the application needs to reconnect and refresh endpoints upon error.

Do not set JVM cache TTL to 0 in all environments just so "DNS is always fresh": doing so can increase queries, latency, or cost. Choose a lifetime aligned with failover needs and caching capabilities.

## 9. PrivateZone Across Multiple VPCs and Accounts

### 9.1. One Zone, Multiple VPCs

Suppose a system has:

- `vpc-app` in Region A, CIDR `10.42.0.0/16`.
- `vpc-batch` in Region A or Region B, CIDR `10.43.0.0/16`.
- API service running only at `10.42.10.20` inside `vpc-app`.
- Both need to resolve `api.lab.example.test`.

You can associate both VPCs in **effective scope** if Regions and accounts fit feature limits. Clients in both VPCs can then resolve the same record. If `vpc-batch` has no network connectivity to `vpc-app`, the DNS answer is still `10.42.10.20`, yet TCP requests will time out. You must establish **CEN/Transit Router**, VPC peering, or appropriate private connectivity and check Security Groups, bidirectional routes, and non-overlapping CIDRs.

To avoid returning the same remote-Region backend to all clients, you can design separate zones/scopes per Region or use resolution line/weighted policy features where supported by the zone type. Do not assume weighted/geo resolution is always available on every type of user-defined zone.

### 9.2. Cross-Account Association

PrivateZone supports associating a user-defined zone with VPCs belonging to other Alibaba Cloud accounts where product conditions permit, enabling centralized DNS administration. However:

- You need the identity/details of the **target Alibaba Cloud account** and must follow the required verification workflow.
- The account controlling the zone must have appropriate RAM permissions.
- China/International site restrictions, quotas, Regions, and VPC list synchronization must be checked in current documentation.
- Zone and query charges may be borne by the **account owning the zone**; agree on cost allocation beforehand.
- Association does not grant network peering, RAM permissions, or data access in the other account.

**Isolation by user group:** do not attach production, development, and partner VPCs all into one zone containing sensitive names unless all parties are allowed to view the records. Use separate zones/scopes and IAM to limit internal topology exposure.

## 10. Hybrid DNS: Inbound, Outbound, and Forwarding Rules

When an organization has servers in a data center (IDC/on-prem), distinguish two opposite requirements.

| Need | DNS flow | Alibaba Cloud component | Example |
|---|---|---|---|
| ECS in VPC needs to resolve domains managed by on-prem DNS | VPC → IDC DNS | **Forward Rule + Outbound Endpoint** | `ldap.corp.example.com` |
| Servers in IDC need to resolve Alibaba Cloud private names | IDC DNS → Alibaba Cloud private resolver | **Inbound Endpoint** or default resolver addresses via supported connectivity | `api.lab.example.test` |

### 10.1. Outbound Endpoint: VPC Queries IDC DNS

Scenario: RDS/apps on Alibaba Cloud need to call `ldap.corp.example.com`, while the zone `corp.example.com` is hosted on internal DNS server `172.16.10.53`.

```mermaid
flowchart LR
    ECS["ECS in VPC"] --> R["Alibaba Cloud private resolver"]
    R -->|"Forward Rule for corp.example.com"| OUT["Outbound Endpoint in VPC"]
    OUT -->|"UDP/TCP 53 over VPN/CEN/Express Connect"| IDC["IDC DNS 172.16.10.53"]
    IDC -->|"A/AAAA/CNAME response"| OUT
    OUT --> R
```

Steps:

1. Confirm the VPC has private network connectivity to `172.16.10.53` and both sides have routes and policies allowing DNS `UDP/TCP 53`.
2. Open **Private DNS → Forward Zone / Forwarding Management → Outbound Endpoints**.
3. Create an outbound endpoint in the appropriate VPC/Region; select Security Group/source addresses per UI, preferring multiple AZs to reduce risk.
4. Create a **Forward Rule** for zone `corp.example.com` targeting the IDC DNS server IP/port.
5. Set the forward rule's **Effective Scope** to the exact VPCs making queries.
6. Test from ECS with `dig ldap.corp.example.com`; inspect logs/traffic if results are wrong.

An outbound endpoint has **source IPs** seen by the IDC DNS; allow these IPs on the IDC firewall. When moving Regions, verify forward rules and outbound endpoints remain in the same Region/scope per product limits.

### 10.2. Inbound Endpoint: IDC Queries Names in PrivateZone

Scenario: IDC machines need to resolve `api.lab.example.test` in an Alibaba Cloud VPC.

1. Establish supported private network connectivity such as VPN/Express Connect between the IDC and the relevant VPC.
2. If using the default resolver addresses `100.100.2.136`/`100.100.2.138` over that link, verify there are no address conflicts and routing matches documentation.
3. If custom resolver IPs or VPC-specific DNS scope is needed, create an **Inbound Endpoint** in the VPC and record its **service IPs**.
4. On the IDC DNS server, create a **conditional forwarder** for `lab.example.test` pointing to the appropriate service IPs.
5. Allow DNS `UDP/TCP 53` flows over the private link and firewall; verify from IDC clients.
6. Never expose an inbound endpoint's service IP as a public DNS resolver on the Internet.

Inbound/outbound endpoints are billable features. Their Region availability, quotas, IP counts, and connectivity models are subject to change; review documentation before deploying hybrid DNS in production.

**Do not confuse directions:** an outbound endpoint lets a VPC send queries out to external DNS. An inbound endpoint lets DNS outside the VPC send queries **into** Private DNS. Both can be combined in complex topologies, though not every system needs both.

## 11. Security and Governance with PrivateZone

DNS is foundational infrastructure; changing a record incorrectly can send clients to unintended machines or disconnect entire applications.

### 11.1. Protection Rules

1. **Limit RAM permissions:** only authorized operators or pipelines may add/edit zones, records, effective scopes, and forward rules.
2. **Limit scope:** associate zones only with VPCs that need them; avoid exposing internal hostnames to partner or test environments.
3. **Never store secrets in records:** TXT records, hostnames, and change history can be queried by authorized principals; do not store passwords/tokens in DNS.
4. **Separate environments:** use `dev`/`staging`/`prod` naming and separate zones or scopes to avoid overwriting production via test VPC actions.
5. **Pair DNS with networking and IAM:** returning the right IP is not enough; routes, SG, ALB ACL, RDS whitelists, database auth, and RAM policies are still mandatory.
6. **Change control:** record who changed what, timestamp, old/new TTL, rollback target, and real-VPC test results; monitor via ActionTrail where event logging is supported.
7. **Protect forwarders:** avoid DNS forwarding loops, do not configure unapproved public resolvers, and avoid accidentally leaking internal name queries to Internet DNS.
8. **Manage DNS clients:** audit DHCP, container resolvers, systemd-resolved, and custom DNS configs to prevent bypassing PrivateZone.

### 11.2. DNS and Zero Trust Principles

PrivateZone reduces exposure of internal names on Internet DNS, but it **does not authenticate users** when they send TCP/HTTPS requests to services. Even when a client resides in an associated VPC, applications still need TLS, authentication, authorization, and explicit access controls.

Especially for RDS and OSS, using private FQDNs alone never replaces **RDS IP whitelists**, **IAM/RAM roles**, **bucket policies**, **KMS/encryption**, or workload-level access controls.

## 12. Structured Testing: Right DNS, Right Network, Right Application

Build a lab matrix recording **queried DNS server**, **actual record**, **TTL**, and **connectivity outcome**. Do not conflate domain name errors with network errors.

| ID | Test source | Action | Expected result |
|---|---|---|---|
| T1 | ECS in associated VPC | `dig @100.100.2.136 api.lab.example.test A` | **A = 10.42.10.20** |
| T2 | Same ECS | `dig @100.100.2.138 api.lab.example.test A` | Same private record |
| T3 | Same ECS | `dig api.lab.example.test` using default resolver | Returns private record unless DNS was overridden |
| T4 | ECS in unassociated VPC | Query `api.lab.example.test` | Does not receive private record from this zone |
| T5 | External Internet resolver | Query `api.lab.example.test` | Private record is not published via public DNS |
| T6 | ECS in scope | Query `check.lab.example.test TXT` | Returns `dns-lab-ok` |
| T7 | ECS in scope | `curl` to real API | **ALLOW** if routes/SG/app work |
| T8 | ECS in scope | `curl` to API with SG blocking | DNS still succeeds, connection **DENY/timeout** |
| T9 | ECS in scope | Update A record, wait for TTL/cache | Returns new IP once cache refreshes |
| T10 | ECS in scope | Undeclared name in zone | Depends on recursive proxy; note NXDOMAIN or fallback |
| T11 | ECS in second associated VPC | Resolve same name | Returns private record if scope is right |
| T12 | ECS in second VPC with no path to backend | `curl` using private name | DNS may succeed but TCP **DENY/timeout** |
| T13 | ECS querying on-prem domain via outbound forward | `dig ldap.corp.example.com` | Returns result from IDC DNS if path and rule allow |
| T14 | IDC querying PrivateZone via inbound forward | `dig api.lab.example.test` | Returns private record if resolver/scope/hybrid configured |

Tests T11–T14 are extensions when additional VPCs or hybrid environments exist; not mandatory for basic labs.

### 12.1. Reading `dig` Output

In `dig` output, check:

- `SERVER`: IP of the queried resolver. If it is an external DNS outside Alibaba Cloud, PrivateZone results may differ.
- `ANSWER SECTION`: A/CNAME/AAAA/TXT records and remaining TTL.
- `status: NOERROR` with answer: resolver returned records; however, **NOERROR** does not always guarantee an answer exists for the requested record type.
- `status: NXDOMAIN`: name does not exist along the current resolution path. Check zone/scope/proxy.
- `SERVFAIL`/timeout: may be resolver/forward rule/network issues, not merely a missing record.
- `CNAME` chain: must resolve through to the final target; check for loops and record types.

```bash
# Specify DNS server and record type to inspect
dig @100.100.2.136 api.lab.example.test A +noall +answer
dig @100.100.2.136 gateway.lab.example.test CNAME +noall +answer
dig @100.100.2.136 check.lab.example.test TXT +short

# Read full status, server, TTL, and query time
dig @100.100.2.136 missing.lab.example.test A

# Check DNS used by the OS for standard applications
getent ahostsv4 api.lab.example.test
```

Never use `dig @8.8.8.8 api.lab.example.test` as the sole check to claim PrivateZone is broken: public DNS is outside PrivateZone's scope and is not expected to return private zone IPs.

## 13. Common Troubleshooting

| Symptom | Possible cause | Check and resolution |
|---|---|---|
| `NXDOMAIN` for created record | Zone not associated with the right VPC; wrong hostname/zone; proxy setting differs from expectation | Inspect **Effective Scope**, record, and FQDN; test internal resolvers directly |
| `dig` using public DNS returns public IP | ECS/custom resolver default DNS was changed | Check `/etc/resolv.conf`, DHCP, local resolver, CoreDNS upstream |
| ECS in VPC A resolves, VPC B does not | VPC B not in scope or zone in different account from VPC B | Associate VPC B, verify Region, cross-account, and cache |
| VPC B resolves private IP but cannot connect | Missing CEN/peering/VPN, missing route, or SG blocking | Check bidirectional network path; DNS has done its job |
| Spring Boot throws `UnknownHostException` | OS/JVM/Pod not using private DNS, negative cache, record missing | Run `dig` inside exact ECS/Pod, check upstream DNS, TTL/negative cache |
| App still calls old IP after record change | Client/JVM/HTTP pool holds cache or open connections | Check client/cache TTL, recycle connections if needed; wait for transition |
| Apps in VPC lose resolution of some public names | Private Zone with same domain shadows public records; missing recursive proxy | Check proxy status, add records, or narrow zone/scope |
| On-prem DNS does not return PrivateZone | Missing conditional forwarder/inbound endpoint, VPN route, or port 53 firewall | Check IDC DNS server, target service IP, and private network |
| VPC cannot look up IDC zone | Forward rule wrong domain/scope, outbound endpoint broken, IDC DNS rejects source | Check rule, outbound source IPs, routes/ports TCP+UDP 53 |
| CNAME loops or target unresolvable | Self-referencing alias or target in shadowed zone | Trace step by step with `dig`, fix CNAME chain |
| `curl`/`nc` fails while `dig` succeeds | Service, SG/ACL, route, TLS, or auth | Do not change DNS hastily; check connectivity at layers 3/4/7 |
| Unexpected DNS bill increase | Increased zones/queries, enabled traffic analysis, forward/inbound endpoints, accelerated zone | Review billing, query sources, and TTL/caching; remove leftover lab resources |

### 13.1. Six-Step Diagnostic Procedure

1. Confirm the **FQDN** and record type queried (`A`, `AAAA`, or `CNAME`).
2. Confirm the **client is in the right VPC, account/Region, and uses the right resolver**.
3. Check **zone**, **record**, **effective scope**, and **recursive proxy** configuration.
4. Query directly via `100.100.2.136`/`100.100.2.138`; compare with application DNS.
5. If DNS returns the right IP, check **routes, SG/NACL, ports, TLS, and auth** of the target service.
6. If multiple VPCs/IDCs are involved, inspect **inbound/outbound endpoints, forwarding rules, scope, VPN/CEN, and logs**.

You can record request IDs, timestamps, and FQDNs in incident reports; avoid logging tokens, cookies, passwords, or sensitive data.

## 14. Observability and Cost Control

### 14.1. Billable Components

Private DNS / Private Zone uses a usage-based billing model. Depending on enabled features, charges may include:

| Feature | Cost driver | When needed |
|---|---|---|
| **User-defined Authoritative Zone** | Zone count converted by type/record and query count | Managing custom internal DNS names |
| **Cache management** | Cached domains, cache clear operations | Only for specialized caching requirements |
| **Forward Zone / Outbound Endpoint** | Outbound source IPs over time and forwarded queries | ECS/VPC querying IDC or external DNS |
| **Inbound Endpoint** | Number of service IPs and query volume | IDC or custom DNS clients querying PrivateZone |
| **Traffic Analysis / SLS delivery** | Volume of DNS logs analyzed/shipped to SLS, possible SLS fees | Observability, incident analysis, auditing |

**Cloud service-defined zones** and default internal cloud service resolution follow different pricing policies from user-defined zones. Do not deploy self-managed DNS servers merely to resolve cloud service names already supported by Alibaba Cloud.

Consult official billing pages by Region and time; never hardcode prices from a tutorial into production budgets. Check quotas for DNS records, zones, VPC associations, endpoints, forwarding rules, and QPS before large-scale deployments.

### 14.2. What to Monitor?

- **DNS query volume** by zone and source: detect query loops or uncached applications.
- **NXDOMAIN/SERVFAIL, response latency, and cache hit rate**: measure resolution quality.
- **Record and scope changes**: track administrative actions/change logs where supported.
- **Post-resolution application health**: DNS working properly does not prevent ALB/RDS failures.
- **Feature-based costs**: note that hourly endpoints may continue accruing charges even with zero traffic.

Enable network traffic analysis only with clear operational objectives and appropriate DNS query log retention policies. Queried names can reveal internal service topology; log viewing permissions must also be restricted.

## 15. Comprehensive Practice: One Stable Name for Multi-Environment Spring Boot

**Context:** An enterprise operates a Spring Boot application across two environments `dev` and `prod` on Alibaba Cloud. The app uses internal ALB, RDS, and OSS. A data processing group in another VPC needs to call the internal API; a branch office with IDC DNS wants to resolve certain cloud names.

**Requirements:**

1. Propose namespaces such as `dev.internal.example.com` and `prod.internal.example.com`; explain why zones/scopes should be separated.
2. Draw the `Spring Boot → resolver → Private Zone → internal ALB/RDS` flow, identifying IAM/RAM permissions and networking needed after DNS returns an answer.
3. Build a table of required A/CNAME/TXT DNS records; consider TTL for services needing rapid backend swaps.
4. Design effective scopes for app, batch, and production VPCs so dev users do not automatically see all prod records.
5. Create a lab user-defined zone, add records before associating the VPC, and verify with `dig` on ECS.
6. Test querying an undeclared name in the zone; compare enabling/disabling recursive proxy if supported in the lab.
7. Prove **DNS succeeds while connection is blocked** using a Security Group/port test in an authorized environment.
8. If batch is in another VPC, identify additional routes/CEN/SG needed; explain why scope association does not create network connectivity.
9. If an IDC exists, choose the right inbound or outbound endpoint and describe conditional forwarding.
10. Record T1–T14 results fitting the environment; prepare record/scope rollback plans and clean up billable resources.

**Deliverables:** DNS and data flow diagrams, zone/record/TTL table, effective scope table, redacted `dig`/`curl` results hiding sensitive internal details, ALLOW/DENY matrix, hybrid DNS plan, and cost estimate table.

**Pass criteria:**

| Criterion | Evidence |
|---|---|
| Understands resolution scope | Same zone returns private records only inside associated VPCs |
| Configured properly | User-defined zone, records, effective scope, and default resolver work |
| Separates DNS from connectivity | Explains cases where `dig` succeeds but `curl` fails |
| Protects public DNS | Checks conflicts/split-horizon and recursive proxy behavior |
| Access controls | RAM permissions and zones/scopes follow least privilege, no secrets in DNS |
| Clear hybrid direction | Inbound for IDC querying PrivateZone; outbound for VPC querying IDC |
| Operable | Knows TTL, caching, logging, rollback, and costs |

### Self-Check Questions

1. **If you create `api.lab.example.test` without associating a VPC, can ECS resolve it?** Not via that zone's PrivateZone; a valid effective scope is required.
2. **Does associating a zone with a second VPC automatically create a network route between the two VPCs?** No. DNS scope and network connectivity are separate configurations.
3. **What are `100.100.2.136`/`100.100.2.138`?** Alibaba Cloud's default internal DNS service addresses.
4. **Does PrivateZone replace Security Groups or RDS whitelists?** No. DNS only resolves names; those layers control service access.
5. **Can the same hostname be used for public and private while returning different IPs?** Yes, via split-horizon and scope; check impact on unconfigured names.
6. **Why are multiple A records insufficient to replace ALB?** Resolvers return addresses without guaranteeing application-level health checks/failover.
7. **If ECS needs to query IDC DNS, which endpoint is chosen?** Outbound endpoint and forwarding rule when using the PrivateZone model.
8. **If IDC needs to look up Alibaba Cloud PrivateZone hostnames, which endpoint is chosen?** Inbound endpoint or default private resolver over a supported interconnect.
9. **Why might the JVM still call an old IP after updating an A record?** Due to DNS/JVM/client caches or pools holding open connections.
10. **Why can a custom zone generate a bill even when used purely internally?** Because PrivateZone user-defined zones, queries, and advanced endpoints/logs can be billable.

## 16. Official Alibaba Cloud Documentation

The links below serve as technical references to verify UI details and service limits updated through 2026; open the documentation matching your exact Region/console before production changes.

1. [Private DNS overview / PrivateZone](https://www.alibabacloud.com/help/en/dns/pvtz-what-is-intranet-domain-name-resolution): internal resolution, user-defined zones, effective scope, and endpoints.
2. [Activate Private Zone](https://www.alibabacloud.com/help/en/dns/pvtz-opening-service): activating additional features and comparing free/paid capabilities.
3. [Quick start for Private Zone](https://www.alibabacloud.com/help/en/dns/pvtz-quickly-use-the-built-in-domain-name-resolution): sequence of zone → record → effective scope → verify on ECS.
4. [Add a DNS record](https://www.alibabacloud.com/help/en/dns/pvtz-add-resolution-record): A, AAAA, CNAME, MX, TXT, PTR, SRV, and TTL.
5. [Set domain name scope](https://www.alibabacloud.com/help/en/dns/pvtz-effective-scope-settings): associating zones/forward rules with VPCs.
6. [Subdomain Recursive Resolution Proxy](https://www.alibabacloud.com/help/en/dns/pvtz-subdomain-name-recursive-resolution-proxy): behavior of undeclared hostnames and public DNS fallback.
7. [Create inbound endpoint](https://www.alibabacloud.com/help/en/dns/pvtz-inbound-endpoint): DNS service for IDC/custom resolvers querying PrivateZone.
8. [Forward Zone / Forwarding management](https://www.alibabacloud.com/help/en/dns/pvtz-forwarding-management): outbound endpoints, forwarding rules, and effective scope for hybrid DNS.
9. [Associate VPCs across accounts](https://www.alibabacloud.com/help/en/dns/pvtz-cross-account-vpc-association): multi-account DNS management.
10. [Private DNS limits](https://www.alibabacloud.com/help/en/dns/pvtz-restrictions-on-use): quotas and limits on records, VPCs, endpoints, and QPS.
11. [Private Zone billing](https://www.alibabacloud.com/help/en/dns/pvtz-product-billing): billable items for zones, queries, endpoints, and traffic analysis.
12. [VPC DHCP options and DNS hostnames](https://www.alibabacloud.com/help/en/vpc/dhcp-option-set-and-dns-hostname): default resolvers for ECS and VPC DNS options.

**Key takeaway:** PrivateZone provides **a private, VPC-scoped, centrally managed naming system**. For accessing a service by hostname to actually work, you simultaneously need valid DNS, **a network path to the target IP**, **permitting policies**, and a **ready target service**. Designing all four conditions allows Alibaba Cloud applications to evolve infrastructure without depending on hardcoded IPs.
