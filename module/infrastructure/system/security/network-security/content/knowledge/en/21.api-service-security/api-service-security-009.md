# Protecting Health Check and Management Endpoints in API and Network Service Security

**Health check endpoints** are used by operational systems to determine whether a process, instance, or service is alive, ready to receive traffic, or finished starting up. **Management endpoints** expose administrative surfaces to inspect or modify system state—such as viewing metrics, inspecting configurations, tuning log levels, reading runtime internals, or executing administrative operations. Both endpoint types frequently live on the same application, yet **do not share the same sensitivity, access needs, or protection policies**.

Within the **API and network service security** chapter of the **SECURITY_NETWORK_SECURITY** module, protecting these endpoints involves firewalls, network segmentation, VPN/ZTNA, TLS/mTLS, authentication, authorization, IDS/IPS monitoring, DNS protection, cloud architecture, and overload defense. A route named **`/health`** is not automatically harmless because of the word "health"; a route prefixed **`/internal`** is not automatically private if a load balancer still exposes it publicly.

This lesson focuses on **keeping health checks reliable for orchestrators** while **never exposing sensitive info or administrative rights** to unauthorized zones. Examples use **`.example`** hostnames, private IP ranges, and synthetic resource names. Perform active probes and policy edits only in labs or authorized systems with proper recovery plans.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **liveness, readiness, startup probes, synthetic health checks**, and management operations.
2. Identify legitimate callers for each endpoint: kubelet, load balancer, monitoring, SRE, SOC, or API consumer.
3. Assess risks of **information disclosure, secret leaks, config tampering, resource abuse, and firewall bypasses**.
4. Design topologies separating **public API, probe surface, metrics plane, and management plane** under least privilege.
5. Apply authentication/authorization, mTLS, VPN/ZTNA, network policies, and auditing appropriately at each layer.
6. Configure, analyze, and test **Kubernetes** probes without triggering restart loops or cascading failovers.
7. Evaluate exposure of **Spring Boot Actuator** or equivalent administrative endpoints on other services.
8. Explain why a lone HTTP 200 proves neither application readiness nor overall system security.
9. Design minimal responses, rate/timeout budgets, and monitoring so health checks never become DoS vectors.
10. Build **positive/negative test matrices**, rollout/rollback plans, and incident response runbooks.

## 2. How Do Health Endpoints Differ from Management Endpoints?

| Type | Goal | Legitimate Caller | Desired Data / Privilege Level |
|---|---|---|---|
| **Liveness** | Decide whether the container/process needs restarting | Authorized orchestrator, internal agent | Tiny signal revealing no dependencies |
| **Readiness** | Decide whether the instance can receive new traffic | Orchestrator/LB as appropriate | Readiness state, minimal info |
| **Startup** | Indicate whether app initialization finished | Orchestrator | Startup status, no debug details |
| **Load balancer health** | Select backends in target pools | LB or health-check service | Reflects serving health along the LB path |
| **Synthetic transaction** | Verify real user flows across actual hops | Identified/authorized monitoring | Controlled business check with auditing |
| **Metrics** | Observe latency, resources, errors, business SLIs | Authorized monitoring scraper | Bounded metadata, zero secrets |
| **Management read-only** | Inspect configuration/threads/runtime/status | SRE/operations/SOC per role | Often highly sensitive; requires auth and logs |
| **Management mutation** | Change config, log levels, caches, restart, shutdown | Approved admin | High privilege; requires strong auth and approval |

**A developer-written `/status` endpoint can do anything.** Route names do not define actual behavior: verify code, frameworks, plugins, and route mappings.

### 2.1. First Question: Data Plane or Management Plane?

- **Data plane:** handles user business requests, typically over public or B2B APIs.
- **Management plane:** serves operators, orchestrators, monitoring systems, and config tools.
- **Control plane:** governs configuration, deployment, and routing, often hosting APIs that alter policies, traffic, or identities.

A minimal health endpoint may sit on the data plane to verify the exact serving listener. However, **never expose the entire management plane to the Internet simply because an LB needs to read a health route**.

## 3. Trust Boundaries for Operational Endpoints

~~~mermaid
flowchart LR
    INTERNET[Public Client] --> EDGE[CDN / WAF / LB]
    EDGE -->|Public API routes| APP[Application listener]
    LB[LB Health Checker] -->|Minimal probe| HEALTH[Probe listener or route]
    K[Kubelet / Orchestrator] -->|Liveness/readiness/startup| HEALTH
    MON[Monitoring scraper] -->|mTLS / auth| MET[Metrics endpoint]
    SRE[SRE via VPN/ZTNA] -->|MFA + RBAC| MGMT[Management API]
    MGMT --> OPS[Runtime / Config Operations]
    APP --> DATA[(Data + Dependencies)]
    EDGE -.Not routed.-> MGMT
    MGMT -.Audit events.-> SIEM[SIEM / SOC]
    HEALTH -.Probe status.-> OBS[Metrics & alerts]
~~~

This diagram is a reference architecture. In practice, probes and the app may share a listener, yet **public routing rules**, caller identities, and response policies must be explicitly defined.

### 3.1. Layering Entry Paths

| Network Zone | Permitted | Should NOT Have Default Access |
|---|---|---|
| Public Internet | Public APIs and minimal public health endpoints only if strictly required | Debug, heap dumps, env, loggers, management mutations |
| Edge/LB | Probe approved backend, port, and path | Full management API access |
| Orchestrator/node | Probe Pods/workloads via managed mechanism | Config modification or secret extraction from management plane |
| Monitoring network | Scrape needed metrics with appropriate identity | Shutdown, logger mutation, runtime dumps |
| SRE/admin network | Management operations per role, approval, and audit | High privileges for every account/device |
| Service-to-service | Authorized application APIs, internal health where needed | Trusting all private IPs as admins |

**Private IPs never guarantee total safety.** A compromised workload in the same VPC/namespace can hit management endpoints if segmentation and authentication are weak.

## 4. Liveness, Readiness, and Startup Probes: Three Different Questions

The three probes are not interchangeable—they drive distinct recovery actions in orchestrators.

### 4.1. Liveness: Is the Process Stuck?

**Liveness probes** answer: *is the container/process in a state where restarting it will restore health?* Examples: deadlocked processes, frozen event loops, or total inability to answer basic requests.

Never put a shared dependency like a database or payment gateway inside **liveness** if restarting cannot fix that outage. If every Pod checks a failing DB and restarts together, the system triggers a **restart storm** that worsens the incident.

### 4.2. Readiness: Can the Instance Take New Traffic?

**Readiness probes** answer: *does this instance meet requirements to join new traffic distribution?* When readiness fails, systems like Kubernetes Services generally stop picking the Pod as an endpoint **for new connections**, subject to endpoint and data-plane convergence.

This does not necessarily sever existing connections immediately; exact behavior depends on LB/proxies and the app. **Failing readiness does not restart containers.**

A readiness check may verify:
- Essential app components initialized.
- Listeners/routing and critical configuration ready.
- Dependencies **truly mandatory to serve live requests** are healthy, evaluated with caching/timeouts.
- Instance is not draining or in maintenance mode.

**Do not mechanically wire every external service into readiness.** Optional dependencies, or those with fallbacks, should not pull all replicas out of service.

### 4.3. Startup: Has Initialization Finished?

**Startup probes** protect slow-starting apps performing migrations or warm-up. In Kubernetes, until the startup probe succeeds, it **holds off liveness and readiness probes**; once startup passes, those two run per their schedules.

Startup does not replace readiness long term, nor should it mask a perpetually broken dependency.

### 4.4. Behavior Comparison Table

| Probe | Question | After Repeated Failures | External Dependencies? |
|---|---|---|---|
| **Liveness** | Will a restart restore service? | Kubelet may restart container per policy | Usually **avoid** shared dependencies |
| **Readiness** | Should instance receive new requests? | Pod marked unready and removed from endpoints per platform | Only truly critical ones, evaluated carefully |
| **Startup** | Has startup finished? | May restart if failure threshold exceeded | Depends on startup design |
| **Synthetic health** | Do real user transactions work end-to-end? | Fires alerts/SLOs; does not force kubelet restarts | Can cover multiple dependencies |

**Probe failures must trigger intended recovery.** Never tune probes based solely on localhost 200s without simulating production faults.

## 5. Pod Lifecycle and Probes

