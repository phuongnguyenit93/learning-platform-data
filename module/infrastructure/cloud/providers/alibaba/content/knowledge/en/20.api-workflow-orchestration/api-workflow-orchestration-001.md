# API Gateway and API Lifecycle Management

## 1. The problem: a single API entry point must manage both change and risk

An e-commerce company runs **Spring Boot** on **Elastic Compute Service (ECS)** and **Container Service for Kubernetes (ACK)**; the order service uses **ApsaraDB RDS**, product images are stored in **Object Storage Service (OSS)**, and some asynchronous processing uses **Function Compute (FC)** and **EventBridge**. Mobile apps, websites, shipping partners, and internal dashboards all need to call APIs. When each team exposes its own public URL, the system suffers from:

- Multiple hostnames/certificates and inconsistent authentication mechanisms; API secrets placed inside frontend JavaScript.
- User A being able to attempt `GET /orders/{orderId}` belonging to User B if the backend lacks authorization.
- A partner sending 10,000 requests/second, exhausting backend RDS connections while other partners are impacted.
- Deploying a new version that changes JSON fields, breaking legacy clients; no versioning or canary.
- Inability to distinguish gateway `route_not_found` errors, authentication errors, and backend `503` errors.
- Development teams modifying routes directly in the production console without an OpenAPI contract, tests, rollback, or audit.
- Rising gateway, public traffic, WAF, SLS, and backend costs with no owner and no usage dashboard.

**API Gateway** provides an ingress and traffic governance layer: receiving requests on controlled domains, matching routes/operations, applying security and traffic policies, selecting backends, recording metrics/logs, and supporting API publishing/unpublishing. However, **the gateway does not replace business authorization, database transactions, event orchestration, or API design reviews**.

In the **CLOUD_PROVIDERS_ALIBABA** module, this lesson belongs to the **API and Workflow Orchestration** chapter. Learners build and operate applications on Alibaba Cloud from accounts/RAM, VPC/ECS/OSS/RDS, ACK/FC to event integration, monitoring, security, and FinOps. Here the focus is on **the API lifecycle from concept to deprecation**, network/backend connectivity, and change control at the API layer.

### Learning objectives

1. Distinguish **Cloud-native API Gateway**, **Traditional API Gateway**, **AI Gateway**, ingress/load balancers, and backend business services.
2. Understand the model of **gateway instance, domain, REST API, operation, route, service/endpoint, consumer, policy/plugin, version, and publish history**.
3. Design an API contract following **OpenAPI 3**, URI/method/status/error, pagination, idempotency, and compatibility.
4. Implement the flow **design → review → implement → test/mock → publish → observe → evolve → deprecate/unpublish**.
5. Configure private network paths from Cloud-native API Gateway to ACK/Nacos/FC/fixed endpoints, along with HTTPS domains and certificates.
6. Distinguish **API key, HMAC, JWT**, consumer authorization, and **business-level authorization**.
7. Build **throttling, concurrency, retry, timeout, circuit breaker, health check, canary, and rollback** policies appropriate for the load.
8. Manage shared API versions via Path/Query/Header, test/prod environments using separate instances, and publish history.
9. Attach observability for **QPS, latency, gateway/backend status, SLS access logs, ARMS traces**, auditing, and alerting.
10. Practice safe labs, error/consistency testing, sizing, FinOps, and migration from Traditional.

**Scope:** use **Cloud-native API Gateway** as the path for new deployments according to Alibaba Cloud **2026** documentation; Traditional content is only for existing operating systems and migration. Example APIs, resources, and traffic are **illustrative**. Do not publish public domains, create billable gateways, issue AppSecrets, or edit production routes solely for reading this lesson.

## 2. Choose the right product before designing APIs

Alibaba Cloud documentation currently has similar-sounding names with different management models:

| Product/Layer | Role | Use case |
| --- | --- | --- |
| **Cloud-native API Gateway** | Gateway governing traffic/microservices/APIs, integrating ACK/Nacos/FC and REST/HTTP/WebSocket, plugin policies | **Primary choice for new APIs** |
| **Traditional API Gateway** | Legacy system with **API Group → API → Stage/Environment → App authorization** | Maintaining and **migrating** existing systems |
| **AI Gateway** | Accessing LLM/MCP models and policies by tokens/AI workload | Studied separately when building AI applications |
| **Application Load Balancer (ALB)** | HTTP(S) load balancing/routing by host/path, health checks | Distributing web traffic; does not natively provide all API lifecycle governance features |
| **Nginx Ingress / Kubernetes Gateway API** | Ingress/routing configuration inside K8s | Backend ingress; requires operating the gateway/controller |
| **EventBridge / MNS** | Event routing, asynchronous messaging | Does not replace an HTTP API front door |
| **Spring Boot application** | Authentication context, domain rules, transactions, data access | Should not rely on the gateway to decide every record-level access permission |

### 2.1. Traditional API Gateway end-of-service milestones

According to the **Traditional API Gateway – Product introduction** page updated 23/07/2026, Alibaba Cloud announced:

| Date/time **UTC+8** | Change |
| --- | --- |
| **23/08/2026 00:00** | End of new purchases for Traditional API Gateway |
| **21/03/2027 00:00** | End of renewals and version upgrades |
| **21/09/2027 00:00** | Complete discontinuation of Traditional API Gateway service |

Since it is currently late **November 2026**, learners should not be instructed to create **new Traditional systems** as a long-term production solution. Prioritize **Cloud-native API Gateway**, while noting the migration roadmap and contract compatibility for existing customers. Milestones may be updated by the provider, so check the [official announcement](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/product-overview/what-is-api-gateway) when planning production.

### 2.2. Traditional concepts do not map 1:1 to Cloud-native

| Traditional API Gateway | Cloud-native API Gateway | Meaning |
| --- | --- | --- |
| **API Group** | Usually corresponds to a **REST API** under the OpenAPI model | Groups multiple endpoints/operations |
| **API inside a Group** | An **Operation** of a REST API | One method + operation path |
| **Environment/Stage** (RELEASE, PRE, TEST under the legacy mechanism) | **No equivalent environment object**; use separate gateway **instances** for isolation | Do not directly copy stage routing logic |
| Application + **AppKey/AppSecret** | **Consumer** + API key/JWT/HMAC policy/authorization under current capabilities | Must review authentication methods |
| Publish an API in a stage | Publish REST API/operations to a gateway instance and domain | Different scope/publish history |

August 2026 migration documentation confirms that **Cloud-native does not have an `environments` concept** equivalent to Traditional. Do not treat a `staging` instance as a **Stage object** like the legacy system.

## 3. Reference architecture: Edge to private backend

~~~mermaid
flowchart TB
    WEB["Web / Mobile / Partner clients"] --> DNS["Custom domain + DNS + HTTPS"]
    DNS --> GW["Cloud-native API Gateway (VPC, multiple nodes)"]
    GW --> AUTH["Consumer auth + authorization"]
    AUTH --> POL["Rate limit / WAF / CORS / routing"]
    POL --> SVC{"Service destination"}
    SVC --> ACK["ACK service: order-api"]
    SVC --> ECS["ECS/CLB fixed or DNS endpoint"]
    SVC --> FC["Function Compute"]
    ACK --> RDS["RDS MySQL private"]
    ACK --> OSS["OSS document storage"]
    FC --> EVT["EventBridge asynchronous events"]
    GW -. "Access logs" .-> SLS["SLS"]
    GW -. "Traces/metrics" .-> OBS["ARMS / gateway observability"]
~~~

*Logical diagram:* exact plugin execution order depends on gateway configuration; WAF is not automatically enabled for every route. The gateway and backend need proper **VPC/SG/routes**; not every ECS/ACK/FC resource in the account is reachable by default. A DNS domain and TLS are prerequisites before exposing a public endpoint.

### 3.1. Path of a request

1. Client resolves `api.example.test` (illustrative domain, do not use as a real endpoint).
2. TLS handshake to the gateway HTTPS listener; the certificate/hostname must be valid.
3. Gateway selects domain → REST API base path → **operation method/path** → route policy.
4. Policy checks **consumer authentication** and **consumer authorization**, rate limits, and WAF/filters if enabled.
5. Gateway forwards the request to the registered backend **service**, and health checks ensure healthy endpoints remain.
6. Backend checks user/tenant/record permissions and executes business logic/RDS transactions/OSS operations.
7. Response travels back, the gateway records access logs/metrics, and the client receives the status/body.

**Trust boundary conclusion:** `JWT valid` at the gateway only verifies the token according to configured policies; the backend must still verify `tenantId`, `orderId`, scopes, and actual access permissions. Never treat a client-supplied `X-User-Id` as a trusted identity.

### 3.2. The gateway is not a database or orchestration engine

API Gateway handles the **HTTP request flow**; it does not guarantee distributed transactions across RDS + OSS + FC. Long-running tasks such as generating a 20-minute report should use **202 Accepted + job ID**, offload work via EventBridge/MNS/FC/ACK workers, and provide a status-lookup API rather than holding an HTTP connection open until completion.

## 4. From API contract to API lifecycle

~~~mermaid
flowchart LR
    NEED["Business need / ownership"] --> DESIGN["OpenAPI contract + review"]
    DESIGN --> BUILD["Backend implementation"]
    BUILD --> TEST["Contract/security/performance tests"]
    TEST --> PUBLISH["Publish to test gateway"]
    PUBLISH --> RELEASE["Approve + publish production"]
    RELEASE --> OBS["Observe metrics / incidents"]
    OBS --> CHANGE{"Breaking change?"}
    CHANGE -->|No| REVISE["Compatible update"]
    CHANGE -->|Yes| VERSION["New version + migration window"]
    REVISE --> TEST
    VERSION --> TEST
    OBS --> DEPRECATE["Deprecated / sunset"]
    DEPRECATE --> UNPUB["Unpublish after consumers migrate"]
~~~

**The API lifecycle does not end upon receiving the first HTTP 200.** Changes to payloads, auth policies, quotas, backend hostnames, and SDKs can break clients after publish day. Every change needs a version/change owner, tests, and a rollback plan.

### 4.1. Responsibility matrix by phase

| Phase | Deliverable | Responsible owner |
| --- | --- | --- |
| Discover | Use cases, personas, clients, data classification, SLA | Product/API owner |
| Design | OpenAPI, schemas, error contract, auth, deprecation policy | Backend architect + API consumers |
| Implement | Spring Boot/FC service, health endpoint, data permission | Service owner |
| Test | Unit/contract/integration/security/load test, mock | QA/Security/SRE |
| Provision | Gateway instance/VPC/SG/domain/certificate | Platform/Network |
| Publish | Consumer grants, route policies, production release | Release manager |
| Operate | SLO, logs, tracing, quotas, cost, incidents | SRE/API owner |
| Evolve | Compatible releases, major version, SDK migration | API owner + client teams |
| Retire | Sunset notice, migration, revoke access/unpublish | API governance |

## 5. Three API types in Cloud-native Gateway

| Type | Model | When to choose |
| --- | --- | --- |
| **REST API** | Business API with operations (method + path), request/response definitions, version, SDK/docs | Client-facing API contracts and clear lifecycle governance |
| **HTTP API** | Lightweight route-based API, forwarding HTTP traffic and policies | Quickly exposing K8s ingress/microservices without needing a detailed REST contract |
| **WebSocket API** | Connection upgrade, long-lived full-duplex exchange | Real-time chat, push, collaboration |

In this lesson, we use **REST API** because we need **OpenAPI contracts, consumer authentication, versioning, publish/unpublish, and SDKs**. Do not treat HTTP API as another name for a REST API operation; UI/routes and governance capabilities differ.

### 5.1. REST APIs outside vs inside an instance

The **Create a REST API and add an operation** documentation distinguishes:

- **Shared API (outside an instance):** centrally managed definition that can be published to multiple instances and supports **version management**.
- **Instance-scoped API (inside an instance):** definition inside an instance, suited for resource isolation or APIs belonging to a single gateway; **does not support adding versions** according to current management documentation.

**Key practical point:** if you want to provide `v1` and `v2` APIs with different contracts/versions, **confirm using a Shared API** if built-in version features are needed. Do not assume an instance-scoped API has an Add Version menu.

## 6. Resource model: instance, domain, API, operation, service

