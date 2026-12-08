# WAF for Web Applications and APIs on Alibaba Cloud

## 1. What Problems Does WAF Solve?

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud across VPC, ECS, OSS, databases, containers, serverless, and integrated services. When publishing a web application or API to the Internet, protecting servers and restricting network ports is not enough: HTTP/HTTPS traffic can carry malicious payloads, high-frequency automated requests, vulnerability probing, or attempts to abuse business workflows.

**Web Application Firewall (WAF)** is a security inspection and policy-enforcement layer operating at **the HTTP/HTTPS application layer (Layer 7)**. WAF can detect and block common web attacks, throttle abnormal traffic, identify bots, or enforce custom rules. On Alibaba Cloud, WAF can be placed in front of applications and integrated via supported publishing methods. Specific capabilities, feature names, product editions, integration models, and limits depend on region, service plan, and resource type.

Lesson objectives:

1. Distinguish WAF from network-layer DDoS protection, security groups, Cloud Firewall, API authentication, and application-level authorization.
2. Design traffic routing so public web/API requests are inspected before reaching the origin.
3. Build controlled protection policies: managed rules, custom rules, rate limiting, bot protection, and exceptions.
4. Roll out safely through observation, testing, selective blocking, false-positive evaluation, and rollback.
5. Monitor events, diagnose falsely blocked requests, evaluate costs, and practice secure configuration.

### 1.1. Running Example

Suppose an e-commerce system consists of:

- Website **shop.example.com** serving the storefront UI.
- API **api.example.com** providing product catalog, cart, order creation, and order lookup.
- Backend running on ECS or ACK, receiving traffic through Application Load Balancer (ALB) or another supported entry point.
- Internal services such as database/cache residing in a VPC with no direct Internet access.

`example.com` is illustrative only. In real deployments, verify domain ownership, DNS control, TLS certificates, and origin configuration before routing traffic through WAF.

Success does not merely mean seeing WAF report many blocked requests. The system must also **permit legitimate transactions**, meet latency targets, prevent bypassing WAF to the origin, and preserve evidence for incident handling.

## 2. Where Does WAF Sit in the Architecture?

### 2.1. Request Path

A conceptual architecture:

~~~mermaid
flowchart LR
    U["Browser / API client"] --> D["DNS / public entry point"]
    D --> W["Alibaba Cloud WAF"]
    W -->|"Allowed request"| L["ALB / origin endpoint"]
    L --> A["ECS / ACK application"]
    A --> DB["Internal services in VPC"]
    W -->|"Blocked request"| X["Block / challenge response"]
    W -.-> O["Logs, metrics, alerts"]
    L -.-> O
    A -.-> O
~~~

WAF typically inspects attributes such as client source IP determined via trusted proxy chains, HTTP method, URL path, query parameters, headers, and request body within the product's **inspection limits**. Depending on rules, WAF can allow, log, challenge, or block. Exact responses vary by feature and client type.

After a request passes WAF, **the application must still authenticate and authorize**; WAF does not inherently know whether a caller is permitted to view another account's order.

### 2.2. Distinguishing Protection Layers

| Component | Typical Scope | Problems Solved | Does Not Replace |
| --- | --- | --- | --- |
| Security Group / Network ACL | Network flows by IP, port, protocol | Restrict which hosts and ports can connect | Inspecting SQL injection inside JSON |
| DDoS Protection | Primarily availability against high-volume attack traffic | Absorbs/mitigates floods saturating links or infra per plan | Checking API business logic |
| Cloud Firewall | Network policy traffic control and visibility depending on deployment | Network segmentation and filtering | Deep inspection of individual web requests |
| **WAF** | HTTP/HTTPS Layer 7 | Managed rules, custom rules, rate limits, bot/abuse detection by capability | Authentication, object authorization, and fixing app bugs |
| API Gateway / API Management | API entry point, routing, auth, quotas, governance per product | Managing API lifecycle, access, and limits | WAF's full web attack rule suite |
| Application | Business logic and data | Input validation, user permissions, business abuse prevention | Blocking malformed traffic before the origin |

