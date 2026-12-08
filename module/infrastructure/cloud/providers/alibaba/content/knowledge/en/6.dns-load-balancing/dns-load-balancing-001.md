# Alibaba Cloud DNS and Domain Record Management

> **Chapter:** DNS and Load Balancing  
> **Module:** `CLOUD_PROVIDERS_ALIBABA`  
> **Context:** Building and operating Java/Spring Boot applications on Alibaba Cloud, from accounts and RAM, VPC, ECS, RDS, and OSS to containers, serverless, monitoring, security, and cost. This lesson focuses on **DNS and domain record management**, and explains how to route a domain into an HTTPS flow through a load balancer.

## 1. Lesson Objectives

A Java API running on an internal ECS address or at an Application Load Balancer (ALB) endpoint does not yet provide a complete user experience. Clients need a stable domain name such as `api.example.com` that can be resolved and continues to work when backends are replaced, upgraded, or scaled.

DNS (**Domain Name System**) translates names into application-level routing information, such as hostnames to IPv4/IPv6 addresses or another hostname. Alibaba Cloud DNS provides the capability to manage zones and DNS records for domains according to service features. This is the critical layer connecting **domains**, **ALB/SLB**, **Spring Boot applications**, and **operational controls**.

After this lesson, learners can:

1. Distinguish between a **domain registrar**, **DNS hosting / authoritative nameserver**, **recursive resolver**, **zone**, and **record**.
2. Explain the DNS resolution chain from client to authoritative nameserver, along with the role of **delegation**, **TTL**, and caching.
3. Choose and configure key records such as **A, AAAA, CNAME, MX, TXT, CAA, and NS** in the appropriate scenarios.
4. Associate a public hostname with an ALB or application endpoint without confusing DNS with HTTP load balancing, HTTPS, and TLS certificates.
5. Verify domain changes using `dig`, `nslookup`, and `curl`; recognize `NXDOMAIN`, `SERVFAIL`, wrong nameservers, or caches still holding old records.
6. Plan changes, rollbacks, permissions, expiration monitoring, and operational risk controls for DNS in environments with multiple Java services.

**Prerequisites:** understand HTTP/HTTPS, IP, TCP, domains, and VPC, ECS, and ALB components at a conceptual level. Addresses under `example.com` and `example.net` in this lesson are illustrative data for documentation; when practicing, use a domain that you own or are authorized to manage.

## 2. What Does DNS Do in Alibaba Cloud Architecture?

Suppose a user accesses `https://api.example.com/api/orders`. A browser cannot use the domain name string alone to establish an IP connection. It relies on DNS to look up the target address or name, then establishes the network and HTTPS connection.

```mermaid
sequenceDiagram
    actor User as User
    participant Client as Browser / Java Client
    participant Resolver as Recursive DNS Resolver
    participant Auth as Authoritative DNS of the zone
    participant ALB as Alibaba Cloud ALB
    participant App as Spring Boot
    User->>Client: Open https://api.example.com
    Client->>Resolver: Query A/AAAA for api.example.com
    alt No suitable cache entry
        Resolver->>Auth: Query records via delegation
        Auth-->>Resolver: CNAME or A/AAAA, TTL
    end
    Resolver-->>Client: DNS result after required queries
    Client->>ALB: HTTPS to the resolved target
    ALB->>App: Forward per listener/rule/server group
    App-->>ALB: HTTP response
    ALB-->>Client: HTTPS response
```

This is a simplified logical diagram: a recursive resolver may need to sequentially query root, TLD, and authoritative nameservers and follow a CNAME chain until it receives an IP address. A resolver may also already have the result cached and therefore not query the authoritative nameserver on every request.

**Layers do not replace one another:**

| Layer | Problem solved | Does not solve on its own |
| --- | --- | --- |
| **Authoritative DNS** | Which target address/hostname a hostname points to, and mail/validation info | Running the application, selecting backends by HTTP path |
| **Recursive resolver and cache** | Finding the DNS answer and reusing it according to TTL | Guaranteeing all clients receive a new record at the exact same moment |
| **VPC route / Security Group** | Whether an IP path exists and traffic is allowed to the destination | Issuing TLS certificates or fixing DNS record errors |
| **ALB/SLB** | Accepting connections, load balancing to backends, and health checks per features | Registering domain names, managing delegation at the registrar |
| **TLS certificate** | Proving hostname identity and encrypting HTTPS | Resolving a hostname to an IP |
| **Spring Boot** | Processing APIs and business authorization | Automatically creating public DNS records |

**Practical guidance:** DNS serves clients accessing `api.example.com`; ALB routes requests to multiple Spring Boot backend instances; RDS stores data and OSS stores objects. Do not use DNS records as a substitute for health checks, auto scaling, or access control of these services.

## 3. Registrar, Authoritative DNS, Resolver, and Zone

### 3.1. Registrar vs. DNS Hosting

A **registrar** is the entity where you register or renew the right to use the domain name `example.com`. **DNS hosting** is the system that stores the authoritative records of a zone. These two functions may belong to the same provider or two different providers.

If you purchase a domain from another registrar, you can still use Alibaba Cloud DNS as your DNS hosting when the domain and features are supported. You need to declare the zone in the DNS service, obtain the **nameservers (NS)** provided by the service, and update delegation at the registrar/registry following the corresponding procedure.

Merely creating records in Alibaba Cloud DNS is **not enough** if the public Internet still delegates the domain to the old nameservers. Resolvers will query the authoritative system according to the actual delegation; they do not automatically know that you just created a zone on Alibaba Cloud.

### 3.2. Authoritative and Recursive Are Two Different Roles