~~~text
Region: Singapore (example)
  VPC: vpc-shop
    Gateway instance: apig-shop-staging
      Domain: api-staging.example.test
      Service: order-api ACK / FC (backend)
    Gateway instance: apig-shop-prod
      Domain: api.example.test
      Service: order-api-prod (backend)

  Shared REST API: retail-orders
    Base path: /shop
    Version usage: Path
    v1:
      GET    /orders/{orderId}
      POST   /orders
      GET    /orders/{orderId}/status
    v2:
      GET    /orders/{orderId}
      POST   /orders
  Publish binding:
    retail-orders v1 → staging, test
    retail-orders v1 → production, approved
~~~

**Note:** Global/shared APIs still have product Region scope and attachment rules; do not infer that `Shared API` means the API automatically runs in every Region or automatically has a public endpoint. Domain names, TLS, gateway instances, and backend services must be properly configured and published.

### 6.1. How URLs are computed when Path versioning is enabled

With domain `api.example.test`, base path `/shop`, version `v1`, and operation `/orders/{orderId}`:

~~~http
GET /shop/v1/orders/ord-demo-1001 HTTP/1.1
Host: api.example.test
Authorization: Bearer <REDACTED_JWT>
Accept: application/json
~~~

The value `v1` is an **illustrative version identifier convention**; verify the actual version format in the console. If you select **Query** or **Header** version usage, the request URL/path changes accordingly; do not put `v1` in the path while also requiring a version header without an explicit convention.

### 6.2. Consequences of unclear operation routing

`GET /orders/{id}` and `GET /orders/search` can collide on pattern matching if not routed carefully; avoid overly broad wildcards, overlapping domains/base paths, and catch-all routes that might intercept the wrong requests. Test **HTTP method + exact operation path** in staging along with `405/404` negative tests before publishing.

## 7. API-first design with OpenAPI 3

A solid API contract describes **endpoints, schemas, auth, error responses, pagination, idempotency, and backward compatibility**, independent of the specific Spring Boot/FC implementation.

~~~yaml
openapi: 3.0.3
info:
  title: Retail Orders API
  version: "1.0.0"
  description: Sample contract containing no real data.
servers:
  - url: https://api.example.test/shop/v1
paths:
  /orders/{orderId}:
    get:
      operationId: getOrderById
      summary: Get order details
      security:
        - bearerAuth: []
      parameters:
        - in: path
          name: orderId
          required: true
          schema: { type: string, minLength: 1, maxLength: 64 }
      responses:
        "200":
          description: OK
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
        "401": { description: Unauthenticated }
        "403": { description: Forbidden }
        "404": { description: Order not found }
        "429": { description: Throttled }
  /orders:
    post:
      operationId: createOrder
      summary: Create order with idempotency key
      security:
        - bearerAuth: []
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema: { type: string, maxLength: 128 }
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [sku, quantity]
              properties:
                sku: { type: string }
                quantity: { type: integer, minimum: 1, maximum: 100 }
      responses:
        "201": { description: Created }
        "400": { description: Invalid input }
        "401": { description: Unauthenticated }
        "409": { description: Conflict/idempotency mismatch }
        "429": { description: Throttled }
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    Order:
      type: object
      required: [id, status, total]
      properties:
        id: { type: string }
        status: { type: string, enum: [PENDING, PAID, CANCELLED] }
        total: { type: number, format: double }
~~~

**Note:** This is an **OpenAPI interface description**, not an Alibaba Cloud config that executes automatically. `total` uses number/double for readability; monetary systems should use **integer minor units or decimal-safe strings**, never floating point to compute real monetary amounts. The `example.test` domain is strictly an illustrative address.

### 7.1. Definition does not equal runtime validation

The Cloud-native **Create REST API and add operation** documentation explicitly notes that **Request Definition** and **Response Definition** on an operation are used for **SDK/document generation** and **do not automatically validate content at runtime**. To block `quantity=-3` or malformed JSON, you need **backend validation** or an explicitly configured supported policy/plugin; do not assume importing OpenAPI turns the gateway into a schema validator.

### 7.2. REST semantics to standardize

| Method / status | Recommended meaning | What must be checked |
| --- | --- | --- |
| GET /orders/{id} → 200 | Read resource | Do not leak another tenant's order |
| GET → 404 | Does not exist **or hide resource existence** per security policy | Do not create an enumeration side-channel |
| POST /orders → 201 | Create resource | Idempotency key and duplicate handling |
| POST /jobs → 202 | Accept asynchronous task | Provide job ID/status API |
| PATCH → 200/204 | Partial update | ETag/version/precondition under contention |
| 400/422 | Input invalid per contract | Clear error code, do not expose stack traces |
| 401 | Unauthenticated | Indicate credentials required, do not log tokens |
| 403 | Forbidden | Backend still verifies ACL/tenant |
| 409 | Conflict | Version mismatch/idempotency mismatch |
| 429 | Rate limit | `Retry-After` if supported and bounded retries |
| 5xx | Server/gateway/backend error | Trace ID, SLO, retry policy |

**API governance** also includes standardizing query pagination (`cursor`), sorting, timezones, error shapes, and backward compatibility. Never use `GET` for data-mutating actions because browsers/caches/crawlers can resend GET requests.

## 8. Contract versioning mindset before release

| Change | Breaking change? | How to handle |
| --- | --- | --- |
| Add optional response field | Usually **no** if clients are tolerant | Contract test |
| Add required request field | Yes | New major version or migration |
| Change `total` type number → string | Possibly | Explicit versioning |
| Change HTTP status / error code semantics | Possibly | Consumer contract review |
| Remove `GET /orders/{id}` | Yes | Deprecation window + unpublish |
| Switch auth public → JWT | Yes for legacy clients | Phased rollout, consumer grants, and docs |
| Change backend implementation while keeping contract | Not necessarily | Canary and regression |
| Add a very low rate limit | Can be an operational compatibility issue | Notify clients + quota policy |

**Do not force every API change into `v2`**; version only when the public contract/behavior is significantly broken. At the same time, "non-breaking" is only a hypothesis until tested: a strict code-generated client can fail when encountering a new enum value.

## 9. Preparing a Cloud-native API Gateway instance

According to the **Create a gateway instance** documentation updated 25/08/2026, confirm beforehand:

1. **Region** matching the backend or having reachable network connectivity.
2. **VPC + vSwitch** already created; place the gateway in the same VPC as services for default integration.
3. **Service-linked roles** required for ACK/VPC/SLB/MSE and FC integration granted per IAM process.
4. **Instance specification/capacity** and billing mode approved; sandboxes can also incur charges.
5. Valid **domain certificate**, domain ownership, and DNS plan.
6. **Service discovery** and security group rules for gateway → backend.
7. **Observability** SLS/metrics along with data classification/retention.

Documentation mentions service-linked roles such as `AliyunServiceRoleForNativeApiGw` and role policies related to invoking FC; **do not use a root AccessKey or grant account-wide admin** to developers just to connect backends.

### 9.1. Network access must follow permitted paths

~~~text
Gateway (VPC A/vSwitch A)
  → ENI/private network
  → ACK service endpoints in same reachable VPC
  → or fixed address / DNS / FC connector with permissions

If the backend is in VPC B:
  requires CEN/PrivateLink/routes per docs, SG ingress/egress, DNS.

If the backend is on the public Internet:
  may require NAT Internet egress per architecture and docs.
~~~

Do not assume creating a `service` in the gateway UI automatically opens network routes. With ACK, the gateway needs permission to discover service endpoints and SGs must allow the exact port. An RDS backend **should not be exposed directly through API Gateway**; business APIs on ACK/ECS control queries and data permissions.

### 9.2. Health checks, readiness, and failover

A backend that is still TCP reachable but cannot connect to RDS can still return errors. Depending on architecture, use **health/readiness** separated from liveness, check load balancer/gateway active health-check settings, circuit breaking, and graceful deployment shutdown. Avoid deep readiness checks that mark all Pods `unready` simultaneously due to a flaky shared dependency.

## 10. Creating REST APIs, operations, and backend services

Console flow in Cloud-native:

1. **Cloud-native API Gateway → API → Create API → REST API** to create a **Shared API**, or go to **Instance → API → Create API** for an instance-scoped API.
2. Set `API Name`, `Base path`, version management/usage (if supported), description, and resource group.
3. Select/register a **domain name** with an HTTPS certificate, then define operations `GET /orders/{orderId}` / `POST /orders`.
4. Attach request/response definitions and **backend services** to routes; with Shared APIs you can choose instance/domain/scenario when publishing.
5. Configure **consumer auth/authorization**, limits, security plugins, and logging before public release.
6. Test on a sandbox/staging instance, publish, and verify the real endpoint and version.

**Backend service sources per docs** include **ACK**, **MSE Nacos**, **fixed IP**, **DNS name**, and **Function Compute**. You can create routes to existing services; if service endpoints are not picked up yet, check sync/refresh, registry, and SGs. Never point a production route to a staging DNS/IP due to copied configuration.

### 10.1. Backend vs OpenAPI operation path

~~~text
Public API:
  Host: api.example.test
  GET /shop/v1/orders/ord-1001

Gateway route:
  Match base=/shop, version=v1, operation=/orders/{orderId}
  Auth: consumer JWT + authorization
  Backend service: order-api-prod (ACK, port 8080)

Backend implementation may receive:
  GET /internal/orders/ord-1001

Path mapping/rewrite must be explicitly configured if different from the public path.
~~~

**Do not assume the gateway automatically rewrites** `/shop/v1/orders/ord-1001` to `/internal/orders/ord-1001`; check route policies/transformation plugins and integration tests.

## 11. HTTPS domain, TLS certificate, and DNS

A public production API must use an organization-managed **custom domain** and **TLS**; never use default domains or plaintext HTTP to transmit tokens/PII. Cloud-native API Gateway supports HTTP/HTTPS, and according to **Create a domain name** updated 01/09/2026, domains can configure HTTPS certificates, enforce HTTPS, and use HTTP/2 per gateway conditions.

| Component | Required action | Common mistake |
| --- | --- | --- |
| DNS zone | `api.shop.example.com`, record pointing to gateway ingress per docs | Accidentally pointing production to staging |
| Certificate | Certificate matching hostname, unexpired, valid chain/ciphers | Wildcard cert not matching multi-level subdomains |
| TLS policy | Enable HTTPS, appropriate TLS version/cipher suite | Allowing tokens over HTTP |
| Gateway domain | Bind domain to gateway/REST API in the right scope | Creating DNS without publishing the API |
| Rotation | Alert before expiry, test new certificate | Waiting until cert expires |
| Rollback | TTL/DNS plan, keep old gateway during transition | Deleting old listener immediately after DNS change |

### 11.1. Wildcard DNS does not mean a multi-level wildcard certificate

For example, `*.shop.example.com` typically covers only **one level** such as `api.shop.example.com`, not `v1.api.shop.example.com` under TLS wildcard certificate semantics. You must test hostname/SNI and the certificate chain. Cloud-native domain management docs also note that wildcard domain matching can be broader than certificate wildcards, so **route matching** and **certificates** are two separate concerns.

### 11.2. ICP filing when deploying in Mainland China

For custom domains attached to Cloud-native API Gateway in Mainland China Regions, **ICP filing** is required per regulations and Alibaba Cloud guidelines. Regions outside Mainland China have different requirements; verify data and jurisdictional rules before choosing a Region.

### 11.3. Client TLS and backend TLS are two separate hops

~~~text
Mobile client ── HTTPS/TLS ──► Gateway ── HTTP or HTTPS ──► ACK service
        Hop 1                                    Hop 2
~~~

Having HTTPS on client→gateway **does not guarantee** gateway→backend is also encrypted. When end-to-end encryption is required, configure upstream HTTPS/mTLS and trusted certificates per product policy, and verify host validation. Inside a VPC, **private** only restricts network reachability; it does not replace IAM and encryption.

## 12. Consumer authentication: API key, JWT, and HMAC

Cloud-native REST APIs support **API key, JSON Web Token (JWT), and HMAC** under the corresponding policies. Traditional has **AppCode, AppKey/AppSecret signatures, and JWT** with a different authorization model. Do not copy AppCode into a Cloud-native REST API and assume identical semantics.

