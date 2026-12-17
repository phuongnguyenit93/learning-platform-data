# Reducing Public Endpoints to Shrink the Attack Surface

## 1. Why Reduce the Number of Internet-Reachable Endpoints?

The **attack surface** is the set of points where an actor can interact with the system and attempt exploitation. For networked applications, a major part of the attack surface is **public endpoints**: addresses, ports, protocols, routes, or functions capable of accepting connections from an untrusted network such as the Internet.

For example, an e-commerce API needs to accept customer order requests. Yet the same infrastructure cluster might also host admin ports, debug pages, internal data-sync APIs, metrics endpoints, and database ports. If they are also exposed to the Internet, attackers gain extra targets to probe for bugs, guess passwords, exploit misconfigurations, or trigger vulnerabilities.

**Reducing public endpoints** means identifying entry points that genuinely need external access, **removing or moving into controlled access zones** all remaining points, and verifying that no alternate path accidentally re-exposes them.

Within the **Secure Design Principles** module, this directly connects to:

- **Least privilege:** Only subjects, networks, and services with a need may access the corresponding resources.
- **Secure by default:** Endpoints with no public justification are configured as **non-public** from initial deployment.
- **Defense in depth:** Even endpoints that must be public still require authentication, authorization, input validation, and appropriate protective layers.
- **Fail securely:** Policy read failures, configuration errors, or auth failures must not automatically turn internal endpoints into public ones.
- **Trust boundaries:** Every point receiving data from the Internet into a more trusted zone must be identified, constrained, and verified.

The goal of this lesson is to practice **inventorying, classifying, designing reduction options, implementing, and testing** public endpoints before putting an architecture into operation.

## 2. Understanding "Public" Properly: Authenticated Can Still Be Public

An endpoint is **network-public** when an actor from the Internet can send connections or requests to it, even if the server responds with `401 Unauthorized` or `403 Forbidden`. Requiring login reduces risk, but it does not change the fact that the connection-handling layer **is exposed to untrusted sources**.

| State | Examples | Characteristics |
|---|---|---|
| **Public and anonymous** | Product catalog page, login endpoint | Outsiders can connect and use certain features without an account |
| **Public but authenticated** | User profile API, shopping cart | Outsiders still reach TLS, gateway, router, auth parsers, and pre-auth handlers |
| **Authorized partners only** | Payment provider webhook | Needs external inbound connections, but must restrict and verify sources/requests via appropriate mechanisms |
| **Internal or controlled admin** | Detailed metrics, sync APIs, IAM management | Needs no direct Internet exposure; only permitted identities and network paths can reach it |
| **No longer used** | v0 APIs, demo pages, forgotten debug routes | Should be removed from deployment configs and active code/routes once lifecycle ends |

**DNS does not determine public exposure.** Lacking a public DNS record or naming a host `internal-api` does not mean it is secure: public IP addresses, load balancers, IPv6 addresses, secondary hosts, or default configurations may still be reachable. Likewise, **CORS is not a connection-blocking mechanism**; CORS primarily governs whether browsers allow web pages to read cross-origin responses in applicable contexts, while non-browser clients can still send requests.

Conversely, an API may use a public domain while being protected at the network and identity layers so only a specific group can connect. Always inspect **actual traffic paths** when evaluating exposure rather than judging from domain names or UI alone.

## 3. Accurately Inventorying Existing Entry Points

You cannot reduce an attack surface without knowing what you are exposing. An endpoint inventory must draw from both **declarative design** and **actual deployed state**.

### 3.1. Common Sources That Create Endpoints

- **Ingress, API gateway, reverse proxy, load balancer:** Hosts, paths, methods, TLS listeners, default backends, and forwarding rules.
- **Application services:** HTTP APIs, GraphQL, WebSockets, gRPC, legacy routes, callback endpoints, file download pages.
- **Container/orchestrator infrastructure:** `LoadBalancer` or `NodePort` Services, ingress controllers, host ports, host network, management ports.
- **Cloud services:** Provider-provisioned API endpoints, function URLs, storage websites/public objects, managed databases with public network access, queue/event endpoints.
- **Operational interfaces:** Dashboards, admin UIs, diagnostic tools, `/metrics`, `/debug`, `/actuator`, `/swagger`, `/openapi.json`, log viewers.
- **Forgotten resources:** Staging environments, legacy servers, secondary domains, prior version endpoints, demo accounts, or routes enabled for past incident response.
- **Non-HTTP protocols and interfaces:** SSH, remote desktop, database ports, message brokers, DNS, or other network services if reachable from the Internet.