- **Authoritative DNS:** holds the source-of-truth data for a zone, for example `api.example.com CNAME → ALB hostname`.
- **Recursive resolver:** queried by clients, performs queries to authoritative servers (or responds from cache).
- **Stub resolver:** a component on the device/OS or in the runtime that sends resolution requests to a recursive resolver.
- **DNS cache:** resolved data temporarily stored according to TTL and the implementation policy of the resolver, operating system, browser, or JVM.

Queries from a browser to a recursive resolver may be handled by an ISP, operating system, corporate network, or another DNS resolver service. Therefore, modifying a record may be seen by users on different networks at different times.

A service called **Public DNS resolver** (if used) plays the role of resolving queries for clients; it must be distinguished from **managing the authoritative zone** of a domain in Alibaba Cloud DNS. Similarly, **Private DNS** serves internal name resolution within configured VPC scopes and does not automatically publish records to the Internet.

### 3.3. Zone and Record Names

For the zone `example.com`:

| Record name in the console | Corresponding FQDN | Meaning |
| --- | --- | --- |
| `@` (notation used by many DNS consoles) | `example.com` | Root domain (*zone apex*) |
| `www` | `www.example.com` | Web frontend |
| `api` | `api.example.com` | API backend |
| `admin.staging` | `admin.staging.example.com` | Staging environment admin |
| `_acme-challenge.api` | `_acme-challenge.api.example.com` | Example domain validation record |

**FQDN** stands for *Fully Qualified Domain Name*. Some interfaces take the **host/record name** relative to the zone, while other tools require the full name. Read the field labels in the Console to avoid accidentally creating `api.example.com.example.com`.

## 4. Delegation: How Does the Internet Know Which Nameserver Is Authoritative?

Simplified flow when migrating DNS hosting:

1. An account holds ownership/administration rights for `example.com` at the registrar.
2. Create or add the `example.com` zone in Alibaba Cloud DNS as supported by the service.
3. The service provides the set of authoritative nameservers applicable to the zone. Record **those exact NS**, do not guess names or copy NS from another domain.
4. Prepare all records that must be retained from the old DNS hosting, including web, email, verification, API, and delegated subdomains.
5. At the registrar, update the domain's nameservers so delegation from the parent zone points to the new NS through the official process.
6. Verify from **parent delegation** and query the new authoritative nameservers directly.
7. Monitor queries from multiple resolvers and web/email services, and keep rollback details until stable.

```mermaid
flowchart TD
    Domain["Domain example.com"] --> Registrar["Registrar / delegation configuration"]
    Registrar --> Parent["Registry/TLD: .com"]
    Parent --> NS["Alibaba Cloud DNS Authoritative NS"]
    NS --> Zone["Zone example.com"]
    Zone --> Rec["api, www, MX, TXT, CAA..."]
```

**Notes when switching nameservers:** NS values in the parent zone may remain cached in recursive resolvers. If the domain has DNSSEC enabled, changing nameservers/DNS operator may also involve **DS** records at the parent and the cryptographic chain of trust. Do not switch NS without a DNSSEC plan. Separately delegated subzones also require reviewing their corresponding NS records.

**If the domain already has active email:** prioritize copying and verifying `MX` and `TXT` records related to SPF/DKIM/DMARC before changing NS. A DNS hosting switch missing mail records can break email while the website keeps working.

## 5. Important Record Types

### 5.1. Record Types and Purposes Table

| Type | Function | Illustrative example | Use case |
| --- | --- | --- | --- |
| **A** | Hostname → IPv4 | `dev.example.com → 192.0.2.10` | Testing with a static IP/EIP of an application |
| **AAAA** | Hostname → IPv6 | `ipv6.example.com → 2001:db8::10` | Services and network paths supporting IPv6 |
| **CNAME** | Alias from one hostname to another hostname | `api.example.com → ALB-DNS-NAME` | Mapping a subdomain to the DNS name provided by ALB |
| **MX** | Specifies email receiving servers and priority | `example.com → mail.example.net`, priority `10` | Mail service |
| **TXT** | Text string for verification/policy | `_acme-challenge.api` or SPF | Proving domain ownership, email authentication |
| **CAA** | Policy of CAs allowed to issue certificates | `0 issue "letsencrypt.org"` | Restricting certificate issuance per configuration |
| **NS** | Delegates/declares nameservers for a zone or subzone | `dev.example.com → dev nameserver` | Delegation |
| **SRV** | Advertises services by port/protocol and priority/weight | `_sip._tcp.example.com` | Certain service discovery use cases |
| **SOA** | Authoritative metadata about the zone | Primary server, zone parameters | Managed by the system in many services |

The IPs `192.0.2.10` and `2001:db8::10` are for documentation; do not use them as real Internet addresses. `ALB-DNS-NAME` is a placeholder to be replaced with the **actual DNS name provided by the ALB Console**. Value syntax, supported record types, and TTL limits must be checked according to the Alibaba Cloud DNS/zone edition in use.

### 5.2. A and AAAA: Pointing to IP Addresses

An **A record** specifies an IPv4 address; an **AAAA record** specifies an IPv6 address. For an ECS with a maintained **static EIP**, an A record may be suitable for labs or simple systems. If ECS instances are frequently replaced and IPs change, pointing directly to instance IPs easily causes outages.

A hostname can have multiple A/AAAA addresses per DNS configuration. However, returning multiple IPs does not mean every backend is health-checked or requests are distributed evenly. Clients and resolvers choose addresses in their own ways; proper health/routing mechanisms are needed if using multiple endpoints.