| Auth method | How it works | Suitable for | Risks and requirements |
| --- | --- | --- | --- |
| **API key** | Client presents key, gateway looks up consumer | Server-to-server/lab | Key leak → impersonation; rotate, HTTPS |
| **HMAC** | Signature from secret + canonical request | B2B backend-to-backend | Clock skew, canonicalization, replay protection |
| **JWT** | Signed token with claims, gateway verifies | Mobile/web/API consumers with IdP | Validate issuer/audience/alg/expiry; backend RBAC/ABAC |
| **No auth** | Skip credentials at gateway | Only non-sensitive public health/mock if permitted | **Never** use for orders/PII |
| **Traditional AppCode/digest** | Legacy mechanism | Migration | Never store AppSecret in frontend |

**Important per 2026 Cloud-native docs:** after enabling **consumer authentication**, you must **bind consumer authorization to the REST API/route**; otherwise, requests may be rejected even with a valid token/key. Auth policy changes may require **republishing the API** to take effect.

### 12.1. Authentication is different from authorization

~~~mermaid
flowchart LR
    REQ["GET /orders/ord-1001 + JWT"] --> JWT{"Signature/iss/aud/exp valid?"}
    JWT -->|No| E401["401 unauthenticated"]
    JWT -->|Yes| CONS{"Consumer authorized to call API?"}
    CONS -->|No| E403["403 unauthorized"]
    CONS -->|Yes| BACK["Spring Boot / ACK backend"]
    BACK --> ACL{"User in tenant and owns order?"}
    ACL -->|No| E404["404/403 per contract"]
    ACL -->|Yes| OK["200 order details"]
~~~

*HTTP codes in the diagram are design conventions; actual gateways return codes per policy and engine version.* A JWT with a valid signature **does not** grant permission to view every `orderId`. The backend must extract user/tenant identity from verified claims/trusted channels and never trust a self-declared `tenantId` from the URL/query.

### 12.2. JWT checklist

- Allowlist **signing algorithms**, rejecting `alg=none`/mismatches.
- Verify **issuer (`iss`)**, **audience (`aud`)**, expiry (`exp`), not-before (`nbf`), and clock skew.
- Manage **JWKS/key rotation** and cache TTL, with a runbook for IdP outages.
- Check **scope/consumer mapping** in the gateway policy.
- Enforce **business authorization** by user ID/tenant ID and order ownership.
- Avoid putting access tokens in **query strings**, logs, or client bundles.
- Never log full JWTs; use request IDs and masked subjects when needed.

### 12.3. API key and secret hygiene

API keys/HMAC secrets are secrets. Store them in an approved secrets manager/CI secret store, rotate them, scope permissions per consumer, disable upon compromise, and never put them in Git, OpenAPI, or SLS. Keys sent over HTTPS can still be exposed in browser devtools and logs.

### 12.4. HMAC does not automatically prevent replay

HMAC proves the sender possesses the secret and the message was not tampered with per canonicalization. Replay protection requires **timestamp, nonce, request ID, and replay cache/expiration** if supported by features or implemented by the backend. August 2026 migration docs note that **Cloud-native at that time did not have an anti-replay feature** equivalent to Traditional; check the current engine version before migrating financial APIs.

## 13. Consumers and access grants

A shipping partner and an internal web app should have separate **consumer identities** per application, environment, and scope:

| Consumer | Permitted APIs | Illustrative quota | Owner |
| --- | --- | --- | --- |
| `partner-shipping-prod` | `GET /orders/{id}/status` | 50 req/s | Partner integration |
| `mobile-shop-prod` | `GET /orders/{id}`, `POST /orders` | Per capacity | Mobile/Identity |
| `internal-reporting` | Aggregate read-only | 10 req/s | Data platform |
| `sandbox-load-test` | Staging only | 5 req/s | QA |

**Do not** share one API key across all partners: if leaked, you cannot revoke or trace individually. Per-consumer quotas support fairness against noisy neighbors.

### 13.1. Granting workflow

1. API owner defines permitted operations and data classification.
2. Consumer owner registers identity, purpose, contact, and expiry.
3. Security approves auth method, scopes, and network restrictions if needed.
4. Platform creates consumer/credentials and **binds authorization** to APIs/operations per UI capabilities.
5. Client tests with sandbox credentials and **negative tests** against other APIs.
6. Record audit trail, enforce quotas, rotate, and revoke access when contracts end.

### 13.2. Consumer authorization does not replace tenant isolation

Consumer `partner-shipping-prod` being allowed to call `GET /orders/{id}/status` does not mean it can view every order of every partner. The backend must check `order.partnerId == authenticatedPartnerId` or equivalent ACL to prevent **IDOR (Insecure Direct Object References)**.

## 14. Throttling, concurrency, and circuit breaking

The gateway protects the backend against bursts and retry storms, but **does not magically increase the SQL/RDS processing capacity of a service**.

| Policy | Controls | Example |
| --- | --- | --- |
| **Rate/QPS limiting** | Requests within a time window | 100 req/s for read route |
| **Key-based limiting** | Per verified consumer/header/query field | 20 req/s/partner |
| **Concurrency limit** | Number of in-flight requests | Max 50 in-flight/route |
| **Circuit breaker** | Isolates failing/slow backends conditionally | Temporarily trip unhealthy service |
| **Timeout** | Maximum time per hop | Client > gateway > backend budget |
| **Retry** | Retry transient failures | Bounded, idempotent-only |
| **WAF/security** | Filter suspicious traffic | Injection patterns and floods |

### 14.1. QPS limits may be split across gateway nodes

Cloud-native **Configure a throttling policy** docs (23/06/2026) state that quotas configured **at the gateway level** can be divided across the number of nodes:

\[
\text{QPS per node}=\left\lceil\frac{\text{gateway-level QPS}}{\text{number of nodes}}\right\rceil.
\]

For example, QPS=1001 with 2 gateway nodes → **501 QPS/node**. This **does not guarantee** the whole cluster strictly enforces 1001 requests in every window due to traffic distribution and local counters. If strict cluster-wide quotas are needed, evaluate the **cluster-key-rate-limit plugin backed by Redis/Tair** or service quotas per engine version, and benchmark.

### 14.2. Rate limiting keys must be verified

If a rule relies on a client-supplied `X-Tenant-ID` without authentication, callers can change the header to get a fresh quota. Extract the key from a **verified consumer/JWT claim** or trusted header produced by an auth plugin, stripping spoofed values. IP-based rate limiting requires checking proxy/CDN and `X-Forwarded-For` trust boundaries.

### 14.3. 429 vs 503

`429 Too Many Requests` indicates **rate limiting**, optionally returning `Retry-After` if supported by policy; `503 Service Unavailable` may result from no healthy upstream endpoints, an open circuit breaker, or backend overload. Never automatically retry every `POST /orders` without an idempotency key, as that easily creates duplicate orders.

### 14.4. Illustrative capacity budget

Suppose `order-api` runs 8 ACK Pods, each handling **100 requests/s** per benchmarks that include database calls:

\[
8 \times 100 = 800\ \text{requests/s backend peak (estimated)}.
\]

Do not give the gateway 5,000 req/s just because the gateway instance is powerful enough; pick a safety margin, e.g., **600–700 requests/s total** and per-consumer quotas per policy. ACK autoscaling is still constrained by **RDS connections, locks, and downstream dependencies**. **Numbers are illustrative only, not product benchmarks.**

## 15. Traffic management and canary releases

Cloud-native API Gateway supports routing scenarios when publishing REST APIs:

| Scenario | How backend is selected | When to use |
| --- | --- | --- |
| **Single Service** | One backend | Stable release |
| **By Percentage (Multi-service)** | Weighted distribution | Canary 5/95, 20/80 |
| **By Content (Multi-service)** | Rule matching query/header | Cohort/internal traffic |
| **By Tag / proportion-based** | Select service versions by tag/weight | Microservice governance |
| **Mock** | Return configured response from operation | Contract testing before backend exists |

For percentage routing, **the sum of backend service weights must equal 100%**. Mock is only supported when operations have mock configs and use the appropriate API creation mode per docs; do not assume every instance-scoped API supports mock publication.

### 15.1. Approved canary scenario

~~~mermaid
flowchart LR
    GW["Cloud-native Gateway: incoming requests"] --> SPLIT{"Canary routing"}
    SPLIT -->|95%| STABLE["order-api v1: ACK stable"]
    SPLIT -->|5%| NEW["order-api v2: ACK canary"]
    STABLE --> DB["RDS shared database"]
    NEW --> DB
    GW -. "metrics by backend version" .-> SLO["SLS/ARMS release dashboard"]
~~~

1. Deploy backend v2 with health/readiness probes and **backward-compatible database migrations**.
2. Publish route with 95/5 traffic in staging first, then production upon approval.
3. Measure 5xx, p95/p99, timeouts, DB errors, and business correctness separately for v1 and v2.
4. Ramp 5% → 20% → 50% → 100% when exit criteria are met at each stage.
5. If metrics degrade, **set v2 weight to 0** or route back to v1, and roll back code if needed.

**Canary does not guarantee schema rollback:** if v2 writes an incompatible format to RDS, shifting traffic back to v1 can still fail. Use **expand-and-contract migrations**, controlled dual-read/dual-write, and compatibility tests.

### 15.2. Canary headers do not grant special privileges

Canary headers only select a backend cohort; users can forge headers if public. For closed beta routing, use verified consumers/allowlists/signed claims and backend ACLs rather than relying solely on a header string.

## 16. Timeout, retry, and idempotency

Every request has a **latency budget**:

~~~text
Client total timeout:      5.0 s  (assumed)
Gateway request timeout:   4.0 s
Backend service timeout:   3.0 s
RDS/OSS call budget:       per endpoint/business operation

If backend commits the order at 3.2 s while client times out:
  Client receiving a timeout does NOT mean the operation did not occur.
~~~

### 16.1. Retry rules

| Request | Auto-retry? | Why |
| --- | --- | --- |
| `GET /products/{id}` | Possibly for transient 502/503, bounded | Read-only |
| `GET /orders/{id}` | Possibly if backend is idempotent | No side effects |
| `POST /orders` | **Only** with `Idempotency-Key` and server dedup | Prevent duplicate orders |
| `POST /payments` | Strict dedicated policy | Risk of double charging/unknown commit |
| `DELETE /resources/{id}` | When business logic is idempotent | Not every DELETE is safe |

### 16.2. Idempotency at the backend

~~~text
Client:
  POST /shop/v1/orders
  Idempotency-Key: client-generated-uuid-1234
  Body: {"sku":"sku-01","quantity":2}

Backend:
  Verify caller + tenant.
  Compute request fingerprint.
  In RDS transaction, insert idempotency record with unique (tenant, key).
  If key reused with identical request: return stored result.
  If key reused with different request: reject 409.
  Commit order and idempotency state atomically where possible.
~~~

**API Gateway does not automatically store business idempotency state.** When a client retries due to 504, the backend must handle the "committed but response lost" case.

## 17. Request/response transformation, CORS, and header trust

When changing backend URLs or migrating legacy APIs to Cloud-native, you may need **path rewriting, header mutation, response mapping, and CORS** via plugins depending on engine version.

| Policy | When to use | Risk |
| --- | --- | --- |
| Rewrite `public /v1/...` → `internal /...` | Backend path differs from public | Wrong path causes 404 |
| Add authenticated identity header | Gateway already verified JWT/consumer | Header spoofing if client value is not stripped |
| CORS | Browser cross-origin frontend | `*` + credentials or wrong allowlist |
| Remove sensitive backend headers | Avoid exposing stack/security details | Still must sanitize response body |
| Transform query/body | Legacy compatibility | Mapping bugs or HMAC mismatch |
| Cache responses | Public read-heavy APIs | Cache leak across tenants |

### 17.1. CORS is not authentication

Browser CORS policies only govern cross-origin JavaScript access; attackers using `curl` or server-to-server clients can still call the API. Never use `Access-Control-Allow-Origin` as access control.

### 17.2. Headers at the trust boundary

`X-Forwarded-For`, `X-User-Id`, `X-Tenant-Id`, and `X-Forwarded-Proto` can be spoofed by clients if the proxy chain does not strip/overwrite them. Define trusted proxies and use **verified identities**.

## 18. WAF, anti-abuse, and API protection

According to **Cloud-native API Gateway + WAF 3.0** docs, protection can be applied at **instance-level** or **route-level** depending on Region/engine version. WAF helps filter application exploits and HTTP floods, but does not replace:

- Backend SQL parameterization/validation.
- JWT/consumer authorization and multi-tenant ACLs.
- Rate limiting/concurrency/circuit breaking.
- Infrastructure-layer DDoS/network defense.
- Secrets rotation, SGs, and data classification.

**Cost:** WAF integration may not incur a separate integration fee, but **WAF 3.0 bills by usage**. Some WAF-enabling actions can **restart the gateway instance**, requiring change approval.

### 18.1. Security baseline

1. HTTPS-only, certificate lifecycle alerts.
2. Deny by default; enforce consumer authentication + authorization.
3. Backend verifies resource-level/tenant-level access.
4. Restrict gateway→backend SGs/ports, block public backend bypass.
5. Throttle by verified consumer with a safety cap.
6. WAF and input validation as needed.
7. Limit request body size, timeouts, and media types.
8. SLS logs mask secrets/PII with retention per policy.
9. Least-privilege IAM for anyone modifying gateway/consumer/route configs.
10. Test 401/403/404/429 and rate-limit bypass in staging.

## 19. Publishing and environments under the Cloud-native model

For **Shared REST API**, **Manage REST APIs** docs (10/08/2026) specify Publish selections:

- Public **Domain Name**.
- Target **Gateway Instance**; different instances isolate **staging/production**.
- **Scenario** and backend services, optionally with canary.
- **Publish Description** recording the change.

For **Instance-scoped API**, publish into the corresponding instance and select operation scope in the UI. There is no `RELEASE/PRE/TEST` object like Traditional; **separate environments using gateway instances, domains, and backend resources/configs**.

### 19.1. Controlled release flow

~~~mermaid
flowchart LR
    OAS["OpenAPI reviewed in Git"] --> QA["Contract/security/load tests"]
    QA --> STG["Publish staging gateway"]
    STG --> SMOKE["Smoke + consumer auth + route tests"]
    SMOKE --> APPROVE["Change approval"]
    APPROVE --> PROD["Publish production gateway"]
    PROD --> CAN["Canary 5% → 100%"]
    CAN --> VERIFY["SLO + audit + docs/SDK"]
~~~

**Publish** makes the API live on the configured gateway/domain, but does not guarantee DNS is right, the backend is reachable, or consumer credentials have been granted. Test from the proper network location, including positive and negative auth cases.

### 19.2. Publish history and rollback

Current Cloud-native docs mention the **last 10 publication records** in **Publish History**. This serves as evidence of recent configurations, **not an unlimited backup** or guaranteed one-click rollback for every policy. Store **OpenAPI specs, route/service weights, auth rules, gateway configs, and certificates** in version control; roll back via known-good configuration/backend routing using supported UI/APIs and re-test.

### 19.3. API version vs backend deployment version

**API v1/v2** is the **contract with consumers**. **Backend v2.3.7** is the implementation: you can deploy many backend releases while the contract stays v1. Backend canarying and API contract versioning are two independent axes.

## 20. Version management: Path, Query, Header

Cloud-native **Shared REST API** can enable version management at API creation with Usage:

| Usage | Illustrative public request | Trade-off |
| --- | --- | --- |
| **Path** | `GET /shop/v1/orders/123` | Clear in docs/caches/logs, URL changes on major versions |
| **Query** | `GET /shop/orders/123?api-version=v1` | Stable path, cache must vary by query |
| **Header** | `GET /shop/orders/123` with `X-API-Version: v1` | Clean URL, but CDN/caches must vary by header |

Docs state **Shared API** supports **More → Add Version**, whereas **Instance-scoped API does not have Add Version**. When publishing v2, do not unpublish v1 before consumer migration finishes.

### 20.1. Deprecation metadata

~~~yaml
# API governance metadata; NOT an Alibaba Cloud API payload.
api: retail-orders
version: v1
status: DEPRECATED
owner: commerce-api
deprecated_at: "2026-11-29"
sunset_at: "2027-06-30"
replacement: "/shop/v2/orders"
consumer_notice_days: 90
migration_guide: "internal approved document"
decommission_gates:
  - consumer_inventory_complete
  - partner_acknowledgements_received
  - no_business_critical_requests_remaining
  - rollback_window_reviewed
~~~

**Dates are illustrative only**, not commitments. Sunsets must be approved by product/legal/security; measure active clients using permitted logged identifiers rather than sending one email and deleting the route.

## 21. Observability: don't just count requests passing through the gateway

API lifecycle management requires distinguishing **gateway errors**, **upstream errors**, **network failures**, and **valid business error responses**. Cloud-native Gateway supports metrics by REST API and operations; docs updated 08/06/2026 list **PV, UV, traffic, method distribution, gateway/backend status, QPS, success rate, latency, and request distribution**.

| Layer | Essential metrics | Explanation |
| --- | --- | --- |
| Gateway ingress | Requests/s, bytes, 2xx/4xx/5xx | Actual traffic entering gateway |
| API/operation | QPS, p50/p95/p99 latency, status by version | Contract SLO |
| Authentication | 401/403, denied consumers, invalid JWT | Login errors separate from backend |
| Throttling | 429 count, per-consumer rate, in-flight queue | Overload/abuse |
| Routing | Route-not-found, no healthy upstream, canary weights | Detect misrouting |
| Upstream | Connection errors, timeouts, upstream status | ACK/FC/ECS health |
| Business | Conversion, duplicate orders, 409 rate | Gateway 200 is not enough |
| Security | WAF blocks, unusual paths/IPs | Abuse investigation |
| FinOps | Instance/data-processing/egress, WAF/SLS costs | API cost |

### 21.1. Golden signals

**Traffic, Errors, Latency, and Saturation** form the observability foundation. SLOs should measure what **clients actually receive**: if upstream returns 200 but omits critical fields, the HTTP SLO stays green while **contract correctness** fails. You need contract tests and business invariants.

### 21.2. Separating gateway latency from upstream latency

~~~text
End-to-end latency ≈
  network/TLS
  + gateway auth/WAF/routing/plugins
  + upstream connect/service compute/RDS calls
  + response transfer
~~~

Do not assume gateway p95 equals SQL duration; compare timing breakdowns, trace IDs, backend logs, and RDS slow queries.

### 21.3. Illustrative SLOs for the orders API

| Indicator | Assumed target | Window |
| --- | --- | --- |
| Successful GET order | 99.9% valid requests without 5xx | 30 days |
| P95 GET latency | Under 300 ms | 5 minutes sustained |
| P99 POST order latency | Under 1.5 s | 5 minutes |
| Throttled 429 | Within approved per-consumer quota | 10 minutes |
| Consumer auth failures | No abnormal spike post-release | 15 minutes |
| Duplicate order incidents | 0 confirmed | Immediate alert |

Thresholds are **examples only**; establish baselines, business SLAs, and real error budgets.

## 22. SLS access logs, request IDs, and ARMS traces

Cloud-native Gateway can ship access logs to **Simple Log Service (SLS)**. Per **Enable gateway log delivery** docs updated 21/09/2026, enable it under **Instance → Parameters → Observability Parameters → Access Log Shipping Settings**. The gateway may not charge a separate log shipping fee, but **SLS charges for ingest/storage/queries**.

### 22.1. Log fields to understand

| Field/Group | Diagnostic purpose |
| --- | --- |
| `response_code` and `response_code_details` | Route vs backend HTTP status |
| `response_flags` | `NR`, `UH`, `UC` per engine/Envoy |
| `upstream_host` | Backend endpoint receiving the request |
| `downstream_remote_address` | Direct network peer |
| `x-forwarded-for` | Forwarded chain, requires trust policy |
| Host/method/path | Route matching, mask sensitive queries |
| Request ID/trace ID | Join gateway with ACK/FC/ARMS logs |
| Bytes in/out | Bandwidth and costs |
| Latency | Gateway/upstream timings if fields enabled |

Cloud-native FAQ cites `response_code_details: "route_not_found"` when a request matches no route, typically with `response_flags = NR`; `503` can come from `UH` (no healthy upstream) or `UC` (upstream connection closed). **Never jump to conclusions from HTTP status alone.**

### 22.2. Illustrative SLS query

~~~sql
-- Select the appropriate Logstore and indexed fields.
response_code_details: "route_not_found"

-- Example count of unmatched requests:
response_code_details: "route_not_found"
| SELECT COUNT(*) AS unmatched_requests
~~~

This is **SLS log-query syntax**, not MaxCompute SQL. Indexes/schemas must be enabled on the Logstore; never log request bodies containing PII just to debug 404s.

### 22.3. Distributed tracing

With ARMS and integrated tracing, propagate W3C `traceparent` or trusted request IDs across the gateway, Spring Boot/FC, and RDS calls. Some traces may be missing if `EnableGenerateRequestId` is off and clients do not send a compliant `x-request-id`; check gateway parameters per docs. **Never trust tracing baggage/headers from the Internet for authorization.**

### 22.4. Log redaction

Never log full JWTs, API keys/HMAC secrets, cookies/session IDs, signed OSS URLs, payment payloads, or customer data. Log enough to diagnose root causes without creating a new PII store; configure SLS retention and permissions per policy.

## 23. Contract testing: OpenAPI alone does not make the backend compliant

A syntactically valid OpenAPI file does not guarantee Spring Boot/FC follows the contract. You need:

| Test | Objective | Example |
| --- | --- | --- |
| Schema lint | Parse, unique operationIds, valid references | Catch typos before import |
| Mock | Clients consume stub responses | Mobile SDK before backend is ready |
| Consumer contract | Backward compatibility | v1 clients do not break when v2 deploys |
| Backend integration | Route → Spring Boot → RDS/OSS | GET returns tenant's own order |
| Auth negative | No key, expired JWT, wrong `aud`, ungranted consumer | Deny |
| Network | VPC/SG → ACK/FC | No upstream 503s |
| Performance | p95/p99/QPS/DB connection budget | No overload |
| Resilience | Timeout, Pod eviction, no healthy endpoint | Proper error/rollback |
| Version | Path/Query/Header, v1/v2 | No route collision |
| Canary | 95/5, stable rollback | No data corruption |
| Observability | SLS/request ID/traces/alerts | Sufficient root-cause evidence |

### 23.1. Contract assertions

~~~json
{
  "id": "ord-demo-1001",
  "status": "PAID",
  "totalMinorUnits": 125000,
  "currency": "VND",
  "updatedAt": "2026-11-29T04:00:00Z"
}
~~~

Check field types, status enums, UTC timestamps, `totalMinorUnits >= 0`, and absence of other users' PII. This response **differs** from the earlier OpenAPI example using `total` number; it illustrates a **breaking change requiring versioning/migration**, not silently altering v1.

### 23.2. Mock success does not prove the backend runs

An API published in the **Mock scenario** can return 200 even when the ACK service has never been called. Before production, test **Single Service/Canary** against a real backend in staging, verifying `upstream_host` and business state.

## 24. CI/CD and managing API configuration as code

A release pipeline should not rely on manual edits in the production console:

~~~mermaid
flowchart TD
    PR["Git PR: OpenAPI + route policies"] --> LINT["OAS lint + validation"]
    LINT --> COMPAT["Compatibility + security tests"]
    COMPAT --> BUILD["Build Spring Boot/FC backend"]
    BUILD --> STAGE["Deploy backend staging"]
    STAGE --> APIG["Apply gateway config staging"]
    APIG --> E2E["Contract + auth + load smoke"]
    E2E --> REVIEW["Change approval"]
    REVIEW --> RELEASE["Deploy/publish production"]
    RELEASE --> CHECK["SLO/canary + rollback gates"]
~~~

### 24.1. Source of truth

| Artifact | Should version | Notes |
| --- | --- | --- |
| OpenAPI YAML/JSON | PR review, contract versions | Contains no credentials |
| Gateway instance/domain binding | Staging/prod configuration | Per-environment DNS/cert references |
| Operations/routes/services | Paths, HTTP methods, backend targets | Drift detection |
| Auth policies | Consumer types, claims, grants | Do not commit secrets |
| Throttling/WAF plugins | Algorithms, scope, safe limits | May require republishing |
| Canary weights | 95/5 with change record | Policy-based rollback |
| Client SDK | Generated from approved OAS | Do not publish stale SDKs |
| Smoke tests/runbook | Assertions and error codes | Test staging before prod |