Each endpoint should be recorded with **protocol + address/host + port + route/method + environment**. Listing only the application's base URL misses other routes and ports on the same infrastructure.

### 3.2. Sample Inventory Table

| ID | Endpoint / Entry Point | Environment | Valid Callers | Current Exposure | Preliminary Decision |
|---|---|---|---|---|---|
| E01 | `GET /v1/catalog` | Production | Unauthenticated customers | Public, anonymous | Keep public with appropriate anti-abuse controls |
| E02 | `POST /v1/orders` | Production | Authenticated customers | Public, auth required | Keep public, enforce authorization and input validation |
| E03 | `POST /internal/rebuild-index` | Production | Search worker | Public due to gateway misconfig | Remove public route, move to private flow |
| E04 | `GET /admin/users` | Production | Authorized ops staff | Public, auth required | Separate from Internet-facing router |
| E05 | `GET /metrics` | Production | Monitoring system | Public, no auth | Restrict to collector only |
| E06 | `GET /debug/pprof` | Staging | Development team | Public | Disable by default; enable conditionally if truly needed |
| E07 | `POST /webhooks/payment` | Production | Payment provider | Public per integration requirement | Keep with webhook verification and least privilege |
| E08 | Database port `5432/TCP` | Staging | App and ops team | Public | Close public path, use private connectivity |

This is **illustrative data** for practicing classification, not a description of a specific infrastructure. A real table must also track **owner**, config source, accessed assets, sensitivity, review date, test evidence, and remediation deadline.

### 3.3. Confirming Real-World State

An inventory built solely from source code or manifests can miss manually opened endpoints, undeleted resources, proxy-added routes, or cross-environment configs. Combine:

1. Declarative source inventory: route registries, OpenAPI, ingress/gateway, firewalls, load balancers, service discovery, and IaC.
2. Cross-checking against effective resources in the deployed environment: listeners, public addresses, forwarding rules, service/cloud endpoints, network policies.
3. Testing from an **observation point outside the trusted network** on systems owned or authorized for assessment, including IPv4, IPv6, and secondary hosts/addresses if present.
4. Comparing the **intended public** set against the **actually reachable** set; addressing every exception lacking an owner or business justification.

Without external test results, concluding an endpoint is "private" remains merely a **design assumption**.

## 4. Classifying by Business Need and Trust Boundary

Do not block endpoints mechanically. Analyze **who the real callers are**, **where they reside**, **which actions are permitted**, **what data crosses**, and **whether a safer alternative path exists**.

| Feature Category | Needs Direct Internet? | Typical Architectural Approach |
|---|---|---|
| Customer website and APIs | Yes, if serving external customers | Minimal public ingress/gateway; authn and authz at the application |
| Callbacks/webhooks from external services | Possibly | Minimal event-receiving endpoint; verify signature/token, timestamp/replay, and per-partner privilege limits |
| Inter-microservice APIs | Usually no | Private network, internal service discovery, workload identity, and service call policies |
| Production admin APIs | Usually no unrestricted public access | Controlled admin channel such as identity-aware proxy, VPN, or private access; strong authn and authz |
| Metrics and debug | Usually no | Internal collector, debug routes disabled by default, enabled only temporarily with authorization and expiry |
| Databases, caches, and message brokers | Usually no | Private network path, ACL/IAM, appropriate TLS, access restricted to real clients |
| Legacy endpoints | Only during transition if customers still depend on them | Timed deprecation plan, usage tracking, alerts, disablement, and regression testing |

**Moving an endpoint onto an internal network is not enough to guarantee security.** Internal workloads can be compromised, spoofed, or misconfigured. Service-to-service authentication, resource-level authorization, and **deny-by-default** behavior are still needed; preventing the Internet from directly reaching the endpoint is an additional protective layer.

### 4.1. When to Keep an Endpoint Public?

