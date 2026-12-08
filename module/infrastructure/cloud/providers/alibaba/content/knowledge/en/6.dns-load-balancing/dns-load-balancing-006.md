# ALB for HTTP, HTTPS, and Host- or Path-Based Routing

## 1. Problem Statement: One Entry Point for Multiple Web Services

An e-commerce application on **Alibaba Cloud** includes a web frontend, an order API, an admin portal, and a static content service. If every service needed its own public IP, HTTPS certificate, health check suite, and deployment pipeline, operational overhead would grow rapidly. **Application Load Balancer (ALB)** provides an application-layer (Layer 7) entry point that receives HTTP/HTTPS requests, inspects conditions such as hostname (**Host**) or URL path (**Path**), and routes requests to the corresponding backend group.

In the **DNS and Load Balancing** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, learners build infrastructure from accounts/RAM, VPC, ECS, OSS, and databases to containers, serverless, events, monitoring, and cost. ALB typically sits in front of ECS, ACK applications, or other supported backends; it enables sharing a domain and certificates across workloads while keeping deployments and scaling decoupled.

After this lesson, you can:

- Distinguish ALB (Layer 7) from DNS, other load balancer types, and application web servers.
- Create ALBs, HTTP/HTTPS listeners, server groups, and health checks; distinguish **internet-facing** from **internal**.
- Understand TLS termination, multi-host certificates, and HTTP-to-HTTPS redirection.
- Design routing rules by **Host**, **Path**, combined Host + Path, and **priority**.
- Distinguish **forward**, **redirect**, **rewrite**, and **fixed response**, including ALB edition limits.
- Test positive and negative cases: `/api` vs. `/api/*`, host mismatches, unhealthy backends, DNS/CNAME, TLS, and 502/503/504 errors.
- Monitor QPS, latency, errors, access logs, and build an ALB cost estimate.

**Scope:** this lesson focuses on HTTP/HTTPS listeners and Host/Path routing. QUIC, ALB Ingress for ACK, WAF, and API Gateway are noted where relevant, without replacing core rule design.

## 2. Components of ALB

~~~mermaid
flowchart TB
    U["User / browser"] --> DNS["DNS: www.example.com / api.example.com"]
    DNS --> ALB["ALB: Internet-facing or Internal"]
    ALB --> L80["HTTP listener :80"]
    ALB --> L443["HTTPS listener :443 + TLS certificate"]
    L80 -. "Redirect 301 / 302" .-> L443
    L443 --> R["Forwarding rules: priority, Host, Path"]
    R --> W["sg-web: ECS Web"]
    R --> API["sg-api: ECS / ACK API"]
    R --> ADMIN["sg-admin: admin service"]
    R --> FALLBACK["Default server group / catch-all"]
~~~

| Component | Role | Verification question |
| --- | --- | --- |
| **ALB instance** | Traffic entry point tied to VPC, vSwitches/AZs, and network type | Public Internet or internal only? Enough AZs and free IPs? |
| **DNS CNAME** | Links organization domain to ALB-provided DNS name | Domain owned and resolving properly? |
| **Listener** | Accepts protocol + port, e.g., HTTP:80 or HTTPS:443 | Listener on right port, with certificate and TLS policy? |
| **Forwarding rule** | Matches requests/responses against conditions and executes actions | Do Host/Path/priority match design? |
| **Default rule** | Handles requests matching no custom inbound rule | What does the default server group return for unknown host/path? |
| **Server group** | Pool of backends ALB forwards requests to | Are backend type, protocol, port, and weight correct? |
| **Health check** | Determines whether servers are eligible for new requests | Are Path, Host, method, port, status code, and SG right? |
| **Certificate / TLS security policy** | Authenticates domain and encrypts client traffic | Is certificate valid, matching SNI/host and TLS policy? |
| **Logs / metrics** | Observes requests, backend latency, status | Are SLS and CloudMonitor enabled with alerts? |

**ALB does not create web backends automatically.** Server groups need ECS/ENI/ECI, IP addresses, Function Compute, or other edition-supported backend types; backends must run the app and listen on the configured port.

## 3. Distinguishing ALB, DNS, CLB, and NLB

**DNS** translates a domain name into a connection target (here, the ALB DNS name). DNS does not inspect HTTP Host/Path and cannot replace ALB to route `/api/orders` to the API group.

**ALB** operates at Layer 7, understanding HTTP/HTTPS, headers, paths, and query strings per edition. **Network Load Balancer (NLB)** fits Layer 4 load balancing and high-throughput TCP/UDP workloads; **Classic Load Balancer (CLB)** offers legacy Layer 4/7 capabilities with a different listener/rule model from ALB.

| Requirement | Component to evaluate | Reason |
| --- | --- | --- |
| Same hostname, `/api/*` and `/static/*` to two backends | **ALB** | Supports path-based routing |
| `api.example.com` and `admin.example.com` sharing an HTTPS entry point | **ALB** | Host matching and multiple certificates |
| Pure TCP load balancing independent of URLs | **NLB** (or suitable type) | Layer 4 routing |
| Resolving domain names to app entry points | **DNS** | Domains and records are required |
| Managing Kubernetes Ingress requests on ACK | **ALB Ingress Controller** | Syncs ingress rules into ALB config where supported |
| APIs needing auth, quotas, and high-level API governance | Also check **API Gateway** | API management differs from pure load balancing |

Never treat one service as the universal choice before clarifying protocols, VPC topology, security requirements, and backend types.

## 4. Choosing Network Type, Region, and Availability Zones

When creating an instance, pick a Region close to workloads and compliant with data rules. ALB connects to backends based on server group and Region capabilities. An **Internet-facing ALB** exposes a public entry point via EIP; an **internal ALB** serves private traffic from validly connected networks.

### 4.1. Internet-Facing or Internal?