Cloud-native API Gateway exposes Alibaba Cloud OpenAPIs/management actions for many settings. **Do not assume every setting has a Terraform resource or UI-equivalent automation**; check supported actions/schemas/Regions/engine versions before writing IaC. Any setting configured manually must have evidence and config drift detection.

### 24.2. Release strategy

1. Deploy backend v2 to ACK/FC without public traffic yet.
2. Apply gateway routes/policies to staging and smoke test.
3. Verify certs, DNS, RAM roles, SGs, and backend health.
4. Shift production canary to 5% with approval; watch error budget.
5. If thresholds are breached, shift traffic back to stable; do not merely revert Git if the gateway already changed.
6. Once stable, publish docs/SDKs and notify consumers.

### 24.3. Secrets in CI

AppKeys/HMAC secrets, JWT private signing keys, SSL private keys, and cloud AccessKeys do not belong in Git. CI identities should use RAM roles/STS or temporary credentials, separating staging/prod privileges. Audit who changes consumers, WAF, domains, and API routing; require approval for unpublish/delete.

## 25. API inventory and governance

When managing hundreds of operations, organizations need an **API catalog**:

| Metadata | Example |
| --- | --- |
| API ID/version | `retail-orders/v1` |
| Owner | `commerce-api` |
| Base path/method | `/shop`, GET/POST orders |
| Deployment | Gateway instance/Region/domain |
| Backend | ACK namespace/Service, FC, or fixed IP |
| Consumers | Partner IDs, mobile/web, reporting |
| Auth | JWT + scopes, HMAC for partners |
| Data class | Customer/order PII |
| SLO/quotas | p95/availability/QPS |
| Contract | OpenAPI link/commit/version |
| Deprecation | Sunset date and replacement |
| Logs/security | SLS Logstore, WAF policy |
| FinOps | Billing owner/cost allocation tag |

**An API catalog differs from a resource inventory**: one gateway instance serves many APIs, one Shared REST API can publish to multiple instances, and one backend serves many operations. Use owner/IDs for traceability.

### 25.1. Change risk levels

| Change | Risk level | Review |
| --- | --- | --- |
| Edit description/docs | Low | API owner |
| Add optional response field | Low/medium | Contract regression |
| Change base path/version usage | High | Consumer migration |
| Enable JWT on previously public v1 | High | Security + partner readiness |
| Cut quota by 10x | High | Capacity + consumer notice |
| Change instance-wide WAF/circuit breaker | High | SRE + maintenance |
| Delete active domain/unpublish | Very high | Formal change approval |

### 25.2. Scanning for shadow APIs

Identify endpoints receiving traffic with no owner, domains missing cert rotation, long-idle consumers, sunset v1 versions still receiving calls, and APIs set to **No Authentication**. Never automatically delete an API just because it had zero traffic for 7 days; partners may run monthly or quarterly jobs.

## 26. Proper deprecate, sunset, and unpublish process

**Deprecation** announces a contract will lose support; **sunset** is the scheduled termination date; **unpublish** is the technical action removing the API from service in a target scope. These three states are **distinct**.

### 26.1. Version sunset runbook

1. List v1 consumers and actual usage.
2. Publish v2 + migration guide, e.g., switching `total` to `totalMinorUnits`.
3. Announce deprecated/sunset dates and contact owners per contract.
4. Notify partners and collect acknowledgements or approved extensions.
5. Track v1/v2 request share and remaining v1 clients.
6. Only throttle down v1 under control if policies and notices permit.
7. Once gates are met, **unpublish the specific version/scope/instance**, without deleting the whole gateway.
8. Test v2, verify v1 behavior per contract, and update SDK/catalog.
9. Maintain a rollback window if policy permits; never delete business data just because an HTTP route is retired.

### 26.2. Sunset headers and HTTP standards

Standard HTTP deprecation/sunset metadata may be used via supported backend/gateway plugins, but **do not assume Cloud-native automatically injects these headers** when selecting Unpublish. Verify via integration tests and consumer docs.

### 26.3. Unpublish is not delete

Unpublishing a route does not delete RDS orders, OSS objects, or consumer credentials. During full retirement, domains/certs/backends/security resources must be cleaned up according to separate asset lifecycle and retention policies. **Do not conflate retiring an API with destroying data.**

## 27. Migration from Traditional API Gateway to Cloud-native

Alibaba Cloud's **Migrate to Cloud-native API Gateway (manual migration)** doc updated 14/08/2026 recommends exporting **OAS 3.0**, importing metadata, reconfiguring backends/consumers/policies, testing, and shifting DNS gradually.

### 27.1. Metadata mapping

~~~text
Traditional:
  API Group: shop-group
    API: GET /orders/{id}
    API: POST /orders
    Environments: TEST / PRE / RELEASE
    Apps: AppKey / AppSecret

Cloud-native:
  Shared REST API: shop-group
    Operation: GET /orders/{id}
    Operation: POST /orders
    Separate gateway instances for staging/production
    Consumers: API key / JWT / HMAC plus authorization
~~~

**API group → REST API** and **API → operation** are the primary mappings, while stages, plugins, backend signatures, quotas, and domain publishing **do not map 1:1**.

### 27.2. Migration checklist

| Workstream | What to check |
| --- | --- |
| Inventory | Groups, APIs, stages, domains, certificates, Apps, plugins, traffic |
| Capability gaps | Marketplace integrations, anti-replay, OCSP, wildcard domain parameters, backend support |
| OpenAPI | Export standard OAS 3.0 per guidelines |
| Network | Cloud-native instance in backend-reachable VPC; ENI/SG/CEN/PrivateLink |
| Backend | VPC auth → fixed address/DNS, ACK/Nacos/FC where supported |
| Identity | Secure consumer credentials/auth policies/grants |
| Routing | URL/headers/body transformation if mappings change |
| Limits | Benchmark RPS/p95, quotas, throttling |
| Publishing | Shared REST API/operations/instances/domain |
| Monitoring | SLS/ARMS, baseline per operation |
| Cutover | DNS TTL, staged traffic, rollback |

### 27.3. Cases not to migrate mechanically

2026 migration documentation highlights scenarios **not yet recommended for migration** based on capabilities at publication: Alibaba Cloud Marketplace, OCSP or `ssl_client_s_dn` pass-through, wildcard domain parameters, and anti-replay. Some Traditional direct backend integrations such as **EventBridge, OSS, Dataphin/DMS** lack direct equivalents in the Cloud-native migration matrix. You may need an FC/ACK adapter or architectural change; check feature availability by engine version/Region before deciding.

### 27.4. Gradual DNS cutover

1. Create Cloud-native instance/cert/domain in the right VPC.
2. Import OAS 3.0, map operations, verify backend path rewrites.
3. Configure consumers/grants and negative auth tests.
4. Send controlled traffic to the new endpoint and compare responses.
5. Lower DNS TTL **before** cutover per DNS policy, keeping the old gateway during the window.
6. Shift a portion of traffic using an approved DNS/client routing mechanism and measure SLOs.
7. Shift 100% when criteria pass; continue monitoring legacy gateway traffic.
8. Decommission Traditional before the discontinuation deadline after sign-off.

**DNS does not guarantee every client obeys TTL**: mobile apps/CDNs/keep-alive connections or partners hardcoding IPs can be slow to switch. Inventory callers and verify usage longer than one TTL window.

## 28. Troubleshooting runbook: distinguishing gateway, network, and backend

| Symptom | Potential failing layer | Checks |
| --- | --- | --- |
| DNS NXDOMAIN, wrong host | DNS/domain | Record/zone, custom domain binding |
| TLS handshake/cert expired | Certificate/SNI | Cert hostname/chain/expiry, TLS policy |
| 404 route not found, `NR` | Gateway routing | Host, base path, version, operation/method |
| 405 or route mismatch | API contract | Method/operation path and version usage |
| 401 after enabling auth | Missing/invalid credentials | Consumer, JWT signature/issuer/aud, API key |
| 403 despite valid token | Consumer grant or backend ACL | Auth policy + tenant permission |
| 429 | Rate-limit plugin/quota | Consumer identity, node count, policy scope |
| 503 with `UH` | No healthy upstream | ACK endpoints/readiness, service discovery |
| 503 with `UC` | Upstream connection closed | Idle timeout, backend restarts/network |
| 502/504 | Network/connection/timeout | SG, route, proxy timeout, application timeouts |
| API returns mock 200 | Publish scenario | Mock vs real backend |
| 200 but wrong data | Business/schema/cache | Backend request/response, RDS state |
| v2 not taking effect | Publish/config scope | Shared/instance API, republish, version header |
| Canary v2 gets 100% | Rule order/weights/tag | Percent weights, default route/match |
| No tracing | Request ID config or log delivery | `EnableGenerateRequestId`, ARMS/SLS |
| WAF false positive block | WAF policy | WAF event logs, allowlist/review |
| Unexpected cost spike | Gateway/DataProcess/Internet/SLS/WAF | Billing breakdown, retries, response size |

### 28.1. Investigation order

1. Collect **UTC timestamp, Region, instance ID, domain, method/path, API version, consumer ID, request ID** (without storing secrets).
2. Triage **DNS/TLS** before inspecting the application.
3. Check **gateway route match** and `response_code_details` in SLS.
4. Check **consumer authentication/authorization**, policies, and publish status.
5. Check **upstream_host**, route destination, VPC/SGs, ACK Endpoints, FC permissions.
6. Inspect **latency breakdown/traces**, backend logs, RDS/OSS dependencies.
7. If failures coincide with a release, diff configs, backend versions, canary weights, and certificate changes.
8. Apply the **smallest approved rollback**: route weights, policy, or backend release.
9. Verify positive/negative smoke tests, SLOs, business correctness, and cost.
10. Document postmortem owner/action items; never just raise rate limits to hide 429s and trigger an RDS outage.

### 28.2. Distinguishing network from policy

If a **tokenless GET** returns 401, the route/backend may be completely healthy; do not edit SGs. If a token is valid but returns 503 `UH`, check service discovery/readiness rather than changing the JWT secret. If `route_not_found` appears, verify hostname/base path/version/HTTP method before opening backend logs.

### 28.3. Never leave sensitive debug logging enabled indefinitely

To inspect request bodies, sample only with approval, redact tokens/PII, cap retention, and secure the Logstore. Full-traffic debug mode can spike SLS bills and create data exposure risks.

## 29. FinOps: gateway costs are more than just API call counts

**Cloud-native API Gateway – Billing overview** (18/06/2026) describes three major components for dedicated instances: **gateway instance fees, data processing fees, and Internet traffic fees**. A gateway instance includes integrated load-balancing capability; auxiliary costs can still arise depending on architecture.

~~~text
Total API serving cost ≈
    Cloud-native gateway instance hours/subscription
  + gateway data processing
  + Internet data transfer / network services
  + WAF 3.0 service usage
  + SLS ingest/storage/query + ARMS traces
  + ACK/ECS/FC backend compute
  + RDS/OSS/downstream requests
  + retries, excess traffic, canary double-serving
  + TLS certificates/domain management as applicable
~~~

**Pricing varies by Region, gateway spec, billing mode, edition, and traffic**; do not hardcode USD/hour prices from one region into docs. Use the Billing Console, cost allocation tags, budgets, and forecasts before creating instances.

### 29.1. Calculating traffic on a route

Suppose an API handles **200 req/s** continuously, average response size is **10 KiB**, and we calculate response egress alone for simplicity:

\[
200 \times 10 \times 86{,}400 = 172{,}800{,}000\ \text{KiB/day}
\approx 164.8\ \text{GiB/day}.
\]

That covers **response payload only**, before headers, inbound requests, protocol overhead, compression, retries, logs, cross-zone traffic, and billing rules. Growing response payloads from 10 to 100 KiB can increase egress nearly **10x** even with identical API call counts.

### 29.2. Reducing costs without breaking API SLOs

- Use pagination and return only needed fields; avoid oversized full RDS objects.
- Cache **public/non-sensitive GET** responses with proper invalidation/vary rules; never cache private data under the wrong key.
- Rate-limit abusive clients to protect the gateway and backend.
- Optimize compression where beneficial (check gateway engine support and CPU cost).
- Scale the gateway based on real metrics rather than provisioning the largest spec solely for a short spike.
- Tune verbose logging/tracing sample rates while preserving sufficient security evidence.
- Strictly separate staging and production resources, cleaning up **sandbox gateways** post-lab upon approval.