An endpoint has reason to be public when **valid actors genuinely sit outside the trusted network** and no private access alternative fits the need. Even then, keeping it public must be an intentional decision backed by an owner, security requirements, data limits, and testing.

For example, a login endpoint requires unauthenticated users to submit credentials. Thus you cannot require prior login to reach it, yet you can shrink the attack surface by exposing only necessary auth functionality, limiting error detail, protecting against abuse, and separating identity-management admin APIs from the public flow.

### 4.2. When to Remove Instead of Just Protecting?

An old route with no real consumers should **be retired** via a migration plan rather than adding a WAF layer and maintaining outdated code. A debug dashboard serving no operational goal should usually be turned off. Every component no longer running means one less target the ops team has to patch, monitor, and defend.

**Never treat an endpoint that is merely "hard to guess" as hidden.** Random route names or secret URLs easily leak via logs, browsers, docs, and shared links; they are not reliable authorization controls.

## 5. Prioritized Strategies for Reducing Public Endpoints

### 5.1. Eliminate Unnecessary Entry Points

Inspect callers and telemetry over a representative window, coordinate with owners and dependent teams, announce deprecation, then remove the route from registries/gateways and stop unused listeners or infrastructure. Afterward, confirm traffic has stopped and no equivalent endpoint remains open.

For legacy routes, maintain a **deprecation roadmap** with corresponding client verification. Deleting DNS alone does not ensure IPs or other host paths are closed.

### 5.2. Move Internal Functions Onto Private Network Paths

For scheduled jobs, data sync, or microservice-only APIs:

- Use private endpoints, private subnets, internal connectivity, or appropriate service-to-service routing.
- Do not provision public load balancers or Internet-facing ingress unless required.
- Allow only authorized sources/workloads to reach the corresponding ports and services.
- Authenticate workload identity and enforce action scope; never use "internal" as an excuse for broad permissions.

A Kubernetes `ClusterIP` Service normally has only a cluster-internal address, yet **can still be exposed publicly by an Ingress, gateway, proxy, or other connection path**. Inspect the full path before concluding privacy.

### 5.3. Separate Public Interfaces From Administrative Interfaces

If public APIs and admin APIs share one application, a gateway forwarding `/api/*` can accidentally expose admin routes to the Internet. Separate them by **router, service, host, or network policy**, exposing only approved functions.

**Consolidating endpoints** sometimes simplifies infrastructure but does not inherently lower risk: a gateway with wildcard paths or a GraphQL endpoint with overly broad query power still presents a large functional surface. Evaluate **the set of exposed actions and resources**, not just URL count.

### 5.4. Disable Dangerous Features by Default

Debug routes, profiling, environment dumps, internal API docs, demo features, and setup UIs should be disabled by default if not serving production. If genuinely needed, enforce clear conditions on **authorized users**, **network**, **expiry**, **auditing**, and **how to turn them back off**.

### 5.5. Keep Required Public Endpoints While Narrowing Capabilities

For customer APIs and webhooks, restrict:

- Paths, HTTP methods, protocols, and payload sizes to what is truly needed.
- Actions by object and permission scope; never turn client-asserted fields into privileges.
- Ability to access internal resources via proxies, callback URLs, or URL-fetching features.
- Lifetimes of credentials, download URLs, tokens, or privileged operations.
- Rate and resource consumption based on risk; detection and response for abuse.

An authenticated public endpoint still needs **per-resource authorization checks**. Narrowing network paths does not replace preventing BOLA/IDOR, SSRF, or data-handling controls.

## 6. Before and After Design: Multi-Tenant Sales Platform

Suppose a SaaS platform offers these features:

- `GET /v1/catalog`: public catalog.
- `POST /v1/orders`, `GET /v1/orders/{id}`: authenticated customers managing orders.
- `POST /internal/reprice-all`: worker recalculating prices on a schedule.
- `POST /admin/grant-role`: administrators adjusting roles.
- `GET /metrics` and `GET /debug/vars`: monitoring and diagnostics.
- An order database and background processing queue.

### 6.1. Architecture Before Reduction

An Internet-facing load balancer forwards wildcard `/*` to an application containing **all** routes. The database accidentally has a public network address for "convenient support." The admin API requires a token, yet its handlers and libraries remain exposed to the Internet.

