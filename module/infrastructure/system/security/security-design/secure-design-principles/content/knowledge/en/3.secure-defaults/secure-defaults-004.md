# Disable Unused Endpoints and Ports

## Learning Objectives

After this lesson, you can:

1. Distinguish **endpoint**, **listening port**, **published port**, and **permitted connection path**; explain why each requires separate verification.
2. Find entry points with no business purpose across APIs, background services, servers, containers, Kubernetes, and network infrastructure.
3. Design a **default-closed** state for endpoints and network ports, opening only necessary paths with minimal privileges.
4. Apply protective layers at the application, proxy, network, and identity levels; decide when to remove an endpoint, stop a listener, or restrict access.
5. Design tests from multiple network vantage points, verifying both that **no surplus functionality exists** and that **legitimate functionality still works**.
6. Document architectural decisions, owners, residual risks, and evidence before deployment.

## 1. Why Does a Forgotten Endpoint or Port Matter?

Under the **secure defaults** principle, any component without an identified need and explicit authorization should not appear automatically when the system starts. For endpoints and network ports, this directly reduces the **attack surface**.

An order management API might need only `GET /v1/orders/{id}` and `POST /v1/orders` for business logic. However, the deployment also includes:

- `/debug/config` returning part of the runtime configuration.
- `/internal/reindex` triggering a data-writing task.
- `/admin/export-all` originally used only for test exports in development.
- Debugger port `5005` and database port `5432` mapped to externally reachable addresses.
- An admin UI port left open even though the team migrated to another operations tool.

Even with no UI buttons pointing to these paths, anyone can send HTTP requests directly. If a port is listening and reachable over the network, attackers can reach **software actively processing data**. Low usage does not make an endpoint safe.

The risk is not limited to code bugs. A deployed feature without an owner is easily overlooked in authorization testing, dependency upgrades, rate-limit settings, and logging. An unnecessary listener can expose software with known vulnerabilities or create a bypass around the gateway.

**Practical rule:** if it does not serve a defined business or operational function, **do not register the endpoint, do not start the listener, and do not open the network path**. If it is still needed, limit its scope, authenticate, authorize, and verify every boundary.

## 2. Distinguishing Endpoints, Listeners, and Reachability

Related terms that are not synonymous:

| Component | Meaning | Example | Verification Question |
|---|---|---|---|
| **Application endpoint** | A request-handling point by path, method, or protocol. | `GET /internal/metrics`, RPC `Admin.DeleteUser`. | Does the application still register this handler? |
| **Listening socket** | Process binds an address/protocol/port to accept connections. | TCP `127.0.0.1:8080` or `0.0.0.0:8080`. | Which process is listening, and on which interface? |
| **Published port** | Infrastructure config forwarding or assigning an access address to a listener. | Docker `-p`, Kubernetes `NodePort`, load balancer. | From which locations can the service be reached? |
| **Connection policy** | Mechanism permitting/denying traffic between subjects or network zones. | Firewall, security group, Kubernetes NetworkPolicy. | Who can actually connect, even when knowing IP and port? |
| **Application protection** | Verifying identity and permissions on actions/resources. | Checking permissions before exporting reports. | If a network path opens by mistake, does the service block unauthorized operations? |

One TCP port can serve many HTTP endpoints. Disabling `/debug/config` does not mean closing port `443`, since valid APIs use that port. Conversely, blocking port `443` from the Internet might not remove `/debug/config` for internal workloads still reaching the service.

**Hiding menus, keeping URLs unpublished, or choosing obscure path names does not disable an endpoint.** A `403` response proves the current request was denied, not that the route was removed. A `404` response may come from the gateway while the backend still keeps the internal route.

### Bind Address Is Also an Architectural Decision

- `127.0.0.1` is IPv4 loopback only for that host/network namespace and does not accept direct connections from other machines over regular network addresses.
- `0.0.0.0` binds a listener on all IPv4 addresses of that network environment; actual reachability still depends on firewalls, NAT, and infrastructure layers.
- `::1` is IPv6 loopback; a `::` listener may accept IPv6 connections and have platform-dependent dual-stack behavior.
- Inside a container, `127.0.0.1` is loopback **within the container's network namespace**; do not assume it equals the host loopback.