- **Internet-facing:** e.g., customer-facing e-commerce site; requires public DNS, HTTPS, appropriate WAF/anti-abuse, EIP, and egress control.
- **Internal:** e.g., private API gateway between services or corporate networks connected via VPN/Express Connect/CEN; still needs certificates if using HTTPS.
- Do not enable internet-facing just to test from a personal laptop; use VPN/networks and private lab resources where appropriate.

### 4.2. Multi-AZ

Alibaba Cloud recommends running ALB across **at least two AZs when the Region has enough AZs**, selecting separate vSwitches in each AZ to reduce single-AZ failure risk. For upgraded ALB instances, the product consumes IPs in each vSwitch for VIPs and local IPs, so reserve enough free IPs; documentation recommends at least eight IPs per vSwitch. Backends must also span AZs; a multi-AZ ALB cannot protect the app if all servers sit in one AZ.

Lab examples in Singapore (`ap-southeast-1`) use VPC `vpc-shop`, two vSwitches in different AZs, two web ECS instances, and two API ECS instances. Names in this lesson are **illustrative only**, not real instance IDs or AZs.

## 5. Listeners: How Do HTTP and HTTPS Differ?

A **listener** defines the protocol and port accepting requests. Typical setups:

| Listener | Common port | Typical function |
| --- | ---: | --- |
| **HTTP** | 80 | Redirect to HTTPS, or accept internal traffic when clearly justified |
| **HTTPS** | 443 | TLS handshake, certificate verification, HTTP decryption, and forwarding rule evaluation |
| **QUIC** | Configured | QUIC-enabled workloads; outside this lesson's scope |

An HTTPS listener must attach a **server certificate** and select a **TLS security policy**. ALB can accept HTTPS from clients and forward HTTP to backends, or use HTTPS to backends if supported by the server group/config. These are two **separate connection segments**:

~~~mermaid
sequenceDiagram
    participant C as Browser
    participant A as ALB HTTPS :443
    participant B as Backend :8080
    C->>A: TLS handshake + SNI
    A-->>C: Valid server certificate
    C->>A: GET /api/orders, Host: api.example.com
    A->>A: Match rule and select server group
    A->>B: HTTP or HTTPS per backend config
    B-->>A: HTTP 200 / JSON
    A-->>C: HTTPS 200 / JSON
~~~

Client-side TLS **does not guarantee** the ALB → backend hop is encrypted. If end-to-end encryption is required, enable backend HTTPS, prepare backend certificates and verification, and check edition and service support.

### 5.1. Proxy Headers and Redirect Loops

Backends may receive plain HTTP requests from ALB even when users access ALB over HTTPS. If an app checks only the internal connection's scheme and forces HTTPS again, it can trigger a `301`/`302` loop. Enable and honor **X-Forwarded-Proto**, **X-Forwarded-For**, and **X-Forwarded-Port** where supported by the listener. Applications should trust proxy headers only from trusted ALB/proxies; never trust client-supplied values if backends remain directly reachable externally.

Example received by the app:

~~~http
GET /api/orders HTTP/1.1
Host: api.example.com
X-Forwarded-Proto: https
X-Forwarded-Port: 443
X-Forwarded-For: 203.0.113.20
~~~

IPs/hosts are simulated; actual headers depend on listener and configuration.

## 6. HTTPS for Multiple Hostnames: Certificates and SNI

An ALB HTTPS listener has a **default server certificate**; **additional certificates** can be attached to serve multiple hostnames on the same listener. ALB inspects TLS metadata, including **SNI (Server Name Indication)**, to pick the matching certificate. Once TLS completes, **HTTP Host** rules select the backend. These are two separate stages.

Example:

| Client request | Certificate must cover | HTTP Host rule | Server group |
| --- | --- | --- | --- |
| `https://www.example.com/` | `www.example.com` | `www.example.com` | `sg-web` |
| `https://api.example.com/v1/orders` | `api.example.com` | `api.example.com` | `sg-api` |
| `https://admin.example.com/` | `admin.example.com` | `admin.example.com` | `sg-admin` |

A **wildcard** certificate like `*.example.com` covers `www.example.com` and `api.example.com`, but does **not** automatically cover `example.com` (apex) or `sub.api.example.com`. Use SAN certificates or multiple certificates when hosting multiple domains. Track expiration, trust chains, and TLS policies.

**Common mistake:** adding a Host forwarding rule for `admin.example.com` while forgetting to cover that domain in a certificate. The HTTP rule might be right, yet the browser fails with a certificate error **before** ever sending the HTTP request.

**Editions:** Basic, Standard, WAF-enabled, and Extensible have distinct feature sets. Mutual TLS (mTLS), rule condition types, custom TLS security policies, fixed responses, and WAF have edition-specific constraints. Always verify your edition and official docs before moving to production.

## 7. Server Groups and Health Checks

A server group holds one or more backends; each backend has a **port** and **weight**. Create separate groups for different services and let forwarding rules route to the right group.

Learning environment example:

| Server group | Type | Hypothetical backends | Port | Health path |
| --- | --- | --- | ---: | --- |
| `sg-web` | Server/ECS | `web-a`, `web-b` | 8080 | `/health` |
| `sg-api` | Server/ECS | `api-a`, `api-b` | 9000 | `/healthz` |
| `sg-admin` | Server/ECS | `admin-a`, `admin-b` | 8081 | `/health` |
| `sg-fallback` | Server/ECS | Backend returning safe 404 | 8080 | `/health` |

In production, depending on **server group type** and edition, backends can include ECS/ENI/ECI (**Server**), IP addresses (**IP Address**, capable of reaching remote VPCs/on-prem when properly enabled), **Function Compute**, or FQDNs on supported editions. Never assume every backend type exists in every edition.

**Weight** adjusts distribution among healthy servers within the same group; for example weights 100 and 50 target roughly a 2:1 ratio, though actual request ratios also depend on connection reuse and session persistence. Weight 0 stops a server from receiving new requests. For stateful apps, prefer shared session stores; use sticky sessions only when required by business logic.