~~~mermaid
flowchart TD
    START[Container starts] --> SP{Startup probe succeeds?}
    SP -->|Not yet, within budget| WAIT[Wait and continue probing]
    WAIT --> SP
    SP -->|Failure threshold exceeded| RESTART[Restart container per policy]
    SP -->|Yes| LP{Liveness OK?}
    LP -->|No, exceeds failure threshold| RESTART
    LP -->|Yes| RP{Readiness OK?}
    RP -->|Yes| TRAFFIC[Eligible for Service traffic]
    RP -->|No| NTRAFFIC[Excluded from new traffic]
    TRAFFIC --> RP
    NTRAFFIC --> RP
~~~

This is a conceptual Kubernetes model. API server, EndpointSlice, kube-proxy/CNI, and load balancers exhibit convergence delays—state transitions are not always instantaneous.

### 5.1. Security Impact

An expensive liveness probe or one calling external networks can fall victim to load spikes; attackers flooding public APIs can stall probes and trigger fleet-wide restarts. Therefore:
- Keep probes **lightweight, stable, and time-bounded**.
- Never let ordinary user requests hold locks or threads that stall health responses.
- Never return stack traces/DB details on probe failure.
- Size budgets and thresholds carefully, and monitor restart loops.
- Never use liveness to "heal" shared dependency outages.

## 6. Designing Minimal Health Responses

### 6.1. Healthy Response Example

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"status":"UP"}
~~~

If JSON is unnecessary, a bare status code or tiny body also works. Systems may return **`200`, `204`**, or other agreed success codes, provided checkers expect them.

### 6.2. When Not Ready

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{"status":"NOT_READY"}
~~~

**`503`** here illustrates a readiness failure. Frameworks may emit **`OUT_OF_SERVICE`**, **`DOWN`**, or custom statuses. What matters is that orchestrators/LBs interpret the configured status accurately.

### 6.3. Keep Health Responses from Becoming System Documentation

Never expose via health checks:
- DB server names, schemas, private IPs/subnets, internal DNS.
- Software versions/unneeded vulnerability clues.
- Stack traces, exceptions carrying credentials or tokenized URLs.
- Cluster membership or detailed topology.
- Filesystem paths, environment variables, or runtime flags.
- Upstream/partner endpoint lists or node lists.
- Authentication error details or internal user states.

Reserve those details for **authenticated diagnostics APIs**, internal logs, and least-privilege monitoring dashboards.

### 6.4. Health Checks and HTTP Caching

Probes reflect live runtime state; caching serves stale answers, keeping broken instances in pools or pulling healthy ones. For live-state endpoints, **prevent unintended caching** (e.g., `Cache-Control: no-store`), while checking whether provider health checkers honor headers.

**Never let a public CDN cache a shared health response and treat it as proof of individual backend readiness**; separate edge status from per-target readiness.

## 7. What Can Management Endpoints Expose?

Runtimes and frameworks expose various operational endpoints; depending on versions and plugins, these include:

| Endpoint / Feature | Operational Value | Risk If Publicly Exposed |
|---|---|---|
| Health details/dependencies | Spot which service/DB failed | Leaks infra topology and dependency states |
| Metrics/Prometheus | CPU, memory, latency, per-route counters | Leaks hostnames, URLs, tenant labels, topology, or sensitive label data |
| Environment/configuration | Inspect properties and flags | Can leak secrets or security settings |
| Heap dump | Analyze memory leaks | Can contain tokens, passwords, PII, and live app data |
| Thread dump | Diagnose deadlocks | Can leak paths, classes, URLs, stacks, and sensitive context |
| Logger management | View/change log levels | Enabling debug leaks tokens/PII or spikes load |
| Shutdown/restart | Lifecycle control | Immediate service disruption if abused |
| Route mappings/beans | Debug app wiring | Exposes admin paths, framework internals, attack surface |
| Log files/audit events | Investigate incidents | Leaks accounts, endpoints, secrets if logging is sloppy |
| Cache management | Flush or invalidate | Spikes DB load, alters user behavior |
| Feature flags/config writes | Runtime tuning | Can bypass auth, disable monitoring, or expose routes |

**Not every product/framework enables all of these by default.** Verify the actual running build, dependencies/plugins, and exposure config. Treat state-mutating endpoints as **privileged operations**, not ordinary HTTP routes.

### 7.1. Read-Only Does Not Mean Low Risk

Heap dumps or environment views use HTTP `GET`, yet return enough data to compromise credentials or map internal topology. **Restricting read access is just as vital as restricting writes.**

### 7.2. Path Names Are Not Security Controls

It is inadequate to merely:
- Rename **`/actuator`** to an obscure string.
- Prefix routes with **`/internal`** or **`/debug`** while leaving them public.
- Move management from port 8080 to 9091 while leaving firewalls open to the Internet.
- Check only a caller-supplied **`X-Internal: true`** header.
- Restrict by IP while reverse proxies blindly trust any `X-Forwarded-For`.

**Security by obscurity** cuts scan noise, yet never replaces identity, network isolation, and auditing.

## 8. Risk Model for Health and Management Endpoints

Potential actors include:
- Internet callers probing public routes.
- Valid clients attempting out-of-scope management endpoints.
- Compromised workloads in the same subnet/namespace.
- Compromised operator accounts with leaked tokens or missing MFA.
- Operators editing CDN/LB/Ingress and accidentally exposing management routes.
- Compromised CI/CD pipelines/agents altering monitoring/probe configs.
- Traffic floods starving health endpoints of timely responses.

### 8.1. Common Risk Chains

**Information disclosure:**

~~~text
Public management route
    -> missing AuthN or weak AuthZ
    -> response exposes config/metrics/dumps
    -> leaks service identities or sensitive data
~~~

**Unauthorized operational changes:**

~~~text
Mutating admin endpoint
    -> leaked token / overly broad policy
    -> switches log level or triggers restart/cache flush
    -> service disruption and lost data/log control
~~~

**Cascading failure from flawed probes:**

~~~text
Shared DB fails
    -> every Pod liveness checks DB
    -> liveness fails on all Pods
    -> restart storm + cold caches + DB reconnect spike
    -> prolonged outage
~~~

### 8.2. Endpoint Presence Does Not Prove Exploitability

An exposed `/actuator/health` returning minimal status per LB requirements is not automatically a **critical vulnerability** if information level and exposure are approved. Assess risk from **actual responses, effective permissions, network paths, and authorized callers**.

## 9. Design Principle: Separate Public and Administrative Surfaces

Classify routes by privilege before writing ingress/firewall rules:

| Group | Example | Default Design |
|---|---|---|
| **Public business API** | `/v1/orders`, `/v1/products` | TLS + contract authentication/authorization |
| **Public minimal availability** | `/health/public` when truly needed | Minimal response, rate-capped, zero debug info |
| **Local orchestration probes** | `/livez`, `/readyz`, `/startupz` | Orchestrator probe paths only; not publicly routed |
| **Monitoring endpoints** | `/metrics`, `/actuator/prometheus` | Monitoring network + authenticated scraper/mTLS where possible |
| **Read-only diagnostics** | Thread states, config summaries | SRE via VPN/ZTNA + RBAC + auditing |
| **Privileged management** | Logger mutation, cache flush, shutdown | Dedicated admin roles, MFA/JIT, approvals, auditing |
| **Debug/test endpoints** | `/debug`, `/test-only` | Disabled in production or strictly isolated labs |

### 9.1. Prefer Separating Listeners/Ports When Suitable

An app can separate:
- **App listener:** serves APIs on the ingress port.
- **Probe routes on app listener:** minimal and excluded from public routes.
- **Management listener:** dedicated port inside admin networks only.
- **Metrics listener:** accepts scrapes only from the monitoring plane where supported.

Separating ports clarifies policies, **yet creates zero security by itself** if the extra port remains exposed publicly.

### 9.2. Watch Consequences of Separate Management Ports

If probes check only the management listener, an app can report `UP` while **the user-facing app listener is broken**. Pair separate management ports with lightweight probes on the **app port** or end-to-end synthetic checks.

Conversely, binding management to **`127.0.0.1`** may block kubelet or external LBs from reaching it across network namespaces. Verify topology, Pod IPs, `hostNetwork`, sidecars, container boundaries, and node access paths before binding.

## 10. Authentication and Authorization for the Management Plane

### 10.1. Three Control Layers