Example: WAF can catch many common SQL injection patterns, yet backend code must still use **prepared statements / parameterized queries**, input validation, and least-privilege DB accounts. If an API lacks resource ownership checks, a syntactically valid HTTP request can still exploit **Broken Object Level Authorization (BOLA)** undetected by generic WAF rules.

### 2.3. Two Traffic Routing Methods Through WAF

Depending on Alibaba Cloud WAF edition/plan and supported origin resources, integration follows one of two patterns:

| Integration Group | Principle | What to Verify |
| --- | --- | --- |
| **Proxy/DNS (e.g., CNAME)** | Public domain points to WAF endpoint; WAF forwards requests to declared origin | DNS, client-to-WAF TLS, WAF-to-origin TLS, Host header, port, health checks, real client IP |
| **Cloud-native / integrated with supported cloud resources** | Traffic to linked cloud services passes through WAF inspection per native integration | Supported resource types/regions, how protection is enabled, route/domain scope, toggle conditions |

Never assume ECS, ACK, ALB, CLB, and Function Compute share identical integration mechanics. Before operating, check documentation and the active WAF console to select the right mode.

## 3. Risk Categories WAF Helps Mitigate

### 3.1. Common Web Attack Types

| Risk | Behavior Example | Role of WAF | Required Application Controls |
| --- | --- | --- | --- |
| SQL injection | Injecting query syntax into parameters instead of data | Inspects requests and detects/blocks suspicious patterns per rules | Parameterized queries, least-privilege DB |
| Cross-site scripting (XSS) | Injecting scripts into rendered data | Detects payloads at inputs within inspection scope | Context-aware output encoding, strong CSP |
| Path traversal | Using abnormal paths to read out-of-scope files | Recognizes suspicious path patterns | Path canonicalization, allowlists, file permissions |
| Command injection | Injecting OS commands via parameters | Blocks common exploit patterns | Avoid shell concatenation from input, process isolation |
| HTTP flood / abuse | Sending high-rate requests to expensive endpoints | Rate limiting and anti-abuse mechanisms if supported | Business quotas, queues, backpressure |
| Bot scraping | Automated scraping or credential stuffing | Bot detection, challenges, access rules per plan | Load limits, account protection, monitoring |
| Exploiting known flaws | Sending exploit payloads targeting common vulnerabilities | Managed rules / virtual patches reduce exposure | Library patching, app testing, privilege reduction |

A request can be syntactically valid yet fraudulent. WAF cannot replace backend checks on **who is authorized to perform which action**.

### 3.2. Limitations You Must Understand

WAF inspects HTTP/HTTPS requests within configured bounds; carefully verify these factors:

- **Encrypted data:** WAF must sit where it can inspect decrypted traffic or use native integration. Using HTTPS does not automatically mean WAF sees payloads.
- **Special protocols:** support for WebSocket, HTTP/2, HTTP/3, gRPC, large uploads, streaming, GraphQL, and custom content-types depends on integration mode and edition. Do not assume all streams are inspected like plain HTTP/1.1 JSON.
- **Large request bodies:** may hit size caps and inspection truncation limits. Confirm overflow behavior: pass, block, skip, or other product-specific handling.
- **Nested encoding or multi-layer formats:** can evade detection if WAF does not fully parse or normalize them.
- **Business-logic attacks:** price tampering, voucher abuse, BOLA, and authorization flaws must be mitigated in the application layer.

Even the finest WAF configuration does not eliminate patching, application security testing, secret management, and data monitoring.

## 4. Designing WAF Deployment on Alibaba Cloud

### 4.1. Application Survey Before Enabling

Inventory exposed hostnames, routes, and APIs:

| Endpoint Group | Example | Traffic Characteristics | Risk of Broad Rules |
| --- | --- | --- | --- |
| Public website | `GET /products`, `GET /search` | High read volume, query strings | Blocking legitimate search keywords |
| Login | `POST /auth/login` | Lower rate, needs credential-abuse defense | Challenges break mobile API clients |
| Order creation API | `POST /orders` | Business JSON payloads | WAF falsely blocks valid JSON content |
| Partner webhooks | `POST /webhooks/payment` | Machine-to-machine calls, signatures | Rate limits or browser challenges break webhooks |
| File uploads | `POST /files` | Multipart, large bodies | Hits inspection/body-size limits |
| Health checks | `GET /health` | Probes from load balancers | Blocking marks replicas unhealthy |

