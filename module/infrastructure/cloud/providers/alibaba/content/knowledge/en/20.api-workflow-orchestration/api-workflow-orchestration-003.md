# Connecting API Gateway to Backends in a VPC

## 1. Context and learning objectives

An enterprise deploys a Spring Boot e-commerce application on **Alibaba Cloud**. The backend runs on **Elastic Compute Service (ECS)** or **Container Service for Kubernetes (ACK)** inside a **Virtual Private Cloud (VPC)**, using **ApsaraDB RDS** and **Tair** via internal addresses. The team wants to expose the API `https://api.example.com/v1/orders` to mobile/web clients **without assigning public IPs to application servers**. The intended path:

```text
Internet client -> API Gateway -> private backend inside VPC -> RDS/Tair
```

However, a successful deployment requires answering several questions: which gateway product is it, which VPC does it run in, does it support direct connections to ECS/CLB/ACK, which port does the backend use, which source IPs need allowlisting, which hops use TLS, how are callers authenticated, how are 502/504 errors diagnosed, and who pays for Internet traffic?

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud from accounts/RAM, VPC, ECS, OSS, and RDS to containers, serverless, and event integration; emphasizing scalability, security, monitoring, and cost optimization. This lesson belongs to the **API and Workflow Orchestration** chapter, focusing on **connecting API Gateway to backends inside a VPC** via both **Traditional API Gateway** and **Cloud-native API Gateway**.

After this lesson, learners can:

- Distinguish **client → gateway** from **gateway → private backend**, avoiding confusion between `VPC inbound access` and `VPC backend access`.
- Choose between **Conventional Traditional API Gateway**, **VPC-integrated dedicated instances**, and **Cloud-native API Gateway**.
- Design an architecture with a **public API edge and private ECS/CLB or ACK backend** without exposing the application directly.
- Understand requirements for **VPC, vSwitch, security groups, CLB ACLs, DNS, routes, service discovery, ports, and TLS/Host/SNI**.
- Configure **VPC Access Authorization** for Traditional and **Service / Service Source + Route** for Cloud-native.
- Build Spring Boot backend integration, health/readiness probes, forwarded headers, authorization, rate limiting, and timeout budgets.
- Diagnose 401/403/404/502/503/504 using **connectivity tests, logs, distributed traces, and backend metrics**.
- Plan verifiable tests, rollout/rollback strategies, HA, monitoring, quotas, and costs.

> **Scope per 2026 docs:** Alibaba Cloud maintains separate product branches and consoles. **Traditional API Gateway** documentation uses **API Group, VPC Access Authorization, API/AppCode**; **Cloud-native API Gateway** documentation uses **Gateway Instance, Service Source, Service, HTTP/REST API, Route, Consumer Authentication**. Do not carry over menu layouts, supported backend types, or security models directly from one branch to the other. Features vary by **region, instance type, and edition**. All CIDRs, domain names, APIs, and resources in this lesson are examples, not real infrastructure.

## 2. Two completely different VPC directions

### 2.1. Direction A: Clients accessing API Gateway

This is the **front-door** direction:

```mermaid
flowchart LR
    INTERNET["Internet client"]
    VCLIENT["Client ECS/VPC"]
    GW["API Gateway endpoint"]
    INTERNET -->|"Public HTTPS if enabled"| GW
    VCLIENT -->|"VPC/private endpoint if configured"| GW
```

A gateway can be reachable from the **Internet**, a **private network/VPC**, or both depending on product and instance type. An API serving only internal employees can use **private** ingress, while a mobile app requires a public endpoint and strict authentication.

### 2.2. Direction B: API Gateway calling a private backend

This is the **upstream** direction:

```mermaid
flowchart LR
    GW["API Gateway"]
    NET["VPC integration / authorized private backend"]
    CLB["Internal CLB / service endpoint"]
    ECS["Private ECS / ACK services"]
    DB["RDS + Tair"]
    GW --> NET --> CLB --> ECS --> DB
```

**Having the backend in a VPC does not mean the gateway itself must have private-only ingress.** A very common design is **public HTTPS in front of the gateway**, while the hop from gateway to application connects **over a private VPC**.

### 2.3. Comparison table

| Question | Client → gateway (ingress) | Gateway → backend (upstream/egress) |
|---|---|---|
| Purpose | Who may call the API? | How does the gateway reach internal services? |
| Endpoint | Gateway public/private domain | ECS private IP, internal CLB, ACK Pod/Service endpoint |
| Controls | Network type, gateway domain, auth | VPC authorization or Service/Service Source, security groups |
| TLS | Client ↔ Gateway | Gateway ↔ Backend, configured **separately** |
| Scalability | Gateway nodes/instance QPS | Load balancer, Pods/ECS replicas, backend pool |
| Typical errors | DNS/TLS/auth 401/403 | 502/503/504, wrong port, SG, Host routing |

**Check both directions independently.** A 401 response may be rejected by the gateway before ever reaching the backend; conversely, a VPC connectivity test can succeed while the API still returns 404 because the route/path/backend application does not match.

## 3. Choosing the right API Gateway product and instance type

### 3.1. Key matrix per 2026 Alibaba Cloud docs

| Model | Location/connection style | VPC backend | Key notes |
|---|---|---|---|
| **Traditional API Gateway – conventional/serverless or dedicated instance** | Gateway uses product-managed mechanism, creates VPC Access | ECS or **internal CLB** authorized with resource + port | Must create **VPC Access Authorization** for each target resource |
| **Traditional API Gateway – VPC-integrated dedicated** | Gateway gets a **private egress IP inside the chosen VPC** | Multiple resources in that VPC via private addressing | No per-resource VPC access authorization needed; requires ENI/vSwitch/CIDR planning |
| **Cloud-native API Gateway** | Gateway instance attaches to backend's **VPC + vSwitch** | ACK/ACS, MSE Nacos, fixed IP/DNS, Function Compute per integration | Create **Service Source** when discovery is needed, **Service + Route**; does not use Traditional VPC Authorization menus |

### 3.2. When is Traditional VPC Access appropriate?

- The system already uses **Traditional API Gateway API groups** and an existing AppCode/auth model.
- The backend consists of one or a few **private ECS** instances or an **internal CLB**.
- Minimal migration is needed without overhauling the entire API lifecycle.
- Backends span **multiple VPCs**, where conventional dedicated instances can manage multiple VPC access authorizations per docs.

### 3.3. When is Traditional VPC-integrated dedicated appropriate?

- **Many** private backends live in the same VPC and need a gateway private egress/source IP.
- You want to connect directly to multiple resources without creating separate authorizations per port/resource.
- A **hybrid cloud** topology over private links needs the gateway's source IP to reside in the VPC.
- You are permitted to grant the **service-linked role** and plan vSwitch CIDRs/ENIs/security groups.

**Limitations to remember:** Traditional VPC-integrated dedicated **does not support DataWorks Data Service integration** per 25/08/2026 docs, and cannot automatically reach resources in arbitrary other VPCs; multi-VPC requires proper network routing or conventional dedicated instances with VPC authorizations per supported topology.

### 3.4. When is Cloud-native API Gateway appropriate?

- Applications run on **ACK**, **ACS**, **MSE Nacos**, or multiple microservices registered in service discovery.
- You need route policies, **canary**, traffic splitting, JWT/OIDC/consumer authentication, active health checks, and observability.
- You want to manage **HTTP APIs, REST APIs, services, and versions** in the gateway control plane.
- Backends reside in the same compatible VPC/region and the cluster/source type is supported by the gateway.

Alibaba Cloud requires **Cloud-native API Gateway to be in the same region and same VPC as backend services** when creating an instance; ACK/MSE service sources also enforce same-VPC constraints. Never create a gateway in an arbitrary VPC expecting to attach an ACK cluster in a different VPC via console without a product-supported mechanism.

### 3.5. Do not confuse product names

**API Gateway**, **Cloud-native API Gateway**, and **AI Gateway** all appear in 2026 docs and consoles, yet have distinct resource models. This lesson focuses strictly on **HTTP/REST routing to VPC backends**, not AI model routing or orchestration via Function Compute/CloudFlow. When advising teammates, state the exact **product, edition, region, and instance type** before every command or configuration.

## 4. Reference architecture: private Spring Boot behind API Gateway

```mermaid
flowchart TB
    CLIENT["Web / Mobile / B2B client"]
    DNS["api.example.com<br/>Custom domain + TLS cert"]
    GW["API Gateway<br/>WAF/Auth/Rate limit/Route"]
    VPC["Alibaba Cloud VPC<br/>10.20.0.0/16 (example)"]
    LB["Internal CLB or<br/>Cloud-native service endpoints"]
    APP1["Spring Boot ECS/ACK replica A"]
    APP2["Spring Boot ECS/ACK replica B"]
    RDS["RDS MySQL private endpoint"]
    CACHE["Tair private endpoint"]
    OBS["CloudMonitor / ARMS / SLS"]
    CLIENT -->|"HTTPS"| DNS --> GW
    GW -->|"VPC backend integration"| VPC --> LB
    LB --> APP1
    LB --> APP2
    APP1 --> RDS
    APP2 --> RDS
    APP1 --> CACHE
    APP2 --> CACHE
    GW -. "Access logs / metrics" .-> OBS
    APP1 -. "Traces / logs" .-> OBS
```

**Logical illustration only.** With Cloud-native API Gateway integrated with ACK, the gateway can **route directly to discovered Pod IPs/service endpoints**, **not necessarily needing an internal CLB** in between. With Traditional conventional, backends are authorized by **ECS/internal CLB + port**, making an internal CLB a very manageable HA pattern.

### 4.1. Trust boundaries

| Boundary | Components | Controls |
|---|---|---|
| Internet → gateway | Client, DNS, HTTPS listener | TLS, WAF if needed, rate limits, authentication |
| Gateway → private backend | VPC routing, SG/ACL, backend listener | Port allowlist, service identity, optional TLS/mTLS |
| Backend → DB/cache | ECS/ACK → RDS/Tair | Private endpoints, DB credentials, RAM/Secrets |
| Operations | RAM, gateway control plane, ActionTrail | Least privilege, change review, audit |
| Telemetry | SLS/ARMS traces/access logs | Redact tokens/PII, bounded retention |

### 4.2. The gateway is a reverse proxy, not business logic