### 29.3. Hidden cost of retry storms

If an app retries 3 times per 503, 1,000 original req/s can amplify into 4,000 attempted req/s; the gateway, ACK/FC, RDS, and SLS all absorb the load. Rate limits and retry budgets **cut both costs and downtime**, not just improve performance.

## 30. Case study: retail platform exposing APIs to mobile and shipping partners

**Assumed context:** the application has 20,000 concurrent users during a flash sale; checkout API runs Spring Boot on ACK, RDS MySQL stores orders, FC emits `order.created` events, and shipping partners only view status for orders assigned to them. The public API `api.shop.example.test` must:

- Never leak customer data across tenants/partners.
- Allow legacy clients to stay on v1 during v2 upgrades.
- Throttle each partner's traffic while protecting RDS against spikes.
- Canary checkout v2 backend with minute-level rollback if SLOs degrade.
- Log enough for diagnostics without storing JWTs/API keys/PII.
- Report QPS/latency/errors, cost, and owners per operation.

### 30.1. APIs and permissions

| Operation | Consumer | Auth | Backend | Risk level |
| --- | --- | --- | --- | --- |
| `GET /shop/v1/products/{sku}` | Mobile/web, possibly public per policy | Public/cache or auth per type | Catalog ACK + Tair | Low/medium |
| `GET /shop/v1/orders/{id}` | Logged-in user | JWT + backend ownership | Order API ACK/RDS | High, PII |
| `POST /shop/v1/orders` | Logged-in user | JWT + idempotency key | Checkout ACK/RDS | High, write/duplicate |
| `GET /shop/v1/orders/{id}/status` | Shipping partner | HMAC/consumer grants + backend partner ACL | Order API ACK/RDS | High |
| `POST /shop/v1/jobs/export` | Internal ops | Strong auth/role | FC/EventBridge async workflow | High, data exfiltration |

### 30.2. Architecture

~~~mermaid
flowchart LR
    CLIENT["Mobile/web/partners"] --> DNS["Custom HTTPS domain"]
    DNS --> GW["Cloud-native API Gateway"]
    GW --> POL["JWT/HMAC + quotas/WAF"]
    POL --> ROUTE{"Operation routing"}
    ROUTE --> CAT["Catalog service ACK"]
    ROUTE --> ORDER["Order service ACK"]
    ROUTE --> EX["Export adapter FC"]
    CAT --> CACHE["Tair cache"]
    ORDER --> DB["RDS MySQL"]
    ORDER --> EVT["EventBridge order events"]
    EX --> OSS["OSS restricted exports"]
    GW -. "Log delivery" .-> SLS["SLS"]
    ORDER -. "Traces" .-> ARMS["ARMS"]
~~~

### 30.3. Capacity planning

Assume checkout benchmarks show each ACK Pod handles **75 POST orders/s** before p95 degrades significantly, and HPA maintains 8 Pods at steady state:

\[
8 \times 75 = 600\ \text{POST/s theoretical}.
\]

This is an illustrative upper bound, not a provider-guaranteed throughput. A safe design might cap at **400 POST/s route-wide** and **20 POST/s per consumer** depending on traffic characteristics, paired with queuing/backpressure for a graceful UX. You must check **RDS connection pools, lock contention, and real checkout data**; gateway autoscaling does not scale RDS.

### 30.4. Canary v2 and rollback gates

| Stage | Traffic v1/v2 | What to measure | Advance when |
| --- | --- | --- | --- |
| Staging | Test 100% v2 | Contract/security/DB semantics | All tests pass |
| Prod canary | 95/5 | 5xx, p95, duplicate orders, RDS locks | SLOs do not degrade |
| Prod expanded | 80/20 | Metrics per backend version | Stable over defined window |
| Prod majority | 20/80 | Traffic shape, caches, downstream | Consumer correctness |
| Prod stable | 0/100 | Longer-term SLO + cost | Release sign-off |
| Rollback | 100/0 | Stop v2 errors, preserve data correctness | Approved or emergency policy |

If v2 introduces an incompatible DB migration, route rollback is insufficient. Apply **expand schema first → deploy compatible backend → contract switch → remove old fields later**.

### 30.5. Simulated incident walkthrough

During the 20% canary, `POST /orders` sees rising 504s and customer retries:

1. Operation p95 climbs and error budget alerts fire on the gateway dashboard.
2. SLS shows elevated upstream latency on backend v2, with no 401/403 spikes.
3. ARMS reveals v2 holds RDS transactions open too long; roll v2 weights back to 0.
4. Check the **idempotency ledger** to confirm no duplicate orders were created when clients lost responses.
5. Reconcile orders and `order.created` events without blindly re-emitting.
6. Record the incident report, fix transaction/SQL code, and re-run staging and canary.

This case shows **API management, application transactions, security, and observability** must work together; a "healthy" gateway dashboard does not prove business outcomes are correct.

## 31. Spring Boot backend: boundary between gateway and authorization

The gateway authenticates consumers/JWTs and can forward identity context; to ensure **business ACLs** are always enforced, the backend can independently verify JWTs via Spring Security OAuth2 Resource Server or use a **trusted identity channel** built with mTLS/header hardening. The sample below illustrates the backend validating JWTs directly:

~~~java
// Illustrative imports for Spring Boot 3 + Spring Security OAuth2 Resource Server.
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/internal/orders")
public final class OrderController {
    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{orderId}")
    public ResponseEntity<OrderDto> getOrder(
            @PathVariable String orderId,
            @AuthenticationPrincipal Jwt jwt) {
        // jwt.subject must be verified by the Spring Security filter chain.
        // Business layer checks ownership using verified identity.
        String userId = jwt.getSubject();
        return orderService.findVisibleOrder(userId, orderId)
                .map(ResponseEntity::ok)
                .orElseGet(() -> ResponseEntity.notFound().build());
    }
}
~~~

**Undeclared dependencies in snippet:** `OrderService` and `OrderDto` are application domain types; the app must enable Spring Security resource-server JWT validation with appropriate issuer/JWKS/audience settings. Do not copy the snippet expecting it to run without configuration.

### 31.1. Safe data-layer queries

~~~sql
-- Predicate MUST take userId/tenantId from the verified identity context.
SELECT order_id, status, total_minor_units
FROM orders
WHERE order_id = :orderId
  AND owner_user_id = :verifiedUserId;
~~~

Use **parameter binding** via JDBC/JPA instead of string concatenation; verify partner roles if accessed by `partnerId`. For complex multi-tenancy, use row-level security/ABAC as designed rather than relying on user IDs being "hard to guess."

### 31.2. Preventing gateway bypass

If `order-api` is publicly exposed directly via an ACK LoadBalancer alongside the Gateway, attackers can call the backend directly to **bypass rate limits and WAF**. Protect services with private ingress/SGs allowing only gateway ENIs/subnets; the backend must still authenticate requests. Never rely on "hiding the IP" as the sole security layer.

### 31.3. Health endpoint

~~~java
@RestController
public final class HealthController {
    @GetMapping("/internal/health/ready")
    public ResponseEntity<Void> ready() {
        // In practice: readiness is managed by Spring Boot Actuator/K8s probes.
        return ResponseEntity.ok().build();
    }
}
~~~

The snippet only illustrates the URI; it does not prove RDS/OSS are healthy. Production should use **Spring Boot Actuator readiness/liveness**, verify upstream health policies, and avoid overly heavy dependency probing that marks all Pods unready during a brief RDS latency spike.

## 32. Lab 1: OpenAPI contract design and migration testing without cloud resources

**Objective:** practice API-first design without creating billable gateway instances.

1. Use the OpenAPI spec in section 7 as `v1`, validating all `operationId`s, references, and status codes with any organization-approved OpenAPI validator.
2. Define a mobile consumer calling `GET /orders/{id}` and a partner calling `GET /orders/{id}/status`.
3. Specify JWT scopes/consumer grants and **resource-level ACLs** for each operation.
4. Add `409` when `Idempotency-Key` is reused with a different body.
5. Create a v2 contract changing `total` to `totalMinorUnits`; keep v1 unchanged.
6. Build a **compatibility matrix**: v1 clients receive v1, v2 clients receive v2; test missing fields, unknown enums, and wrong content types.
7. Document owner, data classification, SLA, rate policy, deprecation notice, and rollback strategy in the API catalog.

### 32.1. Deliverables

| Deliverable | Criteria |
| --- | --- |
| OpenAPI v1/v2 | Validly parses, no credentials, unique operationIds |
| Security matrix | Includes 401/403/IDOR negative tests |
| Compatibility matrix | Preserves v1 contract |
| Publish plan | Clear staging/prod, Path/Query/Header versioning |
| Deprecation notice | Includes replacement, owner, time window, contact |
| Cost note | Identifies gateway/egress/SLS/WAF/backend fees |

**No Alibaba Cloud account login is required** to complete this lab.

## 33. Lab 2: REST API sandbox on Cloud-native Gateway

**Prerequisites:** sandbox account with approved budget and permissions; gateway instance, VPC/vSwitch, an **ACK/FC/fixed endpoint backend containing synthetic data only**, and approved sandbox domain/cert. Never create production gateways or public DNS without authorization.

### 33.1. Procedure

1. Select the appropriate Region and verify billing/capacity budgets.
2. Use **Cloud-native API Gateway → Instances** to inspect/create a sandbox instance per permissions.
3. Bind VPC/vSwitch/SGs and a backend service source such as an **ACK Service** or Function Compute.
4. Verify backend readiness over the private network; do not expose the backend publicly.
5. Create a sandbox HTTPS domain (if applicable) with a valid certificate.
6. Create a **Shared REST API** `retail-orders-lab`, base path `/shop`, and **Path** version usage.
7. Add operations `GET /health` or `GET /orders/{orderId}` pointing to the sandbox backend.
8. In staging, configure a consumer auth policy and create/authorize a sandbox consumer.
9. **Publish** the API to the right sandbox instance/domain; test responses with valid and invalid auth.
10. Inspect **SLS access logs, gateway response code, upstream host**, and latency.
11. Record the publish description, operation IDs, screenshots, and rollback configuration.

### 33.2. Placeholder curl example

~~~bash
# Fake address: replace with your approved sandbox domain.
curl --fail-with-body --silent --show-error \
  -H "Authorization: Bearer <SANDBOX_TOKEN_REDACTED>" \
  -H "Accept: application/json" \
  "https://api.example.test/shop/v1/orders/ord-demo-1001"
~~~

**This is an illustrative request**; the placeholder token is invalid and `example.test` is not a real resource. `curl --fail-with-body` requires a supporting curl version; otherwise omit the flag and check the HTTP status separately. When auth policies use API key/HMAC, substitute request signing/headers per gateway/SDK docs; never put secrets in query strings.

### 33.3. Environment cleanup

Sandbox gateways, services, domain/cert bindings, and logging can incur charges. Delete **only lab-scoped resources not serving anyone else** after owner approval; never delete shared-environment instances or clusters.

## 34. Lab 3: verifying consumer authorization and preventing IDOR

**Objective:** demonstrate that a `valid token` is different from `authorized to view an order`.

Synthetic dataset:

| Account | Tenant | Order |
| --- | --- | --- |
| user-A | tenant-a | ord-a-001 |
| user-B | tenant-b | ord-b-001 |
| partner-P | shipping-p | Allowed to view status of ord-a-001 per assignment |

### 34.1. Tests

1. Call GET order without credentials: expect **deny**.
2. Tamper one byte in JWT signature: deny.
3. Expired JWT or wrong `aud`: deny.
4. Valid JWT for user-A calling `ord-a-001`: 200 if valid owner.
5. Valid JWT for user-A calling `ord-b-001`: 403/404 per contract, **zero PII leaked**.
6. Partner-P with consumer grant on status endpoint calling shipping address detail endpoint: deny.
7. Unauthorized consumer for API: deny even with valid JWT/token.
8. Inject fake `X-User-Id: user-B`, verify gateway/backend do not trust the header.
9. Rotate API key/HMAC secret and verify old credentials are revoked per policy.
10. Verify logs contain no raw JWTs/secrets.

### 34.2. Conclusion to record