Record endpoint owners, client types (browser, mobile app, partner, service), auth requirements, normal traffic volume, and how valid requests look. Use actual baseline data from ALB/CDN/API Gateway and application logs/metrics if already enabled.

### 4.2. Building the Public Path

For DNS/CNAME proxy mode, high-level workflow:

1. Verify domain ownership and DNS permissions; prepare records, TTL, and cutover timing.
2. Declare the protected domain in WAF and configure exact origin address, Host, port, and HTTPS settings.
3. Configure client-facing certificates/TLS; configure WAF → origin TLS security and certificate verification per supported options.
4. Test routing, Host header, SNI, forwarding headers, and health-check behavior.
5. Run authorized tests against the real hostname before shifting large traffic volumes.
6. Switch DNS or enable cloud-native integration under change control; monitor error rates, latency, WAF logs, and rollback readiness.

For cloud-native integration, direct DNS/proxy steps differ. Never add CNAME records manually when the chosen protection mode does not require them.

### 4.3. Blocking Direct Origin Bypass Around WAF

If attackers can call the origin IP/hostname directly without passing through WAF, WAF policies are bypassed—a common architectural flaw.

Defensive options depending on deployment mode:

- Use security groups, ACLs, or ingress controls so **only approved traffic sources** reach the origin. With proxy WAF, allowlist the vendor's published WAF egress IP ranges and keep them updated.
- For origins in ACK, distinguish controls at ALB/Ingress, security groups, and Kubernetes NetworkPolicies. In-cluster NetworkPolicies do not stop direct Internet access to a public ALB.
- Do not publish secondary listeners or subdomains pointing to the same backend without equivalent protection.
- Verify Host headers, TLS, inter-component auth, and health checks so blocking bypasses does not break operations.
- In multi-layer setups (CDN, ALB, WAF), define a **single trusted entry point** and layer order; never trust client-supplied source IP headers.

Never apply IP allowlists blindly without verifying egress IP lists, rotation frequency, and WAF/cloud-native requirements; mistakes can cut off all legitimate traffic.

### 4.4. Real Client IP and Proxy Chains

Behind WAF and load balancers, the backend usually sees the nearest proxy's IP. Headers like **X-Forwarded-For** help trace client IPs, yet can be spoofed by clients if the proxy chain is uncontrolled.

Implementation rules:

1. Document every proxy hop from client to WAF, CDN/ALB, and application.
2. Define which proxies are **trusted** and how forwarded headers are processed.
3. In the backend, extract client IP strictly from trusted proxies or configured infrastructure features.
4. Test with requests from distinct networks and verify IPs match across WAF logs, ALB logs, and application logs.
5. Never rely on unverified `X-Forwarded-For` values from public requests as the sole basis for authorization or security rules.

Incorrect IP extraction can lock out many users sharing a NAT or let attackers evade rate limits.

## 5. Building Risk-Based Protection Policies

### 5.1. Managed Rules

Managed rules are provider-maintained rule sets targeting common web attacks. They reduce manual signature authoring, yet still produce **false positives** and **false negatives**.

Roll them out progressively:

1. Start with a baseline policy or observe/log-only mode if supported by your plan.
2. Baseline legitimate requests by URI, method, client, and `Content-Type`.
3. Inspect top matched rules and legitimate requests at risk of false blocks.
4. Promote high-signal rules to blocking, prioritizing high-risk routes.
5. Monitor and re-evaluate after rule updates, app releases, or payload encoding changes.

Observe mode does not block attacks. When clear risks appear, combine app fixes, endpoint isolation, and controlled blocking policies.

### 5.2. Custom Rules

Custom rules address app-specific needs: method restrictions, admin path protection, Host validation, or partner anomalies. Available matchers, conditions, and actions depend on WAF edition.