### 5.3. CNAME: Alias for a Hostname

CNAME allows `api.example.com` to point to the ALB's DNS name; the resolver then continues resolving the target to obtain IP addresses. This keeps the public hostname stable while load balancer endpoints are managed by Alibaba Cloud.

**Two important limitations of CNAME:**

1. A name with a regular CNAME **cannot coexist with other record types at the same owner name**, according to DNS rules. Therefore, do not add both CNAME and TXT/MX/A on the same owner name.
2. The **zone apex** `example.com` requires mandatory records such as SOA/NS, so a standard CNAME cannot be used at the apex. Some DNS providers offer proprietary alias/flattening mechanisms; only use them if the current service/zone type officially supports them, and do not assume they exist on Alibaba Cloud DNS.

For web applications, an easy-to-manage approach is to point `www.example.com` or `api.example.com` via CNAME to the ALB; the apex domain can use web redirect configuration or an equivalent record mechanism if supported by the provider. HTTP redirects and DNS records are two different layers.

### 5.4. MX and TXT: Do Not Forget Email

If the domain also uses email, DNS changes must preserve these records:

- **MX:** mail exchanger hostname and priority number, not the server's direct IP as in an A record value.
- **SPF** in TXT: declares authorized mail senders per email specifications.
- **DKIM** in TXT: public key or signature verification information depending on the mail provider.
- **DMARC** in TXT at `_dmarc.example.com`: email authentication evaluation and reporting policy.
- **TXT verification:** records required by third-party services to prove domain ownership.

Example **only for a domain that does not send email**:

```text
Host: @
Type: TXT
Value: "v=spf1 -all"
```

Do not copy the example above for a domain actively sending legitimate email, because it expresses an SPF policy that rejects all sending sources. For a specific mail provider, obtain the MX/SPF/DKIM/DMARC values from that provider's guide.

### 5.5. CAA and Certificate Validation

CAA publishes which CAs are allowed to issue certificates for a domain, subject to certificate authority mechanisms and CAA inheritance rules. Mismanaging CAA can cause certificate issuance or renewal to fail. Domain validation TXT records (such as ACME DNS challenges) may also be required when issuing certificates for subdomains/wildcards.

Do not confuse two workflows:

- **DNS ownership validation:** providing TXT/CNAME records as requested by the validation system.
- **TLS certificate:** the certificate must cover the hostname and be properly configured on the ALB/HTTPS endpoint.

A hostname resolving properly does not prove the certificate is valid; verify SAN/CN, trust chain, validity period, and TLS listener as well.

### 5.6. NS and SOA: Handle with Care

NS at the parent identifies the authoritative nameservers for the zone. NS inside the zone can also be used for delegation to subzones, depending on system capabilities. SOA contains zone metadata and is typically created/managed by the DNS hosting system.

In routine record management labs, do not edit NS/SOA without clearly understanding the goal. In particular, changing NS at the registrar is not the same as adding an NS record inside the current zone.

## 6. TTL, Caching, and Latency When Changing DNS

**TTL (Time To Live)** is a time value, usually in seconds, indicating how long DNS data may be retained in cache under resolver mechanisms. For example, a record with `TTL = 300` generally means the answer can be cached for about **5 minutes** from the moment a resolver receives it. TTL is not a guarantee that every client will re-query exactly 300 seconds after the administrator clicks Save.

```mermaid
sequenceDiagram
    participant Admin as Administrator
    participant Auth as Authoritative DNS
    participant Resolver as Recursive resolver
    participant Client as Client
    Client->>Resolver: Query api.example.com
    Resolver->>Auth: Query on cache miss
    Auth-->>Resolver: Target A, TTL 3600
    Resolver-->>Client: Target A
    Admin->>Auth: Change target to B
    Client->>Resolver: Re-query before cache expires
    Resolver-->>Client: Cached Target A
    Note over Resolver: Once old TTL expires, re-query
    Resolver->>Auth: Query
    Auth-->>Resolver: Target B
    Resolver-->>Client: Target B
```

### 6.1. Why Is "DNS Propagation" Not a Global Simultaneous Sync?

Authoritative DNS may already return the new record, while recursive resolvers still hold the **old record** until their cache expires. In addition:

- Operating systems, browsers, proxies, and the **JVM** may cache DNS according to their own policies.
- An already-open TCP/HTTP keep-alive connection may continue using the old IP even after DNS changes.
- Some resolvers have varying refresh/stale-answer policies during error conditions.
- `NXDOMAIN` and nodata responses may also undergo **negative caching** per DNS parameters.

Therefore, do not describe records as "changing simultaneously worldwide" or treat TTL as an exact downtime/cutover window.

### 6.2. Choosing TTL by Goal

| Scenario | Suggested TTL to consider | Trade-off |
| --- | --- | --- |
| Stable record, rarely changed | Relatively long when allowed by service | Fewer queries, longer caching |
| Preparing for endpoint cutover | Lower TTL before change day, e.g. 300 seconds | Faster updates after old cache expires; increased queries |
| Continuously tested record | Short within service limits | Convenient for testing, though does not force all clients to update immediately |
| Cutover completed | Increase TTL again once stable | Reduces query count and volatility |

**Endpoint migration plan:** if the previous old TTL was 3600 seconds, lower the TTL early enough so resolvers holding old TTL answers have a chance to expire their cache. Lowering TTL at the exact moment of changing the target does not clear entries already cached with the old TTL.

## 7. Connecting a Spring Boot API Domain to Alibaba Cloud ALB

Assume there are three components:

- `api.example.com` is the public name of the REST API.
- **ALB** has a DNS name provided after creating and configuring the load balancer.
- Two Spring Boot instances run on ECS or ALB-supported workloads, backend port `8080`, with endpoint `/api/ping`.

Architecture:

```mermaid
flowchart TB
    Browser["HTTPS Client\napi.example.com"] --> DNS["Alibaba Cloud DNS\napi CNAME → ALB hostname"]
    DNS -. "DNS result" .-> Browser
    Browser -->|HTTPS 443| ALB["ALB listener + TLS certificate"]
    subgraph VPC["VPC / application execution zone"]
      ALB -->|"Forward /api/*"| AppA["Spring Boot A:8080"]
      ALB -->|"Forward /api/*"| AppB["Spring Boot B:8080"]
      AppA --> RDS[("RDS private")]
      AppB --> RDS
    end
```

The dashed line indicates that DNS provides name resolution info; the HTTPS flow from the client goes **directly to the resolved ALB endpoint**, not forwarding HTTP requests through DNS servers.

### 7.1. Core Configuration Steps

1. Create the Java backend and configure a safe health endpoint for ALB checks. Confirm the application listens on the right port.
2. Create an ALB matching public/private requirements, Region, vSwitches, and zones; configure server group/backend targets and health checks.
3. Configure an HTTPS listener for hostname `api.example.com`, a valid certificate, and a forwarding rule to the server group.
4. Obtain the **exact DNS name of the ALB** in the Console.
5. In the `example.com` zone in Alibaba Cloud DNS, create a **CNAME record** with host `api` and target set to the ALB's DNS name if this mapping is supported by the ALB product.
6. Set an appropriate TTL and save the record; verify the **authoritative response** and queries from recursive resolvers.
7. Access `https://api.example.com/api/ping`, verify TLS, HTTP status, backend logs, and ALB health.
8. Integrate metrics, logs, and alerts for ALB and the application; document the domain owner and certificate renewal schedule.

**Do not point a CNAME to an IP address:** a CNAME target is a hostname. Do not try to copy the current IP returned when resolving the ALB into an A record if Alibaba Cloud manages the ALB's IPs and can change them.

### 7.2. Public and Private Addresses Are Different

A Public ALB serves Internet clients when fully configured. An Internal ALB or internal endpoint cannot be reached by Internet clients merely by creating a public A/CNAME record. There must be a valid network path, IP/endpoint, and appropriate access policies.

Conversely, if the API only serves a corporate internal network, consider **Private DNS** or internal zones/records associated with VPCs and the corresponding VPN/CEN design, avoiding publishing private addresses in public DNS without understanding the scope of use.

### 7.3. What Needs to Be Verified for HTTPS Configuration?

| Item | Check |
| --- | --- |
| Domain | Client calls the exact `api.example.com` |
| DNS | CNAME returns the correct ALB hostname; no CNAME loop |
| Listener | ALB listens on HTTPS 443 and forwards per rules |
| TLS | Certificate valid for `api.example.com`, renewed on time |
| Backend | ALB health checks pass, Security Group/NACL and port are correct |
| Application | Spring Boot returns proper HTTP responses, understands `Host` and forwarded headers when needed |
| Security | Backend port is not exposed directly to the Internet if architecture requires entry only through ALB |

**TLS has two segments that may differ:** client ↔ ALB uses HTTPS, while ALB ↔ backend may use HTTP or HTTPS depending on the listener/server group, internal encryption requirements, and product features. Terminating TLS at ALB does not replace authorization checks in Spring Boot.

## 8. Controlled Record Management on Alibaba Cloud DNS

Console menu names may change, but operational workflows typically follow: select domain/zone → inspect existing records → add/edit/delete record → save → verify authoritative DNS → verify application.

Before creating a record, record:

- **Zone**: e.g., `example.com`.
- **Record name**: `api` or `www`; understand `@` notation for the apex.
- **Type**: A/AAAA/CNAME/TXT/MX... according to function.
- **Value/target**: properly formatted IP, FQDN, TXT token, or mail exchanger.
- **TTL** and routing line/weight options if offered by the service.
- **Environment**, owner, reason, expiration, and rollback plan.

### 8.1. Sample Record Layout of a Product

| Host in zone `example.com` | Type | Illustrative target | Function |
| --- | --- | --- | --- |
| `www` | CNAME | Provider-supplied frontend DNS hostname | Web frontend |
| `api` | CNAME | ALB DNS hostname | Spring Boot API |
| `docs` | CNAME | Documentation system DNS hostname | Documentation |
| `verify` | TXT | Verification token from service | Domain verification |
| `@` | MX | Mail exchanger per mail provider | Email |
| `_dmarc` | TXT | Approved DMARC policy | Email security |

You cannot copy this table verbatim because `target` must be obtained from real products. `MX` records require a priority following UI syntax. The `@` entries here sharing the same owner name can hold multiple valid types like MX/TXT, but **do not place a standard CNAME at the apex**.

### 8.2. Separating Staging and Production

Example:

```text
api.example.com              -> Production ALB DNS name
api.staging.example.com      -> Staging ALB DNS name
admin.staging.example.com    -> Admin staging endpoint
www.example.com              -> Production frontend
```

This is a hostname organization convention, not a mandatory rule. Staging may reside in a separate VPC, account, or Region; DNS records are merely naming points. Staging access must be controlled with appropriate authentication/VPN/IP restrictions instead of assuming a subdomain containing `staging` is private.

For each production record, metadata can be stored in the infrastructure management system including purpose, responsible owner, target service, certificate type, and rollback plan. Infrastructure as Code can be used when DNS resources are supported by the provider to reduce manual edits.