1. **Network:** only VPN/ZTNA, management subnets, private endpoints, firewalls/security groups, or authorized workload identities may connect.
2. **Authentication:** SSO/MFA for human operators; managed mTLS/service accounts/tokens for machines.
3. **Authorization:** separate roles for **read metrics**, **view diagnostics**, **modify config**, and **restart/shutdown**.

**IP allowlists alone are insufficient for sensitive management APIs.** NAT, proxies, compromised hosts inside permitted subnets, or compromised accounts can bypass IP checks.

### 10.2. Permission Matrix

| Role / Identity | Minimal Health | Metrics | Diagnostics | Change Log Level | Restart / Shutdown |
|---|---|---|---|---|---|
| Kubelet/probe caller | Allow per route | Deny | Deny | Deny | Deny |
| Load balancer checker | Allow designated endpoint | Deny | Deny | Deny | Deny |
| Monitoring scraper | Allow if needed | Allow read | Deny | Deny | Deny |
| SOC read-only | Allow | As needed | Restricted with approval | Deny | Deny |
| SRE operator | Allow | Allow | Allow with audit | Per policy | Not by default |
| Break-glass admin | Per policy | Per policy | Per policy | During approved incident | Emergency procedure only |
| Public anonymous client | Minimal public health only if approved | Deny | Deny | Deny | Deny |

**RBAC** can be augmented with **ABAC** checks on environment, owner, time, device posture, or change tickets. A production SRE identity should not implicitly control every tenant/region.

### 10.3. MFA, JIT, and Break-Glass

- **MFA** protects interactive admin access, especially remotely.
- **Just-in-time (JIT)** grants time-limited access instead of standing admin rights.
- **Privileged Access Management (PAM)** or bastions manage sessions and record audits.
- **Break-glass** relies on emergency workflows, protected credentials, and mandatory post-use reviews.
- **Service identities/mTLS** cover automation instead of shared human accounts.
- **Revocation/rotation** must be tested against active sessions/tokens and gateway caches.

## 11. How to Protect Probes That Cannot Perform User Login

A kubelet or LB health checker cannot complete interactive OAuth/MFA logins on every probe; forcing `/readyz` behind interactive SSO breaks probes and causes outages.

The fix is not "leave all management endpoints unauthenticated," but rather:

1. Expose a **very narrow probe endpoint** with zero configuration data or mutation behavior.
2. Route strictly along **approved health-checker channels**.
3. Omit probe routes from public API ingresses unless required.
4. Return zero sensitive data or verbose details.
5. Keep response times fast and bounded; avoid IdP dependencies for internal probes.
6. Apply network identity, mTLS, or machine-to-machine auth **where supported and appropriate**.
7. Keep all remaining endpoints behind strong AuthN/AuthZ.
8. Test that out-of-scope callers cannot reach management APIs.

**Kubelet HTTP probes** have auth constraints: they can send configured HTTP headers, yet do not natively run OAuth/MFA lifecycles. Static tokens inside Pod manifests also create secret/rotation risks and never substitute for network isolation.

### 11.1. When LBs Require Public Health Checks

Some LB architectures probe from provider-published addresses/identities that operators must allow through firewalls. Ensure:
- Identify exact provider probe sources and verification mechanisms.
- Dedicate a minimal health route with minimal responses.
- Restrict origins to LB/edge ranges and close alternate public IPs.
- Apply sensible rate limits and abuse monitoring without blocking checkers.
- Never expose metrics/config/admin simply because the checker needs `GET /health`.

## 12. Kubernetes: Configuring Liveness, Readiness, and Startup

Below is an **example Pod container YAML** inside a managed Deployment. The application itself must implement **`/livez`, `/readyz`, and `/startupz`** returning appropriate HTTP statuses; Kubernetes does not create these routes automatically.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: app
          image: registry.example/orders-api:1.0.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            failureThreshold: 24
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            failureThreshold: 3
            timeoutSeconds: 2
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 3
            successThreshold: 1
            timeoutSeconds: 2
~~~

This is an **academic template**, not optimal thresholds for every app. Kubelet HTTP probes target the Pod IP/port per platform mechanics; the app must bind the corresponding address.

### 12.1. Interpreting Timings

In the example:
- Startup probe uses **`periodSeconds: 5`**, **`failureThreshold: 24`**, giving roughly a 120-second startup budget under continuous failures—though **exact timing depends on scheduling, probe execution, and container states**.
- Repeated liveness failures trigger restarts; avoid coupling to shared databases.
- Readiness failures do not restart containers; they pull Pods from Service endpoints.
- Verify **`timeoutSeconds: 2`** against real latency and runtime pauses.

Never pick thresholds purely on paper: factor in **cold starts, GC pauses, CPU throttling, network jitter, rollouts, and node load**.

### 12.2. Distinguishing HTTP Success and Failure

Kubernetes HTTP probes inspect returned status codes, typically treating **200–399** as success. Thus, if a health endpoint returns a **`302` redirect** to login, probes can misinterpret it as healthy or emit unexpected alerts. Never guard internal probes behind SSO redirects; enforce proper routing and network policies.

Exact redirect and default-header handling depends on versions/configurations and should be tested on your actual cluster.

### 12.3. Node-Originated Traffic and NetworkPolicy

**Do not assume Kubernetes `NetworkPolicy` automatically blocks all node/kubelet traffic to Pods.** Node-originated probe traffic can receive special platform/CNI handling. Therefore:
- Never rely solely on a "deny all Pods" policy to prove a management port is unreachable from nodes.
- Verify CNI capabilities, `hostNetwork`, node traffic paths, and probe behavior.
- Protect node access and Kubernetes RBAC, auditing who can edit Pod specs, Services, and Ingresses.
- Layer service meshes, sidecars, network identities, and app-level auth where needed.

**NetworkPolicy is unenforced if the CNI lacks support for the needed semantics**; verify empirically on the live cluster.

## 13. Spring Boot Actuator: Which Endpoints Should Be Exposed?

**Spring Boot Actuator** exposes operational endpoints commonly named **`health`, `info`, `metrics`, `prometheus`, `env`, `configprops`, `beans`, `mappings`, `loggers`, `threaddump`, `heapdump`**, and others depending on dependencies/versions. **Not all are enabled or web-exposed by default.** Exposure and security depend on versions, Spring Security, and app configs.

### 13.1. Example Config Exposing Only Health Over HTTP

~~~yaml
# Illustrative application.yml for compatible Spring Boot versions
management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      show-details: never
      probes:
        enabled: true
        add-additional-paths: true
~~~

Intent:
- Expose only **`health`** over Actuator web endpoints.
- Hide dependency details from ordinary callers.
- Enable probe health groups where supported.
- When **`add-additional-paths`** is supported and enabled, **`/livez` and `/readyz`** may be exposed on the app port; verify exact runtime behavior.

**Exact paths, automatic probe activation, and supported properties depend on Spring Boot version.** Some versions auto-detect Kubernetes and activate probe groups; always verify against your version.

### 13.2. Separate Management Port

Separating the operational surface:

~~~yaml
server:
  port: 8080

management:
  server:
    port: 9091
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      show-details: never
      probes:
        enabled: true
~~~

Port 9091 **is not automatically private**. Secure **Pod/host/network listeners, Services, Ingresses, security groups, and firewalls**. If probes must hit **port 8080**, use supported additional paths or a tiny dedicated handler.

If binding **`management.server.address: 127.0.0.1`** on a separate port, only processes sharing that network namespace can reach it; **kubelet HTTP probes from the node generally cannot hit localhost inside the Pod**. Verify real probe paths before deploying.

### 13.3. Never Expose Everything for Debugging Convenience

Settings like **`exposure.include: "*"`** widen exposure dramatically if corresponding actuator dependencies exist, especially lacking network/AuthN/AuthZ isolation. Even **read-only** views like `env`, `configprops`, `heapdump`, or `mappings` leak sensitive internals.

Enable only required endpoints, authorize per operation, and test **HTTP methods**: some management actions accept `POST` or other methods. Seeing `404` on one URL does not prove the rest of the surface is locked down.

### 13.4. `SecurityFilterChain` and Policy Ordering

In Spring Security, define a **dedicated filter chain for Actuator** separate from business APIs. Verify:
- Exact matchers covering Actuator endpoints.
- Filter chain ordering (prevent permissive catch-all chains from matching first).
- Permitting **minimal health** scoped by network if needed.
- Requiring explicit roles/scopes for metrics/diagnostics/mutations.
- Token/mTLS authentication and authorization models.
- CSRF/session policies if cookies guard management UIs.
- Auditing and admin separation of duties.