Never judge exposure solely by port number. Examine **process, bind address, network path to the listener, and access policies** together.

## 3. Commonly Overlooked Entry Points

### 3.1. Inside the Application

Experimental, admin, debug, API doc, upload, bulk export, callback/webhook, actuator, health check, and metrics endpoints must be inventoried. Not every internal endpoint must be deleted; some support orchestration or monitoring. However, each needs a valid reason to exist, authorized callers, and an appropriate response payload.

For example, `/health/live` reporting only liveness has different requirements from `/debug/environment` returning environment variables. Admin endpoints may require high privileges, private-channel connections, and auditing; a simple load-balancer probe may not use the same authentication form yet must still restrict content and access paths.

### 3.2. Outside the Application

Even after API code removes debug routes, infrastructure may still leave things open:

- SSH/RDP ports, remote debuggers, DB or cache admin interfaces.
- Message broker dashboards, profilers, job managers, or management servers.
- App-server web consoles, sample plugins, and image-bundled services.
- `NodePort`/`LoadBalancer` ports lingering after a feature is retired.
- Legacy ingress paths or DNS records still pointing to another backend.
- Legacy HTTP methods, protocols, or services active on the same port.

**Unused endpoints and unused ports require two separate inventories.** A business port may need to remain open while multiple routes on it must be removed. Conversely, a valid route can be over-exposed by how the port is published.

## 4. Start from Diagrams and Trust Boundaries

Suppose a sales system runs on Kubernetes with a gateway, Order API, worker, and database:

```mermaid
flowchart LR
    X["Internet Client"] -->|"HTTPS 443"| G["Ingress / Gateway"]
    G -->|"Internal HTTP 8080"| A["Order API"]
    A -->|"DB 5432"| D[("Private PostgreSQL")]
    A --> Q[("Internal Queue")]
    Q --> W["Worker"]
    M["Authorized Operations Channel"] -->|"Controlled access"| O["Monitoring / Admin"]
    B["Redundant debug endpoints / admin ports"] -. "Not deployed / not opened" .-> A
```

**Trust boundaries** to verify:

1. **Internet → Ingress:** only approved public routes have an inbound path; edge auth and rate limiting act as supporting layers.
2. **Ingress → Order API:** only permitted source workloads may connect; Order API still checks per-resource permissions even when the gateway has authenticated the caller.
3. **API → PostgreSQL:** the DB needs no Internet listener; only workloads with the right identity and permissions may access it.
4. **Queue → Worker:** the worker typically only needs to consume jobs from the broker and call approved dependencies; it does not need an inbound admin port by default.
5. **Operations → System:** if dashboards or consoles are needed, use an authenticated, network-restricted, audited, owned administrative path.

A bypass path exists if the API is protected only at the gateway while internal callers can hit the service directly and skip permission checks. Thus, **network policy and in-service authorization serve different goals**: network policy restricts connectivity, while authorization controls actions and resources.

## 5. Decision Process: Remove, Disable, or Restrict?

Not every endpoint and port shares the same treatment. Classify them:

| Situation | Preferred Decision | Rationale |
|---|---|---|
| Unused experimental endpoint | Remove handler and related dependencies from production artifacts. | Completely eliminates invocation risk and maintenance burden. |
| Debug feature needed only in dev | Do not register route / start listener in production; default config off. | Avoids risks from forgotten toggles or config drift. |
| Business API requiring public access | Keep approved route with auth, authorization, input validation, and rate limits. | Preserves legitimate functionality without opening extra entry points. |
| Metrics endpoint serving only collectors | Keep if needed, restrict network/identity to collectors and limit exposed data. | Supports observability without leaking internal info. |
| DB serving only internal workloads | Never expose DB port publicly; restrict listener/connectivity and use least-privilege accounts. | Shrinks who can attempt attacks against the data service. |
| Admin tool needed during incidents | Separate operational path, limited permissions, time-bound activation if appropriate, audited. | Enables maintenance without leaving admin doors open indefinitely. |
| Old port with no needed process | Stop service, remove publish/forward rules, and update policies. | Removes both the listener and surplus network path. |