### 8.3. Safe Operation Rules

1. **Read current records** and save configuration snapshots before editing.
2. Confirm the exact **Alibaba Cloud account**, domain/zone, and environment.
3. Check record conflicts, especially A vs. CNAME on the same hostname.
4. Make minimal changes; do not delete email/verification records outside scope.
5. Verify authoritative answers and queries via recursive resolvers.
6. Test actual functionality at the application layer over HTTPS; check logs/metrics.
7. Monitor old TTLs and keep old endpoints running long enough to serve clients with cached entries.
8. Log the change and respond if incidents occur.

**Access control:** DNS operator accounts should use RAM users/roles and appropriate policies instead of sharing privileged credentials. Automated pipelines managing DNS also need least-privilege scope over resources/actions supported by RAM. Operations like deleting zones, changing NS, changing MX, or lowering TTL broadly require review commensurate with impact.

## 9. Resolution-Path Routing vs. Actual Load Balancing

Some DNS hosting services offer resolution policies by ISP/region, weights, or health monitoring depending on plan and record type. These features can assist traffic steering at the **DNS answer** level, but operate differently from a load balancer processing each HTTP request.

| Mechanism | When is the decision made? | Checks backend per request? | Key considerations |
| --- | --- | --- | --- |
| **Standard A/CNAME DNS record** | When resolver queries | No | Cache and TTL |
| **DNS weighted/line-based routing** (if supported) | When authoritative DNS answers per policy | Usually no | Answer-level weights, caching, and resolver distribution |
| **DNS health-based failover** (if enabled/supported) | When DNS monitoring adjusts answers | Not guaranteed per request | Detection time + TTL + cache |
| **ALB** | When connection/request enters ALB | Target health checks per config, routing per features | Backend readiness, listener, network, session |
| **Global Accelerator or global distribution** | Per edge/traffic routing service | Feature-dependent | Must inspect routing model and cost separately |

If two ALBs both appear in DNS round robin or weighted records, actual request counts **will not necessarily match weight ratios** because recursive resolvers cache, many clients share a single resolver, and clients hold connections or receive different IP lists.

### 9.1. When to Use DNS Routing?

DNS routing is suitable for resolving to different endpoint groups per service-supported policy or as part of a region switchover plan, provided:

- Target endpoints are running and independently monitored by health checks.
- TTL and caching behavior align with expected switchover times.
- HTTPS/certificate flows work with the **same hostname** across endpoints.
- Sessions, RDS data, OSS objects, queues, and caches have a consistent cross-region strategy.
- A rollback plan and measurements from multiple networks/recursive resolvers are in place.

Do not design "multi-Region HA" merely by adding two A records. If RDS and OSS lack a cross-region data plan, clients routed to another region may still encounter errors or out-of-sync data.

### 9.2. When Is ALB Better Suited?

For multiple Spring Boot replicas within the same backend architecture, ALB is usually where server groups, health checks, and HTTP(S) forwarding are managed. DNS only needs to point the hostname to ALB. When adding/removing instances, rolling out, or auto scaling, you generally do not need to edit DNS records for individual backends.

## 10. Public DNS and Private DNS in VPC

Java applications have multiple types of names to resolve:

1. **Public hostnames** like `api.example.com` for Internet clients.
2. **Private endpoints of RDS/managed services**, used within the appropriate network environment and Region.
3. **Internal organization-managed names** like `payment.internal.example.com`, requiring private resolution inside a VPC or hybrid network.
4. **Container/Kubernetes names** such as cluster service discovery, using the platform's own DNS mechanism.

**Private DNS** or private zone/resolution services are suitable for internal names when supported by Alibaba Cloud and associated with the right VPCs. It does not automatically open TCP paths between VPCs: if a service is in another network, routing via VPC peering, CEN, VPN, or appropriate connectivity is still required; Security Groups and service permissions must allow it.

### 10.1. Split-Horizon DNS and Name Collisions

An organization can return different answers for the same hostname depending on whether the client is on the internal network or the Internet. This is the *split-horizon DNS* model. For instance, `api.example.com` can resolve to a public endpoint via public resolvers, while a private resolver in the VPC returns a private endpoint by design.

The benefit is keeping hostnames consistent at the application layer. The risks are:

- Clients on different networks see different addresses and are hard to debug if you do not know which resolver is used.
- A private zone sharing the same name as a public zone may cause other subdomains not to resolve as expected if records or forwarding mechanisms are missing.
- If a JVM/container uses the wrong resolver, the API may mistakenly call the public endpoint or receive no answer.

When investigating, always record **where the client is, which resolver it queried, and which answer it received**. Correlate private domain names with routing flows, not just DNS records.

### 10.2. DNS Is Not an Access Control Mechanism

Even if `db.internal.example.com` only resolves inside the VPC, you still need to protect the database with private connectivity, allowlists/Security Groups, TLS, and database accounts. Likewise, never put secrets into TXT records; public DNS data can be queried by any Internet user.

## 11. DNS and Java/Spring Boot Applications

In Java, DNS is typically invoked indirectly when an HTTP client, JDBC driver, SDK, or gRPC client needs to connect to a hostname. The runtime may use JVM/OS/library resolvers and caches, so changing DNS does not necessarily shift all new requests to the new IP immediately.

### 11.1. Observing Resolution Results

```java
import java.net.InetAddress;
import java.net.UnknownHostException;
import java.util.Arrays;

public class DnsLookupDemo {
    public static void main(String[] args) throws UnknownHostException {
        String host = args.length > 0 ? args[0] : "api.example.com";
        InetAddress[] addresses = InetAddress.getAllByName(host);

        System.out.println("Host: " + host);
        Arrays.stream(addresses)
                .map(InetAddress::getHostAddress)
                .forEach(System.out::println);
    }
}
```