~~~mermaid
flowchart LR
    I["Internet / low-trust actors"] --> LB["Public Load Balancer<br/>route /*"]
    LB --> APP["App with public + admin<br/>+ debug + metrics + internal API"]
    APP --> DB[("Database")]
    I -.->|"Public DB path via config"| DB
~~~

Risks to address include discoverable admin or debug routes, weak authorization logic on internal APIs, wildcards exposing newly added routes without review, and unnecessary database reachability.

### 6.2. Architecture After Reduction

~~~mermaid
flowchart LR
    I["Internet"] --> GW["Public Gateway<br/>approved routes only"]
    GW --> PUB["Public API<br/>catalog, orders"]
    PUB --> DB[("Private Database")]
    PUB --> Q["Internal Queue"]
    Q --> WORK["Internal Worker"]
    WORK --> DB
    OPS["Authenticated operator"] --> ACCESS["Controlled admin channel<br/>private / identity-aware"]
    ACCESS --> ADMIN["Admin API"]
    MON["Internal monitoring"] --> METRICS["Internal metrics endpoint"]
    ADMIN --> DB
~~~

Meaningful changes:

1. **Only customer-facing features** traverse the Internet-facing gateway.
2. The Admin API has a dedicated administrative access path requiring appropriate identity and permissions.
3. Workers, queues, databases, and metrics communicate only along approved business flows.
4. Debug routes are disabled in production or enabled only temporarily via controlled procedures.
5. Application and data policies still enforce **least privilege** and **fail securely**, even for internal traffic.

The diagram is a **design target**, not proof of infrastructure enforcement. Config audits and connection tests from external networks are what confirm those paths are truly closed.

## 7. Translating Goals Into Testable Requirements

| ID | Requirement | Acceptance Verification |
|---|---|---|
| AS-01 | Only approved customer routes are reachable through the Internet-facing gateway | Compare effective routes and test connections to public/non-allowlisted routes |
| AS-02 | Admin APIs have no direct connection path from the unauthorized Internet | Test via inventoried hosts, IPs, load balancers, and ports from external sources |
| AS-03 | `/metrics`, `/debug/*`, and internal management features are non-public by default | Inspect runtime config and test endpoints across public paths |
| AS-04 | Databases, queues, and background services are reachable only via necessary network flows | Check effective policies/routes and test access from unauthorized identities/sources |
| AS-05 | Adding a new route does not automatically make it public without approval | CI test with a non-allowlisted route; review gateway changes |
| AS-06 | Mandatory public APIs enforce authentication, resource-level authorization, and fail-secure error handling | Test anonymous calls, cross-tenant, missing permissions, authorization timeout |
| AS-07 | Public webhooks restrict functionality and verify message validity | Test bad signatures/tokens, tampered bodies, replays, and absence of side effects |
| AS-08 | Removed public paths do not reopen after restarts, upgrades, rollbacks, or new replica deploys | Regression testing and post-change config reconciliation |
| AS-09 | Gaps between endpoint inventory and actual state have owners and remediation plans | Inventory/exposure diff report, closure evidence or risk acceptance |

Defining "non-public" must specify **the network scope to block**. An application might need to accept partner connections over a private link while blocking the general Internet. Writing vague requirements like "hide endpoint" misdirects testing.

## 8. Implementing Attack Surface Reduction Across Layers

### 8.1. DNS, IP, Network, and Load Balancer Layer

Address entry points where connections actually form:

- Remove unused listeners, public IP mappings, and load balancers where appropriate.
- Place data stores and internal services in private networks, restricting inbound traffic at firewalls/security groups/network policies.
- Audit ports, IPv4 and IPv6 access methods, cloud default addresses, and direct connections bypassing gateways.
- Open network paths solely for approved customer APIs and external integrations.

**Deleting DNS, using secret domain names, or relying on CORS does not replace network policy.** Many systems remain directly reachable by IP or secondary hosts, and non-browser clients are not bound by browser JavaScript restrictions.

### 8.2. Ingress / API Gateway Layer

Gateways can define public routes and block everything else. Watch out for:

- Wildcard paths, default backends, rewrites, route precedence, and host fallbacks creating unintended access paths.
- A prefix rule like `/v1/` forwarding newly added endpoints under that prefix; **service separation and app-level route checks** remain essential.
- Enforcing HTTP methods and hosts per policy, including websocket upgrades or secondary protocols.
- Reviewing and testing config changes to avoid auto-exposing routes when applications add endpoints.

Illustrative Kubernetes manifest separating customer and admin backends:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: public-api
spec:
  type: ClusterIP
  selector:
    app: public-api
  ports:
    - port: 8080
      targetPort: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: internal-admin
spec:
  type: ClusterIP
  selector:
    app: internal-admin
  ports:
    - port: 8080
      targetPort: 8080
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: public-api-ingress
spec:
  ingressClassName: public-nginx
  tls:
    - hosts:
        - api.example.test
      secretName: api-example-tls
  rules:
    - host: api.example.test
      http:
        paths:
          - path: /v1/
            pathType: Prefix
            backend:
              service:
                name: public-api
                port:
                  number: 8080
~~~

This manifest is **not a complete production configuration**. It illustrates that only `public-api` has an Ingress rule; `internal-admin` is excluded from this public Ingress. You must also verify:

- Actual ingress class, TLS secrets, and connection policies; **other** Ingresses/gateways/load balancers might still expose `internal-admin`.
- A `ClusterIP` Service does not make an API safe against internal access; authentication, authorization, network policies, and workload identities are still needed.
- The `/v1/` prefix exposes future routes created under that prefix in `public-api`. The application router must strictly control **which capabilities may be public**.
- Whether network policies are enforced depends on infrastructure/CNI; verify on the target cluster.

### 8.3. Application Layer: Separate Capabilities, Not Just URLs

A public router should register only Internet-facing handlers and functions that must be public. Admin handlers, internal tasks, and debug endpoints can live in separate services/entrypoints to reduce the risk of a proxy misconfiguration exposing all capabilities.

Illustrative pseudocode for feature registration rules:

~~~text
public_api:
  GET  /v1/catalog         -> anonymous_allowed + anti_abuse
  POST /v1/orders          -> authenticated + order:create
  GET  /v1/orders/{id}     -> authenticated + object_authorization

internal_worker_api:
  POST /internal/reprice   -> workload_identity + authorized_scope

admin_api:
  POST /admin/grant-role   -> operator_identity + privileged_authorization

debug:
  disabled_in_production_by_default: true
~~~

This is a **design model**, not configuration syntax for a specific framework. Verify actually active routes, as applications can still register handlers outside this list via modules, plugins, or auto-discovery.

For public APIs, authorization must check **each object** (e.g., which orders belong to the caller). Hiding admin routes does not replace permission limits; conversely, requiring a token on an admin route is not justification to keep it public if no direct Internet access is needed.

### 8.4. Webhooks and Features Required to Accept External Traffic

Webhooks must be public in certain integration models, so shrink their blast radius rather than forcing them fully internal:

1. Expose only the required event-receiving endpoint; do not co-locate admin functions on the same routing path.
2. Verify partner-supported mechanisms such as HMAC signatures or valid auth; compute over exact request bytes per protocol specification.
3. Prevent replays using timestamps, event IDs, or nonces per integration rules; ensure idempotent processing on partner retries.
4. Enforce payload, length, timeout, and format limits to reduce resource abuse risk.
5. Enqueue work with **least privilege**; never let self-asserted webhook fields override internal authorization policy.

If filtering only by source IP, remember IPs can change and IP allowlists do not replace message verification when required. Never treat requests from a "trusted partner" as holding unlimited execution privileges.

## 9. Testing From the Internet and Inside the Network

An endpoint reduction succeeds when **out-of-scope connections or actions actually fail**, while legitimate flows continue working.

### 9.1. Test Matrix