When a feature is allowed to exist, never rely solely on "it is on a private network." An internal workload can be compromised or an ingress rule misconfigured.

### Four Questions for Every Entry Point

1. **Who needs it?** Identify the owner and concrete business/operational workflow.
2. **Where must it be reachable from?** Internet, load balancer, Pod, VM, admin workstation, or localhost?
3. **What can calling it do?** Only read status, alter config, enqueue jobs, access data, or elevate privileges?
4. **What happens when unused or misconfigured?** Route unregistered, listener not started, connection refused, or action denied?

If you cannot answer these, do not expose the entry point by default in a new environment.

## 6. Inventory Endpoints and Ports Before Making Changes

An inventory can draw from API specs, source-code routers, framework configs, process and listener lists, Docker/Kubernetes manifests, load balancers, ingress, DNS, firewalls, security groups, and admin paths.

| ID | Asset | Environment | Authorized Consumers | Decision | Evidence |
|---|---|---|---|---|---|
| E01 | `GET /v1/orders/{id}` | Production | Authenticated & authorized users | Keep via gateway | Per-order permission tests; route list. |
| E02 | `GET /debug/config` | Production | No need | Do not register | Runtime route check and internal probe. |
| E03 | `GET /metrics` | Production | Monitoring collector | Allow collector only | Connectivity tests from collector and unauthorized Pod. |
| P01 | Ingress TCP `443` | Production | Internet | Controlled exposure | LB config and external connection test. |
| P02 | API TCP `8080` | Production | Approved ingress | Internal only | NetworkPolicy and cross-namespace test. |
| P03 | DB TCP `5432` | Production | Order API & authorized tasks | Private | Listener, security group, DB permission checks. |
| P04 | Debugger TCP `5005` | Production | No need | Not running / unpublished | Process, socket, and probe checks. |

**Every row must have an owner and approver**, especially exceptions. Documentation is the starting point; runtime state shows what the system actually exposes.

### Additional Observation Sources

On a Linux host, inspect listeners within your administrative scope using:

```bash
ss -lntup
```

In Docker or Kubernetes, inspect authorized deployment resources:

```bash
docker ps --format 'table {{.Names}}\t{{.Ports}}'
kubectl get svc,ingress -n production
kubectl get networkpolicy -n production
```

These commands show listeners or network publishing declarations; they are **not complete proof** of reachability from every zone. Cross-check against load balancers, firewalls, routes, NetworkPolicies, and connection tests from appropriate vantage points. Inspect only systems, namespaces, and environments you are authorized to access.

## 7. Disabling Endpoints at the Application Layer

### 7.1. Do Not Register Routes When Disallowed

FastAPI example using explicit conditions to avoid registering a diagnostic endpoint in production. `/internal/diagnostics` is enabled only in permitted non-production environments with separate protection.

```python
from collections.abc import Callable, Mapping
from fastapi import Depends, FastAPI


def create_app(
    config: Mapping[str, str],
    require_operator: Callable[..., None],
) -> FastAPI:
    # Disable default doc UIs unless publishing is intended.
    app = FastAPI(
        debug=False,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    @app.get("/health/live")
    def live() -> dict[str, str]:
        return {"status": "ok"}

    # Missing/unfamiliar values must not automatically open features.
    environment = config.get("APP_ENV", "").strip().lower()
    permitted_environment = environment in {"development", "staging"}
    explicitly_enabled = (
        config.get("ENABLE_INTERNAL_DIAGNOSTICS", "").strip().lower()
        == "true"
    )

    if permitted_environment and explicitly_enabled:
        @app.get(
            "/internal/diagnostics",
            dependencies=[Depends(require_operator)],
        )
        def diagnostics() -> dict[str, str]:
            return {"status": "diagnostics-enabled"}

    return app
```