The program above shows **the result received by the current Java environment**. It does not directly query authoritative nameservers, does not return CNAME/MX/TXT records, and does not prove the HTTP endpoint works. If the hostname `api.example.com` is not actually configured, the example throws `UnknownHostException`.

### 11.2. HTTP Client, DNS, and Connection Pooling

Example calling an API by **hostname**, with explicit connection/request timeouts:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class ApiCaller {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/api/ping"))
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        System.out.println(response.statusCode());
        System.out.println(response.body());
    }
}
```

The snippet assumes the hostname and HTTPS endpoint already exist. **When DNS changes targets**, an HTTP client may continue using already-open connections. Caching/connection pooling policies differ across `java.net.http.HttpClient`, Apache HttpClient, Reactor Netty, OkHttp, gRPC, and JDBC drivers.

Do not arbitrarily add a JVM DNS TTL flag based on an old blog post recipe: name caching is governed by security properties/JDK/runtime and libraries, and must be verified for the exact version in use. For critical applications, test real endpoint changes in staging and observe when clients open new connections.

### 11.3. Spring Boot Behind ALB

Spring Boot needs to know the client-facing URL and scheme when requests pass through a reverse proxy. For example, a client uses `https://api.example.com` while ALB forwards internal HTTP; if the application generates redirect URLs or absolute links from the request, forwarded headers must be properly configured and only trusted from the right proxy.

Consider configurations supported by Spring Boot, for example:

```properties
server.forward-headers-strategy=framework
management.endpoints.web.exposure.include=health,info
```

This is a **configuration suggestion** for an architecture using a trusted proxy, not a mandatory requirement in all environments. Verify that ALB sends the appropriate headers, and do not trust client-spoofed headers if the network path allows direct access to backends. Do not expose sensitive actuator details just to test DNS.

## 12. Hands-on DNS Querying and Verification

### 12.1. Linux/macOS with dig

The following commands are illustrative; replace `example.com` with a real lab domain:

```bash
# Zone NS according to the resolver in use
dig NS example.com +short

# Hostname A/AAAA
dig A api.example.com +noall +answer
dig AAAA api.example.com +noall +answer

# Follow CNAME and related answers
dig CNAME api.example.com +noall +answer

# Remaining TTL per resolver
dig A api.example.com +noall +answer

# Query a specific resolver to compare cache
dig @1.1.1.1 api.example.com A +noall +answer

# View delegation chain (when network allows)
dig +trace api.example.com
```

Note that `dig CNAME` returns the CNAME if one exists, whereas `dig A` can display the CNAME chain along with the final addresses from the resolver. If the name belongs to an unconfigured domain, receiving NXDOMAIN/NODATA is normal.

To check the authoritative nameserver directly, obtain the **actual NS** from delegation and query it:

```bash
dig @ns-from-zone-delegation.example.net api.example.com A +noall +answer
```

The name `ns-from-zone-delegation.example.net` is a placeholder; replace it with the real server. Comparing the authoritative answer against a public resolver helps detect when DNS is updated at the source while caches remain elsewhere.

### 12.2. Windows with nslookup

```powershell
nslookup -type=NS example.com
nslookup -type=A api.example.com
nslookup -type=CNAME api.example.com
nslookup -type=TXT example.com
```

`nslookup` is convenient, though its output and ability to inspect TTL/delegation differ from `dig`. For deep investigation, use tools that can specify resolver/record type and save outputs from multiple networks.

### 12.3. Verifying HTTPS After Resolution

```bash
# Check DNS then HTTP/TLS
curl -v --connect-timeout 5 --max-time 15 \
  https://api.example.com/api/ping

# View headers/redirects only when the endpoint supports HEAD
curl -I https://api.example.com/
```

If DNS is right but HTTPS fails, read the exact error: connection timeout, TLS certificate mismatch, HTTP 502/503, HTTP 404, or HTTP 403. Do not lump everything into "DNS hasn't propagated."

To test a new ALB **before DNS cutover**, you can use `curl`'s resolve-override mode with a valid test IP while keeping the hostname intact for TLS/SNI. However, since managed ALBs may have multiple dynamic IPs/network paths, prefer service-supported staging/preview mechanisms and do not put temporary IPs into production DNS.

## 13. Common Troubleshooting Table

| Symptom | What to check | How to verify |
| --- | --- | --- |
| `NXDOMAIN` for `api.example.com` | Record does not exist in authoritative zone; wrong host/name | `dig +trace`, inspect zone and NS |
| `SERVFAIL` | Resolver could not complete query, possibly due to DNSSEC/delegation/authoritative outage | Compare resolvers, check DS/DNSSEC, query NS directly |
| Authoritative returns new target but client still sees old | Old TTL cache or another cache layer | `dig @authoritative` and `dig @recursive` |
| Record exists in Console but Internet does not see it | Registrar still delegates old NS or editing wrong zone/account | Check NS at parent and actual authoritative |
| CNAME points to wrong hostname/loop | Incorrect target or circular alias | Query CNAME, trace resolution chain |
| DNS returns IP but `curl` times out | Route, SG/NACL, ALB listener, endpoint, server | Check TCP/HTTPS, ALB health, and logs |
| HTTPS reports certificate mismatch | Certificate lacks hostname or wrong listener | Check SNI, certificate SAN, HTTPS listener |
| ALB returns 502/503 | Backend target unhealthy or routing/backend error | ALB target health, SG, Spring Boot logs |
| Email broken after changing NS | Missing MX/TXT, wrong priority, missing DKIM/SPF/DMARC | `dig MX/TXT` and mail provider dashboard |
| Internal DNS resolves differently from Internet | Private zone/split-horizon/different resolvers | Record client location and resolver, check private zone |
| Record updated but Java still calls old IP | JVM/HTTP client DNS cache, connection pooling | Log target IP, test new connection, inspect client config |
| Validation record not recognized | Wrong TXT/CNAME host, whitespace in token, or cache | Query record type from authoritative NS |
| Domain works intermittently | Different NS returning inconsistent data, partial backend/ALB failure | Query each authoritative NS, check health |
| DNS returns multiple IPs but only one works | Target services inconsistent; missing health failover | Check each endpoint safely |