| Test | Observation Point | Scenario | Expected Result |
|---|---|---|---|
| T01 | Internet client, anonymous | `GET /v1/catalog` | Succeeds within designed limits |
| T02 | Internet client, unauthenticated | `POST /v1/orders` | Denied appropriately, no order created |
| T03 | Internet client, valid token | Read another user's order by ID | Denied by object authorization, no data leaked |
| T04 | Internet client | `POST /internal/reprice-all` | Internal capability unreachable or blocked at public path |
| T05 | Internet client | `POST /admin/grant-role` | Unreachable via public gateway/host/port |
| T06 | Internet client | `GET /metrics`, `/debug/vars` | No monitoring or debug data exposed |
| T07 | Internet client | Direct connection to DB/queue public IP or inventoried ports | No off-policy connection path |
| T08 | Internal worker with proper identity | Run authorized repricing task | Works and modifies only in-scope data |
| T09 | Unauthorized internal workload | Attempt admin call or out-of-scope data read | Denied despite being on the same network |
| T10 | Valid external integration | Webhook with valid signature and context | Accepted per business logic |
| T11 | Spoofed external integration | Webhook with invalid signature / replay | Rejected or ignored, no side effects |
| T12 | New architecture post-release | Add `/v1/internal-admin` route to `public-api` | Control gate flags unapproved change; feature does not auto-expose |
| T13 | New environment / rollback | Redeploy and test legacy paths | Removed endpoints do not reappear |
| T14 | Internet client | Try secondary hosts, direct IP addresses, IPv6 if present | Cannot bypass public blocking mechanisms |

**HTTP status codes are not always the sole deciding factor.** For example, an admin API returning `403` may mean the request reached the admin app and was blocked at the auth layer. If requirements mandate **no Internet exposure at the network layer**, verify connections are not forwarded to internal backends via public paths. Inspect gateway/access logs and app networks when testing in authorized environments.

### 9.2. Basic Connectivity Test Examples

The following commands are illustrative using a test domain:

~~~bash
# Customer path permitted for anonymous access.
curl -i https://api.example.test/v1/catalog

# API requiring login: must reject requests without a valid identity.
curl -i -X POST https://api.example.test/v1/orders

# No public routes may exist for admin or debug.
curl -i https://api.example.test/admin/grant-role
curl -i https://api.example.test/debug/vars
~~~

You cannot rely solely on `404` to confirm the backend has no other public ports; cross-check listeners, host/rules, network policies, and test from outside the trusted network. Only test addresses and services you own or are authorized to assess.

### 9.3. Testing Failures and Configuration Changes

Key scenarios to test:

- Gateway fails to load route/policy file: must **not** default to forwarding all requests.
- Debug feature requires a config secret and the secret is missing: route must not auto-enable.
- New replicas are added: routes and network permissions must match approved policy.
- Image/chart upgrades: new default values do not open ports, webhooks, or admin endpoints.
- One Ingress is deleted while another load balancer or ingress remains: identify and close remaining paths.
- A service is renamed or moved to another namespace: overly broad rules do not allow unauthorized access.

Negative tests should confirm **no side effects**: no permission changes, no jobs spawned, no data read, no download URLs generated by a rejected request.

## 10. Integrating Requirements Into CI/CD and Change Management

Reduction should not be a one-time effort. Routes, Ingresses, services, cloud resources, and domains appear continuously with application changes.

A workflow could look like this:

~~~mermaid
flowchart TD
    A["Route / infrastructure change"] --> B["Generate inventory from code & IaC"]
    B --> C{"New public endpoint<br/>or expanded scope?"}
    C -- "Yes" --> D["Owner and security review<br/>requirements / trust boundary"]
    C -- "No" --> E["Static policy checks"]
    D --> E
    E --> F["Deploy to test environment"]
    F --> G["Check effective config<br/>and test external access"]
    G --> H{"Meets requirements?"}
    H -- "No" --> I["Fix or remove exposed path"]
    I --> B
    H -- "Yes" --> J["Controlled deployment"]
    J --> K["Periodic reconciliation / drift detection"]
~~~

### 10.1. What Can Policy Gates Check?

- A new `LoadBalancer`, public IP, ingress, or function URL **must have an owner and business purpose**.
- Do not create public routes to services labeled `internal`, `admin`, or `debug` without an authorized exception.
- Wildcard/default backend rules must be inspected to ensure they do not forward to unapproved functions.
- Database, broker, and debug ports must not be public per baseline.
- Approved endpoints must carry authentication/authorization, protocol, and monitoring requirements matching their risk level.
- If required check data is missing, high-risk changes enter a **pending verification** state rather than auto-passing.