Clearly separate **gateway validates caller**, **gateway grants allowed operation**, and **backend validates ownership/tenant/business rule**; API Gateway alone does not provide IDOR protection over RDS data.

## 35. Lab 4: QPS limiting and verifying 429s without heavy load

**Prerequisites:** sandbox gateway and mock backend; **do not** send 10,000 req/s to test. This exercise can be calculated in a spreadsheet if no account is available.

### 35.1. Planned setup

| Item | Assumed lab value |
| --- | --- |
| Gateway nodes | 2 |
| Route QPS limit | 10 requests/s total per policy |
| Per-consumer limit | 3 requests/s for `sandbox-client` |
| Backend capacity | At least 30 req/s for `/health` in sandbox |
| Test duration | 10–20 seconds with approval |
| Expected exceeded requests | 429 or policy-specific rejection |
| Alert | Per-consumer 429 spike during test window |

**Real testing is required** because per-node QPS rounding and policies/plugins vary by engine version. With a gateway-level limit of 10 and 2 nodes, theoretical allocation is 5 QPS/node; actual request distribution can be uneven.

### 35.2. Practice steps

1. On the sandbox route, configure a low QPS limit and consumer-specific policy if supported.
2. Send a few valid requests per second to confirm no unintended throttling.
3. Increase to 4–6 requests/second from **one** consumer for 10–20 seconds; never ramp unlimited concurrency.
4. Observe 429s and response fields; compare against upstream logs to confirm blocked requests did not reach the backend.
5. If an exact global cap is needed, evaluate the Redis-backed cluster plugin and test per docs.
6. Disable/restore test policies after completion, recording results and billing impact.

**Never** run real load tests to "burn" a gateway instance or overload shared RDS.

## 36. Lab 5: 95/5 canary and controlled rollback

**Objective:** practice release management when both stable and canary backends already exist in the sandbox.

1. Prepare `orders-stable` and `orders-canary`, each returning a distinct test header (`X-Backend-Version`) with no PII.
2. Verify staging routing to each backend and health checks.
3. In the **By Percentage** Publish scenario, set 95% stable + 5% canary; sum=100.
4. Send a bounded **low-rate** batch of requests, e.g., 100–200 calls across multiple windows, recording actual distribution. **5% is only an expected ratio over large samples**, not a guarantee of exactly 5 out of 100 calls.
5. Compare p95/5xx per backend; test a canary returning 500 to observe alerts.
6. When canary fails, revert weights to 100/0 or route to stable per approved policy and verify traffic.
7. Record publish history, release description, and configuration version.
8. Do not delete the canary backend if other clients/deployments still rely on it.

### 36.1. Extension exercise

If v2 must change `order_amount` from `DOUBLE` to `DECIMAL`, design an **expand-and-contract** migration so stable v1 continues reading/writing during the rollback window; explain why simply adjusting gateway weights does not restore the old schema.

## 37. Lab 6: Traditional Gateway migration tabletop exercise

**Objective:** draft a migration plan **without** creating a new Traditional gateway or changing real DNS.

### 37.1. Mock inventory

~~~text
Traditional API Group: delivery-partners
  APIs:
    GET /shipping/{orderId}/status
    POST /shipping/callback
  Environments: TEST, RELEASE
  Caller identity: AppKey/AppSecret signature
  Backend: ECS private via VPC authorization
  Domain: partners.example.test
  Plugin: throttling + request mapping
  Business requirement: callback must be replay-protected
~~~

### 37.2. Exercise

1. Map `delivery-partners` to a **Cloud-native Shared REST API** and two operations.
2. Decide on **staging/prod instances** replacing Traditional environments.
3. Draft **standard OAS 3.0** export/import on paper; document route parameters needing transformation.
4. Choose a fixed address/DNS service for ECS, checking ENI/vSwitch/SG.
5. Design consumer HMAC/JWT grants; evaluate **replay protection** since migration docs note a gap at publication.
6. Describe how to implement **nonce+timestamp+dedup** at the backend if non-replay guarantees are needed.
7. Design staged DNS cutover, parallel metrics, and rollback.
8. Estimate instance/SLS/WAF/network billing and schedule Traditional retirement prior to **21/09/2027 (UTC+8)** assuming the deadline remains unchanged.

### 37.3. Expected deliverable

A migration plan is **not** just an endpoint mapping table; it must cover **consumer migration, anti-replay behavior, security, networking, domains/certificates, versioning, rollback, and observability**. Product discontinuation dates must be re-verified on official pages prior to release.

## 38. API lifecycle acceptance test matrix

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| A01 | Create API with valid name/base path | REST API definition created in proper scope |
| A02 | Add GET `/orders/{id}` | Unique method/path within API |
| A03 | Add duplicate method/path | Rejected or blocked by validation |
| A04 | Request/Response Definition has `minLength` | Does **not** auto-validate at runtime without plugin/backend |
| A05 | Import malformed OpenAPI | Precheck reports error |
| A06 | Shared API enables version management | Supports Path/Query/Header usage per config |
| A07 | Instance-scoped API attempts Add Version | Unsupported per current docs |
| A08 | Publish Shared API to staging instance | Route active only on selected instance/domain |
| A09 | Publish without bound backend service | Cannot serve production traffic successfully |
| A10 | Domain DNS does not point to gateway | Clients cannot reach API despite Publish |
| A11 | HTTPS cert wrong hostname/expired | TLS handshake rejected/warned |
| A12 | ACK backend in private VPC with wrong SG | Network/upstream failure; do not fix via auth |
| A13 | ACK service source endpoints stale | Check discovery/health/refresh |
| A14 | Mock response returns 200 | Must not be treated as real backend running |
| A15 | Missing/expired/wrong-audience JWT | Auth deny |
| A16 | Valid JWT but consumer unauthorized | Cannot call API |
| A17 | Authorized consumer calls another tenant/order | Backend ACL rejects, no PII leaked |
| A18 | Client sends fake `X-User-Id` | Does not bypass backend identity |
| A19 | API key/HMAC secret rotated | Old key loses access per policy |
| A20 | HTTPS gateway with HTTP backend | Must assess upstream TLS separately |
| A21 | Enable route-level WAF | Check Region/cost/restart impact |
| A22 | Gateway throttling QPS=1001, 2 nodes | Local distribution rounds up per docs |
| A23 | Header rate limiting using untrusted tenant header | Cannot bypass quotas |
| A24 | Traffic exceeds quota | 429/policy rejection; backend protected from overload |
| A25 | No healthy upstream endpoints | 503/UH observed and runbook triggered |
| A26 | Upstream connection closes early | 503/UC or corresponding error |
| A27 | Host/path/version mismatch | 404/NR route_not_found |
| A28 | POST order times out after DB commit | Idempotency prevents duplicates |
| A29 | Canary 95/5 | Weights=100; verify actual distribution |
| A30 | Canary v2 fails | Roll back route to stable and verify |
| A31 | Breaking backend DB migration | Gateway rollback does **not** rescue data automatically |
| A32 | Gateway plugin changed without republish | Check publish/enable semantics per policy |
| A33 | Publish history records release | Recent evidence available, not unlimited backup |
| A34 | SLS access log enabled | Can query route flags/status, incurs SLS cost |
| A35 | Request ID across gateway/ACK/FC | Traces joinable or remediation planned if missing |
| A36 | Logs contain JWT/query PII | Blocked by security review |
| A37 | API v1 Deprecated while clients still active | Notice and migration plan in place, no premature unpublish |
| A38 | Unpublish v1 | v2 still operates in scope, data untouched |
| A39 | Traditional Group exported to OAS 3.0 | Accurate API→operation mapping |
| A40 | Traditional Stage to Cloud-native | Separate instances; no fake Stage object |
| A41 | Traditional uses anti-replay | Compatibility gap resolved before cutover |
| A42 | API cost exceeds budget | Breakdown across gateway/data/egress/WAF/SLS/backend |
| A43 | Scale gateway while RDS saturated | Tune quotas/concurrency to match backend |
| A44 | Release lacks owner/rollback | Block production approval |
| A45 | Gateway instance/domain deletion outside sandbox | Blocked without explicit production change |

**Acceptance evidence** includes `API ID`, `Operation ID`, Region, instance, domain, OAS hash/version, backend service, consumer/policy grants, timestamps, HTTP status, request ID, SLS fields, p95/p99, data correctness, and costs. **Never** sign off solely from a screenshot showing API Publish succeeded.

## 39. Pre-production API Gateway checklist

### 39.1. Product and network

- [ ] **Cloud-native API Gateway** chosen for new APIs; no new Traditional purchases after cutoff.
- [ ] For existing Traditional gateways, migration plan and deadline tracking in place.
- [ ] Region, VPC/vSwitch, and gateway instance spec align with backend and billing.
- [ ] Gateway has service discovery/FC invoke permissions under least-privilege policy.
- [ ] ACK/Nacos/FC/fixed endpoint service registered, health checks configured, and network SGs open.
- [ ] Backend not publicly accessible bypassing the gateway outside approved paths.
- [ ] Custom domain/DNS/SNI/TLS cert valid, rotation configured, HTTPS-only.
- [ ] If Mainland China domain, ICP requirements resolved.

### 39.2. Contract and version

- [ ] API-first OpenAPI spec linted/reviewed, free of secrets or real PII samples.
- [ ] Unique paths/methods/operationIds, clear request/response/error schemas.
- [ ] Remember **Operation definitions do not auto-validate payloads at runtime**.
- [ ] Shared vs Instance-scoped REST API chosen based on versioning needs.
- [ ] Path/Query/Header version usage tested through the real gateway.
- [ ] Breaking changes have a new version and migration notice.
- [ ] SDK/docs generated from the approved version, not stale drafts.
- [ ] Deprecation and sunset policy, owner, and consumer inventory established.

### 39.3. Security and policy

- [ ] Consumer JWT/API key/HMAC policy configured and **consumers properly authorized**.
- [ ] Valid JWT does not imply access to every record; backend enforces tenant ACLs.
- [ ] Auth secrets stored in a secret store, rotated, never exposed in Git/SLS.
- [ ] Public `X-User-Id` never used as an identity source.
- [ ] Rate/concurrency/timeout budgets aligned with backend capacity and client categories.
- [ ] Rate keys non-spoofable; local vs cluster limit semantics understood.
- [ ] Appropriate WAF/CORS/security plugins configured; CORS not mistaken for authentication.
- [ ] POST APIs implement idempotency and bounded retries; no double charges/orders.
- [ ] RDS/OSS data policies and retention complied with.

### 39.4. Release and observability

- [ ] Staging gateway/instance isolated from production; VPC backend path tested.
- [ ] Publish scenarios/weights/route conditions reviewed; canary sum=100%.
- [ ] Change ticket, OpenAPI commit, route policy, backend version, and rollback path recorded.
- [ ] Track recent publish history and keep configs in version control.
- [ ] Contract + security + load + failure + rollback tests passed.
- [ ] SLS log delivery enabled per policy; tokens/PII masked and retention set.
- [ ] Trace/request IDs link gateway and backend; ARMS/SLS access properly scoped.
- [ ] Alerts configured for 5xx/429/p95/no healthy upstream/cert expiry/consumer abuse.
- [ ] Budgets and tags set for gateway/data/egress/WAF/SLS/ACK/FC/RDS billing.
- [ ] Runbook covering DNS/TLS through auth/routing/upstream, incident owner, and SLA.
- [ ] Never unpublish or delete production without approval and verified consumer migration.

## 40. Common pitfalls