`require_operator` is an **authentication/authorization dependency provided by the real system**; the example leaves identity verification undefined to avoid assuming a nonexistent mechanism. Even when enabled in staging, network restrictions and output limits remain necessary.

Distinguish clearly:

- **Route not registered:** the app has no handler for that path; this disables the feature at the source.
- **Route exists and returns `403`:** the current caller is denied, yet the route still exists and requires full protection.
- **Hidden from OpenAPI or UI:** neither removes the handler nor prevents direct URL calls.
- **Blocked at the gateway:** closes one access path, while direct backend calls from the internal network may still exist.

In practice, the application still must **protect legitimate APIs**: authentication, per-resource authorization, input validation, and no error leaks. Disabling extra endpoints is one attack-surface reduction layer, not a substitute for others.

### 7.2. Testing Unregistered Routes

Verify the runtime route list and HTTP response in tests:

```python
from fastapi.testclient import TestClient


def test_production_does_not_register_diagnostics():
    app = create_app(
        {"APP_ENV": "production", "ENABLE_INTERNAL_DIAGNOSTICS": "true"},
        require_operator=lambda: None,
    )
    assert "/internal/diagnostics" not in {
        route.path for route in app.routes
    }
    assert TestClient(app).get("/internal/diagnostics").status_code == 404


def test_missing_configuration_keeps_diagnostics_off():
    app = create_app({}, require_operator=lambda: None)
    assert "/internal/diagnostics" not in {
        route.path for route in app.routes
    }
```

`require_operator=lambda: None` in the test only helps instantiate the app to check **route registration conditions**; it is **not** an authentication implementation example. Real production testing must use real authentication and verify permissions even on direct backend calls. Unit tests do not prove the network blocks ports properly.

### 7.3. Avoid Error-Prone Config Patterns

```python
# INSECURE: missing env var leaves debug enabled.
debug_enabled = config.get("DEBUG", "true") == "true"

# SAFER: enable only on exact value match and permitted environment.
debug_enabled = (
    config.get("APP_ENV") == "development"
    and config.get("ENABLE_DEBUG") == "true"
)
```

For sensitive features, treat **missing values, wrong types, unexpected strings, wrong environments, or unavailable config sources** as disabled; if essential access-control config is missing, the service may need to refuse to start rather than run unprotected.

## 8. Closing Ports and Network Paths Across Infrastructure Layers

### 8.1. Hosts and Processes

When a port is no longer used:

1. Find the process, service, or container owning the socket; verify it is truly unneeded for business or operations.
2. **Stop or remove the service** rather than merely adding a firewall rule while leaving the listener running.
3. If the service is still needed, configure it to bind only on approved interfaces, disable unused debug/admin ports, and limit connections.
4. Remove redundant forward/NAT rules, load balancer listeners, and firewall policies.
5. Test from external and internal locations; verify required capabilities still function.

For instance, PostgreSQL serving only Order API typically needs no Internet exposure. Even when listening solely on a private network, database authentication and permissions remain essential. Never treat "port is not public" as proof that all accounts are safe.

### 8.2. Containers: Images, Listeners, and Port Publishing

A container may have a listener on `8080` without publishing it to the host if called only over an internal network. Likewise, simply deleting `EXPOSE` from a Dockerfile does not guarantee the inner process stops listening or the port is protected. `EXPOSE` is primarily metadata; publishing mechanisms like `-p` establish actual port mappings.

Example configuration unsuitable for an internal-only database:

```text
# Illustrates risky configuration if the host is reachable from external networks.
docker run -p 0.0.0.0:5432:5432 postgres
```

When architecture requires the DB to serve only application containers, pick an appropriate private network, do not publish the DB port to public interfaces, restrict DB identities/credentials, and verify from relevant network zones. Avoid applying a rigid command template across every deployment model.