API Gateway can verify tokens, route, rate-limit, rewrite headers, and collect logs; however, the backend remains responsible for **record-level authorization** (e.g., user A cannot view user B's order), idempotency, transactions, data validation, and business rate limits. If the gateway is bypassed because the backend accidentally has a public IP, gateway-only protections cease to apply.

## 5. VPC components to prepare

### 5.1. VPC and vSwitch

Example test address space:

```text
Region: <region-supported-by-products>
VPC: vpc-commerce-test, CIDR 10.20.0.0/16
vSwitch zone A: 10.20.10.0/24
vSwitch zone B: 10.20.20.0/24

Private ECS/ACK backend port: 8080
Traditional internal CLB listener: 80 -> backend:8080
Cloud-native gateway: service source ACK, port 8080
```

CIDRs are illustrative only; avoid overlapping existing VPCs, CEN/VPN/hybrid networks, and **gateway-reserved CIDRs**. For Traditional VPC-integrated dedicated instances, Alibaba Cloud requires **no subnet overlap with API Gateway's reserved CIDRs**.

### 5.2. Security groups and ACLs

- **Traditional conventional:** if API Gateway calls an ECS or an internal CLB with an ACL, allowlist the **API Gateway egress IPs** provided by the gateway console/docs on the **authorized port**.
- **Traditional VPC-integrated dedicated:** the egress source is a **private IP in the designated VPC/vSwitch**, so SGs/ACLs/routes must allow that source.
- **Cloud-native + ACK:** the gateway can call **Pod IPs** directly, so ensure **node pool/Pod networking/security group ports** allow it. Do not assume that because internal Kubernetes ClusterIP works, the gateway can reach Pods.
- Inspect **Network ACLs, route tables, vSwitch CIDRs, and Kubernetes NetworkPolicies**, not just ECS SGs.

**Never open `0.0.0.0/0:8080` to "fix" a 502 error.** Allow only the appropriate source IPs/CIDRs or principals/SGs on the exact port, and document the evidence in the change request.

### 5.3. Endpoints and DNS

| Endpoint | Example | Used by |
|---|---|---|
| Public gateway domain | `api.example.com` | Web/mobile/B2B clients |
| Private gateway domain | Internal domain assigned to gateway/API group | ECS/VPC clients |
| Internal CLB VIP | Private IP/CNAME of CLB | Traditional backend access |
| ECS private IP | `10.20.10.11:8080` | Traditional ECS access/VPC-integrated route |
| ACK Service/Endpoints | Kubernetes service discovery | Cloud-native gateway |
| MSE Nacos service | Registered service name + endpoints | Cloud-native gateway |
| RDS/Tair private endpoint | Managed database DNS | Backend only, never directly public |

A domain can resolve differently from an Internet laptop vs an ECS inside a VPC. Check **DNS resolvers, private zones, split-horizon DNS, TTL, Host headers, and TLS SNI**; avoid long-term IP pinning.

### 5.4. Do not use a public backend just because it is easier to connect

If the gateway receives public requests and then calls a public ECS IP, the application exposes an extra public attack surface, may incur public egress charges, and cannot easily guarantee callers only enter through gateway WAF/auth. When the requirement is a **backend inside a VPC**, prefer product-supported private access.

## 6. Traditional API Gateway: VPC Access Authorization

This is the primary mechanism in Traditional API Gateway docs updated **08/06/2026**, applicable to conventional gateway instances and supported VPC backend types.

### 6.1. Supported resources and limits

| Attribute | Documented behavior |
|---|---|
| Backend resource | **ECS instance** or **Classic Load Balancer (CLB)** in VPC |
| CLB type | **Internal CLB only**; never use a public CLB for VPC-type backends |
| Authorization key | VPC ID + resource instance ID/private IP + **port** + name |
| Port scope | Authorizing 80 does **not** automatically allow 443/8080 |
| Reachability | Permits the gateway to call only the declared resource+port |
| SG/CLB ACL | Must allow gateway egress IPs if rules block them |
| HA recommendation | Internal CLB in front of multiple ECS backend nodes |

Do not claim **ALB/NLB** can be directly entered into the **Traditional VPC Access Authorization** dialog described above. If using ALB/NLB in another architecture, verify the exact integration model for your API Gateway instance/edition; this is a common point of confusion between SLB types and cloud-native service endpoints.

### 6.2. Configuration workflow

1. Create private backend ECS instances or an **internal CLB** in the same supported VPC/region; configure the listener port.
2. Verify direct private access from an **authorized test host in the VPC**: `GET /actuator/health/readiness` on the target port.
3. In **Traditional API Gateway Console → Manage APIs → VPCs / VPC Access Authorization**, create an authorization.
4. Enter **VPC Access Name, VPC ID, Instance ID or private IP, Port Number**. If the backend routes by virtual host, configure the appropriate **Host**.
5. Add **gateway egress IPs** to the ECS security group or internal CLB ACL allowlist if needed.
6. Click **Test Connectivity** for the specific gateway instance; inspect DNS/port/connectivity errors.
7. Create an **API Group**, then an **API** with backend type `HTTP-VPC` or equivalent VPC backend, selecting the **VPC Access Name**.
8. Configure client request path/method, backend path/method, parameter mappings, timeout, auth, stage, and domain.
9. Deploy the API to the test stage; debug in Console or call via configured SDK/AppCode/auth.
10. Capture logs/traces, run positive/negative auth tests, and load test before production.

> **Note:** The menu may read `Manage APIs > VPCs` or `VPC Authorization` depending on console version. The name `HTTP-VPC` also appears in Traditional's **Swagger import extension** guide; it is not the default config for Cloud-native routes.

### 6.3. Example VPC authorization

```text
VPC Access Name: commerce-internal-clb-test
VPC ID: <vpc-id-of-backend>
Backend resource type: CLB / ECS
Resource ID: <internal-clb-instance-id>
Port Number: 80
Host (optional): shop-internal.example.test

API group: commerce-api-test
Frontend: GET /v1/products/{id}
Backend:  GET /products/{id}
Backend type: HTTP-VPC
Backend VPC access name: commerce-internal-clb-test
```

**Host** matches virtual hosts if the backend load balancer/Nginx uses host-based rules. It does **not automatically** create a public DNS record or TLS certificate, and must not be used to spoof an unauthorized host. Check SNI/Host when the backend uses HTTPS.

### 6.4. Illustrative Swagger/OpenAPI extension

In Traditional Swagger import docs (08/2026), backend type `HTTP-VPC` can be declared via an extension. The pseudo-YAML below extracts only key structure, not a complete directly importable OpenAPI document:

```yaml
# Partial Traditional API Gateway Swagger extension.
x-aliyun-apigateway-backend:
  type: HTTP-VPC
  vpcAccessName: commerce-internal-clb-test
  path: /products/{id}
  method: GET
  timeout: 10000
```

Import docs cite a default `timeout` of **10,000 ms**, range **500–30,000 ms** for the HTTP-VPC extension. **Do not treat these values as limits for all Cloud-native routes or every gateway edition**; check the current configuration page/API schema.

### 6.5. Why use an internal CLB instead of a single ECS?

```mermaid
flowchart LR
    GW["Traditional API Gateway"]
    AUTH["VPC Authorization<br/>internal CLB:80"]
    CLB["Internal CLB listener"]
    A["ECS A:8080"]
    B["ECS B:8080"]
    GW --> AUTH --> CLB
    CLB --> A
    CLB --> B
```

Authorizing a single ECS IP directly creates a **single backend point of failure** during faults or maintenance. An internal CLB provides health checks and load distribution across multiple ECS instances; you still must verify the CLB listener, ECS SG, and backend health. With Cloud-native ACK service discovery, adding an extra CLB at this tier is optional.

## 7. Traditional VPC-integrated dedicated: avoiding per-resource authorization

Traditional **VPC-integrated dedicated instances** are documented separately (25/08/2026):

- When purchasing the instance, choose **VPC integration instance**, VPC/vSwitch, and specifications.
- The instance uses a **private egress IP inside the selected VPC** and manages ENIs via a service-linked role.
- It can forward to **multiple resources in the same VPC** via private addresses without per-resource VPC authorizations.
- Some hybrid scenarios require a VPC-based source IP for on-prem system allowlisting.

### 7.1. Comparison with conventional dedicated

| Factor | VPC-integrated dedicated | Conventional dedicated |
|---|---|---|
| Gateway egress to backend | Private IP inside the VPC | Gateway egress IP per product model |
| Backends in one VPC | Convenient for many resources | Must authorize each backend/port |
| Multi-VPC resources | Must connect VPCs explicitly to reach | Can manage multiple VPC authorizations |
| Service discovery | Convenient for private DNS/Nacos | Limited dynamic config via per-resource auth |
| DataWorks Data Service integration | **Not supported** per 2026 docs | Choose conventional instance if needed |
| Network requirements | ENI, vSwitch CIDR, routes, SG | Source egress IP allowlist on resources |

### 7.2. Common pitfalls

- vSwitch lacks sufficient IPs or CIDR overlaps with gateway reserved ranges.
- Backend security group blocks gateway ENI private egress.
- Private hostname resolves from an ECS instance but not from the gateway integration context.
- Backend is in a **different VPC** lacking supported CEN/VPC peering/routing.
- Instance type conflicts with another integration such as DataWorks.

Do not confuse **Traditional** VPC-integrated dedicated instances with **Cloud-native API Gateway**: both have VPC affinity but differ in API, resource, and policy models.

## 8. Cloud-native API Gateway: Service Source, Service, and Route

### 8.1. Management components

| Resource | Role | Example |
|---|---|---|
| **Gateway Instance** | Data plane + VPC/vSwitch + public/private endpoints | `commerce-gateway-test` |
| **Service Source** | Discovery connection to ACK/ACS or MSE Nacos | ACK cluster `commerce-ack` |
| **Service** | Backend upstream/endpoint set used by gateway | `orders-svc` |
| **HTTP/REST API** | API contract and governance | `commerce-orders-api` |
| **Route/Operation** | Host + path + method → service/port, policies | `GET /v1/orders/{id}` |
| **Consumer/Auth policy** | Caller access control | JWT/OIDC/consumer key |
| **Observability** | Metrics, SLS logs, ARMS/tracing | Upstream latency/5xx |

### 8.2. Supported Service Sources

Per **Manage service sources (21/09/2026)** docs:

- **ACK / ACS / ACK Serverless clusters** added as a Service Source via integration, same VPC.
- **MSE Nacos** as a service registry source.
- For **fixed IP/DNS backends**, you can create a **Service directly**; **no ACK/Nacos Service Source is needed**.
- Function Compute also appears in backend Service types, but linking requires dedicated service-linked roles/FC permissions; it is not an ECS VPC listener.

The gateway watches Kubernetes **Services/Endpoints** on the ACK source to sync backend addresses. **Fixed endpoints** have no automatic discovery: if Pod IPs or ECS IPs change, update the Service manually or use an appropriate DNS/service registry.

### 8.3. Cloud-native workflow with ACK

1. In a test ACK cluster in the same region/VPC, deploy a Deployment/Service with explicit ports and health checks.
2. Create a **Cloud-native API Gateway Instance** with the backend's VPC/vSwitch, selecting **Internet / Private / Public + Private** per client needs.
3. Ensure service-linked role `AliyunServiceRoleForNativeApiGw` is granted so the gateway can discover required resources. An FC invocation role is only needed for FC integration.
4. Under **Service → Source → Create Source**, choose a supported ACK cluster and verify SGs/networking.
5. Create a **Service** pulling endpoints from the ACK Service/namespace; verify backend port and healthy endpoints.
6. Create an **HTTP API** or REST API, add a **Route/Operation** with host/path/method and backend service/port.
7. Configure rate limits, auth, path rewrites, backend TLS, and active health checks as needed.
8. Bind domain/cert via **Certificate Management Service** and publish the route.
9. Use gateway **Debug Route**, run `curl` tests from a client, and correlate logs/traces and A/B/canary behavior.

In Cloud-native **Expose an ACK application through an HTTP API (26/08/2026)** docs, the flow is **create gateway → HTTP API → route → ACK service source → service → debug**. This is the proper starting flow rather than searching for Traditional's **VPC Authorization** menu.

### 8.4. Cloud-native does not require an internal CLB

The gateway can forward requests **directly to Pod IPs** in ACK; recent FAQs explicitly note opening the exact **Pod service port in the node pool security group**. Having a Kubernetes `ClusterIP` Service alone does not make the port reachable to the gateway if SGs or NetworkPolicies block it. Verify **Pod IP reachability**, not just Service DNS from inside a Pod.

### 8.5. Fixed IP or DNS backends

If the backend is a Spring Boot app on ECS without ACK:

- Create a **fixed endpoints** Service with private IPs/DNS/ports in the console.
- Ensure vSwitch/SGs/routes reach ECS, with health checks configured.
- If ECS autoscaling rotates IPs, **fixed IPs do not auto-update** like ACK/Nacos; use private DNS/service discovery/an internal load balancer as appropriate or manage endpoint updates procedurally.
- If the backend uses HTTPS, configure certificate/CA/Host/SNI properly under **upstream traffic rules**.

A fixed domain resolving to a public IP can send traffic out of the VPC. To ensure a truly **private backend**, verify DNS returns a private address over an approved network path, rather than merely putting "internal" in the Service name.

## 9. Creating routes: Host, Path, Method, and backend forwarding

### 9.1. Frontend path and backend path can differ

Public contract example:

```text
Client:
  GET https://api.example.com/v1/orders/1001

Gateway route:
  Host = api.example.com
  Method = GET
  Match prefix = /v1/orders/
  Rewrite prefix /v1/orders/ -> /internal/orders/

Backend ECS/ACK:
  GET http://<private-upstream>:8080/internal/orders/1001
```

If the gateway **does not rewrite** while the app only exposes `/internal/orders/1001`, clients receive 404 even though TCP to upstream succeeded. Route tables should clearly document **incoming method/path/host**, **upstream method/path/host**, **rewrite rules**, and **auth requirements**.

### 9.2. Route precedence and canary

| Route | Match | Upstream | Warning |
|---|---|---|---|
| `GET /v1/orders/{id}` | Specific REST path | `orders-read` | Must take precedence over generic catch-all |
| `POST /v1/orders` | Method POST | `orders-write` | Strict auth+idempotency, avoid blind retries |
| `/v1/orders/*` | Prefix fallback | `orders-service` | Can shadow specific routes if priority is wrong |
| `/v2/orders/*` | Versioned prefix | `orders-v2` | Do not confuse v1/v2 |
| Canary header/weight | 5% to v2 | `orders-v2` + `orders-v1` | Session consistency, release rollback |

Cloud-native REST APIs support **single-service** and **canary** routing by percentage, request content, or tags per **2026** docs. When splitting 5% to v2, both v1 and v2 must remain compatible on data/schema/side effects; canarying does not automatically ensure business transaction safety.

### 9.3. Headers requiring deliberate handling

| Header | Source | Handling |
|---|---|---|
| `Host` / HTTP/2 `:authority` | Client/gateway | Match virtual hosts and upstream routing |
| `X-Forwarded-For` | Proxy chain | Never trust client-spoofed values; trust gateway only |
| `X-Forwarded-Proto` | Proxy | Informs backend that public request used HTTPS |
| `X-Request-Id` / `traceparent` | Client/gateway/tracing | Correlation for debugging |
| `Authorization` | Client | Validate at gateway/backend per contract; never log bearer tokens |
| `X-Forwarded-Host` | Proxy | Construct external URLs if backend trusts proxy |
| `Content-Type` | Client | Verify serialization/capabilities |

**Never assume `X-Forwarded-For` is a trustworthy real IP** if the backend can be called directly or the gateway passes through client headers unmodified. Backends should trust only known reverse proxies; the gateway may need to **overwrite** sensitive client-supplied headers.

### 9.4. Methods, queries, and bodies

API Gateway can map query/path/header parameters, yet Spring Boot controllers must still parse and validate them. For DELETE/POST/PUT, **do not enable unbounded auto-retry** at the gateway when transaction outcomes are uncertain. Cap **max body size** at the instance/API level, and avoid proxying large files through the gateway when **OSS pre-signed uploads** with tight permissions/TTLs work better.

## 10. Two-hop TLS, Host/SNI, and certificates

### 10.1. Three common modes

```text
Mode A:
  Client --HTTPS--> Gateway --HTTP private VPC--> Backend

Mode B:
  Client --HTTPS--> Gateway --HTTPS private VPC--> Backend

Mode C (if product/policy supported):
  Client --HTTPS--> Gateway --mTLS private VPC--> Backend
```

Mode A may fit labs or private traffic under accepted risk, but **a private VPC does not equal end-to-end encryption**. For sensitive data or policies requiring encryption-in-transit, enable backend HTTPS/mTLS and manage certificates, trusted CAs, and rotation.

### 10.2. TLS failures from Host/SNI mismatch

Suppose backend Nginx holds a TLS cert for `orders.internal.example.com`, while the gateway targets backend IP `10.20.10.11:8443` and sends SNI or Host as `api.example.com`. Depending on client/gateway settings, the TLS handshake or HTTP virtual host routing can fail.

Remediation:

1. Issue the backend certificate with a **SAN** matching the proper private DNS name.
2. Configure **upstream host/SNI** using the gateway product's supported mechanism.
3. Ensure private DNS resolves to the corresponding backend IPs.
4. Keep certificate verification enabled; never use `curl -k`/`insecureSkipVerify` as a production workaround.
5. With mTLS, verify client certificate trust and rotation.

### 10.3. Public gateway-facing certificates

Cloud-native API Gateway integrates with **Alibaba Cloud Certificate Management Service** to bind custom HTTPS certificates to domains; never store certificate private keys in plaintext Git/IaC. Traditional gateways also have dedicated domain/certificate configurations. **Public client-facing** certificates are separate from **gateway → upstream backend** certificates, requiring rotation and testing on both hops.

## 11. Authentication, authorization, and API protection

### 11.1. Separating Cloud RAM from caller authorization

| Mechanism | Who uses it | Purpose |
|---|---|---|
| **Alibaba RAM** | DevOps/CI/CD/admins, service-linked roles | Who may create gateways, routes, grant integrations, view logs |
| **Client authentication** | Mobile/web/partner API callers | Who may call `GET /orders` or `POST /orders` |
| **Backend service auth** | Gateway or upstream workloads | Who may connect to and invoke the backend |
| **Database authorization** | Spring Boot service account | Which RDS/Tair tables the app may query/modify |

A RAM principal with `CreateRoute` **does not** automatically gain permission to read users' orders; conversely, a client holding a valid JWT **cannot** modify gateway route configs.

### 11.2. Traditional AppCode / AppKey / Signatures

Traditional API Gateway uses API Groups, API definitions, and **application authorization**. AppCode offers a simple calling mechanism where appropriate, but storing long-lived AppCodes in public frontends risks extraction. For APIs authenticating end users, consider JWT/OIDC or an appropriate backend identity mechanism. Never copy **AppCode header** instructions to Cloud-native API Gateway without checking the API/route auth model.

### 11.3. Cloud-native JWT/OIDC and Consumer Authentication

Cloud-native supports:

- **Global authentication** (e.g., JWT/OIDC/custom auth) for protected routes.
- **Consumer authentication** on HTTP/REST APIs/routes using API Key, JWT, or HMAC per policy.
- **Consumer authorization** binding consumers to APIs after enabling authentication.
- IP allowlists/denylists, rate limiting, and related policies.

**Configure a consumer authentication policy (17/06/2026)** docs warn: **after enabling consumer authentication, you must bind consumer authorization to the API**, otherwise the API becomes inaccessible. Hence a 403 right after enabling auth is not necessarily a backend SG block.

### 11.4. JWT does not equal object-level authorization

The gateway can verify `iss/aud/signature/exp` and pass claims to the backend per policy. Yet the backend must still verify:

```text
Caller sub=user-123
GET /v1/orders/1001

Backend must verify:
  Does order_id=1001 belong to user-123?
  Is account active and allowed to view it?
  Is tenant_id matched and not spoofed?
```

Checking token validity alone without verifying owner/tenant exposes the API to **Broken Object Level Authorization (BOLA/IDOR)**.

### 11.5. CORS is not authentication

Browser CORS policy controls whether browsers allow JavaScript from another origin to read responses. `Access-Control-Allow-Origin: *` or allowlists do not block `curl`/server-side clients. APIs need JWT/OIDC/HMAC/API keys, network restrictions, and rate limits tailored to client types. Avoid combining `Allow-Credentials=true` with wildcard origins on cookie-authenticated paths.

### 11.6. WAF, rate limiting, and IP access control

- WAF filters attack patterns at ingress when integrated.
- Rate limits cap QPS by route/client/IP/token depending on edition and policy.
- IP rules fit B2B allowlists or internal networks.
- Backends need **their own rate limiting/authorization** for risks hard to express at the gateway, like fraud or per-account quotas.
- Never bypass a failing gateway by exposing a public ECS IP directly as a "temporary workaround" when security posture forbids it.

## 12. Security groups and packet paths: verifying the network layer

### 12.1. Four-step TCP checklist

```mermaid
flowchart TD
    S["Gateway route selected"]
    DNS{"Resolve upstream DNS/IP?"}
    ROUTE{"Private route / SG / ACL allow?"}
    TCP{"Connect TCP target port?"}
    TLS{"TLS handshake / certificate if HTTPS?"}
    HTTP["Backend receives HTTP request"]
    S --> DNS
    DNS -- "Yes" --> ROUTE
    ROUTE -- "Yes" --> TCP
    TCP -- "Yes" --> TLS
    TLS -- "Yes" --> HTTP
```

If failures happen at DNS, routing, SG, port, or TLS, the Spring Boot backend **never received the application request**, so debugging controllers/repositories first is backwards.

### 12.2. Which layer needs configuration?

| Layer | Question | Tool/evidence |
|---|---|---|
| VPC/region | Are gateway and backend in the same VPC/region per model? | Instance IDs, vSwitch IDs |
| Subnet/route | Does gateway ENI/egress IP have a route to target CIDR? | VPC routes/NACLs, CEN if used |
| SG/ACL | Does port 8080/80/443 allow the right source? | ECS SG, CLB ACL, ACK SG |
| DNS | Does private hostname resolve properly? | Resolver logs, `nslookup/dig` from an authorized host |
| TCP listener | Is backend actually listening on right IP/port? | `ss -lnt` on ECS (test), health checks |
| HTTP Host/path | Does Nginx/ALB/controller receive right Host and prefix? | Backend access logs/traces |
| TLS/SNI | Do Cert/CA/hostname match? | TLS handshake logs, configured upstream TLS |
| Identity | Do gateway token/client authorizations pass? | Gateway auth logs, 401/403 |

### 12.3. Health checks differ from Debug API commands

**Traditional VPC authorization Test Connectivity** checks whether the gateway reaches the resource+port; **Cloud-native Service active health checks** probe backend nodes; **API debug requests** also verify routing/auth/HTTP semantics. **Connectivity can PASS while business requests FAIL** due to wrong Host headers, rewrites, JWT policies, or DB outages.

### 12.4. Do not troubleshoot by opening security holes

Never open public inbound 8080, disable SGs, turn off TLS validation, or attach `oss:*`/`AdministratorAccess` just to find bugs faster. Use a test host in the same VPC, narrow temporary SG rules, traces/request IDs, and logs; restore approved policies right after testing.

## 13. Minimal Spring Boot backend to verify routing

### 13.1. Routing verification controller

```java
// Spring Boot 3.x, Java 17+; health/demo endpoint for LAB only.
// Imports organized by IDE when added to project.
@RestController
@RequestMapping("/internal")
public class DiagnosticController {

    @GetMapping("/orders/{id}")
    public ResponseEntity<Map<String, Object>> getOrder(
            @PathVariable long id,
            @RequestHeader(value = "X-Request-Id", required = false)
            String requestId) {

        Map<String, Object> result = Map.of(
            "orderId", id,
            "status", "TEST_ONLY",
            "requestId", requestId == null ? "" : requestId,
            "source", "spring-boot-vpc-backend"
        );
        return ResponseEntity.ok(result);
    }
}
```

This is **not a production orders API**; it merely demonstrates a backend receiving a rewritten route. Never let clients dictate `tenantId`/`userId` via unverified forwarded headers. Production controllers need service authorization, DB transactions, validation, and error handling.

### 13.2. application.yml and Actuator readiness

```yaml
server:
  port: 8080
  # Trust forwarded headers ONLY when requests arrive from controlled proxies.
  forward-headers-strategy: framework

management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info
```

Depending on Actuator setup, health endpoints may be `/actuator/health/liveness` and `/actuator/health/readiness`. **Never publicly expose sensitive Actuator endpoints**, and never expose `env`, `beans`, or `heapdump` through API Gateway. If probes require auth, configure a probe identity or dedicated route rather than opening all of Actuator.

### 13.3. Readiness matters more than an open port

TCP port 8080 can be open while the app **cannot connect to RDS** or has an exhausted thread pool. Healthy backends must reflect serviceability cleanly: liveness should avoid DB checks to prevent restart storms, while readiness removes unserviceable instances. For CLB/Cloud-native, configure appropriate HTTP health checks.

### 13.4. Preserving request correlation across hops

```text
Client Request ID / traceparent
  -> API Gateway access log
  -> Spring Boot HTTP server span
  -> RDS query span / Tair query span
  -> response X-Request-Id
```

If the gateway generates a request ID, the backend should log it alongside the trace ID. **Never log raw Authorization/JWT headers**, and never treat untrusted client-supplied identity headers as authenticated.

## 14. ECS + internal CLB: designing and testing backend HA

### 14.1. Common Traditional diagram

```mermaid
flowchart LR
    CLIENT["Client public HTTPS"]
    GW["Traditional API Gateway"]
    VA["VPC Authorization<br/>CLB internal :80"]
    CLB["Internal CLB listener 80"]
    E1["ECS private A:8080"]
    E2["ECS private B:8080"]
    CLIENT --> GW --> VA --> CLB
    CLB --> E1
    CLB --> E2
```

### 14.2. Preparation sequence

1. Create two test ECS nodes in a **private VPC** running the same Spring Boot version on port 8080.
2. Verify `GET /actuator/health/readiness` internally from an authorized test ECS; check response.
3. Create an **internal CLB** (not public CLB) in the same VPC; listener 80 → backends 8080 with matching health check.
4. Configure CLB/SG until backends show **Healthy**.
5. Create a Traditional API Gateway VPC authorization pointing to **CLB instance ID + port 80**.
6. Allowlist gateway egress IPs in CLB ACL/ECS SG if required by policy.
7. Create an API routing external `/v1/orders/{id}` → backend `/internal/orders/{id}`.
8. Run canary/negative tests; stop one ECS node in the lab to verify CLB keeps routing to the healthy node.

### 14.3. Do not place HTTPS haphazardly

You can use `client HTTPS → gateway HTTPS termination → internal CLB HTTP → ECS` or **end-to-end TLS**. If the internal CLB/NGINX listener uses HTTPS, configure matching scheme/Host/SNI/certs on the API Gateway upstream. Decide based on security policy, latency, and operational complexity rather than skipping encryption automatically just because it is a private VPC.

### 14.4. CLB health checks and capacity

A CLB may report a backend Healthy while heavy queries still time out; those are two separate checks. Ensure:

- Proper readiness and health endpoints, not just TCP 8080.
- Minimum 2 instances if SLA requires, spread across AZs where supported.
- Autoscaling/capacity planning sized to **concurrent requests**, DB connection pools, and p99 latency.
- Graceful shutdown/deregistration prior to scale-in.
- Each upstream/gateway timeout budget stays within the client SLA.

## 15. Cloud-native + ACK: Pod reachability and service discovery

### 15.1. Illustrative Kubernetes Service

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
  namespace: commerce-test
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      containers:
        - name: app
          image: <trusted-registry>/orders:<immutable-tag>
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            initialDelaySeconds: 5
            periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: commerce-test
spec:
  type: ClusterIP
  selector:
    app: orders
  ports:
    - name: http
      port: 8080
      targetPort: 8080
```

**This is an illustrative Kubernetes manifest**, not ready to copy verbatim into a project. Replace image placeholders and add RBAC/ServiceAccount, resource limits, liveness probes, topologySpreadConstraints, PodDisruptionBudget, securityContext, and NetworkPolicy for real environments. Never deploy unapproved images.

### 15.2. How does the gateway obtain endpoints?

Cloud-native gateway registers an **ACK Service Source**, reads namespaces and Services, and syncs **Endpoints/Pod IPs**. Therefore:

- Namespace `commerce-test` and Service `orders` must exist.
- The gateway source must match the right ACK cluster/region/VPC.
- Pod network CIDR/SGs must allow the gateway data plane to reach port 8080.
- If the Service has no **ready endpoints** or a mismatched selector, the gateway finds no upstream.
- During rolling updates, gateway/service discovery must update endpoint lists promptly.
- With Service type `ClusterIP`, you do not necessarily need a public ALB/CLB.

### 15.3. When is an ALB/NLB needed?

**Application Load Balancer (ALB)** or **Network Load Balancer (NLB)** serve distinct roles in L7/L4 routing, network scaling, Kubernetes ingress, and service exposure. However, for **Cloud-native API Gateway → ACK** via service discovery, inserting an ALB solely for the gateway to call ACK adds **extra hops, cost, and health-check complexity**. Use ALB/NLB only for specific requirements or official integration models; do not equate them to **Traditional VPC Access Authorization** which uses ECS/internal CLB.

### 15.4. Routing and auth configuration for ACK

```text
Gateway Instance:
  Name: commerce-gw-test
  Region/VPC: same as ACK
  Network: Internet + Private (lab, if allowed)

Service Source:
  Type: ACK
  Cluster: commerce-ack-test

Service:
  Namespace: commerce-test
  Kubernetes Service: orders
  Port: 8080

HTTP API Route:
  Host: api.example.com
  Method: GET
  Client path: /v1/orders/{id}
  Upstream: orders:8080
  Rewrite: /internal/orders/{id}
  Auth: JWT/consumer policy (configured and bound)
```

Exact field names and rewrite options depend on the Console. Test route previews/Debug and inspect upstream URL logs; do not assume **Traditional** wildcard/path-parameter syntax matches Cloud-native HTTP routes.

## 16. Request flow from Internet to RDS: checking status at every hop

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as API Gateway
    participant U as Private ECS/ACK
    participant DB as RDS private
    C->>G: GET /v1/orders/1001 + JWT
    G->>G: TLS termination + auth + route
    G->>U: GET /internal/orders/1001
    U->>U: Object-level authorization
    U->>DB: SELECT order WHERE id=1001 and owner=caller
    DB-->>U: Authorized row
    U-->>G: 200 JSON + request ID
    G-->>C: 200 HTTPS response
```

**Never use the gateway as a database proxy.** The gateway calls HTTP backend services, and the backend connects to the **RDS private endpoint** with database credentials, transactions, and bound SQL parameters. Gateway JWT auth and SQL read filtering are two separate defensive layers.

### 16.1. What if the response is 401?

Gateway/client auth likely failed before routing—missing JWT, invalid signature, wrong audience, or expired token. Check gateway auth logs; **do not open SGs** to fix it.

### 16.2. What if the response is 502?

The gateway matched a route, but upstream connection or protocol/response failed. Investigate IP/port, SG, TLS/SNI, connection resets, backend crashes, or wrong Host/vhost.

### 16.3. What if the response is 504?

The gateway waited too long for upstream: connect timeout or request/read timeout (product-dependent), slow backend DB query, no healthy endpoints, or a retry storm. Check **gateway upstream timeout + backend p99 + RDS latency** and deadline budgets.

### 16.4. What if the response is 404?

Either the route failed to match at the gateway (Host/path/method), or it forwarded but the Spring Boot controller path didn't match. Use **gateway access logs (upstream status/request ID)** to distinguish the two.

## 17. Timeout budgets, retries, and transaction safety

### 17.1. Multi-layer timeouts

```mermaid
flowchart LR
    C["Client deadline"]
    G["Gateway route timeout"]
    U["Upstream HTTP service timeout"]
    DB["RDS query/transaction deadline"]
    C --> G --> U --> DB
```

Illustrative **design targets** for a `GET` API:

```text
Client timeout:             5.0 s
Gateway route timeout:      4.5 s
Backend work budget:        3.5 s
RDS statement timeout:      2.0 s
Connection/TLS overhead:    < 0.5 s (within headroom)
```

These numbers are **illustrative**, not product defaults or hard limits. Connect/read/write timeout limits vary by gateway type. If the gateway times out at 1 second while an RDS query takes 10 seconds, the client receives **504** while the backend keeps running and holding a DB connection. Manage **cancellation/deadline propagation** where frameworks/drivers support it.

### 17.2. Traditional and Cloud-native have different timeouts

- **Traditional Swagger HTTP-VPC extension:** docs specify 500–30,000 ms timeout, default 10,000 ms **for that extension**.
- **Traditional TCP connections:** distinguish **ConnectionTimeout, WriteTimeout, ReadTimeout**.
- **Cloud-native routes:** have **Timeout Policy** and route-level timeouts; 23/06/2026 docs state **0 or disabling the policy can cause the gateway to wait indefinitely** in that policy, so never set 0 when bounded latency is required.

Never infer from one gateway's UI that all gateway types share the same ms/s units and defaults.

### 17.3. Retries are dangerous for POST/PATCH

Cloud-native provides route-level **Retry Policies** on conditions like 5xx/connect-failure/reset. **26/08/2026** docs note that when disabled, **default retries=2** may still apply depending on route/settings; route creation docs also note default **2 retries**.

Dangerous scenario:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as Gateway
    participant A as Spring Boot
    participant DB as RDS
    C->>G: POST /v1/orders (Idempotency-Key=K1)
    G->>A: Forward POST
    A->>DB: COMMIT new order
    DB-->>A: COMMIT OK
    A--xG: Response timeout/reset
    G->>A: Automatic retry POST
    A->>DB: Retry K1
    DB-->>A: Same order result (idempotent)
    A-->>G: 200 order created
    G-->>C: 200
```

If the backend **lacks idempotency keys/unique constraints**, gateway retries can create **two orders**. For routes with side effects:

1. Verify the **effective retry policy**, not just the Enabled/Disabled toggle.
2. Set `Retry Times=0` on non-idempotent routes until a safe protocol is in place.
3. For POST/PUT retries, enforce **Idempotency-Key + RDS uniqueness/transactions** and check outcomes after timeouts.
4. Bound max attempts, per-try timeouts, backoff, and downstream concurrency.
5. Test "RDS commit succeeds but response lost" before production.

### 17.4. Rate limits + circuit breakers

API Gateway rate limits protect the entry point, while DBs/caches have separate limits; enforce **backend bulkheads/connection pool limits** so traffic never exceeds RDS capacity. On sustained upstream errors, circuit breakers/fallbacks must match business semantics: you may serve a cached catalog, **never fake a successful payment**.

## 18. Health checks, load balancing, canary, and rollouts

### 18.1. Health checks must match the model

| Backend | Healthy check | What to avoid |
|---|---|---|
| ECS direct | App readiness + OS/network | Single ECS as SPOF |
| Internal CLB → ECS | CLB listener/target health checks | TCP healthy while controller returns 500 |
| Cloud-native → ACK | Pod readiness/Endpoint updates + active checks | Gateway calling terminating Pods |
| Cloud-native → fixed IP | Gateway active health check | IP changes without updating Service |
| MSE Nacos | Discovery metadata + service health | Stale registry/registration |

Per Cloud-native **Services (02/06/2026)** docs, active health checks temporarily **remove unhealthy backend nodes from the load-balancing pool** and restore them upon recovery. Still, health status monitoring does not guarantee downstream dependencies are working properly at the business level.

### 18.2. Path- or weight-based canary

```text
Route: GET /v1/products/*
Upstream v1: 95%
Upstream v2:  5%

Observe:
  upstream 5xx/p99,
  RDS query and thread pool pressure,
  user/session consistency,
  rollback speed.
```

Cloud-native supports weight-based/content/tag-based routing per API/route. Canarying **read traffic** is generally safer than write traffic; for checkout/payment, account for consistency when a user hits both versions and ensure RDS schema compatibility.

### 18.3. Rolling updates on ACK

When Pods scale in or roll out:

1. Readiness turns false prior to stopping traffic.
2. Service endpoints/gateway discovery update.
3. Drain in-flight requests during the grace period.
4. Ensure gateway upstream idle timeout and app keep-alive align.
5. Watch for 503s/connection resets and restart behavior.

If the gateway uses **fixed Pod IPs** instead of service discovery, rolling updates break routes immediately when Pod IPs change. Always prefer ACK Service Source for ACK workloads.

### 18.4. Multi-AZ does not replace DR

Gateway nodes across multiple AZs, multi-AZ CLB/ALB targets, and multi-AZ ECS/ACK replicas improve regional HA. However, if a whole **region** fails, you need a dedicated multi-region gateway/DNS failover/replication/secrets/config plan with measured RTO/RPO. Never claim "two vSwitches in two AZs = survives total region loss."

## 19. Logging, tracing, and full request-path observability

### 19.1. Core metrics

| Metric / SLI | Layer | Why |
|---|---|---|
| Request QPS, concurrent requests | Gateway | Sizing and burst detection |
| Gateway `2xx/4xx/5xx` | Gateway | Client errors vs server errors |
| Upstream status code + response flags | Gateway ↔ backend | Pinpoint where 502/503 originated |
| Gateway total/request latency p50/p95/p99 | Gateway | Public SLO |
| Upstream connect latency/TTFB | Gateway ↔ backend | VPC/TLS issues or slow servers |
| Healthy endpoint count | CLB/Cloud-native Service | Track remaining backend nodes |
| JWT/Auth reject count | Gateway security | Token/config/abuse signals |
| Rate-limit 429 count | Gateway policy | Throttling vs capacity |
| ECS/ACK CPU, memory, worker threads | Backend | Process saturation |
| RDS QPS/slow SQL/connection count | Database | Backend bottlenecks |
| VPC/SG/CLB connection rejects | Networking | Blocked sources/ports |
| Access log bytes/retention | SLS | Cost/privacy |

### 19.2. Cloud-native logs and traces

Per **Observation and Analysis** and **Enable log delivery (21/09/2026)** docs:

- **Business Monitoring** and **Resource Monitoring** display gateway metrics.
- **Simple Log Service (SLS)** receives access logs when delivery is enabled.
- **Tracing Analysis/SkyWalking/ARMS** integrate distributed tracing.
- Metrics can be exported to monitoring systems per supported features.

**Cloud-native log shipping may incur no extra gateway fee, yet SLS still bills by usage.** Set proper retention, indexing, and sampling; never log bearer tokens or PII bodies.

### 19.3. Read `response_flags` instead of guessing error codes

2026 Cloud-native FAQ examples:

| HTTP | `response_flags` | Possible meaning |
|---|---|---|
| 429 | `RL` | Throttling rule |
| 502 | `UPE` | Upstream protocol error, e.g., duplicate `Transfer-Encoding` headers |
| 503 | `UH` | No healthy backend IPs |
| 503 | `UC` | Upstream closed connection during forwarding |
| 503 | `UF` / `URX` | Cannot connect to upstream or retry failure |
| 503 | `NC` | Service missing or route port mismatch |

If `response_flags` is empty and `upstream_host` is populated, **the backend itself likely returned the 5xx**; check Spring Boot/Nginx logs instead of blaming the gateway. Specific codes and semantics vary by gateway version; verify current FAQs.

### 19.4. A complete trace

```text
trace_id = trace-synthetic-a1

Gateway:
  route = GET /v1/orders/{id}
  upstream = 10.20.10.13:8080
  client_status = 504
  total_latency = 4501 ms

Spring Boot:
  X-Request-Id = synthetic-a1
  controller = GetOrder
  RDS query = 4200 ms (slow SQL)

Diagnosis:
  Not a VPC ACL error.
  Fix RDS query/index, budgets, and slow-call limits.
```

**This is a synthetic example**, not real gateway telemetry. If the backend lacks matching trace/request IDs, add instrumentation before concluding root causes.

## 20. CORS, DNS, domains, and private client access

### 20.1. Public API for mobile/web

```text
Public DNS:
  api.example.com -> gateway public endpoint (record per console)

TLS:
  Certificate Manager -> gateway domain binding

Route:
  Host api.example.com, /v1/* -> private backend

Backend:
  no EIP, private ECS/ACK, RDS private.
```

Never create a public DNS record pointing directly to a private ECS IP; public clients cannot route to RFC1918 addresses. Likewise, never assign a public IP to the backend just because VPC authorization isn't configured yet.

### 20.2. Internal-only API callers

- For **Cloud-native**, select **Private Network** when creating the gateway if serving private clients only.
- For **Traditional**, use the API group's **VPC-internal domain name** and corresponding VPC access settings; dedicated instances have documented VPC authorization constraints.
- For hybrid clients over **CEN/VPN/Express Connect**, verify private routing/DNS and supported gateway types; `curl` working from a VPN laptop does not prove every subnet routes cleanly.

### 20.3. Browsers behave differently from Postman/curl

Browsers send **CORS preflight OPTIONS** requests when required. If routes/methods/auth allow only GET/POST and block OPTIONS before the CORS policy runs, the frontend reports a "CORS error" even though `curl GET` returns 200. Ensure:

- Accurate allowed origins, methods, and headers (Authorization, Content-Type).
- Handle OPTIONS/preflight before policies demanding bearer tokens if required by the product flow.
- Never pair `Access-Control-Allow-Origin: *` with `Allow-Credentials: true` for cookies.
- Separate browser-layer CORS from TLS/DNS/firewall layers.

## 21. Verifying the VPC path: commands and evidence

### 21.1. Testing from an authorized ECS in the same VPC

```bash
# Run on an authorized TEST ECS inside the VPC, not an Internet laptop.
# Replace PRIVATE_IP with real test address, never run against production.
curl -v --connect-timeout 2 --max-time 5 \
  http://<PRIVATE_IP>:8080/actuator/health/readiness

# Test TCP port; illustrative command on Linux with nc.
nc -vz -w 2 <PRIVATE_IP> 8080

# If using private DNS:
nslookup orders.internal.example.test
```

These commands confirm **an ECS can reach the backend**, not yet that the gateway is permitted. Traditional also needs **VPC Authorization Test Connectivity**, and Cloud-native requires testing routes through the gateway itself.

### 21.2. Testing the public gateway route

```bash
# API published, domain/TLS and caller JWT configured.
# NEVER put real tokens in public notes or terminal history.
curl -i --connect-timeout 3 --max-time 8 \
  -H 'Accept: application/json' \
  -H 'Authorization: Bearer <TEST_JWT>' \
  -H 'X-Request-Id: lab-req-1001' \
  'https://api.example.com/v1/orders/1001'
```

If no real domain exists, use the **gateway-provided test/debug endpoint** and Host per Console rather than fabricating fake public DNS/TLS. `api.example.com` is illustrative, not a live endpoint to call.

### 21.3. Testing with Host headers when backend uses virtual hosts

```bash
# In TEST VPC only; use appropriate Host for HTTP backends.
curl -i \
  -H 'Host: orders.internal.example.test' \
  'http://<PRIVATE_IP>:8080/internal/orders/1001'
```

With HTTPS, never use `curl -k`. Use a private DNS name matching the certificate/SAN and a configured CA trust chain; never let test hostnames accidentally resolve to the public Internet.

### 21.4. Evidence to archive

- VPC ID, gateway instance ID/edition, backend resource ID/port, route ID.
- VPC authorization connectivity result or Cloud-native Service health state.
- Request ID, timestamp, gateway status/upstream status, backend app log trace.
- **Source-scoped** SG/ACL rules and negative access-denied test evidence.
- Private IP path, DNS resolution, and TLS certificate hostname match.
- Rollback owner, cost owner, and test environment details.

Never store sensitive data (real JWTs, DB passwords, AccessKeys) in lab reports or raw SLS headers.

## 22. Operational permissions, service-linked roles, and change management

### 22.1. Separating operators, deployers, and callers

| Role | Permissions to grant | Permissions to withhold |
|---|---|---|
| Platform admin | Create gateway instances/VPC integrations, review SGs/roles | Should not arbitrarily read PII across APIs |
| API developer | Create/test API routes within project scope | Should not open public CIDRs or disable WAF globally |
| CI/CD service role | Publish routes/versions with audit trail | Should not hold permanent root AccessKeys |
| Security reviewer | Read policies, logs, IAM; approve TLS/auth | Should not act as business data owner |
| API consumer | Token/key to call granted APIs | Cannot run CreateGateway or edit routes |
| Backend ECS/ACK service | RDS/Tair/OSS permissions needed for function | No cloud-wide admin access |

### 22.2. Cloud-native service-linked role

**`AliyunServiceRoleForNativeApiGw`** enables Cloud-native gateway to connect and read VPC/ACK/SLB/MSE integration details. Other roles cover FC, CloudFlow, or KMS per product. This is **cloud control-plane integration**, not client authentication. Grant the exact service-linked role per console guides; never attach `AdministratorAccess` to an ECS app just so the gateway can discover a Service.

### 22.3. Principle of least privilege at the network layer

- Gateway data plane should reach only designated backend ports.
- Backends have no public EIPs unless strictly required.
- Internal CLB ACLs/ECS SGs restrict to gateway source IPs.
- ACK NetworkPolicies/SGs/ServiceAccounts are verified against actual boundaries.
- RDS/Tair accept traffic from backends only, never Internet clients.
- Isolate dev/test/prod via separate accounts/VPCs/roles when strict isolation is needed.
- Enable ActionTrail and audit changes to gateway routes, domains, auth, SGs, and certificates.

### 22.4. Never broaden access without a rollback plan

A misconfigured route or global auth rule can break **all consumers simultaneously**. Retain previous config/route versions, canary rollouts, and 401/403/5xx metrics. When altering service-linked roles or SGs, assess blast radius across all services sharing the instance.

## 23. Capacity planning: QPS, connection concurrency, and database bottlenecks

### 23.1. QPS alone cannot size a gateway

Suppose a gateway receives 2,000 requests/s and the backend averages 200 ms per request:

```text
Little's law (approximate for steady state):
  Concurrent in-flight ≈ arrival_rate × response_time

  2,000 req/s × 0.2 s = 400 concurrent requests

If p99 latency jumps to 2 seconds, in-flight count
can surge sharply during bursts even at constant QPS.
```

Do not plug p99 directly into Little's Law to compute **averages**; the example illustrates how tail latency exhausts worker connections and queues. Sizing must account for **QPS, request/response bytes, concurrency, TLS overhead, backend p99, and downstream pools**.

### 23.2. Gateways need enough nodes; backends need enough replicas

Cloud-native **Create a gateway instance (25/08/2026)** docs warn that **single-node gateways carry no SLA**; production should select multi-node specs. Traditional dedicated instances also have spec caps on max requests/s, concurrent requests, and outbound bandwidth. Scale ECS/ACK backends to match reality; avoid adding gateway capacity when RDS is already out of connections.

### 23.3. A load test example

```text
Baseline:
  Gateway QPS = 1,000
  Gateway p99 = 180 ms
  Backend p99 = 130 ms
  RDS connections = 150 / max 500

Burst:
  Gateway QPS = 3,000
  Gateway p99 = 4,500 ms
  Backend p99 = 4,200 ms
  RDS connections = 500 / max 500

Diagnosis:
  Backend DB pool saturated before upgrading gateway.
```

These are **assumed numbers**, not benchmarks for any instance type. Run load tests in a sandbox; never direct stress traffic at production routes or shared RDS.

### 23.4. Large request bodies and uploads

Oversized bodies trigger 413/buffer limits at the gateway or backend, spiking memory and transfer costs. For uploading images/Excel files to OSS, consider **short-lived OSS signed uploads** or direct upload workflows with narrow permissions; the gateway issues **upload authorization** rather than proxying hundreds of MB unnecessarily.

## 24. Multi-VPC, hybrid cloud, and misconfiguration risks

### 24.1. Same VPC is the shortest path

```mermaid
flowchart LR
    G["Cloud-native API Gateway<br/>VPC A"]
    S["ACK/Backend<br/>VPC A"]
    G -->|"Same VPC, private"| S
```

The simplest path for Cloud-native is **gateway and service source in the same VPC/region**, with clear routes/SGs/Pod endpoints. If the backend is in another region, verify **product feature support** and design connectivity explicitly rather than assuming you can create a Service Source pointing to an arbitrary VPC.

### 24.2. Traditional conventional for multi-VPC backends

```mermaid
flowchart LR
    G["Traditional API Gateway<br/>Conventional dedicated"]
    A["VPC Access A<br/>ECS/internal CLB :80"]
    B["VPC Access B<br/>ECS/internal CLB :8080"]
    VA["Backend VPC A"]
    VB["Backend VPC B"]
    G --> A --> VA
    G --> B --> VB
```

**VPC-integrated dedicated vs conventional dedicated (25/08/2026)** docs note **conventional** suits backends across **multiple VPCs** via multiple VPC access authorizations, while **VPC-integrated** suits multiple backends inside **a single VPC**. Verify exact instance/region/feature details.

### 24.3. On-prem/backends over private hybrid links

If Spring Boot runs in an on-premises data center connected via **CEN/VPN Gateway/Express Connect**, a Traditional VPC-integrated gateway can be advantageous because its **private egress IP resides inside the VPC**; still ensure:

- Bidirectional routing to on-prem CIDRs with no CIDR overlap.
- Firewalls allow gateway egress, **return paths**, and ports.
- Private DNS for backend hosts, handling split-horizon resolution.
- Matching TLS/mTLS and certificate SANs.
- Hybrid link bandwidth, latency, retransmissions, and SLA.
- Monitoring route/VPN/BGP outages, not just API status.

### 24.4. VPC peering/CEN does not substitute for gateway feature support

Having network reachability between VPC A and VPC B over CEN **does not automatically** let the Cloud-native console attach an ACK/MSE source from VPC B as if it were same-VPC. **Product source integration constraints** and **network reachability** are two different problems. For fixed private endpoints in another VPC, confirm that routing to that endpoint is supported by topology and security reviews.

### 24.5. Partner B2B APIs

If consumers are partners over a private interconnect, you can combine private gateway access, VPN/CEN, and consumer authentication. However, **a private network does not authenticate partner identity**: still enforce JWT/mTLS/API keys/HMAC and backend tenant/authorization checks.

## 25. Costs: gateway instances, data processing, Internet, load balancers, and logs

### 25.1. Traditional and Cloud-native bill differently

| Category | Billing in 2026 docs | What to budget |
|---|---|---|
| **Traditional dedicated** | Instance specification fees + outbound Internet traffic | Size by QPS/concurrency, runtime, bandwidth |
| **Traditional serverless/shared** | API call charges + outbound Internet traffic | API calls, traffic, quotas, network |
| **Cloud-native dedicated** | Gateway instance fee + **data processing fee** + Internet traffic/CDT | Node spec, request+response bytes, public/private processing, logs |
| **Internal CLB** | SLB/CLB fees per model if deployed separately | Listeners/LCUs or matching edition/traffic |
| **ECS/ACK backend** | VM/Pod/node compute, storage, logs | Backend replicas, autoscaling |
| **SLS/ARMS** | Log ingestion/index/retention, tracing, metrics by tier | Avoid logging full bodies/PII |
| **VPC/NAT/CEN/transfer** | Topology-dependent | Cross-region, public egress, hybrid circuits |
| **RDS/Tair** | Database/cache instances & throughput | Query amplification from retries/canary |

### 25.2. Private network does not mean zero cost

When creating a Cloud-native instance, selecting **Private Network** can avoid **public Internet traffic fees** when clients call only private ingress. However, **Cloud-native Billing Overview (18/06/2026)** docs still list **data processing charges** for gateway traffic, including **VPC/private** traffic. Hence:

```text
No public Internet traffic charge
    !=
No gateway data processing fee
    !=
No instance fee.
```

Never take "private traffic has no traffic fees" to mean all VPC gateway requests are free.

### 25.3. Quick calculation of processing volume

Suppose:

```text
API request rate:                1,000 requests/s
Average HTTP request body:       1 KiB
Average HTTP response body:      4 KiB
Combined payload:                5 KiB/request

Payload throughput:
  1,000 × 5 KiB/s ≈ 4.88 MiB/s.

30 days at constant load:
  4.88 MiB/s × 2,592,000 s
  ≈ 12.07 TiB of payload.
```

This is **not an exact billing figure**: headers, TLS/network overhead, payload compression, retries, fan-out, cache hits, spikes, response streaming, and billing increments apply. Still, the math shows **data processing volume** can be substantial with large JSON responses.

### 25.4. Cost of an extra hop

If the architecture looks like:

```text
Cloud-native Gateway -> internal ALB -> internal CLB -> ECS -> RDS
```

extra hops add latency, health-check overhead, and fees. Keep ALB/CLB only when specific **L7 path routing, load balancing, central ingress, or boundary** needs exceed what Cloud-native service discovery handles. Conversely, with Traditional conventional, an **internal CLB in front of multiple ECS instances** is the proper HA pattern giving VPC authorization a single stable resource.

### 25.5. Operational costs and cleanup

- Cloud-native pay-as-you-go may **round up by the hour** per docs, so forgotten test instances keep billing.
- Monitor gateway data processing, SLS access logs, and public CDT traffic separately.
- After labs, delete **test routes, service sources, test gateway instances, and test CLBs**, strictly scoped to lab resources after confirming no active clients.
- Deleting shared service-linked roles/policies can break other integrations; **never delete account-wide IAM system roles** just because a lab ended.
- Apply cost tagging, owners, budget alerts, and watch bills after canary/retry changes.

## 26. Diagnostic runbook: from gateway to VPC backend

### 26.1. Cause and remediation matrix

| Symptom | Likely cause | Primary investigation |
|---|---|---|
| Client cannot resolve API domain | Wrong DNS record, private/public domain confusion | DNS, CNAME/A record per Console |
| TLS handshake fails on public domain | Expired cert/SAN mismatch/SNI | Certificate Management + gateway domain |
| 401 at gateway | Missing/invalid JWT, API key, AppCode, HMAC | Auth policy, token issuer/audience/clock |
| 403 after enabling consumer auth | Forgot to bind consumer authorization or IP ACL | Global vs route policy, consumer binding |
| 404 on single endpoint only | Host/path/method mismatch, route priority, rewrite | Gateway route match logs and Spring paths |
| 405 | Method not routed or WAF rule, gateway-dependent | Route/WAF access logs |
| 413 | Gateway connection/body buffer or backend limit | `response_flags` and `upstream_host` |
| 429 | Rate limiting | `response_flags=RL` and quota config |
| 502 | Protocol error, TLS issue, or backend 502 | `UPE`, upstream host/headers/TLS |
| 503 `UH` | No healthy upstream | Readiness/health, ACK endpoint list |
| 503 `UC` | Upstream closed connection | Idle timeout mismatch / app restarts |
| 503 `UF`/`URX` | Gateway cannot reach IP/port | SG, vSwitch routes, backend listener |
| 503 `NC` | Service missing or wrong route port | Service/port mapping/re-sync |
| 504 | Upstream timeout/read/connect delay | Gateway timeout, backend p99, slow RDS SQL |
| Traditional VPC authorization connectivity FAIL | Wrong resource ID/port, SG/ACL block, instance limits | VPC authorization, egress IPs, test version |
| ACK backend vanishes after rollout | Pod IP changed, discovery error, bad selector | Service Source/Endpoints readiness |
| Direct fixed-IP service fails after autoscale | Backend private IP rotated, fixed endpoint stale | Update Service or switch to DNS/discovery |
| Mixed HTTP/HTTPS fails | Wrong upstream protocol, SNI/SAN/trust store | Gateway service upstream TLS rules |
| HTTP API works, browser gets CORS error | Preflight OPTIONS/allowed origin/header | Browser devtools, gateway CORS rules |
| Backend emits wrong HTTP redirect URL | Proxy not trusted, wrong `X-Forwarded-Proto` | Forwarded headers strategy, TLS termination |
| Slow only through gateway | Extra hop, retries, rate limit, logs, TLS | Per-hop traces and latency budgets |
| API 200 yet user views wrong tenant | Backend BOLA/IDOR | Authorization code/data checks |
| Sharp cost increase | Excess retries, public egress, verbose SLS logging | Billing, route retry configs, data volume |

### 26.2. Investigation tree

```mermaid
flowchart TD
    START["Request failed"]
    DNS{"DNS/TLS client ↔ gateway OK?"}
    AUTH{"Gateway authentication OK?"}
    MATCH{"Route Host/path/method match?"}
    BACK{"Gateway can reach upstream IP:port?"}
    APP{"Backend HTTP/controller healthy?"}
    DB{"Backend dependencies RDS/Tair healthy?"}
    DONE["Correlate trace and fix exact layer"]
    START --> DNS
    DNS -- "No" --> D1["DNS/cert/public-private ingress"]
    DNS -- "Yes" --> AUTH
    AUTH -- "No" --> D2["JWT/AppCode/consumer auth/IP policy"]
    AUTH -- "Yes" --> MATCH
    MATCH -- "No" --> D3["Route method/path/host/rewrite"]
    MATCH -- "Yes" --> BACK
    BACK -- "No" --> D4["VPC auth/SG/ACL/DNS/port/TLS"]
    BACK -- "Yes" --> APP
    APP -- "No" --> D5["Pod/ECS readiness/app routing"]
    APP -- "Yes" --> DB
    DB -- "No" --> D6["RDS query/connections/Tair"]
    DB -- "Yes" --> DONE
```

### 26.3. When Traditional VPC connectivity test fails

1. Verify **VPC Access Name, VPC ID, ECS/internal CLB resource ID/private IP, and port**.
2. Check whether the API Gateway instance version supports connectivity testing: docs cite **3.5.3.791+**.
3. Per VPC connectivity docs (18/06/2026), tests can fail if the instance has an interfering **access control policy**; evaluate in lab and **never arbitrarily remove production policies**.
4. Confirm SG/CLB ACLs allow **gateway egress IPs** from the right instance/region.
5. Check internal CLB listeners and ECS health.
6. If connectivity succeeds yet requests fail, inspect **Host/path/auth/TLS/backend code**.

### 26.4. When Cloud-native routes return 503

1. Open **SLS access logs** to inspect `response_flags`, `upstream_host`, and upstream cluster.
2. For `UH`: verify backend **healthy endpoints** on the Service; ACK selectors, readiness, Pod count.
3. For `UF/URX`: inspect backend SGs, Pod IP/port, routes/TLS; FAQ notes SGs are a frequent culprit.
4. For `NC`: verify the service still exists and the **selected fixed port** did not change after a service update.
5. For `UC`: compare backend idle timeout against `UpstreamIdleTimeout`; the app may close pooled connections before the gateway.
6. If the backend itself returned 503, inspect Spring Boot/RDS/RabbitMQ/other dependencies, not just gateway nodes.

### 26.5. When 504 spikes after peak hours

1. Check effective route timeouts (including defaults/0), retries, and upstream attempt counts.
2. Measure p99 at gateway and Spring Boot, pool concurrency, and thread starvation.
3. Inspect RDS CPU/slow queries, connections, Tair latency, and outbound HTTP calls.
4. Separate VPC connection timeouts from backend processing timeouts using traces.
5. If increasing timeouts only keeps more connections alive longer without fixing DB bottlenecks, optimize queries/scale workloads first.
6. Never enable infinite retries or zero timeouts on checkout APIs.

### 26.6. When auth fails after a release

1. Verify JWT issuer, audience, signing keys/JWKS, and clock skew.
2. Distinguish **global authentication** from **consumer auth+authorization**.
3. Check whether tokens pass through the gateway or the backend expects different principal claims.
4. Run negative tests: missing token, expired token, wrong tenant, mismatched scope.
5. Never disable global auth across the gateway to fix a single 403 route; roll back the narrow policy/version.

### 26.7. When a backend is unexpectedly exposed publicly

This is a **security incident** breaking the private-only design:

- Inspect changed EIPs/public SLBs/listeners and SGs/routing.
- Narrow ingress immediately per approved runbooks, rather than merely changing hostnames.
- Check access logs/ActionTrail to pinpoint when exposure began and what traffic arrived.
- Determine whether direct callers bypassed JWT/WAF/rate limits.
- Fix IaC/policy guardrails and re-test from **outside the VPC** to confirm private endpoints are unreachable.

## 27. Hands-on lab: connecting API Gateway to a VPC backend

### 27.1. Objectives and boundaries

Build a **Spring Boot test endpoint** on private ECS or ACK. Choose **one of two tracks**:

- **Track A – Traditional:** API Gateway → VPC Authorization → internal CLB → ECS.
- **Track B – Cloud-native:** VPC-attached Gateway → ACK Service Source → Service → HTTP Route → Pods.

Learners may complete **one real deployment track** and document/compare the other. No need to buy both gateway types if budget forbids. Operate strictly within an **authorized sandbox account/VPC**, avoiding production gateways or databases.

### 27.2. Prerequisites

| Resource | Requirement | Guardrail |
|---|---|---|
| Alibaba account/region | Gateway + ECS/ACK supported in region | Budget/tags/test resource group |
| VPC/vSwitch | Non-overlapping CIDR, at least one backend subnet | Do not touch production SGs |
| Backend | Private Spring Boot port 8080, health endpoint | No public EIP |
| Track A | Internal CLB listener 80 → 2 ECS:8080 | Internal CLB only |
| Track B | ACK namespace, Deployment, ClusterIP Service | Pod/Node SG allows gateway source |
| API auth | Test JWT or AppCode per product | No real secrets in docs |
| TLS | Test domain/certificate or Console Debug | Do not disable validation |
| Observability | Gateway access logs, backend logs, request ID | Mask PII/tokens |
| Cleanup | Checklist and owner | Never delete shared service-linked roles |

### 27.3. Fixture endpoint and internal check

Backend exposes `GET /internal/orders/1001` returning JSON:

```json
{
  "orderId": 1001,
  "status": "TEST_ONLY",
  "requestId": "lab-req-1001",
  "source": "spring-boot-vpc-backend"
}
```

Before configuring the gateway, verify the endpoint and health check from an **authorized ECS inside the VPC**. **The lab requires no real RDS connection** for positive routing; return mock JSON to avoid load and data risks.

### 27.4. Track A – Traditional VPC Authorization

1. Provision **two private ECS instances** running the Spring Boot demo on port 8080.
2. Create an **internal CLB** listening on 80 targeting ECS:8080 with passing health checks.
3. In Traditional API Gateway, create a VPC Access Authorization using VPC/CLB ID/port 80.
4. Ensure CLB ACL/ECS SG allows gateway egress source/port cleanly, **never** opening `0.0.0.0/0`.
5. Run VPC **Test Connectivity**; if unsupported by version, note the limitation and debug per docs without skipping verification.
6. Create API group, API `GET /v1/orders/{id}`, `HTTP-VPC` backend mapped to `/internal/orders/{id}`.
7. Configure appropriate caller auth and deploy to the test stage.
8. Send requests via gateway debug/domain; record request ID, status, and latency.
9. Stop one ECS in the sandbox; verify CLB continues routing to the healthy node.
10. Test a wrong port or wrong VPC access name in the sandbox to observe the failure, then roll back.

**Expected:** public clients cannot reach private ECS IPs directly; the gateway reaches the backend via private CLB, and losing one ECS leaves healthy endpoints serving.

### 27.5. Track B – Cloud-native Gateway to ACK

1. Create/prepare a test ACK cluster in the right VPC/region and namespace `commerce-test`.
2. Deploy `orders` with 2 replicas and a ClusterIP Service on port 8080 with readiness probes.
3. Create a Cloud-native API Gateway instance in the **same VPC/region**, choosing the right network type and multiple nodes if SLA requires.
4. Approve service-linked role `AliyunServiceRoleForNativeApiGw`.
5. Under **Service → Source**, add the ACK cluster and verify source status.
6. Create a Service linked to Kubernetes Service `orders` on port 8080.
7. Create an HTTP API and route `GET /v1/orders/{id}` → backend Service, rewriting to the proper internal path.
8. Verify node SG/Pod networking allows gateway access to **Pod IP:8080**.
9. Configure JWT or consumer auth; if using consumer auth, bind consumer authorization to the API.
10. Debug the route, send requests via the gateway domain, and inspect SLS/ARMS/backend logs.
11. Scale Deployment from 2 to 3 and back to 2; observe endpoint discovery/health updates.
12. Simulate a 5% v2 canary route, measure p95/5xx, and roll back immediately if SLOs breach.

**Expected:** no public IP on Pods or public LoadBalancer Service needed; gateway service discovery syncs endpoints and routes are properly scoped and secured.

### 27.6. Mandatory test cases

| ID | Test | Expected |
|---|---|---|
| T01 | Private backend curl from authorized ECS in VPC | 200 / healthy |
| T02 | Public client calls **private backend IP** directly | Connection fails |
| T03 | Public/private gateway calls right path with auth | 200 and expected JSON |
| T04 | Client omits JWT/AppCode per enabled auth | 401/403, backend receives no request |
| T05 | Caller token has wrong tenant or scope | 403/404 per policy, no data leaked |
| T06 | Wrong route Host | Gateway 404/route miss, no wrong API hit |
| T07 | Wrong backend port/deny SG in sandbox | Gateway connection failure, upstream flag logged |
| T08 | Wrong upstream path/Host | 404/vhost mismatch even though connectivity passes |
| T09 | Backend Pod/ECS dies | Unhealthy removed, surviving backend serves |
| T10 | Deliberate slow backend | Bounded timeout, 504 or matching error |
| T11 | POST commits then times out | Idempotency key prevents duplicate on retry |
| T12 | 5% v2 canary | Route weights/metrics clear, rollback works |
| T13 | Browser CORS preflight | Allowed origin passes, disallowed origin denied |
| T14 | TLS certificate wrong hostname | Clear failure, validation stays enabled |
| T15 | SLS logs and traces | Client request ID matches gateway/upstream |
| T16 | Cost cleanup | No test gateway/CLB/ECS left billing past window |

Run negative tests strictly on **isolated sandbox resources**; never intentionally trigger 504s or block SGs on production workloads.

### 27.7. Lab report template

```text
Project / Owner:
Region / VPC ID / vSwitch:
Gateway product type and edition:
Gateway instance ID + network type:
Client-facing domain and TLS:
Backend type (ECS/internal CLB/ACK Service):
Backend private IP/port or Service discovery:
Security group/CLB ACL scoped rules:
Traditional VPC Authorization name (if relevant):
Cloud-native Service Source/Service/Route IDs (if relevant):
Frontend Host/path/method:
Backend path/host/port:
Authentication and negative tests:
Connectivity test / Service health evidence:
HTTP status, total p95/p99, upstream p95/p99:
Request ID/tracing evidence:
Retry policy and POST idempotency:
Health/failover and canary rollback:
Budget/cost summary:
Cleanup confirmation and role/secret treatment:
```

### 27.8. Grading rubric

The lab passes when learners:

1. Accurately diagram **both directions: client → gateway and gateway → VPC backend**.
2. Choose the right resource model for **Traditional vs Cloud-native**.
3. Prove the backend has **no public exposure** and the gateway routes via a private path.
4. Configure **proper Host/path/port/TLS/auth** and handle 401/403/404/502/503/504 with evidence.
5. Demonstrate HA/health checks, retry/idempotency, and logs/traces.
6. Document **rollback, resource cleanup, least privilege, and cost models**.

Providing only a screenshot of a 200 response via gateway while ECS also has a public IP or lacking auth/SG tests **fails private backend architecture requirements**.

## 28. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| "API Gateway sits outside the VPC, so it cannot reach private backends." | Traditional provides **VPC Access Authorization** and Cloud-native attaches to VPCs, depending on product integration. |
| "Backend in VPC means all API clients must be inside the VPC." | Ingress can be public HTTPS while the backend stays private. |
| "Enabling private ingress automatically lets the gateway call any ECS in the VPC." | Client-facing private access and backend reachability are two separate directions. |
| "Both Traditional and Cloud-native have VPC Authorization menus." | Traditional conventional uses VPC Authorization; Cloud-native uses Service/Service Source/Route. |
| "VPC-integrated dedicated is another name for Cloud-native API Gateway." | They are two distinct products and resource models. |
| "Traditional VPC Authorization opens the whole VPC on all ports." | It authorizes a specific **resource + port**; SGs/ACLs are still required. |
| "Authorizing CLB listener 80 automatically covers port 443." | Port scopes are independent; authorizations/listeners must match. |
| "Traditional VPC backends directly support every SLB type." | Traditional VPC Authorization docs specify **ECS and internal CLB** only for that mechanism. |
| "A public CLB still counts as a VPC-type private backend." | Traditional supports **internal CLB only** for this VPC access mode. |
| "Pointing directly to one ECS gives sufficient HA." | Single ECS is a SPOF; internal CLB + replicas enable health/failover. |
| "Cloud-native always needs an internal CLB between gateway and ACK." | Gateway can route straight to **Pod IPs** via ACK discovery. |
| "Having an ACK ClusterIP Service guarantees the gateway can reach it." | Also requires Service Source, Pod/Node SGs, NetworkPolicies, ready endpoints, and ports. |
| "Cloud-native can attach ACK from any VPC just using CEN." | Service Source integration enforces same-VPC/region constraints; networking and product support are distinct layers. |
| "Fixed ECS/Pod IPs are automatically updated via discovery." | Fixed endpoints do **not** auto-update on IP rotation; use ACK/Nacos/DNS as appropriate. |
| "A gateway in a VPC makes every request free." | Instance fees and **data processing fees** can still apply to private traffic. |
| "Private VPC means TLS isn't needed." | VPC provides network isolation, not automatic end-to-end encryption. |
| "The public TLS certificate also secures gateway → backend." | Backend HTTPS/mTLS needs separate configuration and Host/SNI/cert verification. |
| "Changing the `Host` header creates a DNS record." | Host is only an HTTP routing header; DNS/certs are configured separately. |
| "Client-controlled `X-Forwarded-For` is always the real IP." | Trust known proxy chains only; ignore spoofed headers. |
| "Valid gateway JWT means user can view any order." | Backend must still guard against **BOLA/IDOR** via object ownership/tenant checks. |
| "A RAM role creating gateways can call business APIs." | Cloud control-plane IAM differs from client authentication. |
| "Turning on Consumer Authentication makes the API immediately usable." | You must **bind consumer authorization** per Cloud-native docs. |
| "CORS protects APIs from curl/server-side callers." | CORS is a browser policy, not a replacement for auth/ACLs. |
| "An API debug 200 proves the backend is private-only." | Must run negative direct-public-access tests and inspect EIPs/SGs. |
| "VPC Test Connectivity PASS guarantees the app returns valid JSON." | It only checks network reachability; Host/path/auth/schema/DB still matter. |
| "A 404 always means the gateway didn't find a route." | The route may match while Spring Boot returns 404 after path rewriting. |
| "All 5xx errors are gateway bugs." | Backends can return 502/503; inspect `response_flags`/`upstream_host`. |
| "503 means the backend returned HTTP 503." | `UH/UF/NC/UC` can originate from routing/health/network layers. |
| "Disabling SGs is a fast, safe fix for 502." | Opens vulnerabilities; fix exact source CIDRs and ports instead. |
| "Gateway 504 just needs a bigger timeout." | DB pools may be saturated; longer timeouts pile up more stuck connections. |
| "Setting timeout=0 disables timeouts to make things faster." | Can cause indefinite waits; keep bounded deadlines. |
| "Disabling the retry policy guarantees zero retries." | Cloud-native has **default retries** on some routes/policies; verify effective config. |
| "Retrying POST automatically on 504 is safe." | Backend may have already committed; requires idempotency/outcome checks. |
| "Increasing gateway QPS fixes exhausted RDS connections." | Backend/RDS remains the bottleneck; measure per hop. |
| "Gateway Healthy means backend business logic is healthy." | Health probes may not test RDS readiness or business paths. |
| "Pod Running means the Service has healthy endpoints." | Readiness probes, selectors, or Pod networking can still fail. |
| "5% canary automatically prevents duplicate writes." | Requires data schema compatibility, idempotency, and routing strategy. |
| "Two AZ vSwitches equal full-region disaster recovery." | Multi-AZ boosts HA, not cross-region DR. |
| "Gateway SLS log shipping is 100% free." | SLS still bills ingestion/storage/indexing even if gateway forwarding adds no fee. |
| "Logging full JWTs makes debugging faster." | Leaks credentials/PII; use request IDs and masked claims. |
| "Private DNS resolves from my laptop, so it works from the gateway." | DNS resolvers/split horizon and network contexts differ. |
| "Seeing `api.example.com` means it's a live test hostname to call." | Illustrative domain only; use your real configured domain/debug endpoint. |
| "Expose backend RDS directly through API Gateway as a DB proxy." | Gateway calls **HTTP services**; backends connect to private RDS and enforce permissions. |
| "Deleting service-linked roles after a lab is always safe." | Roles may serve other gateway integrations in the account. |
| "Editing production API routes needs no rollback since it's just networking." | Route/auth changes carry broad blast radius; require review/canary/rollback. |

## 29. Review questions

1. Contrast **client → API Gateway** vs **API Gateway → VPC backend** regarding endpoints, ports, auth, and TLS.
2. How can you expose a public HTTPS API while the ECS backend has no EIP?
3. Which VPC backend types does Traditional API Gateway support in **VPC Access Authorization**?
4. Why does Traditional VPC Access authorize specific resources/ports rather than the entire VPC?
5. Outline the flow **VPC Authorization → API Group → HTTP-VPC API → Debug**.
6. Why does Traditional use **internal CLB** only for VPC-type CLB backends per documentation?
7. Compare direct ECS access vs internal CLB in front of two ECS nodes regarding HA and health checks.
8. How does Traditional VPC-integrated dedicated differ from conventional dedicated in source egress IP and per-resource authorization?
9. When is conventional dedicated better suited than VPC-integrated across multiple VPCs?
10. Why isn't VPC-integrated dedicated suitable for every DataWorks Data Service integration?
11. What backend VPC/region requirements does Cloud-native API Gateway enforce per docs?
12. What are the distinct roles of Service Source, Service, Route, and HTTP/REST API in Cloud-native?
13. How do ACK/Nacos service sources differ from fixed IP/DNS services in discovery and updates?
14. Why can the gateway call Pod IPs directly, yet a ClusterIP Service still fail if security groups block traffic?
15. List the prerequisites for **Cloud-native → ACK Service → Pod 8080**.
16. When should ALB/NLB be added to a Cloud-native architecture, and when not?
17. Why is entering a public CLB into Traditional VPC authorization invalid?
18. Backend listens on 8080 while gateway authorizes port 80: how should listener mapping be set up?
19. Distinguish Host header, DNS record, and TLS SNI.
20. A backend certificate is valid only for `orders.internal.example.com` while the gateway targets a private IP: what must be configured?
21. Does client-facing TLS on the gateway automatically ensure TLS to the backend?
22. When do you select Internet, Private, or Public+Private network types in Cloud-native?
23. Why must RAM policies, consumer authentication, and backend authorization stay separate?
24. Can Traditional AppCode fully replace JWT/OIDC user identity in all scenarios?
25. After enabling Cloud-native consumer authentication, what additional step lets clients call the API?
26. Why can't CORS replace JWT or API keys?
27. If user A calls `/orders/{id}` belonging to B with a valid JWT, what must the backend do?
28. Why must the gateway overwrite or validate `X-Forwarded-For` from untrusted clients?
29. Write a route mapping frontend `/v1/orders/{id}` to backend `/internal/orders/{id}`.
30. In Traditional Swagger `HTTP-VPC` backends, what does `vpcAccessName` signify?
31. What does Traditional VPC Connectivity Test verify and what does it **not** verify?
32. On a 401 right at the gateway, why shouldn't you inspect SGs first?
33. Distinguish gateway-level 404 from backend-level 404 using logs/traces.
34. If Cloud-native logs show `response_flags=UH`, list three potential causes.
35. On `UF` or `URX`, what must be checked across VPC networking and Pod ports?
36. If `UC` appears after deployment, how do you inspect idle timeouts and keep-alive connections?
37. If `UPE` appears with HTTP 502, which protocol/header issues should be checked first?
38. Why can a 4s gateway route timeout paired with a 10s backend RDS query overload the API?
39. In Cloud-native Retry Policy, does disabling the policy guarantee zero retries?
40. On POST order commit followed by 504, how do idempotency keys solve it via transactions/unique constraints?
41. When should circuit breakers/rate limits run at the gateway, and why do apps still need bulkheads?
42. Estimate request concurrency for 2,000 QPS with 200 ms mean response time.
43. Why can a multi-node gateway still fail if backend RDS hits max connections?
44. During ACK rollouts, how must readiness, endpoints, and Pod termination coordinate?
45. How does a 5% v2 canary impact route weights and downstream business consistency?
46. Why can Cloud-native **Private Network** avoid public traffic fees yet still incur gateway data processing fees?
47. Estimate 30-day payload volume at 1,000 req/s with 1 KiB requests and 4 KiB responses.
48. What cost and privacy factors apply to Cloud-native SLS log shipping?
49. How does multi-VPC/private hybrid connectivity differ from Cloud-native ACK service-source feature support?
50. If a private backend ECS accidentally gets a public EIP, what happens to a gateway-only authentication model?
51. Design positive/negative auth tests for JWT and consumer authorization.
52. Why must even read-only `/actuator/health/readiness` exposure be restricted?
53. When TCP health checks pass yet 503s spike, what should you check in the app and database?
54. Draft a runbook for 503 `NC` after a Kubernetes Service changes ports.
55. Which metrics tell you whether increasing timeouts actually solves 504s?
56. What does it mean if public-domain route tests and direct private backend tests yield different results?
57. How do you verify a backend isn't publicly exposed without breaking production SGs?
58. Why document service-linked roles, vSwitch IDs, and backend ports in lab reports?
59. When rolling back an auth/route change causing widespread 403s, what scope should you roll back?
60. Write a go/no-go production checklist covering connectivity, TLS, JWT, quotas, RDS capacity, observability, and billing.

## 30. Official references

The pages below were cross-checked in the **Alibaba Cloud Documentation Center** in **November 2026**, prioritizing 2026 Traditional/Cloud-native updates. Pages under **traditional-api-gateway** must not be assumed to apply to **cloud-native-api-gateway** unless confirmed in the corresponding page.

### Traditional API Gateway and private VPC backends

- [Traditional — Use a resource in a VPC as the backend service of an API](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/user-guide/use-a-resource-in-a-vpc-as-the-backend-service-of-an-api-operation)
- [Traditional — VPC authorization connectivity test](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/user-guide/test-the-network-connectivity-of-a-vpc-access-authorization)
- [Traditional — Create an API with a VPC backend](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/getting-started/create-an-api-operation-with-a-resource-in-a-vpc-as-the-backend-service)
- [Traditional — Access API Gateway from a VPC](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/user-guide/access-api-gateway-over-a-vpc)
- [Traditional — VPC-based API calls](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/user-guide/call-apis-over-private-networks/)
- [Traditional — VPC-integrated dedicated instance](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/product-overview/vpc-integrated-exclusive-instance)
- [Traditional — Swagger import extension with HTTP-VPC backend](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/user-guide/import-api-gateway-extensions-based-on-swagger)
- [Traditional — TCP connection/read/write timeout configuration](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/user-guide/tcp-connection-timeout-configuration)
- [Traditional — Billing overview](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/product-overview/billing-overview)
- [Traditional — Dedicated instance specifications/billing](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/product-overview/dedicated-instance)

### Cloud-native API Gateway: instances, service discovery, and routes

- [Cloud-native — Create a gateway instance (VPC/vSwitch, network type)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/create-gateway)
- [Cloud-native — Expose an ACK application through an HTTP API](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/getting-started/configure-gateway-routing-to-implement-microservices-to-provide-external-services)
- [Cloud-native — Manage service sources (ACK, MSE Nacos)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/create-service-source)
- [Cloud-native — Services, endpoints and health checks](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/service/)
- [Cloud-native — Create routing rules](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/create-route-1)
- [Cloud-native — Manage operations and backend services](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/interface-management)
- [Cloud-native — REST API creation and consumer authentication](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/create-an-api-and-add-an-operation)
- [Cloud-native — Service-linked roles](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/security-and-compliance/service-linked-role)
- [Cloud-native — FAQ: 401/403/413/429/502/503 and ACK Pod access](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/support/faq)

### Cloud-native: security, resilience, observability, and cost

- [Cloud-native — Configure JWT authentication](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-jwt-authentication)
- [Cloud-native — Configure consumer authentication and authorization](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-consumer-authentication)
- [Cloud-native — Configure route authentication](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-an-authentication-policy-2)
- [Cloud-native — CORS policy](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-a-cross-domain-resource-sharing-policy)
- [Cloud-native — Timeout policy](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-timeout-policy)
- [Cloud-native — Retry policy](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-retry-policy)
- [Cloud-native — Observation and analysis](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/observation-analysis/)
- [Cloud-native — SLS access log delivery](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/enable-gateway-log-delivery)
- [Cloud-native — Billing overview (instance, data processing, Internet)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/product-overview/billing-overview)

### Related to VPC, backends, and application security

- [Alibaba Cloud — Virtual Private Cloud documentation](https://www.alibabacloud.com/help/en/vpc/)
- [Alibaba Cloud — Elastic Compute Service documentation](https://www.alibabacloud.com/help/en/ecs/)
- [Alibaba Cloud — Container Service for Kubernetes documentation](https://www.alibabacloud.com/help/en/ack/)
- [Spring Boot — Web and servlet application reference](https://docs.spring.io/spring-boot/reference/web/servlet.html)
- [Spring Boot — Actuator endpoints and health probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [OWASP API Security Top 10](https://owasp.org/API-Security/)

**Verification date:** 29/11/2026. Key milestones: Traditional VPC backend **08/06/2026**, VPC Authorization Connectivity Test **18/06/2026**, Traditional VPC-integrated dedicated **25/08/2026**; Cloud-native Gateway creation **25/08/2026**, Cloud-native ACK tutorial **26/08/2026**, service source docs **21/09/2026**, timeout **23/06/2026**, retry **26/08/2026**, SLS access log **21/09/2026**, and billing **18/06/2026**. Always review release notes, VPC/region support, service-source quotas, Network Type, certificate/role capabilities, and pricing at the instance purchase page before production.

**Conclusion:** To connect API Gateway securely to a VPC backend, get **both halves of the path right**: clients reach the gateway through proper domains/auth/TLS, and the gateway reaches **private ECS/internal CLB or ACK/Nacos/fixed endpoints** via supported integrations. With **Traditional API Gateway**, the core is **VPC Access Authorization by resource + port** or **VPC-integrated dedicated**; with **Cloud-native**, the core is **same-VPC gateway instances, Service Sources, Services, and Routes**. Successful connectivity goes far beyond HTTP 200: verify **SG/ACL/Host/SNI/TLS, object-level authorization, retries/idempotency, health/failover, per-hop tracing, timeouts, QPS, and costs** before going live in production.