The **policy design table** below is conceptual and not directly importable YAML:

| Rule | Conceptual Condition | Intended Action | Mandatory Testing |
| --- | --- | --- | --- |
| Protect admin | Path `/admin` allowed only from defined ops network | Block unauthorized requests | Verify VPN/SSO, allowed IPs, and fallback access |
| Throttle login | High `POST /auth/login` bursts in short window | Rate limit / challenge if client supports | NAT users, mobile apps, legitimate mistyped passwords |
| Enforce methods | `/orders` accepts only published methods | Block other methods | `OPTIONS` preflight, `HEAD`, and integration tests |
| Protect webhooks | Path `/webhooks/payment` | Dedicated rules suited for M2M traffic | Partner retries, signed bodies, no browser challenge |
| Monitor search | Unusual surge in `GET /search` | Observe then rate-limit from baseline | Valid search users, legitimate crawlers |

Broader rules risk impacting other endpoints. Add exceptions at the **narrowest scope**: specific hostname, URI, method, parameter, or rule ID. Never disable WAF across an entire domain because one valid request hit a false positive.

### 5.3. Common Actions and Their Impact

| Action | High-Level Meaning | Notes |
| --- | --- | --- |
| Observe / log | Record matches for analysis | Does not immediately mitigate attacks |
| Block | Stop request from reaching origin | Can break transactions if rule is flawed |
| Challenge | Require verification per supported challenge mechanism | Browsers handle it; CLIs, SDKs, and webhooks break |
| Allow / exception | Skip certain checks or permit within rule scope | Must verify priority order and bypass scope |
| Rate limit | Throttle requests by key and time window | Can affect users sharing an IP; does not replace business quotas |

Evaluation order, priorities, and allow/exception semantics vary across product versions. Verify exact behavior in your active WAF console before relying on any rule for security.

## 6. Protecting APIs: How They Differ from Websites

### 6.1. APIs Are Often Machine-to-Machine Clients

Browser websites can complete interactive challenges; mobile apps, webhooks, and service-to-service clients usually cannot. Applying browser challenges to APIs breaks valid requests.

For APIs, prioritize:

- Rules scoped by hostname, URI, method, and `Content-Type` matching the protocol.
- Behavioral rate limiting on sensitive paths.
- Exceptions for authenticated webhooks/partners with standard retry flows.
- Monitoring payload formats, block rates, and post-WAF error codes.
- Separating public APIs from internal APIs; never expose internal APIs to the Internet for dev convenience.

### 6.2. Why WAF Does Not Replace API Authorization

Consider:

~~~http
GET /api/orders/1001 HTTP/1.1
Host: api.example.com
Authorization: Bearer <valid-token>
~~~

This request looks clean to WAF signatures, yet the application must verify whether the token's user owns **order 1001**. That is business-layer resource control; WAF has no knowledge of order ownership.

Protection layers must work together:

| Concern | Primary Enforcement Point |
| --- | --- |
| Invalid token or session | Authentication layer / API Gateway / application |
| User reading another user's resource | Authorization inside the application |
| JSON missing fields or violating business bounds | API schema validation / application logic |
| Request carrying common web attack payloads | WAF combined with application validation |
| One account abusing API call volume | Per-account/API-key quotas at API Gateway or app; WAF can supplement filtering |
| Duplicate requests creating duplicate orders | Idempotency keys and transactional logic |
| Raw volumetric flood saturating links | DDoS protection and infrastructure capacity |

### 6.3. Rate Limiting Must Choose the Right Key

Limiting by **client IP** is easy to configure, but many users share NAT, proxies, or mobile carrier IPs. One attacker or spammer can trigger blocks for everyone behind that IP.

For authenticated APIs, quotas keyed by **verified tenant/user/API key** are fairer—best enforced in API Gateway or the application if WAF cannot validate trusted keys. Never trust a client-supplied **`X-Tenant-Id`** header for authorization or quota attribution.

Hypothetical example:

| Endpoint | Illustrative Baseline | Initial Decision | Caveats |
| --- | --- | --- | --- |
| `GET /products` | Hundreds of requests/min across clients | Monitor load and scraping patterns | Legitimate traffic spikes during campaigns |
| `POST /auth/login` | Few requests/min per account | Multi-layer throttling and login defense | Avoid locking valid users sharing NAT IPs |
| `POST /orders` | Moderate rate, critical transaction | App-tier quotas, idempotency, anomaly alerts | Do not reject valid retries as duplicates |
| `POST /webhooks/payment` | Partner bursts and timeout retries | Dedicated rules and webhook signatures | Never apply browser challenges |

Never copy a static threshold across domains. Base thresholds on p95/p99 traffic distributions, peak seasons, and valid spikes, then test against realistic traffic.

### 6.4. JSON, GraphQL, Uploads, and HTTP Methods

For REST APIs, test representative samples: valid JSON, Unicode strings, special characters in product names, multi-filter queries, and malformed requests. For GraphQL or uploads, check your WAF edition's actual inspection limits—especially max body size, parse limits, and nesting depth. WAF does not replace backend schema/depth/file validators.

To avoid breaking cross-origin browser calls, test **`OPTIONS` preflight** and CORS behavior. For `PUT`/`PATCH`/`DELETE`, verify published endpoints permit the intended methods rather than blocking everything except `GET`/`POST`.

### 6.5. Bot Management and Anti-Abuse

Not all bots are malicious: search engines, partner integrations, and synthetic monitors generate valid automated traffic. When enabling bot protection or challenges, distinguish permitted bots from abuse and inspect product-provided signals.

Never judge bots solely by `User-Agent`, which is trivially spoofed. Combine signals: request rate, route patterns, periodicity, error rates, challenge outcomes, session behavior, and authorized business telemetry.

## 7. Safely Bringing WAF into Production

### 7.1. Preparing a Baseline

Before enabling broad blocking, record at least:

- Traffic by hostname, URI, method, region/country if allowed, client type, and time of day.
- Sensitive routes: login, checkout, payment, webhooks, uploads, admin APIs.
- HTTP 2xx/4xx/5xx rates, timeout rates, and client/edge/origin p50/p95/p99 latency.
- Known legitimate bursts: sales campaigns, batch jobs, partner API calls.
- Owners, incident channels, and rollback/bypass procedures if a rule malfunctions.

Track rule configurations under change IDs or auditable records. Separate DNS/TLS/origin cutovers from enabling blocking rules whenever possible to isolate root causes.

### 7.2. Phased Rollout

| Phase | Purpose | Actions | Exit Criteria |
| --- | --- | --- | --- |
| 1. Path check | Ensure site/API works through WAF | DNS/origin/TLS/Host, health checks, request logs | No error spike or misrouting |
| 2. Observe | Measure rule match frequency | Enable log/observe mode if supported; review flagged valid requests | Top rules and required exceptions understood |
| 3. Selective block | Mitigate clear risk patterns | Enable a subset of rules/routes; monitor errors and blocks | False positives within acceptable bounds |
| 4. Gradual expansion | Protect additional routes and clients | Expand in small batches | Service quality stays stable |
| 5. Ongoing ops | Keep rules effective as app evolves | Rule reviews, reports, alerts, regression tests | Assigned owner and review cadence |

If your WAF plan lacks an explicit observe action name, use its equivalent test/logging mode. Never assume an unsupported action exists.

### 7.3. Distinguishing False Positives from True Blocks

A logged WAF event alone does not confirm an attack. Correlate:

1. **Request ID / timestamp / hostname / URI / method** and action taken.
2. **Rule ID, rule category, or match reason** if provided.
3. **Matching valid business traffic**: authenticated requests, payments, webhooks, mobile app traffic.
4. **Application-side outcome** if the request reached origin: status, trace, logs, and latency.
5. **Sensitive data hygiene:** use access-controlled data only; never paste tokens, PII, or full payloads into tickets.

Useful metrics:

~~~text
block_rate = blocked_requests / total_requests_seen_by_waf

estimated_false_positive_rate =
    valid_requests_wrongly_blocked / reviewed_valid_requests