A **pseudopolicy** framework (not compilable Spring Security Java code):

~~~yaml
# Logical policy for review, NOT Spring Security configuration
route_policies:
  - path: /livez
    methods: [GET]
    caller: kubelet-orchestrator-network
    auth: narrow-probe-policy
    response: minimal
  - path: /readyz
    methods: [GET]
    caller: kubelet-orchestrator-network
    auth: narrow-probe-policy
    response: minimal
  - path: /actuator/prometheus
    methods: [GET]
    caller: authenticated-metrics-scraper
    required_role: metrics.read
  - path: /actuator/loggers/**
    caller: privileged-operators-only
    required_role: diagnostics.manage
    audit: mandatory
  - path: /actuator/**
    default: deny
~~~

**Never rely solely on client-supplied `X-User-Role`/`X-Internal` headers** to identify callers here. Identity must come from verified TLS peers, properly scoped/audience-checked tokens, or controlled network paths verified by the app.

## 14. Prometheus and Metrics Endpoints

Metrics endpoints reveal CPU, memory, HTTP latencies, errors, GC stats, connections, and business counters. Exposed publicly, they leak:
- Service names, instances, namespaces, or availability zones.
- API routes and dependency labels.
- Traffic load, deployment timings, and patterns.
- Tenant/user/account IDs if custom labels lack hygiene.
- Hostnames, IPs, queue names, or sensitive values in custom metrics.
- High-cardinality labels capable of exhausting monitoring memory.

### 14.1. Trusted Scrape Channels

Good architecture ensures:
- Scrapers authenticate/authorize as **service principals**.
- **`metrics`** endpoints route only over monitoring networks or authenticated S2S identities.
- TLS/mTLS matches data sensitivity and trust boundaries.
- Kubernetes/service-discovery RBAC restricts who can read Pod/Service metadata.
- Metrics ports never expose via unintended NodePorts/Ingresses.
- Scrape response sizes, timeouts, and series counts are bounded.

**Scrapers permitted to read metrics must never hold rights to edit log levels or shut down services.**

### 14.2. Separating Scrape Paths from API Access Paths

A Prometheus Pod may scrape `/metrics` via ClusterIP or Pod IP while public Ingress routes only `/v1/`. That isolation holds only if ingress/network policy/Service configs close all alternate paths; an old NodePort or public LB breaks it.

### 14.3. Never Put Secrets in Metric Labels

Never put tokens, emails, full URLs with secret queries, user identifiers, or request bodies into metric labels. Beyond leaks, high-cardinality labels can **overwhelm metrics storage and CPU**.

Prefer **route templates** over raw paths with object IDs, alongside controlled service/operation/response-class labels.

## 15. Protecting Debug, Heap Dumps, and Runtime Diagnostics

Incident triage may require heap dumps, thread dumps, debug logging, or trace sampling. These are **sensitive diagnostic operations**, even when invoked via HTTP `GET`.

### 15.1. Why Are Heap Dumps Dangerous?

Heaps can hold:
- Live access tokens, session objects, and API keys in memory.
- Request/response structures, PII, or payment data.
- Internal URLs, DB client configs, and runtime properties.
- User data or secrets not yet zeroed out.

Protections include **restricted access, encryption at rest/in transit, short retention, download auditing**, controlled storage locations, and policy-driven deletion post-triage.

### 15.2. Changing Log Levels Also Carries Risk

Turning on `DEBUG`/`TRACE` can:
- Log `Authorization` headers or credentials if logging libraries lack redaction.
- Spike I/O, memory, and log ingestion costs.
- Persist sensitive logs longer in SIEM/observability stores.
- Overload systems under high traffic.

Therefore, log-level changes require **separate roles, automatic reversion timers (if supported), approval, auditing**, and rollback plans.

### 15.3. Omit Dangerous Management APIs When Unneeded

Exposing shutdown or runtime config mutations over HTTP expands attack surface needlessly. When orchestrators already manage restarts and rollouts, consider **disabling equivalent in-app endpoints**.

## 16. Preventing DoS Against Health Checks and the Management Plane

Even simple probes can become amplification or overload vectors.

### 16.1. Health Endpoints Must Avoid Heavy Work

Avoid:
- Heavy DB queries on every `GET /health`.
- Synchronous calls to dozens of downstream APIs every few seconds.
- Full-table scans or report calculations just to return `READY`.
- Reloading configs, rebuilding large caches, or creating temp files.
- Unbounded timeouts on external calls.
- Triggering data writes or migrations during probes.

Instead:
- Use **local state** or constant-time/lightweight checks when appropriate.
- Bound necessary dependency checks with strict timeouts and isolation budgets.
- Cache dependency health statuses briefly where appropriate, noting staleness trade-offs.
- Use readiness to reflect true serving capability rather than abusing liveness.
- Track CPU/latency of probes themselves to catch regressions.

### 16.2. Load Estimation Example

Suppose 100 Pods are probed by 2 systems every **5 seconds**:

\[
R \approx \frac{100 \times 2}{5} = 40 \text{ requests/second}
\]

If every health request opens a DB connection or calls an external API, real work multiplies rapidly—especially during deploy/restart storms. This illustration excludes retries, timing jitter, multiple probes, or multi-region LB checks.

### 16.3. Rate Limiting Probes Without Breaking Checkers

Rate-limit probes carefully:
- Identify legitimate checkers and expected probe intervals.
- Never share anonymous public API quotas with kubelet/LB probes if doing so causes 429s.
- Scope limits by network/behavior without queuing probes.
- Exempt machine health endpoints from WAF/CAPTCHA/browser challenges.
- Keep responses tiny and cap concurrent heavy checks.
- Alert on **429/403/5xx returned to probes** to spot misconfigurations immediately.

**Never place CAPTCHAs, SSO redirects, or tight public API quotas on `/readyz`**: that causes self-inflicted outages.

## 17. Dependency Checks: Choosing What Goes into Liveness vs. Readiness

An Orders API service may depend on:
- Local HTTP handler and runtime.
- Orders database.
- Token validation/JWKS cache/IdP.
- Redis cache.
- Message broker for events.
- External payment API.
- Internal DNS.
- Cloud secret/config stores.

### 17.1. Dependencies Vary in Criticality

| Dependency | Liveness | Readiness | Synthetic / Business Check |
|---|---|---|---|
| Local process/event loop | May be appropriate | May be appropriate | Indirect |
| App initialization finished | Usually not in liveness post-startup | Yes | Yes |
| Critical Orders DB | Usually no | Possibly, if impossible to serve without DB | Yes, safe transaction check |
| Redis cache with fallback | Usually no | Usually no | Per SLO goals |
| Async email/notifications | No | Usually no if non-blocking | Measured in separate workflow |
| External payment gateway | No | Careful; usually no if failing pulls all Pods | Yes, non-destructive synthetic |
| IdP briefly down with valid cached keys | No | Depends on auth logic and policy | Real token validation checks |
| DNS resolver/network | Not directly | Only when directly breaking serving | End-to-end along required paths |

### 17.2. Avoiding Fleet-Wide Readiness Cascades

If a shared DB drops, all 50 Pods fail readiness and the Service has zero ready endpoints. That **may accurately reflect inability to serve**, yet understand the impact on caches, recovery, and clients. Never let an optional external API pull the entire fleet offline when controlled fallbacks/error handling are possible.

Good design is a **business and availability decision**, not a blanket "put every dependency in readiness" rule.

### 17.3. Keep Synthetic Checks Low-Impact

Synthetic transactions test DNS, TLS, proxies, auth, and apps end-to-end, but require:
- **Dedicated test accounts/tenants** with explicit scope and quotas.
- Avoiding real orders/charges or non-idempotent side effects.
- Never putting passwords/tokens in logs or URLs.
- Cleanup/rollback for synthetic test records if created in labs.
- Bounded frequency and timeouts.
- Monitoring from relevant locations/zones.

## 18. Origin Bypass, HTTP Headers, and Probe Identity

A classic mistake: operators block **`/actuator/`** on the public gateway, yet origin Pods/VMs/LBs still carry public IPs exposing the management port directly.

### 18.1. End-to-End Controls

1. **Inventory** all listeners, ports, Services, Ingresses, NodePorts, LoadBalancers, security groups, and VPN routes.
2. Separate management ports from public listeners where suitable.
3. Permit only **trusted management/monitoring/orchestrator paths** to corresponding ports.
4. Enforce **application-level auth** on sensitive endpoints—not firewalls alone.
5. Verify both **IPv4 and IPv6**, including secondary public addresses.
6. Eliminate unmanaged alternate hostnames or legacy routes.
7. Alert on config drift across Helm charts, IaC, CNIs, LBs, and cloud policies.
8. Test from **unauthorized** callers in approved test environments.

### 18.2. Never Trust Self-Asserted Internal Headers

Headers such as:
- `X-Forwarded-For`
- `X-Real-IP`
- `X-Internal`
- `X-Management-Request`
- `X-User-Role`

prove zero identity on their own. Any HTTP client can send them. Maintain a **trusted proxy chain**, strip/rebuild identity headers at the boundary, and authenticate proxy-to-backend channels.

### 18.3. IP Allowlists Are Helpful Yet Insufficient

IP allowlists help constrain LB/monitoring source ranges, yet:
- Cloud provider CIDRs shift.
- VPN/NAT causes multiple clients to share one IP.
- Compromised hosts inside allowed subnets bypass IP filters.
- Multi-proxy hops obscure original source IPs.
- Cloud security group rules can attach to wrong NICs/ports.

Add mTLS/service identities or scoped tokens for management endpoints handling sensitive data or actions.

## 19. Kubernetes Services, Ingress, and NetworkPolicy

### 19.1. Name Ports Explicitly

A Pod can declare:
- **`http`:** application port.
- **`metrics`:** monitoring export port.
- **`management`:** separate admin API port.

Port names alone create zero security. **Service types, Ingress/Gateway routes, LB listeners, and NetworkPolicies** govern actual reachability.

### 19.2. Recommended Network Topology

~~~mermaid
flowchart LR
    USER[Public Client] --> ING[Public Ingress]
    ING -->|App port only| APP[API Pod]
    SCRAPE[Prometheus / Monitoring] -->|Authorized metrics port| APP
    OPS[VPN/ZTNA SRE] -->|Management port + auth| APP
    K[Node kubelet] -->|Configured HTTP probe| APP
    NET[Cloud SG / CNI / NetworkPolicy] -.Restricts paths.-> APP
    ING -.Does not route management.-> APP
~~~

Kubernetes `NetworkPolicy` enforcement depends on CNI capabilities and traffic direction. **It does not replace app authentication**, does not automatically block all node/host-network traffic, and cannot stop external cloud configs from exposing Services.

### 19.3. Minimal Logical Policy

~~~yaml
# Pseudopolicy for review, not a complete Kubernetes NetworkPolicy schema
workload: orders-api
allowed_ingress:
  - caller: public-api-gateway
    ports: [8080]
    routes: [/v1/*]
  - caller: monitoring-scraper
    ports: [9090]
    auth: service-identity
  - caller: approved-sre
    ports: [9091]
    auth: mTLS-plus-role
  - caller: kubelet-probe
    ports: [8080]
    routes: [/livez, /readyz]
default:
  unknown-port: deny
  unauthorized-route: deny
audit:
  management-writes: required
~~~

Standard `NetworkPolicy` selects primarily on **Pod/namespace selectors, IP blocks, ports, and protocols**; it **does not natively filter HTTP paths or OAuth roles**. Routes and roles above must be enforced by gateways, service meshes, or applications. This YAML therefore states **policy requirements**, not a runnable cluster manifest.

### 19.4. Cloud Managed Load Balancers

When using cloud LBs or managed container/serverless platforms:
- Verify **health check port/path/protocol** explicitly.
- Identify provider probe origins and supported authentication.
- Expose only intended routes; avoid public management listeners.
- Track **cross-zone/region** health and routing.
- Enforce upstream TLS rather than disabling certificate verification just to keep health green.
- Apply resource policies/private endpoints/IAM per service capabilities.
- Verify failovers do not expose admin paths in standby regions.

## 20. Does the Monitoring Plane Need TLS/mTLS?

Some platforms scrape metrics over HTTP inside tightly controlled subnets/clusters; others mandate TLS/mTLS on every link. Choice depends on **trust boundaries and data sensitivity**, though "internal plaintext is always safe" is never a sound assumption.

### 20.1. Protection Goals

- **Confidentiality:** metrics can reveal sensitive topology/labels.
- **Integrity:** spoofed metrics distort alerts and scaling decisions.
- **Peer authentication:** scraper holds valid identity; endpoint matches target workload.
- **Authorization:** scrape permitted endpoints only, with zero mutation rights.
- **Availability:** mTLS/cert glitches must never silently blind monitoring.

### 20.2. Certificate Glitches Can Blind an Entire Fleet

If a monitoring scraper's cert expires or service trust bundles shift, targets fail TLS handshakes. Never conclude every app is down just because metrics vanish: rely on independent signals like app SLIs or synthetic checks.

Conversely, alert on **missing telemetry** so a "blank dashboard" is never mistaken for a healthy fleet.

## 21. Observability and Logs Without Leaking Secrets

### 21.1. What to Log

| Field | Value |
|---|---|
| Event time (UTC) and source/ingest time | Timeline reconstruction, detecting log lag |
| Workload/service ID, environment, region | Scope failures |
| Endpoint class (`health`/`metrics`/`management`) | Risk classification |
| Normalized route + method | Avoid raw paths containing secrets |
| Caller identity, role, or verified source | Evidence-based attribution |
| Allow/deny decision and policy version | Know which rule executed |
| HTTP status and latency | Probe timing/errors |
| Probe type and failure category | Separate liveness vs. readiness |
| Container restart counts/readiness flips | Spot restart loops |
| AuthN/AuthZ outcome | Spot unauthorized admin attempts |
| Change ID, actor, before/after state | Audit mutations |
| Request/correlation ID | Link gateway/app/monitoring |
| Rate-limit/timeout metrics | Spot abuse and misconfigured policies |

### 21.2. What Not to Log

- Bearer tokens, API keys, session cookies, private keys.
- Raw environment variables containing secrets.
- Unredacted heap dumps or thread dumps.
- Passwords, MFA seeds, or DB URLs carrying credentials.
- PII/customer data inside health responses, queries, or metric labels.
- Full `Authorization`/`X-API-Key` headers.
- Raw stack traces returned outside boundaries.

**Moving secrets from responses into logs is not a fix**; secrets can still leak via monitoring tools, tickets, or overly broad log viewers.

### 21.3. `401`, `403`, and `404`

- **`401 Unauthorized`:** missing or unaccepted authentication per HTTP contract.
- **`403 Forbidden`:** caller has identity yet lacks permission under policy, or resource is blocked.
- **`404 Not Found`:** route absent; sometimes used to limit endpoint discovery, though never a replacement for authorization.
- **`503 Service Unavailable`:** can signal readiness `DOWN` or unavailable service; requires route context.

**Hiding a management endpoint with 404 provides no protection if the same feature remains open on another route or port.** Always inspect actual listeners and paths.

## 22. Dedicated Metrics and Alerts for Health/Management

Monitor both **application health** and **probe health**.

### 22.1. Health/Probe Metrics

- Liveness/readiness/startup probe success rates and latencies.
- Restart counts per window.
- Time from deploy to `Ready`.
- Ready/Desired Pod counts by deployment/zone.
- `Ready↔NotReady` transition counts.
- LB Healthy/Unhealthy target counts and drop durations.
- Synthetic transaction success/error rates per region/network path.
- HTTP 401/403/429/5xx on probe routes (usually config errors).
- Probe timeouts and associated CPU/throttling.

### 22.2. Management Security Metrics

- Denied requests to `/actuator`, `/metrics`, `/admin`, or management ports from out-of-policy zones.
- Failed admin auth, invalid certs, and role violations.
- Management policy edits and log-level change events.
- Unusual dump/config accesses or large data downloads.
- Certificate expirations and mTLS handshake failures on monitoring/management planes.
- Port/Ingress/SG policy drift and unowned new routes.
- Telemetry loss or scraping errors.
- Unauthorized privilege escalation attempts in authorized logs.

### 22.3. Calculating Success Rates

Illustrative example: 5,000 readiness probes in a window, 4,975 succeeded.

\[
\text{Probe success rate} = \frac{4975}{5000}\times 100\% = 99.5\%.
\]

A high rate **does not prove the whole app is healthy**. Shallow probes can return 200 on `/readyz` while every order-creation call fails. Pair with **synthetic business transactions and user-facing SLIs**.

### 22.4. Never Use CPU Alone to Decide `READY`

High CPU does not always prevent serving, and low CPU does not prove DB paths work. Readiness must reflect capability to **handle new requests within your architecture**, not a single resource threshold.

## 23. Safe Deployment Process

### Phase 1 — Inventory and Classify

1. List app listeners, health/metrics/debug/admin endpoints.
2. Identify **legitimate callers**, network paths, authentication, response types, and route owners.
3. Categorize endpoints: minimal health, monitoring, diagnostics, privileged mutations.
4. Reconcile API gateways, Ingresses, Services, NodePorts, cloud SGs/LBs, and Pod networks.
5. Check code/framework exposure for your exact version.
6. Map **public paths vs. private management paths**.

### Phase 2 — Policy Design

1. Public API routes never reach admin/dumps.
2. Probes use lightweight endpoints with minimal output.
3. Metrics scraped strictly by authorized monitoring identities.
4. Diagnostics require AuthN/AuthZ and auditing.
5. Mutations require elevated roles, MFA/JIT/approval.
6. Protect IPv4/IPv6, node, and alternate cloud paths.
7. Define latency/timeout/failure thresholds.
8. Monitor policy drift, false positives, and telemetry loss.

### Phase 3 — Pilot and Negative Testing

1. Deploy to staging; verify liveness/readiness/startup lifecycles.
2. Test slow/down DB, cache, and IdP without triggering restart cascades.
3. Test that public callers to admin routes get blocked.
4. Test valid vs. invalid metrics scrapers.
5. Test routes/tokens/mTLS/roles and audits for management operations.
6. Measure impact of rate limits/SSO redirects on probes.
7. Test rollouts, termination/draining, and failback.
8. Roll out to production only with owners and rollbacks ready.

### Phase 4 — Continuous Operations

1. Watch probe results, restart storms, readiness flips, and synthetic business success.
2. Watch auth failures, management edits, cert expirations, and drift.
3. Audit unused routes, debug flags, and privileges.
4. Retest after upgrading libraries, Actuator, Kubernetes, CNIs, or cloud LBs.
5. Protect retention and access on logs, metrics, and dumps.
6. Drill dependency outages, node outages, gateway failovers, and telemetry outages.
7. Verify security parity in standby regions/clusters.

## 24. Test Matrix for Health Check and Management Endpoints

| Test | Condition | Expected | Evidence |
|---|---|---|---|
| H01 | Normal Pod startup | Startup passes; readiness passes once ready | Kubelet events + app logs |
| H02 | App started, not yet taking traffic | Readiness fails; liveness stays healthy if process healthy | Probe metrics + EndpointSlice |
| H03 | Local process actually hung in lab | Liveness detects and restarts per threshold | Restart count, event timeline |
| H04 | Shared DB briefly down | No liveness restart storm | Probe + DB metrics |
| H05 | Optional dependency fails | Readiness follows policy without pulling healthy fallbacks | Business SLIs + readiness |
| H06 | Public client GETs minimal approved health route | Minimal status only, zero topology leaked | HTTP response |
| H07 | Internet caller hits metrics/debug | Blocked unless explicitly approved | Gateway/firewall logs |
| H08 | Metrics scraper with valid identity | Scrapes permitted metrics | Scrape/auth logs |
| H09 | Scraper lacking valid cert/token | Rejected | mTLS/auth logs |
| H10 | Read-only SRE calls mutating endpoint | Denied and audited | 403 + audit event |
| H11 | Authorized admin changes config in lab | Permitted only with change approval and before/after audit | IAM + management logs |
| H12 | Caller spoofs `X-Forwarded-For` internal IP | Cannot bypass source-based policy | Edge peer identity |
| H13 | Direct call to origin/management port outside network scope | Unreachable or auth-denied | SG/flow + app logs |
| H14 | Legacy NodePorts/LoadBalancers | Zero unintended public management exposure | Resource inventory |
| H15 | IPv6 call to management endpoint | Same blocking policy as IPv4 | IPv6 flow/firewall |
| H16 | Health returns 302 to SSO | Never misread as Healthy; fix routing per design | Probe outcome/redirect logs |
| H17 | Monitoring/cert trust fails | Alerts on missing telemetry; app not misread as down | Scraper/IdP/cert logs |
| H18 | High request rate to health endpoint within lab budget | Resource-bounded; zero worker leaks/exhaustion | Latency/CPU/errors |
| H19 | Read-only heap dump/config endpoint | Restricted to authorized admins; output protected | RBAC/audit |
| H20 | Unused endpoints disabled | Return deny/404 across all ports/paths | App mapping + negative probes |
| H21 | Rolling deploy/draining | Pod leaves new traffic cleanly before shutdown | Readiness flips + inflight |
| H22 | Region B failover | Health, auth, monitoring, management network parity | Config diff + transactions |
| H23 | Wrong cert on management TLS | Machine client rejects per policy | TLS verification logs |
| H24 | Liveness/readiness on main vs. management port | Catches broken app port even if management stays up | App port/synthetic checks |
| H25 | Unauthorized management action over VPN | Denied despite network path | AuthZ + firewall/route logs |
| H26 | Lab debug log containing synthetic token | Redaction catches and omits secret | Logging tests |
| H27 | New endpoint introduced by dependency upgrade | Does not auto-expose; caught by config regression tests | Route inventory + CI |
| H28 | Slow startup within approved budget | Startup probe avoids premature restarts | Startup timestamps + events |
| H29 | Stale probe response/cache | Checkers evaluate real target state without stale caching | Headers/probe events |
| H30 | Incident delays SIEM ingestion | Distinguishes event time vs. ingest time and alerts log loss | SIEM pipeline health |

**Never mark PASSED merely because YAML or a probe route exists.** Record environment, owner, test timestamp, policy version, observed vs. expected behavior, and evidence. Run disruptive cases only in labs or approved change windows.

## 25. Safe Practice: Testing Endpoints Strictly in Labs

You never need to scan or exploit someone else's system to learn this topic. Start by **reading configs and sending a few small requests** to assets you administer.

### 25.1. Inspecting Health HTTP Status and Headers

~~~bash
# One small request to a lab endpoint you administer
curl --silent --show-error --max-time 5 \
  -i https://api.lab.example/health
~~~

Inspect HTTP status, `Content-Type`, `Cache-Control`, body, and any leaked details. Never assume `/health` exists on every API; substitute your lab's real route.

### 25.2. Inspecting Probe States in Authorized Kubernetes Clusters

~~~bash
# Read-only config and status checks; requires Kubernetes RBAC
kubectl get pods -n lab -o wide

kubectl describe pod orders-api-0 -n lab

kubectl get endpointslices -n lab

kubectl get events -n lab --sort-by=.lastTimestamp
~~~

**`orders-api-0`** is illustrative; Deployments generate their own Pod names. `describe` output can contain sensitive environments or metadata—never post it in public channels.

### 25.3. Checking Ingress Routes and Services for Exposure

~~~bash
# Inspect network objects in an authorized namespace
kubectl get ingress,services -n lab -o wide

# If cluster supports Gateway API and RBAC allows
kubectl get gateways,httproutes -n lab

# Inspect declared policies
kubectl get networkpolicies -n lab
~~~

Seeing output from **`get networkpolicies`** does not prove the CNI enforces them fully; verify CNI capabilities and run scoped negative connectivity tests. Read-only outputs can also expose private hostnames/IPs, so restrict sharing.

### 25.4. Spring Boot: Checking Minimal Health When Permitted

~~~bash
# Illustrative path; call once with no credentials in URL
curl --silent --show-error --max-time 5 \
  -i https://api.lab.example/actuator/health
~~~

A minimal health response is intentional when permitted by policy. **Never brute-force actuator paths to guess sensitive info** on unauthorized systems; instead inspect exposure configs and route mappings directly from authorized admin views.

### 25.5. Interpreting Results Accurately

If the response is:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"status":"UP"}
~~~

You can conclude **one request to this route succeeded at that instant**. You cannot yet conclude:
- All Pods are Ready.
- The database can process order transactions.
- Other app listeners or regions are healthy.
- Management endpoints are blocked.
- No sensitive data leaks in metrics/logs.
- Unauthorized callers are denied.

Combine probe telemetry, synthetic API transactions, network policies, and negative tests.

## 26. Diagnosing Common Failures

### 26.1. API Still Works Yet Kubernetes Restarts Repeatedly

**Symptoms:** Pods rack up restarts; liveness fails repeatedly; users see interruptions.

**Analysis:** liveness likely depends on a DB, timeout is too tight, JVM GC/CPU throttling hits, auth redirects, or port/path is wrong. Check probe events, latencies, deploy history, and resource metrics. **Never raise `failureThreshold` endlessly** to hide a real fault; fix the root cause and calibrate to workload.

### 26.2. Readiness Fails Continuously After Enabling Spring Security

**Symptoms:** app listener returns 302 to login or 401 on `/readyz`; zero Pods stay Ready.

**Analysis:** probe route fell under interactive auth, Spring Security matchers misordered, proxy pointed to wrong port, or Spring Boot probe paths weren't enabled. Isolate minimal probe paths and network scope; **never disable security across all of `/actuator/`**.

### 26.3. Health Returns `UP` Yet Business APIs Error

**Symptoms:** `/health` returns 200 while `/v1/orders` returns 500.

**Analysis:** health may check only process liveness rather than DBs, routes, auth, or user transactions. Add critical-dependency readiness checks and **synthetic business checks**—without stuffing external systems into liveness.

### 26.4. Prometheus Loses Data After Enabling mTLS

**Symptoms:** scrapes fail while user app traffic stays normal.

**Analysis:** expired certs, wrong trust bundles, mismatched mTLS identities, or broken NetworkPolicy/Service routing. Check scraper and endpoint simultaneously, protect certs/keys, and never conclude the app is down solely from missing metrics.

### 26.5. Legacy NodePort Exposes Management Port

**Symptoms:** public Ingress blocks `/actuator`, yet an external port from another Service stays reachable.

**Analysis:** origin bypass. Inventory all Services, NodePorts, LBs, SGs, host networking, and IPv6; close unapproved paths, enforce app auth on management, and test from out-of-scope callers.

### 26.6. WAF Blocks Health Checkers

**Symptoms:** health receives 403/429/challenges; LB pulls every backend out of rotation.

**Analysis:** public API policies accidentally applied to machine probes after new rules or LB source shifts. Scope rules/routes by health-checker identity and minimal responses; never disable the whole WAF to fix probes.

### 26.7. Heap Dump Attached to Public Ticket

**Symptoms:** operator attaches a dump for debugging without realizing it holds live tokens.

**Analysis:** sensitive data incident; restrict access, follow incident runbooks, assess exposed secrets, and rotate/revoke as needed. Fix capture/storage/sharing workflows rather than merely deleting the file while ignoring copies and storage.

### 26.8. Regional Failover Succeeds Yet Debug Remains Open on Standby

**Symptoms:** Region B returns 200 for APIs while management listeners run old configs.

**Analysis:** **security parity failure**. Use config/policy-as-code, drift audits, canaries, and denied-flow tests across primary and backup. Availability must never bypass management AuthN/AuthZ.

## 27. Runbook for Suspected Management Endpoint Exposure

### Phase A — Verify Scope and Evidence

1. Identify hostname, route/port, cloud account, region, cluster, owner, and version.
2. Check **actual access paths**: Ingress/LB, origin, IPv4/IPv6, private/VPN routes.
3. Determine whether the endpoint is active, whether AuthN/AuthZ applies, and what data it returns.
4. Correlate access logs, WAF, firewall/flow logs, app audits, and management events.
5. Assess whether **secrets/dumps/privileged actions** were accessed or only minimal probes.
6. Store evidence under strict permissions; keep tokens, raw dumps, and PII out of open reports.

### Phase B — Mitigate Impact

- If management route is unneeded: close exposure at edge/Ingress/Service and verify alternate paths.
- If needed for probes: keep **minimal probe** strictly for valid callers without opening other actuator routes.
- If sensitive data was read: engage incident response, inspect retention/logs, rotate/revoke secrets per assessment.
- If admin rights were abused: revoke sessions/roles, inspect runtime changes, verify integrity.
- If DoS is occurring: rate-limit unauthorized traffic while keeping permitted kubelet/LB probes flowing; monitor SLOs.
- If a rollout broke health: roll back to an **approved secure config** instead of opening management publicly to patch quickly.

### Phase C — Recovery and Verification

1. Confirm public business APIs serve properly.
2. Kubelet/LB health checks stabilize with zero restart storms.
3. Metrics/diagnostics accessible only to authorized callers.
4. Test management read vs. mutate roles and verify auditing.
5. Test from Internet, non-admin VPNs, other namespaces, and standby cloud regions within scope.
6. Confirm logs omit secrets and endpoint-change alerts work.
7. Close the incident only when **both availability and security** are evidenced.

### Phase D — Prevent Recurrence

- Require endpoint-exposure reviews on pull requests and deployments.
- Add negative tests for management endpoints in pipelines.
- Enforce owners and expirations on temporary debug exceptions.
- Alert on new Services/Ingresses/SGs or policy drift.
- Document version-specific behaviors of Actuator/Kubernetes/CNIs.
- Drill cert expirations, dependency outages, and log loss.

## 28. Practice Scenarios and Suggested Solutions

### Scenario A — Liveness Depends on Database

An API runs 20 replicas. The DB drops for 30 seconds; all Pods fail liveness and restart simultaneously.

**Hint:** anti-pattern. Liveness must not depend on shared DBs if restarting cannot fix DB outages. Move appropriate checks to readiness or synthetic monitoring, test recovery, and avoid synchronized restarts.

### Scenario B — `/health` Returns Full DB Hostnames

A public `/health` returns individual DB node states, framework versions, and private hostnames.

**Hint:** health response leaks topology. Return minimal status to public checkers; move diagnostic details to protected routes/monitoring with strict permissions.

### Scenario C — Spring Security Blocks Readiness

After deployment, `/readyz` redirects to login. Kubernetes marks Pods unready.

**Hint:** the route entered interactive auth; fix security matchers, paths/ports, and probe settings. Allow only minimal machine probes within network scope—never open all of Actuator.

### Scenario D — Private Metrics Port Read Without Authorization

A compromised Pod in the same namespace reads `/metrics` over ClusterIP.

**Hint:** private IPs do not guarantee trusted callers. Add identity/auth/mTLS as suitable, network segmentation, tenant isolation, label hygiene, and read permissions.

### Scenario E — Log-Level Changes Require No Authentication

The Actuator `loggers` endpoint allows writes simply because the server sits behind a VPN.

**Hint:** VPN is a network layer, not admin AuthZ. Require dedicated roles, audits, approvals/JIT, and narrow endpoint exposure—never enable write ops for every VPN user.

### Scenario F — Gateway Blocks `/actuator`, Yet VM Exposes Port 9091

Public LB routes only `/v1/**`, yet the VM security group opens port 9091 to `0.0.0.0/0`.

**Hint:** origin/port bypass. Fix SGs/routing, bind listeners properly, add AuthN/AuthZ, and test direct paths. A separate port name is not private by itself.

### Scenario G — Readiness Probe Calls External Payment API

The payment provider errors for 2 minutes; Orders API can still show products and order statuses, yet all replicas drop out of the Service.

**Hint:** separate mandatory dependencies from degradable/fallback features. Never let an optional external service take down the entire API; use synthetic transactions/circuit breakers and business-aligned readiness policies.

### Scenario H — LB Health Passes 200 While Users Hit 502

Health checks hit the app management port directly; the gateway's public API port has a route/TLS error.

**Hint:** health check probes the wrong hop. Add probes or synthetic checks traversing the public path and app listener; never infer user transaction success from management 200s.

### Scenario I — Synthetic Check Creates Real Orders

Monitoring `POST`s a test order every 10 seconds in production, bloating data and sending emails.

**Hint:** synthetic checks need dedicated test tenants/identities and safe, idempotent, or cleaned-up actions; cap frequency and avoid touching real money or user data.

### Scenario J — `/metrics` Scrapes Break After Certificate Rotation

Prometheus loses metrics because client certs weren't rolled out, while API liveness/readiness stay fine.

**Hint:** monitor TLS/mTLS certificates separately; alert on scrape errors, rollovers, and canaries. Never rush to raise liveness failure thresholds or restart the app.

### Scenario K — Readiness Flaps Continuously

A Pod flips `Ready↔NotReady` as dependency checks time out under peak load.

**Hint:** inspect budgets, CPU throttling, caching, circuit breakers, period/timeout/thresholds, and real SLOs. Avoid raising thresholds blindly or deleting checks; fix the instability root cause.

### Scenario L — Public Health Cached at CDN

The CDN serves a cached 200 for `/health` even though newly deployed backends are failing.

**Hint:** health must reflect real targets in real time without unintended caching; separate edge health from backend readiness, and verify LB target checks and synthetic transactions.

### Scenario M — Management UI Enforces MFA, Yet API Token Is Over-Scoped

SREs log in with MFA, yet a service token meant for reading metrics can also hit config-mutation endpoints.

**Hint:** human MFA cannot fix an over-privileged machine token. Split scopes/roles between `metrics.read` and `config.write`; rotate/revoke tokens, audit, and apply least privilege.

### Scenario N — Kubelet Node Probes Traverse NetworkPolicy

The security team assumes an ingress-deny `NetworkPolicy` blocks all node traffic to the Pod management port.

**Hint:** node-originated traffic carries platform-specific datapath semantics. Inspect CNI behavior, `hostNetwork`, kubelet paths, and node hardening, and enforce app-level auth on sensitive endpoints—never equate Pod-to-Pod deny with node-to-Pod deny.

### Scenario O — Dependency Upgrade Exposes New Endpoint

After upgrading a framework, a new management capability turns on or mappings change, while pipelines test only business APIs.

**Hint:** add inventory/version-specific tests for management exposure, review defaults, and enforce deny rules. Verify live routes/methods/callers instead of assuming old-version configs still behave identically.

### Scenario P — Backup Region Serves APIs With Insecure Admin Rules

Failover hits Region B; APIs return 200, yet Region B's management security group is wider and lacks audit logs.

**Hint:** failover failed **security parity** despite achieving availability. Sync IaC/policies, run negative tests on management access, track drift, and verify audit retention.

## 29. Common Mistakes

1. **Treating `/health` as harmless by name.** Bodies can leak dependencies or credentials.
2. **Applying one policy to health and management.** Minimal probes and admin mutations have different trust boundaries.
3. **Putting DB checks in liveness by default.** Causes restart storms when shared dependencies fail.
4. **Using readiness instead of synthetic transactions.** Can miss end-to-end failures.
5. **Assuming readiness failures restart containers.** Kubernetes normally just pulls Pods from new-traffic endpoints.
6. **Omitting startup probes on slow-starting apps.** Liveness kills Pods prematurely.
7. **Probing only management listeners and forgetting app listeners.** Reports false `UP` when serving ports fail.
8. **Splitting management ports while leaving firewalls public.** Dedicated ports do not mean private.
9. **Blocking `/actuator` only on public ingresses.** Origins, NodePorts, or alternate paths may stay open.
10. **Exposing all of Actuator for debugging convenience.** Opens configs, dumps, and privileged controls.
11. **Assuming read-only means non-sensitive.** Heap dumps/configs often contain secrets.
12. **Putting tokens/PII in metric labels.** Leaks data and explodes cardinality.
13. **Opening `/metrics` to all Pods as "internal."** Compromised workloads can read it.
14. **Using IP allowlists alone for admins.** Fails to authenticate real users/roles.
15. **Trusting client-sent `X-Forwarded-For`.** Lets callers spoof source IPs under weak policies.
16. **Enabling SSO redirects on kubelet probes.** Breaks readiness/liveness.
17. **Putting static tokens in probe manifests without lifecycle management.** Creates secret exposure risk.
18. **Equating mTLS with authorization.** Valid certs do not grant mutation rights.
19. **Sharing `metrics.read` and `config.write` roles.** Violates least privilege.
20. **Assuming NetworkPolicy blocks all kubelet node traffic.** Must verify against CNI semantics.
21. **Assuming Kubernetes automatically creates `/livez` and `/readyz`.** Apps/frameworks must implement or configure them.
22. **Running heavy DB queries on every health request.** Turns probes into DoS vectors.
23. **Rate-limiting probes alongside public APIs.** Causes 429s and ejects healthy backends.
24. **Failing to separate readiness from business health.** Reports false health or drains fleets needlessly.
25. **Omitting timeouts/dependency budgets.** Health checks hang indefinitely.
26. **Not alerting on missing telemetry.** Broken scrapers leave blank dashboards unnoticed.
27. **Neglecting management-plane TLS cert rotation.** Disrupts monitoring or operations.
28. **Overlooking IPv6, `hostNetwork`, and NodePorts.** Alternate paths reach sensitive endpoints.
29. **Treating HTTP 200 as proof the whole system is secure.** Denied access and business logic must be tested too.
30. **Skipping failover tests.** Backup regions may lack WAF, RBAC, or auditing.
31. **Pasting heap dumps into shared tickets.** Leaks secrets even when endpoints are locked.
32. **Lacking owners and expirations for debug exposures.** Temporary exceptions linger forever.
33. **Not auditing log-level/config mutations.** No accountability for behavior shifts.
34. **Re-enabling anonymous diagnostics during outages.** Introduces new vulnerabilities instead of clean rollbacks.
35. **Skipping config reviews after framework upgrades.** Defaults and route mappings change across versions.

## 30. Implementation Checklist for Health Check and Management Endpoint Security

- [ ] Complete inventory of health/probe/metrics/debug/admin routes and ports, with owners.
- [ ] Explicitly classify liveness, readiness, startup, synthetic, and privileged management.
- [ ] Define legitimate callers, network boundaries, identities, and policies for each class.
- [ ] Public ingress routes only approved paths; zero admin/dump exposure.
- [ ] Never treat private IPs, separate ports, or `/internal` names as security proof.
- [ ] Probes return minimal info with zero secrets or sensitive topology.
- [ ] Response codes and cache headers match health checker requirements.
- [ ] Liveness avoids external shared services where restarts cannot heal them.
- [ ] Readiness reflects actual ability to take new traffic without needlessly draining all replicas.
- [ ] Startup probes used when needed, with thresholds/timeouts grounded in runtime data.
- [ ] Probes are lightweight, budgeted, free of heavy queries, and safe from WAF/SSO interference.
- [ ] Test app listeners and user-facing synthetic paths, not just management ports.
- [ ] Metrics scraped strictly by approved monitoring identities.
- [ ] Zero bearer tokens/PII/secrets in metric labels or logs.
- [ ] Diagnostics/dumps strictly permissioned and stored securely.
- [ ] Read-only management and mutations separated by distinct roles/scopes.
- [ ] Interactive admins enforce MFA/JIT/approvals/auditing.
- [ ] Automation uses service identities, credential rotation, and session/revocation policies.
- [ ] TLS/mTLS peer verification enforced across trust boundaries; cert expirations monitored.
- [ ] Services, Ingresses, NodePorts, LoadBalancers, cloud SGs, and origin paths controlled.
- [ ] IPv4/IPv6, node traffic, `hostNetwork`, and CNI enforcement verified.
- [ ] Forwarded/identity headers outside trusted proxy chains never trusted.
- [ ] Full Spring Actuator never exposed just for health or Prometheus.
- [ ] Version-specific behaviors checked across Spring Boot, Kubernetes, and cloud providers.
- [ ] Negative tests cover public callers, wrong identities, wrong roles, and direct-origin paths.
- [ ] Tests cover dependency outages, restart storms, readiness flapping, and slow startups.
- [ ] Alerts watch missing telemetry, probe failures, management privilege misuse, and config drift.
- [ ] App SLOs and synthetic transactions tracked independently of probes.
- [ ] Regional/cluster failovers maintain parity for AuthN/AuthZ, networks, TLS, and auditing.
- [ ] Safe rollback, change owner, and incident response runbooks exist.
- [ ] Periodic reviews of debug endpoints, framework upgrades, permissions, and retention.
- [ ] Never treat a `GET 200` or `Pod Ready` state as sufficient proof of overall security.

## 31. Summary

**Protecting health check and management endpoints** balances two seemingly conflicting needs: **orchestrators must observe service health reliably**, while **diagnostics and administrative controls must stay isolated, authenticated, authorized, and audited**. Liveness, readiness, startup, and synthetic health answer different questions; confusing them produces false health signals, dropped traffic, or restart storms during dependency glitches.

Within **SECURITY_NETWORK_SECURITY**, a resilient architecture requires **network segmentation and ingress restrictions, hop-by-hop TLS/mTLS, RBAC/MFA for management, minimal non-disclosing probes, protected metrics/diagnostics, load bounds, and direct-to-origin verification**. By pairing **positive and negative tests, application SLOs, telemetry, and runbooks**, operators can recover services quickly without turning administrative interfaces into new avenues for data exposure or privilege compromise.