Evaluating static policy on IaC catches errors early, yet **runtime checks** remain necessary because live state can diverge from declarations due to manual edits, controllers, or legacy deployments.

### 10.2. Decision Evidence to Retain

| Evidence | Purpose |
|---|---|
| Before/after inventory with owners and classification | Shows which endpoints were removed, moved private, or kept public with justification |
| Network path and trust boundary diagram | Explains access sources and control placement |
| ADR or security design review | Records options, trade-offs, rationale for keeping/blocking endpoints, and residual risk |
| IaC/gateway/router diffs | Reconciles intended config changes |
| External and internal access test results | Confirms effective behavior in a specific environment/version |
| Exposure drift investigation logs and alerts | Detects new endpoints or anomalous routes post-deployment |

Each piece of evidence must specify **date, version, environment, tested routes/hosts/IPs/ports, and observed results**. A screenshot of `ingress.yaml` does not prove an endpoint is unreachable externally.

## 11. Evaluating Effectiveness and Trade-Offs

### 11.1. Do Not Just Count URLs

An application with 5 routes where one allows running arbitrary commands on the server can be far riskier than an application with 50 routes reading limited public data. **Public endpoint count** is a helpful inventory metric, not a complete measure of risk.

Evaluate by:

- **Unapproved public endpoints/ports without justification:** target is 0 within inventory scope.
- **Exposed admin, debug, and data service routes:** prioritize remediation by sensitivity and exploitability.
- **Inventory coverage:** how many environments, protocols, hosts, and addresses have been reconciled.
- **Time to detect and remediate new endpoint exposure:** measures change control and monitoring effectiveness.
- **Negative test coverage:** how many public access paths are denied as required.
- **Residual risks of mandatory public endpoints:** authorization strength, data limits, anti-abuse protections, and response readiness.

### 11.2. Trade-Offs to Document in Design

| Decision | Benefit | Trade-Off to Manage |
|---|---|---|
| Remove v0 API | Fewer code paths and entry points to maintain | May impact legacy clients; requires migration plan |
| Move admin APIs to private network | Eliminates direct touchpoint from the Internet | Requires operator access solution and incident fallback |
| Split public and internal services | Reduces risk of wildcard routes exposing sensitive features | Increases deployment, routing, and operational overhead |
| Use service identities and fine-grained network policies | Limits blast radius if a workload is compromised | More complex rule management; must test valid business paths |
| Lock routes with allowlists | Prevents new features from auto-exposing | Requires list updates and testing when adding product APIs |

Shutting down endpoints without planning can break active integrations. Assess dependencies and build a rollout/rollback path **without reopening risky defaults**.

## 12. Common Mistakes

### "We already have a WAF, so we don't need to close extra endpoints"

A WAF can filter certain traffic patterns, yet still lets the Internet reach the handler layer and does not prevent business-logic or config bugs. An endpoint with no public need should be removed or moved to an appropriate private path rather than kept solely because a WAF exists.

### "Login is enabled, so the admin API is no longer public"

An admin endpoint returning `401` to unauthenticated callers can still be Internet-exposed. Assess whether external access is needed; if not, add network boundaries and a controlled admin channel.

### "Just delete the DNS record"

Public IPs, load balancers, listeners, or default host routes may keep working. Close paths at the layers actually accepting connections and verify from outside.

### "Switched to ClusterIP, so it's definitely private"

Ingresses/gateways or other proxies might still route to that service; compromised internal workloads can also call it. Check effective connectivity and service-to-service authorization.

### "There's no link on the UI, so nobody knows the endpoint"

Routes can be discovered via scripts, logs, OpenAPI, frontend bundles, history, or probing. **Security by obscurity** does not replace authorization and attack surface reduction.

### "Allow `/api/*` so we don't have to update the gateway"

Wildcard routes can expose internal APIs added later. Use service separation and strict route allowlists; place review gates on changes.

### "External traffic is blocked, so internal auth isn't needed"

Internal workloads can be spoofed or compromised. Maintain least privilege, workload identities, and resource-level authorization even inside private networks.

### "Scanned once and declared secure"

Endpoints evolve across releases, environments, and infrastructure. Test results only confirm **the observed point in time and scope**; enforce drift controls and re-test on change.