### 8.3. Kubernetes: Service Differs from Connection Permission

The template below shows an API exposed **in-cluster** via `ClusterIP`, paired with a NetworkPolicy permitting ingress to `orders-api` Pods only from labeled ingress-controller Pods in a defined namespace.

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: production
spec:
  type: ClusterIP
  selector:
    app: orders-api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 8080
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-ingress
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: ingress-system
          podSelector:
            matchLabels:
              app.kubernetes.io/name: ingress-nginx
      ports:
        - protocol: TCP
          port: 8080
```

Meaning of the example:

- `ClusterIP` does not provision a public `LoadBalancer` address, yet Pods in the cluster **can connect internally** without appropriate network controls.
- The NetworkPolicy selects `orders-api` Pods; for ingress, only sources matching the rule's selectors are allowed on Pod port `8080`. Effective policies are **combined additively**; another policy could permit extra traffic.
- Namespace/Pod selectors work only if actual labels match. Ingress controllers sometimes operate with specialized network modes, `hostNetwork`, or proxying mechanisms; verify actual traffic paths.
- The cluster must run a networking solution supporting NetworkPolicy. Otherwise, this YAML declaration **creates no actual connection restrictions**.
- Blocking Pod ingress does not delete `/debug` routes, block every host/network-namespace path, or replace app authentication/authorization.

Legitimate direct access from monitoring, health probes, or other services must be explicitly defined and tested separately. Never copy an illustrative snippet straight to production without verifying labels, CNI support, and communication needs.

### 8.4. Firewalls, Security Groups, and Load Balancers

A broad ingress rule `0.0.0.0/0` on an admin port exposes the service to any IPv4 source. In dual-stack deployments, review corresponding **IPv6 rules** as well; fixing IPv4 rules alone does not necessarily close IPv6 access.

For genuinely required ports, use minimal source and destination allowlists. Never open wide port ranges "for easier troubleshooting later," especially on databases, brokers, operational dashboards, debuggers, and control planes. Keep definitions aligned across security groups, NACLs/firewalls, LB listeners, DNS, and system configs.

## 9. Designing Observable Tests

Complete testing inspects both **HTTP paths** and **network connectivity paths**, from multiple vantage points:

| Test Vantage Point | What It Can Detect |
|---|---|
| External client via public domain | Is an endpoint exposed to the Internet or misrouted through the gateway? |
| Pod/VM in same application zone | Can callers hit the backend directly to bypass the gateway? |
| Unauthorized internal workload | Do network policies and target service auth block properly? |
| Approved administrative channel | Are required operational features still accessible with proper rights? |
| Service's own runtime | Were unused routes or listeners actually removed? |

For each inventory item, record at minimum:

1. **Baseline:** version, environment, test accounts, path diagram, and active policies.
2. **Test conditions:** caller source, IP/interface, protocol/port, HTTP method/path, identity, and role.
3. **Expectation:** unregistered route, connection failure, `401/403`, or authorized action succeeds per architectural decision.
4. **Evidence:** runtime route/listener tables, policy configs, HTTP responses, DB/queue state, and secret-redacted logs.
5. **Restore:** if testing involved temporary policy tweaks, restore configs and re-run the baseline.

### Suggested Test Matrix

| ID | Condition | Acceptance Criteria |
|---|---|---|
| T01 | Call `/debug/config` via production gateway | Endpoint unavailable; no config leaked. |
| T02 | Call `/debug/config` directly from app network | Route not registered in production artifact. |
| T03 | Valid `GET /v1/orders/{id}` call | Succeeds with proper authentication and authorization. |
| T04 | Use tenant A token to read tenant B order | Denied; returns no tenant B data and no side effects. |
| T05 | Probe supposedly private DB port `5432` from Internet | No unauthorized access path established. |
| T06 | Call internal API `8080` from unauthorized workload | Blocked at network or service; no unauthorized operation. |
| T07 | Inspect runtime for debugger listener `5005` | No listener / no debug tool running in production. |
| T08 | Missing debug flag or unexpected config value | Debug endpoint does not enable automatically. |
| T09 | Call metrics endpoint from authorized collector | Succeeds and returns no secrets beyond observability purpose. |
| T10 | After removing a rule / stopping old service | No surplus endpoints/ports remain while permitted features work. |

### HTTP Responses Are Not Complete Evidence

Consider these outcomes:

- A `404` from the gateway may only mean the gateway has no route; the backend directly might still keep the endpoint.
- A `403` means authorization rejected one caller; the route may still exist and need protection.
- `Connection refused` usually indicates no listener accepted the probed path; `timeout` can indicate a firewall or network issue. Both reflect only the **probed path at that moment**.
- A port absent in external checks could still be listening inside a container, another namespace, or internal interface.

Therefore, combine **intended configuration, running state, and live connectivity tests**. Never conclude "completely closed" from a single command or HTTP status code.

### Avoid Out-of-Scope Disruptive Testing

Use only authorized environments, accounts, and network sources. If probing ports or endpoints, cap retries and rates to avoid service impact. For firewall, ingress, and network policy edits, prepare rollback paths to avoid locking out operators.

## 10. Practice Scenario: Payment Service Release

A team develops a payment application with this architecture:

- `POST /payments` and `GET /payments/{id}` are business APIs behind the gateway.
- `POST /internal/replay-payments` is used in test environments to replay transactions.
- `GET /debug/headers` logs and returns request headers.
- `GET /metrics` is scraped by an internal collector.
- Payment API listens on TCP `8080`; DB on `5432`; debugger on `5005`.
- Infrastructure currently publishes both `8080` and `5005` to the host, while the firewall restricts only the DB.

### Problem

Identify which features and ports to disable, keep, and restrict in production. Also assess the risk when the application checks permissions only at the gateway.

### Solution Guidance

| Component | Decision | Verification Method |
|---|---|---|
| `POST /payments`, `GET /payments/{id}` | Keep via HTTPS gateway; require auth, authorization, data limits, and needed idempotency/anti-replay controls. | Functional and unauthorized tests, including direct backend calls. |
| `/internal/replay-payments` | Do not register in production if test-only. If replay is a real business need, redesign as an authorized, audited, scoped admin operation. | Route inventory and internal/Internet probes. |
| `/debug/headers` | Remove from production artifacts; avoid logging/returning `Authorization` or tokens. | Route absent; logs contain no sensitive headers. |
| `/metrics` | Keep if needed by collector; allow only approved sources and restrict data. | Collector succeeds, unauthorized workloads cannot read. |
| API `8080` | Accept traffic only from approved ingress or authorized services; do not publish directly to host/Internet. | Inspect manifests, policies, listeners, and test from multiple zones. |
| Debugger `5005` | Do not start debugger listener or tools in production. | Inspect processes and listening sockets. |
| PostgreSQL `5432` | Allow internal connections only from required workloads with minimal DB privileges. | Test from unauthorized networks and inspect DB grants. |

If the API implicitly trusts any request hitting `8080` directly, a misconfigured network policy or compromised workload bypasses gateway checks. **Blocking direct access and enforcing authorization in the API are complementary controls**. For payment operations, the API must bind identity, action, resource, and replay protection; closing the debug port alone is insufficient.

### Sample Short Architecture Decision Record

> **ADR — Restricting Payment API Entry Points**
>
> **Context:** Current packaging exposes both the business and debugger ports, and experimental routes remain active in production.
>
> **Requirements:** Internet traffic reaches only approved payment APIs via HTTPS gateway; test/debug routes and debugger listeners do not exist in production; DB serves only authorized workloads.
>
> **Decision:** Strip experimental routes from production artifacts; retain only the needed API listener; route via approved ingress; apply network policies and least-privilege workload identities; enforce resource authorization in Payment API.
>
> **Trade-offs:** Harder to attach a live debugger directly. Use access-controlled logs/metrics/tracing and appropriate incident support procedures.
>
> **Evidence:** Runtime route and listener tables, ingress/network configs, tests from external clients and internal workloads, authorization tests, and sign-off that required ops paths still work.
>
> **Residual risk:** Network policy misconfigurations or API authorization bugs remain possible; mitigate via change control, drift monitoring, and regression testing.

## 11. Maintaining a Closed State Post-Deployment

Surplus entry points can reappear during framework upgrades, plugin activations, Helm chart shifts, added port mappings, or config rollbacks. Turn "open only what is needed" into repeatable controls:

1. **Allowlist:** store routes, methods, protocols, ports, sources, targets, and rationale per environment; mark time-bound exceptions clearly.
2. **Pre-deploy config checks:** review ingress edits, LB listeners, Service types, container port publishing, firewalls/security groups, and debug flags.
3. **Post-deploy runtime checks:** compare running routes/listeners/policies against the approved list; catch unexpected new ports or endpoints.
4. **Regression tests:** probe disabled endpoints from both external and internal networks; verify needed APIs still work with proper permissions.
5. **Drift monitoring:** alert when a new port opens to the Internet, an admin endpoint is added, or a network policy is deleted/modified out of band.
6. **Recovery readiness:** store intended configurations, identify owners, and prepare steps to return to a safe state upon unauthorized change.

### Common Assessment Mistakes

| Misconception | Real Problem | Fix |
|---|---|---|
| "There is no UI button, so the endpoint is off." | The handler may be directly callable via URL. | Remove/unregister the route and inspect the runtime route table. |
| "Dockerfile does not `EXPOSE` this port, so it is closed." | The process can still listen; ports can be published via runtime config. | Inspect actual listeners and port mappings. |
| "Using ClusterIP means no other Pod can call it." | ClusterIP is usually reachable cluster-wide without matching network policies. | Apply policies and test from real sources. |
| "Gateway returned 404, so the backend has no endpoint." | The backend may still have a direct call path. | Check router config and probe from an authorized internal network. |
| "IP allowlisting alone protects the admin API." | Authorized IPs or internal workloads can be abused. | Protect with identity, authorization, and auditing. |
| "Closing every admin port is always better." | Can break health checks, recovery, or mandatory ops paths. | Keep required paths minimally scoped, owned, and tested. |
| "IPv4 is disabled, so we are done." | IPv6 listeners or firewalls may still be open. | Check both IPv4/IPv6 and all associated LB/NAT paths. |

## 12. Pre-Release Review Checklist

- [ ] Inventory exists of endpoints by path/method or RPC, plus listeners by protocol/port/interface.
- [ ] Every endpoint/port has a purpose, environment, owner, and authorized consumers/sources.
- [ ] Unneeded experimental, debug, demo, and admin endpoints are removed or unregistered in production.
- [ ] **Hiding UI/OpenAPI** is not confused with disabling the actual route.
- [ ] Unused processes, containers, and services are stopped; no surplus debug/admin listeners remain.
- [ ] Container publishing, Kubernetes Service/Ingress, LB, firewall, and security group configs open only needed connections.
- [ ] IPv4, IPv6, internal paths, public paths, and administrative channels are all reviewed.
- [ ] NetworkPolicy/network controls are supported and actually effective at runtime.
- [ ] Retained endpoints enforce appropriate authentication, per-resource authorization, and input validation.
- [ ] External **and** internal tests prove no gateway bypasses or out-of-scope permissions exist.
- [ ] Needed endpoints such as business APIs, health/metrics, and operational paths continue working per policy.
- [ ] Missing or invalid config values do not automatically enable sensitive features.
- [ ] Artifacts include route/listener/policy/test evidence, residual risks, owners, and recovery plans.

**Remember:** Disabling unused endpoints and ports is more than closing a few firewall ports. It means **eliminating unnecessary capabilities at the source**, then explicitly governing valid entry points across application, network connectivity, and access permissions. A secure-by-default design tells you **which entry points exist, who can reach them, who may perform which actions, and how to prove that state before deployment**.