### 7.1. What Should Health Checks Verify?

ALB runs health checks per server group. Typically you configure:

- **Protocol:** HTTP, HTTPS, TCP, or gRPC per edition and backend group.
- **Path:** e.g., `/healthz` returning HTTP 200 without login.
- **Method:** HEAD or GET for HTTP/HTTPS; backends must support the method.
- **Host:** set a Host header if virtual-hosted backends require a specific hostname.
- **Port, interval, timeout, healthy/unhealthy thresholds**, and accepted status code range.

A good health endpoint returns 200 quickly when the instance is **ready to accept requests**, avoids calling unnecessary external services, and exposes no sensitive data. Distinguish **liveness** from **readiness**: a running process is not necessarily capable of processing orders.

ALB probes using **local IPs** from the upgraded instance's vSwitches; older versions may use `100.64.0.0/10`. Allow exact health-check sources in SG/NACL/host firewalls based on **instance details**. Never open `0.0.0.0/0` on backends just to make health checks pass.

**Important caveat:** if all backends in **one server group** turn unhealthy simultaneously, ALB exhibits **fail-open** behavior: it may continue distributing requests across those servers to minimize total disruption. Thus `Unhealthy` across a whole group **does not guarantee ALB blocks all traffic**. Implement circuit breakers, recovery plans, and dedicated alerts. If only some backends fail, ALB prioritizes routing new requests to healthy backends.

### 7.2. Common Health Check Errors

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| Health check HTTP 404 | Wrong path or endpoint missing | `curl` directly from an allowed network using exact Host/port/path |
| HTTP 405 | Health check sends HEAD while app only supports GET | Switch to matching method |
| Repeated HTTP 301/302 | Backend forces HTTPS or wrong path | Check `X-Forwarded-Proto`, scheme, redirects |
| HTTP 401/403 | Health path requires authentication | Expose a network-restricted readiness endpoint requiring no login |
| Timeout | SG/NACL/OS blocks ALB source or app is too slow | Check ALB local IPs/vSwitches and backend connectivity |
| Only one AZ unhealthy | Backend/vSwitch/SG or path in that AZ fails | Compare per-AZ, inspect free IPs and logs |

## 8. Forwarding Rule Mechanics: Conditions, Actions, and Priority

Every **forwarding rule** on a listener has:

1. **Conditions:** Host/domain, Path, HTTP headers, and other conditions per edition.
2. **Actions:** `Forward to`, `Redirect to`, `Return Fixed Response`, `Rewrite`, add/remove headers, etc., depending on edition.
3. **Priority:** **smaller numbers have higher priority**. ALB evaluates rules sequentially, executes the first matching rule's action, and stops evaluating later rules.

ALB **does not automatically sort by most specific path**. Putting `/*` at higher priority than `/api/v2/*` causes the broad rule to swallow `/api/v2/*` requests.

Within a single rule:

- **AND** across **different condition types**, e.g., `Host=api.example.com` **and** `Path=/v2/*`.
- **OR** across multiple values of the **same condition type**, e.g., Host is `www.example.com` **or** `shop.example.com`.
- When no custom rule matches, the listener's **default forwarding rule** handles the request, usually forwarding to a default server group. The default rule has lowest priority, cannot be deleted, but can have its target group changed.

~~~mermaid
flowchart TD
    R["HTTPS request to ALB listener :443"] --> A{"Does priority 1 rule match Host + Path?"}
    A -->|Yes| S1["Route to rule 1 target"]
    A -->|No| B{"Does priority 2 rule match?"}
    B -->|Yes| S2["Route to rule 2 target"]
    B -->|No| C{"Do subsequent rules match?"}
    C -->|Yes| SN["Apply first matching rule action"]
    C -->|No| DEF["Default server group"]
~~~

**Safety control:** the default group should return an intentional response for unknown hosts/paths instead of accidentally leaking unmatched traffic into an administrative backend.

## 9. Host-Based Routing: One ALB Serving Multiple Domains

**Host-based routing** uses the domain name in the HTTP request (e.g., `api.example.com`). Use one ALB to serve multiple applications, each backed by its own server group.

| Priority | Host condition | Path | Action |
| ---: | --- | --- | --- |
| 10 | `api.example.com` | Any | Forward → `sg-api` |
| 20 | `admin.example.com` | Any | Forward → `sg-admin` |
| 30 | `www.example.com` | Any | Forward → `sg-web` |
| Default | No rule matched | Any path | Forward → `sg-fallback` |

Priority numbers 10/20/30 are **illustrative**; they are not quotas or mandatory increments.

When configuring rules in the ALB console, pick **Domain Name** and enter the exact hostname. For HTTPS, certificates must cover all hosts. Each hostname needs a proper DNS record pointing to ALB.

### 9.1. Wildcard Hosts

For example, `*.example.com` can match multiple subdomains. To send `api.example.com` to `sg-api` and other subdomains to `sg-web`, configure:

1. Rule `Host=api.example.com` with **higher priority** (smaller number).
2. Rule `Host=*.example.com` with lower priority.
3. A safe default catch-all response.

A request to `www.example.com` cannot be properly routed solely via a wildcard certificate; **SNI/certificates** and **HTTP Host rules** are two distinct steps.

## 10. Path-Based Routing: One Hostname Serving Multiple Services

**Path-based routing** inspects the URL path to choose a backend; ideal when frontend and APIs share a domain.

| Priority | Host | Path | Action |
| ---: | --- | --- | --- |
| 10 | `www.example.com` | `/api/v2/*` | Forward → `sg-api-v2` |
| 20 | `www.example.com` | `/api/*` | Forward → `sg-api` |
| 30 | `www.example.com` | `/static/*` | Forward → `sg-static` |
| 40 | `www.example.com` | `/*` | Forward → `sg-web` |
| Default | Unmatched | Any | Forward → `sg-fallback` |