**Sequential investigation workflow:**

1. Record the FQDN, record type, timestamp, client network, and resolver.
2. Check registrar delegation/parent NS, then query authoritative nameservers.
3. Compare the current resolver's output against authoritative, checking TTL.
4. If the target IP/hostname is correct, move on to checking VPC routes, ALB listener, TLS, Security Groups, and backends.
5. Inspect Java application logs, ALB metrics, and request IDs to pinpoint the failing layer.
6. Fix the actual root cause; re-run both DNS **and** HTTP/application checks, and record post-change results.

## 14. DNS Security, Governance, and Operations

DNS is sensitive infrastructure: changing a single CNAME can send users to a different endpoint; changing an NS can affect the entire domain; wrong MX/TXT can break email.

**Minimum controls to have:**

- **Registrar protection:** MFA, separate account for domain administration, restricting who can change nameservers/transfer domains, tracking renewal dates, and enabling domain lock if supported by the registrar.
- **Alibaba Cloud DNS protection:** RAM least privilege, avoiding unnecessary long-lived API AccessKeys, monitoring record/zone changes, reviewing change history or audit logs per service capabilities.
- **Change management:** store previous record, owner, reason, rollout, TTL, and rollback plan; review changes to production NS/MX/TXT/CNAME records.
- **DNSSEC:** evaluate zone signing, parent DS records, and rollover procedures when supported by the service/registrar; misconfigured DNSSEC can cause widespread `SERVFAIL`.
- **CAA/TLS:** manage CAs allowed to issue certificates, monitor certificate expiry, and set up appropriate auto-renewal.
- **Do not publish secrets:** TXT is for required verification tokens, not storing passwords/API keys. Public DNS data can be queried widely.
- **Operational monitoring:** protected health endpoints, ALB/CloudMonitor metrics, SLS application logs, domain/certificate alerts, and resolution errors.
- **Cost evaluation:** registrar renewals, DNS plans, query volume or advanced features, ALB, EIP, traffic, logging, and related services may incur separate fees.

**Owners and scope:** every important domain and subdomain should have an assigned owner, purpose, consuming service, and review schedule. Deleting a record because "nobody knows who uses it" can break a webhook, callback path, certificate validation, or email delivery pipeline.

## 15. Scenario: Migrating an API to a New ALB with Minimal Disruption

**Context:** `api.example.com` currently points to an old ALB, and the team needs to switch to a new ALB to upgrade Java infrastructure. The goal is to swap the endpoint with rollback capability and data integrity.

### 15.1. Pre-Cutover Preparation

1. Verify the new ALB runs the right listener, HTTPS certificate, health checks, and rules.
2. Run Spring Boot smoke tests through staging/preview endpoints, including creating/reading orders and accessing RDS/OSS.
3. Check data compatibility: can both application versions coexist if rollout overlaps?
4. Record the current CNAME/A, old TTL, DNS edit permissions, responsible owner, and rollback steps.
5. Lower TTL **early enough** before cutover if supported by the service, giving most old caches time to expire.
6. Set up monitoring for HTTP errors, latency, ALB target status, JVM, and business metrics before changing DNS.

### 15.2. Execution and Monitoring

```mermaid
flowchart LR
  Prep["New ALB tested"] --> TTL["Lower TTL beforehand"]
  TTL --> Update["Update api CNAME"]
  Update --> Auth["Query authoritative NS"]
  Auth --> Resolver["Query representative resolvers"]
  Resolver --> HTTPS["Verify HTTPS + business flow"]
  HTTPS --> Decision{"Errors exceed threshold?"}
  Decision -->|Yes| Rollback["Restore old CNAME and handle cache"]
  Decision -->|No| Stable["Monitor until traffic stabilizes"]
```

A DNS cutover **does not switch all connections immediately**. Existing TCP connections may continue hitting the old ALB, resolvers still cache old answers, and clients may retry according to their own logic. Therefore, keep the old ALB running long enough per analyzed risk; only decommission resources when metrics show old traffic has dropped and the remainder is acceptable.

If an incident occurs, reverting the CNAME back to the old ALB is the configuration rollback step, but **caches that already received the new target are not cleared instantly**. Plan for both endpoints to serve concurrently during the transition period, especially for webhooks, mobile clients holding connections, and systems requiring data consistency.

### 15.3. DNS Does Not Replace Data Architecture

Even if two ALBs share the same hostname and valid certificates, switching between two Regions still requires a strategy for DB replication/restore, object storage, message queues, and session state. Do not conclude you have achieved disaster recovery merely because a CNAME can be pointed to another IP.

## 16. Comprehensive Lab: Publishing a Java API with a Custom Domain

**Lab requirements:** An authorized test Alibaba Cloud account, a lab domain you manage or are authorized to use, a working VPC and Spring Boot backend, and an appropriate budget. You can perform the DNS verification part independently without creating an ALB if you want to avoid unnecessary costs.