## 13. Hands-On Exercise: Reducing Public Endpoints for a Payment Service

A team runs a payment system with:

1. `POST /api/payments`: authenticated customers create payments.
2. `GET /api/payments/{id}`: customers view transactions they own.
3. `POST /api/internal/reconcile`: hourly reconciliation job.
4. `POST /api/admin/refund-any`: operations team issues authorized refunds.
5. `GET /api/debug/config`: temporary config inspection endpoint.
6. `POST /api/webhooks/provider`: provider delivers payment outcomes.
7. Database has a public IP for engineers to connect for support.

The gateway currently forwards all `/api/*` traffic to a single application. Admin routes have JWT auth but no network restrictions. The debug route is off in the production profile, yet can be enabled via an environment variable. The database requires a password while keeping its public port open.

**Tasks:**

1. Classify which endpoints need to be public, private/dedicated admin path, or disabled.
2. Sketch the new access paths and list trust boundaries to protect.
3. Propose at least five tests proving sensitive endpoints are no longer public.
4. Identify two scenarios that could re-expose endpoints later and how to detect them early.

### Suggested Solution

| Entry Point | Approach | Explanation |
|---|---|---|
| `POST /api/payments` and `GET /api/payments/{id}` | Keep public with auth, enforce object authorization | External customers need them, but cannot read/modify others' transactions |
| `POST /api/internal/reconcile` | Move private, callable only by job identity | Background task has no reason for direct Internet exposure |
| `POST /api/admin/refund-any` | Dedicated admin channel + strong authn/authz | High financial impact, no need for open direct Internet access |
| `GET /api/debug/config` | Disable by default; when needed, restrict network, users, and time | Can expose configuration or internal details |
| `POST /api/webhooks/provider` | Keep public with message verification and anti-replay | Partner must connect externally, while event capabilities and permissions stay bounded |
| Database public IP | Close public inbound, use controlled private connectivity | Passwords do not justify leaving a database port on the Internet |

**Sample tests:** Calling reconcile and admin APIs from external networks cannot reach internal functions; testing debug when env var is unset, missing, or misconfigured exposes nothing; attempting public DB connection fails; webhook with bad signature creates no payment event; User A's token reading Transaction B is denied. Also test secondary IP/host paths and IPv6 if present.

**Re-exposure risks:** (1) adding new routes under the `/api/*` wildcard, (2) profile/chart rollbacks turning debug back on or creating public load balancers. Prevent with route allowlists, IaC checks, public exposure reviews, and post-deploy tests; add runtime drift detection.

## 14. Checklist Before Approving Architecture

- [ ] Inventoried hosts, IPs, ports, protocols, routes, methods, and environments reachable from external sources.
- [ ] Every public endpoint has an owner, business purpose, and concrete security requirements.
- [ ] Internal, admin, debug, metrics, database, and queue endpoints are not exposed via wildcards or alternate access paths.
- [ ] Unused routes are removed, dangerous features disabled by default, and legacy client impacts evaluated.
- [ ] Boundaries for client → gateway → app → data and operations → admin are clearly documented.
- [ ] Controls span network, ingress, and application layers; DNS, CORS, or secret route names are not primary defenses.
- [ ] Required public APIs enforce authentication, object-level authorization, data limits, and fail-secure error handling.
- [ ] Public webhooks verify messages, prevent replays, and limit execution permissions.
- [ ] Blocked routes have been tested from external sources, including alternate hosts/IPs/IPv6 and other ingresses if present.
- [ ] Valid internal paths have been verified and impact of retiring old routes has been measured.
- [ ] Regression tests cover restarts, scaling, upgrades, rollbacks, and IaC changes.
- [ ] Retained before/after inventories, config diffs, test results, residual risks, and accountable owners.

**Key Takeaway:** Reducing public endpoints means **narrowing the functions and network paths external actors can touch**, grounded in actual access needs. Inventory both declared and running states, delete unneeded features, move internal services onto controlled paths, isolate admin interfaces, harden mandatory public APIs, and verify with external testing. Combined with **least privilege, secure by default, defense in depth, and fail securely**, attack surface reduction makes architectural decisions explicit, measurable, and backed by evidence before deployment.