ALB matches **by priority**. Since `/api/v2/orders` also matches `/api/*`, `/api/v2/*` must have a lower priority number (10 before 20 here).

### 10.1. Critical Edge Case: `/api` Differs from `/api/*`

Per Alibaba Cloud routing troubleshooting docs, a path rule `/api/*` **does not match** a request to `/api` without a trailing `/`. Therefore you need:

- A rule for **Exact Path `/api`** and a rule for `/api/*`; or
- An explicit regex such as `^/api(/.*)?$` **if your edition supports regex matching**, tested not to match `/apix`.

Likewise, a `/shop/*` rule will not match `/shop`. When designing API URLs, test both with and without trailing slashes, query strings, casing, URL-encoded paths, and nonexistent routes.

### 10.2. Combined Host + Path

To allow API v2 only under `api.example.com`, create **one rule**:

~~~text
Condition 1: Domain Name = api.example.com
AND
Condition 2: Path = /v2/*
Action: Forward to sg-api-v2
~~~

`https://api.example.com/v2/orders` matches, whereas `https://www.example.com/v2/orders` does not match that rule. To send a Host to a different backend when path mismatches, add a subsequent rule or an intentional default group.

## 11. Distinguishing Forward, Redirect, Rewrite, and Fixed Response

| Action | Does browser receive a new URL? | Example |
| --- | --- | --- |
| **Forward to** | No | `/api/*` to `sg-api` |
| **Redirect to** | **Yes**, returns HTTP 301/302 or supported code | HTTP → HTTPS or apex → `www` |
| **Rewrite** | No; ALB modifies URI/headers before forwarding to backend | `/api/orders` rewritten to `/orders` for API |
| **Return Fixed Response** | Returns response directly at ALB | 404/403 for invalid path/host |

`Rewrite` and `Fixed Response` **depend on edition**; do not copy rules from Standard to Basic without checking feature support.

### 11.1. Stripping a Prefix with Rewrite

An API backend only exposes `/orders`, while users call `https://www.example.com/api/orders`.

~~~text
Condition:
  Host = www.example.com
  Path regex = ^/api/(.*)
Action:
  Rewrite Path = /${1}
  Forward to sg-api
~~~

The backend sees `/orders` while the browser's URL stays `/api/orders`. With Redirect, the browser receives a new `Location` and issues another call; they differ in UX, caching, HTTP methods, and SEO.

## 12. Redirecting HTTP to HTTPS Properly

A common architecture uses an **HTTPS :443 listener** to serve traffic and an **HTTP :80 listener** solely for redirects:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant H as ALB HTTP :80
    participant T as ALB HTTPS :443
    participant G as Backend server group
    B->>H: GET http://www.example.com/cart
    H-->>B: 301 Location: https://www.example.com/cart
    B->>T: GET https://www.example.com/cart
    T->>G: Forward per Host/Path
    G-->>B: 200 cart content
~~~

**Creation order:**

1. Create HTTPS listener :443 with working certificates and server groups.
2. Create HTTP listener :80.
3. On the HTTP listener, add a forwarding rule **Path `/*`** → **Redirect to**:
   - Protocol: `HTTPS`
   - Domain: `${host}`
   - Port: **fixed `443`**
   - Path: `${path}`
   - Query/Search: `${query}`
   - Status: **301** (permanent) or **302** while testing.
4. Confirm `Location` does not unexpectedly alter domain/path/query, and the HTTPS listener presents a valid certificate.

**Never use `${port}` as the redirect port** when requests arrive on :80. That variable can preserve `80`, sending browsers to `https://domain:80/` and causing TLS errors. In production, test with 302 before switching to 301 if changes might still occur, since browsers cache 301 responses.

Example verification commands once DNS and HTTPS are ready:

~~~bash
curl -sSI http://www.example.com/cart
# Expect HTTP 301/302 and Location: https://www.example.com/cart

curl -sSI https://www.example.com/cart
# Expect valid HTTPS, app HTTP status, no redirect loop.
~~~

Domains in commands are **placeholders**. Never use `curl -k` to validate production TLS because it skips certificate verification.

## 13. DNS: Pointing Hostnames to ALB

An ALB instance has an Alibaba Cloud-provided **DNS name**. Point a **CNAME** from your organization's domain to the ALB DNS name.

~~~text
www.example.com   CNAME  alb-xxxx.<region>.alb.aliyuncsslb.com
api.example.com   CNAME  alb-xxxx.<region>.alb.aliyuncsslb.com
admin.example.com CNAME  alb-xxxx.<region>.alb.aliyuncsslb.com
~~~

These three records illustrate organization; `alb-xxxx...` must be replaced with the **actual DNS name** copied from the console. An account can use a DNS provider outside Alibaba Cloud if records are managed properly.

**Important product update:** Alibaba Cloud has upgraded ALB domain names; **new ALBs must not use the default DNS name directly as a website URL**. Accessing the bare ALB domain directly may return 403, a rejection page, or a redirect even while listeners/backends run fine. Always test via a **custom domain with proper CNAME**, preserving Host/SNI; the ALB DNS name serves solely as the CNAME target.

### 13.1. Verifying DNS and TLS

~~~bash
# Check domain depending on whether dig or nslookup is available.
dig www.example.com CNAME
dig www.example.com
nslookup api.example.com

# Check exact Host, certificate, and HTTP response.
curl -sv https://api.example.com/healthz -o /dev/null
~~~

DNS caching depends on **TTL**, resolvers, and DNS providers. When migrating ALBs or updating CNAMEs, do not assume every user shifts IPs immediately. Avoid hardcoding ALB VIP/EIPs into public A records because ALB uses per-AZ IPs that can change operationally; CNAME dynamically returns active ALB addresses.

**Apex/root domain (`example.com`)** has standard DNS CNAME limits; to use the apex, check ALIAS/ANAME/CNAME flattening features supported by your DNS provider or redirect from apex to `www`. Never assume every DNS provider supports CNAME at the apex.

### 13.2. Testing Routing Before Switching DNS

With access to lab resources, you can use `curl --connect-to` to preserve the URL Host/SNI while connecting to the ALB DNS name:

~~~bash
# Sample only; replace with real DNS name and hostname covered by a certificate.
curl -sv \
  --connect-to api.example.com:443:alb-xxxx.ap-southeast-1.alb.aliyuncsslb.com:443 \
  https://api.example.com/healthz
~~~

This tests **Host and TLS name** `api.example.com` prior to updating DNS records; it does not bypass product access policies. Before full rollout, retest via normal public DNS. Never treat the bare ALB DNS name as a production hostname.

## 14. Configuration Lab: Two Hosts and Multiple Paths on One ALB

### 14.1. Objective

Deploy an ALB `alb-shop-lab` serving:

- `www.example.com/` → web UI (`sg-web`).
- `www.example.com/api/*` and `www.example.com/api` → API backend (`sg-api`).
- `api.example.com/v2/*` → API v2 (`sg-api-v2`).
- `admin.example.com/*` → admin portal (`sg-admin`) **with its own authentication layer**.
- HTTP :80 → HTTPS :443.
- Other hosts/paths → return 404 from `sg-fallback` or fixed response if supported by edition.

**Note:** `example.com` is illustrative. You need a managed domain and valid certificates for public testing; otherwise build the rules/backends in an approved environment and document TLS/DNS testing limitations.

### 14.2. Preparation

1. A VPC and vSwitches in **at least two supported AZs** with free IPs.
2. ECS/ENI/ECI or supported backends running apps returning HTTP 200 on `/health` and business endpoints.
3. Backend security groups allowing actual traffic and health checks from ALB local IPs; do not expose backends publicly unless required.
4. RAM principal with permissions to create ALB, listeners, server groups, certificates, and DNS records; do not use root AccessKeys in apps.
5. A certificate with SANs covering these domains (or separate per-host certificates) in Certificate Management Service.
6. Choose **ALB Standard Edition** for the lab if rewrite/fixed responses are needed; confirm features and Region.

### 14.3. Create Server Groups

Under **Server Load Balancer → Application Load Balancer → Server Groups**, create `sg-web`, `sg-api`, `sg-api-v2`, `sg-admin`, and `sg-fallback`. Pick **Server** type for lab ECS instances; set backend ports/weights; enable appropriate health checks.

After saving, inspect each group's health check status to confirm servers are **Healthy**. If a backend returns 404 to `HEAD /health`, switch method to GET or fix the endpoint rather than disabling health checks.

### 14.4. Create Instance and Listeners

1. **ALB → Instances → Create ALB**: select Region/VPC, internet-facing or internal per goal, and at least two AZs if supported.
2. Create **HTTPS listener :443**, attach default certificate, TLS security policy, and set `sg-fallback` as default group.
3. Attach additional certificates for `api.example.com` and `admin.example.com` if not covered by the default certificate.
4. Create **HTTP listener :80** and configure HTTPS :443 redirect per section 12.
5. On the HTTPS listener, go to **Forwarding Rules** and add rules from the table below.

### 14.5. HTTPS Listener Rule Table

| Priority | Host | Path | Action |
| ---: | --- | --- | --- |
| 10 | `api.example.com` | `/v2/*` | Forward → `sg-api-v2` |
| 20 | `admin.example.com` | `/*` | Forward → `sg-admin` |
| 30 | `www.example.com` | `/api` (exact) | Forward → `sg-api` |
| 40 | `www.example.com` | `/api/*` | Forward → `sg-api` |
| 50 | `www.example.com` | `/*` | Forward → `sg-web` |
| Default | No rule matched | Any | Forward → `sg-fallback` |

Priorities are illustrative. For a server group returning JSON on `/api/orders`, verify the backend **handles the full `/api/orders` path**. If the backend expects only `/orders`, add an edition-supported rewrite before Forward. If rewrite is unneeded, preserve paths for simplicity and easier debugging.

### 14.6. Configure DNS

Create CNAME records for `www`, `api`, and `admin` pointing to the real ALB DNS name. Wait for DNS resolution per TTL, then run acceptance tests. Avoid creating A records hardcoded to per-AZ EIPs when CNAME is viable.

### 14.7. End-to-End Testing

| ID | Request | Expected outcome |
| --- | --- | --- |
| T01 | `http://www.example.com/cart` | 301/302 to `https://www.example.com/cart` |
| T02 | `https://www.example.com/` | `sg-web` |
| T03 | `https://www.example.com/api` | `sg-api`, does not fall through to default |
| T04 | `https://www.example.com/api/orders` | `sg-api` |
| T05 | `https://api.example.com/v2/orders` | `sg-api-v2` |
| T06 | `https://admin.example.com/` | `sg-admin`, still requires app authentication |
| T07 | `https://unknown.example.com/` | Fallback/404 if DNS + certificate prepared for testing |
| T08 | `https://www.example.com/apix/orders` | Does not match `/api/*`; routes to designed web/default |
| T09 | One API server fails health check | ALB shifts new requests to healthy backends; alert fires |
| T10 | Entire server group unhealthy | Verify fail-open behavior and urgent alerts |
| T11 | Missing/mismatched host certificate | TLS fails prior to HTTP routing; fix certificate |

To confirm requests hit the **exact backend** rather than merely returning status 200, lab backends can emit a test header like `X-Lab-Service: api-v2` or JSON `{"service":"api-v2"}`. **Never** expose private IPs, secrets, or sensitive internal hostnames in public responses.

Example verification commands:

~~~bash
curl -si https://www.example.com/api
curl -si https://www.example.com/api/orders
curl -si https://api.example.com/v2/orders
curl -si https://admin.example.com/
curl -si https://www.example.com/apix/orders
~~~

These are illustrative requests; do not assume live outputs ahead of time. Test with valid certificates and configured networking.

## 15. Security with ALB

| Risk | Mitigation |
| --- | --- |
| Plain HTTP carrying login data | Redirect to HTTPS, secure TLS policy; consider HSTS after testing |
| Wrong or expired certificate | Monitor certificate SAN/SNI, expiration, chain, and renewal workflow |
| Backends with directly exposed public IPs | Keep backends private where possible; SG allows only ALB local IPs and required admin hops |
| Unknown Host/path reaching sensitive backends | Intentional default response; higher priority on specific rules than catch-all |
| Admin sharing ALB with public web | Add authentication, authorization, source/WAF limits; separate routing is not a sufficient security boundary |
| Forged `X-Forwarded-*` headers | Trust only permitted proxy chain; backends accept no direct Internet requests |
| Health endpoint leaking secrets | Return minimal status; limit entry via ALB; never dump config |
| Bot traffic / HTTP floods | WAF, edition-supported rate limiting, CloudMonitor, and app-level limits |
| App redirect loops | Parse `X-Forwarded-Proto` properly; test both HTTP→HTTPS and backend HTTPS |
| Sessions tied to one server | Shared session store or intentional persistence; do not rely solely on sticky sessions |

**WAF-enabled Edition** integrates Web Application Firewall features; if SQL injection, XSS, and bot mitigation are needed, evaluate the right WAF edition/solution. WAF does not replace fixing vulnerabilities in application code.

## 16. Observability, Logging, and Troubleshooting

### 16.1. What to Enable?

- **CloudMonitor:** request counts, connections, QPS, 4xx/5xx codes, latency, backend status, and performance.
- **ALB access logs via Simple Log Service (SLS):** query `http_host`, `request_uri`, `status`, `upstream_status`, `request_time`, `upstream_response_time`, client IP, and rule ID when available.
- **Health checks:** by server group, AZ, and threshold; alert when healthy backend counts drop.
- **ActionTrail:** verify configuration changes are audited: listeners, certificates, rules, server groups.
- **Application/backend logs:** correlate request IDs/correlation IDs; log safely without tokens/cookies/PII.

**Access log limitation:** ALB only logs **HTTP/HTTPS requests that successfully establish** once logging is enabled; TCP connect failures and TLS handshake errors prior to HTTP typically **leave no ALB access log entry**. Inspect browser/client TLS debug output, certificates, and connection metrics instead of assuming "ALB received no traffic because logs are empty."

### 16.2. Diagnostic Table

| Symptom | First check | Common cause |
| --- | --- | --- |
| DNS does not point to ALB | CNAME, TTL, resolver, domain ownership | Wrong DNS name, cache, old record |
| Visiting ALB DNS name returns 403 | Use custom domain with CNAME | New policy blocks using bare ALB DNS as a website |
| TLS certificate warning | Default/additional certs, SAN, SNI, expiry | Host not covered by certificate |
| Infinite 301/302 loop | `Location`, `X-Forwarded-Proto`, backend scheme | Redirects on both ALB and backend |
| `https://domain:80` | Redirect rule port | Used `${port}` instead of `443` |
| `/api` returns 503 while `/api/health` works | Rule for `/api/*`, default group | `/api` does not match pattern |
| Host `api.example.com` routes to web | Host condition and priority, default | Higher-priority wildcard/catch-all rule |
| API 404 at backend | `request_uri`, rewrite, backend routes | Backend expects stripped prefix or route is missing |
| Some requests return 502 | `status` and `upstream_status`, backend logs | ALB got invalid upstream reply or backend itself returned 502 |
| 503 | Empty/weight-0 backends, throttling, default rule | No valid targets left or QPS throttled |
| 504 | `upstream_response_time`, timeouts, app | Slow backend or ALB-to-backend timeout |
| Health check unhealthy | Path/method/port/Host, SG, ACL, ALB local IP | HEAD 405, 401, 404, timeout |
| 403 on admin | WAF, app auth, fixed response, default | Request blocked intentionally by design |
| 5xx spikes in one AZ | AZ backends, SG, health, network | Single-AZ outage or capacity shortfall |

**502/503/504 alone does not prove ALB is at fault.** Compare `status` with `upstream_status`: if the backend itself returned 502/503/504 and ALB relayed it, fix the backend; if ALB failed to reach upstream, inspect health/network/timeouts and listeners.

### 16.3. An Eight-Step Runbook

1. Pinpoint the failing request with **UTC timestamp, hostname, path, method, response status, and application request ID** if available.
2. Check live CNAME, TTL, and certificate/SNI; isolate DNS/TLS faults before HTTP.
3. Confirm ALB instance, network type, Region, and active listener protocol/port.
4. Read forwarding rules by priority, finding the **first rule** matching Host + Path; check default if unmatched.
5. Inspect the target server group, targets/ports/weights, and health checks by backend/AZ.
6. Verify SG/NACL, ALB local IPs, host firewalls, and backend listening state.
7. Query SLS access logs (`http_host`, `request_uri`, `status`, `upstream_status`, latency), backend logs, and CloudMonitor.
8. Make the **smallest** fix at the right layer, run positive/negative checks, and document diff, approver, and rollback plan.

SLS filtering examples depend on Logstore field indexes; a sample field query is:

~~~text
http_host:api.example.com and status:503
~~~

If field indexing is unconfigured, field queries may error. Never treat zero search results as proof ALB received no traffic if logging was off or indexes are missing.

## 17. Change Management and Rule Rollback

Adding a new routing rule can impact lower-priority rules because ALB evaluates by **priority**, even without touching existing server groups. Before deploying:

1. Export or snapshot current listener rules: Host, Path, priority, action, server group, and certificates.
2. Make new rules as specific as possible, prioritized above catch-alls; document test cases.
3. Ensure target backends are Healthy with sufficient capacity before sending traffic.
4. Test in staging or on an approved test hostname; use 302 for redirects still subject to tweaks.
5. Deploy during a change window; monitor 4xx/5xx, p95/p99 latency, rule hit rates, and backend status.
6. If something breaks, **restore the modified priority/action or rule**. Avoid deleting the entire ALB or changing DNS in an emergency when only one rule is wrong.

When using **ALB Ingress on ACK**, routing configs may be reconciled from Kubernetes Ingress objects. Edit the **declarative source of truth** in the right place so the controller does not overwrite manual console changes.

## 18. Load Balancing, Cost, and Scaling

ALB costs fall into main buckets: **instance fee**, **Load Balancer Capacity Unit (LCU) fee**, and **internet data transfer** via EIP for public ALBs. LCUs bill by load (e.g., new connections, concurrent connections, processed bytes, rule evaluations); you cannot predict the bill from backend ECS count alone. SLS, WAF, certificates, EIP/bandwidth, backend ECS/ACK/Function Compute, and operations may incur separate charges.

| Component | Common cost drivers | Optimization approach |
| --- | --- | --- |
| Instance fee | Many underutilized ALB instances | Consider sharing by Host/Path when isolation and permissions allow |
| LCU | High RPS, connection churn, many rules evaluated | Measure real LCU dimensions; place frequent rules higher, increase connection reuse |
| EIP/Internet transfer | Large files, heavy image downloads | Use CDN/OSS for static assets, caching, optimize response sizes |
| Backends | Always-on ECS, untuned autoscaling | Use ACK/ECS scaling and proper health/draining |
| Logs | Heavy access logging, long retention | Match retention, indexing, sampling/queries to audit needs |
| Security | WAF and extra inspections | Pick edition/rules by risk, avoid redundant rules |

When combining with OSS/CDN, decide whether **static content paths** should flow through ALB or directly from CDN to OSS. ALB suits dynamic HTTP routing; heavy static traffic can be offloaded to CDN, subject to data governance and cache validation.

**TCO estimation** should factor in normal/peak QPS, request/response sizes, TLS connections, rule counts, log retention, and backend costs. Consult **ALB billing rules** with the LCU calculator or console pricing in your target Region; never treat illustrative prices as production quotes.

## 19. Case Study: Retail Web, API, and Admin

**Hypothetical context:** a retail company serving users in Vietnam runs a React frontend, Spring Boot API, new API v2, and staff portal. ECS/ACK live in a private VPC; RDS holds data; public assets can live in OSS/CDN. The company wants a single entry point, HTTPS across all hosts, and incremental API v2 rollout.

**Recommended design:**

~~~mermaid
flowchart TB
    U["Users in Vietnam"] --> DNS["DNS CNAME: www/api/admin"]
    DNS --> A["2-AZ ALB - HTTPS :443"]
    H["HTTP :80"] -->|301 to HTTPS| A
    A -->|www / and web paths| WEB["sg-web: React/ECS"]
    A -->|www /api/*| API["sg-api: Spring Boot"]
    A -->|api /v2/*| API2["sg-api-v2: Spring Boot v2"]
    A -->|admin /*| ADMIN["sg-admin: with authentication"]
    A -->|unknown host| FOUR["Fallback 404"]
    API --> DB["RDS: private endpoint"]
    API2 --> DB
~~~

Key decisions:

- CNAME all three domains to ALB, with certificates covering all of them.
- Attach Host/Path rules to the HTTPS listener, placing more specific rules first.
- Give API v2 a dedicated server group and independent health checks for safe rollout/rollback.
- A dedicated admin route is only traffic separation; still enforce SSO, RBAC, and defense layers.
- Keep backend ECS private without exposing API/RDS ports directly.
- Default group returns a safe 404 without leaking admin pages.
- Track success rate, error budget, and p95 latency by hostname and path via ALB/SLS.

### 19.1. Rollout Risk Matrix

| Change | Potential failure | Pre-deploy check |
| --- | --- | --- |
| Add `api /v2/*` rule | Catch-all `api /*` sits ahead of it | Priority and backend response headers |
| Add `admin` hostname | Missing certificate SAN | TLS handshake with exact host/SNI |
| Frontend calls `/api` | Only `/api/*` rule exists | Test both `/api` and `/api/orders` |
| Enable HTTPS redirect | Uses `${port}` or app redirect loop | `Location` header, `X-Forwarded-Proto` |
| Change health path | Backend returns 405/401 | Test method/Host/status from ALB source |
| Scale up backend ECS | New ECS placed in only one AZ | Health/SG/vSwitch and per-AZ traffic |
| Switch DNS to new ALB | Users hold stale TTL caches | Test both ALBs before/after, monitor DNS/traffic |

**Acceptance outcome:** acceptance matrix requests reach intended server groups, invalid requests are handled intentionally, HTTPS certificates are valid, backends stay healthy, and access logs/alerts suffice for troubleshooting.

## 20. Hands-On Exercise

Given a lab ALB Standard Edition with two HTTPS hostnames and three backends:

~~~yaml
# Exercise data, NOT a manifest sent directly to the ALB API.
domains:
  - www.example.com
  - api.example.com
backends:
  - { name: sg-web, port: 8080, health: /health }
  - { name: sg-api-v1, port: 9000, health: /ready }
  - { name: sg-api-v2, port: 9001, health: /ready }
requirements:
  - "www.example.com/* -> sg-web"
  - "www.example.com/api -> sg-api-v1"
  - "www.example.com/api/* -> sg-api-v1"
  - "api.example.com/v2/* -> sg-api-v2"
  - "http://* -> https://*"
  - "unknown hosts -> HTTP 404"
~~~

**Tasks:**

1. Diagram DNS CNAME → 2-AZ ALB → listeners → rules → server groups.
2. List HTTPS rules ordered by **priority** so `/api/v2/*` (if added) is not shadowed by `/api/*`.
3. Specify required certificates for `www.example.com` and `api.example.com`; explain SNI vs. Host roles.
4. Write an HTTP→HTTPS redirect configuration with **fixed port 443**, preserving host/path/query.
5. Write at least eight acceptance tests covering `/api`, `/api/`, unknown host, unmatched path, HTTP redirect, and bad certificate.
6. Configure a valid health check for `/ready`; describe what to change if the backend only supports GET.
7. Analyze a fault: `www.example.com/api` returns 503 while `/api/orders` returns 200; identify the likeliest cause and fix.
8. Propose three metrics and two alerts; outline ALB, EIP, and SLS cost drivers.

**Pass criteria:** accurately understands rule priority, `/api` vs. `/api/*`, default rules, HTTPS certificates/SNI, health checks, DNS CNAME, routing to exact server groups, and testing negative/rejection cases.

## 21. Frequently Asked Questions

**1. When creating an ALB, does each domain require its own separate instance?** No. One HTTPS listener can serve many hosts with matching certificates and Host forwarding rules.

**2. Is having a certificate for `api.example.com` enough for requests to always reach `sg-api`?** Not yet. The certificate completes TLS; Host/Path rules and priorities select the backend.

**3. Why might `www.example.com/api` hit the default group while `/api/orders` reaches `sg-api`?** `/api/*` does not match bare `/api`; add Exact `/api` or a supported regex.

**4. Does ALB automatically prioritize `/api/v2/*` ahead of `/api/*`?** No. Lower priority numbers evaluate first; administrators must order them properly.

**5. If health checks show an entire group unhealthy, does ALB definitely stop sending requests?** No. ALB exhibits fail-open behavior when a whole group is unhealthy; configure alerts and recovery plans.

**6. Does creating a CNAME alone enable HTTPS?** No. You need an HTTPS listener, a valid certificate for the hostname, and configured backends/rules.

**7. Can a new ALB's default DNS name be used as a production URL?** No; domain policies have been upgraded and direct access may be rejected. Use a custom domain with CNAME.

**8. If the backend returns 404, did ALB definitely pick the wrong route?** Not necessarily. The right backend may have been chosen while the app lacks that endpoint or rewrite altered it wrongly. Check `request_uri`, rule ID, upstream response, and backend logs.

**9. Is an admin page routed separately on the same ALB completely secure?** No. You still need authentication/authorization, rules, SGs, TLS, WAF, and application-level permissions.

**10. Can an HTTP port 80 listener serve the whole application?** Technically yes, though for users and sensitive data prefer HTTPS and HTTP→HTTPS redirects per security standards.

## 22. Official Alibaba Cloud Documentation

Use the links below as reference before deploying; quotas, UI labels, editions, feature limits, and pricing vary by Region/account:

1. [What is Application Load Balancer (ALB)?](https://www.alibabacloud.com/help/en/slb/application-load-balancer/what-is-alb): Layer 7 architecture, AZs, internet/internal, and cloud-native.
2. [Create and manage ALB instances](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-alb-instances): VPC/vSwitch setup, instance, network type.
3. [Create and manage ALB listeners](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-listeners): HTTP/HTTPS, ports, certificates, TLS policies.
4. [Listener forwarding rules](https://www.alibabacloud.com/help/en/slb/application-load-balancer/manage-forwarding-rules-for-a-listener): Host/Path conditions, priority, default rule, actions, and editions.
5. [Forwarding rules for domain and path matching](https://www.alibabacloud.com/help/en/slb/application-load-balancer/forwarding-rule-configuration-example-and-domain-name-path-matching-rule): Host/Path, redirect, rewrite.
6. [Create and manage server groups](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-a-server-group): backend types, ports, weights, health checks.
7. [Configure and manage health checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check): methods, paths, status codes, probe sources, fail-open.
8. [Configure multi-domain HTTPS](https://www.alibabacloud.com/help/en/slb/application-load-balancer/configure-an-alb-instance-to-serve-multiple-domain-names-over-https): SNI and multiple certificates.
9. [Manage server certificates](https://www.alibabacloud.com/help/en/slb/application-load-balancer/manage-certificates): default/additional certificates and TLS errors.
10. [HTTP redirection to HTTPS](https://www.alibabacloud.com/help/en/slb/application-load-balancer/redirect-http-requests-to-an-https-listener): listener-level redirect and port 443.
11. [Configure a CNAME record for ALB](https://www.alibabacloud.com/help/en/slb/application-load-balancer/configure-cname-resolution-for-alb): custom domains, new DNS names, TTL, direct-access warnings.
12. [ALB access logs](https://www.alibabacloud.com/help/en/slb/application-load-balancer/access-logs): SLS logs, diagnostic fields, TLS failure limitations.
13. [ALB error status codes](https://www.alibabacloud.com/help/en/slb/application-load-balancer/support/alb-exception-status-code-description): 502/503/504, `/path/*`, and default forwarding rules.
14. [Configure HTTP headers](https://www.alibabacloud.com/help/en/slb/application-load-balancer/http-headers): `X-Forwarded-Proto/For/Port`.
15. [ALB billing rules](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-billing-rules): instance fees, LCUs, EIP traffic.
16. [ALB Ingress features](https://www.alibabacloud.com/help/en/slb/application-load-balancer/functions-and-features-of-alb-ingresses): connecting ALB with ACK Ingress.

**When applying to production:** pick the right edition, tabulate all Host/Path routes, configure clear certificates, health checks, and default groups; verify DNS, TLS, and priorities with live requests; and monitor access logs and costs. A valid rule set must be proven by both **requests that should succeed** and **requests that should be handled otherwise**.