### 16.1. Sample Blueprint

```text
Domain / zone:       example.com (replace with real lab domain)
API hostname:        api.example.com
Frontend hostname:   www.example.com
Backend:             order-service Spring Boot
Entry point:         ALB HTTPS listener 443
Target:              Real DNS hostname provided by ALB
Record:              api  CNAME  <real-alb-dns-name>
TTL:                 e.g. 300 seconds, if supported by plan
Backend service:     ECS/SAE/ACK per chosen model
Database:            RDS private endpoint
Object storage:      OSS, RAM permissions as needed
```

### 16.2. Verification Steps

1. Verify valid domain ownership and which authoritative NS the zone uses.
2. Create/inspect the zone in Alibaba Cloud DNS; do not change production NS without preparing all existing records.
3. Create `api` CNAME pointing to the **real ALB hostname**, choosing an appropriate TTL.
4. Check `dig CNAME api.DOMAIN` against authoritative DNS.
5. Check `dig A api.DOMAIN` through one or more recursive resolvers.
6. Use `curl` to hit the HTTPS endpoint and verify certificate/HTTP status.
7. In Spring Boot, write request logs with correlation IDs without logging credentials.
8. Create a separate test record for a staging environment, change the target in the lab, and compare answers from authoritative and resolvers while TTL is valid/expired.
9. Perform a controlled failure test, such as pointing a record to a wrong hostname in the **lab**, record `NXDOMAIN`/HTTP failure, and restore it.
10. Save a report with diagrams, record tables, TTLs, query outputs, rollback plan, cost alerts, and clean up unused test resources.

**Do not use a production domain to intentionally break nameservers or create CNAME loops**. If the account is not permitted to manage a public domain, practice DNS analysis using a separate lab zone or design-based sample answers, clearly noting parts not executed live.

### 16.3. Acceptance Matrix

| Test | Evidence | Expected result |
| --- | --- | --- |
| Proper delegation | NS at parent and authoritative match | Resolvers locate the zone managed by DNS hosting |
| Proper CNAME | `dig CNAME` to authoritative NS | Target is the configured ALB hostname |
| Usable resolution | `dig A/AAAA` or query via resolver | Returns results matching the actual endpoint |
| HTTPS works | `curl -v` + API response | Valid certificate, correct HTTP response |
| Backend healthy | ALB health and Spring Boot logs | Requests are forwarded to the app |
| Record change | Before/after snapshots and DNS answers | Cache behavior observed according to TTL |
| Diagnosable errors | `dig`/`curl` output, related configs | Identifies whether fault is DNS, TLS, ALB, or app |
| Rollback | Restoring old target in lab | Evidence old target is restored after cache expires |
| Permissions & cost | List of RAM roles, budget, and resources | Least privilege; no leftover unused resources |

### 16.4. Check Questions

1. Why is creating a record in Alibaba Cloud DNS not enough if the registrar has not delegated NS there?
2. What is the difference between authoritative DNS, a recursive resolver, and a Private DNS zone inside a VPC?
3. Why should you use a CNAME for `api.example.com` when ALB provides a DNS name?
4. Why can't a standard CNAME be placed at the zone apex `example.com`?
5. Does a 300-second TTL guarantee every client switches targets in exactly 5 minutes after clicking Save?
6. Why might a Java HTTP client keep sending requests to an old IP after DNS has changed?
7. Which records must be checked before changing DNS hosting for a domain using email?
8. Which commands can distinguish `NXDOMAIN`, `SERVFAIL`, and an HTTPS certificate mismatch?
9. When can DNS routing assist traffic steering, and when is ALB health checking required?
10. If an ALB must move to another Region, how will you handle RDS, OSS, session state, and rollback?

**Completion criteria:** learners can explain delegation; design records for applications; verify authoritative and recursive answers; deploy an HTTPS hostname to ALB/Spring Boot; recognize TTL/cache effects; diagnose errors by layer; and build a secure DNS change plan with rollback, monitoring, and cost estimation.

## 17. Reference Sources for Real Deployments

Prioritize official documentation per product and Region:

- **Alibaba Cloud DNS — Domain/zone management:** adding domains, managing zones, authoritative nameservers, and delegation.
- **Alibaba Cloud DNS — DNS record types and record management:** A, AAAA, CNAME, MX, TXT, CAA, NS types, record name support, TTL, and routing policies.
- **Alibaba Cloud DNS — DNS resolution policies and troubleshooting:** line/weight/health-based resolution when available, authoritative and cache behavior.
- **Alibaba Cloud DNS Private DNS/PrivateZone:** VPC scope, private records, resolver rules, and split-horizon if applicable.
- **Alibaba Cloud ALB / SLB — Domain mapping, server groups, listeners, certificates:** load balancer DNS name, health checks, and HTTPS.
- **Alibaba Cloud RAM and audit:** zone/record administration permissions, account protection, and change history.
- **Alibaba Cloud Certificate Management / DNSSEC (if supported):** domain validation, CAA, TLS issuance/renewal, and trust chains.
- **Java/Spring Boot networking:** JDK/client DNS caching, HTTP connection pooling, TLS, and proxy forwarded headers.

**Rule of thumb:** whenever a domain fails to serve an application properly, ask in order: **which nameservers does the registrar delegate to → what record does authoritative NS return → what does the recursive resolver still cache → which IP/hostname does the client connect to → what do TLS/ALB/backend return?** This inspection sequence cleanly separates DNS issues from load balancing, networking, and application code issues.