| Pitfall | Consequence | Correct design |
| --- | --- | --- |
| "Traditional API Gateway should still be purchased for new production" | End of new purchases and upcoming EOL | Cloud-native is the primary path |
| "Cloud-native has TEST/PRE/RELEASE Stages like Traditional" | Broken environment config | Separate gateway instances/domains |
| "A legacy API Group is a new operation" | Wrong route mapping | API Group → REST API, API → operation |
| "Instance-scoped API supports Add Version like Shared" | Missing menu/feature | Use Shared API if version management is needed |
| "Enabling OpenAPI schema makes the gateway auto-validate all JSON" | Invalid input passes gateway | Configure backend/plugin validation |
| "Publishing means DNS/certificates and backend are automatically ready" | Clients cannot connect | Test DNS/TLS/network |
| "Gateway HTTPS means backend is also HTTPS" | Upstream hop may be plaintext | Upstream TLS/mTLS per policy |
| "API key in frontend is safe because of HTTPS" | Key exposed in app bundle | User login JWT/IdP; private secrets server-side |
| "Valid JWT = allowed to read every order" | IDOR/tenant leakage | Backend ACL/ABAC |
| "Enabling consumer auth needs no consumer grants" | API blocked | Bind authorization |
| "HMAC always prevents replay" | Replayed POST/payment | Timestamp/nonce/dedup per capability |
| "Any tenant ID header works as a rate-limit key" | Callers change ID to bypass quota | Verified claims/consumer |
| "CORS secures the API" | Curl/server clients still access it | Auth and resource permissions |
| "WAF replaces SQL validation" | SQL injection/logic bugs exposed | Parameterization + WAF |
| "Gateway QPS limit is always exact global on multi-node" | Quota skew per node | Test local vs cluster algorithms |
| "Gateway autoscaling prevents RDS bottlenecks" | DB saturated | End-to-end capacity budget |
| "Retrying POST after 504 is always safe" | Duplicate orders/payments | Idempotency ledger |
| "Canary rollback restores database schema" | v1 fails reading new data | Expand-and-contract |
| "Mock 200 proves the real backend was called" | Network failures missed | Staging real-upstream tests |
| "X-Forwarded-For from Internet is always trustworthy" | Spoofed client IP | Trusted proxy rules |
| "We can debug any 503 without access logs" | Cannot pinpoint upstream/response flags | SLS + request ID |
| "Publish History keeps every version forever" | Lost rollback config | Source control and backups |
| "Unpublishing v1 means deleting v1 data" | Confuses API lifecycle with data lifecycle | Decommission layer by layer |
| "Cloud-native migration is just swapping DNS" | Broken auth/routes/replay/security | Metadata, network, capability gap review |
| "The gateway is the sole cause of 502/503" | Fixing the wrong layer | Route flags, network, health, backend logs |
| "Enabling WAF integration means WAF 3.0 is free" | Surprise bill | WAF service billed separately |
| "Free SLS shipping means SLS is free" | Log ingest/storage/query fees | Logs FinOps |
| "An API with 0 requests for 7 days can be deleted" | Monthly partner jobs break | Consumer inventory and sunset notice |

## 41. Self-check questions

**1. How do API Gateway and ALB differ?** ALB distributes HTTP traffic and routing; Cloud-native API Gateway adds an **API lifecycle, operations/consumers/versioning/auth/plugin policies** governance layer.

**2. Which gateway does Alibaba Cloud prioritize for new APIs in 11/2026?** Cloud-native API Gateway; Traditional has a discontinuation schedule.

**3. When does Traditional API Gateway completely cease service per the 2026 announcement?** **21/09/2027 00:00 UTC+8**; re-verify when deploying.

**4. What does a Traditional API Group correspond to in Cloud-native?** A REST API; each legacy API corresponds to an operation.

**5. Does Cloud-native have TEST/PRE/RELEASE Stages like Traditional?** No; isolate via instances/domains/backend resources.

**6. How does a Shared REST API differ from an Instance-scoped REST API?** A Shared definition outside an instance can publish to multiple instances and supports version management; instance-scoped is isolated inside one instance and lacks Add Version per current docs.

**7. Which version usages are supported by Cloud-native Shared REST API?** Path, Query, or Header when version management is configured.

**8. With base path `/shop`, Path version `v1`, and operation `/orders/{id}`, what is the public path?** `/shop/v1/orders/{id}` on the published domain.

**9. Does a REST operation's Request Definition automatically validate JSON bodies at runtime?** No; it primarily drives SDKs/docs, so backend/plugin runtime validation is required.

**10. How does consumer authentication differ from consumer authorization?** Auth verifies the caller; authorization permits that consumer to invoke selected APIs.

**11. Does a valid JWT let user-A view user-B's order?** No; the backend must enforce ownership/tenant checks.

**12. Does HMAC automatically guarantee anti-replay?** No, you must handle nonces/timestamps/dedup and check actual capabilities.

**13. Should an API key be placed in a JavaScript bundle?** No, it can be read and abused.

**14. Does CORS block curl from calling an API?** No; CORS is a browser policy.

**15. Is rate-limiting by a client-supplied `X-Tenant-ID` safe?** No, use verified consumers/identities.

**16. With Gateway QPS=1001 across two nodes, how much might policy calculate per node?** 501 QPS/node per the rounding rule in docs.

**17. Why distinguish local vs cluster rate limits?** Local counters and traffic distribution can cause total requests to differ from an exact global threshold.

**18. What should a client do upon receiving 429?** Bounded retry/backoff per contract and `Retry-After` if present; do not flood.

**19. When POST /orders times out after DB commit, how do you prevent duplicates?** The server stores `Idempotency-Key` + request fingerprint and result within the transaction.

**20. Does a 95/5 canary mean exactly 5 out of every 100 requests always go to v2?** No; it is an expected ratio over a sufficiently large sample.

**21. If a canary corrupts the RDS schema, is routing traffic back to stable enough?** No; you need backward-compatible migrations and a data rollback plan.

**22. What does SLS `response_flags = NR` indicate?** The request matched no route; check host/base path/version/method.

**23. What do `UH` and `UC` suggest?** `UH` no healthy upstream; `UC` upstream connection closed per FAQ.

**24. Is SLS log delivery completely free for the gateway?** No; SLS storage/query/ingest still incur charges.

**25. Why are request IDs/traces needed?** To correlate gateway errors with ACK/FC/DB calls for root-cause analysis.

**26. What happens if an API is published before DNS is configured properly?** Clients still cannot reach the intended endpoint.

**27. Does enabling HTTPS on the gateway encrypt the hop to ACK?** Not automatically; configure upstream TLS separately.

**28. How many records does Publish History keep per 08/2026 docs?** The **last 10 publication records**.

**29. Does unpublishing delete RDS orders?** No; API lifecycle and data lifecycle are separate.

**30. What are the main cost components of a dedicated Cloud-native Gateway?** Instance fees, data processing, Internet traffic, plus related WAF/SLS/backend/network costs.

**31. Can ICP filing be skipped for custom domains in Mainland China Regions?** Not by default; verify Region/domain ICP requirements.

**32. Does WAF replace backend SQL injection prevention?** No; continue using parameterized queries/validation.

**33. Does Cloud-native migration preserve AppKey/AppSecret semantics identically to Traditional?** No, you must map consumer authentication/authorization and review capability gaps.

**34. Should a backend trust a client-sent `X-User-Id`?** Not unless passed through a trusted gateway/identity verification path.

**35. What should be done with an ownerless API that still receives traffic?** Assign ownership, audit consumers and policies before deciding to deprecate.

**36. Why monitor SLOs separately per backend version during a canary?** Aggregate metrics can mask failures in v2 when it carries only 5% of traffic.

**37. What must be validated on JWT signatures and claims?** Algorithm, issuer, audience, expiry, key rotation, and business scopes.

**38. Why shouldn't tokens be logged to SLS?** It leaks credentials and creates a sensitive data store.

**39. Should a deprecated v1 API be deleted immediately?** No; allow a migration window, track usage, and obtain sunset approvals.

**40. What causes gateway 503 when application code has no errors?** Possibly no healthy endpoints, SG/network issues, or upstream connection failures; inspect gateway logs/flags and readiness.

## 42. Official Alibaba Cloud documentation and technical references

The sources below were cross-checked against Alibaba Cloud documentation in **2026** (mostly updated between May and October 2026), prior to writing on **29/11/2026**. Features, Regions, quotas, engine versions, migration deadlines, and billing may change afterward. Always check current docs/Console when deploying:

1. [API Gateway – Quick start](https://www.alibabacloud.com/help/en/api-gateway/quick-start) – choosing Cloud-native API Gateway for microservices and AI Gateway for AI.
2. [Cloud-native API Gateway – Product overview](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/product-overview/what-is-cloud-native-api-gateway) – gateway traffic, security, and API lifecycle architecture.
3. [Traditional API Gateway – Product introduction and retirement](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/product-overview/what-is-api-gateway) – **23/08/2026, 21/03/2027, 21/09/2027 (UTC+8)**.
4. [Traditional → Cloud-native migration](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/use-cases/migrate-existing-api-gateway-instances-to-cloud-native-api-gateway) – API group→API, API→operation, OAS 3.0, domains, VPC, anti-replay, and differences.
5. [Cloud-native API Gateway – API management](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/api-management/) – REST, HTTP, and WebSocket APIs.
6. [Cloud-native – REST API introduction](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/rest-api/) – consumer auth, publishing/import/export, SDK.
7. [Cloud-native – REST API lifecycle](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/getting-started/api-lifecycle-management) – design, define operation, publish, debug, unpublish.
8. [Cloud-native – Create an API and operation](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/create-an-api-and-add-an-operation) – Shared/Instance-scoped API, base path, version usage, docs-only schema.
9. [Cloud-native – Manage REST APIs](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/manage-rest-apis) – publish scenarios, API versions, last 10 publication records, SDK generation.
10. [Cloud-native – Create a gateway instance](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/create-gateway) – VPC/vSwitch, roles, capacity, and options.
11. [Cloud-native – Service management](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/service/) – ACK/Nacos/FC/DNS/fixed backends, health checks, and versions.
12. [Cloud-native – Manage service sources](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/create-service-source) – ACK/MSE registry integration, security groups.
13. [Cloud-native – Create a domain](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/create-a-domain-name) – HTTPS/cert/wildcard/ICP filing.
14. [Cloud-native – Change domain protocol/certificate](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/change-the-protocol-and-certificate-of-the-domain-name) – TLS certificate update.
15. [Cloud-native – Configure consumer authentication](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-an-authentication-policy) – API key/JWT/HMAC, consumer grants, republish requirement.
16. [Cloud-native – Configure route-level authentication](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-an-authentication-policy-2) – route policy, authorization.
17. [Cloud-native – Configure throttling policies](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-a-throttling-policy) – QPS per gateway and per node, concurrency/circuit breaker.
18. [Cloud-native – Key-rate-limit plugin](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/key-rate-limit-plugin) – throttling by request parameter/header.
19. [Cloud-native – Throttling plugins](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/flow-control/) – cluster-level/Redis-backed policies.
20. [Cloud-native – Platform plugins](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/platform-plug-ins/) – authentication, throttling, security, transmission.
21. [Cloud-native – Enable WAF](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/enable-web-application-firewall) – WAF 3.0 instance/route integration, billing.
22. [Cloud-native – View REST API monitoring](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/view-the-monitoring-data-of-apis-and-operations) – QPS, latency, success, status, and traffic.
23. [Cloud-native – Enable gateway log delivery](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/enable-gateway-log-delivery) – SLS access logs and cost.
24. [Cloud-native – FAQ/troubleshooting](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/support/faq) – response flags `NR`, `UH`, `UC`, and request ID.
25. [Cloud-native – Billing overview](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/product-overview/billing-overview) – dedicated instance, data processing, Internet traffic.
26. [Cloud-native – Engine versions](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/product-overview/engine-version-description) – feature availability and updates.
27. [Traditional – API authentication](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/user-guide/api-authentication/) – AppCode, AppKey/AppSecret, JWT.
28. [Traditional – API authorization](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/user-guide/api-authorization) – legacy app grants.
29. [Traditional – Digest authentication signing](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/user-guide/use-digest-authentication-to-call-an-api) – request signature semantics.
30. [Cloud-native – Gateway management](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/gateway-management/) – instance settings, SG, WAF, autoscaling.

### Summary

**API Gateway and API lifecycle management** is a challenge of **contract design, access control, request routing, safe releases, and evidence-based operations**, not merely setting up an HTTP reverse proxy. On Alibaba Cloud in late 2026, prioritize **Cloud-native API Gateway** for new systems; for existing Traditional systems, establish a migration plan ahead of the **2027 discontinuation milestones**.

A proper production API requires a **reviewed OpenAPI spec**, backend runtime validation, consumer authentication with real authorization, private networking, HTTPS, rate limits protecting RDS, canary/rollback, version/deprecation notices, SLS/ARMS observability, SLO dashboards, and FinOps. **Publishing an endpoint successfully is only the midpoint of the lifecycle**: you must prove clients are served accurately, data stays safe, the system handles load, incidents are diagnosable, and old APIs are retired without breaking supported consumers.