origin_error_rate =
    origin_5xx_requests / requests_reaching_origin
~~~

The second metric requires a verified sample of valid requests; it cannot be derived from `block_rate` alone. Blocked requests usually never reach the origin, so denominators in origin logs and WAF logs differ.

### 7.4. Acceptance Test Scenarios

Use benign/approved requests in a lab rather than unauthorized live attack payloads to verify connectivity and policy behavior:

~~~bash
# Check website
curl -i https://shop.example.com/

# API read endpoint
curl -i https://api.example.com/api/products

# Sample CORS preflight if supported by API
curl -i -X OPTIONS https://api.example.com/api/orders \
  -H "Origin: https://shop.example.com" \
  -H "Access-Control-Request-Method: POST"

# Check health endpoint where permitted
curl -i https://api.example.com/health
~~~

Domains and paths above are examples and do not replace thorough security testing. For order-creation tests, ensure dedicated test accounts/data and rollback mechanisms exist. When testing rate limits, run within authorized environments and volumes so other users are unaffected.

## 8. Observability, Alerting, and WAF Incident Handling

### 8.1. Fields to Capture

A WAF event log is most actionable when it includes:

| Conceptual Field | Meaning |
| --- | --- |
| `timestamp` and `request_id` | Align timelines across systems |
| `hostname`, normalized URI, `method` | Identify target endpoint |
| `client_ip` or source region per policy | Analyze traffic origin and support investigation |
| `action` | Allow, log, challenge, or block |
| `rule_id`, `rule_type`, reason | Explain WAF decision |
| HTTP status at WAF/origin if present | Separate WAF blocks from backend errors |
| `latency` / bytes | Assess performance impact |
| `origin`, backend service, `trace_id` if present | Trace specific service and request |

On Alibaba Cloud, exporting/querying WAF access logs, integrating with **Simple Log Service (SLS)**, and alerting depend on your plan/features. Verify actual log fields and storage/query costs before designing dashboards.

Never log raw `Authorization` headers, session cookies, tokens, passwords, or payment details. Apply access controls and retention policies to IPs and paths; mask or encrypt sensitive fields.

### 8.2. Sample Dashboard

A WAF dashboard for the shop and API might track:

- Total requests per minute and allow/challenge/block percentages.
- Top matched rules by hostname, route, and action.
- Error rate returned by WAF vs. 5xx error rate from origin.
- p50/p95 latency at edge and backend, comparing before/after changes.
- Request rates per API group (login, search, orders, webhooks).
- Anomalies in client sources/traffic mix within data-retention rules.
- Newly added exceptions, change dates, and accountable owners.

Example: after enabling a rule, block rate jumps from 1% to 8% while web conversion drops sharply. That could be a blocked attack or a **false positive**. Inspect the affected route, rule, and verified transaction samples before concluding.

### 8.3. Tie Alerts to User Experience

| Signal | Risk | Initial Response |
| --- | --- | --- |
| Sudden spike in blocks/challenges on a route | Attack or false positive from rule change | Check rule, request samples, and deploy timeline |
| Origin 5xx or timeouts rise while WAF allows | Backend overload or dependency failure | Check ALB, ECS/ACK, database, and traces |
| WAF 4xx rises after enabling rules | Misconfigured policy or valid attack blocking | Review top actions and legitimate requests |
| p95 rises after traffic reroute | Extra hop, TLS/origin overhead, or WAF inspection | Measure latency separately at client, WAF, and origin |
| WAF logs disappear | Log pipeline broken, traffic rerouted, or config changed | Check logging health, DNS, and request path |
| Origin traffic rises without WAF logs | Possible bypass or valid internal traffic | Compare entry points, sources, and ingress policies |

Set thresholds from application baselines and SLOs. Never treat raw blocked-request counts as a measure of success.

## 9. Common Troubleshooting Runbooks

### 9.1. Legitimate Users Blocked by WAF

1. Collect request ID, timestamp, hostname, URI, and **redacted** response.
2. Locate the corresponding WAF event, rule/action, and policy version.
3. Verify the request is legitimate via business test cases and app state; never allowlist solely because a client claims legitimacy.
4. Switch the **specific offending rule** to log-only (if supported) or add a narrow exception for that route/condition.
5. Re-test both valid requests and related security checks, then monitor error rates.
6. Document the decision and exception owner; schedule a review so exceptions do not become permanent.

If impact is severe and started right after a rule change, roll back the **most recent rule change** per operations workflow. Avoid immediately disabling WAF across the whole domain before isolating scope.

### 9.2. WAF Passes Traffic Yet Backend Returns Errors

Distinguish:

- **TLS/DNS/origin routing errors:** requests fail to reach the right backend; check certs, SNI, Host header, endpoints, and health checks.
- **Ingress/ALB errors:** unhealthy targets, no Ready Pods, security group or network policy drops.
- **Application errors:** exceptions, DB timeouts, resource exhaustion; inspect ECS/ACK logs, traces, and metrics.
- **WAF policy errors:** inspect action, status, and rule match; do not blame the backend for every HTTP 403/5xx.

When comparing direct-origin vs. WAF-proxied behavior, run only authorized tests in controlled environments. Never expose unprotected origin paths to public users.

### 9.3. Traffic Reaches the Origin Directly

Audit public DNS and secondary hostnames to find any ALB/ECS public endpoints bypassing WAF. Inspect listeners, security groups, Ingresses, and routes. Then enforce origin allowlists or access restrictions matching your architecture. Re-verify by correlating origin access logs with WAF logs, accounting for authorized admin or health-check traffic outside WAF.

### 9.4. WAF Appears to Slow Down the API

Measure client → edge, WAF processing, and WAF → origin latencies separately if metrics exist. Check:

- Region/network path changes, DNS, new connections, and TLS handshakes.
- Keep-alive, connection reuse, timeouts, and origin health.
- Large request bodies, uploads, multi-proxy hops, or protocol mismatches.
- Backend processing time, database queries, and downstream dependencies.

Higher latency after enabling WAF does not prove WAF rules caused all the delay; decompose segments before altering policies.

## 10. Cost, Capacity, and Governance

WAF costs may include base plan fees, processing capacity, traffic/request volume, domain counts, or add-on features depending on billing model. Additional costs can arise from **ALB/CDN**, bandwidth, TLS/certificates, SLS log ingest/queries, and origin capacity—not always consolidated on one WAF line item.

Before deployment, build a sizing estimate:

| Variable | How to Gather | Impact |
| --- | --- | --- |
| Average and peak RPS | ALB/CDN/API logs or load benchmarks | Capacity tier selection |
| Traffic bytes and body sizes | Edge and API metrics | Bandwidth and inspection coverage |
| Protected hostnames/domains | Application inventory | Plan/resource scope |
| Bot/challenge rate and custom rules | Policy testing | Add-ons or compute overhead |
| Log volume and retention | Sample traffic and retention policy | Observability and compliance cost |
| Peak seasons and bursts | Campaign and batch schedules | Headroom and false-positive risk |

Never treat hypothetical numbers as actual pricing. Check current **Alibaba Cloud WAF pricing, quotas, throughput limits, and supported configs for your Region and deployment date**. Also factor in operational overhead for handling exceptions, customer support on false positives, and rule maintenance.

For governance, every rule should record:

- Protection goal and accountable owner.
- Target domains, URIs, methods, clients, and resource groups.
- Action, priority, and expected impact.
- Change ticket, activation timestamp, and rollback steps.
- Test evidence for both allowed and blocked requests.
- Review date or exception expiration.

Old rules become overly broad as APIs evolve—especially when adding routes, webhooks, or new API versions.

## 11. Hands-On Lab: Protecting Web and API in a Lab Environment

### 11.1. Lab Architecture

Prepare a sample application with:

- Public frontend: **shop.example.com**.
- API: **api.example.com** with `/api/products`, `/api/orders`, `/auth/login`, and `/health`.
- Origin on ECS/ACK or ALB inside an authorized account.
- WAF in the appropriate region/plan with permissions to configure DNS, HTTPS, and inspection rules.
- Read access to WAF logs, application logs, and error/latency metrics for verification.

No real payment gateway is needed: `/api/orders` can use mock lab data. Never generate excessive load-test traffic against production or third-party systems.

### 11.2. Lab Steps

**Step 1 — Baseline:** before enabling new blocking rules, send valid requests covering product GETs, search with Vietnamese/special characters, test login, sample order creation, `OPTIONS` CORS, and simulated webhooks. Record status codes, latency, and logs.

**Step 2 — Connect WAF:** use the integration supported by your account. Verify DNS/TLS/origin so requests traverse WAF to the backend. Confirm source IP / forwarded headers across the trusted proxy chain.

**Step 3 — Enable managed rules in observe mode:** inspect rule matches on valid requests and approved security test cases. Document required exceptions with evidence.

**Step 4 — Add a narrow custom rule:** e.g., restrict admin routes to verified ops sources or apply low-level rate-limit alerting on a test endpoint. Avoid applying a single fixed requests/min limit across all clients.

**Step 5 — Regression test:** replay all valid requests; compare HTTP status, p95 latency, block rate, and transaction success rate. Verify webhooks and M2M clients are not hit by unintended challenges.

**Step 6 — Bypass check:** using authorized verification methods, confirm unprotected public endpoints are removed or locked down; confirm the origin accepts only authorized sources.

**Step 7 — Dashboard and runbook:** build views for block rate, top rules, 4xx/5xx, latency, and origin errors. Document how to look up a rule by request ID and how to roll back a rule on false positives.

### 11.3. Deliverables

| Item | Evidence |
| --- | --- |
| Architecture | Request flow diagram from client through WAF to origin |
| Scope | List of protected domains/routes/clients |
| Connectivity | Valid DNS/TLS/origin; legitimate requests succeed |
| Rules | Active rules, actions, targets, owners |
| Testing | Before/after valid request outcomes |
| Origin protection | Proof no unintended public bypass exists |
| Observability | Logs with request ID/rule ID, dashboard, alerts |
| Risk | Observed false positives, narrow exceptions, rollback steps |
| Cost | Estimated traffic, log volume, and related components |

### 11.4. Self-Check Questions

1. Why can an origin still be called directly even after WAF is enabled?
2. Why does WAF allowing `GET /orders/1001` not prove the user is authorized to view that order?
3. Why can a bot-protection rule using browser challenges break a webhook integration?
4. What are the differences among security groups, WAF, API Gateway, and DDoS protection?
5. When block rate spikes sharply, what evidence distinguishes a real attack from a false positive?
6. What are the benefits and risks of allowlisting source IPs when clients traverse multiple proxies?

## 12. WAF Operations Checklist for Web and API

- [ ] Domains, routes, HTTP methods, client types, and sensitive endpoints inventoried.
- [ ] WAF integration mode chosen matching Region and plan support.
- [ ] DNS, TLS certificates, Host header, SNI, and WAF → origin routing verified.
- [ ] Direct origin access restricted to prevent bypass while preserving health checks and valid admin access.
- [ ] Trusted proxy chain and real client IP extraction defined.
- [ ] Managed and custom rules have owners, test evidence, and review/rollback processes.
- [ ] Rate limiting distinguishes websites, mobile apps, webhooks, and NAT-shared users.
- [ ] Authentication, authorization, input validation, CSRF/CORS, idempotency, and business quotas remain enforced at proper tiers.
- [ ] Dashboards track block rate, top rules, 4xx/5xx, p95 latency, and WAF vs. origin error sources.
- [ ] Logs are protected, sensitive fields redacted, and retention configured.
- [ ] Runbooks exist for false positives, TLS/origin errors, bypass paths, and volumetric attacks.
- [ ] Protocol/body inspection limits, quotas, and costs across WAF and supporting services reviewed.

WAF is a vital defensive layer for public web applications and APIs on Alibaba Cloud, yet real effectiveness comes from **architectures without bypasses**, **client-appropriate policies**, **false-positive testing**, and **post-deploy observability**. Combining WAF with VPC design, access control, application security, monitoring, and incident response protects systems while preserving user experience.
